import "katex/dist/katex.min.css";
import { BlockMath, InlineMath } from "react-katex";
import styles from "./Methods.module.css";

export function Methods() {
  return (
    <div className={styles.container}>
      <h1 style={{ marginBottom: 4 }}>Methods &amp; Assumptions</h1>
      <p className="text-muted text-sm" style={{ marginBottom: 24 }}>
        A plain-language guide to what this tool does, how it works, and what you should NOT conclude
        from its outputs.
      </p>

      {/* Big calibration warning */}
      <div className="banner banner-error" style={{ marginBottom: 24, fontSize: 14, alignItems: "flex-start" }}>
        <div>
          <strong>⚠️ Critical disclaimer</strong><br />
          This is a <strong>research prototype</strong>. All biological parameters (transmission rate,
          latency, kernel shape) and all economic parameters (vine yield, prices, costs) are{" "}
          <strong>HYPOTHETICAL PLACEHOLDERS</strong>. They are not calibrated to real GRBV data.
          Simulation outputs are illustrative only. Do <strong>not</strong> use these results for
          real vineyard management decisions, investment analyses, or scientific conclusions.
        </div>
      </div>

      <section className={styles.section}>
        <h2>1. What is Grapevine Red Blotch Virus (GRBV)?</h2>
        <p>
          GRBV is a DNA virus that causes grapevine red blotch disease. Infected vines develop red
          leaf blotches (in red varieties) and can suffer yield and quality losses. The virus is
          spread by a leafhopper vector (<em>Spissistilus festinus</em>). There is no cure — the
          main management option is removing (roguing) infected vines. The disease was first
          confirmed in California in 2012 and is now widespread in US wine grape regions.
        </p>
        <p className="text-sm text-muted mt-2">
          Source: Flasco et al. 2025, npj Viruses 3:29 (DOI 10.1038/s44298-025-00111-2).
        </p>
      </section>

      <section className={styles.section}>
        <h2>2. The simulation model</h2>
        <p>
          The simulator tracks each vine through a chain of disease states: Susceptible →
          Latent/Exposed → Infectious (pre-symptom) → Infectious (symptomatic or asymptomatic) →
          Removed. Time advances in annual steps. At each step, susceptible vines can become
          infected based on how many infectious vines are nearby and how strong their transmission
          signal is.
        </p>

        <h3 style={{ marginTop: 16, marginBottom: 8 }}>Disease states</h3>
        <table className={styles.stateTable}>
          <tbody>
            <StateRow code="S" color="#4caf50" label="Susceptible" desc="Planted, never infected — can become latent" />
            <StateRow code="E" color="#ff9800" label="Latent" desc="Infected but not yet infectious or detectable" />
            <StateRow code="I_PRE" color="#e53935" label="Infectious (pre-symptom)" desc="Infectious, PCR-detectable, no visible symptoms" />
            <StateRow code="I_SYM" color="#9c27b0" label="Symptomatic" desc="Infectious with visible symptoms — detectable by field survey" />
            <StateRow code="I_ASYM" color="#e91e63" label="Asymptomatic infectious" desc="Infectious but never develops visible symptoms (hypothetical)" />
            <StateRow code="R" color="#795548" label="Removed/Empty" desc="Vine removed — no production, no transmission" />
            <StateRow code="REPL" color="#2196f3" label="Replanted" desc="New vine planted, susceptible, age 0" />
          </tbody>
        </table>

        <h3 style={{ marginTop: 16, marginBottom: 8 }}>The infection hazard equation (GRBV proposed model)</h3>
        <p className="text-sm text-muted" style={{ marginBottom: 8 }}>
          This is a <strong>proposed candidate model</strong> for GRBV, not an established formula
          from the literature. It describes how fast susceptible vine i becomes infected:
        </p>
        <div className={styles.formulaBox}>
          <BlockMath math="\lambda_i(t) = \alpha_i \left[ \mu_i(t) + \sum_{j \in \text{infectious}} \beta_j(t) \cdot K(d_{ij}) \right]" />
        </div>
        <table className={styles.symbolTable}>
          <tbody>
            <SymbolRow sym="\lambda_i" desc="Infection hazard rate for vine i (probability of infection per year)" src="model" />
            <SymbolRow sym="\alpha_i" desc="Vine susceptibility (1 = uniform; heterogeneity not yet modeled)" src="HYPOTHETICAL" />
            <SymbolRow sym="\mu_i" desc="Background influx hazard from outside the block (new introductions)" src="HYPOTHETICAL" />
            <SymbolRow sym="\beta_j" desc="Transmission rate of infectious vine j (how effectively it spreads)" src="HYPOTHETICAL" />
            <SymbolRow sym="d_{ij}" desc="Physical distance between vines i and j (metres, from real geometry)" src="layout.py" />
            <SymbolRow sym="K(d)" desc="Spatial kernel: how transmission decays with distance (exponential or power-law)" src="grid.py" />
          </tbody>
        </table>

        <p className="text-sm" style={{ marginTop: 10 }}>
          Infection probability in a time step <InlineMath math="\Delta t" /> is{" "}
          <InlineMath math="p = 1 - e^{-\lambda_i \Delta t}" />.
          With a one-year step and hazard 0.1, that's about 9.5% chance of infection.
        </p>

        <h3 style={{ marginTop: 16, marginBottom: 8 }}>Legacy model (students-in-rows, labeled)</h3>
        <p className="text-sm text-muted">
          An earlier experiment imports the COVID school transmission formula directly into the
          vineyard layout. It is preserved as a labeled legacy mode and should NOT be interpreted
          as a GRBV model. Its "days" do not map to GRBV years.
        </p>
      </section>

      <section className={styles.section}>
        <h2>3. What is Net Present Value (NPV)?</h2>
        <p>
          NPV sums up all future cash flows (revenue minus costs) discounted back to today's value.
          A dollar earned ten years from now is worth less than a dollar today because it could have
          been invested. We use a 4% discount rate (a common assumption).
        </p>
        <div className={styles.formulaBox}>
          <BlockMath math="\text{NPV}(\pi) = \sum_{t=0}^{T} \frac{\text{Revenue}_t(\pi) - \text{Costs}_t(\pi)}{(1+r)^t}" />
        </div>
        <p className="text-sm text-muted mt-2">
          We maximize <strong>E[NPV]</strong> — expected NPV across many stochastic simulation runs.
          A strategy that removes more infections is not automatically better if its removal costs
          exceed the yield it saves.
        </p>
      </section>

      <section className={styles.section}>
        <h2>4. Interventions</h2>
        <div className={styles.interventionGrid}>
          <IntRow code="P0" title="No Action" formula="M_t = \emptyset" desc="Baseline: nothing removed." />
          <IntRow code="P1" title="Individual Roguing" formula="M_t = D_t" desc="Remove every detected symptomatic vine." />
          <IntRow code="P2" title="Neighbor Roguing" formula="M_t = \{i \in V_t : \min_{j \in D_t} d(i,j) \leq r\}" desc="Remove all vines within radius r of detections." />
          <IntRow code="P3" title="Row Roguing" formula="M_t = \{i : \text{same row as } j \in D_t,\, |p_i - p_j| \leq k\}" desc="Remove k vines each side along the row." />
          <IntRow code="P4i" title="Zonal (Custom)" formula="\text{prevalence}(z,t) \geq \theta \Rightarrow \text{remove zone } z" desc="Remove all vines in zones where detected prevalence ≥ threshold θ." />
          <IntRow code="P4ii" title="Zonal (Flasco)" formula="\text{pending verification}" desc="Flasco 2025 Fig. 5 directional presets — not yet verified." />
          <IntRow code="P5" title="Targeted Testing" formula="T_t = \{i : \min_{j \in D_t} d(i,j) \leq r_\text{test}\}" desc="PCR-test vines near detections; remove confirmed positives." />
          <IntRow code="P6" title="Replanting" formula="\text{Removed} \to \text{Replanted after delay } n" desc="Supporting action: controls timing of replanting removed positions." />
        </div>
      </section>

      <section className={styles.section}>
        <h2>5. Optimization methods</h2>
        <div className={styles.optGrid}>
          <OptRow title="Manual" desc="You set all parameters. No automatic search." />
          <OptRow title="Grid Search" desc="Tries every value in a predefined list (e.g. r = 1, 2, 3, … 10 m). Picks the value with the highest mean NPV across simulation runs. NOT a global optimum beyond the tested grid." />
          <OptRow title="Greedy" desc="Iteratively adds the vine or zone that gives the highest additional NPV, stopping when budget is used or no positive gain remains. Each step recomputes marginal value." />
          <OptRow title="Risk Ranking" desc="Scores each vine by how much transmission risk it poses (infectious neighbours × kernel weight), then prioritizes high-risk vines. Fast heuristic — NOT an NPV optimum." />
          <OptRow title="Genetic Algorithm" desc="Maintains a population of parameter combinations, selects the best, and applies mutation + crossover to evolve better solutions over generations." />
          <OptRow title="Bayesian (Optuna)" desc="Uses prior simulation results to decide which parameter values to try next (TPE algorithm). More efficient than random search for small-dimensional spaces." />
        </div>
      </section>

      <section className={styles.section}>
        <h2>6. Data provenance</h2>
        <table className={styles.provenanceTable}>
          <tbody>
            <ProvRow item="Vineyard geometry" src="Flasco et al. 2025, npj Viruses 3:29 (row lengths from CDFA Fuchs 2018 Fig. 1a)" />
            <ProvRow item="2014–2016 disease map" src="CDFA / Fuchs Red Blotch Report, 25 March 2018" />
            <ProvRow item="Transmission parameters" src="HYPOTHETICAL PLACEHOLDER — not from published data" />
            <ProvRow item="Economic parameters" src="HYPOTHETICAL PLACEHOLDER — loosely inspired by Ricketts et al. 2017 and Atallah et al. 2015 ranges" />
            <ProvRow item="Legacy school model" src="McGee et al. 2021, PNAS 118(39):e2108909118" />
          </tbody>
        </table>
      </section>

      <section className={styles.section}>
        <h2>7. What this model cannot tell you</h2>
        <ul className={styles.list}>
          <li>It cannot predict real GRBV spread — parameters are not calibrated to field data.</li>
          <li>It cannot compare strategies fairly if they use different seeds (use the same seed set).</li>
          <li>It cannot prove one strategy is globally optimal — only that it was best among the tested candidates.</li>
          <li>NPV results are not investment advice. All costs and prices are made-up defaults.</li>
          <li>The model does not reproduce the observed eastern hotspot concentration from 2014–2016 data.</li>
        </ul>
      </section>
    </div>
  );
}

function StateRow({ code, color, label, desc }: { code: string; color: string; label: string; desc: string }) {
  return (
    <tr>
      <td style={{ paddingBottom: 6, paddingRight: 10 }}>
        <span style={{ display: "inline-block", width: 10, height: 10, borderRadius: "50%", background: color, marginRight: 6 }} />
        <code>{code}</code>
      </td>
      <td style={{ paddingBottom: 6, paddingRight: 10, fontWeight: 500 }}>{label}</td>
      <td style={{ paddingBottom: 6, fontSize: 13, color: "var(--color-text-muted)" }}>{desc}</td>
    </tr>
  );
}

function SymbolRow({ sym, desc, src }: { sym: string; desc: string; src: string }) {
  return (
    <tr>
      <td style={{ paddingBottom: 5, paddingRight: 12, whiteSpace: "nowrap" }}>
        <InlineMath math={sym} />
      </td>
      <td style={{ paddingBottom: 5, fontSize: 13, paddingRight: 12 }}>{desc}</td>
      <td style={{ paddingBottom: 5, fontSize: 11, color: "var(--color-text-muted)" }}>{src}</td>
    </tr>
  );
}

function IntRow({ code, title, formula, desc }: { code: string; title: string; formula: string; desc: string }) {
  return (
    <div className={styles.intCard}>
      <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 6 }}>
        <span className="badge badge-hypothetical">{code}</span>
        <strong style={{ fontSize: 13 }}>{title}</strong>
      </div>
      <div style={{ overflow: "auto", marginBottom: 6 }}>
        <InlineMath math={formula} />
      </div>
      <p style={{ fontSize: 12, color: "var(--color-text-muted)" }}>{desc}</p>
    </div>
  );
}

function OptRow({ title, desc }: { title: string; desc: string }) {
  return (
    <div className={styles.optCard}>
      <strong style={{ fontSize: 13 }}>{title}</strong>
      <p style={{ fontSize: 12, color: "var(--color-text-muted)", marginTop: 4 }}>{desc}</p>
    </div>
  );
}

function ProvRow({ item, src }: { item: string; src: string }) {
  return (
    <tr>
      <td style={{ paddingBottom: 6, paddingRight: 16, fontWeight: 500, fontSize: 13 }}>{item}</td>
      <td style={{ paddingBottom: 6, fontSize: 12, color: "var(--color-text-muted)" }}>{src}</td>
    </tr>
  );
}
