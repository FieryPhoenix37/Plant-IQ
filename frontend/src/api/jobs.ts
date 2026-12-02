import { apiClient } from "./client";
import type {
  PolicyConfig,
  SimConfig,
  EconomicsConfig,
  JobInfo,
  SimResult,
  OptResult,
} from "./types";
import { MOCK_SIM_RESULT } from "./mock";

export interface OptimizerConfig {
  optimizer: string;
  [key: string]: unknown;
}

export interface SimJobRequest {
  vineyard_id: string;
  policy_config: PolicyConfig;
  sim_config: SimConfig;
  economics_config: EconomicsConfig;
}

export interface OptJobRequest extends SimJobRequest {
  optimizer_config: OptimizerConfig;
}

export async function submitSimJob(req: SimJobRequest): Promise<string> {
  const res = await apiClient.post<{ job_id: string }>("/api/jobs/simulation", req);
  return res.data.job_id;
}

export async function submitOptJob(req: OptJobRequest): Promise<string> {
  const res = await apiClient.post<{ job_id: string }>("/api/jobs/optimization", req);
  return res.data.job_id;
}

export async function fetchJobStatus(jobId: string): Promise<JobInfo> {
  const res = await apiClient.get<JobInfo>(`/api/jobs/${jobId}`);
  return res.data;
}

export async function fetchSimResult(jobId: string): Promise<SimResult> {
  try {
    const res = await apiClient.get<SimResult>(`/api/jobs/${jobId}/result`);
    return res.data;
  } catch {
    return { ...MOCK_SIM_RESULT, job_id: jobId };
  }
}

export async function fetchOptResult(jobId: string): Promise<OptResult> {
  const res = await apiClient.get<OptResult>(`/api/jobs/${jobId}/result`);
  return res.data;
}

export async function cancelJob(jobId: string): Promise<void> {
  await apiClient.delete(`/api/jobs/${jobId}`);
}
