"""Vineyard geometry: which positions are planted, and how far apart the vines are (no disease here).

Study block (Flasco et al. 2025, npj Viruses 3:29, Methods): 2 ha 'Cabernet franc', Napa County, planted
2008, 44 rows of 114-195 vines, 1.2 m between vines within a row and 2.1 m between rows; 7,729 vines (Results).

The paper gives only the range of row lengths. ``FLASCO_ROW_LENGTHS`` was read off the vine-level grid map
of the same block in Fuchs's CDFA red blotch report of 25 March 2018 (Fig. 1a, p. 3):
https://static.cdfa.ca.gov/PiercesDisease/reports%2f2018%2fFuchs%20Red%20Blotch%20Report%203.25.18.pdf
It reproduces all four published numbers exactly: 44 rows, shortest 114, longest 195, 7,729 positions in total.

Row 0 is the top row of that map and position 0 its left end. The disease focus is at the high-position end,
which Flasco et al. call the eastern edge, so position runs roughly west -> east. Compass bearing of the rows
is not published.

Not known from the sources, so simplified: every row is taken to start on one straight line (the map is a
left-aligned schematic, not a survey), and every position is planted (7,691 of 7,729 were in 2014, per CDFA).
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property

import numpy as np
from scipy import sparse

from .config import VineyardConfig

# fmt: off
FLASCO_ROW_LENGTHS = (
    180, 188, 191, 194,                             # top edge: stepped corner
    *[195] * 20,                                    # full rows; the disease focus is at their right end
    169, 169, 169, 172,                             # notch just below the focus
    191, 191, 191, 191, 191, 191, 189,
    122, 121, 120, 119, 118, 117, 116, 115, 114,    # short rows, tapering by one vine per row
)
# fmt: on


@dataclass(frozen=True)
class VineyardLayout:
    """Planted positions on a (row, pos) grid, with real distances.

    Simulator state is an array of shape ``layout.shape``, meaningful only where ``planted`` is True.
    Vines are also numbered 0..n_vines-1, row by row (as graph nodes).
    """

    planted: np.ndarray  # bool (n_rows, longest row)
    within_row_m: float  # vine to vine along a row
    between_row_m: float  # row to row

    @property
    def shape(self) -> tuple[int, int]:
        return self.planted.shape

    @property
    def n_vines(self) -> int:
        return int(self.planted.sum())

    @property
    def row_lengths(self) -> np.ndarray:
        return self.planted.sum(axis=1)

    @property
    def area_ha(self) -> float:
        """Planted area: each vine occupies one within-row x between-row cell."""
        return self.n_vines * self.within_row_m * self.between_row_m / 1e4

    @cached_property
    def row_pos(self) -> np.ndarray:
        """(n_vines, 2) row and position of each vine, in vine-number order."""
        return np.argwhere(self.planted)

    @cached_property
    def xy(self) -> np.ndarray:
        """(n_vines, 2) coordinates in metres: x along the row, y across rows."""
        return self.row_pos[:, ::-1] * [self.within_row_m, self.between_row_m]

    @cached_property
    def vine_number(self) -> np.ndarray:
        """Grid of vine numbers, -1 where nothing is planted."""
        out = np.full(self.shape, -1)
        out[self.planted] = np.arange(self.n_vines)
        return out

    def neighbor_distances(self, cutoff_m: float) -> sparse.csr_matrix:
        """Symmetric (n_vines, n_vines) distances in metres to vines at most ``cutoff_m`` away."""
        n_rows, n_pos = self.shape
        src, dst, dist = [], [], []
        lag_d = lag_distances(cutoff_m, self.within_row_m, self.between_row_m)
        max_dr, max_dp = lag_d.shape[0] // 2, lag_d.shape[1] // 2
        for dr in range(-max_dr, max_dr + 1):
            for dp in range(-max_dp, max_dp + 1):
                d = lag_d[dr + max_dr, dp + max_dp]
                if d == 0 or not within(d, cutoff_m):
                    continue
                r, p = self.row_pos[:, 0] + dr, self.row_pos[:, 1] + dp
                ok = (r >= 0) & (r < n_rows) & (p >= 0) & (p < n_pos)
                i = np.flatnonzero(ok)
                j = self.vine_number[r[ok], p[ok]]
                i, j = i[j >= 0], j[j >= 0]
                src.append(i)
                dst.append(j)
                dist.append(np.full(len(i), d))
        data, ij = np.concatenate(dist), (np.concatenate(src), np.concatenate(dst))
        return sparse.csr_matrix((data, ij), shape=(self.n_vines, self.n_vines))


def within(d, cutoff_m: float):
    """``d <= cutoff_m``, tolerant of rounding (3 x 2.1 m is not exactly 6.3 in floating point)."""
    return d <= cutoff_m + 1e-9


def lag_distances(cutoff_m: float, within_row_m: float, between_row_m: float) -> np.ndarray:
    """Distances in metres by [row lag, position lag] from a vine at the centre.

    Just large enough to hold every vine within ``cutoff_m``; the corners lie beyond it.
    """
    max_dr, max_dp = (int(cutoff_m / step + 1e-9) for step in (between_row_m, within_row_m))
    rows, pos = np.mgrid[-max_dr : max_dr + 1, -max_dp : max_dp + 1]
    return np.hypot(pos * within_row_m, rows * between_row_m)


def build_layout(cfg: VineyardConfig) -> VineyardLayout:
    if cfg.layout == "flasco":
        lengths = np.array(FLASCO_ROW_LENGTHS)
    elif cfg.layout == "rectangle":
        lengths = np.full(cfg.n_rows, cfg.vines_per_row)
    else:
        raise ValueError(f"unknown layout {cfg.layout!r}")
    planted = np.arange(lengths.max()) < lengths[:, None]
    return VineyardLayout(planted, cfg.within_row_spacing_m, cfg.between_row_spacing_m)
