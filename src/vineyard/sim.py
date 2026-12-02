"""Annual-step stochastic SEIRS simulator for vineyard GRBV management research.

IMPORTANT SCIENTIFIC CAVEAT: This simulator uses HYPOTHETICAL/unvalidated parameters.
It is a research prototype, NOT a validated GRBV forecast. The proposed hazard model
is a research hypothesis; parameters are NOT calibrated to field data. See SimConfig
for source tags on every parameter.

Two simulation modes:
  GRBV_PROPOSED  — proposed spatial hazard with exponential/power kernel (Part 3+)
  LEGACY_COVID   — the validated students-in-rows COVID formula (Part 2, legacy)

Annual event order (documented; must not be reordered without updating tests):
  1. Observe: generate detected set from true state using selected detection source
  2. Policy decides proposed actions using ONLY observations (no true-state access)
  3. Apply tests → test results (sensitivity/specificity, possible delay)
  4. Apply removals (validate, budget-check) → state R
  5. Apply scheduled replants → state REPLANTED
  6. Evolve disease: infection draws, latency progression, symptom assignment
  7. Calculate annual economics
  8. Record YearSnapshot
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Callable

import numpy as np
from scipy import sparse
from scipy.signal import fftconvolve

from .config import VineyardConfig
from .economics import EconomicsConfig, compute_annual_economics
from .grid import build_kernel
from .layout import VineyardLayout, build_layout
from .observed import observed_year
from .schemas import (
    Action, ActionType, DetectionSource, EconomicsConfig, PolicyConfig,
    RunSummary, SimConfig, SimMode, TestResult, VineState, YearSnapshot,
)

# ---------------------------------------------------------------------------
# State integer aliases (match VineState enum)
# ---------------------------------------------------------------------------
S = int(VineState.S)
E = int(VineState.E)
I_PRE = int(VineState.I_PRE)
I_SYM = int(VineState.I_SYM)
I_ASYM = int(VineState.I_ASYM)
R = int(VineState.R)
REPLANTED = int(VineState.REPLANTED)

INFECTIOUS = {I_PRE, I_SYM, I_ASYM}
PLANTED = {S, E, I_PRE, I_SYM, I_ASYM, REPLANTED}  # R is removed


# ---------------------------------------------------------------------------
# Observation
# ---------------------------------------------------------------------------

def observe(
    state: np.ndarray,
    rng: np.random.Generator,
    detection_source: DetectionSource,
    p_detect_visual: float,
    pcr_sensitivity: float,
) -> set[int]:
    """Return vine_ids of currently detected infected vines.

    Visual: I_SYM detected with probability p_detect_visual (source: HYPOTHETICAL).
    PCR: I_PRE, I_SYM, I_ASYM detected with pcr_sensitivity (source: HYPOTHETICAL).
    Oracle: all truly infected (E, I_PRE, I_SYM, I_ASYM) — research upper bound only.
    """
    n = len(state)
    if detection_source == DetectionSource.VISUAL:
        symptomatic = np.flatnonzero(state == I_SYM)
        detected = symptomatic[rng.random(len(symptomatic)) < p_detect_visual]
        return set(detected.tolist())
    elif detection_source == DetectionSource.PCR:
        pcr_eligible = np.flatnonzero(np.isin(state, [I_PRE, I_SYM, I_ASYM]))
        detected = pcr_eligible[rng.random(len(pcr_eligible)) < pcr_sensitivity]
        return set(detected.tolist())
    elif detection_source == DetectionSource.ORACLE:
        return set(np.flatnonzero(np.isin(state, [E, I_PRE, I_SYM, I_ASYM])).tolist())
    else:
        raise ValueError(f"Unknown detection source: {detection_source}")


# ---------------------------------------------------------------------------
# Disease kernel for GRBV_PROPOSED mode
# ---------------------------------------------------------------------------

def build_transmission_matrix(
    layout: VineyardLayout,
    sim_cfg: SimConfig,
) -> sparse.csr_matrix:
    """Sparse (n_vines, n_vines) matrix where entry (i,j) = β * K(d_ij) for GRBV_PROPOSED mode.

    Uses the normalized exponential/power kernel from grid.py.
    K sums to 1 over the neighbourhood; matrix is asymmetric only at block edges.
    Source: HYPOTHETICAL proposed GRBV model — not established biology.
    """
    vcfg = VineyardConfig(
        layout="flasco",
        within_row_spacing_m=layout.within_row_m,
        between_row_spacing_m=layout.between_row_m,
        beta=sim_cfg.beta,
        kernel=sim_cfg.kernel,
        alpha=sim_cfg.alpha,
        kernel_power=sim_cfg.kernel_power,
        local_cutoff_m=sim_cfg.local_cutoff_m,
        p_global=sim_cfg.p_global,
    )
    kernel = build_kernel(vcfg)  # 2D array over [row_lag, pos_lag]

    # Build sparse matrix via fftconvolve over grid positions
    n = layout.n_vines
    planted = layout.planted
    vine_number = layout.vine_number
    n_rows, n_pos = planted.shape

    # Build via lag iteration (same approach as layout.neighbor_distances)
    from .layout import lag_distances, within
    d = lag_distances(sim_cfg.local_cutoff_m, layout.within_row_m, layout.between_row_m)
    max_dr, max_dp = d.shape[0] // 2, d.shape[1] // 2

    src_list, dst_list, val_list = [], [], []
    for dr in range(-max_dr, max_dr + 1):
        for dp in range(-max_dp, max_dp + 1):
            lag_d = d[dr + max_dr, dp + max_dp]
            if lag_d == 0 or not within(lag_d, sim_cfg.local_cutoff_m):
                continue
            k_val = kernel[dr + max_dr, dp + max_dp]
            if k_val == 0:
                continue
            rp = layout.row_pos[:, 0] + dr
            pp = layout.row_pos[:, 1] + dp
            ok = (rp >= 0) & (rp < n_rows) & (pp >= 0) & (pp < n_pos)
            i = np.flatnonzero(ok)
            j = vine_number[rp[ok], pp[ok]]
            valid = j >= 0
            i, j = i[valid], j[valid]
            # (i is destination, j is source): vine j's infection contributes to vine i
            src_list.append(j)
            dst_list.append(i)
            val_list.append(np.full(len(i), k_val * sim_cfg.beta))

    if src_list:
        data = np.concatenate(val_list)
        ij = (np.concatenate(dst_list), np.concatenate(src_list))
    else:
        data, ij = np.array([]), (np.array([], dtype=int), np.array([], dtype=int))
    return sparse.csr_matrix((data, ij), shape=(n, n))


# ---------------------------------------------------------------------------
# Single-run simulation
# ---------------------------------------------------------------------------

def run_one(
    layout: VineyardLayout,
    initial_state: np.ndarray,
    policy_fn: Callable,
    policy_cfg: PolicyConfig,
    sim_cfg: SimConfig,
    econ_cfg: EconomicsConfig,
    rng: np.random.Generator,
    seed: int,
) -> tuple[list[YearSnapshot], RunSummary]:
    """Run one stochastic replicate; return (snapshots, summary).

    Parameters
    ----------
    initial_state : (n_vines,) int array of VineState values
    policy_fn : callable(observations, layout, state, budget, year, cfg, rng, true_state) -> list[Action]
    """
    n = layout.n_vines
    state = initial_state.copy()
    xy = layout.xy  # (n_vines, 2) in metres

    # Per-vine age tracking (years since planting; replanted vines reset to 0)
    vine_age = np.full(n, econ_cfg.vine_age_at_start, dtype=float)

    # Latency budget: how many years remaining in latent period (drawn at infection)
    latency_remaining = np.zeros(n, dtype=float)  # only valid when state == E

    # Symptom type: 0=will be symptomatic, 1=will be asymptomatic (drawn at infection)
    is_asym = np.zeros(n, dtype=bool)

    # PCR detectability: years until PCR-detectable from infection (drawn at infection)
    # Vine is I_PRE after presym_pcr_years, I_SYM or I_ASYM after latency_years
    pcr_remaining = np.zeros(n, dtype=float)

    # Tracking for REPLANTED vines: years since replanting (for yield ramp)
    replant_age = np.zeros(n, dtype=float)

    # Queued test results: {vine_id: (true_state, result, cost, deliver_year)}
    pending_tests: dict[int, tuple[VineState, str, float, int]] = {}

    # Removal year tracking for replant delay
    removal_year: dict[int, int] = {}

    # Pre-compute transmission matrix for GRBV_PROPOSED mode
    if sim_cfg.mode == SimMode.GRBV_PROPOSED:
        trans_mat = build_transmission_matrix(layout, sim_cfg)
    else:
        trans_mat = None

    # For legacy COVID mode, import students simulator
    if sim_cfg.mode == SimMode.LEGACY_COVID:
        from .students import simulate as _legacy_simulate
        from .students import neighbor_matrix
        from school.params import PRIMARY
        _legacy_neighbors = neighbor_matrix(layout, sim_cfg.local_cutoff_m)

    ever_infected = set(np.flatnonzero(np.isin(state, [E, I_PRE, I_SYM, I_ASYM])).tolist())
    snapshots: list[YearSnapshot] = []

    for year in range(sim_cfg.horizon_years):
        prev_state = state.copy()

        # ---- Step 1: Observe ----
        detected = observe(
            state, rng,
            policy_cfg.detection_source,
            sim_cfg.p_detect_visual,
            sim_cfg.pcr_sensitivity if hasattr(sim_cfg, 'pcr_sensitivity') else 0.9,
        )
        # Deliver pending test results
        newly_delivered: list[TestResult] = []
        for vid in list(pending_tests.keys()):
            ts, res, cost, deliver_yr = pending_tests[vid]
            if year >= deliver_yr:
                newly_delivered.append(TestResult(
                    vine_id=vid, year=year, true_state=ts, result=res, cost=cost
                ))
                del pending_tests[vid]
                if res == "positive":
                    detected.add(vid)

        # ---- Step 2: Policy decides actions ----
        budget = policy_cfg.annual_budget
        if year % policy_cfg.inspect_frequency_years != 0:
            detected = set()  # no inspection this year

        proposed_actions = policy_fn(
            observations=detected,
            layout=layout,
            state=state,
            budget=budget,
            year=year,
            cfg=policy_cfg,
            rng=rng,
            true_state=state if policy_cfg.detection_source == DetectionSource.ORACLE else None,
        )

        # ---- Step 3: Apply tests ----
        test_results: list[TestResult] = list(newly_delivered)
        test_actions = [a for a in proposed_actions if a.action == ActionType.TEST]
        for a in test_actions:
            vid = a.vine_id
            if state[vid] in (R,):
                continue
            true_s = VineState(state[vid])
            is_truly_infected = state[vid] in (E, I_PRE, I_SYM, I_ASYM)
            if is_truly_infected:
                result = "positive" if rng.random() < policy_cfg.test_sensitivity else "negative"
            else:
                result = "negative" if rng.random() < policy_cfg.test_specificity else "positive"
            delay_yr = int(np.ceil(policy_cfg.test_delay_years))
            if delay_yr <= 0:
                test_results.append(TestResult(
                    vine_id=vid, year=year, true_state=true_s, result=result, cost=a.cost
                ))
                if result == "positive":
                    detected.add(vid)
            else:
                pending_tests[vid] = (true_s, result, a.cost, year + delay_yr)

        # ---- Step 4: Apply removals ----
        remove_actions = [a for a in proposed_actions if a.action == ActionType.REMOVE]
        applied_removals: list[Action] = []
        spent = 0.0
        already_removed = set()
        for a in remove_actions:
            vid = a.vine_id
            if vid in already_removed:
                continue
            if state[vid] == R:
                continue  # already removed
            if budget is not None and spent + a.cost > budget:
                continue  # over budget
            state[vid] = R
            removal_year[vid] = year
            vine_age[vid] = 0.0
            spent += a.cost
            already_removed.add(vid)
            applied_removals.append(a)

        # ---- Step 5: Apply scheduled replants ----
        replant_actions = [a for a in proposed_actions if a.action == ActionType.REPLANT]
        applied_replants: list[Action] = []
        for a in replant_actions:
            vid = a.vine_id
            if state[vid] != R:
                continue
            removed_yr = removal_year.get(vid, 0)
            if year - removed_yr < policy_cfg.replant_delay_years:
                continue
            if budget is not None and spent + a.cost > budget:
                continue
            state[vid] = REPLANTED
            vine_age[vid] = 0.0
            replant_age[vid] = 0.0
            spent += a.cost
            applied_replants.append(a)
            # Fresh replant may arrive infected (source: HYPOTHETICAL)
            if sim_cfg.infected_replant_frac > 0 and rng.random() < sim_cfg.infected_replant_frac:
                state[vid] = E
                lat = rng.gamma(1 / sim_cfg.latency_years_cv**2,
                                sim_cfg.latency_years_mean * sim_cfg.latency_years_cv**2)
                latency_remaining[vid] = lat
                pcr_remaining[vid] = max(0, lat - sim_cfg.presym_pcr_years)
                is_asym[vid] = rng.random() < sim_cfg.asym_fraction
                ever_infected.add(vid)

        all_actions = applied_removals + applied_replants + test_actions

        # ---- Step 6: Evolve disease ----
        if sim_cfg.mode == SimMode.GRBV_PROPOSED:
            _evolve_grbv(state, trans_mat, sim_cfg, rng, latency_remaining,
                         pcr_remaining, is_asym, ever_infected)
        else:
            _evolve_legacy(state, _legacy_neighbors, sim_cfg, rng, latency_remaining,
                           pcr_remaining, is_asym, ever_infected)

        # Advance vine ages
        planted_mask = np.isin(state, list(PLANTED))
        vine_age[planted_mask] += 1.0
        replanted_mask = state == REPLANTED
        replant_age[replanted_mask] += 1.0

        # ---- Step 7: Annual economics ----
        econ = compute_annual_economics(
            state=state,
            layout=layout,
            actions=all_actions,
            test_results=test_results,
            cfg=econ_cfg,
            year=year,
            vine_age=vine_age,
        )
        discount_factor = 1.0 / (1 + econ_cfg.discount_rate) ** year
        dcf = econ["net_cash_flow"] * discount_factor

        # ---- Step 8: Snapshot ----
        state_changes = {
            int(vid): int(state[vid])
            for vid in range(n)
            if state[vid] != prev_state[vid]
        }
        snap = YearSnapshot(
            year=year,
            n_susceptible=int((state == S).sum()),
            n_latent=int((state == E).sum()),
            n_infectious_pre=int((state == I_PRE).sum()),
            n_infectious_sym=int((state == I_SYM).sum()),
            n_infectious_asym=int((state == I_ASYM).sum()),
            n_removed=int((state == R).sum()),
            n_replanted=int((state == REPLANTED).sum()),
            n_ever_infected=len(ever_infected),
            n_symptomatic_known=len(detected),
            state_changes=state_changes,
            actions=all_actions,
            test_results=test_results,
            revenue=econ["revenue"],
            operating_cost=econ["operating_cost"],
            testing_cost=econ["testing_cost"],
            removal_cost=econ["removal_cost"],
            replant_cost=econ["replant_cost"],
            net_cash_flow=econ["net_cash_flow"],
            discounted_cash_flow=dcf,
        )
        snapshots.append(snap)

    total_npv = sum(s.discounted_cash_flow for s in snapshots)
    summary = RunSummary(
        run=0, seed=seed,
        final_ever_infected=len(ever_infected),
        final_removed=int((state == R).sum()),
        final_symptomatic=int((state == I_SYM).sum()),
        total_npv=total_npv,
    )
    return snapshots, summary


def _evolve_grbv(
    state: np.ndarray,
    trans_mat: sparse.csr_matrix,
    sim_cfg: SimConfig,
    rng: np.random.Generator,
    latency_remaining: np.ndarray,
    pcr_remaining: np.ndarray,
    is_asym: np.ndarray,
    ever_infected: set,
) -> None:
    """In-place GRBV_PROPOSED disease evolution for one annual step.

    Hazard: λ_i = α_i [ μ + (1-p) Σ_j β·K(d_ij)·1(j infectious) + p·β_mean·I/N ]
    Source: HYPOTHETICAL proposed model — not established biology.
    """
    n = len(state)
    dt = sim_cfg.dt_years

    # Infectious vines (contribute to transmission)
    infectious_mask = np.isin(state, [I_PRE, I_SYM, I_ASYM])
    n_infectious = infectious_mask.sum()
    n_planted = np.isin(state, list(PLANTED)).sum()
    beta_mean = sim_cfg.beta

    # Compute local hazard: Σ_j K(d_ij) * beta * 1(j infectious)
    local_contribution = trans_mat @ infectious_mask.astype(float)  # shape (n,)

    # Susceptible vines only
    susceptible_mask = np.isin(state, [S, REPLANTED])
    sus_idx = np.flatnonzero(susceptible_mask)
    if sus_idx.size > 0:
        alpha_i = sim_cfg.susceptibility

        # Global (well-mixed) component
        global_component = sim_cfg.p_global * beta_mean * (n_infectious / max(n_planted, 1))

        # Local component
        local_component = (1 - sim_cfg.p_global) * local_contribution[sus_idx]

        # Background influx (source: HYPOTHETICAL)
        mu_component = sim_cfg.mu

        hazard = alpha_i * (mu_component + local_component + global_component)
        p_infect = 1.0 - np.exp(-hazard * dt)

        draw = rng.random(len(sus_idx))
        newly_infected = sus_idx[draw < p_infect]
        for vid in newly_infected:
            state[vid] = E
            lat = rng.gamma(
                1 / sim_cfg.latency_years_cv**2,
                sim_cfg.latency_years_mean * sim_cfg.latency_years_cv**2,
            )
            latency_remaining[vid] = lat
            pcr_remaining[vid] = max(0.0, lat - sim_cfg.presym_pcr_years)
            is_asym[vid] = rng.random() < sim_cfg.asym_fraction
            ever_infected.add(int(vid))

    # Latency progression: E -> I_PRE or I_SYM/I_ASYM
    latent_idx = np.flatnonzero(state == E)
    for vid in latent_idx:
        latency_remaining[vid] -= dt
        if latency_remaining[vid] <= 0:
            pcr_remaining[vid] -= dt
            if pcr_remaining[vid] <= 0:
                # Fully progressed
                state[vid] = I_ASYM if is_asym[vid] else I_SYM
            else:
                state[vid] = I_PRE
        else:
            # Still latent; check PCR detectability
            pcr_remaining[vid] = max(0.0, latency_remaining[vid] - sim_cfg.presym_pcr_years)

    # I_PRE progression to I_SYM or I_ASYM
    ipre_idx = np.flatnonzero(state == I_PRE)
    for vid in ipre_idx:
        pcr_remaining[vid] -= dt
        if pcr_remaining[vid] <= 0:
            state[vid] = I_ASYM if is_asym[vid] else I_SYM


def _evolve_legacy(
    state: np.ndarray,
    neighbors: sparse.csr_matrix,
    sim_cfg: SimConfig,
    rng: np.random.Generator,
    latency_remaining: np.ndarray,
    pcr_remaining: np.ndarray,
    is_asym: np.ndarray,
    ever_infected: set,
) -> None:
    """LEGACY_COVID formula adapted to annual step.

    rate_i = alpha_i [ p * mean(beta) * I/N + (1-p)/D_i * Σ_{j∈neighbors(i)} beta_j * 1(j infectious) ]

    WARNING: This uses COVID transmission rates in a vineyard context.
    Days do NOT correspond to GRBV years. This is preserved for legacy comparison only.
    Source: McGee et al. 2021 (school model) — not validated for GRBV.
    """
    from school.params import PRIMARY
    n = len(state)
    dt = sim_cfg.dt_years

    infectious_mask = np.isin(state, [I_PRE, I_SYM, I_ASYM])
    n_infectious = infectious_mask.sum()
    n_planted = np.isin(state, list(PLANTED)).sum()

    degree = np.diff(neighbors.indptr).astype(float)
    local_scale = np.divide(1 - PRIMARY.p_global, degree, out=np.zeros(n), where=degree > 0)

    # Uniform beta for legacy mode
    beta_vec = np.full(n, PRIMARY.R0 / (PRIMARY.presymptomatic[0] + PRIMARY.symptomatic[0]))
    pressure = neighbors @ (beta_vec * infectious_mask.astype(float))
    global_component = PRIMARY.p_global * beta_vec.mean() * (n_infectious / max(n_planted, 1))

    susceptible_mask = np.isin(state, [S, REPLANTED])
    sus_idx = np.flatnonzero(susceptible_mask)
    if sus_idx.size > 0:
        rate = PRIMARY.susceptibility_students * (
            global_component + local_scale[sus_idx] * pressure[sus_idx]
        )
        p_infect = 1.0 - np.exp(-rate * dt)
        draw = rng.random(len(sus_idx))
        newly_infected = sus_idx[draw < p_infect]
        for vid in newly_infected:
            state[vid] = E
            lat = rng.gamma(1 / 0.6**2, PRIMARY.latent[0] * 0.6**2)
            latency_remaining[vid] = lat / 365.0  # convert days to years
            pcr_remaining[vid] = max(0.0, (lat - PRIMARY.presymptomatic[0]) / 365.0)
            is_asym[vid] = rng.random() < PRIMARY.pct_asymptomatic_students
            ever_infected.add(int(vid))

    latent_idx = np.flatnonzero(state == E)
    for vid in latent_idx:
        latency_remaining[vid] -= dt
        if latency_remaining[vid] <= 0:
            state[vid] = I_ASYM if is_asym[vid] else I_SYM


# ---------------------------------------------------------------------------
# Multi-run simulation entry point
# ---------------------------------------------------------------------------

def simulate_many(
    layout: VineyardLayout,
    initial_state: np.ndarray,
    policy_fn: Callable,
    policy_cfg: PolicyConfig,
    sim_cfg: SimConfig,
    econ_cfg: EconomicsConfig,
    n_runs: int,
    base_seed: int = 0,
) -> tuple[list[list[YearSnapshot]], list[RunSummary]]:
    """Run n_runs independent replicates; return (all_snapshots, all_summaries)."""
    all_snapshots: list[list[YearSnapshot]] = []
    all_summaries: list[RunSummary] = []
    seeds = sim_cfg.seeds if sim_cfg.seeds else list(range(base_seed, base_seed + n_runs))
    for run_i, seed in enumerate(seeds[:n_runs]):
        rng = np.random.default_rng(seed)
        snaps, summary = run_one(
            layout=layout,
            initial_state=initial_state,
            policy_fn=policy_fn,
            policy_cfg=policy_cfg,
            sim_cfg=sim_cfg,
            econ_cfg=econ_cfg,
            rng=rng,
            seed=seed,
        )
        summary = RunSummary(
            run=run_i, seed=seed,
            final_ever_infected=summary.final_ever_infected,
            final_removed=summary.final_removed,
            final_symptomatic=summary.final_symptomatic,
            total_npv=summary.total_npv,
        )
        all_snapshots.append(snaps)
        all_summaries.append(summary)
    return all_snapshots, all_summaries


def average_snapshots(all_snapshots: list[list[YearSnapshot]]) -> list[YearSnapshot]:
    """Average numeric fields across runs for a mean timeline. State changes are from the first run."""
    if not all_snapshots:
        return []
    n_years = len(all_snapshots[0])
    n_runs = len(all_snapshots)
    result = []
    for yr in range(n_years):
        snaps_yr = [all_snapshots[r][yr] for r in range(n_runs)]
        ref = snaps_yr[0]

        def mean_int(attr):
            return int(round(np.mean([getattr(s, attr) for s in snaps_yr])))

        def mean_float(attr):
            return float(np.mean([getattr(s, attr) for s in snaps_yr]))

        avg = YearSnapshot(
            year=ref.year,
            n_susceptible=mean_int("n_susceptible"),
            n_latent=mean_int("n_latent"),
            n_infectious_pre=mean_int("n_infectious_pre"),
            n_infectious_sym=mean_int("n_infectious_sym"),
            n_infectious_asym=mean_int("n_infectious_asym"),
            n_removed=mean_int("n_removed"),
            n_replanted=mean_int("n_replanted"),
            n_ever_infected=mean_int("n_ever_infected"),
            n_symptomatic_known=mean_int("n_symptomatic_known"),
            state_changes=ref.state_changes,  # from first run only
            actions=ref.actions,
            test_results=ref.test_results,
            revenue=mean_float("revenue"),
            operating_cost=mean_float("operating_cost"),
            testing_cost=mean_float("testing_cost"),
            removal_cost=mean_float("removal_cost"),
            replant_cost=mean_float("replant_cost"),
            net_cash_flow=mean_float("net_cash_flow"),
            discounted_cash_flow=mean_float("discounted_cash_flow"),
        )
        result.append(avg)
    return result


def make_initial_state(layout: VineyardLayout, observed: np.ndarray, start_year: int = 2014) -> np.ndarray:
    """Create initial state array: vines observed as diseased by start_year are I_SYM; rest are S."""
    state = np.full(layout.n_vines, S, dtype=int)
    diseased = (observed > 0) & (observed <= start_year)
    state[diseased] = I_SYM
    return state


# ---------------------------------------------------------------------------
# API-facing wrapper (called by src/api/worker.py)
# ---------------------------------------------------------------------------

def run_simulation_multi(
    policy_config: "PolicyConfig",
    sim_config: "SimConfig",
    econ_config_dict: dict,
    n_runs: int,
    seed: int,
    vineyard_id: str,
    job_id: str,
    progress_cb,
    cancel_cb,
) -> "SimResult":
    """High-level wrapper used by the FastAPI worker.

    Builds the layout from the vineyard_id, sets up the initial state from the
    historical disease map, runs simulate_many, and assembles a SimResult.
    """
    from vineyard.config import VineyardConfig
    from vineyard.economics import EconomicsConfig, compute_npv_with_uncertainty
    from vineyard.layout import build_layout
    from vineyard.observed import observed_year
    from vineyard.policies import get_policy_fn
    from vineyard.schemas import SimResult

    cfg = VineyardConfig()
    layout = build_layout(cfg)
    obs = observed_year(layout)
    initial_state = make_initial_state(layout, obs)

    econ_cfg = EconomicsConfig(**econ_config_dict) if econ_config_dict else EconomicsConfig()
    policy_fn = get_policy_fn(str(policy_config.intervention))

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
        policy_cfg=policy_config,
        sim_cfg=sim_config,
        econ_cfg=econ_cfg,
        n_runs=n_runs,
        base_seed=seed,
    )

    if cancel_cb():
        raise RuntimeError("Job cancelled.")

    import numpy as _np
    npvs = _np.array([s.total_npv for s in summaries])
    ever_inf = _np.array([s.final_ever_infected for s in summaries])
    removed = _np.array([s.final_removed for s in summaries])
    timeline = average_snapshots(all_snapshots)

    import hashlib, json as _json
    cfg_hash = hashlib.sha256(
        _json.dumps(policy_config.model_dump(), sort_keys=True).encode()
    ).hexdigest()[:16]

    progress_cb(1.0, "Simulation complete.")
    return SimResult(
        job_id=job_id,
        policy_config=policy_config,
        sim_config=sim_config,
        economics_config=econ_cfg,
        vineyard=vineyard_id,
        n_runs=n_runs,
        mean_npv=float(npvs.mean()),
        p5_npv=float(_np.percentile(npvs, 5)),
        p95_npv=float(_np.percentile(npvs, 95)),
        mean_ever_infected=float(ever_inf.mean()),
        p5_ever_infected=float(_np.percentile(ever_inf, 5)),
        p95_ever_infected=float(_np.percentile(ever_inf, 95)),
        mean_total_removed=float(removed.mean()),
        timeline=timeline,
        run_summaries=summaries,
        calibration_note=(
            "Simulation uses HYPOTHETICAL/unvalidated parameters. "
            "Not a validated GRBV forecast."
        ),
        model_version="0.1.0",
        config_hash=cfg_hash,
    )
