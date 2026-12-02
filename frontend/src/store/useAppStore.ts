import { create } from "zustand";
import type {
  PolicyConfig,
  SimConfig,
  EconomicsConfig,
  SimResult,
  OptResult,
  SavedStrategy,
} from "../api/types";
import {
  DEFAULT_POLICY_CONFIG,
  DEFAULT_SIM_CONFIG,
  DEFAULT_ECONOMICS_CONFIG,
} from "../api/types";

interface AppState {
  // Current configuration
  policyConfig: PolicyConfig;
  simConfig: SimConfig;
  economicsConfig: EconomicsConfig;

  // Job tracking
  activeJobId: string | null;
  activeJobType: "simulation" | "optimization" | null;

  // Results
  currentSimResult: SimResult | null;
  currentOptResult: OptResult | null;

  // Comparison
  savedStrategies: SavedStrategy[];

  // UI
  apiAvailable: boolean;
  showMockBanner: boolean;
  dismissedPrototypeBanner: boolean;

  // Actions
  setPolicyConfig: (cfg: Partial<PolicyConfig>) => void;
  setSimConfig: (cfg: Partial<SimConfig>) => void;
  setEconomicsConfig: (cfg: Partial<EconomicsConfig>) => void;
  setActiveJob: (id: string | null, type: "simulation" | "optimization" | null) => void;
  setSimResult: (r: SimResult | null) => void;
  setOptResult: (r: OptResult | null) => void;
  saveStrategy: (name: string) => void;
  removeStrategy: (id: string) => void;
  setApiAvailable: (v: boolean) => void;
  dismissPrototypeBanner: () => void;
}

export const useAppStore = create<AppState>((set, get) => ({
  policyConfig: DEFAULT_POLICY_CONFIG,
  simConfig: DEFAULT_SIM_CONFIG,
  economicsConfig: DEFAULT_ECONOMICS_CONFIG,

  activeJobId: null,
  activeJobType: null,

  currentSimResult: null,
  currentOptResult: null,

  savedStrategies: [],

  apiAvailable: true,
  showMockBanner: false,
  dismissedPrototypeBanner: false,

  setPolicyConfig: (cfg) =>
    set((s) => ({ policyConfig: { ...s.policyConfig, ...cfg } })),

  setSimConfig: (cfg) =>
    set((s) => ({ simConfig: { ...s.simConfig, ...cfg } })),

  setEconomicsConfig: (cfg) =>
    set((s) => ({ economicsConfig: { ...s.economicsConfig, ...cfg } })),

  setActiveJob: (id, type) =>
    set({ activeJobId: id, activeJobType: type }),

  setSimResult: (r) => set({ currentSimResult: r }),

  setOptResult: (r) => set({ currentOptResult: r }),

  saveStrategy: (name) => {
    const { currentSimResult, currentOptResult } = get();
    if (!currentSimResult) return;
    const strategy: SavedStrategy = {
      id: `strategy-${Date.now()}`,
      name,
      sim_result: currentSimResult,
      opt_result: currentOptResult,
    };
    set((s) => ({ savedStrategies: [...s.savedStrategies.slice(-3), strategy] }));
  },

  removeStrategy: (id) =>
    set((s) => ({
      savedStrategies: s.savedStrategies.filter((x) => x.id !== id),
    })),

  setApiAvailable: (v) => set({ apiAvailable: v, showMockBanner: !v }),

  dismissPrototypeBanner: () => set({ dismissedPrototypeBanner: true }),
}));
