"""Background thread-pool worker for simulation and optimisation jobs.

Each submitted job runs in a separate thread so the FastAPI event loop is never
blocked by heavy computation.  The worker imports the science core lazily —
if it is not yet implemented it falls back to a stub result with a clear warning.
"""

from __future__ import annotations

import hashlib
import json
import traceback
from concurrent.futures import ThreadPoolExecutor

from vineyard.schemas import (
    JobStatus,
    OptResult,
    OptTrialResult,
    PolicyConfig,
    RunSummary,
    SimConfig,
    SimResult,
    YearSnapshot,
)

from .job_store import job_store

executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="plantiq-worker")


# ---------------------------------------------------------------------------
# Public submit helpers
# ---------------------------------------------------------------------------

def submit_simulation_job(job_id: str, request_data: dict) -> None:
    executor.submit(_run_simulation, job_id, request_data)


def submit_optimization_job(job_id: str, request_data: dict) -> None:
    executor.submit(_run_optimization, job_id, request_data)


# ---------------------------------------------------------------------------
# Config hashing (for reproducibility metadata)
# ---------------------------------------------------------------------------

def _config_hash(payload: dict) -> str:
    blob = json.dumps(payload, sort_keys=True, default=str)
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


# ---------------------------------------------------------------------------
# Simulation worker
# ---------------------------------------------------------------------------

def _run_simulation(job_id: str, data: dict) -> None:
    job_store.update_status(job_id, JobStatus.RUNNING, progress=0.0, message="Starting simulation…")
    try:
        policy_config = PolicyConfig(**data["policy_config"])
        sim_config = SimConfig(**data["sim_config"])

        from vineyard.economics import EconomicsConfig as _EconCfg  # noqa: F401
        econ_config_dict = data.get("economics_config", {})

        n_runs: int = int(data.get("n_runs", 50))
        seed: int = int(data.get("seed", 42))
        vineyard_id: str = data.get("vineyard_id", "flasco")

        if job_store.is_cancelled(job_id):
            return

        # Try to import and use the real science core
        try:
            from vineyard.sim import run_simulation_multi
            result = run_simulation_multi(
                policy_config=policy_config,
                sim_config=sim_config,
                econ_config_dict=econ_config_dict,
                n_runs=n_runs,
                seed=seed,
                vineyard_id=vineyard_id,
                job_id=job_id,
                progress_cb=lambda p, msg: job_store.update_status(
                    job_id, JobStatus.RUNNING, progress=p, message=msg
                ),
                cancel_cb=lambda: job_store.is_cancelled(job_id),
            )
        except (ImportError, NotImplementedError, AttributeError):
            # Science core not yet complete — return a clearly-labelled stub result
            result = _stub_sim_result(job_id, data, policy_config, sim_config, n_runs, seed, vineyard_id)

        job_store.update_status(
            job_id, JobStatus.DONE, progress=1.0,
            message="Simulation complete.", result=result,
        )

    except Exception as exc:  # noqa: BLE001
        job_store.update_status(
            job_id, JobStatus.FAILED,
            error=f"{type(exc).__name__}: {exc}\n{traceback.format_exc()}",
            message="Simulation failed.",
        )


# ---------------------------------------------------------------------------
# Optimisation worker
# ---------------------------------------------------------------------------

def _run_optimization(job_id: str, data: dict) -> None:
    job_store.update_status(job_id, JobStatus.RUNNING, progress=0.0, message="Starting optimisation…")
    try:
        policy_config = PolicyConfig(**data["policy_config"])
        sim_config = SimConfig(**data["sim_config"])

        from vineyard.schemas import OptimizerConfig as _OptCfg  # noqa: F401
        optimizer_config_dict = data.get("optimizer_config", {})
        econ_config_dict = data.get("economics_config", {})
        seed: int = int(data.get("seed", 42))
        vineyard_id: str = data.get("vineyard_id", "flasco")

        if job_store.is_cancelled(job_id):
            return

        try:
            from optimize.runner import run_optimization
            result = run_optimization(
                policy_config=policy_config,
                sim_config=sim_config,
                optimizer_config_dict=optimizer_config_dict,
                econ_config_dict=econ_config_dict,
                seed=seed,
                vineyard_id=vineyard_id,
                job_id=job_id,
                progress_cb=lambda p, msg: job_store.update_status(
                    job_id, JobStatus.RUNNING, progress=p, message=msg
                ),
                cancel_cb=lambda: job_store.is_cancelled(job_id),
            )
        except (ImportError, NotImplementedError, AttributeError):
            result = _stub_opt_result(job_id, data, policy_config, sim_config, seed)

        job_store.update_status(
            job_id, JobStatus.DONE, progress=1.0,
            message="Optimisation complete.", result=result,
        )

    except Exception as exc:  # noqa: BLE001
        job_store.update_status(
            job_id, JobStatus.FAILED,
            error=f"{type(exc).__name__}: {exc}\n{traceback.format_exc()}",
            message="Optimisation failed.",
        )


# ---------------------------------------------------------------------------
# Stub results (returned when science core is not yet available)
# ---------------------------------------------------------------------------

_STUB_WARNING = (
    "STUB RESULT — science core not yet implemented. "
    "All numbers are placeholder zeros. "
    "Simulation uses HYPOTHETICAL/unvalidated parameters. Not a validated GRBV forecast."
)


def _stub_sim_result(
    job_id: str, data: dict,
    policy_config: PolicyConfig,
    sim_config: SimConfig,
    n_runs: int, seed: int, vineyard_id: str,
) -> SimResult:
    from vineyard.schemas import EconomicsConfig
    econ = EconomicsConfig(**data.get("economics_config", {}))
    timeline = [
        YearSnapshot(
            year=y,
            n_susceptible=7729, n_latent=0, n_infectious_pre=0,
            n_infectious_sym=0, n_infectious_asym=0,
            n_removed=0, n_replanted=0,
            n_ever_infected=0, n_symptomatic_known=0,
            state_changes={}, actions=[], test_results=[],
            revenue=0.0, operating_cost=0.0, testing_cost=0.0,
            removal_cost=0.0, replant_cost=0.0,
            net_cash_flow=0.0, discounted_cash_flow=0.0,
        )
        for y in range(sim_config.horizon_years)
    ]
    run_summaries = [
        RunSummary(run=r, seed=seed + r, final_ever_infected=0,
                   final_removed=0, final_symptomatic=0, total_npv=0.0)
        for r in range(n_runs)
    ]
    return SimResult(
        job_id=job_id,
        policy_config=policy_config,
        sim_config=sim_config,
        economics_config=econ,
        vineyard=vineyard_id,
        n_runs=n_runs,
        mean_npv=0.0, p5_npv=0.0, p95_npv=0.0,
        mean_ever_infected=0.0, p5_ever_infected=0.0, p95_ever_infected=0.0,
        mean_total_removed=0.0,
        timeline=timeline,
        run_summaries=run_summaries,
        calibration_note=_STUB_WARNING,
        model_version="stub-0.0",
        config_hash=_config_hash(data),
    )


def _stub_opt_result(
    job_id: str, data: dict,
    policy_config: PolicyConfig,
    sim_config: SimConfig,
    seed: int,
) -> OptResult:
    from vineyard.schemas import OptimizerType
    opt_type_str = data.get("optimizer_config", {}).get("optimizer", "manual")
    try:
        opt_type = OptimizerType(opt_type_str)
    except ValueError:
        opt_type = OptimizerType.MANUAL
    stub_sim = _stub_sim_result(job_id, data, policy_config, sim_config, 1, seed, "flasco")
    return OptResult(
        job_id=job_id,
        optimizer=opt_type,
        policy_config=policy_config,
        best_params={},
        best_mean_npv=0.0, best_p5_npv=0.0, best_p95_npv=0.0,
        n_trials=0,
        trials=[],
        best_sim_result=stub_sim,
        calibration_note=_STUB_WARNING,
    )
