"""Roguing / replanting policies: P0–P6 interventions.

Each policy implements the contract:
    decide(observations, layout, state, budget, year, cfg, rng, true_state) -> list[Action]

Where:
    observations  : set[int] — vine_ids currently detected (by allowed observation method)
    layout        : VineyardLayout — geometry and coordinates
    state         : np.ndarray — current vine states (shape n_vines)
    budget        : float | None — annual spending limit (None = unlimited)
    year          : int — current simulation year
    cfg           : PolicyConfig — all policy parameters
    rng           : np.random.Generator — for stochastic decisions (e.g. budget shortfall)
    true_state    : np.ndarray | None — ORACLE only: true infection state; None for realistic policies

CRITICAL: Realistic policies (P0–P6) must use ONLY observations, not true_state.
true_state is provided only when detection_source == ORACLE, as an explicit research upper bound.

Flasco Fig. 5 presets (P4ii) are PENDING VERIFICATION. The exact geometric patterns
have not been confirmed against the original paper. Do not use for research.
"""

from __future__ import annotations

import numpy as np
from scipy.spatial import cKDTree

from .layout import VineyardLayout
from .schemas import Action, ActionType, DetectionSource, PolicyConfig, VineState

# State integer aliases
S = int(VineState.S)
E = int(VineState.E)
I_PRE = int(VineState.I_PRE)
I_SYM = int(VineState.I_SYM)
I_ASYM = int(VineState.I_ASYM)
R = int(VineState.R)
REPLANTED = int(VineState.REPLANTED)

PLANTED_STATES = {S, E, I_PRE, I_SYM, I_ASYM, REPLANTED}

FLASCO_PRESETS_STATUS = (
    "PENDING: Exact Fig. 5 geometry from Flasco et al. 2025 (npj Viruses 3:29) has not "
    "been verified against the original paper. This preset is not implemented. "
    "Do not use for research until verified."
)


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def _removable(vid: int, state: np.ndarray) -> bool:
    """True if vine is planted (not already removed)."""
    return int(state[vid]) != R


def _make_remove(vine_id: int, year: int, cost: float, reason: str, rule: str) -> Action:
    return Action(action=ActionType.REMOVE, vine_id=vine_id, year=year,
                  cost=cost, reason=reason, rule=rule)


def _make_replant(vine_id: int, year: int, cost: float, reason: str) -> Action:
    return Action(action=ActionType.REPLANT, vine_id=vine_id, year=year,
                  cost=cost, reason=reason, rule="P6_REPLANT")


def _make_test(vine_id: int, year: int, cost: float, reason: str) -> Action:
    return Action(action=ActionType.TEST, vine_id=vine_id, year=year,
                  cost=cost, reason=reason, rule="P5_TARGETED_TEST")


def _apply_budget(
    candidates: list[int],
    cost_per_vine: float,
    budget: float | None,
    state: np.ndarray,
    rng: np.random.Generator,
    shortfall_rule: str,
    xy: np.ndarray,
    detected_xy: np.ndarray | None,
) -> list[int]:
    """Filter candidates to those that fit within budget using the shortfall rule."""
    removable = [v for v in candidates if _removable(v, state)]
    if budget is None:
        return removable
    max_vines = int(budget / cost_per_vine) if cost_per_vine > 0 else len(removable)
    if len(removable) <= max_vines:
        return removable
    if shortfall_rule == "skip":
        return []
    elif shortfall_rule == "proportional":
        chosen = rng.choice(len(removable), max_vines, replace=False)
        return [removable[i] for i in sorted(chosen)]
    elif shortfall_rule == "highest_risk" and detected_xy is not None and len(detected_xy) > 0:
        # Sort by distance to nearest detected vine (ascending = most dangerous first)
        cand_xy = xy[removable]
        tree = cKDTree(detected_xy)
        dists, _ = tree.query(cand_xy, k=1)
        order = np.argsort(dists)
        return [removable[i] for i in order[:max_vines]]
    else:
        # Fallback to proportional
        chosen = rng.choice(len(removable), max_vines, replace=False)
        return [removable[i] for i in sorted(chosen)]


def _replant_actions(
    state: np.ndarray,
    cfg: PolicyConfig,
    year: int,
    cost_per_vine: float,
    removal_years: dict[int, int] | None = None,
) -> list[Action]:
    """Generate replant actions for all R vines past the delay, if replant=True."""
    if not cfg.replant:
        return []
    actions = []
    removed_vines = np.flatnonzero(state == R)
    for vid in removed_vines:
        removed_yr = (removal_years or {}).get(int(vid), 0)
        if year - removed_yr >= cfg.replant_delay_years:
            actions.append(_make_replant(
                int(vid), year, cost_per_vine,
                f"replant after {cfg.replant_delay_years}yr delay"
            ))
    return actions


# ---------------------------------------------------------------------------
# P0: No Action
# ---------------------------------------------------------------------------

def p0_no_action(
    observations: set[int],
    layout: VineyardLayout,
    state: np.ndarray,
    budget: float | None,
    year: int,
    cfg: PolicyConfig,
    rng: np.random.Generator,
    true_state: np.ndarray | None = None,
    removal_years: dict[int, int] | None = None,
    econ_cfg=None,
) -> list[Action]:
    """P0: No intervention. Always returns empty list.

    Use as the baseline/control. No vines are tested, removed, or replanted.
    """
    return []


# ---------------------------------------------------------------------------
# P1: Individual Roguing
# ---------------------------------------------------------------------------

def p1_individual(
    observations: set[int],
    layout: VineyardLayout,
    state: np.ndarray,
    budget: float | None,
    year: int,
    cfg: PolicyConfig,
    rng: np.random.Generator,
    true_state: np.ndarray | None = None,
    removal_years: dict[int, int] | None = None,
    econ_cfg=None,
) -> list[Action]:
    """P1: Individual roguing — remove all detected vines D_t, subject to budget.

    M_t = D_t (detected by chosen observation method).

    If budget is insufficient:
      'proportional': random subset proportional to budget
      'highest_risk': prioritise by distance to other infected vines
      'skip': do nothing if budget can't cover all

    Detected vines not in state R are eligible for removal.
    """
    removal_cost = econ_cfg.removal_cost_per_vine if econ_cfg else 10.0
    replant_cost = econ_cfg.replant_cost_per_vine if econ_cfg else 15.0

    detected_list = sorted(observations)
    detected_xy = layout.xy[np.array(detected_list)] if detected_list else np.empty((0, 2))

    selected = _apply_budget(
        detected_list, removal_cost, budget, state, rng,
        cfg.budget_shortfall_rule, layout.xy, detected_xy,
    )

    actions = [
        _make_remove(vid, year, removal_cost, f"detected vine (P1 individual roguing)", "P1_INDIVIDUAL")
        for vid in selected if _removable(vid, state)
    ]
    actions += _replant_actions(state, cfg, year, replant_cost, removal_years)
    return actions


# ---------------------------------------------------------------------------
# P2: Neighbor Roguing
# ---------------------------------------------------------------------------

def p2_neighbor(
    observations: set[int],
    layout: VineyardLayout,
    state: np.ndarray,
    budget: float | None,
    year: int,
    cfg: PolicyConfig,
    rng: np.random.Generator,
    true_state: np.ndarray | None = None,
    removal_years: dict[int, int] | None = None,
    econ_cfg=None,
) -> list[Action]:
    """P2: Neighbor roguing.

    M_t = {i ∈ V_t : min_{j ∈ D_t} d(i,j) ≤ r}

    Remove all planted vines within removal_radius_m metres of any detected vine.
    Uses actual metre-based geometry. Overlapping neighbourhoods are deduplicated.

    For each selected vine, the reason includes the actual distance:
        'd(vine_id, nearest_detected)=X.XXm ≤ r=Y.Ym'
    """
    if not observations:
        return []

    removal_cost = econ_cfg.removal_cost_per_vine if econ_cfg else 10.0
    replant_cost = econ_cfg.replant_cost_per_vine if econ_cfg else 15.0
    r = cfg.removal_radius_m

    detected_list = sorted(observations)
    detected_xy = layout.xy[np.array(detected_list)]

    # Build KDTree over detected vines for fast distance queries
    tree = cKDTree(detected_xy)

    # Find all planted vines within radius r of any detected vine
    planted_mask = np.isin(state, list(PLANTED_STATES))
    planted_ids = np.flatnonzero(planted_mask)
    planted_xy = layout.xy[planted_ids]

    dists, nearest_idx = tree.query(planted_xy, k=1)
    within_r = planted_ids[dists <= r + 1e-9]
    nearest_detected_ids = [detected_list[nearest_idx[i]] for i in np.where(dists <= r + 1e-9)[0]]
    within_r_dists = dists[dists <= r + 1e-9]

    # Apply budget
    selected_idxs = _apply_budget(
        list(within_r), removal_cost, budget, state, rng,
        cfg.budget_shortfall_rule, layout.xy,
        detected_xy,
    )
    selected_set = set(selected_idxs)

    actions = []
    for idx, (vid, nd, dist) in enumerate(zip(within_r, nearest_detected_ids, within_r_dists)):
        if vid in selected_set and _removable(vid, state):
            actions.append(_make_remove(
                int(vid), year, removal_cost,
                f"d({vid},{nd})={dist:.2f}m ≤ r={r:.1f}m",
                "P2_NEIGHBOR",
            ))

    actions += _replant_actions(state, cfg, year, replant_cost, removal_years)
    return actions


# ---------------------------------------------------------------------------
# P3: Row Roguing
# ---------------------------------------------------------------------------

def p3_row(
    observations: set[int],
    layout: VineyardLayout,
    state: np.ndarray,
    budget: float | None,
    year: int,
    cfg: PolicyConfig,
    rng: np.random.Generator,
    true_state: np.ndarray | None = None,
    removal_years: dict[int, int] | None = None,
    econ_cfg=None,
) -> list[Action]:
    """P3: Row roguing.

    For each detected vine at (row u, pos v):
        Select all valid positions (u, v+q) for -k ≤ q ≤ k.
    Union over all detections. Respects variable row lengths.

    k = cfg.row_k (vines each side along the row).
    """
    if not observations:
        return []

    removal_cost = econ_cfg.removal_cost_per_vine if econ_cfg else 10.0
    replant_cost = econ_cfg.replant_cost_per_vine if econ_cfg else 15.0
    k = cfg.row_k

    row_pos = layout.row_pos  # (n_vines, 2): [row, pos]
    vine_number = layout.vine_number

    candidate_set: set[int] = set()
    reason_map: dict[int, str] = {}

    for det_vid in observations:
        det_row, det_pos = row_pos[det_vid]
        for q in range(-k, k + 1):
            target_pos = det_pos + q
            if target_pos < 0 or target_pos >= layout.shape[1]:
                continue
            vid = int(vine_number[det_row, target_pos])
            if vid < 0:
                continue  # not planted
            if vid not in candidate_set:
                candidate_set.add(vid)
                reason_map[vid] = (
                    f"row {det_row}, pos {det_pos}+{q:+d}={target_pos} within k={k} of detected vine {det_vid}"
                )

    candidate_list = sorted(candidate_set)
    selected = _apply_budget(
        candidate_list, removal_cost, budget, state, rng,
        cfg.budget_shortfall_rule, layout.xy,
        layout.xy[np.array(sorted(observations))] if observations else np.empty((0, 2)),
    )

    actions = [
        _make_remove(int(vid), year, removal_cost, reason_map[vid], "P3_ROW")
        for vid in selected if _removable(vid, state)
    ]
    actions += _replant_actions(state, cfg, year, replant_cost, removal_years)
    return actions


# ---------------------------------------------------------------------------
# P4i: Custom Zonal Roguing
# ---------------------------------------------------------------------------

def p4_zonal_custom(
    observations: set[int],
    layout: VineyardLayout,
    state: np.ndarray,
    budget: float | None,
    year: int,
    cfg: PolicyConfig,
    rng: np.random.Generator,
    true_state: np.ndarray | None = None,
    removal_years: dict[int, int] | None = None,
    econ_cfg=None,
) -> list[Action]:
    """P4i: Custom zonal roguing.

    1. Divide the layout into zones of (zone_rows × zone_pos) positions.
    2. For each zone: observed_prevalence = detected_in_zone / observed_planted_in_zone.
       Skip zones where denominator = 0 (no inspected vines).
    3. Select zones where prevalence ≥ zone_threshold.
    4. Remove all planted vines in selected zones.

    zone_rows, zone_pos, zone_threshold are user-configurable via cfg.
    """
    removal_cost = econ_cfg.removal_cost_per_vine if econ_cfg else 10.0
    replant_cost = econ_cfg.replant_cost_per_vine if econ_cfg else 15.0

    n_rows, n_pos = layout.shape
    zr, zp = cfg.zone_rows, cfg.zone_pos
    theta = cfg.zone_threshold

    # Map each vine to its zone
    row_pos = layout.row_pos  # (n_vines, 2)
    vine_zones = (row_pos[:, 0] // zr) * ((n_pos + zp - 1) // zp) + (row_pos[:, 1] // zp)

    # Compute zone prevalence
    n_vines = layout.n_vines
    planted_mask = np.isin(state, list(PLANTED_STATES))

    # For observed prevalence, only planted vines can be in the denominator
    zone_planted = {}
    zone_detected = {}
    for vid in range(n_vines):
        if not planted_mask[vid]:
            continue
        z = int(vine_zones[vid])
        zone_planted[z] = zone_planted.get(z, 0) + 1
        if vid in observations:
            zone_detected[z] = zone_detected.get(z, 0) + 1

    selected_zones = set()
    for z, n_obs in zone_planted.items():
        if n_obs == 0:
            continue
        prevalence = zone_detected.get(z, 0) / n_obs
        if prevalence >= theta:
            selected_zones.add(z)

    # Collect all planted vines in selected zones
    candidates = [
        int(vid) for vid in range(n_vines)
        if int(vine_zones[vid]) in selected_zones and planted_mask[vid]
    ]

    selected = _apply_budget(
        candidates, removal_cost, budget, state, rng,
        cfg.budget_shortfall_rule, layout.xy,
        layout.xy[np.array(sorted(observations))] if observations else np.empty((0, 2)),
    )

    actions = []
    for vid in selected:
        if _removable(vid, state):
            z = int(vine_zones[vid])
            prev = zone_detected.get(z, 0) / max(zone_planted.get(z, 1), 1)
            actions.append(_make_remove(
                vid, year, removal_cost,
                f"zone {z}: prevalence {prev:.1%} ≥ θ={theta:.1%}",
                "P4_ZONAL_CUSTOM",
            ))

    actions += _replant_actions(state, cfg, year, replant_cost, removal_years)
    return actions


# ---------------------------------------------------------------------------
# P4ii: Flasco Fig. 5 Presets — PENDING VERIFICATION
# ---------------------------------------------------------------------------

def p4_zonal_flasco(
    observations: set[int],
    layout: VineyardLayout,
    state: np.ndarray,
    budget: float | None,
    year: int,
    cfg: PolicyConfig,
    rng: np.random.Generator,
    true_state: np.ndarray | None = None,
    removal_years: dict[int, int] | None = None,
    econ_cfg=None,
) -> list[Action]:
    """P4ii: Flasco et al. 2025 Fig. 5 directional removal presets.

    STATUS: PENDING VERIFICATION
    The exact 6/8/24/48-neighbor directional patterns from Flasco et al. 2025
    (npj Viruses 3:29, Fig. 5) have not been verified against the original paper.
    This policy is not implemented until the geometry is confirmed.
    """
    raise NotImplementedError(FLASCO_PRESETS_STATUS)


# ---------------------------------------------------------------------------
# P5: Targeted Testing + Removal
# ---------------------------------------------------------------------------

def p5_targeted_test(
    observations: set[int],
    layout: VineyardLayout,
    state: np.ndarray,
    budget: float | None,
    year: int,
    cfg: PolicyConfig,
    rng: np.random.Generator,
    true_state: np.ndarray | None = None,
    removal_years: dict[int, int] | None = None,
    econ_cfg=None,
) -> list[Action]:
    """P5: Targeted testing + removal.

    1. T_t = {i ∈ V_t : min_{j ∈ D_t} d(i,j) ≤ r_test}
    2. Test T_t vines (sensitivity/specificity applied in sim.py)
    3. M_t = test-positive vines + detected vines (D_t)

    test_delay_years: results arrive delayed (handled by sim.py pending queue).
    Test costs are charged at the time of testing.

    Note: This policy returns TEST actions; the simulator applies sensitivity/specificity.
    Removal of test-positive vines happens in the next call after results are delivered
    (also handled by sim.py via the pending_tests queue).
    """
    if not observations:
        return []

    test_cost = econ_cfg.pcr_cost_per_vine if econ_cfg else 8.0
    removal_cost = econ_cfg.removal_cost_per_vine if econ_cfg else 10.0
    replant_cost = econ_cfg.replant_cost_per_vine if econ_cfg else 15.0
    r_test = cfg.test_radius_m

    detected_list = sorted(observations)
    detected_xy = layout.xy[np.array(detected_list)]
    tree = cKDTree(detected_xy)

    # Identify test candidates: planted vines within r_test of any detected vine
    planted_mask = np.isin(state, list(PLANTED_STATES))
    planted_ids = np.flatnonzero(planted_mask)
    planted_xy = layout.xy[planted_ids]
    dists, nearest_idx = tree.query(planted_xy, k=1)
    test_candidates = planted_ids[dists <= r_test + 1e-9]

    # Apply budget for testing
    test_actions = []
    spent = 0.0
    for vid in test_candidates:
        if budget is not None and spent + test_cost > budget:
            break
        test_actions.append(_make_test(
            int(vid), year, test_cost,
            f"targeted test: d(vine,nearest_detected)≤{r_test:.1f}m"
        ))
        spent += test_cost

    # Also remove originally detected vines (D_t) immediately
    remove_actions = []
    for vid in detected_list:
        if _removable(vid, state):
            if budget is None or spent + removal_cost <= budget:
                remove_actions.append(_make_remove(
                    int(vid), year, removal_cost,
                    "detected via visual/PCR survey (P5 direct removal)",
                    "P5_TARGETED_TEST",
                ))
                spent += removal_cost

    all_actions = test_actions + remove_actions
    all_actions += _replant_actions(state, cfg, year, replant_cost, removal_years)
    return all_actions


# ---------------------------------------------------------------------------
# P6: Replanting only (supporting action)
# ---------------------------------------------------------------------------

def p6_replant_only(
    observations: set[int],
    layout: VineyardLayout,
    state: np.ndarray,
    budget: float | None,
    year: int,
    cfg: PolicyConfig,
    rng: np.random.Generator,
    true_state: np.ndarray | None = None,
    removal_years: dict[int, int] | None = None,
    econ_cfg=None,
) -> list[Action]:
    """P6: Replanting only (no removal decisions).

    Replants removed positions after replant_delay_years.
    This is a supporting action, not a disease management intervention by itself.
    """
    replant_cost = econ_cfg.replant_cost_per_vine if econ_cfg else 15.0
    return _replant_actions(state, cfg, year, replant_cost, removal_years)


# ---------------------------------------------------------------------------
# Policy dispatch
# ---------------------------------------------------------------------------

POLICY_FN_MAP = {
    "P0_NO_ACTION": p0_no_action,
    "P1_INDIVIDUAL": p1_individual,
    "P2_NEIGHBOR": p2_neighbor,
    "P3_ROW": p3_row,
    "P4_ZONAL_CUSTOM": p4_zonal_custom,
    "P4_ZONAL_FLASCO": p4_zonal_flasco,
    "P5_TARGETED_TEST": p5_targeted_test,
    "P6_REPLANT_ONLY": p6_replant_only,
}


def get_policy_fn(intervention_type: str):
    """Return the policy function for the given intervention type string."""
    fn = POLICY_FN_MAP.get(str(intervention_type))
    if fn is None:
        raise ValueError(f"Unknown intervention type: {intervention_type!r}")
    return fn
