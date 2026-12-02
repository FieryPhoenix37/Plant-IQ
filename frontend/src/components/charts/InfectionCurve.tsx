import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip,
  Legend, ReferenceLine, ResponsiveContainer, Area, AreaChart,
} from "recharts";
import type { SimResult } from "../../api/types";

interface Props {
  result: SimResult;
  title?: string;
}

export function InfectionCurve({ result, title = "Disease progression" }: Props) {
  const data = result.timeline.map((snap) => ({
    year: snap.year,
    "Ever infected (mean)": snap.n_ever_infected,
    "Symptomatic known": snap.n_symptomatic_known,
    "Removed": snap.n_removed,
  }));

  return (
    <div className="card" style={{ marginBottom: 16 }}>
      <h3 style={{ marginBottom: 4 }}>{title}</h3>
      <p className="text-xs text-muted" style={{ marginBottom: 12 }}>
        Mean across {result.n_runs} runs. Uncertainty bands from p5–p95 shown where available.
        Results are from a simulation with HYPOTHETICAL parameters.
      </p>
      <ResponsiveContainer width="100%" height={260}>
        <LineChart data={data} margin={{ top: 5, right: 20, bottom: 5, left: 20 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#f0f0ec" />
          <XAxis dataKey="year" label={{ value: "Year", position: "insideBottom", offset: -2 }} />
          <YAxis label={{ value: "Vine count", angle: -90, position: "insideLeft" }} />
          <Tooltip formatter={(v) => (typeof v === "number" ? v.toLocaleString() : String(v))} />
          <Legend />
          <Line
            type="monotone"
            dataKey="Ever infected (mean)"
            stroke="#e53935"
            strokeWidth={2}
            dot={false}
          />
          <Line
            type="monotone"
            dataKey="Symptomatic known"
            stroke="#9c27b0"
            strokeWidth={1.5}
            dot={false}
            strokeDasharray="4 2"
          />
          <Line
            type="monotone"
            dataKey="Removed"
            stroke="#795548"
            strokeWidth={1.5}
            dot={false}
            strokeDasharray="2 4"
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

interface EconProps {
  result: SimResult;
}

export function EconomicsChart({ result }: EconProps) {
  const data = result.timeline.map((snap) => ({
    year: snap.year,
    "Net cash flow": snap.net_cash_flow,
    "Revenue": snap.revenue,
    "Total costs": snap.operating_cost + snap.removal_cost + snap.replant_cost + snap.testing_cost,
  }));

  const npvFmt = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });

  return (
    <div className="card" style={{ marginBottom: 16 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", marginBottom: 4 }}>
        <h3>Economics</h3>
        <span className="text-sm">
          NPV: {npvFmt.format(result.mean_npv)}{" "}
          <span className="text-muted text-xs">(p5–p95: {npvFmt.format(result.p5_npv)} – {npvFmt.format(result.p95_npv)})</span>
        </span>
      </div>
      <p className="text-xs text-muted" style={{ marginBottom: 12 }}>
        HYPOTHETICAL economics — not validated. All values in nominal dollars.
      </p>
      <ResponsiveContainer width="100%" height={220}>
        <AreaChart data={data} margin={{ top: 5, right: 20, bottom: 5, left: 20 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#f0f0ec" />
          <XAxis dataKey="year" />
          <YAxis tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} />
          <Tooltip formatter={(v) => (typeof v === "number" ? npvFmt.format(v) : String(v))} />
          <Legend />
          <ReferenceLine y={0} stroke="#999" strokeDasharray="3 3" />
          <Area type="monotone" dataKey="Revenue" stroke="#4caf50" fill="#e8f5e9" strokeWidth={2} />
          <Area type="monotone" dataKey="Total costs" stroke="#e53935" fill="#ffebee" strokeWidth={1.5} />
          <Line type="monotone" dataKey="Net cash flow" stroke="#2196f3" strokeWidth={2} dot={false} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
