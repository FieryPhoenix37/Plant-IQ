"""Vineyard economics: annual cash flow and discounted NPV.

IMPORTANT: All cost and revenue parameters are HYPOTHETICAL PLACEHOLDERS.
They are provided for demonstration only. Do not use for investment decisions.
Sources are tagged per parameter in EconomicsConfig (schemas.py).

Revenue formula:
  Revenue_t = Σ_{i planted, productive} Yield_i,t × Price
  where Yield_i,t = yield_kg_per_vine_year × age_factor × (1 - infected_yield_loss_frac if I_SYM)

Age factor (ramp to full production):
  age_factor = min(1, age / full_production_age)   if age >= 1
             = 0                                    if age < 1

Cost items (never double-counted):
  operating: charged for all planted vines, NOT for removed (R) vines
  testing: sum of all test action costs this year
  removal: sum of all removal action costs
  replant: sum of all replant action costs (establishment only; first year operating cost included next year)
"""

from __future__ import annotations

import numpy as np

from .schemas import Action, ActionType, EconomicsConfig, TestResult, VineState

# State integer aliases (must match schemas.py)
S = int(VineState.S)
E = int(VineState.E)
I_PRE = int(VineState.I_PRE)
I_SYM = int(VineState.I_SYM)
I_ASYM = int(VineState.I_ASYM)
R = int(VineState.R)
REPLANTED = int(VineState.REPLANTED)

PLANTED_STATES = {S, E, I_PRE, I_SYM, I_ASYM, REPLANTED}


def _age_factor(age: float, full_production_age: int) -> float:
    """Fraction of full yield at a given vine age. Zero before year 1, ramp to 1."""
    if age < 1:
        return 0.0
    return min(1.0, age / full_production_age)


def compute_annual_economics(
    state: np.ndarray,
    layout,
    actions: list[Action],
    test_results: list[TestResult],
    cfg: EconomicsConfig,
    year: int,
    vine_age: np.ndarray,
) -> dict[str, float]:
    """Compute annual itemised cash flow for one replicate-year.

    HYPOTHETICAL PLACEHOLDERS — not empirically validated.

    Returns dict with keys:
        revenue, operating_cost, testing_cost, removal_cost, replant_cost, net_cash_flow
    """
    n = len(state)

    # Revenue: planted productive vines only
    planted_mask = np.isin(state, list(PLANTED_STATES))
    revenue = 0.0
    for i in np.flatnonzero(planted_mask):
        af = _age_factor(vine_age[i], cfg.full_production_age)
        if af <= 0:
            continue
        yield_i = cfg.yield_kg_per_vine_year * af
        if state[i] == I_SYM:
            yield_i *= (1.0 - cfg.infected_yield_loss_frac)
        revenue += yield_i * cfg.price_per_kg

    # Operating cost: all planted vines (not removed)
    n_planted = int(planted_mask.sum())
    operating_cost = n_planted * (cfg.operating_cost_per_vine_year + cfg.visual_survey_cost_per_vine_year)

    # Testing cost: sum of test action costs (already calculated per-action with pcr_cost_per_vine)
    testing_cost = sum(a.cost for a in actions if a.action == ActionType.TEST)
    # Also count test_results costs (from delivered pending tests)
    testing_cost += sum(tr.cost for tr in test_results)

    # Removal cost: from removal actions
    removal_cost = sum(a.cost for a in actions if a.action == ActionType.REMOVE)

    # Replant cost: from replant actions
    replant_cost = sum(a.cost for a in actions if a.action == ActionType.REPLANT)

    net_cash_flow = revenue - operating_cost - testing_cost - removal_cost - replant_cost

    return {
        "revenue": revenue,
        "operating_cost": operating_cost,
        "testing_cost": testing_cost,
        "removal_cost": removal_cost,
        "replant_cost": replant_cost,
        "net_cash_flow": net_cash_flow,
    }


def compute_npv(annual_cashflows: list[float], discount_rate: float) -> float:
    """NPV = Σ_t cashflow_t / (1+r)^t.

    HYPOTHETICAL — depends on placeholder economic parameters.
    """
    return sum(cf / (1 + discount_rate) ** t for t, cf in enumerate(annual_cashflows))


def compute_npv_with_uncertainty(
    run_cashflows: list[list[float]],
    discount_rate: float,
) -> dict[str, float]:
    """Return mean, p5, p95 NPV across replicate runs.

    HYPOTHETICAL — depends on placeholder economic parameters.
    """
    npvs = [compute_npv(cf, discount_rate) for cf in run_cashflows]
    arr = np.array(npvs)
    return {
        "mean_npv": float(arr.mean()),
        "p5_npv": float(np.percentile(arr, 5)),
        "p95_npv": float(np.percentile(arr, 95)),
        "std_npv": float(arr.std()),
        "n_runs": len(npvs),
    }
