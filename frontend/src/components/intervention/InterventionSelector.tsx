import type { InterventionType } from "../../api/types";
import styles from "./InterventionSelector.module.css";

const INTERVENTIONS: { id: InterventionType; label: string; tagline: string }[] = [
  { id: "P0_NO_ACTION", label: "P0 — No Action", tagline: "Baseline: do nothing, let disease spread" },
  { id: "P1_INDIVIDUAL", label: "P1 — Individual Roguing", tagline: "Remove detected symptomatic vines" },
  { id: "P2_NEIGHBOR", label: "P2 — Neighbor Roguing", tagline: "Remove all vines within radius r of detections" },
  { id: "P3_ROW", label: "P3 — Row Roguing", tagline: "Remove k vines each side along the row" },
  { id: "P4_ZONAL_CUSTOM", label: "P4i — Zonal (Custom)", tagline: "Remove all vines in zones exceeding a threshold" },
  { id: "P4_ZONAL_FLASCO", label: "P4ii — Zonal (Flasco Fig.5)", tagline: "Directional preset patterns from Flasco 2025 ⏳" },
  { id: "P5_TARGETED_TEST", label: "P5 — Targeted Testing", tagline: "PCR-test nearby vines, remove confirmed positives" },
  { id: "P6_REPLANT_ONLY", label: "P6 — Replanting Schedule", tagline: "Supporting action: control replanting timing" },
];

interface Props {
  value: InterventionType;
  onChange: (v: InterventionType) => void;
}

export function InterventionSelector({ value, onChange }: Props) {
  return (
    <div className={styles.container}>
      <label className="form-label">Intervention strategy</label>
      <div className={styles.grid}>
        {INTERVENTIONS.map((item) => (
          <button
            key={item.id}
            className={`${styles.item} ${value === item.id ? styles.active : ""}`}
            onClick={() => onChange(item.id)}
          >
            <div className={styles.label}>{item.label}</div>
            <div className={styles.tagline}>{item.tagline}</div>
          </button>
        ))}
      </div>
    </div>
  );
}
