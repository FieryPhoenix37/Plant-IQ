"""Risk-ranking heuristic: fast candidate scoring for testing/removal prioritisation.

Risk score is a heuristic — it is NOT an NPV optimum. It is useful for:
  - Prioritising which vines to test when budget is limited
  - Generating candidate subsets for further evaluation
  - Understanding spatial risk patterns

Formula:
    Risk_i = P(i infectious) × Σ_j K(d_ij) × P(j susceptible)

Where:
  P(i infectious) = 1 if state[i] ∈ {I_PRE, I_SYM, I_ASYM}
                  = 0.5 if state[i] == E (latent, partly infectious)
                  = 0 otherwise
  K(d_ij) = transmission kernel weight from grid.py
  P(j susceptible) = 1 if state[j] ∈ {S, REPLANTED}, 0 otherwise

This is an approximation. It does not account for multi-step transmission chains
or economic value. Use it as a fast pre-filter, not a final decision.
"""

from __future__ import annotations

import numpy as np

from vineyard.config import VineyardConfig
from vineyard.grid import build_kernel
from vineyard.layout import VineyardLayout, lag_distances, within
from vineyard.schemas import SimConfig, VineState
from scipy import sparse

S = int(VineState.S)
E = int(VineState.E)
I_PRE = int(VineState.I_PRE)
I_SYM = int(VineState.I_SYM)
I_ASYM = int(VineState.I_ASYM)
R = int(VineState.R)
REPLANTED = int(VineState.REPLANTED)


def compute_risk_scores(
    layout: VineyardLayout,
    state: np.ndarray,
    sim_cfg: SimConfig,
) -> np.ndarray:
    """Compute (n_vines,) risk scores.

    Risk_i = P(i infectious) × Σ_j K(d_ij) × P(j susceptible)

    Heuristic approximation — not an NPV estimate.
    """
    n = layout.n_vines

    # P(infectious)
    p_infectious = np.zeros(n)
    p_infectious[np.isin(state, [I_PRE, I_SYM, I_ASYM])] = 1.0
    p_infectious[state == E] = 0.5  # partially — infectious potential, not yet transmitting

    # P(susceptible)
    p_susceptible = np.zeros(n)
    p_susceptible[np.isin(state, [S, REPLANTED])] = 1.0

    # Kernel weights
    vcfg = VineyardConfig(
        layout="flasco",
        within_row_spacing_m=layout.within_row_m,
        between_row_spacing_m=layout.between_row_m,
        kernel=sim_cfg.kernel,
        alpha=sim_cfg.alpha,
        kernel_power=sim_cfg.kernel_power,
        local_cutoff_m=sim_cfg.local_cutoff_m,
    )
    kernel = build_kernel(vcfg)

    # Build sparse kernel matrix
    n_rows, n_pos = layout.shape
    vine_number = layout.vine_number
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
            src_list.append(j)   # source (infectious)
            dst_list.append(i)   # destination (susceptible neighbour)
            val_list.append(np.full(len(i), k_val))

    if src_list:
        data = np.concatenate(val_list)
        ij = (np.concatenate(dst_list), np.concatenate(src_list))
        kernel_mat = sparse.csr_matrix((data, ij), shape=(n, n))
    else:
        kernel_mat = sparse.csr_matrix((n, n))

    # Risk_i = p_infectious[i] × (kernel_mat @ p_susceptible)[i]
    # Measures: how much infectious pressure from i reaches susceptible vines
    susceptible_reach = kernel_mat @ p_susceptible  # how much susceptible neighbourhood vine i has
    risk = p_infectious * susceptible_reach
    return risk


def rank_candidates(
    candidate_vine_ids: list[int],
    layout: VineyardLayout,
    state: np.ndarray,
    sim_cfg: SimConfig,
    top_k: int,
) -> list[tuple[int, float, dict]]:
    """Return top_k candidates sorted by descending risk score.

    Returns list of (vine_id, score, breakdown_dict) for explainability.
    The breakdown_dict contains the components of the risk score for display.
    """
    risk = compute_risk_scores(layout, state, sim_cfg)

    # Restrict to candidates only
    cand_arr = np.array(candidate_vine_ids)
    cand_scores = risk[cand_arr]
    order = np.argsort(cand_scores)[::-1]
    top = order[:top_k]

    n_rows, n_pos = layout.shape

    result = []
    for idx in top:
        vid = int(cand_arr[idx])
        score = float(cand_scores[idx])
        row, pos = layout.row_pos[vid]
        breakdown = {
            "vine_id": vid,
            "row": int(row),
            "pos": int(pos),
            "x_m": float(layout.xy[vid, 0]),
            "y_m": float(layout.xy[vid, 1]),
            "current_state": int(state[vid]),
            "risk_score": score,
            "p_infectious": 1.0 if state[vid] in (I_PRE, I_SYM, I_ASYM) else (0.5 if state[vid] == E else 0.0),
        }
        result.append((vid, score, breakdown))

    return result
