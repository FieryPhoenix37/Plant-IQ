"""Model and management parameters (Part 3 table). Every field is meant to be swept / sampled."""

from dataclasses import dataclass


@dataclass
class VineyardConfig:
    # Geometry (Flasco et al. 2025 block, see layout.py)
    layout: str = "flasco"  # "flasco" (real row lengths) | "rectangle" (n_rows x vines_per_row)
    n_rows: int = 44  # rectangle only
    vines_per_row: int = 176  # rectangle only; 44 x 176 = 7,744, close to the real 7,729
    within_row_spacing_m: float = 1.2
    between_row_spacing_m: float = 2.1

    # Transmission (calibrated in Part 2)
    beta: float = 0.0  # local transmission rate
    kernel: str = "exponential"  # "exponential" | "power"
    alpha: float = 1.0  # kernel scale (m)
    kernel_power: float = 2.0  # b for the power-law kernel
    # Local reach: 3 lags in every direction (7.26 m on the diagonal), the extent of join-count aggregation in
    # Flasco subsection D; also 6 lags along a row (7.2 m). Aggregation is a proxy for spread distance.
    local_cutoff_m: float = 7.3
    p_global: float = 0.2  # share of within-block transmission that is well mixed; carried over from the school
    influx_rate: float = 0.0  # background inoculum from outside the block
    latency_years_mean: float = 2.0  # symptom latency, 1-3+ yr

    # Detection and removal
    p_detect: float = 0.85
    pcr_sensitivity: float = 0.9
    remove_before_vector_season: bool = True
    replant_delay_years: int = 0
    infected_replant_frac: float = 0.0  # epsilon
    replant_no_yield_years: int = 3

    # Economics (Ricketts et al. 2017; Atallah et al. 2015)
    pcr_cost_per_vine: float = 0.0
    removal_cost_per_vine: float = 0.0
    replant_cost_per_vine: float = 0.0
    yield_value_per_vine_year: float = 0.0
    infected_yield_loss_frac: float = 0.0
    discount_rate: float = 0.04

    horizon_years: int = 25
