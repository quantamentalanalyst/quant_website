"use client";
import { useState } from "react";
import XYLine from "./charts/XYLine";
import { capexPath, depreciation, type Vintage } from "./charts/depreciation";

export type ScenarioFirm = Vintage & { tic: string; rev: number; dep: number; revg: number; om: number };

const PRESETS = [
  { name: "Flat capex", g: 0, dl: 0 },
  { name: "Rapid obsolescence", g: 10, dl: -2 },
  { name: "Longer lives", g: 0, dl: 2 },
  { name: "Spending normalizes", g: -15, dl: 0 },
];
const s1 = (x: number, d = 1) => `${x < 0 ? "−" : "+"}${Math.abs(x).toFixed(d)}`;

// Interactive depreciation scenarios for one company at a time.
export default function CapexScenario({ firms, lag }: { firms: ScenarioFirm[]; lag: number }) {
  const [tic, setTic] = useState(firms[0]!.tic);
  const [g, setG] = useState(0);
  const [dl, setDl] = useState(0);
  const [rg, setRg] = useState(firms[0]!.revg);
  const x = firms.find((k) => k.tic === tic)!;
  const path = capexPath(x, g / 100, 20);
  const at = (a: number) => depreciation(x, path, Math.max(2, x.life + dl), lag, a);
  const d3y = at(12);
  const need = 100 * (Math.pow(d3y / x.dep, 1 / 3) - 1);
  const margin = -100 * (d3y / (x.rev * Math.pow(1 + rg / 100, 3)) - x.dep / x.rev);
  const btn = (on: boolean) =>
    `border px-2 py-1 text-[11px] ${on ? "border-accent text-accent" : "border-rule text-text-dim hover:text-text"}`;

  return (
    <div className="font-mono">
      <div className="mb-3 flex flex-wrap gap-1.5" role="group" aria-label="Company">
        {firms.map((k) => (
          <button key={k.tic} type="button" aria-pressed={k.tic === tic} className={btn(k.tic === tic)} onClick={() => { setTic(k.tic); setRg(k.revg); }}>{k.tic}</button>
        ))}
      </div>
      <div className="mb-3 flex flex-wrap gap-1.5" role="group" aria-label="Scenario">
        {PRESETS.map((p) => (
          <button key={p.name} type="button" aria-pressed={p.g === g && p.dl === dl} className={btn(p.g === g && p.dl === dl)} onClick={() => { setG(p.g); setDl(p.dl); }}>{p.name}</button>
        ))}
      </div>
      <div className="mb-4 grid gap-x-6 gap-y-2 text-[11px] text-text-dim sm:grid-cols-3">
        {([["Capex growth a year", g, setG, -30, 40, 5, `${g}%`], ["Life of new assets", dl, setDl, -2, 2, 1, `${dl > 0 ? "+" : ""}${dl}y vs. today`], ["Sales growth a year", rg, setRg, 0, 50, 0.1, `${rg.toFixed(1)}%`]] as const).map(([l, v, set, lo, hi, st, out]) => (
          <label key={l} className="block">
            <span className="flex justify-between"><span>{l}</span><span className="font-tabular text-text">{out}</span></span>
            <input type="range" min={lo} max={hi} step={st} value={v} onChange={(e) => set(Number(e.target.value))} className="mt-1 w-full" style={{ accentColor: "var(--color-accent)" }} />
          </label>
        ))}
      </div>
      <XYLine height={210} xLabel="years from now" yLabel="annual depreciation, $bn" yDecimals={0} dots
        series={[{ name: `${tic} depreciation`, color: "var(--color-accent)", pts: [0, 1, 2, 3, 4, 5].map((y) => ({ x: y, y: at(4 * y) })) }]} />
      <div className="mt-2 grid gap-3 border-t border-rule pt-3 sm:grid-cols-3" aria-live="polite">
        {[
          ["Depreciation in 3 years", `$${d3y.toFixed(0)}bn`, `now $${x.dep.toFixed(0)}bn`],
          ["Sales growth that holds the margin", `${need.toFixed(0)}% a year`, `now ${x.revg.toFixed(0)}%`],
          ["Margin effect in 3 years", `${s1(margin)} pts`, `operating margin now ${x.om.toFixed(0)}%`],
        ].map(([l, v, sub]) => (
          <div key={l}>
            <div className="text-[10px] text-text-faint">{l}</div>
            <div className="font-tabular text-[16px] text-text">{v}</div>
            <div className="text-[10px] text-text-faint">{sub}</div>
          </div>
        ))}
      </div>
    </div>
  );
}
