# DS@GT Fall 2026: Plant IQ Team
A research project with Sam Brown. Fit models of how plant disease spreads (including physics-informed and epidemiological ODE models) and use them to plan management decisions such as testing, removal and replanting under budget and labor limits.

Paper that could act as a template for the work discussed:
https://www.pnas.org/doi/full/10.1073/pnas.2108909118.

## Setup

```bash
uv venv && source .venv/bin/activate
uv pip install -e ".[dev,optimize]"
pytest
```

To match the exact library versions the committed results were made with:

```bash
uv pip install -r requirements-lock.txt && uv pip install -e . --no-deps
```

See `PROJECT_PLAN.md` for the full plan.

## Part 1A: reproduce the PNAS figures from the Zenodo data

```bash
python -m school.zenodo
```

One command does everything:
1. Downloads the two raw files from Zenodo (10.5281/zenodo.5237328, ~5.2 GB) into `data/` if missing, and verifies their MD5 checksums.
2. Extracts the needed columns to `data/zenodo_*.parquet`, about 1 minute, once (`--overwrite` redoes it).
3. Validates the data's accounting rules (stops with an error if any fail).
4. Writes `results/zenodo_targets.csv` (per-figure summaries) plus `results/zenodo_anomalies.csv` and `results/zenodo_block_comparison.csv` (evidence for the data-handling choices).
5. Draws Figs. 2C/D and 3–7 for both schools into `figures/part1a/`.

Options: `--school primary|secondary`, `--no-figures`. Data notes and results are in `PROJECT_PLAN.md`, Part 1A.

## Part 2: vineyard layout

```bash
python -m vineyard.plots   # draws the block to figures/part2/layout.png
```

---

## Plant IQ Dashboard (branch: feature/plant-iq-dashboard)

Interactive vineyard disease management app — simulation, intervention strategies, optimization, and comparison. **Research prototype: all economic parameters are hypothetical placeholders.**

### Requirements

| Tool | Version |
|------|---------|
| Python | ≥ 3.10 |
| Node.js | ≥ 18 |
| npm | ≥ 9 |

### Quick start (two terminals)

**Terminal 1 — Python backend:**
```bash
# From repo root
pip install fastapi "uvicorn[standard]"
python run_api.py
# API running at http://localhost:8000
# Interactive docs at http://localhost:8000/docs
```

**Terminal 2 — React frontend:**
```bash
cd frontend
npm install
npm run dev
# Dashboard at http://localhost:5173
```

### Run the science tests

```bash
python -m pytest tests/ -v   # 86 tests, all should pass
```

### What's in the dashboard

- **Vineyard map** — all 7,729 real vines from the Flasco block (Napa County), zoomable/pannable
- **7 interventions** — P0 No Action through P6 Replanting, each with formula, symbol table, and worked example
- **5 optimizers** — Manual, Grid Search, Greedy, Genetic, Bayesian (Optuna); incompatible combinations are disabled with an explanation
- **Timeline** — step through each year to see infection spread, removals, and economics
- **Comparison** — run 2–4 strategies and compare NPV, infection counts, and costs

### Science caveats

| Item | Status |
|------|--------|
| Vineyard geometry (44 rows, 7,729 vines) | ✅ Validated from Flasco 2025 / CDFA 2018 |
| 2014–2016 historical disease map | ✅ Digitised from CDFA report |
| GRBV transmission model | ⚠️ Proposed/unvalidated — hypothetical parameters |
| Economic parameters | ⚠️ Hypothetical placeholders only |
| Flasco Fig. 5 zonal presets (P4ii) | ⏳ Pending verification against original paper |

### Layout (new files)

```
src/vineyard/
  sim.py          SEIRS stochastic simulator (annual-step, 7 vine states)
  policies.py     P0–P6 intervention policies (metre-based geometry)
  economics.py    NPV, annual cashflow, yield maturation
  schemas.py      Shared typed data structures (Pydantic)
  compatibility.py  Which optimizer works with which intervention, and why
  formula_metadata.py  LaTeX formulas and plain-English descriptions
src/optimize/
  objective.py    Shared evaluate_policy() used by all optimizers
  grid_search.py  Grid search over policy parameters
  greedy.py       Marginal-NPV greedy vine/zone selection
  risk_ranking.py  Transmission risk scoring
  genetic.py      Genetic algorithm (tournament, crossover, mutation)
  bayesian.py     Bayesian optimization (Optuna TPE)
  runner.py       API-facing dispatcher
src/api/
  main.py         FastAPI app (13 endpoints, CORS for localhost:5173)
  worker.py       Background thread pool for simulation/optimization jobs
  job_store.py    Thread-safe in-memory job store
  routes/         vineyard, interventions, jobs, comparisons
frontend/
  src/            React + TypeScript + Vite
    components/   VineyardMap (Canvas), FormulaCard (KaTeX), TimelineControls, ...
    pages/        Overview, Explore, Compare, Methods
    api/          Axios client + TypeScript types mirroring Python schemas
run_api.py        One-command backend start script
```
