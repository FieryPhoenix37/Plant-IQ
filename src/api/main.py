"""Plant IQ FastAPI application.

Start the server:
    python run_api.py          # from repo root (recommended)
    uvicorn api.main:app --reload --app-dir src   # direct uvicorn

API docs (interactive):
    http://localhost:8000/docs    (Swagger UI)
    http://localhost:8000/redoc  (ReDoc)
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .routes import comparisons, interventions, jobs, vineyard

app = FastAPI(
    title="Plant IQ API",
    description=(
        "Vineyard disease management simulation and optimisation.\n\n"
        "**Research prototype**: all disease and economic parameters are "
        "HYPOTHETICAL PLACEHOLDERS unless explicitly labelled as calibrated. "
        "Results are not validated GRBV forecasts."
    ),
    version="0.1.0",
    contact={"name": "Plant IQ team"},
)

# Allow the React Vite dev server and common local ports
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",   # Vite default
        "http://localhost:3000",   # Create-React-App / Next.js default
        "http://127.0.0.1:5173",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount route modules
app.include_router(vineyard.router)
app.include_router(interventions.router)
app.include_router(jobs.router)
app.include_router(comparisons.router)


@app.get("/api/health", tags=["Meta"])
async def health() -> dict:
    """
    Quick health check.  Returns the API version and whether the science core
    (simulation engine) has been successfully imported.
    """
    try:
        from vineyard.sim import run_simulation_multi  # noqa: F401
        science_core = "available"
    except (ImportError, NotImplementedError, AttributeError):
        science_core = "stub — science core not yet implemented"

    return {
        "status": "ok",
        "version": "0.1.0",
        "science_core": science_core,
        "note": (
            "All disease/economic parameters are HYPOTHETICAL PLACEHOLDERS. "
            "Not a validated GRBV forecast."
        ),
    }
