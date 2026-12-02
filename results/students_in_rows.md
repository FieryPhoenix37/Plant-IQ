# Students in rows: first vineyard simulation

Generated 2026-12-02 by `python -m vineyard.run_students`, code version dab3a28 + uncommitted changes. 1000 runs per starting
pattern, 30 s of computing.

## 1. Introduction

### Purpose
Test the row structure alone. Vines are treated as primary-school **students planted in rows**, with the spread
parameters of the COVID school model (McGee et al. 2021). Red blotch timing is very different from COVID, so
**days here mean nothing for red blotch**, and nothing was fitted to vineyard data.

### Sources for the numbers
| Quantity | Value | Source |
| --- | --- | --- |
| Rows; vines per row; total | 44; 114-195; 7,729 | Flasco et al. 2025 (Methods, Results); individual row lengths read off CDFA 2018 Fig. 1a |
| Spacing | 1.2 m within rows, 2.1 m between | Flasco et al. 2025, Methods |
| Local cutoff | 7.3 m | Our choice from Flasco et al. 2025 join counts: 3 lags in subsection D (7.26 m on the diagonal) |
| Local / global share | 80% / 20% | McGee et al. 2021 SI (school value) |
| Starting vines | 304 | CDFA 2018 Fig. 1a, digitized (the report's text says 305) |
| R0 (mean; CV) | 1.5; 2.0 | McGee et al. 2021 SI A.2.3, Table A.2.3 |
| Susceptibility | 0.6 | McGee et al. 2021 SI A.2.3, primary students |
| Latent period (mean days; CV) | (3.0, 0.6) | McGee et al. 2021 SI Table A.2.2 |
| Presymptomatic; symptomatic (mean days; CV) | (2.2, 0.5); (4.0, 0.4) | McGee et al. 2021 SI Table A.2.2. Used only to set the daily infection rate, see R0 below |
| Length | up to 150 days | McGee et al. 2021 SI A.2.6.1 |
| Reported diseased vines 2014 / 2015 / 2016 | 305 / 461 / 547 | CDFA 2018, p. 3 |
| Digitized diseased vines 2014 / 2015 / 2016 | 304 / 463 / 548 | CDFA 2018 Fig. 1a; used for all comparisons |

- McGee et al. 2021, PNAS 118(39) e2108909118, SI Appendix: https://www.pnas.org/doi/full/10.1073/pnas.2108909118
- Flasco et al. 2025, npj Viruses 3:29: https://www.nature.com/articles/s44298-025-00111-2 (read as PMC12000371)
- CDFA 2018: Fuchs, red blotch report of 25 March 2018: https://static.cdfa.ca.gov/PiercesDisease/reports%2f2018%2fFuchs%20Red%20Blotch%20Report%203.25.18.pdf
- Parameters in code: `src/school/params.py`; equation: `src/school/MODEL.md`, section 1.

### Setup
Each susceptible vine *i* becomes latent at the rate

    susceptibility x [ 0.2 x mean(beta) x I / N  +  0.8 / D_i x (sum of beta over infectious vines within 7.3 m) ]

D_i is the number of vines within the cutoff. A latent vine becomes infectious after its latent period. Each
vine's daily rate beta is its own R0 divided by its own infectious period, as in the school. Steps of 0.1 day.

### The two tests
Both tests use the same block and spread rules and start with 304 latent vines on day 0. They differ only in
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
  susceptible population. Each person has their own R0 (gamma, mean 1.5, CV 2.0: a few people cause most
  transmission), spread over about 6.2 infectious days before they recover.
  For primary students alone, susceptibility 0.6 lowers it to about 0.9, below the
  threshold of 1, so spread among students only would die out.
- **In this scenario:** R0 = 1.5 is only an **input that sets the daily infection rate** (R0 / infectious period).
  Vines never recover, so they keep infecting at that rate. A vine does not infect 1.5 others: it would infect
  about 24 over 150 days if susceptible vines never ran out (susceptibility x mean beta
  0.27/day x days after the latent period). There is no threshold, and infection heads for 100%. **R0
  from this report must not be compared with any published R0.**

## 2. Results

Cells show the median (5th-95th percentile) over runs. "Infected" includes latent vines.

### Speed: days until a share of the block is infected
| Test | 10% | 25% | 50% | 90% | Final % infected |
| --- | --- | --- | --- | --- | --- |
| Test A: random vines | 11.2 (10.2-12.4) | 21.4 (19.8-23.2) | 31.6 (29.7-33.7) | 50.4 (48.1-53.0) | 100.0 (100.0-100.0) |
| Test B: real 2014 map | 13.1 (11.8-14.6) | 24.6 (22.8-26.7) | 35.6 (33.5-37.9) | 54.7 (52.1-57.6) | 100.0 (100.0-100.0) |

### Growth: mean % of the block infected, by day
| Test | 0 | 5 | 10 | 15 | 20 | 30 | 40 | 50 | 60 | 80 | 100 | 125 | 150 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Test A: random vines | 3.9 | 5.3 | 8.9 | 14.4 | 22.4 | 45.6 | 71.8 | 89.4 | 96.8 | 99.7 | 100.0 | 100.0 | 100.0 |
| Test B: real 2014 map | 3.9 | 5.0 | 7.7 | 11.8 | 17.7 | 36.2 | 61.5 | 83.3 | 94.5 | 99.6 | 100.0 | 100.0 | 100.0 |

With no recovery the final share separates tests A and B little; compare speed and pattern.

## 3. Accuracy analysis

### Method
Each run starts from 304 infected vines and is stopped at exactly 463 (the 2015 map) and 548 (the 2016 map),
using the order of infections. The new vines are then compared with the new vines on the real map. A real value
is **inside** if it lies between the 5th and 95th percentile of the runs. The last column is a benchmark with the
real earlier vines and new vines placed anywhere healthy. If the model is no closer than that, its spread rules add nothing.

### 304 to 463 infected vines, compared with the 2015 map
| Measure | Real 2015 | Test A: random vines | Test B: real 2014 map | New vines at random |
| --- | --- | --- | --- | --- |
| Mean distance from new vine to nearest earlier one (m) | 3.70 | 3.62 (3.39-3.87), inside | 4.44 (3.93-5.03), OUTSIDE | 7.59 (6.91-8.31) |
| Median of the same distance (m) | 2.42 | 3.19 (3.19-4.17), OUTSIDE | 3.19 (2.42-4.17), OUTSIDE | 6.36 (5.53-7.20) |
| Mean position of new vines along the block (0 = west) | 154.1 | 90.1 (77.5-103.3), OUTSIDE | 108.5 (94.9-122.6), OUTSIDE | 88.0 (80.8-94.8) |
| Share of new vines in the eastern 30% | 0.84 | 0.24 (0.15-0.35), OUTSIDE | 0.44 (0.33-0.55), OUTSIDE | 0.23 (0.17-0.28) |
| Adjacent diseased pairs, same row | 165.0 | 36.0 (27.0-46.0), OUTSIDE | 140.0 (129.0-153.0), OUTSIDE | 110.0 (105.0-116.0) |
| Adjacent diseased pairs, across rows | 161.0 | 34.0 (25.0-43.0), OUTSIDE | 136.0 (126.0-148.0), OUTSIDE | 108.0 (103.0-114.0) |
| Index of dispersion, 2x2 quadrats | 1.96 | 1.05 (1.00-1.11), OUTSIDE | 1.78 (1.71-1.87), OUTSIDE | 1.58 (1.54-1.61) |

### 463 to 548 infected vines, compared with the 2016 map
| Measure | Real 2016 | Test A: random vines | Test B: real 2014 map | New vines at random |
| --- | --- | --- | --- | --- |
| Mean distance from new vine to nearest earlier one (m) | 3.04 | 2.99 (2.75-3.28), inside | 3.42 (2.99-3.89), inside | 6.41 (5.61-7.25) |
| Median of the same distance (m) | 2.40 | 2.42 (2.40-3.19), inside | 2.42 (2.40-3.19), inside | 5.24 (4.37-6.36) |
| Mean position of new vines along the block (0 = west) | 152.6 | 90.2 (76.9-103.4), OUTSIDE | 105.3 (90.0-118.4), OUTSIDE | 85.9 (77.2-95.6) |
| Share of new vines in the eastern 30% | 0.85 | 0.24 (0.14-0.35), OUTSIDE | 0.41 (0.29-0.52), OUTSIDE | 0.21 (0.14-0.28) |
| Adjacent diseased pairs, same row | 202.0 | 54.0 (43.0-66.0), OUTSIDE | 166.0 (152.0-182.0), OUTSIDE | 172.0 (168.0-178.0) |
| Adjacent diseased pairs, across rows | 191.0 | 51.0 (40.0-62.0), OUTSIDE | 160.0 (147.0-176.0), OUTSIDE | 168.0 (164.0-173.0) |
| Index of dispersion, 2x2 quadrats | 2.00 | 1.08 (1.03-1.15), OUTSIDE | 1.75 (1.67-1.84), OUTSIDE | 1.80 (1.78-1.83) |

### Score
| Test | Window | Real value inside 90% of runs | Median closer to real than random placement |
| --- | --- | --- | --- |
| Test A: random vines | 2015 | 1 of 7 | 4 of 7 |
| Test A: random vines | 2016 | 2 of 7 | 4 of 7 |
| Test B: real 2014 map | 2015 | 0 of 7 | 7 of 7 |
| Test B: real 2014 map | 2016 | 2 of 7 | 4 of 7 |

The measures overlap (several describe clustering), so the scores count correlated checks, not independent ones.
**The benchmark is only fair to test B in the 2015 window.** Both then start from the real 2014 vines. In the 2016 window the
benchmark starts from the real 2015 vines while the runs use their own simulated ones, so the cumulative measures
(adjacent pairs, dispersion) favour the benchmark. Test A starts elsewhere, so its comparisons mainly show how much the
starting pattern matters. In test A the distance to the nearest earlier vine is small simply because the starting vines
are spread all over the block, so "inside" on that measure is not evidence of realistic spread.

### Diagnostic: why are new vines less concentrated in the east than on the map?
Calculated directly from the 2014 map, with no simulation and all starting vines equally infectious. The east is
the last 30% of the block's length: 24% of all vines, 65% of the 2014 diseased vines and 84% of the
real new vines in 2015.

Expected share of the first new infections in the east:

| Cutoff | Local spread only (global = 0%) | With 20% global |
| --- | --- | --- |
| 4.84 m | 53% | 45% |
| 7.3 m | 54% | 46% |
| 14.6 m | 56% | 48% |

- The share is capped by where the starting vines are. Changing the cutoff or removing global spread does not
  reach the real 84%. Scattered western vines infect as many neighbours as eastern ones, or more, because
  vines inside the focus are surrounded by vines that are already infected.
- 16 of 159 real new vines in 2015 had no 2014 diseased vine within the 7.3 m cutoff.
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
