"""Simulator checks on toy blocks of a few dozen vines (the full block is never simulated here)."""

from dataclasses import replace

import numpy as np
import pytest

from school.params import PRIMARY
from vineyard.config import VineyardConfig
from vineyard.layout import build_layout
from vineyard.observed import observed_year
from vineyard.stats import adjacent_pairs, index_of_dispersion, pattern_measures
from vineyard.students import neighbor_matrix, new_vines, random_start, simulate

TOY = build_layout(VineyardConfig(layout="rectangle", n_rows=6, vines_per_row=10))
A = neighbor_matrix(TOY, 7.3)


def one_start():
    start = np.zeros(TOY.n_vines, dtype=bool)
    start[25] = True
    return start


def test_no_recovery_infects_everyone_eventually():
    days = simulate(A, one_start(), np.random.default_rng(2), replace(PRIMARY, R0=20.0))
    assert days[25] == 0 and np.isfinite(days).all()


def test_reproducible():
    runs = [simulate(A, one_start(), np.random.default_rng(3), days=20) for _ in range(2)]
    assert np.array_equal(*runs)


def test_without_global_spread_infection_moves_only_within_the_cutoff():
    near = neighbor_matrix(TOY, 1.2)  # row neighbours only
    days = simulate(near, one_start(), np.random.default_rng(4), replace(PRIMARY, p_global=0.0, R0=50.0, R0_cv=0.1))
    assert set(TOY.row_pos[np.isfinite(days), 0]) == {2} and np.isfinite(days).sum() == 10


def test_infection_rate_matches_the_equation():
    # All but vine 0 infectious from day 0, no variation: P(vine 0 infected in T) = 1 - exp(-alpha * beta * T * (p*59/60 + 1-p)).
    p = replace(PRIMARY, R0_cv=1e-3, latent=(1e-9, 0.5), presymptomatic=(2.2, 1e-3), symptomatic=(4.0, 1e-3))
    start = np.ones(TOY.n_vines, dtype=bool)
    start[0] = False
    T, n = 5.0, 1500
    hits = np.mean([np.isfinite(simulate(A, start, np.random.default_rng(s), p, days=T)[0]) for s in range(n)])
    # Vines become infectious at the first step after day 0, so exposure lasts T - 0.1.
    expected = 1 - np.exp(-0.6 * 1.5 / 6.2 * (T - 0.1) * (0.2 * 59 / 60 + 0.8))
    assert abs(hits - expected) < 4 * np.sqrt(expected * (1 - expected) / n)


def test_new_vines_split():
    earlier, new = new_vines(np.array([0.0, np.inf, 2.0, 1.0, 0.0]), 2, 3)
    assert earlier.tolist() == [True, False, False, False, True] and new.tolist() == [False] * 3 + [True, False]
    with pytest.raises(ValueError):
        new_vines(np.array([0.0, np.inf]), 1, 2)


def test_random_start_count():
    assert random_start(60, 7, np.random.default_rng(0)).sum() == 7


def test_stats_on_known_patterns():
    d = np.zeros(TOY.n_vines, dtype=bool)
    d[[0, 1, 10, 11]] = True  # one full 2x2 quadrat
    assert adjacent_pairs(TOY, d) == (2, 2)
    assert index_of_dispersion(TOY, d) > 1
    m = pattern_measures(TOY, d, np.eye(60, dtype=bool)[3])
    assert m["dist_mean_m"] == pytest.approx(2.4) and m["position_mean"] == 3 and m["east_share"] == 0


def test_observed_map_counts_and_published_dispersion():
    block = build_layout(VineyardConfig())
    year = observed_year(block)
    assert [(year == y).sum() for y in (2014, 2015, 2016)] == [304, 159, 85]
    # Independent check: Flasco et al. report D = 1.95 for 2014 on 2 x 2 quadrats.
    assert index_of_dispersion(block, year == 2014) == pytest.approx(1.95, abs=0.15)
