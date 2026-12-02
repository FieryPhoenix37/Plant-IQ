"""Routes that describe the available interventions and optimizer compatibility.

GET /api/interventions           → all interventions with formula, symbols, rationale
GET /api/compatibility           → full compatibility matrix
GET /api/compatibility/{i}/{o}   → check one (intervention, optimizer) pair
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from vineyard.compatibility import get_registry, is_compatible
from vineyard.schemas import InterventionType, OptimizerType

router = APIRouter()


# ---------------------------------------------------------------------------
# Formula metadata — single source of truth for UI formula panels
# ---------------------------------------------------------------------------

FORMULA_METADATA: dict[str, dict] = {
    InterventionType.P0_NO_ACTION: {
        "name": "P0 — No Action (Baseline)",
        "plain_english": (
            "Do nothing.  Vines that become infected are left in place.  "
            "This is the control baseline to compare all other strategies against."
        ),
        "latex": r"M_t = \emptyset",
        "symbols": {
            r"M_t": "Set of vines proposed for removal in year t (empty here)",
        },
        "rationale": "Establishes the counterfactual: how bad does the epidemic get with zero intervention?",
        "trade_offs": "Zero intervention cost but disease spreads unchecked, reducing yield and NPV over time.",
        "assumptions": ["No management actions of any kind.", "Disease can spread freely each year."],
        "source": "Standard epidemiological control benchmark.",
        "calibration_status": "N/A — no model parameters needed.",
    },
    InterventionType.P1_INDIVIDUAL: {
        "name": "P1 — Individual Roguing",
        "plain_english": (
            "Remove every vine that is detected as diseased (symptomatic or PCR-positive). "
            "Nothing else is touched.  Detected = what the chosen observation method can see."
        ),
        "latex": r"M_t = D_t",
        "symbols": {
            r"M_t": "Vines removed in year t",
            r"D_t": "Vines detected as diseased by the observation method in year t",
        },
        "rationale": "Removes known sources of infection to reduce future spread.",
        "trade_offs": (
            "Misses latent (pre-symptom) infections, which continue spreading. "
            "Each removal costs money; each removed vine produces nothing until replanted."
        ),
        "assumptions": [
            "Only detected vines are removed — latent infections are invisible.",
            "Detection probability and method are configurable.",
            "Budget determines whether all detections can be acted on.",
        ],
        "source": "Standard roguing benchmark; Hesler 2022, Ricketts 2017.",
        "calibration_status": "HYPOTHETICAL — detection probability 0.80 is a placeholder.",
    },
    InterventionType.P2_NEIGHBOR: {
        "name": "P2 — Neighbor Roguing",
        "plain_english": (
            "Remove every vine within radius r metres of any detected diseased vine. "
            "The idea: nearby vines may already be infected but not yet showing symptoms, "
            "so removing them preemptively reduces future spread."
        ),
        "latex": r"M_t = \{i \in V_t : \min_{j \in D_t} d(i,j) \leq r\}",
        "symbols": {
            r"M_t": "Vines removed in year t",
            r"V_t": "All currently planted vines",
            r"D_t": "Detected diseased vines",
            r"d(i,j)": "Physical distance in metres between vines i and j",
            r"r": "Removal radius in metres (user-configurable)",
        },
        "rationale": (
            "GRBV spreads locally, so neighbours of a diseased vine are at higher risk. "
            "Removing them may catch latent infections before they become new sources."
        ),
        "trade_offs": (
            "Larger radius catches more hidden infections but also removes more healthy vines. "
            "The optimal radius balances prevention benefit against unnecessary vine loss."
        ),
        "assumptions": [
            "Local spread is distance-dependent.",
            "Vines within radius r have higher probability of latent infection.",
            "Exact distances are computed from real vineyard coordinates (1.2 m × 2.1 m grid).",
        ],
        "source": "Flasco et al. 2025, Ricketts 2017.",
        "calibration_status": "HYPOTHETICAL — radius r is the key configurable parameter.",
        "worked_example": (
            "If vine 325 is detected and r = 3 m, then vine 321 at d = 2.4 m is eligible "
            "because 2.4 ≤ 3.0, but vine 310 at d = 4.8 m is not because 4.8 > 3.0."
        ),
    },
    InterventionType.P3_ROW: {
        "name": "P3 — Row Roguing",
        "plain_english": (
            "For each detected diseased vine, remove it and k vines on each side along the same row. "
            "This targets within-row spread, which tends to be stronger than across-row spread "
            "because vines are closer together (1.2 m) within a row than between rows (2.1 m)."
        ),
        "latex": r"M_t = \bigcup_{(u,v)\in D_t} \{(u,v+q) \in V_t : -k \leq q \leq k\}",
        "symbols": {
            r"M_t": "Vines removed in year t",
            r"D_t": "Detected diseased vines, each at row u, position v",
            r"k": "Number of vines removed each side along the row",
            r"V_t": "Currently planted vines (respects row boundaries and gaps)",
        },
        "rationale": "Within-row neighbours share closer proximity; row-aligned removal may better match the spread kernel.",
        "trade_offs": "May remove many healthy vines per row; ignores cross-row risk.",
        "assumptions": ["Row positions are well-defined (variable-length rows respected).", "k is symmetric."],
        "source": "Hypothetical extension of row-based management concepts.",
        "calibration_status": "HYPOTHETICAL — k is the configurable parameter.",
    },
    InterventionType.P4_ZONAL_CUSTOM: {
        "name": "P4i — Custom Zonal Roguing",
        "plain_english": (
            "Divide the vineyard into rectangular zones. "
            "If the fraction of detected diseased vines in a zone exceeds threshold θ, "
            "remove all planted vines in that zone."
        ),
        "latex": (
            r"\text{prevalence}(z,t) = \frac{|\text{detected in zone } z|}{|\text{observed in zone } z|} "
            r"\quad Z_t = \{z : \text{prevalence}(z,t) \geq \theta\} "
            r"\quad M_t = \bigcup_{z \in Z_t} V_t \cap z"
        ),
        "symbols": {
            r"\text{prevalence}(z,t)": "Fraction of observed vines in zone z detected as diseased",
            r"\theta": "Prevalence threshold to trigger zone removal",
            r"Z_t": "Zones with prevalence ≥ θ",
            r"M_t": "All planted vines in triggered zones",
            r"V_t": "Currently planted vines",
        },
        "rationale": "When an area exceeds a disease threshold, clearing the whole zone prevents it becoming a persistent source.",
        "trade_offs": "High removal count; may sacrifice many healthy vines in a large zone.",
        "assumptions": ["Zone boundaries are fixed rectangular blocks.", "Threshold θ is symmetric across zones."],
        "source": "Generalised from Flasco et al. 2025 zonal roguing concept.",
        "calibration_status": "HYPOTHETICAL — zone size and θ are configurable.",
    },
    InterventionType.P4_ZONAL_FLASCO: {
        "name": "P4ii — Flasco Fig. 5 Zonal Presets",
        "plain_english": (
            "Apply one of the four directional removal patterns from Flasco et al. 2025, Fig. 5. "
            "The rule to apply depends on current incidence level and spatial clustering. "
            "⚠️ PENDING: exact geometries not yet verified against the original figure."
        ),
        "latex": r"\text{Pattern chosen by: incidence level} \times \text{clustering (IoD)}",
        "symbols": {
            "incidence": "Fraction of planted vines currently symptomatic",
            "IoD": "Index of dispersion — measures spatial clustering (> 1 = aggregated)",
        },
        "rationale": "Flasco et al. propose geometry-specific removal patterns tuned to the observed spread pattern.",
        "trade_offs": "Pattern is fixed; cannot be smoothly optimised.",
        "assumptions": [
            "⚠️ PENDING VERIFICATION: directional pattern geometries have not been verified against the original paper figure.",
            "Thresholds for 'high/low incidence' and 'aggregated/sparse' are not yet confirmed from the paper.",
        ],
        "source": "Flasco et al. 2025, npj Viruses 3:29, Fig. 5.",
        "calibration_status": "PENDING — not yet verified against original source.",
    },
    InterventionType.P5_TARGETED_TEST: {
        "name": "P5 — Targeted Testing + Removal",
        "plain_english": (
            "Test vines within radius r_test of a detected diseased vine using PCR. "
            "Remove only those that test positive.  This is more precise than neighbor roguing "
            "because it uses lab evidence rather than proximity alone."
        ),
        "latex": (
            r"T_t = \{i \in V_t : \min_{j \in D_t} d(i,j) \leq r_\text{test}\} \quad "
            r"M_t = \{i \in T_t : \text{TestResult}(i,t) = +\}"
        ),
        "symbols": {
            r"T_t": "Vines targeted for testing (within test radius of a detected case)",
            r"D_t": "Previously detected diseased vines",
            r"r_\text{test}": "Testing radius in metres",
            r"M_t": "Vines removed (tested positive only)",
            r"\text{TestResult}(i,t)": "PCR result for vine i at time t (+ or −)",
        },
        "rationale": "PCR can detect infection before symptoms appear, allowing earlier targeted removal.",
        "trade_offs": "PCR tests are expensive; false negatives mean some infections are missed; delays between testing and results are realistic.",
        "assumptions": [
            "Test sensitivity and specificity are configurable (defaults: 90%/99%).",
            "Test results may be delayed by test_delay_years.",
            "The policy does not know the true infection state — only test results.",
        ],
        "source": "Hypothetical PCR-based protocol; sensitivity/specificity from GRBV diagnostics literature.",
        "calibration_status": "HYPOTHETICAL — test parameters are placeholders.",
    },
    InterventionType.P6_REPLANT_ONLY: {
        "name": "P6 — Replanting",
        "plain_english": (
            "A supporting action: replace removed vines with new susceptible ones "
            "after a configurable delay.  Replanted vines start at age 0 — "
            "they produce no yield for several years but eventually restore block productivity."
        ),
        "latex": (
            r"\text{Replant}(i, t_\text{removal} + \Delta) \Rightarrow "
            r"\text{state}[i] = S_\text{replanted}, \; \text{age}[i] = 0"
        ),
        "symbols": {
            r"\Delta": "Replant delay in years after removal",
            r"S_\text{replanted}": "Susceptible but immature (no yield until age ≥ maturity age)",
        },
        "rationale": "Replanting restores long-term productivity but is costly and the new vine is immediately susceptible to reinfection.",
        "trade_offs": "Replanting costs money; the vine is unproductive for years; it can be reinfected immediately.",
        "assumptions": [
            "Replanted vines are susceptible (no immunity).",
            "Yield ramps up gradually with vine age.",
            "A fraction infected_replant_frac can arrive already infected (default 0).",
        ],
        "source": "Standard horticultural replanting; yield curve from Atallah et al. 2015.",
        "calibration_status": "HYPOTHETICAL — replant delay and cost are configurable placeholders.",
    },
}


@router.get("/api/interventions", tags=["Interventions"])
async def get_interventions() -> list[dict]:
    """
    Return all available intervention types with their formulas, plain-English
    descriptions, symbol glossaries, rationale, and calibration status.

    Use this to populate the formula panels in the UI before the user runs anything.
    """
    return list(FORMULA_METADATA.values())


@router.get("/api/compatibility", tags=["Interventions"])
async def get_compatibility() -> list[dict]:
    """
    Return the full compatibility matrix: every (intervention, optimizer) pair
    with compatible=true/false and an explanation of WHY.

    The UI uses this to grey out incompatible optimizer buttons and explain the reason.
    The backend enforces this same registry on every job submission.
    """
    return [entry.model_dump() for entry in get_registry()]


@router.get("/api/compatibility/{intervention}/{optimizer}", tags=["Interventions"])
async def check_compatibility(intervention: str, optimizer: str) -> dict:
    """
    Check whether a specific (intervention, optimizer) pair is allowed.

    Returns `{"compatible": true/false, "reason": "..."}`.
    The reason is always filled — if compatible=false it explains what is missing
    or why the combination is scientifically/algorithmically invalid.
    """
    try:
        i_type = InterventionType(intervention)
        o_type = OptimizerType(optimizer)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    try:
        compatible, reason = is_compatible(i_type, o_type)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"compatible": compatible, "reason": reason, "intervention": intervention, "optimizer": optimizer}
