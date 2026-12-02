"""Shared typed schemas for simulation, optimization, and API — single source of truth.

All Pydantic models are used by the Python backend and serialised to JSON for the React frontend.
"""

from __future__ import annotations

from enum import IntEnum, StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Vine-state machine
# ---------------------------------------------------------------------------

class VineState(IntEnum):
    S = 0           # susceptible (planted, never infected)
    E = 1           # latent/exposed (infected, not yet infectious, not PCR-detectable)
    I_PRE = 2       # infectious, PCR-detectable, no visible symptoms
    I_SYM = 3       # infectious, symptomatic (visible in field survey)
    I_ASYM = 4      # infectious, asymptomatic (PCR only)
    R = 5           # removed / empty position (no longer planted)
    REPLANTED = 6   # replanted susceptible (newly planted, age-0)


# ---------------------------------------------------------------------------
# Vineyard geometry (read-only, from layout.py)
# ---------------------------------------------------------------------------

class VineCoord(BaseModel):
    vine_id: int
    row: int
    pos: int
    x_m: float          # metres along row
    y_m: float          # metres across rows

class VineyardGeometry(BaseModel):
    name: str
    source: str
    n_vines: int
    n_rows: int
    within_row_m: float
    between_row_m: float
    area_ha: float
    vines: list[VineCoord]  # all planted vines in vine-id order

class ObservedVine(BaseModel):
    vine_id: int
    first_year: int     # 2014, 2015, or 2016 (0 = never observed)

class VineyardObserved(BaseModel):
    source: str
    year_range: tuple[int, int]
    vines: list[ObservedVine]


# ---------------------------------------------------------------------------
# Intervention/policy configs
# ---------------------------------------------------------------------------

class InterventionType(StrEnum):
    P0_NO_ACTION = "P0_NO_ACTION"
    P1_INDIVIDUAL = "P1_INDIVIDUAL"
    P2_NEIGHBOR = "P2_NEIGHBOR"
    P3_ROW = "P3_ROW"
    P4_ZONAL_CUSTOM = "P4_ZONAL_CUSTOM"
    P4_ZONAL_FLASCO = "P4_ZONAL_FLASCO"
    P5_TARGETED_TEST = "P5_TARGETED_TEST"
    P6_REPLANT_ONLY = "P6_REPLANT_ONLY"

class DetectionSource(StrEnum):
    VISUAL = "visual"       # symptomatic vines only (I_SYM observed with p_detect)
    PCR = "pcr"             # PCR-detectable (I_PRE + I_SYM + I_ASYM) with pcr_sensitivity
    ORACLE = "oracle"       # research mode: sees true infection state

class PolicyConfig(BaseModel):
    intervention: InterventionType
    detection_source: DetectionSource = DetectionSource.VISUAL
    # P2 params
    removal_radius_m: float = 3.0
    # P3 params
    row_k: int = 2              # vines each side along the row
    # P4i params
    zone_rows: int = 4
    zone_pos: int = 20
    zone_threshold: float = 0.20
    # P4ii params
    flasco_preset: Literal["low_sparse","low_clustered","high_sparse","high_clustered"] | None = None
    # P5 params
    test_radius_m: float = 5.0
    test_sensitivity: float = 0.90
    test_specificity: float = 0.99
    test_delay_years: float = 0.0
    # P6 / supporting
    replant: bool = True
    replant_delay_years: int = 0
    # timing
    inspect_frequency_years: int = 1
    remove_before_vector_season: bool = True
    # budget
    annual_budget: float | None = None     # None = unlimited
    budget_shortfall_rule: Literal["proportional","highest_risk","skip"] = "proportional"


# ---------------------------------------------------------------------------
# Simulation configuration
# ---------------------------------------------------------------------------

class SimMode(StrEnum):
    GRBV_PROPOSED = "grbv_proposed"   # proposed GRBV hazard (alpha * [mu + sum K(d) beta_j])
    LEGACY_COVID = "legacy_covid"     # the validated students-in-rows COVID formula (labeled)

class SimConfig(BaseModel):
    mode: SimMode = SimMode.GRBV_PROPOSED
    # GRBV proposed model parameters (source-tagged)
    beta: float = Field(0.3, description="local transmission rate [/year] — HYPOTHETICAL placeholder")
    alpha: float = Field(1.0, description="kernel scale [m] — HYPOTHETICAL")
    mu: float = Field(0.001, description="background influx hazard [/year] — HYPOTHETICAL")
    kernel: Literal["exponential","power"] = "exponential"
    kernel_power: float = 2.0
    local_cutoff_m: float = 7.3
    p_global: float = 0.0           # 0 = fully local; keep 0 for GRBV (no well-mixed analogy)
    susceptibility: float = 1.0     # alpha_i (uniform; heterogeneity is future work)
    # Disease progression (source-tagged as HYPOTHETICAL/literature-range)
    latency_years_mean: float = Field(2.0, description="mean latent period [yr] — literature range 1-4")
    latency_years_cv: float = Field(0.5, description="latent period CV — HYPOTHETICAL")
    presym_pcr_years: float = Field(0.5, description="PCR-detectable before symptoms [yr] — HYPOTHETICAL")
    asym_fraction: float = Field(0.3, description="fraction infectious but never symptomatic — HYPOTHETICAL")
    # Observation
    p_detect_visual: float = Field(0.80, description="visual symptom detection probability — HYPOTHETICAL")
    # Replanting
    replant_no_yield_years: int = Field(3, description="years before replanted vine produces — literature ~3-5")
    infected_replant_frac: float = Field(0.0, description="fraction of replants that arrive infected — HYPOTHETICAL")
    # Horizon and runs
    horizon_years: int = 20
    dt_years: float = 1.0           # time step (1 = annual management)
    n_runs: int = 50
    seeds: list[int] | None = None  # None = auto-generate from job seed


# ---------------------------------------------------------------------------
# Economics
# ---------------------------------------------------------------------------

class EconomicsConfig(BaseModel):
    # All values HYPOTHETICAL placeholders; units and sources shown
    yield_kg_per_vine_year: float = Field(2.5, description="healthy mature vine yield [kg] — HYPOTHETICAL")
    price_per_kg: float = Field(5.0, description="price [$/kg] — HYPOTHETICAL")
    infected_yield_loss_frac: float = Field(0.3, description="yield loss fraction for I_SYM — HYPOTHETICAL")
    operating_cost_per_vine_year: float = Field(0.5, description="annual cost per vine [$] — HYPOTHETICAL")
    removal_cost_per_vine: float = Field(10.0, description="roguing/removal cost [$] — HYPOTHETICAL")
    replant_cost_per_vine: float = Field(15.0, description="planting + establishment [$] — HYPOTHETICAL")
    pcr_cost_per_vine: float = Field(8.0, description="PCR test cost [$] — HYPOTHETICAL")
    visual_survey_cost_per_vine_year: float = Field(0.2, description="visual survey cost [$] — HYPOTHETICAL")
    discount_rate: float = Field(0.04, description="annual discount rate — 4% common default")
    vine_age_at_start: int = Field(6, description="vine age in year 0 [yr] — Flasco block planted 2008")
    full_production_age: int = Field(5, description="age at which yield reaches maximum [yr]")
    horizon_years: int = 20
    calibration_note: str = "All economics are HYPOTHETICAL PLACEHOLDERS for demonstration. Do not use for investment decisions."


# ---------------------------------------------------------------------------
# Optimizer configs
# ---------------------------------------------------------------------------

class OptimizerType(StrEnum):
    MANUAL = "manual"
    GRID_SEARCH = "grid_search"
    GREEDY = "greedy"
    RISK_RANKING = "risk_ranking"
    GENETIC = "genetic"
    BAYESIAN = "bayesian"

class GridSearchConfig(BaseModel):
    optimized_variable: str           # e.g. "removal_radius_m"
    values: list[float]               # grid values to evaluate
    n_runs_per_candidate: int = 20
    validation_runs: int = 50
    seed: int = 42

class GreedyConfig(BaseModel):
    decision: Literal["vine","zone"]  # vine-level or zone-level greedy
    max_per_year: int | None = None
    seed: int = 42

class RiskRankingConfig(BaseModel):
    top_k: int = 50
    seed: int = 42

class GeneticConfig(BaseModel):
    param_names: list[str]
    param_bounds: list[tuple[float, float]]
    population_size: int = 30
    n_generations: int = 20
    mutation_rate: float = 0.1
    crossover_rate: float = 0.8
    seed: int = 42

class BayesianConfig(BaseModel):
    param_names: list[str]
    param_bounds: list[tuple[float, float]]
    n_trials: int = 50
    n_jobs: int = 1
    seed: int = 42

class OptimizerConfig(BaseModel):
    optimizer: OptimizerType
    grid_search: GridSearchConfig | None = None
    greedy: GreedyConfig | None = None
    risk_ranking: RiskRankingConfig | None = None
    genetic: GeneticConfig | None = None
    bayesian: BayesianConfig | None = None


# ---------------------------------------------------------------------------
# Actions, events, and snapshots
# ---------------------------------------------------------------------------

class ActionType(StrEnum):
    TEST = "test"
    REMOVE = "remove"
    REPLANT = "replant"

class Action(BaseModel):
    action: ActionType
    vine_id: int
    year: int
    cost: float
    reason: str         # human-readable explanation, e.g. "d(325,321)=2.4m ≤ r=3.0m"
    rule: str           # policy rule that triggered this action

class TestResult(BaseModel):
    vine_id: int
    year: int
    true_state: VineState
    result: Literal["positive","negative"]
    cost: float

class Event(BaseModel):
    year: int
    event_type: str
    vine_id: int | None = None
    details: dict[str, Any] = {}

class YearSnapshot(BaseModel):
    year: int
    # Counts
    n_susceptible: int
    n_latent: int
    n_infectious_pre: int
    n_infectious_sym: int
    n_infectious_asym: int
    n_removed: int
    n_replanted: int
    n_ever_infected: int        # cumulative across all runs (mean)
    n_symptomatic_known: int    # detected by policy
    # Vines per state (compact: vine_id -> state int, only changed vines)
    state_changes: dict[int, int]   # vine_id -> VineState
    # Actions this year
    actions: list[Action]
    test_results: list[TestResult]
    # Economics
    revenue: float
    operating_cost: float
    testing_cost: float
    removal_cost: float
    replant_cost: float
    net_cash_flow: float
    discounted_cash_flow: float
    # Spatial stats
    east_share: float | None = None
    index_of_dispersion: float | None = None


# ---------------------------------------------------------------------------
# Simulation and optimization results
# ---------------------------------------------------------------------------

class RunSummary(BaseModel):
    run: int
    seed: int
    final_ever_infected: int
    final_removed: int
    final_symptomatic: int
    total_npv: float

class SimResult(BaseModel):
    job_id: str
    policy_config: PolicyConfig
    sim_config: SimConfig
    economics_config: EconomicsConfig
    vineyard: str
    n_runs: int
    # Aggregate stats across runs (mean + percentiles)
    mean_npv: float
    p5_npv: float
    p95_npv: float
    mean_ever_infected: float
    p5_ever_infected: float
    p95_ever_infected: float
    mean_total_removed: float
    # Timeline: mean state per year
    timeline: list[YearSnapshot]
    # Per-run summaries (compact, not full trajectories)
    run_summaries: list[RunSummary]
    # Calibration warning
    calibration_note: str = "Simulation uses HYPOTHETICAL/unvalidated parameters. Not a validated GRBV forecast."
    model_version: str
    config_hash: str

class OptTrialResult(BaseModel):
    trial: int
    params: dict[str, float]
    mean_npv: float
    p5_npv: float
    p95_npv: float
    mean_ever_infected: float

class OptResult(BaseModel):
    job_id: str
    optimizer: OptimizerType
    policy_config: PolicyConfig
    best_params: dict[str, float]
    best_mean_npv: float
    best_p5_npv: float
    best_p95_npv: float
    n_trials: int
    trials: list[OptTrialResult]
    best_sim_result: SimResult
    calibration_note: str = "Optimization uses HYPOTHETICAL parameters. Not a validated GRBV forecast."


# ---------------------------------------------------------------------------
# Compatibility registry entry
# ---------------------------------------------------------------------------

class CompatibilityEntry(BaseModel):
    intervention: InterventionType
    optimizer: OptimizerType
    compatible: bool
    reason: str             # always filled: explains WHY compatible or why not
    optimized_variables: list[str]   # e.g. ["removal_radius_m"]
    variable_bounds: dict[str, tuple[float, float]]
    decision_type: Literal["parameter","vine","zone","test"] | None = None


# ---------------------------------------------------------------------------
# Job status (for async backend)
# ---------------------------------------------------------------------------

class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"
    CANCELLED = "cancelled"

class JobInfo(BaseModel):
    job_id: str
    job_type: Literal["simulation","optimization"]
    status: JobStatus
    progress: float = 0.0       # 0.0 – 1.0
    message: str = ""
    result_available: bool = False
    error: str | None = None
