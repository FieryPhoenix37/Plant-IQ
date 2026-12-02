import axios from "axios";

const BASE_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export const apiClient = axios.create({
  baseURL: BASE_URL,
  timeout: 30_000,
  headers: { "Content-Type": "application/json" },
});

// Detect if the API is reachable
export async function checkApiHealth(): Promise<boolean> {
  try {
    await apiClient.get("/api/health", { timeout: 3000 });
    return true;
  } catch {
    return false;
  }
}
