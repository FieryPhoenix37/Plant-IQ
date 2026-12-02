"""Observed disease map of the study block, 2014-2016 (provenance: scripts/digitize_cdfa_map.py)."""

from pathlib import Path

import numpy as np

from .layout import VineyardLayout

MAP_CSV = Path(__file__).parent / "data" / "cdfa_map_2014_2016.csv"


def observed_year(layout: VineyardLayout) -> np.ndarray:
    """(n_vines,) first year each vine was mapped as diseased; 0 if not by 2016."""
    rows, pos, year = np.loadtxt(MAP_CSV, delimiter=",", skiprows=1, dtype=int).T
    vine = layout.vine_number[rows, pos]
    if (vine < 0).any():
        raise ValueError("the map has diseased vines outside this layout")
    out = np.zeros(layout.n_vines, dtype=int)
    out[vine] = year
    return out
