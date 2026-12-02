# Plant IQ — Vineyard Disease Management Research Tool

> **DS@GT Fall 2026 · Research project with Sam Brown**
>
> ⚠️ **Research prototype.** All economic parameters are hypothetical placeholders. The disease simulation is not a validated forecast. Do not use results for real vineyard management decisions.

---

## What is this project?

Grapevine Red Blotch Virus (GRBV) is a plant disease that spreads through a Napa County vineyard over years. An infected vine cannot be cured — only removed. But removing vines costs money and lost production. The question this project tries to answer:

> **Given a vineyard's layout and observed infections, what removal strategy makes the most economic sense over the long run?**

We build a stochastic disease simulator, implement several removal strategies ("interventions"), and use optimization algorithms to find the best strategy parameters — maximising 20-year Net Present Value (NPV) rather than just minimising infections.

The app lets you:
- See 7,729 real vines on an interactive map
- Configure a removal strategy and watch infections spread year-by-year
- Run an optimizer to find the best parameter (e.g. optimal removal radius)
- Compare strategies side-by-side by NPV, infection counts, and costs

**Everything you see is computed live by real Python code — no fake results.**

---

## Background: the science in plain English

### The disease (GRBV)
Grapevine Red Blotch Virus causes red blotches on leaves and reduces fruit quality. It spreads between vines, mostly via an insect vector. An infected vine:
- Takes 1–4 years before symptoms are visible (the "latent period")
- Cannot be cured, only removed
- Keeps spreading to nearby vines until removed

### The vineyard block
We use a real study block from [Flasco et al. 2025](https://www.nature.com/articles/s44298-025-00111-2):
- **Location:** Napa County, California — planted in 2008
- **Size:** 44 rows × 114–195 vines per row = **7,729 vines** total, ~2 hectares
- **Spacing:** 1.2 m between vines in a row, 2.1 m between rows
- **Data:** Historical disease maps from 2014, 2015, 2016 (which vines were symptomatic each year)

### How the simulator works
Each vine is always in one of 7 states:

| State | Colour | Meaning |
|-------|--------|---------|
| Susceptible | 🟢 Green | Healthy, can be infected |
| Latent | 🟠 Orange | Infected but not yet detectable or infectious |
| Infectious (pre-symptom) | 🔴 Red | Spreading virus; PCR-detectable but no visible symptoms |
| Symptomatic | 🟣 Purple | Visibly diseased; spreading virus |
| Asymptomatic Infectious | 🩷 Pink | Spreading virus but symptoms never appear |
| Removed / Empty | 🟤 Brown | Vine has been taken out |
| Replanted | 🔵 Blue | New vine planted; susceptible, not yet productive |

Each simulated year:
1. **Observe** — survey detects symptomatic vines (or run PCR tests)
2. **Decide** — the management policy proposes which vines to remove/test/replant
3. **Act** — apply removals and replants within the annual budget
4. **Spread** — disease spreads based on proximity to infectious vines
5. **Account** — calculate revenue, costs, and discounted cash flow

The simulation is **stochastic** (uses random numbers), so we run it 50+ times and show the range of outcomes.

### The economic objective
We maximise **Net Present Value (NPV)** — total discounted profit over 20 years:

```
NPV = Σ (Revenue_t - Costs_t) / (1 + discount_rate)^t
```

A dollar today is worth more than a dollar in 10 years, which is what discounting captures. The goal is not to remove as many vines as possible — it's to find the strategy that makes the most money over time, accounting for lost production from both disease and unnecessary removal.

> ⚠️ All economic numbers (vine yield, fruit price, removal cost etc.) are **hypothetical placeholders** chosen to demonstrate the trade-offs. They do not reflect actual Napa County economics.

---

## Interventions (removal strategies)

| Code | Name | What it does |
|------|------|-------------|
| P0 | No Action | Do nothing. Baseline for comparison. |
| P1 | Individual Roguing | Remove exactly the detected symptomatic vines. |
| P2 | Neighbor Roguing | Remove all vines within radius *r* metres of any detected vine. |
| P3 | Row Roguing | Remove *k* vines on each side of a detected vine along its row. |
| P4a | Zonal (Custom) | Divide vineyard into zones; remove all vines in zones where detected prevalence ≥ threshold. |
| P4b | Zonal (Flasco Fig. 5) | ⏳ Pending — directional preset patterns from Flasco 2025 Fig. 5 (geometry not yet verified). |
| P5 | Targeted Testing | PCR-test vines near detected cases; remove only confirmed positives. |
| P6 | Replanting | Supporting action — replant removed positions after a configured delay. |

Each intervention is explained with:
- A mathematical formula (rendered as proper equations in the app)
- A plain-English description
- A worked example using real vine IDs and distances
- A trade-off analysis (what you gain vs. what you sacrifice)

---

## Optimization methods

An optimizer finds the **best parameter setting** for a strategy (e.g. optimal removal radius for Neighbor Roguing) by running many simulations and picking what gives the highest expected NPV.

| Method | How it works |
|--------|-------------|
| Manual | You set all parameters yourself. |
| Grid Search | Try a list of values (e.g. r = 1m, 2m, 3m … 8m); pick the best. |
| Greedy | Add one vine/zone at a time, picking whichever gives the most marginal NPV. |
| Risk Ranking | Score each vine by transmission risk; prioritise highest-risk for removal. |
| Genetic Algorithm | Evolve a population of parameter sets; high-NPV configurations survive and breed. |
| Bayesian (Optuna) | Build a model of which parameters are likely to work; explore intelligently. |

Not every optimizer works with every intervention. For example, Grid Search needs a continuous parameter to sweep — it doesn't make sense for Individual Roguing which has no radius. The app shows exactly why a combination is disabled and enforces these rules on the backend too (not just in the UI).

---

## Project structure

```
Plant-IQ/
│
├── src/
│   ├── school/                  ← Part 1: validated COVID school model (do not modify)
│   │   ├── MODEL.md             ← Full equations and parameter documentation
│   │   ├── params.py            ← School model parameters
│   │   ├── run.py               ← School simulation runner
│   │   └── seirsplus_k12/       ← Vendored SEIRS+ epidemic library
│   │
│   ├── vineyard/                ← Core science: GRBV simulation
│   │   ├── layout.py            ← Real vineyard geometry (7,729 vines, row lengths)
│   │   ├── config.py            ← All configurable parameters with defaults
│   │   ├── sim.py               ← Annual-step stochastic SEIRS simulator
│   │   ├── policies.py          ← P0–P6 intervention policies
│   │   ├── economics.py         ← NPV, yield maturation, cost accounting
│   │   ├── grid.py              ← Spatial transmission kernel K(d)
│   │   ├── observed.py          ← Historical 2014–2016 disease map loader
│   │   ├── stats.py             ← Spatial statistics (index of dispersion, etc.)
│   │   ├── schemas.py           ← Shared typed data structures (single source of truth)
│   │   ├── compatibility.py     ← Which optimizer works with which intervention, and why
│   │   ├── formula_metadata.py  ← LaTeX formulas and explanations for the UI
│   │   ├── students.py          ← Legacy experiment: COVID formula on vineyard rows
│   │   ├── run_students.py      ← Runner for the legacy students-in-rows experiment
│   │   └── data/
│   │       └── cdfa_map_2014_2016.csv   ← Real disease map (548 rows)
│   │
│   ├── optimize/                ← Optimization algorithms
│   │   ├── objective.py         ← Shared evaluate_policy() used by all optimizers
│   │   ├── grid_search.py       ← Grid search with held-out validation
│   │   ├── greedy.py            ← Marginal-NPV greedy selection
│   │   ├── risk_ranking.py      ← Transmission risk scoring
│   │   ├── genetic.py           ← Genetic algorithm
│   │   ├── bayesian.py          ← Bayesian optimization (Optuna TPE)
│   │   └── runner.py            ← API-facing dispatcher to all optimizers
│   │
│   └── api/                     ← FastAPI web server
│       ├── main.py              ← App setup, CORS, route mounting
│       ├── job_store.py         ← Thread-safe in-memory job tracking
│       ├── worker.py            ← Background thread pool for long jobs
│       └── routes/
│           ├── vineyard.py      ← GET /api/vineyard, /api/observed
│           ├── interventions.py ← GET /api/interventions, /api/compatibility
│           ├── jobs.py          ← POST/GET/DELETE simulation and optimization jobs
│           └── comparisons.py  ← POST /api/comparisons
│
├── frontend/                    ← React + TypeScript dashboard
│   └── src/
│       ├── api/                 ← API client, TypeScript types, mock fallback
│       ├── components/
│       │   ├── vineyard/        ← Canvas map (all 7,729 vines), legend
│       │   ├── intervention/    ← Formula cards (KaTeX), intervention selector, params
│       │   ├── simulation/      ← Run controls, job progress bar
│       │   ├── timeline/        ← Year scrubber, play/pause, event list
│       │   └── charts/          ← Infection curves, economics charts
│       ├── pages/
│       │   ├── Overview.tsx     ← Map + disease map view
│       │   ├── Explore.tsx      ← Full workflow: pick strategy → run → timeline
│       │   ├── Compare.tsx      ← Side-by-side strategy comparison
│       │   └── Methods.tsx      ← Plain-language explainer + all formulas
│       ├── hooks/               ← React Query hooks, timeline state machine
│       └── store/               ← Zustand global state
│
├── tests/                       ← 86 automated tests (all pass)
│   ├── test_vineyard_sim.py     ← Simulator: state machine, determinism, economics
│   ├── test_policies.py         ← All interventions: geometry, boundaries, budget
│   └── ...                      ← School model, layout, kernel tests
│
├── results/                     ← Cached simulation outputs (parquet files)
├── figures/                     ← Generated plots
├── scripts/                     ← Utility scripts (map digitisation etc.)
├── run_api.py                   ← One-command API server start
├── pyproject.toml               ← Python dependencies
└── PROJECT_PLAN.md              ← Detailed science plan for all parts
```

---

## Setup and running

### What you need installed

| Tool | Minimum version | How to check |
|------|----------------|--------------|
| Python | 3.10 | `python --version` |
| Node.js | 18 | `node --version` |
| npm | 9 | `npm --version` |
| git | any | `git --version` |

You do **not** need Docker, a database, or any cloud account.

### Step 1 — Get the code

```bash
git clone <repo-url>
cd Plant-IQ
git checkout feature/plant-iq-dashboard
```

### Step 2 — Install Python dependencies

Option A (recommended — uses `uv` for speed):
```bash
uv venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
uv pip install -e ".[dev,optimize]"
pip install fastapi "uvicorn[standard]"
```

Option B (plain pip):
```bash
pip install -e ".[dev,optimize]"
pip install fastapi "uvicorn[standard]"
```

### Step 3 — Verify everything works

```bash
python -m pytest tests/ -v
# Expected: 86 passed
```

If you see `86 passed` you're good. Any failures — open an issue.

### Step 4 — Start the backend (keep this terminal open)

```bash
python run_api.py
```

You should see:
```
INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
```

Open **http://localhost:8000/docs** in your browser — this is the interactive API documentation where you can call every endpoint directly without the frontend.

### Step 5 — Start the frontend (open a second terminal)

```bash
cd frontend
npm install          # first time only, takes ~1 minute
npm run dev
```

You should see:
```
  VITE v5.x.x  ready in Xs
  ➜  Local:   http://localhost:5173/
```

Open **http://localhost:5173** — this is the full dashboard.

> **If you skip Step 4** (don't start the backend), the frontend still works but shows labelled mock/demo data with a red warning banner. The mock data is not real simulation output — it's there so the UI is usable during frontend development. Always start the backend for real results.

---

## Walking through the app

### Tab 1 — Overview
Shows the full vineyard map with all 7,729 vines. Click any vine to see its ID, row, position, coordinates, and disease status. Toggle the historical 2014/2015/2016 disease maps on/off to see where infections were concentrated.

### Tab 2 — Explore Interventions
This is the main tab. The workflow is:

1. **Choose an intervention** (e.g. Neighbor Roguing)
2. **Read the formula card** — shows the exact mathematical rule, every symbol explained, a worked example with real vine IDs and distances, and a calibration badge (Validated / Hypothetical / Pending)
3. **Set parameters** (e.g. removal radius = 3 m)
4. **Choose an optimizer** — only compatible ones are enabled; incompatible ones show why they're disabled
5. **Click Run** — the backend runs the simulation in a background thread; a progress bar shows progress; you can cancel at any time
6. **Scrub the timeline** — use the year slider to step through each year; the map updates to show which vines changed state; click any vine to see why it was selected for removal
7. **Save the strategy** to compare later

### Tab 3 — Compare
Save 2–4 strategies and compare them side-by-side. Shows:
- Mean NPV and 5th–95th percentile range for each strategy
- ΔNPV vs the baseline (No Action)
- Infection curves overlaid on one chart
- Table of total infections, removals, tests, costs
- If confidence intervals overlap, the app says "Inconclusive" rather than claiming a winner

### Tab 4 — Methods
A plain-language explainer of every formula, model assumption, data source, and what is validated vs. hypothetical. Read this before interpreting any results.

---

## Running specific parts of the Python code

**Draw the vineyard layout:**
```bash
python -m vineyard.plots
# output: figures/part2/layout.png
```

**Run the legacy students-in-rows experiment** (Part 2 of the project plan):
```bash
python -m vineyard.run_students --runs 100
# output: results/students_in_rows.md
```

**Reproduce the Part 1A school model figures** (needs ~5 GB Zenodo download):
```bash
python -m school.zenodo
# output: figures/part1a/, results/zenodo_targets.csv
```

**Call a policy directly from Python:**
```python
import sys; sys.path.insert(0, 'src')
import numpy as np
from vineyard.layout import build_layout
from vineyard.config import VineyardConfig
from vineyard.observed import observed_year
from vineyard.sim import make_initial_state
from vineyard.schemas import PolicyConfig
from vineyard.economics import EconomicsConfig
from vineyard.policies import p2_neighbor

layout  = build_layout(VineyardConfig())
obs     = observed_year(layout)
state   = make_initial_state(layout, obs)
econ    = EconomicsConfig()
rng     = np.random.default_rng(0)

detected = set(np.where(state == 3)[0][:5])   # first 5 symptomatic vines
actions  = p2_neighbor(detected, layout, state, budget=50000,
                       year=0, cfg=PolicyConfig(intervention='P2_NEIGHBOR',
                       removal_radius_m=3.0), rng=rng, econ_cfg=econ)

print(f'{len(actions)} actions')
for a in actions[:3]:
    print(a.reason)   # e.g. "d(325,321)=2.40m ≤ r=3.0m"
```

---

## API reference

The backend has 13 endpoints. With the backend running, the full interactive documentation (with request/response schemas and a "Try it out" button) is at **http://localhost:8000/docs**.

| Method | Path | What it does |
|--------|------|-------------|
| GET | `/api/health` | Check if the server and science core are running |
| GET | `/api/vineyard` | Return all 7,729 vine coordinates |
| GET | `/api/observed` | Return the 2014–2016 historical disease map |
| GET | `/api/interventions` | Return all interventions with formulas and explanations |
| GET | `/api/compatibility` | Return the full optimizer–intervention compatibility matrix |
| GET | `/api/compatibility/{i}/{o}` | Check one specific pair |
| POST | `/api/jobs/simulation` | Submit a simulation job (returns job ID immediately) |
| POST | `/api/jobs/optimization` | Submit an optimization job |
| GET | `/api/jobs/{id}` | Check job status and progress (0–100%) |
| GET | `/api/jobs/{id}/result` | Get the full result when done |
| GET | `/api/jobs/{id}/timeline` | Get the year-by-year timeline |
| GET | `/api/jobs/{id}/metrics` | Get aggregate metrics |
| DELETE | `/api/jobs/{id}` | Cancel a running job |
| POST | `/api/comparisons` | Compare 2–4 completed jobs |

Simulation and optimization jobs run in background threads — the POST endpoints return a `job_id` immediately and you poll for results.

---

## Science status and known limitations

| Item | Status | Notes |
|------|--------|-------|
| Vineyard geometry (44 rows, 7,729 vines, spacings) | ✅ Validated | Read from Flasco 2025 / CDFA 2018 report |
| 2014–2016 historical disease map | ✅ Validated | Digitised from CDFA Fig. 1a |
| Legacy school COVID model (Part 1) | ✅ Validated | Reproduces published Zenodo figures |
| GRBV transmission kernel shape | ⚠️ Hypothetical | Exponential K(d) = exp(−d/α) is standard; α is uncalibrated |
| GRBV latent period (1–4 years) | ⚠️ Literature range | Exact distribution unknown |
| Economic parameters (costs, prices, yields) | ⚠️ Placeholder | Demo values only — do not use for financial decisions |
| Eastern hotspot reproduction | ⚠️ Not reproduced | Model gives ~44% east; observed was ~84% in 2015. Vector spatial heterogeneity not modelled. |
| Flasco Fig. 5 zonal presets (P4b) | ⏳ Pending | Exact directional geometry needs verification from original paper Fig. 5 |

**What "hypothetical" means here:** We picked numbers that make the simulator demonstrate the trade-offs clearly (e.g. removing vines costs money, disease reduces yield). The relative comparisons between strategies are meaningful as a research tool. The absolute dollar values are not.

---

## Contributing and known next steps

If you're picking this up:

1. **Flasco Fig. 5 presets (P4b)** — look up [Flasco et al. 2025, npj Viruses 3:29](https://www.nature.com/articles/s44298-025-00111-2), find Fig. 5, and implement the exact 6/8/24/48-neighbor directional removal patterns in `src/vineyard/policies.py` → `p4_zonal_flasco()`. The skeleton is there; fill in the geometry.

2. **Calibrate the transmission model** — fit `beta` and `alpha` to reproduce the 2014→2015 disease spread pattern. The eastern hotspot (84% of new 2015 infections east of pos 137) is the key target. See `src/vineyard/stats.py` → `pattern_measures()`.

3. **Replace placeholder economics** — find published values from Ricketts et al. 2017 or Atallah et al. 2015 for removal costs, replant costs, and yield penalties. Update `src/vineyard/economics.py` → `EconomicsConfig` defaults.

4. **Full E2E test** — add a Playwright or Cypress test that starts both servers and walks through the full user journey.

---

## Papers and data sources

| Source | Used for |
|--------|---------|
| [Flasco et al. 2025, npj Viruses 3:29](https://www.nature.com/articles/s44298-025-00111-2) | Vineyard block geometry, disease maps, zonal roguing rules |
| [McGee et al. 2021, PNAS 118(39)](https://www.pnas.org/doi/full/10.1073/pnas.2108909118) | COVID school transmission model (adapted as legacy simulator) |
| [Fuchs CDFA Red Blotch Report 2018](https://static.cdfa.ca.gov/PiercesDisease/reports%2f2018%2fFuchs%20Red%20Blotch%20Report%203.25.18.pdf) | Row lengths, vine counts, 2014–2016 disease positions |
| [Zenodo 10.5281/zenodo.5237328](https://zenodo.org/records/5237328) | School model simulation output data (~5 GB) |
| Ricketts et al. 2017 | Economic parameter estimates (not yet incorporated) |
| Atallah et al. 2015 | Economic parameter estimates (not yet incorporated) |

---

## Quick troubleshooting

**`ModuleNotFoundError: No module named 'fastapi'`**
```bash
pip install fastapi "uvicorn[standard]"
```

**`ModuleNotFoundError: No module named 'vineyard'`**
```bash
pip install -e .      # run from repo root
```

**Frontend shows "API not available" banner**
The backend isn't running. Open a terminal, `cd` to repo root, and run `python run_api.py`.

**`npm install` fails**
Make sure Node ≥ 18: `node --version`. On Mac: `brew install node`.

**Tests fail**
```bash
pip install -e ".[dev,optimize]"
python -m pytest tests/ -v --tb=short
```
If a specific test fails, open an issue with the full output.

**Port 8000 or 5173 already in use**
```bash
# Kill whatever is using port 8000
lsof -ti:8000 | xargs kill -9
# Or change the port in run_api.py (port=8001) and frontend/.env.local (VITE_API_URL=http://localhost:8001)
```
