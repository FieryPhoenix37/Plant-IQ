"""Run the students-in-rows simulation and write its report (PROJECT_PLAN.md, Part 2, "First simulation").

    python -m vineyard.run_students --runs 5 --out /tmp/timing   # time a few runs first
    python -m vineyard.run_students --runs 1000                  # the real thing

Writes to results/ by default: students_in_rows.md (report), students_in_rows_runs.parquet (one row per run),
_curves.parquet (daily counts) and _days.parquet (infection day of every vine in every run).
"""

from __future__ import annotations

import argparse
import subprocess
import time
from datetime import date
from pathlib import Path

import numpy as np
import polars as pl
from joblib import Parallel, delayed

from school.params import PRIMARY

from .config import VineyardConfig
from .layout import VineyardLayout, build_layout
from .observed import observed_year
from .report import write_report
from .stats import pattern_measures
from .students import neighbor_matrix, new_vines, random_start, simulate

ROOT = Path(__file__).resolve().parents[2]
NAME = "students_in_rows"
STARTS = ("A", "B")  # test A: random vines | test B: observed 2014 map
WINDOWS = (2015, 2016)
MILESTONES = (0.10, 0.25, 0.50, 0.90)


def totals(year: np.ndarray) -> list[int]:
    """Cumulative diseased vines on the map in 2014, 2015 and 2016."""
    return [int(((year > 0) & (year <= y)).sum()) for y in (2014, *WINDOWS)]


def one_run(layout: VineyardLayout, neighbors, year: np.ndarray, start_kind: str, run: int, days: float) -> dict:
    rng = np.random.default_rng([STARTS.index(start_kind), run])
    n0, *targets = totals(year)
    start = year == 2014 if start_kind == "B" else random_start(layout.n_vines, n0, rng)
    infected = simulate(neighbors, start, rng, days=days)
    out = {"start": start_kind, "run": run, "n_final": int(np.isfinite(infected).sum())}
    ordered = np.sort(infected)
    for m in MILESTONES:
        out[f"days_to_{m:.0%}"] = float(ordered[int(np.ceil(m * layout.n_vines)) - 1])
    for y, lo, hi in zip(WINDOWS, [n0, *targets], targets, strict=False):
        measures = {}
        if np.isfinite(infected).sum() >= hi:
            measures = pattern_measures(layout, *new_vines(infected, lo, hi))
            measures["day"] = float(ordered[hi - 1])
        out.update({f"{y}_{k}": v for k, v in measures.items()})
    out["curve"] = [int((infected <= d).sum()) for d in range(int(days) + 1)]
    out["infection_day"] = infected.astype(np.float32).tolist()
    return out


def observed_patterns(layout: VineyardLayout, year: np.ndarray) -> dict[int, dict]:
    return {y: pattern_measures(layout, (year > 0) & (year < y), year == y) for y in WINDOWS}


def random_patterns(layout: VineyardLayout, year: np.ndarray, n: int) -> pl.DataFrame:
    """Benchmark: the real earlier vines, with the same number of new vines placed anywhere healthy."""
    rng = np.random.default_rng(99)
    rows = []
    for _ in range(n):
        row = {}
        for y in WINDOWS:
            earlier = (year > 0) & (year < y)
            new = np.zeros(layout.n_vines, dtype=bool)
            new[rng.choice(np.flatnonzero(~earlier), int((year == y).sum()), replace=False)] = True
            row.update({f"{y}_{k}": v for k, v in pattern_measures(layout, earlier, new).items()})
        rows.append(row)
    return pl.DataFrame(rows)


def east_diagnostic(layout: VineyardLayout, year: np.ndarray) -> dict:
    """Where first infections should land from the 2014 map (all starting vines equally infectious), by cutoff."""
    start, east = year == 2014, layout.row_pos[:, 1] >= 0.7 * layout.shape[1]
    healthy = ~start
    p = PRIMARY.p_global
    out = {"block_east": float(east.mean()), "start_east": float(east[start].mean()), "by_cutoff": {}}
    for cutoff in (4.84, 7.3, 14.6):
        a = neighbor_matrix(layout, cutoff)
        local = (1 - p) * (a @ start.astype(float)) / np.maximum(np.diff(a.indptr), 1)
        total = local + p * start.sum() / layout.n_vines
        out["by_cutoff"][cutoff] = tuple(float(v[healthy & east].sum() / v[healthy].sum()) for v in (local, total))
    reach = neighbor_matrix(layout, VineyardConfig().local_cutoff_m) @ start.astype(float)
    out["beyond"] = (int((reach[year == 2015] == 0).sum()), int((year == 2015).sum()))
    return out


def git_version() -> str:
    def git(*args):
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=False).stdout.strip()

    return git("rev-parse", "--short", "HEAD") + (" + uncommitted changes" if git("status", "--porcelain") else "")


def run_all(layout: VineyardLayout, year: np.ndarray, cfg: VineyardConfig, n_runs: int, out_dir: Path,
            days: float = PRIMARY.sim_days, n_jobs: int = -1) -> Path:
    if cfg.p_global != PRIMARY.p_global:
        raise ValueError("p_global differs between VineyardConfig and the school parameters")
    neighbors = neighbor_matrix(layout, cfg.local_cutoff_m)
    t0 = time.perf_counter()
    rows = Parallel(n_jobs=n_jobs)(delayed(one_run)(layout, neighbors, year, s, r, days)
                                   for s in STARTS for r in range(n_runs))
    seconds = time.perf_counter() - t0
    df = pl.DataFrame(rows, infer_schema_length=None)
    out_dir.mkdir(parents=True, exist_ok=True)
    curves = df.select("start", "run", "curve")
    runs = df.drop("curve", "infection_day")
    runs.write_parquet(out_dir / f"{NAME}_runs.parquet")
    curves.write_parquet(out_dir / f"{NAME}_curves.parquet")
    df.select("start", "run", "infection_day").write_parquet(out_dir / f"{NAME}_days.parquet")
    path = out_dir / f"{NAME}.md"
    write_report(path, layout, cfg, runs, curves, observed_patterns(layout, year),
                 random_patterns(layout, year, n_runs), totals(year), east_diagnostic(layout, year), days=days, seconds=seconds,
                 version=git_version(), today=date.today().isoformat())
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--runs", type=int, required=True, help="runs per starting pattern")
    parser.add_argument("--jobs", type=int, default=-1)
    parser.add_argument("--out", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    config = VineyardConfig()
    block = build_layout(config)
    began = time.perf_counter()
    print(f"wrote {run_all(block, observed_year(block), config, args.runs, args.out, n_jobs=args.jobs)} "
          f"in {time.perf_counter() - began:.0f} s")
