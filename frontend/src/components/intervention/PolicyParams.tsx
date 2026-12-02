import type { PolicyConfig } from "../../api/types";

interface Props {
  config: PolicyConfig;
  onChange: (c: Partial<PolicyConfig>) => void;
}

function NumberField({
  label, hint, value, min, max, step, onChange,
}: {
  label: string; hint?: string; value: number; min?: number; max?: number; step?: number;
  onChange: (v: number) => void;
}) {
  return (
    <div className="form-group">
      <label className="form-label">{label}</label>
      <input
        type="number"
        className="form-input"
        value={value}
        min={min}
        max={max}
        step={step ?? 0.1}
        onChange={(e) => onChange(parseFloat(e.target.value) || 0)}
        style={{ width: "120px" }}
      />
      {hint && <span className="form-hint">{hint}</span>}
    </div>
  );
}

function CheckField({
  label, hint, value, onChange,
}: { label: string; hint?: string; value: boolean; onChange: (v: boolean) => void }) {
  return (
    <div className="form-group" style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
      <input
        type="checkbox"
        checked={value}
        onChange={(e) => onChange(e.target.checked)}
        id={`chk-${label}`}
      />
      <label className="form-label" htmlFor={`chk-${label}`}>{label}</label>
      {hint && <span className="form-hint">{hint}</span>}
    </div>
  );
}

export function PolicyParams({ config, onChange }: Props) {
  const { intervention } = config;

  const sharedReplant = (
    <>
      <CheckField
        label="Replant removed positions"
        hint="Replanted vines restart as susceptible (age 0)"
        value={config.replant}
        onChange={(v) => onChange({ replant: v })}
      />
      {config.replant && (
        <NumberField
          label="Replant delay (years)"
          hint="Years to wait before replanting after removal"
          value={config.replant_delay_years}
          min={0}
          max={10}
          step={1}
          onChange={(v) => onChange({ replant_delay_years: Math.round(v) })}
        />
      )}
    </>
  );

  const sharedDetection = (
    <div className="form-group">
      <label className="form-label">Detection source</label>
      <select
        className="form-input"
        value={config.detection_source}
        onChange={(e) => onChange({ detection_source: e.target.value as PolicyConfig["detection_source"] })}
      >
        <option value="visual">Visual survey (symptomatic only, imperfect detection)</option>
        <option value="pcr">PCR (pre-symptomatic detectable, with sensitivity/specificity)</option>
        <option value="oracle">Oracle — research mode (sees true infection state)</option>
      </select>
      <span className="form-hint">Oracle is an upper-bound benchmark only. Realistic policies use visual or PCR.</span>
    </div>
  );

  const budget = (
    <>
      <NumberField
        label="Annual budget ($ / unlimited = 0)"
        hint="Set to 0 for unlimited budget. Otherwise limits total removal + test cost per year."
        value={config.annual_budget ?? 0}
        min={0}
        step={100}
        onChange={(v) => onChange({ annual_budget: v === 0 ? null : v })}
      />
      <NumberField
        label="Inspection frequency (every N years)"
        hint="How often to survey and act. 1 = every year."
        value={config.inspect_frequency_years}
        min={1}
        max={5}
        step={1}
        onChange={(v) => onChange({ inspect_frequency_years: Math.round(v) })}
      />
    </>
  );

  if (intervention === "P0_NO_ACTION") {
    return (
      <div>
        <div className="banner banner-info mt-2">
          No Action: no parameters to configure. This is the baseline control scenario.
        </div>
      </div>
    );
  }

  if (intervention === "P1_INDIVIDUAL") {
    return (
      <div>
        {sharedDetection}
        {sharedReplant}
        {budget}
        <div className="banner banner-warning mt-2">
          If the annual budget is insufficient to remove all detected vines, the shortfall rule
          applies (most at-risk removed first).
        </div>
      </div>
    );
  }

  if (intervention === "P2_NEIGHBOR") {
    return (
      <div>
        {sharedDetection}
        <NumberField
          label="Removal radius r (metres)"
          hint="All vines within r metres of a detected vine are removed. 1.2 m = one vine along a row; 2.1 m = one row across."
          value={config.removal_radius_m}
          min={1.0}
          max={20.0}
          step={0.5}
          onChange={(v) => onChange({ removal_radius_m: v })}
        />
        {sharedReplant}
        {budget}
      </div>
    );
  }

  if (intervention === "P3_ROW") {
    return (
      <div>
        {sharedDetection}
        <NumberField
          label="Row extension k (vines each side)"
          hint="For each detected vine at position p, removes vines p−k to p+k in the same row."
          value={config.row_k}
          min={0}
          max={20}
          step={1}
          onChange={(v) => onChange({ row_k: Math.round(v) })}
        />
        {sharedReplant}
        {budget}
      </div>
    );
  }

  if (intervention === "P4_ZONAL_CUSTOM") {
    return (
      <div>
        {sharedDetection}
        <NumberField
          label="Zone height (rows)"
          hint="Number of rows in each zone"
          value={config.zone_rows}
          min={1}
          max={20}
          step={1}
          onChange={(v) => onChange({ zone_rows: Math.round(v) })}
        />
        <NumberField
          label="Zone width (vine positions)"
          hint="Number of positions along a row in each zone"
          value={config.zone_pos}
          min={2}
          max={100}
          step={1}
          onChange={(v) => onChange({ zone_pos: Math.round(v) })}
        />
        <NumberField
          label="Prevalence threshold θ (0–1)"
          hint="Remove all vines in a zone if detected positives / observed vines ≥ θ"
          value={config.zone_threshold}
          min={0.01}
          max={1.0}
          step={0.05}
          onChange={(v) => onChange({ zone_threshold: v })}
        />
        {sharedReplant}
        {budget}
      </div>
    );
  }

  if (intervention === "P4_ZONAL_FLASCO") {
    return (
      <div>
        <div className="banner banner-error mt-2">
          <strong>⏳ Flasco Fig. 5 presets are PENDING VERIFICATION</strong> against the original
          figure (Flasco et al. 2025, npj Viruses 3:29). The directional 6/8/24/48-neighbor
          removal patterns have not yet been independently verified. This option is disabled until
          verification is complete.
        </div>
        <div className="form-group mt-4">
          <label className="form-label">Preset (unavailable)</label>
          <select className="form-input" disabled>
            <option>low incidence, not aggregated (8 neighbors)</option>
            <option>low incidence, aggregated (24 neighbors)</option>
            <option>high incidence, not aggregated (48 neighbors)</option>
            <option>high incidence, aggregated (48 neighbors)</option>
          </select>
        </div>
      </div>
    );
  }

  if (intervention === "P5_TARGETED_TEST") {
    return (
      <div>
        {sharedDetection}
        <NumberField
          label="Testing radius r_test (metres)"
          hint="All vines within r_test of a detected vine are candidates for PCR testing"
          value={config.test_radius_m}
          min={1.0}
          max={20.0}
          step={0.5}
          onChange={(v) => onChange({ test_radius_m: v })}
        />
        <NumberField
          label="PCR sensitivity (0–1)"
          hint="Probability that a truly infected vine tests positive (hypothetical)"
          value={config.test_sensitivity}
          min={0.5}
          max={1.0}
          step={0.01}
          onChange={(v) => onChange({ test_sensitivity: v })}
        />
        <NumberField
          label="PCR specificity (0–1)"
          hint="Probability that a healthy vine tests negative (hypothetical)"
          value={config.test_specificity}
          min={0.5}
          max={1.0}
          step={0.01}
          onChange={(v) => onChange({ test_specificity: v })}
        />
        <NumberField
          label="Test result delay (years)"
          hint="Time between taking a sample and acting on results"
          value={config.test_delay_years}
          min={0}
          max={3}
          step={0.25}
          onChange={(v) => onChange({ test_delay_years: v })}
        />
        {sharedReplant}
        {budget}
      </div>
    );
  }

  if (intervention === "P6_REPLANT_ONLY") {
    return (
      <div>
        <div className="banner banner-info mt-2">
          Replanting is a supporting action. Removed positions are replanted after the
          delay below. Replanted vines are susceptible (age 0, no production for{" "}
          {/* replant_no_yield_years from sim config */}
          3 years by default).
        </div>
        {sharedReplant}
      </div>
    );
  }

  return null;
}
