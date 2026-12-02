"""Tests for vineyard simulation: state machine, disease dynamics, determinism."""

from __future__ import annotations

import numpy as np
import pytest

from vineyard.config import VineyardConfig
from vineyard.economics import EconomicsConfig, compute_annual_economics, compute_npv
from vineyard.layout import build_layout
from vineyard.observed import observed_year
from vineyard.policies import p0_no_action, p2_neighbor
from vineyard.schemas import (
    DetectionSource, EconomicsConfig, PolicyConfig, SimConfig, SimMode,
    VineState, InterventionType,
)
from vineyard.sim import (
    S, E, I_PRE, I_SYM, I_ASYM, R, REPLANTED,
    make_initial_state, observe, run_one, simulate_many, average_snapshots,
)


@pytest.fixture
def layout():
    cfg = VineyardConfig()
    return build_layout(cfg)


@pytest.fixture
def small_layout():
    """Small 5x10 rectangle for fast tests."""
    cfg = VineyardConfig(layout="rectangle", n_rows=5, vines_per_row=10)
    return build_layout(cfg)


@pytest.fixture
def default_sim_cfg():
    return SimConfig(
        mode=SimMode.GRBV_PROPOSED,
        beta=0.5,
        mu=0.0,
        horizon_years=5,
        n_runs=3,
    )


@pytest.fixture
def default_econ_cfg():
    return EconomicsConfig()


@pytest.fixture
def default_policy_cfg():
    return PolicyConfig(intervention=InterventionType.P0_NO_ACTION)


# ---------------------------------------------------------------------------
# P0 baseline: no actions
# ---------------------------------------------------------------------------

def test_p0_returns_empty(small_layout):
    state = np.full(small_layout.n_vines, S)
    rng = np.random.default_rng(0)
    actions = p0_no_action(
        observations=set(), layout=small_layout, state=state, budget=None,
        year=0, cfg=PolicyConfig(intervention=InterventionType.P0_NO_ACTION),
        rng=rng,
    )
    assert actions == []


def test_p0_returns_empty_with_detections(small_layout):
    state = np.full(small_layout.n_vines, S)
    state[0] = I_SYM
    rng = np.random.default_rng(0)
    actions = p0_no_action(
        observations={0}, layout=small_layout, state=state, budget=1000.0,
        year=0, cfg=PolicyConfig(intervention=InterventionType.P0_NO_ACTION),
        rng=rng,
    )
    assert actions == []


# ---------------------------------------------------------------------------
# P2 neighbor roguing geometry
# ---------------------------------------------------------------------------

def test_p2_empty_detections_no_actions(small_layout):
    state = np.full(small_layout.n_vines, S)
    rng = np.random.default_rng(0)
    cfg = PolicyConfig(intervention=InterventionType.P2_NEIGHBOR, removal_radius_m=3.0)
    actions = p2_neighbor(
        observations=set(), layout=small_layout, state=state,
        budget=None, year=0, cfg=cfg, rng=rng,
    )
    assert actions == []


def test_p2_selects_within_radius(layout):
    """P2 must select all planted vines within r metres of a detected vine."""
    cfg_v = VineyardConfig()
    # vine 0 is at (row=0, pos=0); within-row spacing = 1.2 m
    # r=1.3 m should catch vine 0 and vine 1 (1.2 m away along row)
    state = np.full(layout.n_vines, S)
    state[0] = I_SYM
    rng = np.random.default_rng(0)
    r = 1.3  # just past 1.2 m within-row spacing
    cfg = PolicyConfig(intervention=InterventionType.P2_NEIGHBOR, removal_radius_m=r, replant=False)
    actions = p2_neighbor(
        observations={0}, layout=layout, state=state,
        budget=None, year=0, cfg=cfg, rng=rng,
    )
    removed_ids = {a.vine_id for a in actions}
    # vine 1 is 1.2 m from vine 0 → should be selected
    assert 0 in removed_ids, "Detected vine itself should be in removal set"
    assert 1 in removed_ids, "Adjacent vine (1.2m away) should be within r=1.3m"


def test_p2_reason_includes_distance(layout):
    """P2 action reason must include the actual distance in metres."""
    state = np.full(layout.n_vines, S)
    state[0] = I_SYM
    rng = np.random.default_rng(0)
    cfg = PolicyConfig(intervention=InterventionType.P2_NEIGHBOR, removal_radius_m=3.0, replant=False)
    actions = p2_neighbor(
        observations={0}, layout=layout, state=state,
        budget=None, year=0, cfg=cfg, rng=rng,
    )
    for a in actions:
        assert "m" in a.reason, f"Action reason should include distance in metres: {a.reason}"
        assert "≤" in a.reason or "<=" in a.reason, f"Action reason should include comparison: {a.reason}"


def test_p2_deduplicates_overlapping_neighborhoods(small_layout):
    """When two detected vines both select the same neighbor, it should only appear once."""
    # vine 0 and vine 1 are adjacent; both detect same neighbor
    state = np.full(small_layout.n_vines, S)
    state[0] = I_SYM
    state[1] = I_SYM
    rng = np.random.default_rng(0)
    cfg = PolicyConfig(intervention=InterventionType.P2_NEIGHBOR, removal_radius_m=2.5, replant=False)
    actions = p2_neighbor(
        observations={0, 1}, layout=small_layout, state=state,
        budget=None, year=0, cfg=cfg, rng=rng,
    )
    removed_ids = [a.vine_id for a in actions]
    assert len(removed_ids) == len(set(removed_ids)), "Duplicate vine IDs in removal set"


# ---------------------------------------------------------------------------
# State machine invariants
# ---------------------------------------------------------------------------

def test_removed_vine_cannot_be_reremoved(small_layout, default_econ_cfg):
    """R state vine must not appear in removal actions."""
    state = np.full(small_layout.n_vines, S)
    state[0] = R  # already removed
    state[1] = I_SYM  # detected
    rng = np.random.default_rng(0)
    cfg = PolicyConfig(intervention=InterventionType.P2_NEIGHBOR, removal_radius_m=5.0, replant=False)
    actions = p2_neighbor(
        observations={1}, layout=small_layout, state=state,
        budget=None, year=0, cfg=cfg, rng=rng, econ_cfg=default_econ_cfg,
    )
    removed_ids = {a.vine_id for a in actions}
    assert 0 not in removed_ids, "Vine already in state R must not be re-removed"


def test_removed_vine_no_transmission(small_layout, default_sim_cfg, default_econ_cfg):
    """Block of all R vines should produce no new infections (zero transmission)."""
    state = np.full(small_layout.n_vines, R)  # all removed

    cfg = PolicyConfig(
        intervention=InterventionType.P0_NO_ACTION,
        replant=False,
    )
    sim_cfg = SimConfig(
        mode=SimMode.GRBV_PROPOSED,
        beta=1.0,  # high transmission — but no planted vines
        mu=0.0,
        horizon_years=5,
        n_runs=1,
    )

    rng = np.random.default_rng(42)
    snaps, summary = run_one(
        layout=small_layout,
        initial_state=state,
        policy_fn=p0_no_action,
        policy_cfg=cfg,
        sim_cfg=sim_cfg,
        econ_cfg=default_econ_cfg,
        rng=rng,
        seed=42,
    )
    assert summary.final_ever_infected == 0, "No infections possible in all-R vineyard"


def test_zero_beta_no_endogenous_infection(small_layout, default_econ_cfg):
    """With beta=0 and mu=0, no new infections should occur."""
    state = np.full(small_layout.n_vines, S)
    state[0] = I_SYM  # one source, but beta=0

    sim_cfg = SimConfig(
        mode=SimMode.GRBV_PROPOSED,
        beta=0.0,
        mu=0.0,
        horizon_years=5,
        n_runs=1,
    )
    cfg = PolicyConfig(intervention=InterventionType.P0_NO_ACTION, replant=False)
    rng = np.random.default_rng(0)
    snaps, summary = run_one(
        layout=small_layout,
        initial_state=state,
        policy_fn=p0_no_action,
        policy_cfg=cfg,
        sim_cfg=sim_cfg,
        econ_cfg=default_econ_cfg,
        rng=rng,
        seed=0,
    )
    # Only the initial I_SYM vine should ever be counted
    assert summary.final_ever_infected <= 1, "Zero beta should produce no new endogenous infections"


# ---------------------------------------------------------------------------
# Determinism
# ---------------------------------------------------------------------------

def test_deterministic_seed(small_layout, default_sim_cfg, default_econ_cfg):
    """Same seed must produce identical results."""
    state = np.full(small_layout.n_vines, S)
    state[0] = I_SYM
    cfg = PolicyConfig(intervention=InterventionType.P0_NO_ACTION, replant=False)

    rng1 = np.random.default_rng(42)
    snaps1, sum1 = run_one(small_layout, state, p0_no_action, cfg,
                           default_sim_cfg, default_econ_cfg, rng1, 42)
    rng2 = np.random.default_rng(42)
    snaps2, sum2 = run_one(small_layout, state, p0_no_action, cfg,
                           default_sim_cfg, default_econ_cfg, rng2, 42)

    assert sum1.final_ever_infected == sum2.final_ever_infected
    assert sum1.total_npv == sum2.total_npv


# ---------------------------------------------------------------------------
# Economics
# ---------------------------------------------------------------------------

def test_npv_hand_calculation():
    """NPV of [100, 100] at r=10% should equal 100 + 100/1.1 = 190.909..."""
    result = compute_npv([100.0, 100.0], discount_rate=0.10)
    expected = 100.0 + 100.0 / 1.1
    assert abs(result - expected) < 1e-6, f"NPV mismatch: {result} vs {expected}"


def test_npv_zero_cashflows():
    result = compute_npv([0.0, 0.0, 0.0], discount_rate=0.04)
    assert result == 0.0


def test_npv_single_cashflow():
    # Only year 0: no discounting
    result = compute_npv([500.0], discount_rate=0.05)
    assert result == 500.0


def test_no_double_count_removed_vine(small_layout):
    """Removed vine should not contribute to revenue."""
    state = np.full(small_layout.n_vines, S)
    state[0] = R
    vine_age = np.full(small_layout.n_vines, 10.0)
    econ = EconomicsConfig()
    result = compute_annual_economics(
        state=state, layout=small_layout, actions=[], test_results=[],
        cfg=econ, year=0, vine_age=vine_age,
    )
    # Revenue per planted vine = yield * price * age_factor
    n_planted = small_layout.n_vines - 1  # one removed
    max_rev = n_planted * econ.yield_kg_per_vine_year * econ.price_per_kg
    assert result["revenue"] <= max_rev + 1e-9, "Removed vine must not contribute to revenue"
    assert result["revenue"] >= 0.0


def test_budget_enforcement(small_layout, default_econ_cfg):
    """Actions must not exceed annual_budget."""
    state = np.full(small_layout.n_vines, I_SYM)  # all infected
    rng = np.random.default_rng(0)
    cost_per_vine = default_econ_cfg.removal_cost_per_vine
    budget = cost_per_vine * 3  # only 3 vines worth

    cfg = PolicyConfig(
        intervention=InterventionType.P2_NEIGHBOR,
        removal_radius_m=50.0,  # would catch everything
        annual_budget=budget,
        replant=False,
    )
    from vineyard.policies import p2_neighbor as p2
    actions = p2(
        observations=set(range(small_layout.n_vines)),
        layout=small_layout, state=state,
        budget=budget, year=0, cfg=cfg, rng=rng,
        econ_cfg=default_econ_cfg,
    )
    total_cost = sum(a.cost for a in actions)
    assert total_cost <= budget + 1e-9, f"Actions exceeded budget: {total_cost} > {budget}"


# ---------------------------------------------------------------------------
# Observation
# ---------------------------------------------------------------------------

def test_oracle_sees_all_infected(small_layout):
    state = np.full(small_layout.n_vines, S)
    state[0] = E
    state[1] = I_PRE
    state[2] = I_SYM
    state[3] = I_ASYM
    rng = np.random.default_rng(0)
    detected = observe(state, rng, DetectionSource.ORACLE, p_detect_visual=0.8, pcr_sensitivity=0.9)
    assert 0 in detected, "Oracle should detect latent vine"
    assert 1 in detected, "Oracle should detect I_PRE vine"
    assert 2 in detected, "Oracle should detect I_SYM vine"
    assert 3 in detected, "Oracle should detect I_ASYM vine"


def test_visual_only_sees_symptomatic(small_layout):
    state = np.full(small_layout.n_vines, S)
    state[0] = E
    state[1] = I_PRE
    state[2] = I_SYM
    state[3] = I_ASYM
    rng = np.random.default_rng(0)
    # With p_detect=1.0, all symptomatic should be detected
    detected = observe(state, rng, DetectionSource.VISUAL, p_detect_visual=1.0, pcr_sensitivity=0.9)
    assert 0 not in detected, "Visual should not detect latent vine"
    assert 1 not in detected, "Visual should not detect I_PRE vine"
    assert 2 in detected, "Visual should detect I_SYM vine (p_detect=1.0)"
    assert 3 not in detected, "Visual should not detect I_ASYM vine"


def test_simulate_many_returns_correct_count(small_layout, default_econ_cfg):
    state = np.full(small_layout.n_vines, S)
    state[0] = I_SYM
    sim_cfg = SimConfig(mode=SimMode.GRBV_PROPOSED, beta=0.0, mu=0.0, horizon_years=3, n_runs=5)
    cfg = PolicyConfig(intervention=InterventionType.P0_NO_ACTION, replant=False)

    all_snaps, summaries = simulate_many(
        layout=small_layout, initial_state=state,
        policy_fn=p0_no_action, policy_cfg=cfg,
        sim_cfg=sim_cfg, econ_cfg=default_econ_cfg,
        n_runs=5, base_seed=0,
    )
    assert len(all_snaps) == 5
    assert len(summaries) == 5
    for snaps in all_snaps:
        assert len(snaps) == 3  # horizon_years=3
