"""Central compatibility registry: which optimizer is valid for which intervention, and why.

Both the React frontend and the FastAPI backend read this registry.
The backend enforces it on every job submission — not just the UI.
"""

from __future__ import annotations

from .schemas import CompatibilityEntry, InterventionType as I, OptimizerType as O

# ---------------------------------------------------------------------------
# Registry: one entry per (intervention, optimizer) pair
# ---------------------------------------------------------------------------

_REGISTRY: list[CompatibilityEntry] = [
    # ---- P0: No Action ------------------------------------------------
    CompatibilityEntry(
        intervention=I.P0_NO_ACTION, optimizer=O.MANUAL, compatible=True,
        reason="No Action is a manual baseline — no parameters to optimize.",
        optimized_variables=[], variable_bounds={}, decision_type=None,
    ),
    CompatibilityEntry(
        intervention=I.P0_NO_ACTION, optimizer=O.GRID_SEARCH, compatible=False,
        reason="No Action has no configurable removal parameters; nothing to search over.",
        optimized_variables=[], variable_bounds={}, decision_type=None,
    ),
    CompatibilityEntry(
        intervention=I.P0_NO_ACTION, optimizer=O.GREEDY, compatible=False,
        reason="No Action removes nothing; greedy selection has no vines to pick.",
        optimized_variables=[], variable_bounds={}, decision_type=None,
    ),
    CompatibilityEntry(
        intervention=I.P0_NO_ACTION, optimizer=O.RISK_RANKING, compatible=False,
        reason="No Action removes nothing; ranking candidates has no effect.",
        optimized_variables=[], variable_bounds={}, decision_type=None,
    ),
    CompatibilityEntry(
        intervention=I.P0_NO_ACTION, optimizer=O.GENETIC, compatible=False,
        reason="No Action has no chromosome (no parameters to evolve).",
        optimized_variables=[], variable_bounds={}, decision_type=None,
    ),
    CompatibilityEntry(
        intervention=I.P0_NO_ACTION, optimizer=O.BAYESIAN, compatible=False,
        reason="No Action has no search space for Bayesian optimization.",
        optimized_variables=[], variable_bounds={}, decision_type=None,
    ),

    # ---- P1: Individual Roguing ----------------------------------------
    CompatibilityEntry(
        intervention=I.P1_INDIVIDUAL, optimizer=O.MANUAL, compatible=True,
        reason="User manually sets detection source, timing, replant parameters.",
        optimized_variables=[], variable_bounds={}, decision_type=None,
    ),
    CompatibilityEntry(
        intervention=I.P1_INDIVIDUAL, optimizer=O.GREEDY, compatible=True,
        reason="Under a budget, greedily selects which detected vines give highest marginal NPV when removed.",
        optimized_variables=["removal_subset"], variable_bounds={},
        decision_type="vine",
    ),
    CompatibilityEntry(
        intervention=I.P1_INDIVIDUAL, optimizer=O.RISK_RANKING, compatible=True,
        reason="Rank detected vines by transmission risk score to prioritize within budget.",
        optimized_variables=["removal_subset"], variable_bounds={},
        decision_type="vine",
    ),
    CompatibilityEntry(
        intervention=I.P1_INDIVIDUAL, optimizer=O.GRID_SEARCH, compatible=False,
        reason="Individual roguing has no continuous radius or threshold parameter to grid-search. Use Greedy or Risk Ranking to select a subset under budget.",
        optimized_variables=[], variable_bounds={}, decision_type=None,
    ),
    CompatibilityEntry(
        intervention=I.P1_INDIVIDUAL, optimizer=O.GENETIC, compatible=False,
        reason="Binary vine-selection encoding for genetic algorithm is not yet implemented. Use Greedy instead.",
        optimized_variables=[], variable_bounds={}, decision_type=None,
    ),
    CompatibilityEntry(
        intervention=I.P1_INDIVIDUAL, optimizer=O.BAYESIAN, compatible=False,
        reason="Individual roguing has no continuous parameter space for Bayesian optimization.",
        optimized_variables=[], variable_bounds={}, decision_type=None,
    ),

    # ---- P2: Neighbor Roguing -----------------------------------------
    CompatibilityEntry(
        intervention=I.P2_NEIGHBOR, optimizer=O.MANUAL, compatible=True,
        reason="User manually sets removal radius in metres.",
        optimized_variables=[], variable_bounds={}, decision_type=None,
    ),
    CompatibilityEntry(
        intervention=I.P2_NEIGHBOR, optimizer=O.GRID_SEARCH, compatible=True,
        reason="Enumerate candidate radii (e.g. 1–8 m), run simulation for each, select radius with highest expected NPV.",
        optimized_variables=["removal_radius_m"],
        variable_bounds={"removal_radius_m": (1.0, 15.0)},
        decision_type="parameter",
    ),
    CompatibilityEntry(
        intervention=I.P2_NEIGHBOR, optimizer=O.GENETIC, compatible=True,
        reason="Evolve [removal_radius_m, replant_delay_years, inspect_frequency_years] chromosome to maximize expected NPV.",
        optimized_variables=["removal_radius_m", "replant_delay_years", "inspect_frequency_years"],
        variable_bounds={"removal_radius_m": (1.0, 15.0), "replant_delay_years": (0.0, 5.0),
                         "inspect_frequency_years": (1.0, 5.0)},
        decision_type="parameter",
    ),
    CompatibilityEntry(
        intervention=I.P2_NEIGHBOR, optimizer=O.BAYESIAN, compatible=True,
        reason="Bayesian (Optuna TPE) search over removal_radius_m and replant parameters to maximize expected NPV.",
        optimized_variables=["removal_radius_m", "replant_delay_years"],
        variable_bounds={"removal_radius_m": (1.0, 15.0), "replant_delay_years": (0.0, 5.0)},
        decision_type="parameter",
    ),
    CompatibilityEntry(
        intervention=I.P2_NEIGHBOR, optimizer=O.GREEDY, compatible=False,
        reason="Neighbor roguing selects vines by radius from detected cases; greedy vine-by-vine marginal selection is not meaningful here (the rule already specifies which vines are included given r).",
        optimized_variables=[], variable_bounds={}, decision_type=None,
    ),
    CompatibilityEntry(
        intervention=I.P2_NEIGHBOR, optimizer=O.RISK_RANKING, compatible=False,
        reason="Neighbor roguing removes all vines within radius r; a risk ranking would not change which vines are selected given r.",
        optimized_variables=[], variable_bounds={}, decision_type=None,
    ),

    # ---- P3: Row Roguing -----------------------------------------------
    CompatibilityEntry(
        intervention=I.P3_ROW, optimizer=O.MANUAL, compatible=True,
        reason="User manually sets k (vines each side along row).",
        optimized_variables=[], variable_bounds={}, decision_type=None,
    ),
    CompatibilityEntry(
        intervention=I.P3_ROW, optimizer=O.GRID_SEARCH, compatible=True,
        reason="Enumerate k values (0–10), select k with highest expected NPV.",
        optimized_variables=["row_k"],
        variable_bounds={"row_k": (0.0, 15.0)},
        decision_type="parameter",
    ),
    CompatibilityEntry(
        intervention=I.P3_ROW, optimizer=O.GENETIC, compatible=True,
        reason="Evolve [row_k, replant_delay_years, inspect_frequency_years] chromosome.",
        optimized_variables=["row_k", "replant_delay_years"],
        variable_bounds={"row_k": (0.0, 15.0), "replant_delay_years": (0.0, 5.0)},
        decision_type="parameter",
    ),
    CompatibilityEntry(
        intervention=I.P3_ROW, optimizer=O.BAYESIAN, compatible=True,
        reason="Bayesian search over row_k and timing parameters.",
        optimized_variables=["row_k", "replant_delay_years"],
        variable_bounds={"row_k": (0.0, 15.0), "replant_delay_years": (0.0, 5.0)},
        decision_type="parameter",
    ),
    CompatibilityEntry(
        intervention=I.P3_ROW, optimizer=O.GREEDY, compatible=False,
        reason="Row roguing selects vines by k-step rule; greedy vine marginal selection is not defined for this intervention.",
        optimized_variables=[], variable_bounds={}, decision_type=None,
    ),
    CompatibilityEntry(
        intervention=I.P3_ROW, optimizer=O.RISK_RANKING, compatible=False,
        reason="Risk ranking does not change which row positions are removed given k.",
        optimized_variables=[], variable_bounds={}, decision_type=None,
    ),

    # ---- P4i: Zonal (Custom) ------------------------------------------
    CompatibilityEntry(
        intervention=I.P4_ZONAL_CUSTOM, optimizer=O.MANUAL, compatible=True,
        reason="User sets zone geometry, threshold θ, and timing.",
        optimized_variables=[], variable_bounds={}, decision_type=None,
    ),
    CompatibilityEntry(
        intervention=I.P4_ZONAL_CUSTOM, optimizer=O.GRID_SEARCH, compatible=True,
        reason="Enumerate zone_threshold values to find θ* maximizing expected NPV.",
        optimized_variables=["zone_threshold"],
        variable_bounds={"zone_threshold": (0.05, 0.80)},
        decision_type="parameter",
    ),
    CompatibilityEntry(
        intervention=I.P4_ZONAL_CUSTOM, optimizer=O.GREEDY, compatible=True,
        reason="Greedily select which zones to remove, ordered by marginal NPV, subject to budget.",
        optimized_variables=["zone_subset"], variable_bounds={},
        decision_type="zone",
    ),
    CompatibilityEntry(
        intervention=I.P4_ZONAL_CUSTOM, optimizer=O.GENETIC, compatible=True,
        reason="Evolve [zone_rows, zone_pos, zone_threshold, replant_delay_years] chromosome.",
        optimized_variables=["zone_rows", "zone_pos", "zone_threshold"],
        variable_bounds={"zone_rows": (1.0, 10.0), "zone_pos": (5.0, 50.0),
                         "zone_threshold": (0.05, 0.80)},
        decision_type="parameter",
    ),
    CompatibilityEntry(
        intervention=I.P4_ZONAL_CUSTOM, optimizer=O.BAYESIAN, compatible=True,
        reason="Bayesian search over zone_threshold and geometry parameters.",
        optimized_variables=["zone_threshold", "zone_rows", "zone_pos"],
        variable_bounds={"zone_threshold": (0.05, 0.80), "zone_rows": (1.0, 10.0),
                         "zone_pos": (5.0, 50.0)},
        decision_type="parameter",
    ),
    CompatibilityEntry(
        intervention=I.P4_ZONAL_CUSTOM, optimizer=O.RISK_RANKING, compatible=False,
        reason="Zone selection is threshold-based; risk ranking is not defined for custom zonal roguing.",
        optimized_variables=[], variable_bounds={}, decision_type=None,
    ),

    # ---- P4ii: Zonal (Flasco presets) ---------------------------------
    CompatibilityEntry(
        intervention=I.P4_ZONAL_FLASCO, optimizer=O.MANUAL, compatible=True,
        reason="User selects which Flasco Fig. 5 preset to apply (low_sparse / low_clustered / high_sparse / high_clustered). NOTE: presets are PENDING verification against the original figure.",
        optimized_variables=[], variable_bounds={}, decision_type=None,
    ),
    CompatibilityEntry(
        intervention=I.P4_ZONAL_FLASCO, optimizer=O.GRID_SEARCH, compatible=False,
        reason="Flasco presets are discrete non-parameterizable rules; grid search has no continuous variable to sweep.",
        optimized_variables=[], variable_bounds={}, decision_type=None,
    ),
    CompatibilityEntry(
        intervention=I.P4_ZONAL_FLASCO, optimizer=O.GREEDY, compatible=False,
        reason="Flasco preset geometry is fixed; greedy selection is not defined.",
        optimized_variables=[], variable_bounds={}, decision_type=None,
    ),
    CompatibilityEntry(
        intervention=I.P4_ZONAL_FLASCO, optimizer=O.GENETIC, compatible=False,
        reason="Flasco presets are discrete rules with no continuous chromosome encoding.",
        optimized_variables=[], variable_bounds={}, decision_type=None,
    ),
    CompatibilityEntry(
        intervention=I.P4_ZONAL_FLASCO, optimizer=O.BAYESIAN, compatible=False,
        reason="Flasco presets are discrete rules with no continuous search space.",
        optimized_variables=[], variable_bounds={}, decision_type=None,
    ),
    CompatibilityEntry(
        intervention=I.P4_ZONAL_FLASCO, optimizer=O.RISK_RANKING, compatible=False,
        reason="Flasco presets are fixed geometric patterns; risk ranking is not applicable.",
        optimized_variables=[], variable_bounds={}, decision_type=None,
    ),

    # ---- P5: Targeted Testing + Removal --------------------------------
    CompatibilityEntry(
        intervention=I.P5_TARGETED_TEST, optimizer=O.MANUAL, compatible=True,
        reason="User sets test_radius_m, test_sensitivity, test_delay_years manually.",
        optimized_variables=[], variable_bounds={}, decision_type=None,
    ),
    CompatibilityEntry(
        intervention=I.P5_TARGETED_TEST, optimizer=O.GRID_SEARCH, compatible=True,
        reason="Enumerate candidate test_radius_m values to find which testing radius maximizes expected NPV.",
        optimized_variables=["test_radius_m"],
        variable_bounds={"test_radius_m": (1.0, 15.0)},
        decision_type="parameter",
    ),
    CompatibilityEntry(
        intervention=I.P5_TARGETED_TEST, optimizer=O.RISK_RANKING, compatible=True,
        reason="Rank untested nearby vines by transmission risk to prioritize which to test first under a testing budget.",
        optimized_variables=["test_candidate_subset"], variable_bounds={},
        decision_type="test",
    ),
    CompatibilityEntry(
        intervention=I.P5_TARGETED_TEST, optimizer=O.GREEDY, compatible=True,
        reason="Greedily select which vines to test/remove based on marginal NPV impact, subject to per-vine test cost and budget.",
        optimized_variables=["test_remove_subset"], variable_bounds={},
        decision_type="test",
    ),
    CompatibilityEntry(
        intervention=I.P5_TARGETED_TEST, optimizer=O.GENETIC, compatible=True,
        reason="Evolve [test_radius_m, removal_radius_m, replant_delay_years] chromosome.",
        optimized_variables=["test_radius_m", "removal_radius_m"],
        variable_bounds={"test_radius_m": (1.0, 15.0), "removal_radius_m": (1.0, 15.0)},
        decision_type="parameter",
    ),
    CompatibilityEntry(
        intervention=I.P5_TARGETED_TEST, optimizer=O.BAYESIAN, compatible=True,
        reason="Bayesian search over test_radius_m, removal_radius_m, and test_delay_years.",
        optimized_variables=["test_radius_m", "removal_radius_m", "test_delay_years"],
        variable_bounds={"test_radius_m": (1.0, 15.0), "removal_radius_m": (1.0, 15.0),
                         "test_delay_years": (0.0, 2.0)},
        decision_type="parameter",
    ),

    # ---- P6: Replanting only ------------------------------------------
    CompatibilityEntry(
        intervention=I.P6_REPLANT_ONLY, optimizer=O.MANUAL, compatible=True,
        reason="User sets replant_delay_years manually as a supporting action.",
        optimized_variables=[], variable_bounds={}, decision_type=None,
    ),
    CompatibilityEntry(
        intervention=I.P6_REPLANT_ONLY, optimizer=O.GRID_SEARCH, compatible=True,
        reason="Enumerate replant_delay_years values to find delay that maximizes expected NPV.",
        optimized_variables=["replant_delay_years"],
        variable_bounds={"replant_delay_years": (0.0, 10.0)},
        decision_type="parameter",
    ),
    CompatibilityEntry(
        intervention=I.P6_REPLANT_ONLY, optimizer=O.GENETIC, compatible=True,
        reason="Evolve replant timing and economic parameters.",
        optimized_variables=["replant_delay_years"],
        variable_bounds={"replant_delay_years": (0.0, 10.0)},
        decision_type="parameter",
    ),
    CompatibilityEntry(
        intervention=I.P6_REPLANT_ONLY, optimizer=O.BAYESIAN, compatible=True,
        reason="Bayesian search over replant_delay_years.",
        optimized_variables=["replant_delay_years"],
        variable_bounds={"replant_delay_years": (0.0, 10.0)},
        decision_type="parameter",
    ),
    CompatibilityEntry(
        intervention=I.P6_REPLANT_ONLY, optimizer=O.GREEDY, compatible=False,
        reason="Replanting is a supporting action; per-position greedy replanting decision is not yet implemented.",
        optimized_variables=[], variable_bounds={}, decision_type=None,
    ),
    CompatibilityEntry(
        intervention=I.P6_REPLANT_ONLY, optimizer=O.RISK_RANKING, compatible=False,
        reason="Risk ranking is not meaningful for replanting timing.",
        optimized_variables=[], variable_bounds={}, decision_type=None,
    ),
]


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def get_registry() -> list[CompatibilityEntry]:
    return list(_REGISTRY)


def is_compatible(intervention: InterventionType, optimizer: OptimizerType) -> tuple[bool, str]:
    """Return (compatible, reason) for the given pair. Raises if pair not found."""
    for entry in _REGISTRY:
        if entry.intervention == intervention and entry.optimizer == optimizer:
            return entry.compatible, entry.reason
    raise KeyError(f"No registry entry for ({intervention!r}, {optimizer!r})")


def compatible_optimizers(intervention: InterventionType) -> list[CompatibilityEntry]:
    """All entries for this intervention where compatible=True."""
    return [e for e in _REGISTRY if e.intervention == intervention and e.compatible]


def compatible_interventions(optimizer: OptimizerType) -> list[CompatibilityEntry]:
    """All entries for this optimizer where compatible=True."""
    return [e for e in _REGISTRY if e.optimizer == optimizer and e.compatible]
