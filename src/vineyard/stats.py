"""Spatial statistics of a set of diseased vines (boolean arrays over vines, in vine-number order)."""

from __future__ import annotations

import numpy as np
from scipy.spatial import cKDTree

from .layout import VineyardLayout


def index_of_dispersion(layout: VineyardLayout, diseased: np.ndarray, q: int = 2) -> float:
    """Observed / binomial variance of counts in q x q quadrats (Flasco Methods); 1 = random, > 1 = aggregated.

    Quadrats tile the grid from (row 0, pos 0); only fully planted ones are used.
    """
    grid = np.zeros(layout.shape)
    grid[layout.planted] = diseased
    nr, nc = (s // q for s in layout.shape)

    def sums(a):
        return a[: nr * q, : nc * q].reshape(nr, q, nc, q).sum(axis=(1, 3))

    x = sums(grid)[sums(layout.planted.astype(int)) == q * q]
    p = x.mean() / q**2
    return float(x.var(ddof=1) / (q**2 * p * (1 - p)))


def adjacent_pairs(layout: VineyardLayout, diseased: np.ndarray) -> tuple[int, int]:
    """Number of adjacent vine pairs that are both diseased: (same row, across rows)."""
    grid = np.zeros(layout.shape, dtype=bool)
    grid[layout.planted] = diseased
    return int((grid[:, 1:] & grid[:, :-1]).sum()), int((grid[1:] & grid[:-1]).sum())


def pattern_measures(layout: VineyardLayout, earlier: np.ndarray, new: np.ndarray) -> dict[str, float]:
    """Where the ``new`` diseased vines are, given the ``earlier`` ones."""
    dist = cKDTree(layout.xy[earlier]).query(layout.xy[new])[0]
    position = layout.row_pos[new, 1]
    both = earlier | new
    same_row, across = adjacent_pairs(layout, both)
    return {
        "dist_mean_m": float(dist.mean()),
        "dist_median_m": float(np.median(dist)),
        "position_mean": float(position.mean()),
        "east_share": float((position >= 0.7 * layout.shape[1]).mean()),  # last 30% of the block's length
        "pairs_same_row": same_row,
        "pairs_across": across,
        "dispersion_2x2": index_of_dispersion(layout, both),
    }
