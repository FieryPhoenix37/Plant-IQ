import type { YearSnapshot } from "../../api/types";
import styles from "./TimelineControls.module.css";

interface Props {
  currentYear: number;
  maxYear: number;
  isPlaying: boolean;
  speed: 1 | 2 | 4;
  currentSnapshot: YearSnapshot | null;
  onPlay: () => void;
  onStepBack: () => void;
  onStepForward: () => void;
  onScrub: (year: number) => void;
  onSpeedChange: (s: 1 | 2 | 4) => void;
  onReset: () => void;
}

export function TimelineControls({
  currentYear, maxYear, isPlaying, speed, currentSnapshot,
  onPlay, onStepBack, onStepForward, onScrub, onSpeedChange, onReset,
}: Props) {
  const snap = currentSnapshot;

  return (
    <div className={`card ${styles.container}`}>
      <div className={styles.header}>
        <span className={styles.yearLabel}>Year {currentYear}</span>
        {snap && (
          <span className={styles.summary}>
            {snap.n_infectious_sym + snap.n_infectious_pre + snap.n_infectious_asym} infectious ·{" "}
            {snap.n_symptomatic_known} detected ·{" "}
            {snap.actions.length} actions
          </span>
        )}
      </div>

      {/* Scrubber */}
      <input
        type="range"
        className={styles.scrubber}
        min={0}
        max={maxYear}
        value={currentYear}
        onChange={(e) => onScrub(parseInt(e.target.value))}
      />

      <div className={styles.controls}>
        <button className={styles.iconBtn} onClick={onReset} title="Reset to year 0">⏮</button>
        <button className={styles.iconBtn} onClick={onStepBack} disabled={currentYear === 0} title="Previous year">◀</button>
        <button className={`${styles.iconBtn} ${styles.playBtn}`} onClick={onPlay} title={isPlaying ? "Pause" : "Play"}>
          {isPlaying ? "⏸" : "▶"}
        </button>
        <button className={styles.iconBtn} onClick={onStepForward} disabled={currentYear >= maxYear} title="Next year">▶</button>

        <div className={styles.speedGroup}>
          <span className="text-xs text-muted">Speed:</span>
          {([1, 2, 4] as const).map((s) => (
            <button
              key={s}
              className={`${styles.speedBtn} ${speed === s ? styles.speedActive : ""}`}
              onClick={() => onSpeedChange(s)}
            >
              {s}×
            </button>
          ))}
        </div>
      </div>

      {/* Year event summary */}
      {snap && (
        <div className={styles.snapDetails}>
          <div className={styles.statGrid}>
            <Stat label="Susceptible" value={snap.n_susceptible} color="#4caf50" />
            <Stat label="Ever infected" value={snap.n_ever_infected} color="#e53935" />
            <Stat label="Removed" value={snap.n_removed} color="#795548" />
            <Stat label="Replanted" value={snap.n_replanted} color="#2196f3" />
          </div>

          <div className={styles.econRow}>
            <EconStat label="Revenue" value={snap.revenue} />
            <EconStat label="Removal cost" value={snap.removal_cost} />
            <EconStat label="Net cash flow" value={snap.net_cash_flow} highlight />
          </div>

          {snap.actions.length > 0 && (
            <div className={styles.actions}>
              <div className="text-xs text-muted mb-2">
                Actions this year ({snap.actions.length}):
              </div>
              <div className={styles.actionList}>
                {snap.actions.slice(0, 5).map((a, i) => (
                  <div key={i} className={styles.actionItem}>
                    <span className={`${styles.actionType} ${styles[a.action]}`}>{a.action.toUpperCase()}</span>
                    <span className="font-mono text-xs">vine #{a.vine_id}</span>
                    <span className="text-xs text-muted">{a.reason}</span>
                  </div>
                ))}
                {snap.actions.length > 5 && (
                  <div className="text-xs text-muted">…and {snap.actions.length - 5} more</div>
                )}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function Stat({ label, value, color }: { label: string; value: number; color: string }) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 2 }}>
      <span style={{ fontSize: 11, color: "var(--color-text-muted)" }}>{label}</span>
      <span style={{ fontSize: 18, fontWeight: 600, color }}>{value.toLocaleString()}</span>
    </div>
  );
}

function EconStat({ label, value, highlight }: { label: string; value: number; highlight?: boolean }) {
  const fmt = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 2 }}>
      <span style={{ fontSize: 11, color: "var(--color-text-muted)" }}>{label}</span>
      <span style={{
        fontSize: 13,
        fontWeight: highlight ? 600 : 400,
        color: value >= 0 ? "var(--color-primary)" : "var(--color-error)",
      }}>
        {fmt.format(value)}
      </span>
    </div>
  );
}
