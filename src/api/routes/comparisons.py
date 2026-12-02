"""Comparison route: compare 2–4 completed simulation jobs side by side.

POST /api/comparisons → ComparisonResult

For each job:
- NPV mean + 5th/95th percentile
- Disease: mean ever-infected, final symptomatic
- Costs: by category (removal, replant, testing, operating)
- ΔNPV relative to job_ids[0] (the baseline)
- Synchronized timeline (all jobs' state counts per year)

Winner determination:
- "economically_preferred": highest mean NPV
- "best_disease_control": lowest mean ever-infected
- "least_expensive": lowest total intervention cost
- If NPV confidence intervals overlap → "inconclusive" (not forced winner)

Warnings when comparisons are not strictly apples-to-apples:
- Different sim_config assumptions
- Different seeds (not paired comparison)
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from vineyard.schemas import JobStatus

from ..job_store import job_store

router = APIRouter()


class ComparisonRequest(BaseModel):
    job_ids: list[str] = Field(..., min_length=2, max_length=4,
                               description="2–4 completed simulation job IDs to compare")


@router.post("/api/comparisons", tags=["Comparisons"])
async def create_comparison(request: ComparisonRequest) -> dict:
    """
    Compare 2–4 completed simulation jobs.

    **What you get back:**
    - Side-by-side NPV, disease burden, and cost breakdown
    - ΔNPV: how much better/worse each strategy is vs the first job (the baseline)
    - Synchronized timeline: state counts at each year for every job
    - Winner labels for three dimensions: economic, disease, and cost
    - Warnings if the jobs used different assumptions or seeds

    **Honest uncertainty:** if NPV confidence intervals overlap, the economic
    winner is labelled "inconclusive" rather than forcing a winner.
    """
    # Collect all job records
    records = []
    for jid in request.job_ids:
        rec = job_store.get(jid)
        if rec is None:
            raise HTTPException(status_code=404, detail=f"Job {jid!r} not found.")
        if rec.status != JobStatus.DONE or rec.result is None:
            raise HTTPException(
                status_code=422,
                detail=f"Job {jid!r} is not completed (status={rec.status}). Wait for all jobs to finish.",
            )
        records.append(rec)

    # Extract sim results (handle both SimResult and OptResult)
    sim_results = []
    for rec in records:
        result = rec.result
        if hasattr(result, "mean_npv"):
            sim_results.append(result)
        elif hasattr(result, "best_sim_result"):
            sim_results.append(result.best_sim_result)
        else:
            raise HTTPException(status_code=422, detail=f"Job {rec.job_id!r} has no comparable result.")

    # Build comparison entries
    entries = []
    for i, (rec, sim) in enumerate(zip(records, sim_results)):
        payload = rec.payload
        total_costs = sum(
            sum(snap.removal_cost + snap.replant_cost + snap.testing_cost
                for snap in sim.timeline)
            for _ in [1]  # single pass
        )
        removal_cost = sum(s.removal_cost for s in sim.timeline)
        replant_cost = sum(s.replant_cost for s in sim.timeline)
        testing_cost = sum(s.testing_cost for s in sim.timeline)
        operating_cost = sum(s.operating_cost for s in sim.timeline)
        total_revenue = sum(s.revenue for s in sim.timeline)

        entries.append({
            "job_id": rec.job_id,
            "label": f"Strategy {i+1}" if i > 0 else "Baseline",
            "intervention": str(sim.policy_config.intervention),
            "mean_npv": sim.mean_npv,
            "p5_npv": sim.p5_npv,
            "p95_npv": sim.p95_npv,
            "mean_ever_infected": sim.mean_ever_infected,
            "p5_ever_infected": sim.p5_ever_infected,
            "p95_ever_infected": sim.p95_ever_infected,
            "mean_total_removed": sim.mean_total_removed,
            "n_runs": sim.n_runs,
            "total_revenue": total_revenue,
            "cost_breakdown": {
                "removal": removal_cost,
                "replant": replant_cost,
                "testing": testing_cost,
                "operating": operating_cost,
                "total_intervention": removal_cost + replant_cost + testing_cost,
            },
            "calibration_note": sim.calibration_note,
        })

    # ΔNPV relative to baseline (first job)
    baseline_npv = entries[0]["mean_npv"]
    for entry in entries:
        entry["delta_npv"] = entry["mean_npv"] - baseline_npv

    # Winner determination
    economic_winner = _pick_winner(
        entries, "mean_npv", higher_is_better=True,
        p5_key="p5_npv", p95_key="p95_npv",
    )
    disease_winner = _pick_winner(
        entries, "mean_ever_infected", higher_is_better=False,
        p5_key="p5_ever_infected", p95_key="p95_ever_infected",
    )
    cost_winner = min(entries, key=lambda e: e["cost_breakdown"]["total_intervention"])["job_id"]

    # Synchronized timeline (all years, all jobs)
    max_years = max(len(sim.timeline) for sim in sim_results)
    timeline = []
    for year_idx in range(max_years):
        year_entry: dict = {"year": year_idx}
        for rec, sim in zip(records, sim_results):
            if year_idx < len(sim.timeline):
                snap = sim.timeline[year_idx]
                year_entry[rec.job_id] = {
                    "n_susceptible": snap.n_susceptible,
                    "n_latent": snap.n_latent,
                    "n_infectious_sym": snap.n_infectious_sym,
                    "n_removed": snap.n_removed,
                    "n_ever_infected": snap.n_ever_infected,
                    "net_cash_flow": snap.net_cash_flow,
                }
        timeline.append(year_entry)

    # Warnings
    warnings: list[str] = []
    seeds = [rec.payload.get("seed") for rec in records]
    if len(set(seeds)) > 1:
        warnings.append(
            "Jobs used different seeds — results are not directly paired. "
            "NPV differences include stochastic noise, not just policy differences."
        )
    sim_configs = [rec.payload.get("sim_config") for rec in records]
    unique_configs = {str(c) for c in sim_configs}
    if len(unique_configs) > 1:
        warnings.append(
            "Jobs used different simulation configurations (disease parameters, horizon, etc.). "
            "Differences reflect both the policy and the different assumptions — not a fair comparison."
        )

    return {
        "entries": entries,
        "winners": {
            "economically_preferred": economic_winner,
            "best_disease_control": disease_winner,
            "least_expensive": cost_winner,
        },
        "timeline": timeline,
        "warnings": warnings,
        "calibration_note": (
            "All results use HYPOTHETICAL/unvalidated parameters. "
            "NPV values are illustrative — not a validated economic forecast."
        ),
    }


def _pick_winner(
    entries: list[dict],
    metric_key: str,
    higher_is_better: bool,
    p5_key: str,
    p95_key: str,
) -> str:
    """Return job_id of winner, or 'inconclusive' if confidence intervals overlap."""
    sorted_entries = sorted(entries, key=lambda e: e[metric_key], reverse=higher_is_better)
    best = sorted_entries[0]
    second = sorted_entries[1] if len(sorted_entries) > 1 else None

    if second is None:
        return best["job_id"]

    # Check overlap: best's p5 vs second's p95 (or vice versa for lower-is-better)
    if higher_is_better:
        overlap = best[p5_key] < second[p95_key]
    else:
        overlap = best[p95_key] > second[p5_key]

    if overlap:
        return "inconclusive"
    return best["job_id"]
