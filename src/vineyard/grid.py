"""The distance-weighted local transmission kernel (geometry is in layout.py).

Same structure as the school model (src/school/MODEL.md, section 1): a share ``1 - p_global`` of transmission
is local and ``p_global`` is well mixed over the whole block. For susceptible vine i,

    rate_i = beta * [ p_global * I / N  +  (1 - p_global) * sum_j K(d_ij) * infectious_j ]

K is this kernel: it falls with distance, is zero beyond ``local_cutoff_m`` (the school's "not a contact"), and
sums to 1 over a full neighbourhood. So the 80/20 split is exact for a vine with all its neighbours, and vines
at block edges get less local exposure. Distances are in metres, so spread along a row (1.2 m) is stronger than
across rows (2.1 m).
"""

import numpy as np

from .config import VineyardConfig
from .layout import lag_distances, within


def build_kernel(cfg: VineyardConfig) -> np.ndarray:
    """Kernel over [row lag, position lag]: zero at the centre and beyond the cutoff, summing to 1."""
    d = lag_distances(cfg.local_cutoff_m, cfg.within_row_spacing_m, cfg.between_row_spacing_m)
    if cfg.kernel == "exponential":
        w = np.exp(-d / cfg.alpha)
    elif cfg.kernel == "power":
        w = (1 + d / cfg.alpha) ** (-cfg.kernel_power)
    else:
        raise ValueError(f"unknown kernel {cfg.kernel!r}")
    w[(d == 0) | ~within(d, cfg.local_cutoff_m)] = 0.0
    if w.sum() == 0:
        raise ValueError(f"no vines within local_cutoff_m = {cfg.local_cutoff_m}")
    return w / w.sum()
