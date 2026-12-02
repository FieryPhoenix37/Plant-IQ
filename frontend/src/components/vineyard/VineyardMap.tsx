import { useCallback, useEffect, useRef, useState } from "react";
import type { VineyardGeometry, VineState, Action, ObservedVine } from "../../api/types";
import { VINE_STATE_COLORS } from "../../api/types";
import styles from "./VineyardMap.module.css";

interface Props {
  geometry: VineyardGeometry;
  vineStates: Uint8Array | null;    // indexed by vine_id
  observed: ObservedVine[];         // historical disease map
  pendingActions?: Action[];        // vines highlighted as selected for removal/test
  onVineClick?: (vineId: number) => void;
  selectedVineId?: number | null;
}

const VINE_RADIUS = 2.5;
const PENDING_REMOVE_COLOR = "#ff9800";
const PENDING_TEST_COLOR = "#29b6f6";
const SELECTED_COLOR = "#ffeb3b";
const OBSERVED_2014_COLOR = "#b71c1c";
const OBSERVED_2015_COLOR = "#e53935";
const OBSERVED_2016_COLOR = "#ef9a9a";

export function VineyardMap({
  geometry,
  vineStates,
  observed,
  pendingActions = [],
  onVineClick,
  selectedVineId,
}: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);

  // Transform state for zoom/pan
  const transformRef = useRef({ scale: 1, tx: 0, ty: 0 });
  const isDraggingRef = useRef(false);
  const lastMouseRef = useRef({ x: 0, y: 0 });

  // Precomputed screen coords
  const screenCoordsRef = useRef<Float32Array | null>(null);
  const [hoveredVineId, setHoveredVineId] = useState<number | null>(null);
  const [tooltipPos, setTooltipPos] = useState({ x: 0, y: 0 });

  // Build lookup maps
  const observedMap = useRef<Map<number, number>>(new Map());
  const pendingRemoveSet = useRef<Set<number>>(new Set());
  const pendingTestSet = useRef<Set<number>>(new Set());

  useEffect(() => {
    const m = new Map<number, number>();
    for (const ov of observed) m.set(ov.vine_id, ov.first_year);
    observedMap.current = m;
  }, [observed]);

  useEffect(() => {
    pendingRemoveSet.current = new Set(
      pendingActions.filter((a) => a.action === "remove").map((a) => a.vine_id)
    );
    pendingTestSet.current = new Set(
      pendingActions.filter((a) => a.action === "test").map((a) => a.vine_id)
    );
  }, [pendingActions]);

  // Fit the vineyard to canvas on mount / resize
  const fitToCanvas = useCallback(() => {
    const canvas = canvasRef.current;
    const container = containerRef.current;
    if (!canvas || !container || !geometry.vines.length) return;

    const W = container.clientWidth;
    const H = container.clientHeight;
    canvas.width = W;
    canvas.height = H;

    const xs = geometry.vines.map((v) => v.x_m);
    const ys = geometry.vines.map((v) => v.y_m);
    const minX = Math.min(...xs), maxX = Math.max(...xs);
    const minY = Math.min(...ys), maxY = Math.max(...ys);
    const pad = 24;

    const scaleX = (W - 2 * pad) / (maxX - minX || 1);
    const scaleY = (H - 2 * pad) / (maxY - minY || 1);
    const scale = Math.min(scaleX, scaleY);

    const tx = pad + (W - 2 * pad - (maxX - minX) * scale) / 2 - minX * scale;
    const ty = pad + (H - 2 * pad - (maxY - minY) * scale) / 2 - minY * scale;

    transformRef.current = { scale, tx, ty };

    // Precompute screen coords
    const coords = new Float32Array(geometry.n_vines * 2);
    for (const v of geometry.vines) {
      coords[v.vine_id * 2] = v.x_m * scale + tx;
      coords[v.vine_id * 2 + 1] = v.y_m * scale + ty;
    }
    screenCoordsRef.current = coords;
  }, [geometry]);

  useEffect(() => {
    fitToCanvas();
  }, [fitToCanvas]);

  useEffect(() => {
    const ro = new ResizeObserver(fitToCanvas);
    if (containerRef.current) ro.observe(containerRef.current);
    return () => ro.disconnect();
  }, [fitToCanvas]);

  // Render
  const render = useCallback(() => {
    const canvas = canvasRef.current;
    const coords = screenCoordsRef.current;
    if (!canvas || !coords) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    ctx.clearRect(0, 0, canvas.width, canvas.height);

    const r = VINE_RADIUS;
    for (const v of geometry.vines) {
      const sx = coords[v.vine_id * 2];
      const sy = coords[v.vine_id * 2 + 1];

      let fillColor: string;
      if (vineStates) {
        fillColor = VINE_STATE_COLORS[vineStates[v.vine_id] as VineState] ?? "#4caf50";
      } else {
        // Show historical map
        const yr = observedMap.current.get(v.vine_id);
        if (yr === 2014) fillColor = OBSERVED_2014_COLOR;
        else if (yr === 2015) fillColor = OBSERVED_2015_COLOR;
        else if (yr === 2016) fillColor = OBSERVED_2016_COLOR;
        else fillColor = "#4caf50";
      }

      ctx.beginPath();
      ctx.arc(sx, sy, r, 0, Math.PI * 2);
      ctx.fillStyle = fillColor;
      ctx.fill();

      // Highlights
      if (v.vine_id === selectedVineId) {
        ctx.strokeStyle = SELECTED_COLOR;
        ctx.lineWidth = 2;
        ctx.stroke();
      } else if (pendingRemoveSet.current.has(v.vine_id)) {
        ctx.strokeStyle = PENDING_REMOVE_COLOR;
        ctx.lineWidth = 1.5;
        ctx.stroke();
      } else if (pendingTestSet.current.has(v.vine_id)) {
        ctx.strokeStyle = PENDING_TEST_COLOR;
        ctx.lineWidth = 1.5;
        ctx.stroke();
      } else if (v.vine_id === hoveredVineId) {
        ctx.strokeStyle = "#fff";
        ctx.lineWidth = 1;
        ctx.stroke();
      }
    }
  }, [geometry, vineStates, hoveredVineId, selectedVineId]);

  useEffect(() => {
    requestAnimationFrame(render);
  }, [render]);

  // Find vine at screen coords
  const vineAtPoint = useCallback((sx: number, sy: number): number | null => {
    const coords = screenCoordsRef.current;
    if (!coords) return null;
    const HIT_R = VINE_RADIUS + 3;
    for (const v of geometry.vines) {
      const vx = coords[v.vine_id * 2];
      const vy = coords[v.vine_id * 2 + 1];
      if ((sx - vx) ** 2 + (sy - vy) ** 2 < HIT_R ** 2) return v.vine_id;
    }
    return null;
  }, [geometry]);

  const handleMouseMove = useCallback((e: React.MouseEvent<HTMLCanvasElement>) => {
    const rect = canvasRef.current!.getBoundingClientRect();
    const sx = e.clientX - rect.left;
    const sy = e.clientY - rect.top;

    if (isDraggingRef.current) {
      const dx = sx - lastMouseRef.current.x;
      const dy = sy - lastMouseRef.current.y;
      transformRef.current.tx += dx;
      transformRef.current.ty += dy;
      lastMouseRef.current = { x: sx, y: sy };
      // Recompute screen coords
      const coords = new Float32Array(geometry.n_vines * 2);
      const { scale, tx, ty } = transformRef.current;
      for (const v of geometry.vines) {
        coords[v.vine_id * 2] = v.x_m * scale + tx;
        coords[v.vine_id * 2 + 1] = v.y_m * scale + ty;
      }
      screenCoordsRef.current = coords;
      requestAnimationFrame(render);
      return;
    }

    const vid = vineAtPoint(sx, sy);
    if (vid !== hoveredVineId) {
      setHoveredVineId(vid);
      if (vid !== null) setTooltipPos({ x: sx, y: sy });
    }
  }, [vineAtPoint, hoveredVineId, geometry, render]);

  const handleMouseDown = useCallback((e: React.MouseEvent<HTMLCanvasElement>) => {
    isDraggingRef.current = true;
    lastMouseRef.current = { x: e.clientX, y: e.clientY };
  }, []);

  const handleMouseUp = useCallback(() => {
    isDraggingRef.current = false;
  }, []);

  const handleClick = useCallback((e: React.MouseEvent<HTMLCanvasElement>) => {
    const rect = canvasRef.current!.getBoundingClientRect();
    const vid = vineAtPoint(e.clientX - rect.left, e.clientY - rect.top);
    if (vid !== null) onVineClick?.(vid);
  }, [vineAtPoint, onVineClick]);

  const handleWheel = useCallback((e: React.WheelEvent<HTMLCanvasElement>) => {
    e.preventDefault();
    const rect = canvasRef.current!.getBoundingClientRect();
    const sx = e.clientX - rect.left;
    const sy = e.clientY - rect.top;
    const factor = e.deltaY < 0 ? 1.1 : 0.9;
    const { scale, tx, ty } = transformRef.current;
    const newScale = Math.max(0.3, Math.min(20, scale * factor));
    transformRef.current = {
      scale: newScale,
      tx: sx - (sx - tx) * (newScale / scale),
      ty: sy - (sy - ty) * (newScale / scale),
    };
    // Recompute screen coords
    const coords = new Float32Array(geometry.n_vines * 2);
    const { scale: s, tx: ntx, ty: nty } = transformRef.current;
    for (const v of geometry.vines) {
      coords[v.vine_id * 2] = v.x_m * s + ntx;
      coords[v.vine_id * 2 + 1] = v.y_m * s + nty;
    }
    screenCoordsRef.current = coords;
    requestAnimationFrame(render);
  }, [geometry, render]);

  const hoveredVine = hoveredVineId !== null
    ? geometry.vines[hoveredVineId]
    : null;

  return (
    <div ref={containerRef} className={styles.container}>
      <canvas
        ref={canvasRef}
        className={styles.canvas}
        onMouseMove={handleMouseMove}
        onMouseDown={handleMouseDown}
        onMouseUp={handleMouseUp}
        onMouseLeave={handleMouseUp}
        onClick={handleClick}
        onWheel={handleWheel}
      />

      {hoveredVine && (
        <div
          className={styles.tooltip}
          style={{ left: tooltipPos.x + 12, top: tooltipPos.y - 10 }}
        >
          <div className="font-mono text-xs">Vine #{hoveredVineId}</div>
          <div className="text-xs">Row {hoveredVine.row}, Pos {hoveredVine.pos}</div>
          <div className="text-xs text-muted">
            ({hoveredVine.x_m.toFixed(1)} m, {hoveredVine.y_m.toFixed(1)} m)
          </div>
          {vineStates && (
            <div className="text-xs mt-2">
              State: <strong>{vineStates[hoveredVineId!]}</strong>
            </div>
          )}
          {observedMap.current.has(hoveredVineId!) && (
            <div className="text-xs text-muted">
              Observed {observedMap.current.get(hoveredVineId!)}
            </div>
          )}
        </div>
      )}

      <div className={styles.hint}>
        Scroll to zoom · Drag to pan · Click a vine for details
      </div>
    </div>
  );
}
