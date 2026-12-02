import "katex/dist/katex.min.css";
import { BlockMath, InlineMath } from "react-katex";
import type { InterventionMeta, CalibrationFlag } from "../../api/types";
import styles from "./FormulaCard.module.css";

const CALIBRATION_LABELS: Record<CalibrationFlag, { label: string; className: string }> = {
  validated: { label: "✓ Validated", className: "badge-validated" },
  calibrated: { label: "~ Calibrated", className: "badge-calibrated" },
  hypothetical: { label: "⚠ Hypothetical", className: "badge-hypothetical" },
  pending: { label: "⏳ Pending Verification", className: "badge-pending" },
};

interface Props {
  meta: InterventionMeta;
  currentValues?: Record<string, string | number>;
}

export function FormulaCard({ meta, currentValues }: Props) {
  const cal = CALIBRATION_LABELS[meta.calibration_flag];

  return (
    <div className={`card ${styles.card}`}>
      <div className={styles.header}>
        <h3>{meta.title}</h3>
        <span className={`badge ${cal.className}`}>{cal.label}</span>
      </div>

      {/* Plain English explanation — first so beginners aren't lost */}
      <p className={styles.plainEnglish}>{meta.plain_english}</p>

      {/* The formula */}
      <div className={styles.formulaBox}>
        <BlockMath math={meta.latex} />
      </div>

      {/* Symbol table */}
      <div className={styles.symbolSection}>
        <div className={styles.sectionTitle}>Symbol glossary</div>
        <table className={styles.symbolTable}>
          <thead>
            <tr>
              <th>Symbol</th>
              <th>Meaning</th>
              <th>Value</th>
              <th>Unit</th>
              <th>Source</th>
            </tr>
          </thead>
          <tbody>
            {meta.symbol_table.map((s) => (
              <tr key={s.symbol}>
                <td className="font-mono">
                  <InlineMath math={s.latex} />
                </td>
                <td>{s.meaning}</td>
                <td className="font-mono">
                  {currentValues?.[s.symbol] ?? s.value ?? "—"}
                </td>
                <td className="text-muted">{s.unit ?? "—"}</td>
                <td className="text-muted text-xs">{s.source ?? "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Worked example using real vine data */}
      {meta.worked_example && (
        <div className={`banner banner-info ${styles.example}`}>
          <div className={styles.sectionTitle}>Worked example (from real vineyard geometry)</div>
          <p className="font-mono text-xs mt-2">{meta.worked_example.explanation}</p>
          <div className={styles.exampleDetails}>
            <span>Vine {meta.worked_example.vineId}</span>
            <span>→ Nearest detected: vine {meta.worked_example.nearestDetected}</span>
            <span>→ Distance: {meta.worked_example.distance.toFixed(2)} m</span>
            <span>→ Radius r = {meta.worked_example.radius} m</span>
            <span className={meta.worked_example.eligible ? styles.eligible : styles.ineligible}>
              → {meta.worked_example.eligible ? "Eligible for removal ✓" : "Not eligible ✗"}
            </span>
          </div>
        </div>
      )}

      {/* Why it helps and trade-offs */}
      <div className={styles.tradeoff}>
        <div>
          <div className={styles.sectionTitle}>Why it may help</div>
          <p className="text-sm">{meta.why_it_helps}</p>
        </div>
        <div>
          <div className={styles.sectionTitle}>Trade-off</div>
          <p className="text-sm">{meta.trade_off}</p>
        </div>
        <div>
          <div className={styles.sectionTitle}>Source</div>
          <p className="text-xs text-muted">{meta.source_note}</p>
        </div>
      </div>
    </div>
  );
}
