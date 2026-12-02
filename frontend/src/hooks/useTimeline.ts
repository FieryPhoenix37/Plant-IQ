import { useCallback, useEffect, useRef, useState } from "react";
import type { VineState, YearSnapshot } from "../api/types";

export interface TimelineState {
  currentYear: number;
  isPlaying: boolean;
  speed: 1 | 2 | 4;
  vineStates: Uint8Array | null;
}

export function useTimeline(timeline: YearSnapshot[] | undefined, nVines: number) {
  const [currentYear, setCurrentYear] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);
  const [speed, setSpeed] = useState<1 | 2 | 4>(1);
  // vineStates[vine_id] = VineState int; initialized to 0 (susceptible)
  const [vineStates, setVineStates] = useState<Uint8Array | null>(null);
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  // Initialize vine states when timeline arrives
  useEffect(() => {
    if (!timeline || nVines === 0) return;
    setVineStates(new Uint8Array(nVines)); // all 0 = susceptible
    setCurrentYear(0);
    setIsPlaying(false);
  }, [timeline, nVines]);

  // Apply cumulative state changes up to currentYear
  useEffect(() => {
    if (!timeline || !vineStates) return;
    const fresh = new Uint8Array(nVines);
    for (let y = 0; y <= currentYear && y < timeline.length; y++) {
      const snap = timeline[y];
      for (const [vidStr, state] of Object.entries(snap.state_changes)) {
        fresh[Number(vidStr)] = state as VineState;
      }
    }
    setVineStates(fresh);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [currentYear, timeline]);

  // Playback
  useEffect(() => {
    if (isPlaying && timeline) {
      intervalRef.current = setInterval(() => {
        setCurrentYear((y) => {
          const next = y + 1;
          if (next >= timeline.length) {
            setIsPlaying(false);
            return y;
          }
          return next;
        });
      }, 1000 / speed);
    } else {
      if (intervalRef.current) clearInterval(intervalRef.current);
    }
    return () => { if (intervalRef.current) clearInterval(intervalRef.current); };
  }, [isPlaying, speed, timeline]);

  const goTo = useCallback((year: number) => {
    setCurrentYear(Math.max(0, Math.min(year, (timeline?.length ?? 1) - 1)));
  }, [timeline]);

  const stepBack = useCallback(() => goTo(currentYear - 1), [currentYear, goTo]);
  const stepForward = useCallback(() => goTo(currentYear + 1), [currentYear, goTo]);
  const togglePlay = useCallback(() => setIsPlaying((p) => !p), []);
  const reset = useCallback(() => { setCurrentYear(0); setIsPlaying(false); }, []);

  const currentSnapshot = timeline?.[currentYear] ?? null;

  return {
    currentYear,
    isPlaying,
    speed,
    setSpeed,
    vineStates,
    currentSnapshot,
    maxYear: (timeline?.length ?? 1) - 1,
    goTo,
    stepBack,
    stepForward,
    togglePlay,
    reset,
  };
}
