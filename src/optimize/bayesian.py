"""Bayesian optimization using Optuna (TPE sampler).

Bayesian optimization is more sample-efficient than grid search for
continuous/multi-dimensional parameter spaces: it uses a probabilistic
model of the objective to suggest the next most promising trial.

This uses Optuna's Tree-Structured Parzen Estimator (TPE), which fits
separate distributions for high-NPV and low-NPV trials to propose
parameters most likely to improve the objective.

This is NOT random search — it truly models and exploits the NPV surface.
"""

from __future__ import annotations

import uuid

import numpy as np

from vineyard.layout import VineyardLayout
from vineyard.schemas import (
    BayesianConfig, EconomicsConfig, OptResult, OptTrialResult,
    OptimizerType, PolicyConfig, SimConfig, SimResult,
)
from .objective import evaluate_policy


def bayesian_optimize(
    policy_cfg_base: PolicyConfig,
    optimizer_cfg: BayesianConfig,
    sim_cfg: SimConfig,
    econ_cfg: EconomicsConfig,
    layout: VineyardLayout,
    initial_state,
) -> OptResult:
    """Bayesian optimization (Optuna TPE) of policy parameters to maximize expected NPV.

    Each trial proposes a parameter set, runs evaluate_policy, and records the result.
    Optuna logs all trials. The best is validated with full n_runs.

    param_names and param_bounds must match valid PolicyConfig fields.
    """
    try:
        import optuna
        optuna.logging.set_verbosity(optuna.logging.WARNING)
    except ImportError:
        raise ImportError(
            "optuna is required for Bayesian optimization. "
            "Install it with: pip install optuna"
        )

    param_names = optimizer_cfg.param_names
    param_bounds = optimizer_cfg.param_bounds
    trials_log: list[OptTrialResult] = []

    def objective(trial):
        params = {
            name: trial.suggest_float(name, lo, hi)
            for name, (lo, hi) in zip(param_names, param_bounds)
        }
        cfg = policy_cfg_base.model_copy(update=params)
        result = evaluate_policy(
            cfg, sim_cfg, econ_cfg, layout, initial_state,
            n_runs=max(5, sim_cfg.n_runs // 5),
            base_seed=optimizer_cfg.seed + trial.number,
        )
        trials_log.append(OptTrialResult(
            trial=trial.number,
            params={n: float(v) for n, v in params.items()},
            mean_npv=result["mean_npv"],
            p5_npv=result["p5_npv"],
            p95_npv=result["p95_npv"],
            mean_ever_infected=result["mean_ever_infected"],
        ))
        return result["mean_npv"]

    sampler = optuna.samplers.TPESampler(seed=optimizer_cfg.seed)
    study = optuna.create_study(direction="maximize", sampler=sampler)
    study.optimize(objective, n_trials=optimizer_cfg.n_trials, n_jobs=optimizer_cfg.n_jobs)

    best_trial = study.best_trial
    best_params = best_trial.params
    best_cfg = policy_cfg_base.model_copy(update=best_params)

    # Validation run with held-out seeds
    final = evaluate_policy(
        best_cfg, sim_cfg, econ_cfg, layout, initial_state,
        n_runs=sim_cfg.n_runs,
        base_seed=optimizer_cfg.seed + 999999,
    )

    sim_result = SimResult(
        job_id=str(uuid.uuid4()),
        policy_config=best_cfg,
        sim_config=sim_cfg,
        economics_config=econ_cfg,
        vineyard="flasco",
        n_runs=sim_cfg.n_runs,
        mean_npv=final["mean_npv"],
        p5_npv=final["p5_npv"],
        p95_npv=final["p95_npv"],
        mean_ever_infected=final["mean_ever_infected"],
        p5_ever_infected=final["p5_ever_infected"],
        p95_ever_infected=final["p95_ever_infected"],
        mean_total_removed=final["mean_total_removed"],
        timeline=final["timeline"],
        run_summaries=final["run_summaries"],
        model_version="0.1.0",
        config_hash=final["config_hash"],
    )

    return OptResult(
        job_id=str(uuid.uuid4()),
        optimizer=OptimizerType.BAYESIAN,
        policy_config=best_cfg,
        best_params=best_params,
        best_mean_npv=final["mean_npv"],
        best_p5_npv=final["p5_npv"],
        best_p95_npv=final["p95_npv"],
        n_trials=len(trials_log),
        trials=trials_log,
        best_sim_result=sim_result,
    )
