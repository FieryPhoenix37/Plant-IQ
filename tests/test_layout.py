"""Part 2 geometry: the layout matches the published block and its distances are right."""

import numpy as np
import pytest

from vineyard.config import VineyardConfig
from vineyard.grid import build_kernel
from vineyard.layout import build_layout


@pytest.fixture(scope="module")
def block():
    return build_layout(VineyardConfig())


def test_matches_flasco_published_numbers(block):
    assert block.shape == (44, 195)
    assert (block.row_lengths.min(), block.row_lengths.max()) == (114, 195)
    assert block.n_vines == 7729
    assert block.area_ha == pytest.approx(2.0, abs=0.06)  # "2 ha", from spacing x vines: not an input


def test_rectangle_option():
    rect = build_layout(VineyardConfig(layout="rectangle"))
    assert rect.shape == (44, 176) and rect.planted.all()


def test_unknown_layout_rejected():
    with pytest.raises(ValueError):
        build_layout(VineyardConfig(layout="hexagon"))


def test_coordinates(block):
    n = block.vine_number
    assert (n >= 0).sum() == block.n_vines and (n[~block.planted] == -1).all()
    a = block.xy[n[10, 50]]
    assert np.allclose(block.xy[n[10, 51]] - a, [1.2, 0])  # next vine in the row
    assert np.allclose(block.xy[n[11, 50]] - a, [0, 2.1])  # same position, next row


@pytest.mark.parametrize("cutoff", [6.3, 7.3, 12.6])
def test_neighbor_distances_match_brute_force(block, cutoff):
    d = block.neighbor_distances(cutoff)
    assert (d != d.T).nnz == 0
    # An interior vine, one in the notch below the focus, a corner, and the end of the shortest row.
    for row, pos in [(15, 80), (25, 168), (0, 0), (43, 113)]:
        i = block.vine_number[row, pos]
        true = np.hypot(*(block.xy - block.xy[i]).T)
        expected = np.where(true <= cutoff + 1e-9, true, 0)
        assert np.allclose(d[[i]].toarray().ravel(), expected)


def test_interior_neighbours_are_the_kernel_cells(block):
    cfg = VineyardConfig()
    d = block.neighbor_distances(cfg.local_cutoff_m)
    assert d[[block.vine_number[15, 80]]].nnz == np.count_nonzero(build_kernel(cfg))
