"""Vineyard figures. ``python -m vineyard.plots`` draws the block layout to figures/part2/layout.png."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import EllipseCollection

from .config import VineyardConfig
from .layout import VineyardLayout, build_layout

FIG_DIR = Path(__file__).resolve().parents[2] / "figures" / "part2"
VINE, INK, MUTED = "#2e7d4f", "#222222", "#666666"


def _vines(ax, layout: VineyardLayout, size_m: float) -> None:
    ax.add_collection(EllipseCollection([size_m], [size_m], [0], units="x", offsets=layout.xy,
                                        transOffset=ax.transData, facecolors=VINE, linewidths=0))


def plot_layout(layout: VineyardLayout, path: Path) -> None:
    """The whole block (top) and a 4-row x 7-vine close-up with distances (bottom), both to scale."""
    dx, dy = layout.within_row_m, layout.between_row_m
    n_rows, n_pos = layout.shape
    fig, (top, zoom) = plt.subplots(2, 1, figsize=(11, 9), height_ratios=[1.25, 1], layout="constrained")

    top.set(xlim=(-3, n_pos * dx + 2), ylim=(n_rows * dy + 1, -3), aspect="equal",
            xlabel="metres along the row", ylabel="metres across rows")
    _vines(top, layout, 0.9)
    top.set_title(f"Vineyard block: {n_rows} rows of {layout.row_lengths.min()}-{layout.row_lengths.max()} vines, "
                  f"{layout.n_vines:,} vines, {layout.area_ha:.2f} ha", loc="left", color=INK)

    zoom.set(xlim=(-0.9, 6 * dx + 0.9), ylim=(3 * dy + 0.7, -0.9), aspect="equal",
             xlabel="metres along the row", ylabel="metres across rows")
    for r in range(4):
        zoom.axhline(r * dy, color="#dddddd", lw=1, zorder=0)
    _vines(zoom, layout, 0.3)
    x0, y0 = 3 * dx, dy  # the reference vine
    for x, y, label, offset, align in [
        (x0 + dx, y0, f"{dx:g} m", (0, 12), "center"),
        (x0, y0 + dy, f"{dy:g} m", (6, 0), "left"),
        (x0 - dx, y0 + dy, f"{(dx**2 + dy**2) ** 0.5:.2f} m", (-10, 0), "right"),
    ]:
        zoom.annotate("", (x, y), (x0, y0), arrowprops={"arrowstyle": "->", "color": INK, "lw": 1.3})
        zoom.annotate(label, ((x + x0) / 2, (y + y0) / 2), xytext=offset, textcoords="offset points",
                      color=INK, fontsize=10, ha=align, va="center")
    zoom.set_title("Close-up: distances from one vine to its neighbours", loc="left", color=INK)

    for ax in (top, zoom):
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(colors=MUTED)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=170)
    plt.close(fig)


if __name__ == "__main__":
    plot_layout(build_layout(VineyardConfig()), FIG_DIR / "layout.png")
    print(f"wrote {FIG_DIR / 'layout.png'}")
