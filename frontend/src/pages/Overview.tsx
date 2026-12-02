import { useState } from "react";
import { VineyardMap } from "../components/vineyard/VineyardMap";
import { MapLegend } from "../components/vineyard/MapLegend";
import { useVineyard, useObserved } from "../hooks/useVineyard";
import styles from "./Overview.module.css";

export function Overview() {
  const { data: geometry, isLoading: gLoading } = useVineyard();
  const { data: observed, isLoading: oLoading } = useObserved();
  const [selectedVineId, setSelectedVineId] = useState<number | null>(null);
  const [showObserved, setShowObserved] = useState(true);

  const selectedVine = selectedVineId !== null
    ? geometry?.vines[selectedVineId]
    : null;

  const observedVine = selectedVineId !== null
    ? observed?.vines.find((v) => v.vine_id === selectedVineId)
    : null;

  if (gLoading || oLoading) {
    return (
      <div style={{ padding: 40, textAlign: "center", color: "var(--color-text-muted)" }}>
        Loading vineyard geometry ({7729} vines)…
      </div>
    );
  }

  if (!geometry) return null;

  return (
    <div className={styles.container}>
      <div className={styles.header}>
        <div>
          <h1>{geometry.name}</h1>
          <p className="text-muted text-sm" style={{ marginTop: 4 }}>
            {geometry.n_vines.toLocaleString()} vines · {geometry.n_rows} rows ·{" "}
            {geometry.area_ha.toFixed(2)} ha · {geometry.within_row_m} m within-row ·{" "}
            {geometry.between_row_m} m between rows
          </p>
          <p className="text-xs text-muted" style={{ marginTop: 2 }}>
            Source: {geometry.source}
          </p>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <label style={{ fontSize: 13, display: "flex", alignItems: "center", gap: 6 }}>
            <input
              type="checkbox"
              checked={showObserved}
              onChange={(e) => setShowObserved(e.target.checked)}
            />
            Show 2014–2016 disease map
          </label>
        </div>
      </div>

      <div className={styles.body}>
        {/* Map */}
        <div className={styles.mapWrapper}>
          <VineyardMap
            geometry={geometry}
            vineStates={null}
            observed={observed?.vines ?? []}
            onVineClick={setSelectedVineId}
            selectedVineId={selectedVineId}
          />
        </div>

        {/* Right panel */}
        <div className={styles.sidePanel}>
          <div className="card">
            <h3 style={{ marginBottom: 10 }}>Legend</h3>
            <MapLegend showObserved={showObserved} />
          </div>

          <div className="card mt-4">
            <h3 style={{ marginBottom: 10 }}>Block statistics</h3>
            <table style={{ width: "100%", fontSize: 13 }}>
              <tbody>
                <StatRow label="Total vines" value={geometry.n_vines.toLocaleString()} />
                <StatRow label="Rows" value={geometry.n_rows.toString()} />
                <StatRow label="Shortest row" value="114 vines" />
                <StatRow label="Longest row" value="195 vines" />
                <StatRow label="Area" value={`${geometry.area_ha.toFixed(2)} ha`} />
                <StatRow label="Variety" value="Cabernet franc" />
                <StatRow label="Planted" value="2008" />
              </tbody>
            </table>
          </div>

          {observed && (
            <div className="card mt-4">
              <h3 style={{ marginBottom: 10 }}>Observed disease (CDFA)</h3>
              <table style={{ width: "100%", fontSize: 13 }}>
                <tbody>
                  <StatRow
                    label="2014"
                    value={observed.vines.filter((v) => v.first_year === 2014).length.toString()}
                  />
                  <StatRow
                    label="2015 (new)"
                    value={observed.vines.filter((v) => v.first_year === 2015).length.toString()}
                  />
                  <StatRow
                    label="2016 (new)"
                    value={observed.vines.filter((v) => v.first_year === 2016).length.toString()}
                  />
                  <StatRow
                    label="Total observed"
                    value={observed.vines.length.toString()}
                  />
                </tbody>
              </table>
              <p className="text-xs text-muted mt-2">
                These are SYMPTOMATIC vines mapped in the field. The simulation tracks true
                infections, which differ from observed disease.
              </p>
            </div>
          )}

          {selectedVine && (
            <div className="card mt-4">
              <h3 style={{ marginBottom: 10 }}>Selected vine #{selectedVineId}</h3>
              <table style={{ width: "100%", fontSize: 13 }}>
                <tbody>
                  <StatRow label="Row" value={selectedVine.row.toString()} />
                  <StatRow label="Position" value={selectedVine.pos.toString()} />
                  <StatRow label="x (along row)" value={`${selectedVine.x_m.toFixed(1)} m`} />
                  <StatRow label="y (across rows)" value={`${selectedVine.y_m.toFixed(1)} m`} />
                  {observedVine ? (
                    <StatRow label="First observed" value={observedVine.first_year.toString()} />
                  ) : (
                    <StatRow label="Observed disease" value="Not mapped" />
                  )}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>

      <div className="banner banner-warning mt-4">
        <span>⚠️</span>
        <span>
          <strong>Science note:</strong> The 2014–2016 CDFA maps show SYMPTOMATIC/DISEASED vines
          (observed). The simulator tracks TRUE INFECTIONS (unobservable). These are different — a
          vine may be infected years before showing symptoms. The current model is NOT calibrated
          to reproduce the observed eastern hotspot concentration.
        </span>
      </div>
    </div>
  );
}

function StatRow({ label, value }: { label: string; value: string }) {
  return (
    <tr>
      <td style={{ color: "var(--color-text-muted)", paddingBottom: 4, paddingRight: 12 }}>{label}</td>
      <td style={{ fontWeight: 500, paddingBottom: 4 }}>{value}</td>
    </tr>
  );
}
