"""Tests for all vineyard intervention policies P0–P6."""

from __future__ import annotations

import numpy as np
import pytest

from vineyard.config import VineyardConfig
from vineyard.economics import EconomicsConfig
from vineyard.layout import build_layout
from vineyard.policies import (
    p0_no_action, p1_individual, p2_neighbor, p3_row,
    p4_zonal_custom, p4_zonal_flasco, p5_targeted_test, p6_replant_only,
    get_policy_fn, FLASCO_PRESETS_STATUS,
)
from vineyard.schemas import (
    ActionType, DetectionSource, EconomicsConfig, InterventionType, PolicyConfig, VineState,
)
from vineyard.sim import S, E, I_PRE, I_SYM, I_ASYM, R, REPLANTED


@pytest.fixture
def small_layout():
    cfg = VineyardConfig(layout="rectangle", n_rows=5, vines_per_row=10)
    return build_layout(cfg)


@pytest.fixture
def econ():
    return EconomicsConfig()


@pytest.fixture
def rng():
    return np.random.default_rng(42)


# ---------------------------------------------------------------------------
# P0 No Action
# ---------------------------------------------------------------------------

def test_p0_always_empty(small_layout, rng, econ):
    state = np.full(small_layout.n_vines, I_SYM)
    cfg = PolicyConfig(intervention=InterventionType.P0_NO_ACTION)
    actions = p0_no_action({0, 1, 2}, small_layout, state, 1000.0, 0, cfg, rng, econ_cfg=econ)
    assert actions == []


# ---------------------------------------------------------------------------
# P1 Individual roguing
# ---------------------------------------------------------------------------

def test_p1_removes_all_detected(small_layout, rng, econ):
    state = np.full(small_layout.n_vines, S)
    state[0] = I_SYM; state[1] = I_SYM
    cfg = PolicyConfig(intervention=InterventionType.P1_INDIVIDUAL, replant=False)
    actions = p1_individual({0, 1}, small_layout, state, None, 0, cfg, rng, econ_cfg=econ)
    removed = {a.vine_id for a in actions if a.action == ActionType.REMOVE}
    assert removed == {0, 1}


def test_p1_budget_skip_rule(small_layout, econ):
    state = np.full(small_layout.n_vines, S)
    for i in range(5): state[i] = I_SYM
    rng = np.random.default_rng(0)
    cost = econ.removal_cost_per_vine
    budget = cost * 1.5  # only 1 vine fits
    cfg = PolicyConfig(
        intervention=InterventionType.P1_INDIVIDUAL,
        budget_shortfall_rule="skip",
        replant=False,
    )
    actions = p1_individual({0, 1, 2, 3, 4}, small_layout, state, budget, 0, cfg, rng, econ_cfg=econ)
    assert actions == [], "skip rule: no actions if budget can't cover all"


def test_p1_does_not_remove_already_removed(small_layout, rng, econ):
    state = np.full(small_layout.n_vines, S)
    state[0] = R  # already removed
    cfg = PolicyConfig(intervention=InterventionType.P1_INDIVIDUAL, replant=False)
    actions = p1_individual({0}, small_layout, state, None, 0, cfg, rng, econ_cfg=econ)
    removed = {a.vine_id for a in actions if a.action == ActionType.REMOVE}
    assert 0 not in removed, "Already-R vine must not be re-removed"


# ---------------------------------------------------------------------------
# P2 Neighbor roguing
# ---------------------------------------------------------------------------

def test_p2_no_detections_no_actions(small_layout, rng, econ):
    state = np.full(small_layout.n_vines, S)
    cfg = PolicyConfig(intervention=InterventionType.P2_NEIGHBOR, removal_radius_m=5.0, replant=False)
    actions = p2_neighbor(set(), small_layout, state, None, 0, cfg, rng, econ_cfg=econ)
    assert actions == []


def test_p2_all_actions_have_remove_type(small_layout, econ):
    state = np.full(small_layout.n_vines, S)
    state[0] = I_SYM
    rng = np.random.default_rng(0)
    cfg = PolicyConfig(intervention=InterventionType.P2_NEIGHBOR, removal_radius_m=3.0, replant=False)
    actions = p2_neighbor({0}, small_layout, state, None, 0, cfg, rng, econ_cfg=econ)
    for a in actions:
        assert a.action == ActionType.REMOVE
        assert a.vine_id >= 0
        assert a.cost > 0


def test_p2_respects_actual_distances(small_layout, econ):
    """With r=1.0m and within_row_m=1.2m, no same-row neighbours should be selected (1.2 > 1.0)."""
    state = np.full(small_layout.n_vines, S)
    state[0] = I_SYM  # vine at (row=0, pos=0)
    rng = np.random.default_rng(0)
    r = 1.0
    cfg = PolicyConfig(intervention=InterventionType.P2_NEIGHBOR, removal_radius_m=r, replant=False)
    actions = p2_neighbor({0}, small_layout, state, None, 0, cfg, rng, econ_cfg=econ)
    removed = {a.vine_id for a in actions}
    # vine 1 is at pos=1, distance=1.2 m; must NOT be selected with r=1.0
    # (the detected vine 0 itself should be selected since d(0,0)=0 ≤ 1.0)
    assert 0 in removed, "Detected vine itself should be in removal set"
    assert 1 not in removed, f"Vine 1 at 1.2m should not be within r={r}m"


# ---------------------------------------------------------------------------
# P3 Row roguing
# ---------------------------------------------------------------------------

def test_p3_no_detections_no_actions(small_layout, rng, econ):
    state = np.full(small_layout.n_vines, S)
    cfg = PolicyConfig(intervention=InterventionType.P3_ROW, row_k=2, replant=False)
    actions = p3_row(set(), small_layout, state, None, 0, cfg, rng, econ_cfg=econ)
    assert actions == []


def test_p3_respects_k(small_layout, econ):
    """k=1 should select vine at detected position and 1 each side."""
    state = np.full(small_layout.n_vines, S)
    # vine at row=0, pos=5 (vine_number[0, 5])
    vine_number = small_layout.vine_number
    det_vid = int(vine_number[0, 5])
    state[det_vid] = I_SYM
    rng = np.random.default_rng(0)
    cfg = PolicyConfig(intervention=InterventionType.P3_ROW, row_k=1, replant=False)
    actions = p3_row({det_vid}, small_layout, state, None, 0, cfg, rng, econ_cfg=econ)
    removed = {a.vine_id for a in actions}
    # Should include pos 4, 5, 6
    for pos in [4, 5, 6]:
        vid = int(vine_number[0, pos])
        assert vid in removed, f"Row k=1: pos {pos} should be in removal set"
    # pos 3 and 7 should NOT be in set
    for pos in [3, 7]:
        vid = int(vine_number[0, pos])
        assert vid not in removed, f"Row k=1: pos {pos} should NOT be in removal set"


def test_p3_respects_row_boundary(small_layout, econ):
    """Row roguing should not go past the end of the row."""
    vine_number = small_layout.vine_number
    # vine at row=0, pos=0 (leftmost)
    det_vid = int(vine_number[0, 0])
    state = np.full(small_layout.n_vines, S)
    state[det_vid] = I_SYM
    rng = np.random.default_rng(0)
    cfg = PolicyConfig(intervention=InterventionType.P3_ROW, row_k=5, replant=False)
    actions = p3_row({det_vid}, small_layout, state, None, 0, cfg, rng, econ_cfg=econ)
    for a in actions:
        assert a.vine_id >= 0
        assert a.vine_id < small_layout.n_vines


# ---------------------------------------------------------------------------
# P4i Zonal roguing
# ---------------------------------------------------------------------------

def test_p4_custom_no_detections_no_removal(small_layout, rng, econ):
    state = np.full(small_layout.n_vines, S)
    cfg = PolicyConfig(
        intervention=InterventionType.P4_ZONAL_CUSTOM,
        zone_rows=2, zone_pos=5, zone_threshold=0.1, replant=False,
    )
    actions = p4_zonal_custom(set(), small_layout, state, None, 0, cfg, rng, econ_cfg=econ)
    removed = {a.vine_id for a in actions if a.action == ActionType.REMOVE}
    assert len(removed) == 0


def test_p4_custom_above_threshold_removes_zone(small_layout, econ):
    """With high enough prevalence in a zone, all vines in that zone are removed."""
    state = np.full(small_layout.n_vines, S)
    vine_number = small_layout.vine_number
    # Mark all vines in zone (rows 0-1, pos 0-4) as infected
    infected_ids = set()
    for r in range(2):
        for p in range(5):
            vid = int(vine_number[r, p])
            if vid >= 0:
                state[vid] = I_SYM
                infected_ids.add(vid)

    rng = np.random.default_rng(0)
    cfg = PolicyConfig(
        intervention=InterventionType.P4_ZONAL_CUSTOM,
        zone_rows=2, zone_pos=5, zone_threshold=0.5, replant=False,
    )
    actions = p4_zonal_custom(infected_ids, small_layout, state, None, 0, cfg, rng, econ_cfg=econ)
    removed = {a.vine_id for a in actions if a.action == ActionType.REMOVE}
    # All vines in that zone should be in removed
    for vid in infected_ids:
        assert vid in removed, f"Zone vine {vid} should be removed when prevalence=100%"


# ---------------------------------------------------------------------------
# P4ii Flasco presets — PENDING
# ---------------------------------------------------------------------------

def test_p4_flasco_raises_not_implemented(small_layout, rng, econ):
    state = np.full(small_layout.n_vines, S)
    cfg = PolicyConfig(intervention=InterventionType.P4_ZONAL_FLASCO)
    with pytest.raises(NotImplementedError) as exc_info:
        p4_zonal_flasco({0}, small_layout, state, None, 0, cfg, rng, econ_cfg=econ)
    assert "PENDING" in str(exc_info.value)


# ---------------------------------------------------------------------------
# P5 Targeted testing
# ---------------------------------------------------------------------------

def test_p5_generates_test_actions(small_layout, econ):
    state = np.full(small_layout.n_vines, S)
    state[0] = I_SYM
    state[1] = S  # nearby
    rng = np.random.default_rng(0)
    cfg = PolicyConfig(
        intervention=InterventionType.P5_TARGETED_TEST,
        test_radius_m=5.0, test_sensitivity=0.9, test_specificity=0.99,
        replant=False,
    )
    actions = p5_targeted_test({0}, small_layout, state, None, 0, cfg, rng, econ_cfg=econ)
    test_actions = [a for a in actions if a.action == ActionType.TEST]
    assert len(test_actions) > 0, "P5 should generate TEST actions for nearby vines"


def test_p5_no_detections_no_actions(small_layout, econ):
    state = np.full(small_layout.n_vines, S)
    rng = np.random.default_rng(0)
    cfg = PolicyConfig(
        intervention=InterventionType.P5_TARGETED_TEST,
        test_radius_m=5.0, replant=False,
    )
    actions = p5_targeted_test(set(), small_layout, state, None, 0, cfg, rng, econ_cfg=econ)
    assert actions == []


# ---------------------------------------------------------------------------
# P6 Replanting
# ---------------------------------------------------------------------------

def test_p6_replants_removed_vines(small_layout, econ):
    state = np.full(small_layout.n_vines, S)
    state[0] = R; state[1] = R
    rng = np.random.default_rng(0)
    cfg = PolicyConfig(
        intervention=InterventionType.P6_REPLANT_ONLY,
        replant=True, replant_delay_years=0,
    )
    removal_years = {0: 0, 1: 0}
    actions = p6_replant_only(set(), small_layout, state, None, 1, cfg, rng,
                              removal_years=removal_years, econ_cfg=econ)
    replanted = {a.vine_id for a in actions if a.action == ActionType.REPLANT}
    assert 0 in replanted
    assert 1 in replanted


def test_p6_respects_delay(small_layout, econ):
    state = np.full(small_layout.n_vines, S)
    state[0] = R
    rng = np.random.default_rng(0)
    cfg = PolicyConfig(
        intervention=InterventionType.P6_REPLANT_ONLY,
        replant=True, replant_delay_years=3,
    )
    # Removed in year 0, checking in year 1 — delay=3, so should NOT replant yet
    removal_years = {0: 0}
    actions = p6_replant_only(set(), small_layout, state, None, 1, cfg, rng,
                              removal_years=removal_years, econ_cfg=econ)
    replanted = {a.vine_id for a in actions if a.action == ActionType.REPLANT}
    assert 0 not in replanted, "Vine removed in year 0 should not be replanted until year 3"


# ---------------------------------------------------------------------------
# get_policy_fn dispatch
# ---------------------------------------------------------------------------

def test_get_policy_fn_all_interventions():
    for it in [
        "P0_NO_ACTION", "P1_INDIVIDUAL", "P2_NEIGHBOR", "P3_ROW",
        "P4_ZONAL_CUSTOM", "P4_ZONAL_FLASCO", "P5_TARGETED_TEST", "P6_REPLANT_ONLY",
    ]:
        fn = get_policy_fn(it)
        assert callable(fn)


def test_get_policy_fn_unknown_raises():
    with pytest.raises(ValueError):
        get_policy_fn("P99_FAKE")
