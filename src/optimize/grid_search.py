"""Grid search optimizer: enumerate a finite set of parameter values and find the best.

This is NOT a global optimum — it only finds the best TESTED candidate.
The result is clearly labeled with the actual candidates evaluated.

Usage:
    r* = argmax_{r ∈ grid_values} E[NPV(policy_with_r)]
"""

from __future__ import annotations

import copy
import uuid

import numpy as np

from vineyard.layout import VineyardLayout
from vineyard.schemas import (
    EconomicsConfig, GridSearchConfig, OptResult, OptTrialResult,
    OptimizerType, PolicyConfig, SimConfig,
)
from .objective import evaluate_policy


def grid_search(
    policy_cfg_base: PolicyConfig,
    optimizer_cfg: GridSearchConfig,
    sim_cfg: SimConfig,
    econ_cfg: EconomicsConfig,
    layout: VineyardLayout,
    initial_state,
) -> OptResult:
    """Grid search over a single continuous policy parameter.

    For each value in optimizer_cfg.values:
        1. Create a modified policy_cfg with that parameter value
        2. Evaluate using n_runs_per_candidate replicates (search seeds)
        3. Record (value, mean_npv, p5_npv, p95_npv, mean_ever_infected)

    After all candidates: select best by mean_npv.
    Re-evaluate best on optimizer_cfg.validation_runs (held-out seeds) for final estimate.

    Returns OptResult with all trials, best params, and best sim result.
    """
    var = optimizer_cfg.optimized_variable
    trials: list[OptTrialResult] = []
    rng = np.random.default_rng(optimizer_cfg.seed)

    for trial_i, val in enumerate(optimizer_cfg.values):
        cfg = policy_cfg_base.model_copy(update={var: val})
        result = evaluate_policy(
            policy_cfg=cfg,
            sim_cfg=sim_cfg,
            econ_cfg=econ_cfg,
            layout=layout,
            initial_state=initial_state,
            n_runs=optimizer_cfg.n_runs_per_candidate,
            base_seed=optimizer_cfg.seed * 1000 + trial_i,
        )
        trials.append(OptTrialResult(
            trial=trial_i,
            params={var: val},
            mean_npv=result["mean_npv"],
            p5_npv=result["p5_npv"],
            p95_npv=result["p95_npv"],
            mean_ever_infected=result["mean_ever_infected"],
        ))

    # Select best candidate by mean_npv
    best_idx = int(np.argmax([t.mean_npv for t in trials]))
    best_val = optimizer_cfg.values[best_idx]
    best_cfg = policy_cfg_base.model_copy(update={var: best_val})

    # Validation run with held-out seeds
    val_seed = optimizer_cfg.seed + 999999
    best_result = evaluate_policy(
        policy_cfg=best_cfg,
        sim_cfg=sim_cfg,
        econ_cfg=econ_cfg,
        layout=layout,
        initial_state=initial_state,
        n_runs=optimizer_cfg.validation_runs,
        base_seed=val_seed,
    )

    from vineyard.schemas import SimResult
    sim_result = SimResult(
        job_id=str(uuid.uuid4()),
        policy_config=best_cfg,
        sim_config=sim_cfg,
        economics_config=econ_cfg,
        vineyard="flasco",
        n_runs=optimizer_cfg.validation_runs,
        mean_npv=best_result["mean_npv"],
        p5_npv=best_result["p5_npv"],
        p95_npv=best_result["p95_npv"],
        mean_ever_infected=best_result["mean_ever_infected"],
        p5_ever_infected=best_result["p5_ever_infected"],
        p95_ever_infected=best_result["p95_ever_infected"],
        mean_total_removed=best_result["mean_total_removed"],
        timeline=best_result["timeline"],
        run_summaries=best_result["run_summaries"],
        model_version="0.1.0",
        config_hash=best_result["config_hash"],
    )

    return OptResult(
        job_id=str(uuid.uuid4()),
        optimizer=OptimizerType.GRID_SEARCH,
        policy_config=best_cfg,
        best_params={var: best_val},
        best_mean_npv=best_result["mean_npv"],
        best_p5_npv=best_result["p5_npv"],
        best_p95_npv=best_result["p95_npv"],
        n_trials=len(trials),
        trials=trials,
        best_sim_result=sim_result,
    )
