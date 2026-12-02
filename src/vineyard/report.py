"""Markdown report of the students-in-rows simulation: introduction, results, accuracy analysis."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import polars as pl

from school.params import PRIMARY

from .config import VineyardConfig
from .layout import VineyardLayout

START_LABEL = {"A": "Test A: random vines", "B": "Test B: real 2014 map"}
MEASURES = {
    "dist_mean_m": "Mean distance from new vine to nearest earlier one (m)",
    "dist_median_m": "Median of the same distance (m)",
    "position_mean": "Mean position of new vines along the block (0 = west)",
    "east_share": "Share of new vines in the eastern 30%",
    "pairs_same_row": "Adjacent diseased pairs, same row",
    "pairs_across": "Adjacent diseased pairs, across rows",
    "dispersion_2x2": "Index of dispersion, 2x2 quadrats",
}
CDFA = "https://static.cdfa.ca.gov/PiercesDisease/reports%2f2018%2fFuchs%20Red%20Blotch%20Report%203.25.18.pdf"


def _table(header: list[str], rows: list[list]) -> str:
    return "\n".join("| " + " | ".join(map(str, r)) + " |" for r in [header, ["---"] * len(header), *rows])


def _interval(x, digits: int = 1) -> str:
    """Median (5th-95th percentile); runs that never got there count as 'never'."""
    x = np.asarray(x, dtype=float)
    if len(x) == 0:
        return "n/a"
    q = np.quantile(x, [0.5, 0.05, 0.95], method="nearest")
    return "{} ({}-{})".format(*("never" if np.isinf(v) else f"{v:.{digits}f}" for v in q))


def _introduction(layout, cfg, totals, n_runs, days, seconds, version, today) -> str:
    p = PRIMARY
    lengths = layout.row_lengths
    numbers = [
        ["Rows; vines per row; total", f"{layout.shape[0]}; {lengths.min()}-{lengths.max()}; {layout.n_vines:,}",
         "Flasco et al. 2025 (Methods, Results); individual row lengths read off CDFA 2018 Fig. 1a"],
        ["Spacing", f"{layout.within_row_m} m within rows, {layout.between_row_m} m between", "Flasco et al. 2025, Methods"],
        ["Local cutoff", f"{cfg.local_cutoff_m} m",
         "Our choice from Flasco et al. 2025 join counts: 3 lags in subsection D (7.26 m on the diagonal)"],
        ["Local / global share", f"{1 - p.p_global:.0%} / {p.p_global:.0%}", "McGee et al. 2021 SI (school value)"],
        ["Starting vines", totals[0], "CDFA 2018 Fig. 1a, digitized (the report's text says 305)"],
        ["R0 (mean; CV)", f"{p.R0}; {p.R0_cv}", "McGee et al. 2021 SI A.2.3, Table A.2.3"],
        ["Susceptibility", p.susceptibility_students, "McGee et al. 2021 SI A.2.3, primary students"],
        ["Latent period (mean days; CV)", p.latent, "McGee et al. 2021 SI Table A.2.2"],
        ["Presymptomatic; symptomatic (mean days; CV)", f"{p.presymptomatic}; {p.symptomatic}",
         "McGee et al. 2021 SI Table A.2.2. Used only to set the daily infection rate, see R0 below"],
        ["Length", f"up to {days:g} days", "McGee et al. 2021 SI A.2.6.1"],
        ["Reported diseased vines 2014 / 2015 / 2016", "305 / 461 / 547", "CDFA 2018, p. 3"],
        ["Digitized diseased vines 2014 / 2015 / 2016", " / ".join(map(str, totals)), "CDFA 2018 Fig. 1a; used for all comparisons"],
    ]
    mean_beta = 0.2682  # E[R0 / infectious period], 1e6 draws of the Table A.2.2-A.2.3 gammas
    first_order = p.susceptibility_students * mean_beta * max(days - p.latent[0], 0)
    return f"""# Students in rows: first vineyard simulation

Generated {today} by `python -m vineyard.run_students`, code version {version}. {n_runs} runs per starting
pattern, {seconds:.0f} s of computing.

## 1. Introduction

### Purpose
Test the row structure alone. Vines are treated as primary-school **students planted in rows**, with the spread
parameters of the COVID school model (McGee et al. 2021). Red blotch timing is very different from COVID, so
**days here mean nothing for red blotch**, and nothing was fitted to vineyard data.

### Sources for the numbers
{_table(["Quantity", "Value", "Source"], numbers)}

- McGee et al. 2021, PNAS 118(39) e2108909118, SI Appendix: https://www.pnas.org/doi/full/10.1073/pnas.2108909118
- Flasco et al. 2025, npj Viruses 3:29: https://www.nature.com/articles/s44298-025-00111-2 (read as PMC12000371)
- CDFA 2018: Fuchs, red blotch report of 25 March 2018: {CDFA}
- Parameters in code: `src/school/params.py`; equation: `src/school/MODEL.md`, section 1.

### Setup
Each susceptible vine *i* becomes latent at the rate

    susceptibility x [ 0.2 x mean(beta) x I / N  +  0.8 / D_i x (sum of beta over infectious vines within {cfg.local_cutoff_m} m) ]

D_i is the number of vines within the cutoff. A latent vine becomes infectious after its latent period. Each
vine's daily rate beta is its own R0 divided by its own infectious period, as in the school. Steps of 0.1 day.

### The two tests
Both tests use the same block and spread rules and start with {totals[0]} latent vines on day 0. They differ only in
which vines start infected:
- **Test A: random vines.** The starting vines are chosen at random across the whole block, differently in each
  run. This shows how the disease spreads along rows when it has no starting pattern.
- **Test B: real 2014 map.** The starting vines are the ones mapped as diseased in 2014 (CDFA 2018 Fig. 1a),
  including the dense eastern patch (the disease focus). Every run starts from the same vines. This tests whether
  the spread rules turn the real 2014 pattern into something like the real 2015 and 2016 maps.

### Decisions
1. Primary-school students only (secondary not run).
2. Local cutoff 7.3 m; 80% local, 20% block-wide.
3. **No distance weighting:** every vine within the cutoff counts equally. No paper gives a fading scale, so
   rows matter only through which vines are in reach (6 along a row, 3 across).
4. **No recovery:** infected vines stay infectious for good. Students recover and become immune.
5. **No outside introductions.** The school study ranged from none to one per day on average.
6. **No weekends and no self-isolation.** The school had both, so spread here is faster than in the school runs.
7. Starting vines are latent, like the school's seed case.
8. Missing vines left out: every mapped position is planted.
9. The starting pattern is the same size in tests A and B, using the digitized count rather than the reported 305.
10. Accuracy is judged at matched case counts, because COVID days and vine years cannot be matched.
11. *Made while coding:* the school's degree weighting (delta) is dropped, since contacts are unweighted. D_i is
    each vine's own contact count, as in the school, so edge vines are not under-exposed.
12. *Made while coding:* in no-recovery runs the presymptomatic, asymptomatic and symptomatic states spread
    identically, so they are merged. All infected vines are counted, not only symptomatic ones.

### What R0 means
- **In the COVID paper:** R0 is the average number of people one infected person would infect in a fully
  susceptible population. Each person has their own R0 (gamma, mean {p.R0}, CV {p.R0_cv}: a few people cause most
  transmission), spread over about {p.presymptomatic[0] + p.symptomatic[0]:.1f} infectious days before they recover.
  For primary students alone, susceptibility {p.susceptibility_students} lowers it to about {p.R0 * p.susceptibility_students:.1f}, below the
  threshold of 1, so spread among students only would die out.
- **In this scenario:** R0 = {p.R0} is only an **input that sets the daily infection rate** (R0 / infectious period).
  Vines never recover, so they keep infecting at that rate. A vine does not infect {p.R0} others: it would infect
  about {first_order:.0f} over {days:g} days if susceptible vines never ran out (susceptibility x mean beta
  {mean_beta:.2f}/day x days after the latent period). There is no threshold, and infection heads for 100%. **R0
  from this report must not be compared with any published R0.**
"""


def _results(layout, runs: pl.DataFrame, curves: pl.DataFrame, n_days: int) -> str:
    starts = sorted(runs["start"].unique())
    milestones = [c for c in runs.columns if c.startswith("days_to_")]
    speed = [[START_LABEL[s], *(_interval(runs.filter(pl.col("start") == s)[c]) for c in milestones),
              _interval(100 * runs.filter(pl.col("start") == s)["n_final"] / layout.n_vines)] for s in starts]
    days = [d for d in (0, 5, 10, 15, 20, 30, 40, 50, 60, 80, 100, 125, 150) if d <= n_days]
    mean_curve = {s: np.mean(np.array(curves.filter(pl.col("start") == s)["curve"].to_list()), axis=0) for s in starts}
    growth = [[START_LABEL[s], *(f"{100 * mean_curve[s][d] / layout.n_vines:.1f}" for d in days)] for s in starts]
    return f"""## 2. Results

Cells show the median (5th-95th percentile) over runs. "Infected" includes latent vines.

### Speed: days until a share of the block is infected
{_table(["Test", *(c.removeprefix("days_to_") for c in milestones), "Final % infected"], speed)}

### Growth: mean % of the block infected, by day
{_table(["Test", *map(str, days)], growth)}

With no recovery the final share separates tests A and B little; compare speed and pattern.
"""


def _accuracy(runs, observed, benchmark, totals, diag) -> str:
    parts = []
    tally = {(s, y): [0, 0, 0] for s in START_LABEL for y in observed}  # inside 90%, closer than random, total
    for k, (year, obs) in enumerate(observed.items()):
        rows = []
        for key, label in MEASURES.items():
            col = f"{year}_{key}"
            null = benchmark[col].to_numpy()
            digits = 2 if key in ("dist_mean_m", "dist_median_m", "east_share", "dispersion_2x2") else 1
            row = [label, f"{obs[key]:.{digits}f}"]
            for s in START_LABEL:
                x = runs.filter(pl.col("start") == s)[col].drop_nulls().to_numpy() if col in runs.columns else np.array([])
                if not len(x):
                    row.append("n/a")
                    continue
                lo, hi = np.quantile(x, [0.05, 0.95])
                inside = bool(lo <= obs[key] <= hi)
                closer = bool(abs(np.median(x) - obs[key]) < abs(np.median(null) - obs[key]))
                tally[s, year] = [tally[s, year][0] + inside, tally[s, year][1] + closer, tally[s, year][2] + 1]
                row.append(f"{_interval(x, digits)}, {'inside' if inside else 'OUTSIDE'}")
            rows.append([*row, _interval(null, digits)])
        parts.append(f"### {totals[k]} to {totals[k + 1]} infected vines, compared with the {year} map\n" + _table(
            ["Measure", f"Real {year}", *START_LABEL.values(), "New vines at random"], rows))
    summary = [[START_LABEL[s], y, f"{a} of {n}", f"{b} of {n}"] for (s, y), (a, b, n) in tally.items()]
    cutoffs = [[f"{c} m", f"{a:.0%}", f"{b:.0%}"] for c, (a, b) in diag["by_cutoff"].items()]
    real_east = observed[min(observed)]["east_share"]
    return f"""## 3. Accuracy analysis

### Method
Each run starts from {totals[0]} infected vines and is stopped at exactly {totals[1]} (the 2015 map) and {totals[2]} (the 2016 map),
using the order of infections. The new vines are then compared with the new vines on the real map. A real value
is **inside** if it lies between the 5th and 95th percentile of the runs. The last column is a benchmark with the
real earlier vines and new vines placed anywhere healthy. If the model is no closer than that, its spread rules add nothing.

{(chr(10) * 2).join(parts)}

### Score
{_table(["Test", "Window", "Real value inside 90% of runs", "Median closer to real than random placement"], summary)}

The measures overlap (several describe clustering), so the scores count correlated checks, not independent ones.
**The benchmark is only fair to test B in the 2015 window.** Both then start from the real 2014 vines. In the 2016 window the
benchmark starts from the real 2015 vines while the runs use their own simulated ones, so the cumulative measures
(adjacent pairs, dispersion) favour the benchmark. Test A starts elsewhere, so its comparisons mainly show how much the
starting pattern matters. In test A the distance to the nearest earlier vine is small simply because the starting vines
are spread all over the block, so "inside" on that measure is not evidence of realistic spread.

### Diagnostic: why are new vines less concentrated in the east than on the map?
Calculated directly from the 2014 map, with no simulation and all starting vines equally infectious. The east is
the last 30% of the block's length: {diag["block_east"]:.0%} of all vines, {diag["start_east"]:.0%} of the 2014 diseased vines and {real_east:.0%} of the
real new vines in 2015.

Expected share of the first new infections in the east:

{_table(["Cutoff", "Local spread only (global = 0%)", "With 20% global"], cutoffs)}

- The share is capped by where the starting vines are. Changing the cutoff or removing global spread does not
  reach the real {real_east:.0%}. Scattered western vines infect as many neighbours as eastern ones, or more, because
  vines inside the focus are surrounded by vines that are already infected.
- {diag["beyond"][0]} of {diag["beyond"][1]} real new vines in 2015 had no 2014 diseased vine within the 7.3 m cutoff.
- Not tested here, possible reasons: more vector activity near the riparian eastern edge, hidden infections around
  the focus, or weaker spread from scattered vines.

### Limits
- **Symptoms vs infections:** the map shows symptomatic vines, while runs count all infections. Vines newly
  symptomatic in 2015 were probably infected years earlier.
- **Digitizing:** map totals differ from the reported ones by 1-2 vines in 2014-2016. 2017 is not used (739 counted,
  696 reported, unexplained). Check: the digitized 2014 map has index of dispersion 1.90; Flasco et al. report 1.95.
- **Not fully independent:** the 7.3 m cutoff comes from the same vineyard's 2023 data. Flasco's Methods also
  say join counts were excluded for subsections D and E, although the Results report them.
- **Borrowed numbers:** the 20% block-wide share, transmissibility and latent period are COVID values.
- **Pattern only:** a good match would not mean the model predicts red blotch over time, and 2015-2016 is a small,
  early part of the epidemic.
- **Geometry:** all rows are assumed to start on one straight line.
"""


def write_report(path: Path, layout: VineyardLayout, cfg: VineyardConfig, runs: pl.DataFrame, curves: pl.DataFrame,
                 observed: dict[int, dict], benchmark: pl.DataFrame, totals: list[int], diag: dict, *, days: float,
                 seconds: float, version: str, today: str) -> None:
    n_runs = runs.filter(pl.col("start") == "B").height
    path.write_text("\n".join([
        _introduction(layout, cfg, totals, n_runs, days, seconds, version, today),
        _results(layout, runs, curves, int(days)),
        _accuracy(runs, observed, benchmark, totals, diag),
    ]))
