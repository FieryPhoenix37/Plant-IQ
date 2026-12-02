"""Vectorized stochastic GRBV simulator on a vineyard grid (Parts 2, 3, 5)."""

from .compatibility import get_registry, is_compatible, compatible_optimizers
from .economics import EconomicsConfig, compute_annual_economics, compute_npv
from .formula_metadata import FORMULA_METADATA, get_formula
from .layout import VineyardLayout, build_layout
from .observed import observed_year
from .policies import get_policy_fn, POLICY_FN_MAP
from .schemas import (
    Action, ActionType, DetectionSource, EconomicsConfig, InterventionType,
    JobInfo, JobStatus, OptimizerType, PolicyConfig, RunSummary,
    SimConfig, SimMode, SimResult, VineState, YearSnapshot,
)
from .sim import make_initial_state, simulate_many, average_snapshots, run_one
