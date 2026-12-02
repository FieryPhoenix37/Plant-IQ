import numpy as np
import pytest

from vineyard.config import VineyardConfig
from vineyard.grid import build_kernel


@pytest.mark.parametrize("form", ["exponential", "power"])
def test_kernel_shape_center_and_sum(form):
    k = build_kernel(VineyardConfig(kernel=form))
    assert k.shape == (7, 13)  # 7.3 m reaches 3 rows across and 6 vines along
    assert k[3, 6] == 0.0
    assert k.sum() == pytest.approx(1)
    assert np.allclose(k, k[::-1, ::-1])


def test_cutoff_in_metres():
    k = build_kernel(VineyardConfig())
    r, p = 3, 6
    assert k[r, p + 6] > 0  # 7.2 m along the row
    assert k[r + 3, p] > 0  # 6.3 m across rows
    assert k[r + 3, p + 3] > 0  # 7.26 m, third diagonal
    assert k[r + 3, p + 4] == 0  # 7.92 m
    assert k[r + 1, p + 6] == 0  # 7.5 m


def test_cutoff_on_an_exact_lag_is_included():
    assert build_kernel(VineyardConfig(local_cutoff_m=6.3)).shape == (7, 11)


def test_empty_neighbourhood_rejected():
    with pytest.raises(ValueError):
        build_kernel(VineyardConfig(local_cutoff_m=1.0))


def test_within_row_stronger_than_across_row():
    k = build_kernel(VineyardConfig())
    assert k[3, 7] > k[4, 6]
