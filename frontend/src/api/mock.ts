/**
 * Mock data for development when the Python API is unavailable.
 * All mock data is clearly labeled — never presented as real results.
 */
import type {
  VineyardGeometry,
  VineyardObserved,
  SimResult,
  YearSnapshot,
  InterventionMeta,
  CompatibilityEntry,
} from "./types";

// Generate a simplified mock vineyard (44 rows, variable lengths — same structure as Flasco block)
function generateMockVineyard(): VineyardGeometry {
  const ROW_LENGTHS = [
    180, 188, 191, 194,
    ...Array(20).fill(195),
    169, 169, 169, 172,
    191, 191, 191, 191, 191, 191, 189,
    122, 121, 120, 119, 118, 117, 116, 115, 114,
  ];
  const vines = [];
  let vine_id = 0;
  for (let row = 0; row < ROW_LENGTHS.length; row++) {
    for (let pos = 0; pos < ROW_LENGTHS[row]; pos++) {
      vines.push({
        vine_id,
        row,
        pos,
        x_m: pos * 1.2,
        y_m: row * 2.1,
      });
      vine_id++;
    }
  }
  return {
    name: "Flasco Block (Napa, CA) — MOCK",
    source: "Flasco et al. 2025, npj Viruses 3:29; Fuchs CDFA 2018",
    n_vines: vine_id,
    n_rows: 44,
    within_row_m: 1.2,
    between_row_m: 2.1,
    area_ha: (vine_id * 1.2 * 2.1) / 1e4,
    vines,
  };
}

function generateMockObserved(): VineyardObserved {
  // Roughly reproduce the eastern hotspot: 2014 vines near pos>170 in full rows
  const vines = [];
  for (let row = 4; row < 24; row++) {
    for (let pos = 170; pos < 195; pos++) {
      if (Math.random() < 0.08) {
        vines.push({ vine_id: row * 195 + pos, first_year: 2014 });
      }
    }
  }
  return {
    source: "CDFA / Fuchs Red Blotch Report 2018 — MOCK DATA",
    year_range: [2014, 2016],
    vines,
  };
}

function generateMockTimeline(horizon: number): YearSnapshot[] {
  const snapshots: YearSnapshot[] = [];
  let nInfected = 50;
  let cumulativeDiscounted = 0;
  for (let year = 0; year <= horizon; year++) {
    const newInfections = Math.floor(nInfected * 0.08 * (1 - nInfected / 7729));
    nInfected += newInfections;
    const revenue = (7729 - nInfected) * 2.5 * 5.0 / (1.04 ** year);
    const costs = 7729 * 0.5;
    const net = revenue - costs;
    cumulativeDiscounted += net / (1.04 ** year);
    snapshots.push({
      year,
      n_susceptible: 7729 - nInfected,
      n_latent: Math.floor(newInfections * 0.4),
      n_infectious_pre: Math.floor(newInfections * 0.3),
      n_infectious_sym: Math.floor(nInfected * 0.1),
      n_infectious_asym: Math.floor(nInfected * 0.05),
      n_removed: 0,
      n_replanted: 0,
      n_ever_infected: nInfected,
      n_symptomatic_known: Math.floor(nInfected * 0.08),
      state_changes: {},
      actions: [],
      test_results: [],
      revenue,
      operating_cost: costs,
      testing_cost: 0,
      removal_cost: 0,
      replant_cost: 0,
      net_cash_flow: net,
      discounted_cash_flow: net / (1.04 ** year),
      east_share: 0.6,
      index_of_dispersion: 2.1,
    });
  }
  return snapshots;
}

export const MOCK_VINEYARD = generateMockVineyard();
export const MOCK_OBSERVED = generateMockObserved();

export const MOCK_SIM_RESULT: SimResult = {
  job_id: "mock-job-001",
  policy_config: {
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
    test_delay_years: 0,
    replant: false,
    replant_delay_years: 0,
    inspect_frequency_years: 1,
    remove_before_vector_season: true,
    annual_budget: null,
    budget_shortfall_rule: "proportional",
  },
  sim_config: {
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
  },
  economics_config: {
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
    calibration_note: "HYPOTHETICAL PLACEHOLDER",
  },
  vineyard: "flasco",
  n_runs: 20,
  mean_npv: 125000,
  p5_npv: 95000,
  p95_npv: 155000,
  mean_ever_infected: 1800,
  p5_ever_infected: 1200,
  p95_ever_infected: 2600,
  mean_total_removed: 0,
  timeline: generateMockTimeline(20),
  run_summaries: Array.from({ length: 20 }, (_, i) => ({
    run: i,
    seed: 1000 + i,
    final_ever_infected: 1600 + Math.floor(Math.random() * 800),
    final_removed: 0,
    final_symptomatic: 150,
    total_npv: 115000 + Math.floor(Math.random() * 40000),
  })),
  calibration_note:
    "⚠️ MOCK DATA — API unavailable. These are not real simulation results.",
  model_version: "mock",
  config_hash: "mock-hash",
};

export const MOCK_INTERVENTION_META: InterventionMeta[] = [
  {
    intervention: "P0_NO_ACTION",
    short_name: "No Action",
    title: "P0 — No Action (Baseline)",
    plain_english:
      "Do nothing. Disease spreads without any management. This is the baseline against which all other strategies are compared.",
    latex: "M_t = \\emptyset",
    symbol_table: [
      {
        symbol: "M_t",
        latex: "M_t",
        meaning: "Set of vines removed in year t",
        value: "∅ (empty)",
        unit: "vine IDs",
        source: "definition",
      },
    ],
    why_it_helps: "Provides a reference point. No production loss from removal.",
    trade_off:
      "Disease spreads unchecked, reducing yield and NPV over time.",
    source_note: "Control baseline for all comparisons.",
    calibration_flag: "validated",
    worked_example: null,
  },
  {
    intervention: "P2_NEIGHBOR",
    short_name: "Neighbor Roguing",
    title: "P2 — Neighbor Roguing",
    plain_english:
      "Remove all vines within a fixed radius r around any detected (symptomatic) vine. The idea is that nearby vines are most likely to be infected but not yet showing symptoms.",
    latex:
      "M_t = \\{\\, i \\in V_t : \\min_{j \\in D_t} d(i,\\,j) \\leq r \\,\\}",
    symbol_table: [
      {
        symbol: "M_t",
        latex: "M_t",
        meaning: "Vines proposed for removal in year t",
        unit: "vine IDs",
        source: "definition",
      },
      {
        symbol: "V_t",
        latex: "V_t",
        meaning: "Currently planted vines",
        unit: "vine IDs",
        source: "sim state",
      },
      {
        symbol: "D_t",
        latex: "D_t",
        meaning: "Detected (symptomatic) vines in year t",
        unit: "vine IDs",
        source: "observation",
      },
      {
        symbol: "d(i,j)",
        latex: "d(i,j)",
        meaning: "Physical distance between vines i and j",
        unit: "metres",
        source: "layout.py geometry",
      },
      {
        symbol: "r",
        latex: "r",
        meaning: "Removal radius",
        value: "3.0",
        unit: "metres",
        source: "user-configurable",
      },
    ],
    why_it_helps:
      "Catches latent infections near known diseased vines before they become symptomatic spreaders.",
    trade_off:
      "Removes healthy vines within the radius, losing production. Larger r catches more hidden infections but sacrifices more healthy vines.",
    source_note: "Standard horticultural roguing practice.",
    calibration_flag: "hypothetical",
    worked_example: {
      vineId: 325,
      nearestDetected: 321,
      distance: 2.4,
      radius: 3.0,
      eligible: true,
      explanation:
        "d(325, 321) = 2.4 m ≤ r = 3.0 m → vine 325 is eligible for removal",
    },
  },
];

export const MOCK_COMPATIBILITY: CompatibilityEntry[] = [
  {
    intervention: "P0_NO_ACTION",
    optimizer: "manual",
    compatible: true,
    reason: "No Action is a manual baseline — no parameters to optimize.",
    optimized_variables: [],
    variable_bounds: {},
    decision_type: null,
  },
  {
    intervention: "P2_NEIGHBOR",
    optimizer: "manual",
    compatible: true,
    reason: "User manually sets removal radius in metres.",
    optimized_variables: [],
    variable_bounds: {},
    decision_type: null,
  },
  {
    intervention: "P2_NEIGHBOR",
    optimizer: "grid_search",
    compatible: true,
    reason:
      "Enumerate candidate radii (e.g. 1–8 m), run simulation for each, select radius with highest expected NPV.",
    optimized_variables: ["removal_radius_m"],
    variable_bounds: { removal_radius_m: [1.0, 15.0] },
    decision_type: "parameter",
  },
];
