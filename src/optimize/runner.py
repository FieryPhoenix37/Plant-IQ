"""Optimization runner: dispatch to the correct optimizer based on OptimizerConfig.

Called by src/api/worker.py as:
    from optimize.runner import run_optimization
    result = run_optimization(policy_config, sim_config, optimizer_config_dict, ...)
"""

from __future__ import annotations

from vineyard.config import VineyardConfig
from vineyard.economics import EconomicsConfig
from vineyard.layout import build_layout
from vineyard.observed import observed_year
from vineyard.schemas import (
    BayesianConfig,
    GeneticConfig,
    GreedyConfig,
    GridSearchConfig,
    OptResult,
    OptimizerConfig,
    OptimizerType,
    PolicyConfig,
    RiskRankingConfig,
    SimConfig,
)
from vineyard.sim import make_initial_state


def run_optimization(
    policy_config: PolicyConfig,
    sim_config: SimConfig,
    optimizer_config_dict: dict,
    econ_config_dict: dict,
    seed: int,
    vineyard_id: str,
    job_id: str,
    progress_cb,
    cancel_cb,
) -> OptResult:
    """Dispatch to the correct optimizer and return an OptResult."""
    cfg = VineyardConfig()
    layout = build_layout(cfg)
    obs = observed_year(layout)
    initial_state = make_initial_state(layout, obs)

    econ_cfg = EconomicsConfig(**econ_config_dict) if econ_config_dict else EconomicsConfig()
    opt_cfg = OptimizerConfig(**optimizer_config_dict)

    if opt_cfg.optimizer == OptimizerType.GRID_SEARCH:
        from optimize.grid_search import grid_search
        assert opt_cfg.grid_search is not None, "grid_search config required"
        return grid_search(
            policy_config_base=policy_config,
            optimizer_cfg=opt_cfg.grid_search,
            sim_config=sim_config,
            economics_config=econ_cfg,
            layout=layout,
            initial_state=initial_state,
        )

    elif opt_cfg.optimizer == OptimizerType.GREEDY:
        from optimize.greedy import greedy_vine_selection
        assert opt_cfg.greedy is not None, "greedy config required"
        # Greedy uses the objective module directly; wrap into OptResult
        from optimize.objective import evaluate_policy
        selected, decision_log = greedy_vine_selection(
            policy_cfg=policy_config,
            sim_cfg=sim_config,
            econ_cfg=econ_cfg,
            layout=layout,
            initial_state=initial_state,
            greedy_cfg=opt_cfg.greedy,
        )
        stats = evaluate_policy(
            policy_cfg=policy_config,
            sim_cfg=sim_config,
            econ_cfg=econ_cfg,
            layout=layout,
            initial_state=initial_state,
            n_runs=sim_config.n_runs,
            base_seed=seed,
        )
        from vineyard.schemas import OptTrialResult, SimResult
        best_sim = SimResult(
            job_id=job_id,
            policy_config=policy_config,
            sim_config=sim_config,
            economics_config=econ_cfg,
            vineyard=vineyard_id,
            n_runs=sim_config.n_runs,
            mean_npv=stats["mean_npv"],
            p5_npv=stats["p5_npv"],
            p95_npv=stats["p95_npv"],
            mean_ever_infected=stats["mean_ever_infected"],
            p5_ever_infected=stats["p5_ever_infected"],
            p95_ever_infected=stats["p95_ever_infected"],
            mean_total_removed=stats["mean_total_removed"],
            timeline=stats["timeline"],
            run_summaries=stats["run_summaries"],
            calibration_note="Greedy result — HYPOTHETICAL parameters. Not a validated GRBV forecast.",
            model_version="0.1.0",
            config_hash=stats["config_hash"],
        )
        trials = [
            OptTrialResult(
                trial=i,
                params={"step": i, "vine_id": d.get("vine_id", -1)},
                mean_npv=d.get("marginal_npv", 0.0),
                p5_npv=0.0, p95_npv=0.0,
                mean_ever_infected=0.0,
            )
            for i, d in enumerate(decision_log)
        ]
        return OptResult(
            job_id=job_id,
            optimizer=OptimizerType.GREEDY,
            policy_config=policy_config,
            best_params={"selected_vines": len(selected)},
            best_mean_npv=stats["mean_npv"],
            best_p5_npv=stats["p5_npv"],
            best_p95_npv=stats["p95_npv"],
            n_trials=len(trials),
            trials=trials,
            best_sim_result=best_sim,
            calibration_note="Greedy result — HYPOTHETICAL parameters. Not a validated GRBV forecast.",
        )

    elif opt_cfg.optimizer == OptimizerType.RISK_RANKING:
        from optimize.risk_ranking import rank_candidates
        assert opt_cfg.risk_ranking is not None, "risk_ranking config required"
        ranked = rank_candidates(
            layout=layout,
            state=initial_state,
            sim_cfg=sim_config,
            top_k=opt_cfg.risk_ranking.top_k,
        )
        from optimize.objective import evaluate_policy
        stats = evaluate_policy(
            policy_cfg=policy_config,
            sim_cfg=sim_config,
            econ_cfg=econ_cfg,
            layout=layout,
            initial_state=initial_state,
            n_runs=sim_config.n_runs,
            base_seed=seed,
        )
        from vineyard.schemas import OptTrialResult, SimResult
        trials = [
            OptTrialResult(
                trial=i,
                params={"vine_id": vid},
                mean_npv=score,
                p5_npv=0.0, p95_npv=0.0,
                mean_ever_infected=0.0,
            )
            for i, (vid, score) in enumerate(ranked)
        ]
        best_sim = SimResult(
            job_id=job_id, policy_config=policy_config, sim_config=sim_config,
            economics_config=econ_cfg, vineyard=vineyard_id,
            n_runs=sim_config.n_runs, mean_npv=stats["mean_npv"],
            p5_npv=stats["p5_npv"], p95_npv=stats["p95_npv"],
            mean_ever_infected=stats["mean_ever_infected"],
            p5_ever_infected=stats["p5_ever_infected"],
            p95_ever_infected=stats["p95_ever_infected"],
            mean_total_removed=stats["mean_total_removed"],
            timeline=stats["timeline"], run_summaries=stats["run_summaries"],
            calibration_note="Risk-ranking heuristic — NOT an NPV optimum. HYPOTHETICAL parameters.",
            model_version="0.1.0", config_hash=stats["config_hash"],
        )
        return OptResult(
            job_id=job_id, optimizer=OptimizerType.RISK_RANKING,
            policy_config=policy_config,
            best_params={"top_k": opt_cfg.risk_ranking.top_k},
            best_mean_npv=stats["mean_npv"],
            best_p5_npv=stats["p5_npv"], best_p95_npv=stats["p95_npv"],
            n_trials=len(trials), trials=trials, best_sim_result=best_sim,
            calibration_note="Risk-ranking heuristic — NOT an NPV optimum. HYPOTHETICAL parameters.",
        )

    elif opt_cfg.optimizer == OptimizerType.GENETIC:
        from optimize.genetic import genetic_optimize
        assert opt_cfg.genetic is not None, "genetic config required"
        return genetic_optimize(
            policy_config_base=policy_config,
            optimizer_cfg=opt_cfg.genetic,
            sim_config=sim_config,
            economics_config=econ_cfg,
            layout=layout,
            initial_state=initial_state,
        )

    elif opt_cfg.optimizer == OptimizerType.BAYESIAN:
        from optimize.bayesian import bayesian_optimize
        assert opt_cfg.bayesian is not None, "bayesian config required"
        return bayesian_optimize(
            policy_config_base=policy_config,
            optimizer_cfg=opt_cfg.bayesian,
            sim_config=sim_config,
            economics_config=econ_cfg,
            layout=layout,
            initial_state=initial_state,
        )

    else:
        raise ValueError(f"Unknown optimizer type: {opt_cfg.optimizer}")
