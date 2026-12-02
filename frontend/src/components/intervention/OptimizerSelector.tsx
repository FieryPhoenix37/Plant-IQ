import type { OptimizerType, InterventionType, CompatibilityEntry } from "../../api/types";
import styles from "./OptimizerSelector.module.css";

const OPTIMIZERS: { id: OptimizerType; label: string; tagline: string }[] = [
  { id: "manual", label: "Manual", tagline: "Set parameters yourself, no search" },
  { id: "grid_search", label: "Grid Search", tagline: "Enumerate all candidate values, pick best NPV" },
  { id: "greedy", label: "Greedy", tagline: "Select vines/zones iteratively by marginal NPV" },
  { id: "risk_ranking", label: "Risk Ranking", tagline: "Rank by transmission risk score (fast heuristic)" },
  { id: "genetic", label: "Genetic Algorithm", tagline: "Evolve parameter combinations over generations" },
  { id: "bayesian", label: "Bayesian (Optuna)", tagline: "Smart search guided by prior trial results" },
];

interface Props {
  value: OptimizerType;
  intervention: InterventionType;
  compatibility: CompatibilityEntry[];
  onChange: (v: OptimizerType) => void;
}

export function OptimizerSelector({ value, intervention, compatibility, onChange }: Props) {
  return (
    <div className={styles.container}>
      <label className="form-label">Optimization method</label>
      <div className={styles.grid}>
        {OPTIMIZERS.map((opt) => {
          const entry = compatibility.find(
            (c) => c.intervention === intervention && c.optimizer === opt.id
          );
          const isCompatible = entry?.compatible ?? false;
          const reason = entry?.reason ?? "No compatibility information available.";

          return (
            <button
              key={opt.id}
              className={`${styles.item} ${value === opt.id ? styles.active : ""} ${!isCompatible ? styles.disabled : ""}`}
              onClick={() => isCompatible && onChange(opt.id)}
              disabled={!isCompatible}
              title={!isCompatible ? `Incompatible: ${reason}` : reason}
            >
              <div className={styles.label}>{opt.label}</div>
              <div className={styles.tagline}>{opt.tagline}</div>
              {!isCompatible && (
                <div className={styles.incompatibleReason}>
                  ✗ {reason}
                </div>
              )}
              {isCompatible && entry?.optimized_variables.length ? (
                <div className={styles.optimizes}>
                  Optimizes: {entry.optimized_variables.join(", ")}
                </div>
              ) : null}
            </button>
          );
        })}
      </div>
    </div>
  );
}
