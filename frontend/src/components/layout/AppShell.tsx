import { useState } from "react";
import { useAppStore } from "../../store/useAppStore";
import styles from "./AppShell.module.css";

type Section = "overview" | "explore" | "compare" | "methods";

const NAV_ITEMS: { id: Section; label: string; icon: string }[] = [
  { id: "overview", label: "Vineyard Overview", icon: "🌿" },
  { id: "explore", label: "Explore & Optimize", icon: "🔬" },
  { id: "compare", label: "Compare Strategies", icon: "⚖️" },
  { id: "methods", label: "Methods & Assumptions", icon: "📖" },
];

interface Props {
  children: (section: Section) => React.ReactNode;
}

export function AppShell({ children }: Props) {
  const [section, setSection] = useState<Section>("overview");
  const { showMockBanner, dismissedPrototypeBanner, dismissPrototypeBanner } = useAppStore();

  return (
    <div className={styles.shell}>
      {/* Prototype warning banner */}
      {!dismissedPrototypeBanner && (
        <div className={`banner banner-warning ${styles.prototypeBanner}`}>
          <span>⚠️</span>
          <span>
            <strong>Research prototype</strong> — all economic parameters are hypothetical
            placeholders. Not a validated GRBV forecast. Do not use for real vineyard
            management decisions.
          </span>
          <button
            className={styles.dismissBtn}
            onClick={dismissPrototypeBanner}
            title="Dismiss"
          >
            ×
          </button>
        </div>
      )}

      {/* API unavailable banner */}
      {showMockBanner && (
        <div className={`banner banner-info ${styles.mockBanner}`}>
          <span>⚠️ Showing demo data — API not available. Run the Python backend to use real simulations.</span>
        </div>
      )}

      <div className={styles.body}>
        {/* Sidebar navigation */}
        <nav className={styles.sidebar}>
          <div className={styles.logo}>
            <span className={styles.logoIcon}>🍇</span>
            <span className={styles.logoText}>Plant IQ</span>
          </div>
          <ul className={styles.navList}>
            {NAV_ITEMS.map((item) => (
              <li key={item.id}>
                <button
                  className={`${styles.navItem} ${section === item.id ? styles.navItemActive : ""}`}
                  onClick={() => setSection(item.id)}
                >
                  <span className={styles.navIcon}>{item.icon}</span>
                  <span>{item.label}</span>
                </button>
              </li>
            ))}
          </ul>
          <div className={styles.sidebarFooter}>
            <span className="text-xs text-muted">v0.1.0 · experimental</span>
          </div>
        </nav>

        {/* Main content */}
        <main className={styles.main}>
          {children(section)}
        </main>
      </div>
    </div>
  );
}
