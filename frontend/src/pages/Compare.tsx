import { useAppStore } from "../store/useAppStore";
import { InfectionCurve } from "../components/charts/InfectionCurve";
import styles from "./Compare.module.css";

export function Compare() {
  const { savedStrategies, removeStrategy } = useAppStore();

  if (savedStrategies.length === 0) {
    return (
      <div>
        <h1 style={{ marginBottom: 8 }}>Compare Strategies</h1>
        <p className="text-muted text-sm" style={{ marginBottom: 24 }}>
          Run simulations in <strong>Explore &amp; Optimize</strong>, then save them here to compare
          side by side.
        </p>
        <div style={{
          display: "flex", alignItems: "center", justifyContent: "center",
          height: 300, color: "var(--color-text-muted)", flexDirection: "column", gap: 12,
          border: "2px dashed var(--color-border)", borderRadius: "var(--radius)",
        }}>
          <span style={{ fontSize: 48 }}>⚖️</span>
          <p>No saved strategies yet. Run a simulation and click <strong>Save</strong>.</p>
        </div>
      </div>
    );
  }

  const npvFmt = new Intl.NumberFormat("en-US", {
    style: "currency", currency: "USD", maximumFractionDigits: 0,
  });

  // Determine best strategy (by mean NPV)
  const sorted = [...savedStrategies].sort((a, b) => b.sim_result.mean_npv - a.sim_result.mean_npv);
  const bestNpvId = (() => {
    if (sorted.length < 2) return sorted[0]?.id ?? null;
    const diff = sorted[0].sim_result.p5_npv - sorted[1].sim_result.p95_npv;
    return diff > 0 ? sorted[0].id : null; // null = inconclusive
  })();
  const bestDiseaseId = [...savedStrategies].sort(
    (a, b) => a.sim_result.mean_ever_infected - b.sim_result.mean_ever_infected,
  )[0]?.id ?? null;

  const baseline = savedStrategies.find((s) => s.sim_result.policy_config.intervention === "P0_NO_ACTION");

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16 }}>
        <div>
          <h1 style={{ marginBottom: 4 }}>Compare Strategies</h1>
          <p className="text-sm text-muted">
            {savedStrategies.length} of 4 strategies saved. All economics are HYPOTHETICAL PLACEHOLDERS.
          </p>
        </div>
      </div>

      {/* Summary table */}
      <div className="card" style={{ marginBottom: 20, overflowX: "auto" }}>
        <table className={styles.table}>
          <thead>
            <tr>
              <th>Strategy</th>
              <th>Intervention</th>
              <th>Mean NPV</th>
              <th>ΔNPV vs baseline</th>
              <th>Mean infected</th>
              <th>Mean removed</th>
              <th>Runs</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {savedStrategies.map((s) => {
              const deltaNpv = baseline && s.id !== baseline.id
                ? s.sim_result.mean_npv - baseline.sim_result.mean_npv
                : null;
              return (
                <tr key={s.id}>
                  <td>
                    <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                      {s.id === bestNpvId && (
                        <span className="badge badge-validated" style={{ fontSize: 10 }}>💰 Best NPV</span>
                      )}
                      {s.id === bestDiseaseId && (
                        <span className="badge badge-calibrated" style={{ fontSize: 10 }}>🏥 Best disease</span>
                      )}
                      <strong>{s.name}</strong>
                    </div>
                  </td>
                  <td className="text-sm">{s.sim_result.policy_config.intervention}</td>
                  <td>
                    <div>{npvFmt.format(s.sim_result.mean_npv)}</div>
                    <div className="text-xs text-muted">
                      {npvFmt.format(s.sim_result.p5_npv)} – {npvFmt.format(s.sim_result.p95_npv)}
                    </div>
                  </td>
                  <td>
                    {deltaNpv !== null ? (
                      <span style={{ color: deltaNpv >= 0 ? "var(--color-primary)" : "var(--color-error)" }}>
                        {deltaNpv >= 0 ? "+" : ""}{npvFmt.format(deltaNpv)}
                      </span>
                    ) : (
                      <span className="text-muted">—</span>
                    )}
                  </td>
                  <td>
                    <div>{s.sim_result.mean_ever_infected.toFixed(0)}</div>
                    <div className="text-xs text-muted">
                      p5: {s.sim_result.p5_ever_infected.toFixed(0)} / p95: {s.sim_result.p95_ever_infected.toFixed(0)}
                    </div>
                  </td>
                  <td>{s.sim_result.mean_total_removed.toFixed(0)}</td>
                  <td>{s.sim_result.n_runs}</td>
                  <td>
                    <button
                      className="btn btn-secondary"
                      style={{ padding: "2px 8px", fontSize: 12 }}
                      onClick={() => removeStrategy(s.id)}
                    >
                      Remove
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>

        {bestNpvId === null && savedStrategies.length >= 2 && (
          <div className="banner banner-info mt-4" style={{ fontSize: 12 }}>
            <strong>Inconclusive:</strong> The NPV confidence intervals of the top two strategies
            overlap. More simulation runs are needed to determine a statistical winner.
          </div>
        )}
      </div>

      {/* Charts overlaid */}
      {savedStrategies.length > 0 && (
        <div className="card">
          <h3 style={{ marginBottom: 4 }}>Infection over time (all strategies)</h3>
          <p className="text-xs text-muted" style={{ marginBottom: 16 }}>
            All curves use HYPOTHETICAL parameters. Differences reflect the intervention, not
            validated GRBV biology.
          </p>
          {savedStrategies.map((s) => (
            <div key={s.id} style={{ marginBottom: 20 }}>
              <div style={{ fontSize: 13, fontWeight: 600, marginBottom: 4, color: "var(--color-text-muted)" }}>
                {s.name}
              </div>
              <InfectionCurve result={s.sim_result} title="" />
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
