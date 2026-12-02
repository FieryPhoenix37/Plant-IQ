import type { JobInfo } from "../../api/types";
import styles from "./JobProgress.module.css";

interface Props {
  job: JobInfo | null;
  onCancel: () => void;
}

export function JobProgress({ job, onCancel }: Props) {
  if (!job) return null;

  const pct = Math.round(job.progress * 100);

  return (
    <div className={`card ${styles.container}`}>
      <div className={styles.header}>
        <span className={styles.statusDot} data-status={job.status} />
        <span className={styles.status}>
          {job.status === "running" && "Running…"}
          {job.status === "queued" && "Queued…"}
          {job.status === "done" && "✓ Complete"}
          {job.status === "failed" && "✗ Failed"}
          {job.status === "cancelled" && "Cancelled"}
        </span>
        <span className={styles.pct}>{pct}%</span>
        {(job.status === "running" || job.status === "queued") && (
          <button className="btn btn-danger" onClick={onCancel} style={{ marginLeft: "auto", padding: "4px 10px" }}>
            Cancel
          </button>
        )}
      </div>

      <div className={styles.bar}>
        <div className={styles.fill} style={{ width: `${pct}%` }} data-status={job.status} />
      </div>

      {job.message && <p className={`text-sm ${styles.message}`}>{job.message}</p>}

      {job.status === "failed" && job.error && (
        <div className="banner banner-error mt-2">
          <strong>Error:</strong> {job.error}
        </div>
      )}

      {job.status === "done" && (
        <div className="banner banner-success mt-2">
          Results are ready. Scroll down to view the timeline and charts.
        </div>
      )}
    </div>
  );
}
