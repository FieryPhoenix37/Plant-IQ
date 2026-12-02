import { useQuery } from "@tanstack/react-query";
import { fetchVineyard, fetchObserved } from "../api/vineyard";
import { fetchInterventionMeta, fetchCompatibility } from "../api/interventions";

export function useVineyard() {
  return useQuery({
    queryKey: ["vineyard"],
    queryFn: fetchVineyard,
    staleTime: Infinity, // geometry never changes during a session
  });
}

export function useObserved() {
  return useQuery({
    queryKey: ["observed"],
    queryFn: fetchObserved,
    staleTime: Infinity,
  });
}

export function useInterventionMeta() {
  return useQuery({
    queryKey: ["interventionMeta"],
    queryFn: fetchInterventionMeta,
    staleTime: Infinity,
  });
}

export function useCompatibility() {
  return useQuery({
    queryKey: ["compatibility"],
    queryFn: fetchCompatibility,
    staleTime: Infinity,
  });
}
