import { useQuery } from "@tanstack/react-query";
import { fetchJobStatus, fetchSimResult, fetchOptResult } from "../api/jobs";

export function useJobStatus(jobId: string | null) {
  return useQuery({
    queryKey: ["job", jobId],
    queryFn: () => fetchJobStatus(jobId!),
    enabled: !!jobId,
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      if (status === "running" || status === "queued") return 2000;
      return false;
    },
  });
}

export function useSimResult(jobId: string | null, enabled: boolean) {
  return useQuery({
    queryKey: ["simResult", jobId],
    queryFn: () => fetchSimResult(jobId!),
    enabled: !!jobId && enabled,
    staleTime: Infinity,
  });
}

export function useOptResult(jobId: string | null, enabled: boolean) {
  return useQuery({
    queryKey: ["optResult", jobId],
    queryFn: () => fetchOptResult(jobId!),
    enabled: !!jobId && enabled,
    staleTime: Infinity,
  });
}
