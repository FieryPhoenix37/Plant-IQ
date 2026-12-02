import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { InterventionSelector } from "../components/intervention/InterventionSelector";
import { PolicyParams } from "../components/intervention/PolicyParams";
import { FormulaCard } from "../components/intervention/FormulaCard";
import { OptimizerSelector } from "../components/intervention/OptimizerSelector";
import { RunControls } from "../components/simulation/RunControls";
import { JobProgress } from "../components/simulation/JobProgress";
import { TimelineControls } from "../components/timeline/TimelineControls";
import { VineyardMap } from "../components/vineyard/VineyardMap";
import { MapLegend } from "../components/vineyard/MapLegend";
import { InfectionCurve, EconomicsChart } from "../components/charts/InfectionCurve";
import { useVineyard, useObserved, useInterventionMeta, useCompatibility } from "../hooks/useVineyard";
import { useJobStatus, useSimResult } from "../hooks/useJob";
import { useTimeline } from "../hooks/useTimeline";
import { useAppStore } from "../store/useAppStore";
import { submitSimJob, cancelJob } from "../api/jobs";
import type { OptimizerType } from "../api/types";
import styles from "./Explore.module.css";

export function Explore() {
  const {
    policyConfig, simConfig, economicsConfig,
    setPolicyConfig, setSimConfig,
    activeJobId, setActiveJob,
    currentSimResult, setSimResult,
    saveStrategy,
  } = useAppStore();

  const [optimizer, setOptimizer] = useState<OptimizerType>("manual");
  const [strategyName, setStrategyName] = useState("");

  const { data: geometry } = useVineyard();
  const { data: observed } = useObserved();
  const { data: interventionMeta } = useInterventionMeta();
  const { data: compatibility } = useCompatibility();
  const { data: jobInfo } = useJobStatus(activeJobId);
  const { data: simResult } = useSimResult(
    activeJobId,
    jobInfo?.status === "done" && jobInfo.result_available,
  );

  // Store result when it arrives
  if (simResult && simResult !== currentSimResult) {
    setSimResult(simResult);
  }

  const timeline = useTimeline(
    currentSimResult?.timeline,
    geometry?.n_vines ?? 0,
  );

  const runMutation = useMutation({
    mutationFn: () =>
      submitSimJob({
        vineyard_id: "flasco",
        policy_config: policyConfig,
        sim_config: simConfig,
        economics_config: economicsConfig,
      }),
    onSuccess: (jobId) => setActiveJob(jobId, "simulation"),
    onError: (err) => {
      // If API unavailable, show mock result
      console.error("API error:", err);
      setSimResult({
        ...currentSimResult!,
        calibration_note: "⚠️ API unavailable — showing demo data",
      });
    },
  });

  const selectedMeta = interventionMeta?.find(
    (m) => m.intervention === policyConfig.intervention,
  );

  // Build current values for formula card
  const currentValues: Record<string, string | number> = {
    r: policyConfig.removal_radius_m,
    k: policyConfig.row_k,
    "\\theta": policyConfig.zone_threshold,
  };

  return (
    <div className={styles.container}>
      <h1 style={{ marginBottom: 4 }}>Explore Interventions</h1>
      <p className="text-muted text-sm" style={{ marginBottom: 20 }}>
        Choose a disease management strategy, configure its parameters, then run simulations to see
        how infection spreads and what it costs over {simConfig.horizon_years} years.
      </p>

      <div className={styles.body}>
        {/* Left column: configuration */}
        <div className={styles.configPanel}>
          {/* Step 1: Choose intervention */}
          <div className="card">
            <h3 style={{ marginBottom: 12 }}>1. Choose intervention</h3>
            <InterventionSelector
              value={policyConfig.intervention}
              onChange={(v) => setPolicyConfig({ intervention: v })}
            />
          </div>

          {/* Step 2: Formula explanation */}
          {selectedMeta && (
            <FormulaCard meta={selectedMeta} currentValues={currentValues} />
          )}

          {/* Step 3: Policy parameters */}
          <div className="card">
            <h3 style={{ marginBottom: 12 }}>2. Configure parameters</h3>
            <PolicyParams
              config={policyConfig}
              onChange={(c) => setPolicyConfig(c)}
            />
          </div>

          {/* Step 4: Choose optimizer */}
          {compatibility && (
            <div className="card">
              <h3 style={{ marginBottom: 12 }}>3. Optimization method</h3>
              <OptimizerSelector
                value={optimizer}
                intervention={policyConfig.intervention}
                compatibility={compatibility}
                onChange={setOptimizer}
              />
            </div>
          )}

          {/* Step 5: Run */}
          <RunControls
            simConfig={simConfig}
            onSimConfigChange={(c) => setSimConfig(c)}
            onRun={() => runMutation.mutate()}
            onCancel={() => { if (activeJobId) cancelJob(activeJobId); }}
            isRunning={jobInfo?.status === "running" || jobInfo?.status === "queued"}
            disabled={runMutation.isPending}
          />

          {/* Job progress */}
          <JobProgress
            job={jobInfo ?? null}
            onCancel={() => { if (activeJobId) cancelJob(activeJobId); }}
          />

          {/* Save strategy */}
          {currentSimResult && (
            <div className="card">
              <h3 style={{ marginBottom: 8 }}>Save for comparison</h3>
              <div style={{ display: "flex", gap: 8 }}>
                <input
                  type="text"
                  className="form-input"
                  placeholder="Strategy name…"
                  value={strategyName}
                  onChange={(e) => setStrategyName(e.target.value)}
                  style={{ flex: 1 }}
                />
                <button
                  className="btn btn-secondary"
                  onClick={() => { saveStrategy(strategyName || policyConfig.intervention); setStrategyName(""); }}
                >
                  Save
                </button>
              </div>
            </div>
          )}
        </div>

        {/* Right column: results */}
        <div className={styles.resultsPanel}>
          {/* Map with timeline */}
          {geometry && (
            <div className={styles.mapWrapper}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
                <h3>Vineyard map</h3>
                <MapLegend />
              </div>
              <VineyardMap
                geometry={geometry}
                vineStates={timeline.vineStates}
                observed={observed?.vines ?? []}
              />
            </div>
          )}

          {/* Timeline controls */}
          {currentSimResult && (
            <TimelineControls
              currentYear={timeline.currentYear}
              maxYear={timeline.maxYear}
              isPlaying={timeline.isPlaying}
              speed={timeline.speed}
              currentSnapshot={timeline.currentSnapshot}
              onPlay={timeline.togglePlay}
              onStepBack={timeline.stepBack}
              onStepForward={timeline.stepForward}
              onScrub={timeline.goTo}
              onSpeedChange={timeline.setSpeed}
              onReset={timeline.reset}
            />
          )}

          {/* Charts */}
          {currentSimResult && (
            <>
              <InfectionCurve result={currentSimResult} />
              <EconomicsChart result={currentSimResult} />

              {/* Result summary */}
              <div className="card">
                <h3 style={{ marginBottom: 10 }}>Result summary</h3>
                <div className={styles.summaryGrid}>
                  <SummaryItem
                    label="Mean NPV"
                    value={`$${(currentSimResult.mean_npv / 1000).toFixed(0)}k`}
                    sub={`p5–p95: $${(currentSimResult.p5_npv / 1000).toFixed(0)}k – $${(currentSimResult.p95_npv / 1000).toFixed(0)}k`}
                  />
                  <SummaryItem
                    label="Mean ever infected"
                    value={currentSimResult.mean_ever_infected.toFixed(0)}
                    sub={`p5–p95: ${currentSimResult.p5_ever_infected.toFixed(0)} – ${currentSimResult.p95_ever_infected.toFixed(0)}`}
                  />
                  <SummaryItem
                    label="Mean vines removed"
                    value={currentSimResult.mean_total_removed.toFixed(0)}
                    sub=""
                  />
                  <SummaryItem
                    label="Runs"
                    value={currentSimResult.n_runs.toString()}
                    sub={`Model: ${currentSimResult.sim_config.mode}`}
                  />
                </div>
                <p className="text-xs text-muted mt-4">{currentSimResult.calibration_note}</p>
              </div>
            </>
          )}

          {!currentSimResult && (
            <div style={{
              display: "flex", alignItems: "center", justifyContent: "center",
              height: 300, color: "var(--color-text-muted)", flexDirection: "column", gap: 12,
            }}>
              <span style={{ fontSize: 48 }}>🌿</span>
              <p>Configure an intervention and click <strong>Run simulation</strong> to see results here.</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function SummaryItem({ label, value, sub }: { label: string; value: string; sub: string }) {
  return (
    <div>
      <div className="text-xs text-muted">{label}</div>
      <div style={{ fontSize: 20, fontWeight: 700 }}>{value}</div>
      {sub && <div className="text-xs text-muted">{sub}</div>}
    </div>
  );
}
