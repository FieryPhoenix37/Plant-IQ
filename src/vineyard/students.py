"""First vineyard simulation: the school model's students, planted in rows (PROJECT_PLAN.md, Part 2).

Susceptible vine i becomes latent at the school model's rate (src/school/MODEL.md, section 1), with no weights:

    rate_i = alpha * [ p * mean(beta) * I/N  +  (1 - p) / D_i * sum of beta_j over infectious j within the cutoff ]

D_i is vine i's number of neighbours within the cutoff (the school's contact count, so edge vines are not
under-exposed). alpha, p, the beta_j, the latent period and the asymptomatic share are the primary-school values.

Changes from the school, all decided by the team: no recovery, no introductions, no weekends, no isolation.
Also dropped: the degree weighting delta, because contacts are unweighted here. Without recovery the pre-, a- and
symptomatic states spread identically forever, so one infectious state is enough.

Time advances in steps of ``dt`` = 0.1 day, the school runner's ``max_dt``. Rates are held fixed in a step, and
infections get an exact time within it, so they have a well-defined order.
"""

from __future__ import annotations

import numpy as np
from scipy import sparse

from school.params import PRIMARY, SchoolParams

from .layout import VineyardLayout


def gamma_draw(rng: np.random.Generator, mean: float, cv: float, n: int) -> np.ndarray:
    return rng.gamma(1 / cv**2, mean * cv**2, n)


def neighbor_matrix(layout: VineyardLayout, cutoff_m: float) -> sparse.csr_matrix:
    """1 for each pair of vines within the cutoff, 0 otherwise."""
    a = layout.neighbor_distances(cutoff_m)
    a.data[:] = 1.0
    return a


def simulate(
    neighbors: sparse.csr_matrix,
    start: np.ndarray,
    seed: np.random.Generator,
    params: SchoolParams = PRIMARY,
    days: float | None = None,
    dt: float = 0.1,
) -> np.ndarray:
    """One run; ``start`` is a boolean array of vines that are latent on day 0.

    Returns (n_vines,) infection days: 0 for starting vines, inf if never infected.
    """
    rng = seed
    n = len(start)
    days = params.sim_days if days is None else days
    degree = np.diff(neighbors.indptr)
    local_scale = np.divide(1 - params.p_global, degree, out=np.zeros(n), where=degree > 0)

    latent = gamma_draw(rng, *params.latent, n)
    period = gamma_draw(rng, *params.presymptomatic, n) + gamma_draw(rng, *params.symptomatic, n)
    beta = gamma_draw(rng, params.R0, params.R0_cv, n) / period  # daily rate, as in the school
    global_scale = params.p_global * beta.mean() / n

    infected = np.where(start, 0.0, np.inf)
    infectious_at = np.where(start, latent, np.inf)
    infectious = np.zeros(n, dtype=bool)
    pressure = np.zeros(n)  # sum of beta over infectious neighbours

    for step in range(round(days / dt)):
        t = step * dt
        newly = np.flatnonzero(~infectious & (infectious_at <= t))
        if newly.size:
            infectious[newly] = True
            pressure += neighbors[newly].T @ beta[newly]
        susceptible = np.flatnonzero(np.isinf(infected))
        if not susceptible.size:
            break
        rate = params.susceptibility_students * (
            global_scale * infectious.sum() + local_scale[susceptible] * pressure[susceptible]
        )
        with np.errstate(divide="ignore"):
            wait = rng.exponential(size=susceptible.size) / rate
        hit = wait < dt
        infected[susceptible[hit]] = t + wait[hit]
        infectious_at[susceptible[hit]] = infected[susceptible[hit]] + latent[susceptible[hit]]
    return infected


def random_start(n_vines: int, n_start: int, rng: np.random.Generator) -> np.ndarray:
    """Start B: ``n_start`` vines anywhere in the block, drawn afresh each run."""
    start = np.zeros(n_vines, dtype=bool)
    start[rng.choice(n_vines, n_start, replace=False)] = True
    return start


def new_vines(infected: np.ndarray, lo: int, hi: int) -> tuple[np.ndarray, np.ndarray]:
    """Masks of the first ``lo`` infected vines and of the following ones up to ``hi``."""
    if np.isfinite(infected).sum() < hi:
        raise ValueError(f"the run never reached {hi} infected vines")
    order = np.argsort(infected, kind="stable")
    earlier, new = (np.zeros(len(infected), dtype=bool) for _ in range(2))
    earlier[order[:lo]] = True
    new[order[lo:hi]] = True
    return earlier, new
