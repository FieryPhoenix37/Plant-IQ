"""Shared simulation objective: evaluate a policy configuration over n_runs replicates.

Returns NPV statistics, infection outcomes, and a mean timeline suitable for
all optimizers (grid search, greedy, genetic, Bayesian).

HYPOTHETICAL: All NPV values depend on placeholder economic parameters.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

import numpy as np

from vineyard.economics import EconomicsConfig, compute_npv
from vineyard.layout import VineyardLayout
from vineyard.policies import get_policy_fn
from vineyard.schemas import (
    EconomicsConfig, PolicyConfig, RunSummary, SimConfig, SimResult, YearSnapshot,
)
from vineyard.sim import average_snapshots, simulate_many


def _config_hash(*configs) -> str:
    combined = json.dumps(
        [c.model_dump() if hasattr(c, "model_dump") else str(c) for c in configs],
        sort_keys=True, default=str,
    )
    return hashlib.sha256(combined.encode()).hexdigest()[:16]


def evaluate_policy(
    policy_cfg: PolicyConfig,
    sim_cfg: SimConfig,
    econ_cfg: EconomicsConfig,
    layout: VineyardLayout,
    initial_state: np.ndarray,
    n_runs: int,
    base_seed: int = 0,
) -> dict[str, Any]:
    """Run n_runs simulations; return aggregated statistics.

    Returns
    -------
    dict with keys:
        mean_npv, p5_npv, p95_npv
        mean_ever_infected, p5_ever_infected, p95_ever_infected
        mean_total_removed, p95_total_removed
        run_summaries : list[RunSummary]
        timeline : list[YearSnapshot] (mean across runs)
        config_hash : str
    """
    policy_fn = get_policy_fn(str(policy_cfg.intervention))

    # Wrap policy_fn to pass econ_cfg
    def _policy(observations, layout, state, budget, year, cfg, rng, true_state=None, removal_years=None):
        return policy_fn(
            observations=observations, layout=layout, state=state,
            budget=budget, year=year, cfg=cfg, rng=rng,
            true_state=true_state, removal_years=removal_years, econ_cfg=econ_cfg,
        )

    all_snapshots, summaries = simulate_many(
        layout=layout,
        initial_state=initial_state,
        policy_fn=_policy,
        policy_cfg=policy_cfg,
        sim_cfg=sim_cfg,
        econ_cfg=econ_cfg,
        n_runs=n_runs,
        base_seed=base_seed,
    )

    npvs = np.array([s.total_npv for s in summaries])
    ever_inf = np.array([s.final_ever_infected for s in summaries])
    removed = np.array([s.final_removed for s in summaries])

    return {
        "mean_npv": float(npvs.mean()),
        "p5_npv": float(np.percentile(npvs, 5)),
        "p95_npv": float(np.percentile(npvs, 95)),
        "mean_ever_infected": float(ever_inf.mean()),
        "p5_ever_infected": float(np.percentile(ever_inf, 5)),
        "p95_ever_infected": float(np.percentile(ever_inf, 95)),
        "mean_total_removed": float(removed.mean()),
        "p95_total_removed": float(np.percentile(removed, 95)),
        "run_summaries": summaries,
        "timeline": average_snapshots(all_snapshots),
        "config_hash": _config_hash(policy_cfg, sim_cfg, econ_cfg),
    }
