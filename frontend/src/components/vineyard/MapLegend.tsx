import { VINE_STATE_COLORS, VINE_STATE_NAMES, type VineState } from "../../api/types";
import styles from "./MapLegend.module.css";

const STATES: VineState[] = [0, 1, 2, 3, 4, 5, 6];

interface Props {
  showObserved?: boolean;
}

export function MapLegend({ showObserved }: Props) {
  return (
    <div className={styles.legend}>
      {showObserved ? (
        <>
          <div className={styles.row}>
            <div className={styles.swatch} style={{ background: "#b71c1c" }} />
            <span>Observed 2014</span>
          </div>
          <div className={styles.row}>
            <div className={styles.swatch} style={{ background: "#e53935" }} />
            <span>Observed 2015</span>
          </div>
          <div className={styles.row}>
            <div className={styles.swatch} style={{ background: "#ef9a9a" }} />
            <span>Observed 2016</span>
          </div>
          <div className={styles.row}>
            <div className={styles.swatch} style={{ background: "#4caf50" }} />
            <span>Healthy (not observed)</span>
          </div>
        </>
      ) : (
        STATES.map((s) => (
          <div key={s} className={styles.row}>
            <div className={styles.swatch} style={{ background: VINE_STATE_COLORS[s] }} />
            <span>{VINE_STATE_NAMES[s]}</span>
          </div>
        ))
      )}
      <div className={styles.row}>
        <div className={styles.swatchRing} style={{ borderColor: "#ff9800" }} />
        <span>Selected for removal</span>
      </div>
      <div className={styles.row}>
        <div className={styles.swatchRing} style={{ borderColor: "#29b6f6" }} />
        <span>Selected for testing</span>
      </div>
    </div>
  );
}
