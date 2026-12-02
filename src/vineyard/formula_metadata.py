"""Formula and explainability metadata for all interventions and optimizers.

This module is the single source of truth for:
  - LaTeX formula strings (used by React KaTeX renderer)
  - Symbol glossaries with units and provenance
  - Plain-English descriptions
  - Scientific trade-offs and assumptions
  - Calibration flags: 'literature' | 'hypothetical' | 'calibrated' | 'legacy'

The UI reads this at startup to populate formula panels, tooltips, and
the Assumptions/Methods section. All formulas must stay in sync with
the corresponding Python policy/sim code.
"""

from __future__ import annotations

FORMULA_METADATA: dict[str, dict] = {

    # =========================================================
    # Disease model
    # =========================================================
    "GRBV_HAZARD": {
        "title": "GRBV Proposed Infection Hazard",
        "latex": (
            r"\lambda_i(t) = \alpha_i \Bigl["
            r"\mu + (1-p)\sum_{j\,\text{inf}} \beta_j\, K(d_{ij})"
            r"+ p\,\bar\beta\,\frac{I}{N}\Bigr]"
        ),
        "infection_prob_latex": (
            r"P(\text{vine }i\text{ infected in step }\Delta t) = 1 - e^{-\lambda_i \Delta t}"
        ),
        "symbol_table": [
            {"symbol": r"\lambda_i(t)", "meaning": "Instantaneous infection hazard for vine i at time t", "units": "/year", "source": "hypothetical"},
            {"symbol": r"\alpha_i", "meaning": "Susceptibility of vine i (1.0 for all vines currently)", "units": "dimensionless", "source": "hypothetical"},
            {"symbol": r"\mu", "meaning": "Background influx hazard (infection from outside the block)", "units": "/year", "source": "hypothetical — 0.001"},
            {"symbol": r"\beta_j", "meaning": "Local transmission rate from infectious vine j", "units": "/year", "source": "hypothetical — 0.3"},
            {"symbol": r"K(d_{ij})", "meaning": "Spatial kernel: how infection pressure decays with distance d between vines i and j", "units": "dimensionless, sums to 1", "source": "hypothetical"},
            {"symbol": r"d_{ij}", "meaning": "Physical distance between vines i and j in metres", "units": "metres", "source": "measured from layout"},
            {"symbol": r"p", "meaning": "Fraction of transmission from well-mixed (global) contact", "units": "dimensionless", "source": "hypothetical — 0.0 (fully local)"},
            {"symbol": r"\bar\beta", "meaning": "Mean transmission rate across all infectious vines", "units": "/year", "source": "hypothetical"},
            {"symbol": r"I/N", "meaning": "Fraction of planted vines currently infectious", "units": "dimensionless", "source": "computed"},
            {"symbol": r"\Delta t", "meaning": "Simulation time step (1 year for annual management)", "units": "years", "source": "configured"},
        ],
        "plain_english": (
            "Each vine has a risk of becoming infected each year. "
            "That risk depends on: (1) background infection pressure from outside the block (μ), "
            "(2) how close the vine is to other infected vines — nearby infected vines contribute "
            "more infection pressure than distant ones (the K kernel), and "
            "(3) an optional well-mixed component where all infectious vines contribute equally. "
            "The kernel K decays with distance, so infection spreads more easily along rows (1.2 m spacing) "
            "than across rows (2.1 m spacing)."
        ),
        "kernel_latex": r"K(d) = \frac{e^{-d/a}}{\sum_{j \neq i} e^{-d_{ij}/a}}, \quad d \leq d_{\max}",
        "why_it_matters": "Understanding how infection spreads spatially tells us where to focus management effort.",
        "limitations": (
            "This is a RESEARCH PROTOTYPE model. Parameters are HYPOTHETICAL — not calibrated to field data. "
            "The model fails to reproduce the strong eastern hotspot seen in 2015 field data. "
            "Do not use for forecasting or investment decisions."
        ),
        "calibration_flag": "hypothetical",
        "source": "Proposed GRBV model — not from established GRBV biology",
    },

    "EXPONENTIAL_KERNEL": {
        "title": "Exponential Spatial Kernel",
        "latex": r"K(d_{ij}) = \frac{e^{-d_{ij}/a}}{\sum_{j'} e^{-d_{ij'}/a}},\quad d_{ij} \leq d_{\max}",
        "symbol_table": [
            {"symbol": r"d_{ij}", "meaning": "Distance in metres between vines i and j", "units": "m", "source": "measured"},
            {"symbol": r"a", "meaning": "Kernel scale parameter (larger = slower decay = longer-range spread)", "units": "m", "source": "hypothetical — 1.0 m"},
            {"symbol": r"d_{\max}", "meaning": "Maximum neighbourhood radius beyond which K=0", "units": "m", "source": "configured — 7.3 m"},
        ],
        "plain_english": (
            "The exponential kernel says that an infectious vine's contribution to its neighbour's infection risk "
            "falls off exponentially with distance. At distance a, the contribution has fallen to 1/e ≈ 37% "
            "of what it would be at distance 0. The kernel is normalised so that contributions sum to 1 "
            "over the neighbourhood, keeping the total hazard on the same scale regardless of vine density."
        ),
        "calibration_flag": "hypothetical",
    },

    # =========================================================
    # Interventions
    # =========================================================
    "P0_NO_ACTION": {
        "title": "P0: No Action (Control Baseline)",
        "latex": r"M_t = \emptyset \quad \forall t",
        "symbol_table": [
            {"symbol": r"M_t", "meaning": "Set of vines removed at time t", "units": "vine IDs", "source": "definition"},
        ],
        "plain_english": (
            "No vines are removed, tested, or replanted. Disease spreads unchecked. "
            "This is the control/baseline against which all other interventions are compared."
        ),
        "why_it_matters": "Without a baseline, we cannot measure the benefit (or cost) of any intervention.",
        "trade_off": "Disease may spread widely, reducing yield. But no intervention costs are incurred.",
        "calibration_flag": "none",
        "source": "Control baseline — no literature reference needed",
    },

    "P1_INDIVIDUAL": {
        "title": "P1: Individual Roguing",
        "latex": r"M_t = D_t",
        "symbol_table": [
            {"symbol": r"M_t", "meaning": "Set of vines proposed for removal at time t", "units": "vine IDs", "source": "definition"},
            {"symbol": r"D_t", "meaning": "Set of detected infected vines at time t (by chosen observation method)", "units": "vine IDs", "source": "observation model"},
        ],
        "plain_english": (
            "Remove every vine that has been detected as infected. "
            "'Detected' depends on the chosen observation method: visual survey finds symptomatic vines, "
            "PCR finds all detectable infections, oracle knows the true state."
        ),
        "why_it_helps": (
            "Removes known sources of infection before they spread further. "
            "Straightforward and low-cost relative to wider-area removal."
        ),
        "trade_off": (
            "Misses latent (pre-symptomatic) vines that are infectious but not yet detected. "
            "Disease can continue spreading from undetected vines."
        ),
        "calibration_flag": "literature",
        "source": "Standard disease management practice",
    },

    "P2_NEIGHBOR": {
        "title": "P2: Neighbor Roguing",
        "latex": r"M_t = \{i \in V_t : \min_{j \in D_t} d(i,j) \leq r\}",
        "symbol_table": [
            {"symbol": r"M_t", "meaning": "Set of vines proposed for removal at time t", "units": "vine IDs", "source": "definition"},
            {"symbol": r"V_t", "meaning": "Currently planted vines at time t", "units": "vine IDs", "source": "layout"},
            {"symbol": r"D_t", "meaning": "Detected infected vines at time t", "units": "vine IDs", "source": "observation model"},
            {"symbol": r"d(i,j)", "meaning": "Physical Euclidean distance between vines i and j in metres", "units": "metres", "source": "measured from layout"},
            {"symbol": r"r", "meaning": "Removal radius — user-configurable (default 3 m)", "units": "metres", "source": "user parameter"},
        ],
        "plain_english": (
            "Remove every vine that is within r metres of any detected infected vine. "
            "This catches vines that may be infected but not yet showing symptoms. "
            "Since GRBV spreads over short distances, nearby vines are at higher risk."
        ),
        "worked_example": (
            "If vine 325 is detected as infected and vine 321 is 2.4 m away with r = 3.0 m: "
            "d(321, 325) = 2.4 m ≤ 3.0 m, so vine 321 is added to M_t."
        ),
        "why_it_helps": (
            "Catches latent infections in the immediate neighbourhood before they become new symptom sources. "
            "The spatial kernel shows that nearby vines receive the most infection pressure."
        ),
        "trade_off": (
            "Larger r removes more healthy vines unnecessarily, increasing removal cost and lost production. "
            "Smaller r may miss undetected infections just outside the radius."
        ),
        "calibration_flag": "hypothetical",
        "source": "Standard epidemiological practice; radius parameter is HYPOTHETICAL",
    },

    "P3_ROW": {
        "title": "P3: Row Roguing",
        "latex": r"M_t = \bigcup_{(u,v) \in D_t} \{(u, v+q) \in V_t : -k \leq q \leq k\}",
        "symbol_table": [
            {"symbol": r"M_t", "meaning": "Set of vines proposed for removal at time t", "units": "vine IDs", "source": "definition"},
            {"symbol": r"(u, v)", "meaning": "Row u, position v of a detected vine", "units": "integer indices", "source": "layout"},
            {"symbol": r"k", "meaning": "Number of positions each side along the row to remove (default 2)", "units": "vine positions", "source": "user parameter"},
            {"symbol": r"q", "meaning": "Position offset from detected vine: q ∈ {-k, ..., 0, ..., k}", "units": "vine positions", "source": "definition"},
        ],
        "plain_english": (
            "For each detected infected vine in row u at position v, remove all vines in that same row "
            "within k steps either side: positions v-k, ..., v-1, v, v+1, ..., v+k. "
            "k=2 means remove 5 vines per detected case (the case plus 2 each side). "
            "Respects the actual row lengths — no removal beyond the end of a row."
        ),
        "why_it_helps": "GRBV spreads preferentially along rows (shorter distance = stronger kernel). Row removal targets the highest-risk neighbours.",
        "trade_off": "Removes vines along the row regardless of across-row spread. May miss infections in adjacent rows while over-removing along the detected row.",
        "calibration_flag": "hypothetical",
        "source": "Row-based spatial management practice; k parameter is HYPOTHETICAL",
    },

    "P4_ZONAL_CUSTOM": {
        "title": "P4i: Custom Zonal Roguing",
        "latex": (
            r"\text{prevalence}(z,t) = \frac{|\{i \in z : i \in D_t\}|}{|\{i \in z : i \in V_t\}|};"
            r"\quad M_t = \bigcup_{z:\,\text{prevalence}(z,t)\,\geq\,\theta} z"
        ),
        "symbol_table": [
            {"symbol": r"\text{prevalence}(z,t)", "meaning": "Fraction of observed planted vines in zone z that are detected as infected", "units": "0–1", "source": "computed"},
            {"symbol": r"z", "meaning": "A zone (rectangular block of zone_rows × zone_pos vine positions)", "units": "set of vine IDs", "source": "user-defined geometry"},
            {"symbol": r"\theta", "meaning": "Prevalence threshold — zones at or above this fraction are cleared (default 0.20 = 20%)", "units": "fraction", "source": "user parameter"},
            {"symbol": r"D_t", "meaning": "Detected infected vines at time t", "units": "vine IDs", "source": "observation model"},
            {"symbol": r"V_t", "meaning": "Currently planted vines", "units": "vine IDs", "source": "layout"},
        ],
        "plain_english": (
            "Divide the vineyard into rectangular zones. "
            "For each zone, compute: (detected infected vines) ÷ (all planted vines in zone). "
            "If that fraction is ≥ θ, remove ALL planted vines in the zone, even if some appear healthy. "
            "θ=0.20 means: clear any zone where ≥ 20% of vines are detected infected."
        ),
        "why_it_helps": "When disease is concentrated in a zone, targeted zone clearance may prevent spread more cost-effectively than vine-by-vine removal.",
        "trade_off": "Many healthy vines are removed (collateral damage). Higher θ means less collateral damage but slower response.",
        "calibration_flag": "hypothetical",
        "source": "Spatial management practice; threshold and zone geometry are HYPOTHETICAL",
    },

    "P4_ZONAL_FLASCO": {
        "title": "P4ii: Flasco Fig. 5 Directional Presets",
        "latex": r"\text{[PENDING VERIFICATION]}",
        "symbol_table": [],
        "plain_english": (
            "Flasco et al. 2025 (npj Viruses 3:29, Fig. 5) describe directional removal patterns "
            "(6, 8, 24, or 48 neighbors) chosen based on current incidence and spatial clustering. "
            "These presets have NOT been verified against the original paper figure. "
            "They are not implemented until verified."
        ),
        "status": "PENDING: Exact Fig. 5 geometry not verified. Do not use for research.",
        "calibration_flag": "pending",
        "source": "Flasco et al. 2025, npj Viruses 3:29, Fig. 5 — PENDING VERIFICATION",
    },

    "P5_TARGETED_TEST": {
        "title": "P5: Targeted Testing + Removal",
        "latex": (
            r"T_t = \{i \in V_t : \min_{j \in D_t} d(i,j) \leq r_{\text{test}}\};"
            r"\quad M_t = \{i \in T_t : \text{TestResult}(i,t) = +\} \cup D_t"
        ),
        "symbol_table": [
            {"symbol": r"T_t", "meaning": "Set of vines selected for PCR testing at time t (within r_test of a detected vine)", "units": "vine IDs", "source": "computed"},
            {"symbol": r"r_{\text{test}}", "meaning": "Test radius — test all vines within this distance of detected cases", "units": "metres", "source": "user parameter"},
            {"symbol": r"M_t", "meaning": "Vines proposed for removal: PCR-positive vines plus originally detected vines", "units": "vine IDs", "source": "definition"},
            {"symbol": r"\text{TestResult}(i,t)", "meaning": "PCR test outcome for vine i at time t (+/−), applied with sensitivity and specificity", "units": "positive/negative", "source": "stochastic model"},
            {"symbol": r"D_t", "meaning": "Visually detected infected vines", "units": "vine IDs", "source": "observation model"},
        ],
        "plain_english": (
            "Test all vines within r_test metres of any detected case using PCR. "
            "Remove: (1) all originally detected vines, and (2) all vines that test PCR-positive. "
            "PCR can detect infections before symptoms appear. "
            "Test sensitivity (default 90%) means 10% of truly infected vines test negative. "
            "Test specificity (default 99%) means 1% of healthy vines test positive (false alarms)."
        ),
        "why_it_helps": "Finds latent infections before they become symptom sources, enabling earlier removal.",
        "trade_off": "Testing is expensive. False positives remove healthy vines. Test results may be delayed.",
        "calibration_flag": "hypothetical",
        "source": "PCR-based testing practice; parameters are HYPOTHETICAL",
    },

    "P6_REPLANT": {
        "title": "P6: Replanting",
        "latex": r"\text{Replant}(i, t) = \mathbb{1}[s_i(t) = R] \cdot \mathbb{1}[t - t^{\text{remove}}_i \geq \Delta_{\text{replant}}]",
        "symbol_table": [
            {"symbol": r"s_i(t)", "meaning": "State of vine i at time t (R = removed/empty)", "units": "state", "source": "simulator"},
            {"symbol": r"t^{\text{remove}}_i", "meaning": "Year vine i was removed", "units": "year", "source": "event log"},
            {"symbol": r"\Delta_{\text{replant}}", "meaning": "Replanting delay (years before replanting after removal)", "units": "years", "source": "user parameter"},
        ],
        "plain_english": (
            "After a vine is removed, the empty position can be replanted after a user-specified delay. "
            "The new vine starts susceptible (age 0) and produces no fruit for the first few years. "
            "Replanting restores future production capacity but adds cost now."
        ),
        "trade_off": "Replanting costs money immediately but recovers long-term yield. Longer delay = more lost production but possibly lower risk of re-infection.",
        "calibration_flag": "hypothetical",
        "source": "Standard vineyard practice; delay and costs are HYPOTHETICAL",
    },

    # =========================================================
    # Economics
    # =========================================================
    "NPV": {
        "title": "Net Present Value (NPV)",
        "latex": (
            r"\text{NPV}(\pi) = \sum_{t=0}^{T} \frac{\text{Revenue}_t - \text{Costs}_t}{(1+r)^t}"
        ),
        "symbol_table": [
            {"symbol": r"\pi", "meaning": "Management policy (which interventions to apply each year)", "units": "policy", "source": "user choice"},
            {"symbol": r"\text{Revenue}_t", "meaning": "Total revenue from vine production in year t", "units": "$", "source": "HYPOTHETICAL"},
            {"symbol": r"\text{Costs}_t", "meaning": "Total costs in year t (operating + testing + removal + replanting)", "units": "$", "source": "HYPOTHETICAL"},
            {"symbol": r"r", "meaning": "Annual discount rate (default 4% — standard agricultural assumption)", "units": "fraction/year", "source": "user parameter"},
            {"symbol": r"T", "meaning": "Planning horizon in years (default 20)", "units": "years", "source": "user parameter"},
        ],
        "revenue_latex": (
            r"\text{Revenue}_t = \sum_{i\,\text{planted, mature}} Y_i(t) \cdot p"
            r"\quad\text{where }Y_i(t) = y_{\max}\cdot f_{\text{age}}\cdot(1 - \ell\cdot\mathbb{1}[s_i = I_{\text{sym}}])"
        ),
        "cost_breakdown": {
            "operating": "Annual management per planted vine",
            "testing": "Per-vine PCR cost × vines tested",
            "removal": "Per-vine removal cost × vines removed",
            "replant": "Planting + establishment cost × vines replanted",
        },
        "plain_english": (
            "NPV measures the total economic value of a management strategy over the planning horizon, "
            "accounting for the fact that money today is worth more than money in the future (discounting). "
            "A higher NPV means a better economic outcome. "
            "A strategy that removes many vines may reduce disease but also reduce production revenue — "
            "NPV captures this trade-off."
        ),
        "calibration_flag": "hypothetical",
        "source": "Standard financial analysis; ALL PARAMETER VALUES ARE HYPOTHETICAL PLACEHOLDERS",
        "warning": "These economics are for demonstration only. Do not use for investment decisions.",
    },

    # =========================================================
    # Optimizers
    # =========================================================
    "GRID_SEARCH": {
        "title": "Grid Search",
        "latex": r"r^* = \operatorname{argmax}_{r \in \mathcal{R}} \hat{E}[\text{NPV}(r)]",
        "symbol_table": [
            {"symbol": r"r^*", "meaning": "Best parameter value found in the grid", "units": "depends on param", "source": "search"},
            {"symbol": r"\mathcal{R}", "meaning": "Finite set of candidate values to evaluate (the 'grid')", "units": "depends on param", "source": "user-defined"},
            {"symbol": r"\hat{E}[\text{NPV}(r)]", "meaning": "Estimated expected NPV for parameter value r (mean across n replicate runs)", "units": "$", "source": "simulation"},
        ],
        "plain_english": (
            "Try every value in the user-defined grid. For each value, run the simulation n times "
            "and estimate the expected NPV. Select the value with the highest estimated NPV. "
            "The result is the best of the values actually tested — not necessarily the global optimum."
        ),
        "limitation": "Only finds the best within the specified grid. Add more values or a finer grid for more precision.",
        "calibration_flag": "none",
    },

    "GREEDY": {
        "title": "Greedy Vine/Zone Selection",
        "latex": (
            r"S^* \approx \operatorname{argmax}_{S \subseteq \mathcal{C},\,c(S)\leq B}"
            r"\hat{E}[\text{NPV}(S)]"
            r"\quad\text{via: }c^* = \operatorname{argmax}_{c \notin S}\Delta_c\text{NPV}(S)"
        ),
        "symbol_table": [
            {"symbol": r"S^*", "meaning": "Selected subset of vines or zones to remove", "units": "vine/zone IDs", "source": "search"},
            {"symbol": r"\mathcal{C}", "meaning": "Set of candidate vines or zones eligible for removal", "units": "vine/zone IDs", "source": "policy + observations"},
            {"symbol": r"B", "meaning": "Annual budget constraint", "units": "$", "source": "user parameter"},
            {"symbol": r"\Delta_c\text{NPV}(S)", "meaning": "Marginal NPV gain from adding candidate c to current selection S", "units": "$", "source": "simulation"},
        ],
        "plain_english": (
            "Start with no vines selected. At each step, find the unselected candidate that adds the most "
            "expected NPV (the 'marginal gain'). Add it if the gain is positive and there is enough budget. "
            "Stop when budget is exhausted or no candidate adds value. "
            "This is a heuristic — it does not guarantee the optimal subset, but it is fast and practical."
        ),
        "limitation": "Greedy may miss combinations where two jointly selected vines have higher NPV than either alone.",
        "calibration_flag": "none",
    },

    "RISK_RANKING": {
        "title": "Risk-Based Candidate Ranking",
        "latex": (
            r"\text{Risk}_i = P(i\,\text{inf}) \times \sum_j K(d_{ij}) \cdot P(j\,\text{sus})"
        ),
        "symbol_table": [
            {"symbol": r"\text{Risk}_i", "meaning": "Risk score for vine i", "units": "dimensionless", "source": "computed"},
            {"symbol": r"P(i\,\text{inf})", "meaning": "Estimated probability that vine i is infectious (1 if I_SYM/I_PRE/I_ASYM, 0.5 if latent E, 0 otherwise)", "units": "probability", "source": "approximate"},
            {"symbol": r"K(d_{ij})", "meaning": "Spatial kernel weight (same as transmission kernel)", "units": "dimensionless", "source": "model"},
            {"symbol": r"P(j\,\text{sus})", "meaning": "1 if vine j is susceptible, 0 otherwise", "units": "probability", "source": "state"},
        ],
        "plain_english": (
            "Score each vine by its potential to spread disease: "
            "how infectious is it, and how many susceptible vines are within reach? "
            "High-scoring vines are both more likely to be infectious AND have more susceptible neighbours. "
            "This is a FAST HEURISTIC — it does not compute NPV. Use it to prioritise test candidates, "
            "not as a final removal decision."
        ),
        "limitation": "Does not account for economics. High-risk vines may still not be worth removing if removal cost exceeds NPV benefit.",
        "calibration_flag": "hypothetical",
    },

    "GENETIC": {
        "title": "Genetic Algorithm",
        "latex": (
            r"\boldsymbol{\theta}^* = \operatorname{argmax}_{\boldsymbol{\theta}\in\Theta}"
            r"\hat{E}[\text{NPV}(\pi_{\boldsymbol{\theta}})]"
            r"\quad\text{via evolution over }G\text{ generations}"
        ),
        "symbol_table": [
            {"symbol": r"\boldsymbol{\theta}", "meaning": "Chromosome: vector of continuous policy parameters (e.g. radius, delay)", "units": "depends on params", "source": "search"},
            {"symbol": r"\Theta", "meaning": "Feasible parameter space (product of bounds per parameter)", "units": "depends on params", "source": "user-defined"},
            {"symbol": r"G", "meaning": "Number of generations", "units": "integer", "source": "user parameter"},
        ],
        "plain_english": (
            "Evolve a population of candidate parameter sets over many generations. "
            "Better-performing sets (higher expected NPV) are more likely to be selected as 'parents' "
            "for the next generation, combined (crossover), and slightly randomised (mutation). "
            "Over generations, the population converges toward high-NPV parameter regions. "
            "This is a heuristic — no guarantee of global optimality."
        ),
        "limitation": "Requires many simulation evaluations. May converge to local optima.",
        "calibration_flag": "none",
    },

    "BAYESIAN": {
        "title": "Bayesian Optimization (Optuna TPE)",
        "latex": (
            r"\boldsymbol{\theta}^* \approx \operatorname{argmax}_{\boldsymbol{\theta}} \hat{E}[\text{NPV}(\boldsymbol{\theta})]"
            r"\quad\text{via TPE surrogate model}"
        ),
        "symbol_table": [
            {"symbol": r"\boldsymbol{\theta}", "meaning": "Policy parameter vector", "units": "depends on params", "source": "search"},
            {"symbol": r"\text{TPE}", "meaning": "Tree-structured Parzen Estimator: a probabilistic model that learns which parameter regions give high NPV", "units": "model", "source": "Optuna library"},
        ],
        "plain_english": (
            "Instead of randomly trying parameter values, Bayesian optimisation builds a model of the NPV "
            "surface from past trials. It then suggests the next value most likely to improve NPV, "
            "balancing exploration (try new regions) and exploitation (refine promising regions). "
            "More sample-efficient than grid search for multi-dimensional parameter spaces."
        ),
        "limitation": "Requires the optuna library. Best suited for 2–10 continuous parameters.",
        "calibration_flag": "none",
    },
}


def get_formula(key: str) -> dict:
    """Return formula metadata for the given key, or raise KeyError."""
    if key not in FORMULA_METADATA:
        raise KeyError(f"No formula metadata for key {key!r}. Available: {list(FORMULA_METADATA)}")
    return FORMULA_METADATA[key]


def all_formula_keys() -> list[str]:
    return list(FORMULA_METADATA.keys())
