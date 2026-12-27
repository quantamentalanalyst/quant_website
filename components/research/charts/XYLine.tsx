"use client";
import { useEffect, useRef, useState } from "react";
import * as d3 from "d3";

export type XYSeries = {
  name: string;
  color: string;
  pts: { x: number; y: number; lo?: number; hi?: number }[];
};
export type Mark = { x: number; y: number; label: string };

// Line chart on a numeric x-axis (LineChart is time-only). Optional whiskers
// for confidence intervals, labelled marks, and a dashed zero line.
export default function XYLine({
  series,
  marks = [],
  height = 300,
  xLabel = "",
  yLabel = "",
  yDecimals = 1,
  xSuffix = "",
  dots = false,
}: {
  series: XYSeries[];
  marks?: Mark[];
  height?: number;
  xLabel?: string;
  yLabel?: string;
  yDecimals?: number;
  xSuffix?: string;
  dots?: boolean;
}) {
  const wrapRef = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(640);
  useEffect(() => {
    if (!wrapRef.current) return;
    const ro = new ResizeObserver((es) => {
      for (const e of es) { const w = Math.floor(e.contentRect.width); if (w > 0) setWidth(w); }
    });
    ro.observe(wrapRef.current);
    return () => ro.disconnect();
  }, []);

  const m = { top: 14, right: 18, bottom: 34, left: 40 };
  const W = Math.max(10, width - m.left - m.right);
  const H = height - m.top - m.bottom;
  const all = series.flatMap((s) => s.pts);
  const ys = [...all.flatMap((p) => [p.y, p.lo ?? p.y, p.hi ?? p.y]), ...marks.map((k) => k.y)];
  const xe = d3.extent([...all.map((p) => p.x), ...marks.map((k) => k.x)]) as [number, number];
  const lo = Math.min(...ys), hi = Math.max(...ys), pad = (hi - lo) * 0.06 || 1;
  const xPad = dots ? 0.25 : 0;
  const x = d3.scaleLinear().domain([xe[0] - xPad, xe[1] + xPad]).range([0, W]);
  const y = d3.scaleLinear().domain([lo - pad, hi + pad]).range([H, 0]);
  const path = d3.line<{ x: number; y: number }>().x((p) => x(p.x)).y((p) => y(p.y));
  const off = (i: number) => (dots ? (i - (series.length - 1) / 2) * 7 : 0);
  const txt = { fontSize: "10", fontFamily: "var(--font-mono)" } as const;

  return (
    <div ref={wrapRef} className="w-full">
      <div className="mb-1.5 flex flex-wrap gap-x-4 gap-y-1 text-[10px] text-text-dim">
        {series.map((s) => (
          <span key={s.name} className="inline-flex items-center gap-1.5">
            <span className="inline-block h-[2px] w-3.5" style={{ backgroundColor: s.color }} />
            {s.name}
          </span>
        ))}
      </div>
      <svg width={width} height={height} className="block">
        <g transform={`translate(${m.left},${m.top})`}>
          {y.ticks(5).map((t) => (
            <g key={t}>
              <line x1={0} x2={W} y1={y(t)} y2={y(t)} stroke="var(--color-rule)" />
              <text x={-6} y={y(t) + 3} textAnchor="end" fill="var(--color-text-faint)" {...txt}>{t.toFixed(yDecimals)}</text>
            </g>
          ))}
          {lo < 0 && hi > 0 && <line x1={0} x2={W} y1={y(0)} y2={y(0)} stroke="var(--color-rule-strong)" strokeDasharray="3 3" />}
          {x.ticks(7).filter((t) => !dots || Number.isInteger(t)).map((t) => (
            <text key={t} x={x(t)} y={H + 14} textAnchor="middle" fill="var(--color-text-faint)" {...txt}>{t}{xSuffix}</text>
          ))}
          {series.map((s, i) => (
            <g key={s.name} transform={`translate(${off(i)},0)`}>
              <path d={path(s.pts) ?? ""} fill="none" stroke={s.color} strokeWidth={1.4} />
              {s.pts.map((p) => (
                <g key={p.x}>
                  {p.lo != null && p.hi != null && (
                    <line x1={x(p.x)} x2={x(p.x)} y1={y(p.lo)} y2={y(p.hi)} stroke={s.color} strokeWidth={1} opacity={0.6} />
                  )}
                  {dots && (
                    <circle cx={x(p.x)} cy={y(p.y)} r={3} fill={s.color}>
                      <title>{`${s.name}: ${p.y.toFixed(2)}${p.lo != null ? ` [${p.lo.toFixed(2)}, ${p.hi!.toFixed(2)}]` : ""}`}</title>
                    </circle>
                  )}
                </g>
              ))}
            </g>
          ))}
          {marks.map((k) => (
            <g key={k.label}>
              <circle cx={x(k.x)} cy={y(k.y)} r={3.5} fill="var(--color-accent)" />
              <text x={x(k.x) - 7} y={y(k.y) - 6} textAnchor="end" fill="var(--color-text)" {...txt}>{k.label}</text>
            </g>
          ))}
          <text x={W} y={H + 29} textAnchor="end" fill="var(--color-text-dim)" {...txt}>{xLabel}</text>
          <text x={2} y={-4} fill="var(--color-text-dim)" {...txt}>{yLabel}</text>
        </g>
      </svg>
    </div>
  );
}
