"""Routes that serve static vineyard geometry and historical disease maps.

These endpoints do not run any simulation — they just load the existing vineyard
layout (7,729 vines with real coordinates) and the 2014-2016 disease survey data.

GET /api/vineyard  → all vine positions (row, pos, metres)
GET /api/observed  → first-symptom year per vine from the CDFA map
"""

from __future__ import annotations

from functools import lru_cache

from fastapi import APIRouter, HTTPException

from vineyard.config import VineyardConfig
from vineyard.layout import build_layout
from vineyard.observed import observed_year
from vineyard.schemas import ObservedVine, VineCoord, VineyardGeometry, VineyardObserved

router = APIRouter()


@lru_cache(maxsize=1)
def _load_geometry() -> VineyardGeometry:
    """Load once and cache for the lifetime of the process."""
    cfg = VineyardConfig()
    layout = build_layout(cfg)
    vines = [
        VineCoord(
            vine_id=int(i),
            row=int(layout.row_pos[i, 0]),
            pos=int(layout.row_pos[i, 1]),
            x_m=float(layout.xy[i, 0]),
            y_m=float(layout.xy[i, 1]),
        )
        for i in range(layout.n_vines)
    ]
    return VineyardGeometry(
        name="Flasco et al. 2025 Cabernet franc block, Napa County",
        source="Flasco et al. 2025, npj Viruses 3:29; CDFA red blotch report (Fuchs, 2018)",
        n_vines=layout.n_vines,
        n_rows=layout.shape[0],
        within_row_m=layout.within_row_m,
        between_row_m=layout.between_row_m,
        area_ha=layout.area_ha,
        vines=vines,
    )


@lru_cache(maxsize=1)
def _load_observed() -> VineyardObserved:
    cfg = VineyardConfig()
    layout = build_layout(cfg)
    year_arr = observed_year(layout)  # (n_vines,) int, 0 = never observed
    vines = [
        ObservedVine(vine_id=int(i), first_year=int(year_arr[i]))
        for i in range(layout.n_vines)
    ]
    return VineyardObserved(
        source="CDFA red blotch disease survey 2014-2016 (Fuchs, 2018), digitised from Fig. 1a",
        year_range=(2014, 2016),
        vines=vines,
    )


@router.get("/api/vineyard", response_model=VineyardGeometry, tags=["Vineyard"])
async def get_vineyard() -> VineyardGeometry:
    """
    Return the complete vineyard layout: every planted vine's row, position,
    and coordinates in metres.

    **What this is:** The real Flasco et al. 2025 study block — 44 rows,
    7,729 vines, 1.2 m within-row and 2.1 m between-row spacing.

    **What this is NOT:** A synthetic grid.  Every vine ID and coordinate
    matches the published vineyard geometry.
    """
    try:
        return _load_geometry()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/api/observed", response_model=VineyardObserved, tags=["Vineyard"])
async def get_observed() -> VineyardObserved:
    """
    Return the historical GRBV disease survey: which vine was first observed
    symptomatic in 2014, 2015, or 2016.

    **Important caveat:** These are SYMPTOMATIC vines, not infected vines.
    Latent infections (pre-symptom) are not captured.  The simulation tracks
    true infection state, which is unknown in the field.
    """
    try:
        return _load_observed()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
