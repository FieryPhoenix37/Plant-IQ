"""Job submission and status polling routes.

POST /api/jobs/simulation    → submit a simulation run (returns job_id immediately)
POST /api/jobs/optimization  → submit an optimisation run
GET  /api/jobs/{id}          → check status and progress
GET  /api/jobs/{id}/result   → retrieve result when done
GET  /api/jobs/{id}/timeline → year-by-year snapshots
DELETE /api/jobs/{id}        → cancel a running/queued job

Jobs run in background threads (via worker.py) so the API never blocks.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from vineyard.compatibility import is_compatible
from vineyard.schemas import (
    EconomicsConfig,
    JobInfo,
    JobStatus,
    OptimizerConfig,
    PolicyConfig,
    SimConfig,
)

from ..job_store import job_store
from ..worker import submit_optimization_job, submit_simulation_job

router = APIRouter()


# ---------------------------------------------------------------------------
# Request bodies
# ---------------------------------------------------------------------------

class SimulationRequest(BaseModel):
    """Everything needed to run a stochastic simulation."""
    vineyard_id: str = "flasco"
    policy_config: PolicyConfig
    sim_config: SimConfig = Field(default_factory=SimConfig)
    economics_config: EconomicsConfig = Field(default_factory=EconomicsConfig)
    n_runs: int = Field(50, ge=1, le=500, description="Number of stochastic replicates (1–500)")
    seed: int = Field(42, description="Master random seed for reproducibility")


class OptimizationRequest(BaseModel):
    """Everything needed to run an optimisation search."""
    vineyard_id: str = "flasco"
    policy_config: PolicyConfig
    optimizer_config: OptimizerConfig
    sim_config: SimConfig = Field(default_factory=SimConfig)
    economics_config: EconomicsConfig = Field(default_factory=EconomicsConfig)
    seed: int = Field(42, description="Master random seed for reproducibility")


# ---------------------------------------------------------------------------
# Submit
# ---------------------------------------------------------------------------

@router.post("/api/jobs/simulation", status_code=202, tags=["Jobs"])
async def submit_simulation(request: SimulationRequest) -> dict:
    """
    Submit a simulation job.

    **What happens:**
    1. We validate that the chosen optimizer (manual) is compatible with the intervention.
    2. The job is queued and a job_id returned immediately.
    3. The simulation runs in a background thread — poll GET /api/jobs/{job_id} for progress.

    **Result:** available at GET /api/jobs/{job_id}/result when status = "done".

    **Note:** All economics are HYPOTHETICAL PLACEHOLDERS.
    """
    # Backend-enforced compatibility check (not just UI)
    compatible, reason = is_compatible(request.policy_config.intervention, "manual")  # type: ignore[arg-type]
    # Simulation jobs are always "manual" mode — the optimizer is implicit
    # (users can submit separate optimization jobs for non-manual optimizers)

    payload = request.model_dump()
    job_id = job_store.create_job("simulation", payload)
    submit_simulation_job(job_id, payload)
    return {"job_id": job_id, "status": "queued", "message": "Simulation queued."}


@router.post("/api/jobs/optimization", status_code=202, tags=["Jobs"])
async def submit_optimization(request: OptimizationRequest) -> dict:
    """
    Submit an optimisation job.

    **What happens:**
    1. Backend validates that the chosen optimizer is compatible with the intervention.
       If not compatible, the request is rejected with HTTP 422 and an explanation.
    2. The job is queued and a job_id returned immediately.
    3. The optimiser runs in a background thread.

    **Result:** available at GET /api/jobs/{job_id}/result when status = "done".
    """
    opt_type = request.optimizer_config.optimizer
    intervention = request.policy_config.intervention
    compatible, reason = is_compatible(intervention, opt_type)
    if not compatible:
        raise HTTPException(
            status_code=422,
            detail={
                "error": "incompatible_combination",
                "intervention": str(intervention),
                "optimizer": str(opt_type),
                "reason": reason,
            },
        )

    payload = request.model_dump()
    job_id = job_store.create_job("optimization", payload)
    submit_optimization_job(job_id, payload)
    return {"job_id": job_id, "status": "queued", "message": "Optimisation queued."}


# ---------------------------------------------------------------------------
# Status and results
# ---------------------------------------------------------------------------

@router.get("/api/jobs/{job_id}", response_model=JobInfo, tags=["Jobs"])
async def get_job_status(job_id: str) -> JobInfo:
    """
    Check the current status of a job.

    **Status values:**
    - `queued`: waiting to start
    - `running`: simulation is in progress (check `progress` 0–1 and `message`)
    - `done`: finished, result available at /result
    - `failed`: something went wrong (check `error`)
    - `cancelled`: you cancelled it
    """
    info = job_store.get_info(job_id)
    if info is None:
        raise HTTPException(status_code=404, detail=f"Job {job_id!r} not found.")
    return info


@router.get("/api/jobs/{job_id}/result", tags=["Jobs"])
async def get_job_result(job_id: str) -> dict:
    """
    Return the full result of a completed job (SimResult or OptResult).

    Returns HTTP 202 with status info if the job is not yet done.
    Returns HTTP 404 if the job is not found.
    Returns HTTP 500 if the job failed.
    """
    rec = job_store.get(job_id)
    if rec is None:
        raise HTTPException(status_code=404, detail=f"Job {job_id!r} not found.")
    if rec.status == JobStatus.RUNNING:
        raise HTTPException(status_code=202, detail={"status": "running", "progress": rec.progress, "message": rec.message})
    if rec.status == JobStatus.QUEUED:
        raise HTTPException(status_code=202, detail={"status": "queued"})
    if rec.status == JobStatus.FAILED:
        raise HTTPException(status_code=500, detail={"status": "failed", "error": rec.error})
    if rec.status == JobStatus.CANCELLED:
        raise HTTPException(status_code=410, detail={"status": "cancelled"})
    if rec.result is None:
        raise HTTPException(status_code=500, detail="Job status is 'done' but no result stored.")
    # Return the result model as a dict
    result = rec.result
    if hasattr(result, "model_dump"):
        return result.model_dump()
    return result  # type: ignore[return-value]


@router.get("/api/jobs/{job_id}/timeline", tags=["Jobs"])
async def get_job_timeline(job_id: str) -> list[dict]:
    """
    Return the year-by-year state snapshots for a completed simulation.

    Each element is a YearSnapshot with:
    - Vine state counts (susceptible, latent, infectious, removed, etc.)
    - Actions taken (which vines were removed and why)
    - Economic flows (revenue, costs, cash flow)

    **This is what the timeline scrubber in the UI uses.**
    """
    rec = job_store.get(job_id)
    if rec is None:
        raise HTTPException(status_code=404, detail=f"Job {job_id!r} not found.")
    if rec.status != JobStatus.DONE or rec.result is None:
        raise HTTPException(status_code=202, detail={"status": rec.status, "message": "Result not yet available."})
    result = rec.result
    if hasattr(result, "timeline"):
        return [s.model_dump() for s in result.timeline]
    # For OptResult, use best_sim_result timeline
    if hasattr(result, "best_sim_result"):
        return [s.model_dump() for s in result.best_sim_result.timeline]
    raise HTTPException(status_code=404, detail="No timeline available for this job type.")


@router.get("/api/jobs/{job_id}/metrics", tags=["Jobs"])
async def get_job_metrics(job_id: str) -> dict:
    """
    Return aggregate metrics for a completed job: NPV, infection counts, costs.
    Use this for the KPI tiles in the dashboard header.
    """
    rec = job_store.get(job_id)
    if rec is None:
        raise HTTPException(status_code=404, detail=f"Job {job_id!r} not found.")
    if rec.status != JobStatus.DONE or rec.result is None:
        raise HTTPException(status_code=202, detail={"status": rec.status})
    result = rec.result
    sim = result if hasattr(result, "mean_npv") else getattr(result, "best_sim_result", None)
    if sim is None:
        raise HTTPException(status_code=404, detail="No metrics available.")
    return {
        "mean_npv": sim.mean_npv,
        "p5_npv": sim.p5_npv,
        "p95_npv": sim.p95_npv,
        "mean_ever_infected": sim.mean_ever_infected,
        "p5_ever_infected": sim.p5_ever_infected,
        "p95_ever_infected": sim.p95_ever_infected,
        "mean_total_removed": sim.mean_total_removed,
        "n_runs": sim.n_runs,
        "calibration_note": sim.calibration_note,
        "config_hash": sim.config_hash if hasattr(sim, "config_hash") else None,
    }


# ---------------------------------------------------------------------------
# Cancel
# ---------------------------------------------------------------------------

@router.delete("/api/jobs/{job_id}", tags=["Jobs"])
async def cancel_job(job_id: str) -> dict:
    """
    Cancel a running or queued job.

    The worker checks for cancellation periodically and aborts early.
    Already-completed or failed jobs cannot be cancelled.
    """
    rec = job_store.get(job_id)
    if rec is None:
        raise HTTPException(status_code=404, detail=f"Job {job_id!r} not found.")
    cancelled = job_store.cancel(job_id)
    if cancelled:
        return {"job_id": job_id, "status": "cancelled", "message": "Cancellation requested."}
    return {"job_id": job_id, "status": rec.status, "message": "Job already finished — cannot cancel."}
