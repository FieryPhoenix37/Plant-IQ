import { apiClient } from "./client";
import type { InterventionMeta, CompatibilityEntry, InterventionType, OptimizerType } from "./types";
import { MOCK_INTERVENTION_META, MOCK_COMPATIBILITY } from "./mock";

export async function fetchInterventionMeta(): Promise<InterventionMeta[]> {
  try {
    const res = await apiClient.get<InterventionMeta[]>("/api/interventions");
    return res.data;
  } catch {
    return MOCK_INTERVENTION_META;
  }
}

export async function fetchCompatibility(): Promise<CompatibilityEntry[]> {
  try {
    const res = await apiClient.get<CompatibilityEntry[]>("/api/compatibility");
    return res.data;
  } catch {
    return MOCK_COMPATIBILITY;
  }
}

export function isCompatible(
  compatibility: CompatibilityEntry[],
  intervention: InterventionType,
  optimizer: OptimizerType
): { compatible: boolean; reason: string } {
  const entry = compatibility.find(
    (e) => e.intervention === intervention && e.optimizer === optimizer
  );
  if (!entry) {
    return { compatible: false, reason: "No compatibility entry found for this combination." };
  }
  return { compatible: entry.compatible, reason: entry.reason };
}
