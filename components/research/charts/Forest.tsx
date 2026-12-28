"use client";
import { useEffect, useRef, useState } from "react";
import * as d3 from "d3";

export type ForestRow = { label: string; pts: ({ v: number; lo: number; hi: number } | null)[]; group?: string };

// Dot-and-interval ("forest") chart: one row per estimate, optionally several
// series per row, with labelled vertical reference lines.
export default function Forest({
  rows, series, refs = [], decimals = 2, labelWidth = 150, xLabel = "", rowHeight = 30,
}: {
  rows: ForestRow[];
  series: { name: string; color: string }[];
  refs?: { x: number; label: string }[];
  decimals?: number;
  labelWidth?: number;
  xLabel?: string;
  rowHeight?: number;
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

  const narrow = width < 460;
  const left = narrow ? Math.min(labelWidth, 128) : labelWidth;
  const top = refs.length ? 18 : 6;
  const H = rows.length * rowHeight;
  const W = Math.max(10, width - left - 14);
  const all = rows.flatMap((r) => r.pts.flatMap((p) => (p ? [p.lo, p.hi] : [])));
  const ext = d3.extent([...all, ...refs.map((r) => r.x)]) as [number, number];
  const pad = (ext[1] - ext[0]) * 0.04;
  const x = d3.scaleLinear().domain([ext[0] - pad, ext[1] + pad]).range([0, W]);
  const txt = { fontSize: narrow ? "9" : "10", fontFamily: "var(--font-mono)" } as const;

  return (
    <div ref={wrapRef} className="w-full">
      {series.length > 1 && (
        <div className="mb-1.5 flex flex-wrap gap-x-4 gap-y-1 text-[10px] text-text-dim">
          {series.map((s) => (
            <span key={s.name} className="inline-flex items-center gap-1.5">
              <span className="inline-block h-[7px] w-[7px] rounded-full" style={{ backgroundColor: s.color }} />
              {s.name}
            </span>
          ))}
        </div>
      )}
      <svg width={width} height={top + H + 34} className="block">
        <g transform={`translate(${left},${top})`}>
          {x.ticks(narrow ? 4 : 6).map((t) => (
            <g key={t}>
              <line x1={x(t)} x2={x(t)} y1={0} y2={H} stroke="var(--color-rule)" />
              <text x={x(t)} y={H + 13} textAnchor="middle" fill="var(--color-text-faint)" {...txt}>{t.toFixed(decimals).replace("-", "−")}</text>
            </g>
          ))}
          {refs.map((r) => (
            <g key={r.label}>
              <line x1={x(r.x)} x2={x(r.x)} y1={-4} y2={H} stroke="var(--color-text-faint)" strokeDasharray="3 3" />
              <text x={x(r.x)} y={-7} textAnchor="middle" fill="var(--color-text-dim)" {...txt}>{r.label}</text>
            </g>
          ))}
          {rows.map((r, i) => {
            const y0 = i * rowHeight + rowHeight / 2;
            const first = r.group && r.group !== rows[i - 1]?.group;
            return (
              <g key={`${r.group ?? ""}${r.label}`}>
                {first && i > 0 && <line x1={-left} x2={W} y1={i * rowHeight} y2={i * rowHeight} stroke="var(--color-rule)" />}
                <text x={-8} y={y0 + 3} textAnchor="end" fill="var(--color-text)" {...txt}>{r.label}</text>
                {r.pts.map((p, k) => {
                  if (!p) return null;
                  const y = y0 + (k - (r.pts.length - 1) / 2) * 9;
                  const c = series[k]!.color;
                  return (
                    <g key={k}>
                      <title>{`${r.label}, ${series[k]!.name}: ${p.v.toFixed(decimals)} [${p.lo.toFixed(decimals)}, ${p.hi.toFixed(decimals)}]`}</title>
                      <line x1={x(p.lo)} x2={x(p.hi)} y1={y} y2={y} stroke={c} strokeWidth={1.2} opacity={0.75} />
                      <circle cx={x(p.v)} cy={y} r={3.2} fill={c} />
                    </g>
                  );
                })}
              </g>
            );
          })}
          <text x={W} y={H + 28} textAnchor="end" fill="var(--color-text-dim)" {...txt}>{xLabel}</text>
        </g>
      </svg>
    </div>
  );
}
