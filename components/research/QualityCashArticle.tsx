import Link from "next/link";
import { site } from "@/lib/site";
import type { ResearchMeta } from "@/lib/content";
import Figure from "./Figure";
import SummaryBox from "./SummaryBox";
import CapexScenario from "./CapexScenario";
import { TeX, TeXBlock } from "./TeX";
import LineChart from "./charts/LineChart";
import BarH from "./charts/BarH";
import XYLine from "./charts/XYLine";
import Forest from "./charts/Forest";
import { Disclaimer } from "./Disclaimer";

import persist from "@/content/research/2026-12-27-quality-cash/data/persist.json";
import burn from "@/content/research/2026-12-27-quality-cash/data/burn.json";
import payoff from "@/content/research/2026-12-27-quality-cash/data/payoff.json";
import robust from "@/content/research/2026-12-27-quality-cash/data/robust.json";
import roic from "@/content/research/2026-12-27-quality-cash/data/roic.json";
import score from "@/content/research/2026-12-27-quality-cash/data/score.json";
import hyper from "@/content/research/2026-12-27-quality-cash/data/hyper.json";
import crsp from "@/content/research/2026-12-27-quality-cash/data/crsp.json";
import jkp from "@/content/research/2026-12-27-quality-cash/data/jkp.json";
import returns from "@/content/research/2026-12-27-quality-cash/data/returns.json";
import ml from "@/content/research/2026-12-27-quality-cash/data/ml.json";
import dml from "@/content/research/2026-12-27-quality-cash/data/dml.json";
import holm from "@/content/research/2026-12-27-quality-cash/data/holm.json";

const AMBER = "var(--color-accent)";
const CYAN = "var(--color-data)";
const NEG = "var(--color-neg)";
const DIM = "var(--color-text-faint)";
const SEC = "SEC EDGAR (XBRL frames and company facts)";
const YH = "Yahoo Finance monthly prices";
const KF = "Kenneth R. French Data Library (CRSP-based)";
const JKP = "Jensen, Kelly and Pedersen global factor data (CRSP and Compustat)";
const CALC = "author's calculations";
const REPO = "https://github.com/quantamentalanalyst/quant_website/blob/main/analysis";

function P({ children }: { children: React.ReactNode }) {
  return <p className="mb-4 font-mono text-[13px] leading-[22px] text-text">{children}</p>;
}
function Section({ n, title }: { n: string; title: string }) {
  return (
    <h2 className="mb-3 mt-9 flex items-baseline gap-3 border-b border-rule pb-1.5">
      <span className="section-label text-accent">{n}</span>
      <span className="text-[16px] text-text">{title}</span>
    </h2>
  );
}
function Takeaway({ children }: { children: React.ReactNode }) {
  return (
    <div className="my-5 border-l-2 border-accent bg-bg-elev px-4 py-3">
      <div className="section-label mb-1.5 text-accent">pm takeaway</div>
      <p className="font-mono text-[12.5px] leading-[20px] text-text">{children}</p>
    </div>
  );
}
const Em = ({ children }: { children: React.ReactNode }) => <span className="text-data">{children}</span>;
const Th = ({ children, r }: { children?: React.ReactNode; r?: boolean }) => (
  <th className={`px-2 py-1.5 font-medium ${r ? "text-right" : "text-left"}`}>{children}</th>
);
const Td = ({ children, r, dim }: { children?: React.ReactNode; r?: boolean; dim?: boolean }) => (
  <td className={`px-2 py-1 ${r ? "text-right font-tabular" : ""} ${dim ? "text-text-faint" : "text-text"}`}>{children}</td>
);
const Tr = ({ children }: { children: React.ReactNode }) => <tr className="border-b border-rule">{children}</tr>;
const Table = ({ head, children }: { head: React.ReactNode; children: React.ReactNode }) => (
  <div className="my-6 overflow-x-auto border border-rule">
    <table className="w-full border-collapse font-mono text-[11px]">
      <thead>
        <tr className="border-b border-rule-strong bg-bg-elev text-[9px] uppercase tracking-[0.03em] text-text-faint">{head}</tr>
      </thead>
      <tbody>{children}</tbody>
    </table>
  </div>
);
const Cap = ({ children }: { children: React.ReactNode }) => (
  <p className="mb-4 text-[10px] leading-snug text-text-faint">{children}</p>
);

type N = number | null | undefined;
const zero = (x: number, d: number) => Number(Math.abs(x).toFixed(d)) === 0;
const f = (x: N, d = 1) => (x == null ? "—" : (x < 0 && !zero(x, d) ? "−" : "") + Math.abs(x).toFixed(d));
const sg = (x: N, d = 1) => (x == null ? "—" : (zero(x, d) ? "" : x > 0 ? "+" : "−") + Math.abs(x).toFixed(d));
const pv = (p: N) => (p == null ? "—" : p < 0.001 ? "< 0.001" : p.toFixed(3));
const usd = (x: N) => (x == null ? "—" : `${x < 0 ? "−" : ""}$${Math.abs(x).toFixed(0)}bn`);
const cents = (x: number) => `${Math.abs(x * 100).toFixed(0)} cents`;
const pts = (x: number) => `${Math.abs(100 * x).toFixed(0)}`;
/** estimate with its t-statistic; faint when |t| < 2 */
function E({ b, t, d = 1 }: { b: N; t: N; d?: number }) {
  return (
    <span className={`whitespace-nowrap font-tabular ${Math.abs(t ?? 0) >= 2 ? "text-text" : "text-text-faint"}`}>
      {sg(b, d)} <span className="text-text-faint">({f(t, 1)})</span>
    </span>
  );
}
const Ext = ({ href, children }: { href: string; children: React.ReactNode }) => (
  <a href={href} target="_blank" rel="noopener noreferrer" className="text-link no-underline hover:opacity-80">{children}</a>
);
type C = { b: number; t: number; p: number; lo: number; hi: number };
/** coefficient with its 95% interval */
const CI = ({ c, d = 2, k = 1 }: { c: { b: number; lo: number; hi: number }; d?: number; k?: number }) => (
  <span className="whitespace-nowrap font-tabular">{sg(k * c.b, d)} <span className="text-text-faint">[{f(k * c.lo, d)}, {f(k * c.hi, d)}]</span></span>
);
const quarter = (q: string) => `${{ "1": "first", "2": "second", "3": "third", "4": "fourth" }[q.slice(5)]} quarter of ${q.slice(0, 4)}`;

export default function QualityCashArticle({ meta }: { meta: ResearchMeta }) {
  const H = hyper.last;
  const hf = (t: string) => hyper.firms.find((x) => x.tic === t)!;
  const all = persist.rows[0]!, hi = persist.rows[1]!, big = persist.rows[3]!, top100 = persist.rows[4]!;
  const an = (g: string) => burn.anatomy.find((a) => a.grp === g)!;
  const st = (h: number) => burn.stay.find((s) => s.h === h)!;
  const bq = persist.burnInt[1]!;
  const rec = (y: string, group: string, h: number) => persist.reconcile.find((r) => r.y === y && r.group === group && r.h === h)!;
  const pay = (spec: string, h: number) => payoff.rows.find((r) => r.spec === spec && r.h === h)!;
  const p3 = pay("Main", 3), p3f = pay("Firm fixed effects", 3), p5 = pay("Main", 5);
  const dm = dml.find((d) => d.y === "doi" && d.h === 3)!;
  const quad = (k: string) => roic.quads.find((r) => r.quad === k)!;
  const surge = (bin: string) => payoff.surge.find((s) => s.bin === bin && s.once)!;
  const vw = crsp.sets.vw, ew = crsp.sets.ew;
  const jk = (w: string, k: string) => jkp.find((r) => r.w === w && r.key === k)!;
  const scr = (k: string) => score.screen.find((s) => s.key === k)!;
  const strat = (k: string) => score.strat.find((s) => s.key === k)!;
  const dup = (t: string) => score.dupont.find((d) => d.tic === t)!;
  const port = (label: string, key: string) => returns.port.find((r) => r.label === label && r.key === key)!.vw;
  const bt = (h: number, lag: number) => hyper.backtest.find((b) => b.h === h && b.lag === lag)!;
  const cashDrop = ml.drop.find((d) => d.block === "cash")!;
  const evI = burn.event.inv, evA = burn.event.acc;
  const band = (p: { k: number; gap: number; se: number }[]) => p.map((x) => ({ x: x.k, y: x.gap, lo: x.gap - 1.96 * x.se, hi: x.gap + 1.96 * x.se }));
  const last = <T,>(a: T[]) => a[a.length - 1]!;
  const iv = (c: { b: number; lo: number; hi: number }) => ({ v: c.b, lo: c.lo, hi: c.hi });
  const PART = [["fcfa", "Free cash flow"], ["ninv", "Net investment"], ["nwc", "Working capital"], ["sbca", "Stock pay"], ["oth", "Other, unclassified"], ["impa", "Impairments"], ["dtxa", "Deferred tax"], ["gaina", "One-off gains"]] as const;
  const SCREEN: Record<string, string> = { fcf: "Lowest free cash flow", acc: "Highest accruals", inv: "Highest net investment", dep: "Most depreciation still to come", new: "Lowest incremental ROIC", raq: "Accruals, depreciation and incremental ROIC combined" };
  const QUAD: Record<string, string> = { comp: "Compounders", trap: "Quality at risk", turn: "Improvers", low: "Low return" };
  const TEST: Record<string, [string, "pct" | "coef" | "pp"]> = {
    cashInv: ["Cash earnings persist more than reinvested earnings", "coef"], invWc: ["Reinvested earnings persist more than working capital", "coef"],
    invBurn: ["Investment-driven burn lowers the odds of staying in the top third, 1 year", "pp"], accBurn: ["Accrual-driven burn lowers the odds, 1 year", "pp"],
    burnDiff: ["The two kinds of burn differ, 1 year", "pp"], payGap: ["Net investment is followed by more income at high- than low-profit firms, 3 years", "coef"],
    payZero: ["High-profit net investment is followed by higher income, 3 years", "coef"], payHurdle: ["…and that falls short of a 10% return (one-sided)", "coef"],
    trap: ["Low incremental ROIC lowers the odds of keeping a 10% ROIC, 3 years", "pp"], surge: ["Capex above 3× depreciation precedes a lower margin, 3 years", "pp"],
    did: ["The quality premium is larger among heavy investors, value-weighted", "pct"], ewSpend: ["High-profit heavy investors lag frugal ones, equal-weighted", "pct"],
    cashProf: ["Cash-based profitability adds to accounting profitability, 1963–2025", "pct"], cashProfLate: ["…and since 2011", "pct"],
  };
  const held = holm.filter((h) => h.holm < 0.05).length;
  const link = "text-link no-underline hover:opacity-80";

  return (
    <article className="research-article mx-auto max-w-[880px] pb-16">
      <header className="border-b border-rule-strong pb-5">
        <div className="mb-3 flex flex-wrap items-center gap-3 text-[10px]">
          <span className="bg-accent px-1.5 py-0.5 font-medium uppercase tracking-[0.1em] text-bg">driver · {meta.driver}</span>
          <span className="font-tabular text-text-faint">{meta.date}</span>
          <span className="text-text-faint">·</span>
          <span className="text-text-faint">{meta.readingTime} min read</span>
          <span className="text-text-faint">·</span>
          <span className="text-text-faint">{site.name}</span>
        </div>
        <h1 className="text-[26px] leading-[1.15] text-text">{meta.title}</h1>
        <p className="mt-2 text-[14px] leading-snug text-text-dim">Earnings persistence, incremental returns and the AI capex cycle</p>
        <p className="mt-3 text-[10px] text-text-faint">Revised 28 December 2026. The first version overstated how quickly working capital fades and how well accruals work as a screen. <a href="#revision" className={link}>What changed</a></p>
      </header>

      <SummaryBox items={meta.summary} />

      <P>
        Asking whether a cash-burning company is still a quality company mixes two questions. Will the profits it already earns last? And will the money it is
        spending now earn its keep? The accounting record since 2010 gives a fairly clear answer to the first and a much weaker one to the second.
      </P>
      <Figure n={1} title="How much of each part of this year's earnings is still there next year" source={`${SEC}; ${CALC}. Coefficients from equation 2 with industry × year fixed effects and 95% intervals, fiscal ${persist.y0}–${persist.y1}; ${all.n.toLocaleString()} firm-years, of which ${hi.n.toLocaleString()} high-profit. 1.00 means a dollar this year goes with a dollar next year. Amortization (${f(all.ama.b, 2)}), a recurring charge, is omitted from the chart.`}>
        <Forest xLabel="next year's earnings per $1 this year" labelWidth={140}
          series={[{ name: "All firms", color: AMBER }, { name: "High-profit firms", color: CYAN }]}
          rows={PART.map(([k, l]) => ({ label: l, pts: [iv(all[k]), iv(hi[k])] }))} />
      </Figure>

      {/* 01 */}
      <Section n="01" title="Where the cash went" />
      <P>
        Over the twelve months to the {quarter(H.q)}, Microsoft, Alphabet, Amazon, Meta and Oracle earned <Em>{usd(H.op)}</Em> of operating income, a record. Their
        combined free cash flow was <Em>{usd(H.fcf)}</Em>, down from {usd(H.peak)} at the peak in the {quarter(H.peakQ)}. Only two of the five, Amazon and
        Oracle, are actually burning cash. The other three still generate it, but less than a year ago.
      </P>
      <Figure n={2} title="Five hyperscalers combined: operating income, capex and free cash flow, trailing 12 months ($bn)" source={`${SEC}; ${CALC}. Oracle's fiscal quarters are matched to the nearest calendar quarter. Capex is cash purchases of property and equipment and excludes finance leases.`}>
        <LineChart
          series={[
            { name: "Operating income", color: CYAN, data: hyper.series.map((s) => ({ date: s.date, value: s.op })) },
            { name: "Capex", color: DIM, data: hyper.series.map((s) => ({ date: s.date, value: s.capex })) },
            { name: "Free cash flow", color: AMBER, data: hyper.series.map((s) => ({ date: s.date, value: s.fcf })) },
          ]}
          zeroLine decimalsLeft={0} yLabelLeft="$bn"
        />
      </Figure>
      <P>
        Most quality measures miss this, because capital spending reaches the income statement only as depreciation, spread over years. The gap between net income (NI) and free
        cash flow (FCF, operating cash flow minus capex) splits into two accounting terms:
      </P>
      <TeXBlock eq="1">{"\\mathrm{NI}-\\mathrm{FCF}=\\underbrace{(\\mathrm{capex}-\\mathrm{Dep})}_{\\text{net investment}}+\\underbrace{(\\mathrm{NI}-\\mathrm{CFO}+\\mathrm{Dep})}_{\\text{accruals}}"}</TeXBlock>
      <P>
        Dep is depreciation of property and equipment. Accruals are a mixture: growth in receivables and inventory less payables, but also stock pay, deferred tax,
        impairments, amortization and one-off gains. Working capital explains only 17% of their variation, so I keep the parts separate.
      </P>
      <P>
        The sample is {persist.n.toLocaleString()} firm-years from {persist.firms.toLocaleString()} non-financial, non-utility companies, including those later acquired or
        delisted. <Em>High-profit</Em> means the top third of operating income over assets in that year. A <Em>burn</Em> is negative free cash flow, and it is
        investment-driven when net investment is the larger term.
      </P>
      <Table head={<><Th>High-profit firms</Th><Th r>Firm-years</Th><Th r>Op. income</Th><Th r>Capex</Th><Th r>Net inv.</Th><Th r>Working cap.</Th><Th r>Other accruals</Th><Th r>FCF</Th></>}>
        {([["cash", "Generating cash"], ["inv", "Burn: investment"], ["wc", "Burn: working capital"], ["oth", "Burn: other accruals"]] as const).map(([k, l]) => {
          const a = an(k);
          return <Tr key={k}><Td>{l}</Td><Td r>{a.n.toLocaleString()}</Td><Td r>{f(a.op)}</Td><Td r>{f(a.cx)}</Td><Td r>{f(a.ninv)}</Td><Td r>{f(a.nwc)}</Td><Td r>{f(a.nonwc)}</Td><Td r>{f(a.fcfa)}</Td></Tr>;
        })}
      </Table>
      <Cap>Table 1. Medians, % of average assets; medians do not add across a row. Source: {SEC}; {CALC}.</Cap>
      <P>
        Three companies show the difference. Air Products in fiscal 2024 earned $3.9bn and burned $3.2bn, because it spent $6.8bn on plants against $1.4bn of
        depreciation. Avnet in fiscal 2023 earned $0.8bn and burned $0.9bn while spending under $0.2bn on capex; the money went into $1.7bn of working capital. Netflix in 2019 earned
        $1.9bn and burned $3.1bn on content, which runs through operating cash flow and lands in the third group.
      </P>
      <Table head={<><Th>% of average assets</Th><Th r>Net income</Th><Th r>Net inv.</Th><Th r>Accruals</Th><Th r>of which stock pay</Th><Th r>of which deferred tax</Th><Th r>FCF</Th><Th r>Op. income</Th><Th r>Top third?</Th></>}>
        {hyper.firms.flatMap((x) => ([["then", "3 years ago"], ["now", "now"]] as const).map(([k, l]) => {
          const v = x[k];
          return <Tr key={x.tic + k}><Td dim={k === "then"}>{x.tic}, {l}</Td>{[v.ni, v.ninv, v.acc, v.sbc, v.dtx].map((c, i) => <Td r key={i} dim={k === "then"}>{f(c)}</Td>)}<Td r dim={k === "then"}><span className={v.fcf < 0 ? "text-neg" : ""}>{f(v.fcf)}</span></Td><Td r dim={k === "then"}>{f(v.op)}</Td><Td r dim={k === "then"}>{v.top ? "yes" : "no"}</Td></Tr>;
        }))}
      </Table>
      <Cap>Table 2. Equation 1 applied to the five spenders: net income − net investment − accruals = free cash flow. Trailing 12 months to September 2026 (Oracle: November) and three years earlier. Microsoft&apos;s and Alphabet&apos;s earlier depreciation is interpolated between annual figures. Source: {SEC}; {CALC}.</Cap>
      <P>
        At all five the change is mostly net investment. Accruals are negative at Microsoft, Meta and Oracle, which usually means profits are backed by cash (at Oracle, customers paying in
        advance helped), and slightly positive at Amazon. Alphabet is the exception. Its accruals swung to {sg(hf("GOOGL").now.acc)}% of assets largely because reported profit includes about $127bn of
        gains on securities over nine months. Those are the kind of earnings that Figure 1 says do not repeat.
      </P>

      {/* 02 */}
      <Section n="02" title="Do the existing profits last?" />
      <P>Sloan (1996) showed that the cash part of earnings persists and the accrual part fades. I run the same test on a finer split:</P>
      <TeXBlock eq="2">{"\\mathrm{NI}_{i,t+1}=\\beta_{1}\\,\\mathrm{FCF}_{i,t}+\\beta_{2}\\,\\mathrm{NetInv}_{i,t}+\\textstyle\\sum_k\\beta_{k}\\,\\mathrm{Accrual}_{k,i,t}+\\alpha_{\\text{industry}\\times\\text{year}}+\\varepsilon_{i,t+1}"}</TeXBlock>
      <P>
        Each year&apos;s figures are divided by that year&apos;s average assets. A dollar of free cash flow carries <Em>{f(all.fcfa.b, 2)}</Em> into next year, a dollar of net investment <Em>{f(all.ninv.b, 2)}</Em> and
        a dollar of working capital <Em>{f(all.nwc.b, 2)}</Em>. These are steps, not a cliff. What really fades is the rest: deferred tax ({f(all.dtxa.b, 2)}), impairments ({f(all.impa.b, 2)}) and
        one-off gains ({f(all.gaina.b, 2)}).
      </P>
      <Table head={<><Th>Sample</Th><Th r>n</Th><Th r>FCF</Th><Th r>Net inv.</Th><Th r>Working cap.</Th><Th r>FCF − net inv.</Th><Th r>Net inv. − working cap.</Th></>}>
        {persist.rows.map((r) => (
          <Tr key={r.label}><Td>{r.label}</Td><Td r dim>{r.n.toLocaleString()}</Td><Td r>{f(r.fcfa.b, 2)}</Td><Td r>{f(r.ninv.b, 2)}</Td><Td r>{f(r.nwc.b, 2)}</Td><Td r><CI c={r.fcfVinv} /></Td><Td r><CI c={r.invVnwc} /></Td></Tr>
        ))}
      </Table>
      <Cap>Table 3. Persistence by sample, one year ahead unless stated, with 95% intervals for the differences. Standard errors clustered by firm and year; intervals use t(14) or fewer degrees of freedom. Source: {SEC}; {CALC}.</Cap>
      <P>
        Reinvested earnings are therefore nearly as durable as cash for the typical firm, though not quite. The shortfall is widest where it matters most today: among the 100 largest firms, {f(top100.fcfa.b, 2)}{" "}
        against {f(top100.ninv.b, 2)}. The advantage over working capital is less dependable, and among high-profit firms with over $1bn of assets it vanishes ({f(big.ninv.b, 2)} against {f(big.nwc.b, 2)}).
      </P>
      <P>
        <Em>How this fits earlier work.</Em> Because net income is the sum of the parts, equation 2 can be rewritten as
      </P>
      <TeXBlock eq="3">{"\\mathrm{NI}_{t+1}=\\beta_1\\mathrm{NI}_t+(\\beta_2-\\beta_1)\\,\\mathrm{NetInv}_t+\\textstyle\\sum_k(\\beta_k-\\beta_1)\\,\\mathrm{Accrual}_{k,t}"}</TeXBlock>
      <P>
        Asking whether reinvested earnings persist is the same as asking whether investment predicts lower profit once current profit is held fixed. Fairfield, Whisenant and Yohn (2003a) found
        that it does: growth in long-term operating assets lowers next year&apos;s return on assets as much as accruals do. My data agree. Among high-profit firms, a dollar of net investment goes with
        an operating return on assets {f(Math.abs(rec("Operating return on assets", "high", 1).ninv.b), 2)} lower a year later, against {f(Math.abs(rec("Operating return on assets", "high", 1).nwc.b), 2)} for working capital.
      </P>
      <P>
        Their companion paper (2003b) explains why: most of the effect sits in the denominator. Measured in dollars rather than returns, high-profit firms&apos; net investment is followed by almost no change
        in operating income ({sg(rec("Operating income, dollars", "high", 1).ninv.b, 2)}), while working capital is still followed by a decline ({sg(rec("Operating income, dollars", "high", 1).nwc.b, 2)}). The profits last.
        The assets grow faster than they do.
      </P>
      <P>
        <Em>Burners specifically.</Em> Across all firms, a dollar of earnings is equally persistent whether or not the firm burns cash. Among high-profit firms it is not. Net investment carries{" "}
        {f(bq.ninv.burn.b, 2)} at burners against {f(bq.ninv.cash.b, 2)} at the rest (difference {sg(bq.ninv.diff.b, 2)}, p = {pv(bq.ninv.diff.p)}). A good company that spends more than it takes in has less durable earnings than
        one that invests within its means.
      </P>
      <Table head={<><Th>Still in the top third?</Th><Th r>Raw: cash generators</Th><Th r>Raw: investment burners</Th><Th r>Raw: accrual burners</Th><Th r>Investment burn, controlled</Th><Th r>Accrual burn, controlled</Th><Th r>Difference</Th></>}>
        {burn.stay.map((s) => {
          const w = (s.raw.wc * s.cnt.wc + s.raw.oth * s.cnt.oth) / (s.cnt.wc + s.cnt.oth);
          return <Tr key={s.h}><Td>{s.h} year{s.h > 1 ? "s" : ""} later</Td><Td r>{f(s.raw.cash, 0)}%</Td><Td r>{f(s.raw.inv, 0)}%</Td><Td r>{f(w, 0)}%</Td><Td r><CI c={s.two.inv} k={100} d={0} /></Td><Td r><CI c={s.two.acc} k={100} d={0} /></Td><Td r><CI c={s.two.diff} k={100} d={0} /></Td></Tr>;
        })}
      </Table>
      <Cap>Table 4. Share of high-profit firms still in the top third among those still filing, and the change in that probability in percentage points relative to similar firms with positive free cash flow. Controls: current and prior profitability, size, growth, payout, leverage, capital intensity and R&amp;D. At three years there are {st(3).cnt.inv} investment burners and {st(3).cnt.wc + st(3).cnt.oth} accrual burners. Source: {SEC}; {CALC}.</Cap>
      <P>
        Three years after an investment-driven burn, about half of these companies are still in the top third, against {f(st(3).raw.cash, 0)}% of cash generators. Much of that gap
        reflects lower starting profitability and faster growth. After controls the penalty is {pts(st(3).two.inv.b)} points, but the interval runs from a loss of {pts(st(3).two.inv.lo)} points to a gain of{" "}
        {pts(st(3).two.inv.hi)}. That is not evidence of no effect: I cannot rule out a 10-point penalty (equivalence test, p = {pv(st(3).tost.b_inv[1]!.p)}).
        Nor can I show that the two kinds of burn differ (p = {pv(st(3).two.diff.p)}).
      </P>
      <Figure n={3} title="Return on assets after a first cash burn, relative to matched high-profit firms (percentage points)" source={`${SEC}; ${CALC}. Three nearest neighbours on profitability, size and growth. Whiskers are 95% intervals. Investment-driven: ${evI.path.map((p) => p.n).join(", ")} firms from year −1 to 5; accrual-driven: ${evA.path.map((p) => p.n).join(", ")}. Year 0 is the burn year, set to zero.`}>
        <XYLine dots xLabel="years from first burn" yLabel="pp of assets"
          series={[{ name: "Investment-driven", color: CYAN, pts: band(evI.path) }, { name: "Accrual-driven", color: NEG, pts: band(evA.path) }]} />
      </Figure>
      <P>
        Figure 3 makes the same point. Both groups lose return on assets and neither has recovered by year five, when investment burners are still {f(Math.abs(last(evI.path).gap))} points behind their matches on
        a sample of only {last(evI.path).n}.
      </P>
      <Takeaway>
        Splitting the gap tells you which earnings will repeat: free cash flow and reinvested profit mostly do, one-offs and tax items do not. It does not make a cash burn harmless.
        High-profit burners of either kind have been more likely to slip the year after, and beyond that the data are too thin to clear them.
      </Takeaway>

      {/* 03 */}
      <Section n="03" title="Does the new money earn its keep?" />
      <P>
        Durable old profits say nothing about new spending. So I regress the change in operating income over the next three years, in dollars per dollar of starting assets, on net investment. This is a{" "}
        <Em>conditional association</Em>, not a causal return: firms invest when they expect growth, and I do not observe what would have happened otherwise. Zero is also the wrong benchmark. Capital has a cost, so I test against a 10% pre-tax hurdle.
      </P>
      <Table head={<><Th>Later operating income per $1 of net investment</Th><Th r>Low profit</Th><Th r>Middle</Th><Th r>High profit</Th><Th r>High profit vs. 10%, p</Th><Th r>High − low</Th></>}>
        {payoff.rows.map((m) => (
          <Tr key={m.spec + m.h}><Td>{m.spec}, {m.h}y</Td><Td r><E b={m.q1.b} t={m.q1.t} d={2} /></Td><Td r><E b={m.q2.b} t={m.q2.t} d={2} /></Td><Td r><CI c={m.q3} /></Td><Td r>{pv(m.hurdle.q3)}</Td><Td r><E b={m.gap.b} t={m.gap.t} d={2} /></Td></Tr>
        ))}
      </Table>
      <Cap>Table 5. t-statistics in parentheses, 95% intervals in brackets. The hurdle test is one-sided: a small p-value means the association falls short of 10 cents. Controls: current and prior profitability, accruals, size and growth. Source: {SEC}; {CALC}.</Cap>
      <P>
        Quality does matter here. Three years after a low-profit firm spends an extra dollar, its operating income is {cents(p3.q1.b)} lower than at comparable firms. For high-profit firms the figure is{" "}
        <Em>{sg(p3.q3.b, 2)}</Em>, and the {cents(p3.gap.b)} between them is significant (t = {f(p3.gap.t)}; {f(p3f.gap.t)} with firm fixed effects). It is gone by year five (t = {f(p5.gap.t)}).
      </P>
      <P>
        For good companies, then, <Em>I cannot detect a gain, and I cannot rule out a decent one</Em>. The interval stretches from a loss of {cents(p3.q3.lo)} to a gain of {cents(p3.q3.hi)}, and the test could reliably have found only an effect of about{" "}
        {cents(p3.q3.mde)} or more. A 10% return cannot be rejected at three years (p = {pv(p3.hurdle.q3)}), though it can at one (p = {pv(pay("Main", 1).hurdle.q3)}), when many assets are still being installed. Double machine learning (Chernozhukov et al., 2018) gives the same answer: {sg(dm.b, 2)}, between {f(dm.lo, 2)} and {f(dm.hi, 2)}.
      </P>
      <P>
        <Em>Old returns and new returns.</Em> A company can report a high return on invested capital (ROIC) while earning little on what it has added lately. Table 6 sorts firms on both: ROIC three years ago, and the extra after-tax profit
        since then divided by the extra capital.
      </P>
      <Table head={<><Th>Group</Th><Th r>Share of firms</Th><Th r>ROIC 3 years ago</Th><Th r>Incremental ROIC</Th><Th r>ROIC now</Th><Th r>ROIC 3 years later</Th><Th r>Above 10% later</Th></>}>
        {roic.quads.map((r) => (
          <Tr key={r.quad}><Td>{QUAD[r.quad]}</Td><Td r>{f(r.share, 0)}%</Td><Td r>{f(r.roic0, 0)}%</Td><Td r>{f(r.roiic, 0)}%</Td><Td r>{f(r.roic, 0)}%</Td><Td r>{f(r.roic3, 0)}%</Td><Td r>{f(r.good, 0)}%</Td></Tr>
        ))}
      </Table>
      <Cap>Table 6. Split at 10% on each measure; medians. Covers the {f(roic.defined, 0)}% of firm-years since 2013 in which invested capital grew at least 15% over three years. After tax at a flat 21%. Source: {SEC}; {CALC}.</Cap>
      <P>
        Among growing firms that started with a good ROIC, {f((100 * quad("trap").share) / (quad("trap").share + quad("comp").share), 0)}% earned less than 10% on what they added, and only {f(quad("trap").good, 0)}% of those cleared 10% three
        years later, against {f(quad("comp").good, 0)}% of compounders. Most of that is already visible in current ROIC. Once current and past ROIC are held fixed, a low incremental return lowers the odds of staying above 10% by{" "}
        {pts(roic.test.both.keep.b)} points (p = {pv(roic.test.both.keep.p)}), which does not survive the correction in Table 11.
      </P>
      <P>
        On this measure the hyperscalers are not yet at risk, with one exception. Incremental ROIC is about {hf("META").roiic}% at Meta, {hf("AMZN").roiic}% at Amazon, {hf("GOOGL").roiic}% at Alphabet and{" "}
        {hf("MSFT").roiic}% at Microsoft, though the last two earned {hf("GOOGL").roic0}% and {hf("MSFT").roic0}% on all their capital three years ago. Oracle&apos;s is {hf("ORCL").roiic}%. A good part of the
        new capital is still under construction and earns nothing yet, so these figures may improve. They also carry little of the depreciation to come.
      </P>
      <P>
        <Em>The depreciation already on its way.</Em> Each quarter&apos;s capex <TeX>{"K_v"}</TeX> is written off in equal parts over a life of <TeX>{"L"}</TeX> years, starting <TeX>{"\\ell"}</TeX> after it is paid because equipment has to be installed first:
      </P>
      <TeXBlock eq="4">{"D_t=\\sum_{v}\\frac{K_v}{L}\\;\\mathbf{1}\\{\\,0\\le t-v-\\ell<L\\,\\}"}</TeXBlock>
      <P>
        I use each company&apos;s actual quarterly capex, a six-month lag, and the average life that reproduces the depreciation it reports today. Holding capex flat, combined depreciation goes from {usd(H.dep)} to about{" "}
        <Em>{usd(H.dep3)}</Em> in three years ({usd(H.dep3s["0"])} with no lag, {usd(H.dep3s["4"])} with a year). Run on past data, the method came out {Math.abs(bt(3, 2).flat_bias)}% too low on average three years ahead, against {Math.abs(bt(3, 2).old_bias)}% for the simpler
        formula in the first version. Its typical miss was still {bt(3, 2).flat_mae}%, and {bt(3, 2).known_mae}% even when later capex is known, so read these as scenarios.
      </P>
      <Table head={<><Th>$bn, trailing 12 months</Th><Th r>Capex</Th><Th r>Depr.</Th><Th r>Implied life</Th><Th r>Depr. in 3y</Th><Th r>Sales growth to hold margin</Th><Th r>Sales growth now</Th><Th r>Margin effect, growth as now</Th><Th r>Margin effect, no growth</Th></>}>
        {hyper.firms.map((x) => (
          <Tr key={x.tic}><Td>{x.tic}</Td><Td r>{f(x.capex, 0)}</Td><Td r>{f(x.dep, 0)}</Td><Td r>{f(x.life)}y</Td><Td r>{f(x.dep3, 0)}</Td><Td r>{f(x.need3, 0)}%</Td><Td r>{f(x.revg, 0)}%</Td><Td r>{sg(x.dmg)}</Td><Td r dim>{sg(x.dm0)}</Td></Tr>
        ))}
      </Table>
      <Cap>Table 7. Capex held flat. Margin effects are percentage points of operating margin from depreciation alone, all other costs constant as a share of sales. Implied life blends servers (two to six years in the filings) with buildings (up to 40). Source: {SEC}; {CALC}.</Cap>
      <Figure n={4} title="Try it: depreciation and margin under your own assumptions" source={`${SEC}; ${CALC}. Equation 4 with a six-month lag. The life setting applies to assets bought from today; existing assets keep their implied life.`}>
        <CapexScenario lag={H.lag} firms={hyper.firms.map((x) => ({ tic: x.tic, rev: x.rev, dep: x.dep, revg: x.revg, om: x.om, cap: x.cap, pre: x.pre, full: x.full, life: x.life }))} />
      </Figure>
      <P>
        No company&apos;s sales are growing fast enough to absorb this without help from other costs. If growth continues at the latest rate for three years, the drag is modest at Meta ({f(Math.abs(hf("META").dmg))} points) and Alphabet ({f(Math.abs(hf("GOOGL").dmg))}) and
        severe at Oracle ({f(Math.abs(hf("ORCL").dmg), 0)}), whose capex exceeds its revenue. That concerns margins, not dollar profits, which can still rise.
      </P>
      <P>
        Past surges point the same way without proving it. Counting each large high-profit firm once, those spending over three times depreciation saw their median margin fall {f(Math.abs(surge("≥ 3×").dom))} points in three years, against{" "}
        {f(Math.abs(surge("1–1.5×").dom))} at 1–1.5 times. Depreciation accounts for only {f(surge("≥ 3×").ddar)} of that and the rest is not explained by it. There are {surge("≥ 3×").firms} such firms, and after controls the extra decline is {f(100 * Math.abs(payoff.surgeReg.b))} points (p = {pv(payoff.surgeReg.p)}).
      </P>

      {/* 04 */}
      <Section n="04" title="What investors can use" />
      <P>
        <Em>Does the market pay for quality that spends?</Em> In CRSP portfolios since 1963, the premium for high over low profitability is {f(vw.spreads.premHi.full.m)}% a year among the heaviest investors
        (t = {f(vw.spreads.premHi.full.t)}). Figure 5 shows one strong corner rather than a trend: nothing in the other four groups is significant, and the gap between the extremes is borderline (t = {f(vw.spreads.did.full.t)}).
      </P>
      <Figure n={5} title="Quality premium by investment quintile, 1963–2026 (% per year, value-weighted)" source={`${KF}; ${CALC}. High minus low operating profitability within each quintile of total asset growth, which includes acquisitions. Tags are Newey-West t-statistics.`}>
        <BarH unit="%" decimals={1} labelWidth={120} rows={vw.premByInv.map((p, i) => ({ label: ["Most frugal", "2", "3", "4", "Heaviest"][i]!, value: p.m, tag: `t = ${f(p.t)}`, faint: Math.abs(p.t) < 2 }))} />
      </Figure>
      <P>
        The premium is large there because low-profit spenders do so badly, not because good spenders do well. Weighted equally, high-profit heavy investors <Em>trail</Em> high-profit frugal ones by {f(Math.abs(ew.spreads.spendGood.full.m))}% a year
        (t = {f(ew.spreads.spendGood.full.t)}), mostly before 2010 ({f(ew.spreads.spendGood.late.m)}% since, t = {f(ew.spreads.spendGood.late.t)}). Weighted by size the gap is {f(Math.abs(vw.spreads.spendGood.full.m))}% and not significant.
      </P>
      <Table head={<><Th>% per year (t)</Th><Th r>VW, 1963–2025</Th><Th r>VW, since 2011</Th><Th r>EW, 1963–2025</Th><Th r>EW, since 2011</Th></>}>
        {([["op_at", "Operating profitability"], ["cop_at", "Cash-based operating profitability"], ["cop_vs_op", "Cash-based, beyond accounting-based"], ["oaccruals_at", "Low minus high accruals"], ["ppeinv_gr1a", "Low minus high growth in plant and inventory"]] as const).map(([k, l]) => (
          <Tr key={k}><Td>{l}</Td>{[jk("vw_cap", k).full, jk("vw_cap", k).late, jk("ew", k).full, jk("ew", k).late].map((c, i) => <Td r key={i}><E b={c.m} t={c.t} /></Td>)}</Tr>
        ))}
      </Table>
      <Cap>Table 8. Long-short factor returns before costs, free of survivorship bias. VW caps weights at the NYSE 80th percentile. The third row is the intercept from regressing the cash-based factor on the accounting-based one and on the market, size, value, investment and momentum. Source: {JKP}, {KF}; {CALC}.</Cap>
      <P>
        Cash-based profitability has added {f(jk("vw_cap", "cop_vs_op").full.m)}% a year to the accounting version over six decades (Ball et al., 2016), but {f(jk("vw_cap", "cop_vs_op").late.m)}% since 2011 (t = {f(jk("vw_cap", "cop_vs_op").late.t)}). The accrual premium has also faded.
        Nothing here says that separating good burns from bad ones earns an excess return today.
      </P>
      <P>
        <Em>Which screen works?</Em> Take the top third of firms on the six-term quality score from <Link href="/research/2026-04-15-profit-dupont" className={link}>Three Roads to ROE</Link>, drop the worst tenth each year on one extra measure,
        and see what became of the dropped names. A useful screen removes firms that go on to slip.
      </P>
      <Table head={<><Th>Drop the worst tenth on</Th><Th r>Dropped: still top third</Th><Th r>Kept: still top third</Th><Th r>Difference, pp</Th><Th r>With controls, pp</Th></>}>
        {score.screen.map((s) => (
          <Tr key={s.key}><Td>{SCREEN[s.key]}</Td><Td r>{f(s.stay, 0)}%</Td><Td r>{f(s.kept, 0)}%</Td><Td r><E b={100 * s.diff.b} t={s.diff.t} /></Td><Td r><E b={100 * s.ctl.b} t={s.ctl.t} /></Td></Tr>
        ))}
      </Table>
      <Cap>Table 9. Share in the top third on operating profitability three years later, fiscal 2013–2022. Controls: current and prior profitability, size and growth. Source: {SEC}; {CALC}.</Cap>
      <P>
        Plain free cash flow wins. The names it drops stay in the top third {f(scr("fcf").stay, 0)}% of the time, against {f(scr("acc").stay, 0)}% for the accrual screen and {f(scr("inv").stay, 0)}% for high net investment, the same as
        the names it keeps. Adding free cash flow to the score lifts its rank correlation with later profitability from {f(strat("base").ic, 2)} to {f(strat("fcf").ic, 2)}. My more elaborate version, with accruals, depreciation still to come
        and incremental ROIC at equal weights fixed in advance, lowers it to {f(strat("adj").ic, 2)}. Among the {score.dupontN} companies scored in that article, it would move Texas Instruments from {dup("TXN").r0}th to {dup("TXN").r1}st and Microsoft from{" "}
        {dup("MSFT").r0}rd to {dup("MSFT").r1}th; on this evidence the simple term is the one to add.
      </P>
      <P><Em>Who is paying for the AI build?</Em> Free cash flow understates the commitment. Much of it sits outside capex.</P>
      <Table head={<><Th>$bn</Th><Th r>Operating cash flow</Th><Th r>Capex</Th><Th r>FCF</Th><Th r>Not yet in service</Th><Th r>Capex not yet paid</Th><Th r>Leases signed, not started</Th></>}>
        {hyper.firms.map((x) => (
          <Tr key={x.tic}><Td>{x.tic}</Td><Td r>{f(x.cfo, 0)}</Td><Td r>{f(x.capex, 0)}</Td><Td r>{f(x.fcf, 0)}</Td><Td r>{f(x.filed.cip, 0)}</Td><Td r>{f(x.filed.unpaid, 0)}</Td><Td r>{f(x.filed.later, 0)}</Td></Tr>
        ))}
      </Table>
      <Cap>Table 10. Flows are trailing 12 months. The last three columns come from the notes to the latest 10-Q, or the 10-K where the quarterly report omits them (Amazon&apos;s assets not in service: December 2025). A dash means I did not find the figure. Source: company filings; {CALC}.</Cap>
      <P>
        Leases signed but not started come to about <Em>${(H.later / 1000).toFixed(1)}tn</Em>, close to two years of current capex, and none of it is on a balance sheet. Oracle is furthest along. In the six months to November it raised $29.8bn by issuing
        stock and $10bn in notes, and $11.9bn of its $29.5bn of operating cash flow was customer prepayments. Its filing classes $13.3bn of prepayments as refundable. Cash flow that depends on customers paying early is weaker than it looks.
      </P>
      <P>
        <Em>Scorecard.</Em> Table 11 lists the {holm.length} headline tests, with p-values adjusted for the number of tests by Holm&apos;s method. I chose them after exploring the data, so the adjustment is a floor on the doubt, not a full accounting.
      </P>
      <Table head={<><Th>Claim</Th><Th r>Effect [95%]</Th><Th r>p</Th><Th r>Adjusted p</Th><Th r>Verdict</Th></>}>
        {holm.map((h) => {
          const [l, u] = TEST[h.key]!;
          const k = u === "pp" ? 100 : 1, d = u === "coef" ? 2 : 1;
          return <Tr key={h.key}><Td>{l}</Td><Td r><CI c={h} k={k} d={d} />{u === "coef" ? "" : u === "pp" ? " pp" : " %"}</Td><Td r>{pv(h.p)}</Td><Td r>{pv(h.holm)}</Td><Td r><span className={h.holm < 0.05 ? "text-pos" : "text-text-faint"}>{h.holm < 0.05 ? "holds" : h.p < 0.05 ? "suggestive" : "not shown"}</span></Td></Tr>;
        })}
      </Table>
      <Cap>Table 11. {held} of {holm.length} hold after adjustment. For the 10% test the effect shown is the distance from the hurdle. &quot;Not shown&quot; means not established, not disproved. Source: {CALC}.</Cap>
      <ul className="mb-4 space-y-2 font-mono text-[13px] leading-[22px] text-text">
        {[
          <><Em>Add free cash flow to a quality score, then ask why it is low.</Em> The simple screen does the sorting. The split in equation 1 tells you what you own.</>,
          <><Em>Discount one-offs first.</Em> Securities gains, deferred tax and write-downs fade much faster than receivables or reinvested profit.</>,
          <><Em>Judge new capital separately.</Em> Compare incremental ROIC with a hurdle rate, not with the company&apos;s own average.</>,
          <><Em>Be strict with weak companies.</Em> Heavy spending by low-profit firms has been followed by lower income and poor returns.</>,
          <><Em>Restate margins for depreciation to come.</Em> For the five hyperscalers that is roughly {usd(H.dep3 - H.dep)} a year of extra expense by year three, at flat capex.</>,
        ].map((t, i) => (
          <li key={i} className="flex gap-2"><span className="text-accent">→</span><span>{t}</span></li>
        ))}
      </ul>
      <P>
        Is quality still quality? The existing business usually is. A company&apos;s current earnings hold up nearly as well when they are reinvested as when they are paid out in cash. But the record does not show that the new money earns its cost, and
        good companies that outspend their cash flow have been more likely to slip the following year. Nothing in the sample is as large as {usd(H.capex)} of capex a year from five firms, so the averages are a starting point, not a forecast.
      </P>
      <P>
        Two things would change my view for the worse: accruals rising at the hyperscalers through customer financing or slower collections, and incremental ROIC falling below 10% at more of them as assets under construction come into service. See also{" "}
        <Link href="/research/2026-09-16-ai-crowding" className={link}>Factor or Crowd?</Link> for how concentrated the exposure already is.
      </P>

      {/* A */}
      <Section n="A" title="Appendix: robustness, definitions and limitations" />
      <div id="revision" className="my-5 scroll-mt-20 border border-rule px-4 py-3 font-mono text-[11px] leading-[18px] text-text-dim">
        <div className="section-label mb-1.5 text-accent">what changed on 28 December 2026</div>
        <p>
          The first version reported that &quot;working-capital accruals&quot; persist at 0.45. That figure mixed working capital with deferred tax, impairments, stock pay and one-off gains. Measured from the cash flow statement, working capital persists at {f(all.nwc.b, 2)}. Four things are different.
          (1) Reinvested earnings are slightly less persistent than cash earnings, not equally so. (2) The three-year penalty for accrual-driven burns is no longer significant at 5%, and the two kinds of burn cannot be told apart. (3) A free-cash-flow screen works better than an accrual screen; I had recommended the reverse.
          (4) The depreciation forecast now uses actual capex by quarter. A return result based only on companies listed today was removed from the main text.
        </p>
      </div>
      <Figure n={6} title="Two key estimates under other definitions and samples" source={`${SEC}; ${CALC}. 95% intervals. Dropping any single year moves the persistence gap between ${f(robust.loo.gapLo, 2)} and ${f(robust.loo.gapHi, 2)} and the high-profit payoff between ${f(robust.loo.payLo, 2)} and ${f(robust.loo.payHi, 2)}. The 2020-onward payoff rests on three annual clusters. Rows with one dot are changes that affect only the payoff test.`}>
        <Forest labelWidth={215} rowHeight={28} refs={[{ x: 0, label: "0" }]} xLabel="coefficient"
          series={[{ name: "Persistence: net investment − working capital", color: AMBER }, { name: "Payoff: high-profit net investment, 3 years", color: CYAN }]}
          rows={robust.rows.map((r) => ({ label: r.label, group: r.group, pts: [r.label !== "Base case" && r.gap.b === robust.rows[0]!.gap.b ? null : iv(r.gap), iv(r.pay)] }))} />
      </Figure>
      <p className="mb-5 font-mono text-[11px] leading-[18px] text-text-dim">
        The persistence gap reverses when R&amp;D is treated as investment ({f(robust.rows.find((r) => r.label === "Plus capitalized R&D")!.gap.b, 2)}) and is not significant after 2020 or with gross profitability as the quality measure. The payoff estimate is not significantly above zero in any version.
      </p>
      <Figure n={7} title="Change in operating profitability over three years, by starting free cash flow (percentage points)" source={`${SEC}; ${CALC}. High-profit firms, net of industry × year effects and the controls in Table 4. Whiskers are 95% intervals without clustering.`}>
        <XYLine dots xLabel="free cash flow, % of assets" yLabel="pp of assets" xSuffix="%"
          series={[true, false].map((h) => ({ name: h ? "Above-median net investment" : "Below-median net investment", color: h ? CYAN : DIM, pts: burn.dist.filter((d) => d.hi === h).map((d) => ({ x: d.x, y: d.y, lo: d.y - 1.96 * d.se, hi: d.y + 1.96 * d.se })) }))} />
      </Figure>
      <Table head={<><Th>Sample construction</Th><Th r>Firm-years</Th><Th r>Companies</Th></>}>
        {persist.build.map((b) => <Tr key={b.step}><Td>{b.step}</Td><Td r>{b.n.toLocaleString()}</Td><Td r>{b.firms.toLocaleString()}</Td></Tr>)}
      </Table>
      <Table head={<><Th>Forecasting who stays: risk fifth</Th><Th r>Firm-years</Th><Th r>Predicted to slip</Th><Th r>Slipped</Th><Th r>Median change in ROIC, pp</Th><Th r>Median change in margin, pp</Th></>}>
        {ml.risk.map((r) => <Tr key={r.q}><Td>{r.q === 1 ? "1 (safest)" : r.q === 5 ? "5 (riskiest)" : r.q}</Td><Td r>{r.n}</Td><Td r>{r.pred}%</Td><Td r>{r.real}%</Td><Td r>{sg(r.droic)}</Td><Td r>{sg(r.dom)}</Td></Tr>)}
      </Table>
      <div className="space-y-2 font-mono text-[11px] leading-[18px] text-text-dim">
        <p><span className="text-text-faint">Machine learning.</span> Logistic regression and boosted trees predict whether a high-profit firm is still in the top third three years later, in a chronological walk-forward for 2016–2022 with accounting inputs as later restated. Average yearly AUC is {f(ml.yearAuc.L_all.mean, 2)} for the logistic model and {f(ml.yearAuc.G_all.mean, 2)} for trees, against {f(ml.yearAuc.op_only.mean, 2)} for current profitability alone; Brier scores are {f(ml.brier.L, 3)}, {f(ml.brier.G, 3)} and {f(ml.brier.base, 3)} for the base rate. The table shows the logistic model. Removing all cash-flow inputs changes the trees&apos; AUC by {f(cashDrop.v, 3)}: once profitability, growth and payout are known, cash flow adds nothing to this forecast.</p>
        <p><span className="text-text-faint">Listed stocks.</span> In {returns.avgN.toLocaleString()} stocks a month from {String(returns.start).slice(0, 4)} (companies listed today, so biased towards survivors), high minus low free cash flow within quality earned {f(port("All stocks", "fcf").m)}% a year value-weighted (t = {f(port("All stocks", "fcf").t)}), but {f(port("Without the five largest", "fcf").m)}% (t = {f(port("Without the five largest", "fcf").t)}) without the five largest stocks. In Fama-MacBeth regressions with industry, size, value, momentum, beta and volatility, neither net investment, accruals nor an interaction of profitability with investment is significant.</p>
        <p><span className="text-text-faint">Definitions.</span> Net investment: capex less depreciation of property and equipment; where a filer reports only total D&amp;A, amortization of intangibles is removed. Working capital: changes in receivables, inventory, payables and other operating items from the cash flow statement. Invested capital: property, goodwill, intangibles, receivables and inventory less payables. Ratios are winsorized at 1% and 99% by year and the residual accrual is computed last, so equation 1 holds exactly for every firm. Industries are the Fama-French 49.</p>
        <p><span className="text-text-faint">Inference.</span> Standard errors are clustered by firm and year. With 11 to 15 annual clusters I use t critical values and check the key results with a wild cluster bootstrap by year (persistence gap p = {pv(persist.wild.invVnwc)}; three-year accrual penalty p = {pv(st(3).wild.b_wc)} for working capital). Three-year windows overlap; on non-overlapping windows the high-profit payoff is {payoff.nonoverlap.map((o) => sg(o.q3.b, 2)).join(", ")}.</p>
        <p><span className="text-text-faint">Limitations.</span> (1) SEC frames keep the latest filed value, so the accounts are not strictly point-in-time. (2) Exits mix acquisitions with failures. (3) Firms choose when to invest, so nothing here is causal. (4) Capex excludes finance leases. (5) Expensed R&amp;D is treated as a cost. (6) Named accrual lines explain under half of the variation in total accruals; the rest is unclassified. (7) Lives in Table 7 are implied, not disclosed. Amazon&apos;s total D&amp;A also covers media content and intangibles, so I use its property depreciation.</p>
        <p><span className="text-text-faint">References.</span> Ball, R., J. Gerakos, J. Linnainmaa &amp; V. Nikolaev (2016), “Accruals, Cash Flows, and Operating Profitability in the Cross Section of Stock Returns,” <em>JFE</em>. Chernozhukov, V. et al. (2018), “Double/Debiased Machine Learning for Treatment and Structural Parameters,” <em>Econometrics Journal</em>. Dechow, P., S. Richardson &amp; R. Sloan (2008), “The Persistence and Pricing of the Cash Component of Earnings,” <em>Journal of Accounting Research</em>. Fairfield, P., J. S. Whisenant &amp; T. L. Yohn (2003a), “Accrued Earnings and Growth: Implications for Future Profitability and Market Mispricing,” <em>The Accounting Review</em>; (2003b), “The Differential Persistence of Accruals and Cash Flows for Future Operating Income versus Future Profitability,” <em>Review of Accounting Studies</em>. Fama, E. &amp; K. French (2015), “A Five-Factor Asset Pricing Model,” <em>JFE</em>. Holm, S. (1979), “A Simple Sequentially Rejective Multiple Test Procedure,” <em>Scandinavian Journal of Statistics</em>. Jensen, T. I., B. Kelly &amp; L. H. Pedersen (2023), “Is There a Replication Crisis in Finance?,” <em>JF</em>. Richardson, S., R. Sloan, M. Soliman &amp; I. Tuna (2005), “Accrual Reliability, Earnings Persistence and Stock Prices,” <em>JAE</em>. Sloan, R. (1996), “Do Stock Prices Fully Reflect Information in Accruals and Cash Flows about Future Earnings?,” <em>The Accounting Review</em>.</p>
        <p><span className="text-text-faint">Code.</span> <Ext href={`${REPO}/quality_cash_fetch.py`}>quality_cash_fetch.py</Ext> downloads the data; <Ext href={`${REPO}/quality_cash.py`}>quality_cash.py</Ext> runs every test.</p>
        <Disclaimer />
      </div>
    </article>
  );
}
