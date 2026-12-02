// TypeScript interfaces mirroring Python schemas.py
// Single source of truth for data shapes across the whole app.

export type VineState = 0 | 1 | 2 | 3 | 4 | 5 | 6;
// S=0, E=1, I_PRE=2, I_SYM=3, I_ASYM=4, R=5, REPLANTED=6

export const VINE_STATE_NAMES: Record<VineState, string> = {
  0: "Susceptible",
  1: "Latent",
  2: "Infectious (pre-symptom)",
  3: "Symptomatic",
  4: "Asymptomatic Infectious",
  5: "Removed / Empty",
  6: "Replanted",
};

// Colorblind-readable palette (Okabe-Ito inspired)
export const VINE_STATE_COLORS: Record<VineState, string> = {
  0: "#4caf50", // S: green
  1: "#ff9800", // E: amber
  2: "#e53935", // I_PRE: red
  3: "#9c27b0", // I_SYM: purple
  4: "#e91e63", // I_ASYM: pink
  5: "#795548", // R: brown
  6: "#2196f3", // REPLANTED: blue
};

export type InterventionType =
  | "P0_NO_ACTION"
  | "P1_INDIVIDUAL"
  | "P2_NEIGHBOR"
  | "P3_ROW"
  | "P4_ZONAL_CUSTOM"
  | "P4_ZONAL_FLASCO"
  | "P5_TARGETED_TEST"
  | "P6_REPLANT_ONLY";

export type OptimizerType =
  | "manual"
  | "grid_search"
  | "greedy"
  | "risk_ranking"
  | "genetic"
  | "bayesian";

export type DetectionSource = "visual" | "pcr" | "oracle";
export type SimMode = "grbv_proposed" | "legacy_covid";
export type JobStatus = "queued" | "running" | "done" | "failed" | "cancelled";
export type ActionType = "test" | "remove" | "replant";
export type CalibrationFlag = "validated" | "calibrated" | "hypothetical" | "pending";
export type BudgetShortfallRule = "proportional" | "highest_risk" | "skip";
export type FlascoPreset = "low_sparse" | "low_clustered" | "high_sparse" | "high_clustered";

// ---------------------------------------------------------------------------
// Vineyard geometry
// ---------------------------------------------------------------------------
export interface VineCoord {
  vine_id: number;
  row: number;
  pos: number;
  x_m: number;
  y_m: number;
}

export interface VineyardGeometry {
  name: string;
  source: string;
  n_vines: number;
  n_rows: number;
  within_row_m: number;
  between_row_m: number;
  area_ha: number;
  vines: VineCoord[];
}

export interface ObservedVine {
  vine_id: number;
  first_year: number; // 2014, 2015, 2016 or 0 = never
}

export interface VineyardObserved {
  source: string;
  year_range: [number, number];
  vines: ObservedVine[];
}

// ---------------------------------------------------------------------------
// Policy config
// ---------------------------------------------------------------------------
export interface PolicyConfig {
  intervention: InterventionType;
  detection_source: DetectionSource;
  removal_radius_m: number;
  row_k: number;
  zone_rows: number;
  zone_pos: number;
  zone_threshold: number;
  flasco_preset: FlascoPreset | null;
  test_radius_m: number;
  test_sensitivity: number;
  test_specificity: number;
  test_delay_years: number;
  replant: boolean;
  replant_delay_years: number;
  inspect_frequency_years: number;
  remove_before_vector_season: boolean;
  annual_budget: number | null;
  budget_shortfall_rule: BudgetShortfallRule;
}

export const DEFAULT_POLICY_CONFIG: PolicyConfig = {
  intervention: "P0_NO_ACTION",
  detection_source: "visual",
  removal_radius_m: 3.0,
  row_k: 2,
  zone_rows: 4,
  zone_pos: 20,
  zone_threshold: 0.2,
  flasco_preset: null,
  test_radius_m: 5.0,
  test_sensitivity: 0.9,
  test_specificity: 0.99,
  test_delay_years: 0.0,
  replant: true,
  replant_delay_years: 0,
  inspect_frequency_years: 1,
  remove_before_vector_season: true,
  annual_budget: null,
  budget_shortfall_rule: "proportional",
};

// ---------------------------------------------------------------------------
// Sim config
// ---------------------------------------------------------------------------
export interface SimConfig {
  mode: SimMode;
  beta: number;
  alpha: number;
  mu: number;
  kernel: "exponential" | "power";
  kernel_power: number;
  local_cutoff_m: number;
  p_global: number;
  susceptibility: number;
  latency_years_mean: number;
  latency_years_cv: number;
  presym_pcr_years: number;
  asym_fraction: number;
  p_detect_visual: number;
  replant_no_yield_years: number;
  infected_replant_frac: number;
  horizon_years: number;
  dt_years: number;
  n_runs: number;
  seeds: number[] | null;
}

export const DEFAULT_SIM_CONFIG: SimConfig = {
  mode: "grbv_proposed",
  beta: 0.3,
  alpha: 1.0,
  mu: 0.001,
  kernel: "exponential",
  kernel_power: 2.0,
  local_cutoff_m: 7.3,
  p_global: 0.0,
  susceptibility: 1.0,
  latency_years_mean: 2.0,
  latency_years_cv: 0.5,
  presym_pcr_years: 0.5,
  asym_fraction: 0.3,
  p_detect_visual: 0.8,
  replant_no_yield_years: 3,
  infected_replant_frac: 0.0,
  horizon_years: 20,
  dt_years: 1.0,
  n_runs: 20,
  seeds: null,
};

// ---------------------------------------------------------------------------
// Economics config
// ---------------------------------------------------------------------------
export interface EconomicsConfig {
  yield_kg_per_vine_year: number;
  price_per_kg: number;
  infected_yield_loss_frac: number;
  operating_cost_per_vine_year: number;
  removal_cost_per_vine: number;
  replant_cost_per_vine: number;
  pcr_cost_per_vine: number;
  visual_survey_cost_per_vine_year: number;
  discount_rate: number;
  vine_age_at_start: number;
  full_production_age: number;
  horizon_years: number;
  calibration_note: string;
}

export const DEFAULT_ECONOMICS_CONFIG: EconomicsConfig = {
  yield_kg_per_vine_year: 2.5,
  price_per_kg: 5.0,
  infected_yield_loss_frac: 0.3,
  operating_cost_per_vine_year: 0.5,
  removal_cost_per_vine: 10.0,
  replant_cost_per_vine: 15.0,
  pcr_cost_per_vine: 8.0,
  visual_survey_cost_per_vine_year: 0.2,
  discount_rate: 0.04,
  vine_age_at_start: 6,
  full_production_age: 5,
  horizon_years: 20,
  calibration_note:
    "All economics are HYPOTHETICAL PLACEHOLDERS for demonstration. Do not use for investment decisions.",
};

// ---------------------------------------------------------------------------
// Actions and events
// ---------------------------------------------------------------------------
export interface Action {
  action: ActionType;
  vine_id: number;
  year: number;
  cost: number;
  reason: string;
  rule: string;
}

export interface TestResultItem {
  vine_id: number;
  year: number;
  true_state: VineState;
  result: "positive" | "negative";
  cost: number;
}

export interface YearSnapshot {
  year: number;
  n_susceptible: number;
  n_latent: number;
  n_infectious_pre: number;
  n_infectious_sym: number;
  n_infectious_asym: number;
  n_removed: number;
  n_replanted: number;
  n_ever_infected: number;
  n_symptomatic_known: number;
  state_changes: Record<number, VineState>;
  actions: Action[];
  test_results: TestResultItem[];
  revenue: number;
  operating_cost: number;
  testing_cost: number;
  removal_cost: number;
  replant_cost: number;
  net_cash_flow: number;
  discounted_cash_flow: number;
  east_share: number | null;
  index_of_dispersion: number | null;
}

// ---------------------------------------------------------------------------
// Simulation / optimization results
// ---------------------------------------------------------------------------
export interface RunSummary {
  run: number;
  seed: number;
  final_ever_infected: number;
  final_removed: number;
  final_symptomatic: number;
  total_npv: number;
}

export interface SimResult {
  job_id: string;
  policy_config: PolicyConfig;
  sim_config: SimConfig;
  economics_config: EconomicsConfig;
  vineyard: string;
  n_runs: number;
  mean_npv: number;
  p5_npv: number;
  p95_npv: number;
  mean_ever_infected: number;
  p5_ever_infected: number;
  p95_ever_infected: number;
  mean_total_removed: number;
  timeline: YearSnapshot[];
  run_summaries: RunSummary[];
  calibration_note: string;
  model_version: string;
  config_hash: string;
}

export interface OptTrialResult {
  trial: number;
  params: Record<string, number>;
  mean_npv: number;
  p5_npv: number;
  p95_npv: number;
  mean_ever_infected: number;
}

export interface OptResult {
  job_id: string;
  optimizer: OptimizerType;
  policy_config: PolicyConfig;
  best_params: Record<string, number>;
  best_mean_npv: number;
  best_p5_npv: number;
  best_p95_npv: number;
  n_trials: number;
  trials: OptTrialResult[];
  best_sim_result: SimResult;
  calibration_note: string;
}

// ---------------------------------------------------------------------------
// Compatibility registry
// ---------------------------------------------------------------------------
export interface CompatibilityEntry {
  intervention: InterventionType;
  optimizer: OptimizerType;
  compatible: boolean;
  reason: string;
  optimized_variables: string[];
  variable_bounds: Record<string, [number, number]>;
  decision_type: "parameter" | "vine" | "zone" | "test" | null;
}

// ---------------------------------------------------------------------------
// Intervention metadata (formula + explanation)
// ---------------------------------------------------------------------------
export interface SymbolEntry {
  symbol: string;
  latex: string;
  meaning: string;
  value?: string;
  unit?: string;
  source?: string;
}

export interface WorkedExample {
  vineId: number;
  nearestDetected: number;
  distance: number;
  radius: number;
  eligible: boolean;
  explanation: string;
}

export interface InterventionMeta {
  intervention: InterventionType;
  short_name: string;
  title: string;
  plain_english: string;
  latex: string;
  symbol_table: SymbolEntry[];
  why_it_helps: string;
  trade_off: string;
  source_note: string;
  calibration_flag: CalibrationFlag;
  worked_example: WorkedExample | null;
}

// ---------------------------------------------------------------------------
// Job tracking
// ---------------------------------------------------------------------------
export interface JobInfo {
  job_id: string;
  job_type: "simulation" | "optimization";
  status: JobStatus;
  progress: number;
  message: string;
  result_available: boolean;
  error: string | null;
}

// ---------------------------------------------------------------------------
// Comparison
// ---------------------------------------------------------------------------
export interface SavedStrategy {
  id: string;
  name: string;
  sim_result: SimResult;
  opt_result: OptResult | null;
}

export interface ComparisonResult {
  strategies: SavedStrategy[];
  npv_winner: string | null; // strategy id or null if inconclusive
  disease_winner: string | null;
  cost_winner: string | null;
  inconclusive: boolean;
  note: string;
}
