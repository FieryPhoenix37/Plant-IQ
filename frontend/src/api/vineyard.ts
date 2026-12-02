import { apiClient } from "./client";
import type { VineyardGeometry, VineyardObserved } from "./types";
import { MOCK_VINEYARD, MOCK_OBSERVED } from "./mock";

export async function fetchVineyard(): Promise<VineyardGeometry> {
  try {
    const res = await apiClient.get<VineyardGeometry>("/api/vineyard");
    return res.data;
  } catch {
    return MOCK_VINEYARD;
  }
}

export async function fetchObserved(): Promise<VineyardObserved> {
  try {
    const res = await apiClient.get<VineyardObserved>("/api/observed");
    return res.data;
  } catch {
    return MOCK_OBSERVED;
  }
}
