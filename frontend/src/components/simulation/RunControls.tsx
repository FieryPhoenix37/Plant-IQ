import { useState } from "react";
import type { SimConfig } from "../../api/types";
import styles from "./RunControls.module.css";

interface Props {
  simConfig: SimConfig;
  onSimConfigChange: (c: Partial<SimConfig>) => void;
  onRun: () => void;
  onCancel?: () => void;
  isRunning: boolean;
  disabled?: boolean;
}

export function RunControls({
  simConfig, onSimConfigChange, onRun, onCancel, isRunning, disabled,
}: Props) {
  const [showAdvanced, setShowAdvanced] = useState(false);

  return (
    <div className={`card ${styles.container}`}>
      <h3 className={styles.title}>Simulation settings</h3>

      <div className={styles.row}>
        <div className="form-group">
          <label className="form-label">Number of runs</label>
          <input
            type="number"
            className="form-input"
            value={simConfig.n_runs}
            min={1}
            max={500}
            step={10}
            onChange={(e) => onSimConfigChange({ n_runs: parseInt(e.target.value) || 1 })}
            style={{ width: 90 }}
          />
          <span className="form-hint">More runs = narrower uncertainty bands (slower)</span>
        </div>

        <div className="form-group">
          <label className="form-label">Time horizon (years)</label>
          <input
            type="number"
            className="form-input"
            value={simConfig.horizon_years}
            min={5}
            max={50}
            step={5}
            onChange={(e) => onSimConfigChange({ horizon_years: parseInt(e.target.value) || 20 })}
            style={{ width: 90 }}
          />
        </div>
      </div>

      <button
        className={styles.advancedToggle}
        onClick={() => setShowAdvanced((v) => !v)}
      >
        {showAdvanced ? "▾ Hide" : "▸ Show"} advanced disease parameters
      </button>

      {showAdvanced && (
        <div className={styles.advanced}>
          <div className="banner banner-warning mb-4" style={{ fontSize: 12 }}>
            ⚠️ All parameters below are HYPOTHETICAL PLACEHOLDERS. They are not calibrated
            to real GRBV data. Changes will affect simulation outcomes but do not reflect
            empirically validated values.
          </div>

          <div className={styles.row}>
            <div className="form-group">
              <label className="form-label">β — transmission rate (/yr)</label>
              <input type="number" className="form-input" value={simConfig.beta}
                min={0} max={2} step={0.05}
                onChange={(e) => onSimConfigChange({ beta: parseFloat(e.target.value) || 0 })}
                style={{ width: 90 }} />
              <span className="form-hint">HYPOTHETICAL</span>
            </div>
            <div className="form-group">
              <label className="form-label">α — kernel scale (m)</label>
              <input type="number" className="form-input" value={simConfig.alpha}
                min={0.1} max={20} step={0.5}
                onChange={(e) => onSimConfigChange({ alpha: parseFloat(e.target.value) || 1 })}
                style={{ width: 90 }} />
              <span className="form-hint">HYPOTHETICAL</span>
            </div>
            <div className="form-group">
              <label className="form-label">μ — background influx (/yr)</label>
              <input type="number" className="form-input" value={simConfig.mu}
                min={0} max={0.1} step={0.001}
                onChange={(e) => onSimConfigChange({ mu: parseFloat(e.target.value) || 0 })}
                style={{ width: 90 }} />
              <span className="form-hint">HYPOTHETICAL</span>
            </div>
          </div>
          <div className={styles.row}>
            <div className="form-group">
              <label className="form-label">Mean latency (years)</label>
              <input type="number" className="form-input" value={simConfig.latency_years_mean}
                min={0.5} max={8} step={0.5}
                onChange={(e) => onSimConfigChange({ latency_years_mean: parseFloat(e.target.value) || 2 })}
                style={{ width: 90 }} />
              <span className="form-hint">Literature range 1–4 yr</span>
            </div>
            <div className="form-group">
              <label className="form-label">Visual detection prob.</label>
              <input type="number" className="form-input" value={simConfig.p_detect_visual}
                min={0} max={1} step={0.05}
                onChange={(e) => onSimConfigChange({ p_detect_visual: parseFloat(e.target.value) || 0.8 })}
                style={{ width: 90 }} />
              <span className="form-hint">HYPOTHETICAL</span>
            </div>
          </div>
        </div>
      )}

      <div className={styles.actions}>
        {isRunning ? (
          <button className="btn btn-danger" onClick={onCancel}>
            ⏹ Cancel
          </button>
        ) : (
          <button
            className="btn btn-primary"
            onClick={onRun}
            disabled={disabled}
          >
            ▶ Run simulation
          </button>
        )}
      </div>
    </div>
  );
}
