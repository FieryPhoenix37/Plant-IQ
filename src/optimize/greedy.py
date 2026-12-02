"""Greedy optimizer: iteratively select the vine/zone with highest marginal NPV.

Greedy selection is a heuristic — it does NOT guarantee a global optimum.
It is correct to use it for budget-constrained vine or zone selection where:
  - each selection has a cost
  - marginal NPV can be evaluated independently
  - the problem is combinatorial (many possible subsets)

The decision log records every marginal NPV, cost and remaining budget for transparency.

NOTE: 'Greedy' here means greedy vine/zone selection, NOT greedy parameter search.
Choosing a larger radius for neighbor roguing is NOT greedy selection; use grid search.
"""

from __future__ import annotations

import copy
import uuid
from typing import Any

import numpy as np

from vineyard.layout import VineyardLayout
from vineyard.schemas import (
    EconomicsConfig, GreedyConfig, OptResult, OptTrialResult,
    OptimizerType, PolicyConfig, SimConfig,
)
from .objective import evaluate_policy


def greedy_vine_selection(
    detected_vines: list[int],
    layout: VineyardLayout,
    initial_state,
    budget: float,
    policy_cfg: PolicyConfig,
    sim_cfg: SimConfig,
    econ_cfg: EconomicsConfig,
    n_eval_runs: int = 10,
    base_seed: int = 42,
) -> tuple[list[int], list[dict[str, Any]]]:
    """Greedy selection of which detected vines to remove, subject to budget.

    For individual roguing where n_detected > budget_capacity:
    1. Start with selected = {}
    2. For each unselected candidate c:
         marginal_npv(c) = NPV(selected ∪ {c}) - NPV(selected)
    3. Add c* = argmax marginal_npv, if marginal_npv > 0 and cost ≤ remaining_budget
    4. Repeat until no positive marginal gain or budget exhausted

    Returns (selected_vine_ids, decision_log)

    The decision_log records every step for the explainability panel.
    """
    removal_cost = econ_cfg.removal_cost_per_vine
    selected: list[int] = []
    remaining_budget = budget
    decision_log: list[dict] = []

    # Evaluate baseline (no removals)
    baseline_policy = policy_cfg.model_copy(update={
        "intervention": "P0_NO_ACTION", "annual_budget": None
    })
    baseline = evaluate_policy(
        baseline_policy, sim_cfg, econ_cfg, layout, initial_state,
        n_runs=n_eval_runs, base_seed=base_seed,
    )
    current_npv = baseline["mean_npv"]

    candidates = [v for v in detected_vines if remaining_budget >= removal_cost]

    while candidates:
        best_marginal = -np.inf
        best_candidate = None
        marginals = {}

        for c in candidates:
            # Evaluate policy that removes selected + c
            test_selected = selected + [c]
            # Create a mock policy config for this subset
            mock_cfg = policy_cfg.model_copy(update={"annual_budget": None})

            from vineyard.policies import p0_no_action, p1_individual

            # Evaluate with forced removal of test_selected
            forced_state = initial_state.copy()
            cost_so_far = 0.0
            for vid in test_selected:
                if forced_state[vid] != 5:  # not already R
                    forced_state[vid] = 5   # R
                    cost_so_far += removal_cost

            # Simple NPV estimate: cost of removing these vines upfront + future NPV without them
            # (approximation: run P0 starting from forced state)
            p0_cfg = policy_cfg.model_copy(update={"intervention": "P0_NO_ACTION", "annual_budget": None})
            result = evaluate_policy(
                p0_cfg, sim_cfg, econ_cfg, layout, forced_state,
                n_runs=n_eval_runs, base_seed=base_seed + hash(tuple(test_selected)) % 1000,
            )
            marginal = result["mean_npv"] - cost_so_far - current_npv
            marginals[c] = marginal

            if marginal > best_marginal:
                best_marginal = marginal
                best_candidate = c

        if best_candidate is None or best_marginal <= 0:
            decision_log.append({
                "step": len(selected),
                "action": "stop",
                "reason": "no positive marginal NPV gain found",
                "remaining_budget": remaining_budget,
                "marginals": marginals,
            })
            break

        if remaining_budget < removal_cost:
            decision_log.append({
                "step": len(selected),
                "action": "stop",
                "reason": "budget exhausted",
                "remaining_budget": remaining_budget,
            })
            break

        selected.append(best_candidate)
        remaining_budget -= removal_cost
        candidates = [v for v in candidates if v != best_candidate and remaining_budget >= removal_cost]
        decision_log.append({
            "step": len(selected),
            "action": "add",
            "vine_id": best_candidate,
            "marginal_npv": best_marginal,
            "removal_cost": removal_cost,
            "remaining_budget": remaining_budget,
            "all_marginals": marginals,
        })
        current_npv += best_marginal

    return selected, decision_log


def greedy_zone_selection(
    zones: list[int],
    detected_per_zone: dict[int, int],
    planted_per_zone: dict[int, list[int]],
    layout: VineyardLayout,
    initial_state,
    budget: float,
    policy_cfg: PolicyConfig,
    sim_cfg: SimConfig,
    econ_cfg: EconomicsConfig,
    n_eval_runs: int = 10,
    base_seed: int = 42,
) -> tuple[list[int], list[dict[str, Any]]]:
    """Greedy selection of which zones to remove, subject to budget.

    For custom zonal roguing (P4i) where multiple zones qualify:
    Iteratively add the zone with highest marginal NPV.
    """
    removal_cost = econ_cfg.removal_cost_per_vine
    selected_zones: list[int] = []
    remaining_budget = budget
    decision_log: list[dict] = []

    # Baseline NPV
    baseline_policy = policy_cfg.model_copy(update={"intervention": "P0_NO_ACTION", "annual_budget": None})
    baseline = evaluate_policy(baseline_policy, sim_cfg, econ_cfg, layout, initial_state,
                               n_runs=n_eval_runs, base_seed=base_seed)
    current_npv = baseline["mean_npv"]

    zone_costs = {z: len(planted_per_zone.get(z, [])) * removal_cost for z in zones}
    candidate_zones = [z for z in zones if zone_costs[z] <= remaining_budget]

    while candidate_zones:
        best_marginal = -np.inf
        best_zone = None

        for z in candidate_zones:
            # Force removal of all vines in selected_zones + zone z
            forced_state = initial_state.copy()
            total_cost = 0.0
            for sz in selected_zones + [z]:
                for vid in planted_per_zone.get(sz, []):
                    if forced_state[vid] != 5:
                        forced_state[vid] = 5
                        total_cost += removal_cost

            p0_cfg = policy_cfg.model_copy(update={"intervention": "P0_NO_ACTION", "annual_budget": None})
            result = evaluate_policy(p0_cfg, sim_cfg, econ_cfg, layout, forced_state,
                                     n_runs=n_eval_runs, base_seed=base_seed + z)
            marginal = result["mean_npv"] - total_cost - current_npv

            if marginal > best_marginal:
                best_marginal = marginal
                best_zone = z

        if best_zone is None or best_marginal <= 0:
            decision_log.append({"step": len(selected_zones), "action": "stop",
                                  "reason": "no positive marginal NPV"})
            break

        if remaining_budget < zone_costs[best_zone]:
            decision_log.append({"step": len(selected_zones), "action": "stop",
                                  "reason": "budget exhausted"})
            break

        selected_zones.append(best_zone)
        remaining_budget -= zone_costs[best_zone]
        candidate_zones = [z for z in candidate_zones
                           if z != best_zone and zone_costs[z] <= remaining_budget]
        decision_log.append({
            "step": len(selected_zones), "action": "add_zone",
            "zone_id": best_zone, "marginal_npv": best_marginal,
            "zone_cost": zone_costs[best_zone], "remaining_budget": remaining_budget,
        })
        current_npv += best_marginal

    return selected_zones, decision_log
