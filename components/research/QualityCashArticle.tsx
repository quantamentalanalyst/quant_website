import Link from "next/link";
import { site } from "@/lib/site";
import type { ResearchMeta } from "@/lib/content";
import Figure from "./Figure";
import SummaryBox from "./SummaryBox";
import { TeX, TeXBlock } from "./TeX";
import LineChart from "./charts/LineChart";
import BarH from "./charts/BarH";
import XYLine from "./charts/XYLine";
import { Disclaimer } from "./Disclaimer";

import firm from "@/content/research/2026-12-27-quality-cash/data/firm.json";
import hyper from "@/content/research/2026-12-27-quality-cash/data/hyper.json";
import crsp from "@/content/research/2026-12-27-quality-cash/data/crsp.json";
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
const CALC = "author's calculations";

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
const f = (x: N, d = 1) => (x == null ? "—" : (x < 0 ? "−" : "") + Math.abs(x).toFixed(d));
const sg = (x: N, d = 1) => (x == null ? "—" : (x >= 0 ? "+" : "−") + Math.abs(x).toFixed(d));
const pv = (p: N) => (p == null ? "—" : p < 0.001 ? "< 0.001" : p.toFixed(3));
const usd = (x: N) => (x == null ? "—" : `${x < 0 ? "−" : ""}$${Math.abs(x).toFixed(0)}bn`);
const cents = (x: number) => `${Math.abs(x * 100).toFixed(0)} cents`;
/** estimate with its t-statistic; faint when |t| < 2 */
function E({ b, t, d = 1 }: { b: N; t: N; d?: number }) {
  return (
    <span className={`whitespace-nowrap font-tabular ${Math.abs(t ?? 0) >= 2 ? "text-text" : "text-text-faint"}`}>
      {sg(b, d)} <span className="text-text-faint">({f(t, 1)})</span>
    </span>
  );
}
const quarter = (q: string) => `${{ "1": "first", "2": "second", "3": "third", "4": "fourth" }[q.slice(5)]} quarter of ${q.slice(0, 4)}`;

export default function QualityCashArticle({ meta }: { meta: ResearchMeta }) {
  const H = hyper.last;
  const hf = (t: string) => hyper.firms.find((x) => x.tic === t)!;
  const pNow = firm.prev[firm.prev.length - 1]!;
  const pMinOther = Math.min(...firm.prev.slice(0, -1).map((p) => p.top));
  const avgBurn = firm.prev.reduce((a, p) => a + p.burn * p.n, 0) / firm.prev.reduce((a, p) => a + p.n, 0);
  const an = (g: string) => firm.anatomy.find((a) => a.grp === g)!;
  const per = firm.persist[0]!, perQ = firm.persist[1]!;
  const st3 = firm.stay.find((s) => s.h === 3)!;
  const mg = (fe: string, h: number) => firm.marginal.find((m) => m.fe === fe && m.h === h)!;
  const m3 = mg("Industry × year", 3), m3f = mg("Firm and industry × year", 3), m5 = mg("Industry × year", 5);
  const D = (t: string, y: string, h: number) => dml.find((d) => d.treat === t && d.y === y && d.h === h)!;
  const S = (h: number, i: number) => firm.surge.filter((s) => s.h === h)[i]!;
  const s3 = S(3, 4), sBase = S(3, 1);
  const sr = (y: string, h: number) => firm.surgeReg.find((r) => r.y === y && r.h === h)!;
  const vw = crsp.sets.vw, ew = crsp.sets.ew;
  const pr = (w: string, k: string) => returns.port.find((p) => p.w === w && p.key === k)!;
  const span = (w: string, y: string) => returns.span.find((s) => s.w === w && s.y === y)!;
  const cashDrop = ml.drop.find((d) => d.block === "cash")!;
  const evI = firm.event.inv, evA = firm.event.acc;
  const band = (p: { k: number; gap: number; se: number }[]) =>
    p.map((x) => ({ x: x.k, y: x.gap, lo: x.gap - 1.96 * x.se, hi: x.gap + 1.96 * x.se }));
  const passed = holm.filter((h) => h.holm < 0.05).length;

  const TEST: Record<string, string> = {
    persist: "Reinvested earnings persist more than working-capital accruals",
    marginal: "Net investment pays better at high-profit than at low-profit firms (3 years)",
    accrual: "Accrual-driven burn lowers the odds of staying high-quality (3 years)",
    span: "Free-cash-flow quality earns alpha over accounting quality (value-weighted)",
    did: "The quality premium is larger among heavy investors (CRSP, value-weighted)",
    surge: "Capex above 3× depreciation precedes a lower margin (3 years)",
    invest: "Investment-driven burn lowers the odds of staying high-quality (3 years)",
  };
  const SPREAD: [keyof typeof vw.spreads, string][] = [
    ["premLo", "Quality premium, frugal firms"], ["premHi", "Quality premium, heavy investors"],
    ["did", "Difference"], ["spendGood", "Heavy minus frugal, high-profit"], ["spendBad", "Heavy minus frugal, low-profit"],
  ];
  const PORT: Record<string, string> = {
    op: "High minus low operating profitability", fcf: "High minus low free cash flow",
    inFcf: "Inside quality: high minus low free cash flow", inInv: "Inside quality: high minus low net investment",
    inWc: "Inside quality: high minus low accruals",
  };
  const BLOCK: Record<string, string> = {
    profitability: "Profitability", growth: "Growth", size: "Size", payout: "Payout and leverage",
    intangibles: "R&D and stock pay", capital: "Capital intensity", cash: "Cash flow",
  };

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
      </header>

      <SummaryBox items={meta.summary} />

      {/* 01 */}
      <Section n="01" title="Record profit, no cash" />
      <P>
        Over the twelve months to the {quarter(H.q)}, Microsoft, Alphabet, Amazon, Meta and Oracle earned{" "}
        <Em>{usd(H.op)}</Em> of operating income between them, the most ever. Their combined free cash flow was{" "}
        <Em>{usd(H.fcf)}</Em>. At the peak, in the {quarter(H.peakQ)}, they earned {usd(H.opPeakQ)} and generated {usd(H.peak)} in
        cash. Capital spending accounts for the gap: it went from {usd(H.capex1)} to {usd(H.capex)} in a single year.
        Amazon and Oracle now have negative free cash flow.
      </P>
      <Figure n={1} title="Five hyperscalers combined: operating income, capex and free cash flow, trailing 12 months ($bn)" source={`${SEC}; ${CALC}. Microsoft, Alphabet, Amazon, Meta, Oracle. Oracle's fiscal quarters are matched to the nearest calendar quarter. Capex is cash purchases of property and equipment and excludes finance leases.`}>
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
        Most quality measures would not notice. Return on equity, operating margin and gross profitability all come from the
        income statement, and capital spending reaches the income statement only as depreciation, spread over years.
        The quality score I built in <Link href="/research/2026-04-15-profit-dupont" className="text-link no-underline hover:opacity-80">Three Roads to ROE</Link>{" "}
        has the same blind spot: it contains no cash-flow term at all.
      </P>
      <P>
        So the question is whether a highly profitable company that burns cash is still a quality company. My answer is that it
        depends on where the cash went. Money that went into productive assets leaves future earnings as dependable as money
        in the bank. Money that went into receivables and inventory does not. But the evidence also denies the bulls their
        favourite claim, because extra spending by good companies has not produced a measurable gain either.
      </P>

      {/* 02 */}
      <Section n="02" title="Where the cash goes: an identity" />
      <P>
        Take net income, operating cash flow (CFO), capital expenditure (capex) and depreciation and amortization (D&amp;A).
        Free cash flow (FCF) is CFO minus capex. Adding and subtracting D&amp;A splits the gap between earnings and free cash flow into two parts,
        with nothing left over:
      </P>
      <TeXBlock eq="1">{"\\mathrm{NI}-\\mathrm{FCF}=\\underbrace{(\\mathrm{NI}-\\mathrm{CFO}+\\mathrm{D\\&A})}_{\\text{working-capital accruals}}+\\underbrace{(\\mathrm{capex}-\\mathrm{D\\&A})}_{\\text{net investment}}"}</TeXBlock>
      <P>
        A profitable firm can therefore burn cash in only two ways. It can put more into fixed assets than it wears out, or it
        can book profit it has not collected. I call a firm-year <Em>quality</Em> if operating income over average assets is in the
        top third of that year&apos;s sample, and a <Em>burn</Em> if free cash flow is negative. A burn is investment-driven
        when net investment is the larger of the two parts, and accrual-driven otherwise.
      </P>
      <P>
        The sample is every non-financial, non-utility company that filed usable accounts with the SEC for fiscal {firm.y0}–{firm.y1},
        with at least $50m of assets and $25m of revenue: <Em>{firm.n.toLocaleString()} firm-years from {firm.firms.toLocaleString()} companies</Em>.
        It includes those that were later acquired or failed. {f(firm.goneShare, 0)}% of the companies are no longer in the sample by fiscal 2024,
        so the accounting tests are not limited to survivors.
      </P>
      <Table head={<><Th>Quality firms, by cash position</Th><Th r>Firm-years</Th><Th r>Assets $m</Th><Th r>Op. income</Th><Th r>CFO</Th><Th r>Capex</Th><Th r>Net inv.</Th><Th r>Accruals</Th><Th r>FCF</Th><Th r>Sales growth</Th></>}>
        {([["cash", "Generating cash"], ["invest", "Burning: investment"], ["accrual", "Burning: accruals"]] as const).map(([k, l]) => {
          const a = an(k);
          return (
            <Tr key={k}><Td>{l}</Td><Td r>{a.n.toLocaleString()}</Td><Td r>{a.assets.toLocaleString()}</Td><Td r>{f(a.op)}</Td><Td r>{f(a.cfoa)}</Td><Td r>{f(a.cx)}</Td><Td r>{f(a.ninv)}</Td><Td r>{f(a.wc)}</Td><Td r>{f(a.fcfa)}</Td><Td r>{f(a.gs)}%</Td></Tr>
          );
        })}
      </Table>
      <Cap>Table 1. Medians for firm-years in the top profitability tercile. Flow items are % of average assets. Components are medians of each column, so they do not add across rows. Source: {SEC}; {CALC}.</Cap>
      <P>
        The two kinds of burner report similar profitability and similar negative free cash flow, but they are different businesses. The investor
        collects its profit ({f(an("invest").cfoa)}% of assets in operating cash) and then spends {f(an("invest").cx)}% on plant. The accrual
        burner spends no more than an ordinary firm, but its operating cash flow is {f(an("accrual").cfoa)}% of assets, against reported operating income
        of {f(an("accrual").op)}%.
      </P>
      <P>
        Cash burn among quality firms is unusual: {f(avgBurn, 0)}% of firm-years on average, and {f(pNow.burn)}% in fiscal {pNow.year}. What is new is who has
        stopped generating cash. The ten largest earners converted {f(pNow.top, 0)}% of operating income into free cash flow in {pNow.year}, the lowest
        in the sample (the previous low was {f(pMinOther, 0)}%). Everyone else converted {f(pNow.rest, 0)}%, the second-best year on record.
      </P>
      <Figure n={2} title="Free cash flow as % of operating income: ten largest earners vs. other quality firms" source={`${SEC}; ${CALC}. Aggregate FCF over aggregate operating income within the top profitability tercile, by fiscal year. The ten largest are re-chosen every year. Fiscal 2010 is a partial XBRL phase-in year.`}>
        <LineChart
          series={[
            { name: "Ten largest earners", color: AMBER, data: firm.prev.map((p) => ({ date: `${p.year}-12-31`, value: p.top })) },
            { name: "All other quality firms", color: CYAN, data: firm.prev.map((p) => ({ date: `${p.year}-12-31`, value: p.rest })) },
          ]}
          decimalsLeft={0} yLabelLeft="%"
        />
      </Figure>

      {/* 03 */}
      <Section n="03" title="Do the earnings last?" />
      <P>
        Sloan (1996) showed that the cash part of earnings persists and the accrual part fades. I extend the test to the three
        terms in equation 1, regressing next year&apos;s return on assets on each component of this year&apos;s:
      </P>
      <TeXBlock eq="2">{"\\mathrm{NI}_{i,t+1}=\\beta_{1}\\,\\mathrm{FCF}_{i,t}+\\beta_{2}\\,\\mathrm{NetInv}_{i,t}+\\beta_{3}\\,\\mathrm{Accruals}_{i,t}+\\alpha_{\\text{industry}\\times\\text{year}}+\\varepsilon_{i,t+1}"}</TeXBlock>
      <P>
        All variables are divided by average assets. If burned cash signals weak earnings, β₂ should fall below β₁. If only uncollected profit
        is suspect, β₂ should match β₁ and β₃ should fall short.
      </P>
      <Table head={<><Th>Sample</Th><Th r>n</Th><Th r>Free cash flow</Th><Th r>Net investment</Th><Th r>Accruals</Th><Th r>FCF − net inv. (t)</Th><Th r>Net inv. − accruals (t)</Th></>}>
        {firm.persist.map((r) => (
          <Tr key={r.label}><Td>{r.label}</Td><Td r dim>{r.n.toLocaleString()}</Td><Td r>{f(r.fcfa.b, 2)}</Td><Td r>{f(r.ninv.b, 2)}</Td><Td r>{f(r.wc.b, 2)}</Td><Td r><E b={r.dInv.b} t={r.dInv.t} d={2} /></Td><Td r><E b={r.dWc.b} t={r.dWc.t} d={2} /></Td></Tr>
        ))}
      </Table>
      <Cap>Table 2. Persistence of each component of net income, one year ahead unless stated. Industry × year fixed effects (49 industries); standard errors clustered by firm and year. Source: {SEC}; {CALC}.</Cap>
      <P>
        This is the strongest result in the piece. A dollar of profit that was reinvested carries <Em>{f(per.ninv.b, 2)}</Em> into next year,
        and a dollar received as free cash flow carries {f(per.fcfa.b, 2)}. The two are statistically indistinguishable (t = {f(per.dInv.t)}).
        A dollar stuck in working capital carries {f(per.wc.b, 2)}. The pattern holds inside the quality tercile
        ({f(perQ.ninv.b, 2)}, {f(perQ.fcfa.b, 2)} and {f(perQ.wc.b, 2)}), among large firms, without oil and gas, and three and five years out.
        Net investment beats accruals in {firm.persistFM.wins} of {firm.persistFM.years} annual cross-sections.
      </P>
      <Takeaway>
        Low free cash flow is not a warning in itself. Before marking a company down, split the gap. If capex above depreciation explains it, the
        earnings have been about as durable as cash earnings. If receivables, inventory or other accruals explain it, they have not.
      </Takeaway>

      {/* 04 */}
      <Section n="04" title="Does the company stay good?" />
      <P>
        Persistence is about the average dollar. Investors care about something more specific: is this company still a top-tercile
        business in three years? The raw numbers look bad for every burner. Of quality firms generating cash, {f(st3.raw.cash, 0)}% of those still filing are
        in the top tercile three years later. For investment-driven burners it is {f(st3.raw.invest, 0)}%, and for accrual-driven burners {f(st3.raw.accrual, 0)}%.
      </P>
      <P>
        But burners are also smaller, faster-growing and less profitable to begin with, and all three predict decline. Table 3 adds controls in steps.
      </P>
      <Table head={<><Th>Change in odds of staying quality, pp</Th><Th r>1 year: investment</Th><Th r>1 year: accruals</Th><Th r>3 years: investment</Th><Th r>3 years: accruals</Th><Th r>5 years: investment</Th><Th r>5 years: accruals</Th></>}>
        {["Industry × year only", "+ starting profitability", "+ size, growth, payout, leverage, capital, R&D", "Same, counting exits as failures"].map((l, i) => (
          <Tr key={l}><Td>{l}</Td>{firm.stay.flatMap((s) => [s.m[i]!.inv, s.m[i]!.acc].map((c, j) => <Td r key={`${s.h}${j}`}><E b={100 * c.b} t={c.t} /></Td>))}</Tr>
        ))}
      </Table>
      <Cap>Table 3. Linear probability models for remaining in the top profitability tercile, relative to quality firms with positive free cash flow. t-statistics in parentheses, clustered by firm and year; faint if below 2. At three years there are {st3.cnt.invest} investment-driven and {st3.cnt.accrual} accrual-driven burns. Source: {SEC}; {CALC}.</Cap>
      <P>
        Once like is compared with like, the investment penalty at three years shrinks from {f(100 * st3.m[0]!.inv.b, 0)} to {f(100 * st3.m[2]!.inv.b, 0)} points and is no longer
        significant (t = {f(st3.m[2]!.inv.t)}). At one year a smaller penalty remains ({f(100 * firm.stay[0]!.m[2]!.inv.b, 0)} points, t = {f(firm.stay[0]!.m[2]!.inv.t)}). The three-year accrual penalty stays at {f(100 * st3.m[2]!.acc.b, 0)} points (t = {f(st3.m[2]!.acc.t)}). One caution: the difference
        between the two penalties is itself only borderline (p = {pv(st3.diff.p)}), so Table 3 alone does not prove that the two kinds of burn differ.
        It is the combination with Table 2 that makes the case.
      </P>
      <P>
        Burning cash is still not free. Figure 3 follows quality firms from their first year of negative free cash flow, each matched to three cash-generating
        firms from the same year, and the same industry where possible, with similar profitability, size and growth. Both groups lose roughly two and a half to four points of return on
        assets within two years. For investors part of that is arithmetic: the assets arrive before the income does.
      </P>
      <Figure n={3} title="Return on assets after a first cash burn, relative to matched quality firms (percentage points)" source={`${SEC}; ${CALC}. ${evI.events} investment-driven and ${evA.events} accrual-driven events, fiscal 2011–2022. Three nearest neighbours on current and prior profitability, size and sales growth. Whiskers are 95% intervals. Year 0 is the burn year, set to zero.`}>
        <XYLine dots xLabel="years from first burn" yLabel="pp of assets"
          series={[{ name: "Investment-driven", color: CYAN, pts: band(evI.path) }, { name: "Accrual-driven", color: NEG, pts: band(evA.path) }]} />
      </Figure>

      {/* 05 */}
      <Section n="05" title="What does a dollar of spending buy?" />
      <P>
        Ratios can fall simply because assets grew, so the cleaner question is about dollars. I regress the change in operating income, scaled by starting assets,
        on net investment, separately by profitability tercile. Operating income is already after depreciation, so a coefficient of zero means the new
        assets covered their own depreciation and nothing more. A coefficient of 0.10 would mean a 10% pre-tax return on top.
      </P>
      <Table head={<><Th>Extra operating income per $1 of net investment</Th><Th r>Low profit</Th><Th r>Middle</Th><Th r>High profit</Th><Th r>95% interval, high</Th><Th r>High − low</Th></>}>
        {firm.marginal.map((m) => (
          <Tr key={m.fe + m.h}><Td>{m.fe}, {m.h}y</Td><Td r><E b={m.q1.b} t={m.q1.t} d={2} /></Td><Td r><E b={m.q2.b} t={m.q2.t} d={2} /></Td><Td r><E b={m.q3.b} t={m.q3.t} d={2} /></Td><Td r dim>[{f(m.q3.lo, 2)}, {f(m.q3.hi, 2)}]</Td><Td r><E b={m.gap.b} t={m.gap.t} d={2} /></Td></Tr>
        ))}
      </Table>
      <Cap>Table 4. Controls: starting profitability, accruals, size, sales growth and tercile effects. The first three rows use industry × year fixed effects; the last three add firm fixed effects. Clustered by firm and year. Source: {SEC}; {CALC}.</Cap>
      <P>
        Quality matters here. Three years after a low-profit firm spends a dollar beyond depreciation, its operating income is {cents(m3.q1.b)}{" "}
        <em>lower</em> than that of comparable firms that did not. For high-profit firms the figure is {cents(m3.q3.b)} higher, statistically zero. The gap
        between them is large and significant (t = {f(m3.gap.t)}; {f(m3f.gap.t)} with firm fixed effects), although it fades by year five (t = {f(m5.gap.t)}).
      </P>
      <P>
        The high-profit result supports neither side of the argument. Good companies did not destroy value by spending, and they did not visibly create it. The interval, {f(m3.q3.lo, 2)} to{" "}
        {f(m3.q3.hi, 2)}, is wide enough to include a respectable 10% return, so the honest reading is &quot;not detectable&quot; rather than &quot;zero&quot;.
      </P>
      <P>
        These are linear controls, and spending is not randomly assigned. As a check I repeat the test for quality firms with <Em>double machine learning</Em>{" "}
        (Chernozhukov et al., 2018). Boosted trees predict both the outcome and net investment from {ml.drop.reduce((a, d) => a + d.k, 0) - 4} firm and industry characteristics, always on firms
        held out of training, and the effect is estimated from what remains. After three years each extra dollar of net investment changes operating income by {sg(D("ninv", "doi", 3).b, 2)}{" "}
        (interval {f(D("ninv", "doi", 3).lo, 2)} to {f(D("ninv", "doi", 3).hi, 2)}) while lowering the return on assets
        ({sg(D("ninv", "dop", 3).b, 2)}, t = {f(D("ninv", "dop", 3).t)}). The conclusion does not change: the asset base grows and the income does not keep up.
      </P>

      {/* 06 */}
      <Section n="06" title="The arithmetic of delayed depreciation" />
      <P>
        One reason spending flatters reported quality at first is timing. Suppose capex grows at a steady rate <TeX>{"g"}</TeX> and each year&apos;s spending
        is depreciated in equal parts over <TeX>{"L"}</TeX> years. Depreciation today is then the average of the past <TeX>{"L"}</TeX> years of capex, which gives
      </P>
      <TeXBlock eq="3">{"\\frac{\\text{capex}}{\\text{depreciation}}=\\frac{gL}{1-(1+g)^{-L}}"}</TeXBlock>
      <P>
        At zero growth the ratio is one: spending and expense match, and margins tell the truth. The faster capex grows, the more expense is still to come. With eight-year assets,
        10% growth gives a ratio of 1.5. The hyperscalers are at {f(Math.min(...hyper.firms.map((x) => x.kd)))}× to {f(Math.max(...hyper.firms.map((x) => x.kd)))}×.
      </P>
      <Figure n={4} title="Capex ÷ depreciation in steady growth, by asset life, and where the hyperscalers sit" source={`${SEC}; ${CALC}. Lines plot equation 3. Dots place each firm's trailing 12-month ratio on the 8-year line, which gives the steady growth rate that would produce it.`}>
        <XYLine xLabel="steady annual capex growth" yLabel="capex ÷ depreciation" xSuffix="%" yDecimals={0}
          series={hyper.curve.map((c, i) => ({ name: `${c.L}-year life`, color: [DIM, CYAN, NEG][i]!, pts: c.pts.map((p) => ({ x: p.g, y: p.v })) }))}
          marks={hyper.firms.map((x) => ({ x: x.gstar["8"], y: x.kd, label: x.tic }))} />
      </Figure>
      <P>
        The same logic gives a forecast that needs no view on AI. Hold capex flat at today&apos;s level. Existing depreciation runs off over <TeX>{"L"}</TeX> years while each
        new year of spending adds its share, so after <TeX>{"n"}</TeX> years
      </P>
      <TeXBlock eq="4">{"D_{t+n}=D_t\\left(1-\\tfrac{n}{L}\\right)+\\tfrac{n}{L}\\,K_t"}</TeXBlock>
      <Table head={<><Th>Trailing 12 months, $bn</Th><Th r>Op. income</Th><Th r>Capex</Th><Th r>Depr.</Th><Th r>FCF</Th><Th r>FCF year ago</Th><Th r>Capex ÷ depr.</Th><Th r>Depr. in 3y, flat capex</Th><Th r>Sales growth needed</Th><Th r>Sales growth now</Th></>}>
        {hyper.firms.map((x) => (
          <Tr key={x.tic}><Td>{x.tic}</Td><Td r>{f(x.op, 0)}</Td><Td r>{f(x.capex, 0)}</Td><Td r>{f(x.dep, 0)}</Td><Td r>{f(x.fcf, 0)}</Td><Td r dim>{f(x.fcf1, 0)}</Td><Td r>{f(x.kd)}×</Td><Td r>{f(x.dep3["8"], 0)}</Td><Td r>{x.need3["8"]}% <span className="text-text-faint">[{x.need3["10"]}–{x.need3["6"]}]</span></Td><Td r>{f(x.revg, 0)}%</Td></Tr>
        ))}
      </Table>
      <Cap>Table 5. &quot;Sales growth needed&quot; is the annual rate over three years that keeps depreciation constant as a share of revenue if capex stays flat, assuming 8-year average asset lives; brackets give the range for 10 and 6 years. Depreciation is of property and equipment where reported separately. Periods end September 2026 (Oracle: November). Source: {SEC}; {CALC}.</Cap>
      <P>
        Even if spending stops growing today, combined depreciation rises from {usd(H.dep)} to about <Em>{usd(H.dep3["8"])}</Em> within three years (range {usd(H.dep3["10"])} to{" "}
        {usd(H.dep3["6"])}). To hold margins on that line alone, Alphabet would need sales growth of about {hf("GOOGL").need3["8"]}% a year, against {f(hf("GOOGL").revg, 0)}% now, and Microsoft{" "}
        {hf("MSFT").need3["8"]}%, against {f(hf("MSFT").revg, 0)}%. With eight-year assets, all five are growing more slowly than the rate they need; with ten-year assets, Meta just clears it. That is a claim about margins, not about dollar
        profits. Combined operating income rose {usd(H.op - H.op1)} last year, and a 10% pre-tax return on the latest year&apos;s net investment would need roughly{" "}
        {usd((H.capex - H.dep) * 0.1)} more. The investment can pay off and still leave reported margins lower.
      </P>
      <P>
        What happened to earlier companies in this position? Table 6 groups large quality firms by the same ratio.
      </P>
      <Table head={<><Th>Capex ÷ D&amp;A</Th><Th r>Firm-years</Th><Th r>Firms</Th><Th r>Starting margin</Th><Th r>Margin change, pp</Th><Th r>of which D&amp;A, pp</Th><Th r>Margin fell</Th><Th r>Op. income</Th><Th r>Sales</Th><Th r>Still quality</Th></>}>
        {firm.surge.filter((s) => s.h === 3).map((s) => (
          <Tr key={s.bin}><Td>{s.bin}</Td><Td r>{s.n.toLocaleString()}</Td><Td r dim>{s.firms}</Td><Td r>{f(s.om0)}%</Td><Td r>{sg(s.dom)}</Td><Td r>{s.ddar >= 0 ? "−" : "+"}{Math.abs(s.ddar).toFixed(1)}</Td><Td r>{s.fall}%</Td><Td r>{f(s.oix, 2)}×</Td><Td r>{f(s.revx, 2)}×</Td><Td r>{s.stay}%</Td></Tr>
        ))}
      </Table>
      <Cap>Table 6. Quality firms with assets of at least $1bn, three years later; medians of surviving firms. &quot;Of which D&amp;A&quot; is the median change in D&amp;A as a share of sales, shown with its effect on the margin. Op. income and sales are multiples of the starting level. Source: {SEC}; {CALC}.</Cap>
      <P>
        Firms spending more than three times depreciation had grown sales by {f((s3.revx - 1) * 100, 0)}% three years later, more than any other group, yet their median operating income was{" "}
        {f(s3.oix, 2)}× the starting level. The margin fell by {f(Math.abs(s3.dom))} points, against {f(Math.abs(sBase.dom))} for firms at 1–1.5×. Only about {f(s3.ddar)} points of
        that came from depreciation. The rest came from prices, competition and the cycle, which suggests that <Em>the depreciation wall is the predictable part of the problem, not the larger part</Em>.
      </P>
      <P>
        This comparison is suggestive, not conclusive. There are only {s3.firms} such firms, most often in transport, retail, oil and drugs, and they started with unusually high margins.
        Controlling for that, the extra decline is {f(Math.abs(100 * sr("dom", 3).surge.b))} points (t = {f(sr("dom", 3).surge.t)}) after three years and{" "}
        {f(Math.abs(100 * sr("dom", 5).surge.b))} (t = {f(sr("dom", 5).surge.t)}) after five. Nor is the average
        destiny. The group includes Meta in 2018, whose margin slipped from 45% to 40% over the next three years, and Meta in 2022, whose margin rose from 25% to 41%.
      </P>

      {/* 07 */}
      <Section n="07" title="Can you tell good burns from bad ones in advance?" />
      <P>
        If cash flow is informative on average, a model should be able to use it. I train gradient-boosted trees and a logistic regression to predict whether a quality firm will still be in
        the top tercile three years later. The test is strictly walk-forward: to forecast from year <TeX>{"T"}</TeX> (2016–2022) the models see only outcomes already known at{" "}
        <TeX>{"T"}</TeX>, and settings were fixed rather than tuned. The score is AUC, the chance that the model ranks a randomly chosen survivor above a randomly chosen decliner; 0.5 is a coin flip.
      </P>
      <Table head={<><Th>Out-of-sample AUC</Th><Th r>All quality firms</Th><Th r>Cash burners only</Th><Th r>95% interval, burners</Th></>}>
        {([["op_only", "Current profitability alone"], ["L_all", "Logistic regression, all features"], ["G_all", "Gradient-boosted trees, all features"]] as const).map(([k, l]) => (
          <Tr key={k}><Td>{l}</Td><Td r>{f(ml.auc[k], 3)}</Td><Td r>{f(ml.aucBurn[k].v, 3)}</Td><Td r dim>[{f(ml.aucBurn[k].ci[0], 2)}, {f(ml.aucBurn[k].ci[1], 2)}]</Td></Tr>
        ))}
      </Table>
      <Cap>Table 7. {ml.n.toLocaleString()} test firm-years, of which {ml.nBurn} are burns. {f(ml.base, 0)}% of all quality firms and {f(ml.baseBurn, 0)}% of burners stayed in the top tercile. Intervals from 300 bootstrap draws of firms. Source: {SEC}; {CALC}.</Cap>
      <P>
        The models beat a simple profitability ranking by {f(ml.vsOp.v, 2)} (interval {f(ml.vsOp.ci[0], 2)} to {f(ml.vsOp.ci[1], 2)}), but the trees do not beat the logistic regression
        ({sg(ml.vsLogit.v, 3)}, interval including zero). Figure 5 shows which inputs matter, by dropping one group at a time.
      </P>
      <Figure n={5} title="Loss of forecasting accuracy when each group of inputs is removed (AUC × 100)" source={`${SEC}; ${CALC}. Gradient-boosted trees, out of sample. Tags are 95% bootstrap intervals. A bar near zero means the remaining inputs already contain the information.`}>
        <BarH decimals={2} labelWidth={150} tagWidth={96} rows={[...ml.drop].sort((a, b) => b.v - a.v).map((d) => ({ label: BLOCK[d.block]!, value: 100 * d.v, tag: `[${f(100 * d.ci[0]!, 1)}, ${f(100 * d.ci[1]!, 1)}]`, faint: d.ci[0]! <= 0 && d.ci[1]! >= 0 }))} />
      </Figure>
      <P>
        Removing all cash-flow data changes accuracy by {f(100 * Math.abs(cashDrop.v), 1)} points, which is nothing. That does not contradict Table 3. Burns are
        rare, so even a real {f(Math.abs(100 * st3.m[2]!.acc.b), 0)}-point penalty reorders very few companies, and profitability, growth and payout already
        carry most of what cash flow would say. Among burners themselves, the best model reaches {f(ml.aucBurn.L_all.v, 2)} and the trees cannot be told apart from guessing.{" "}
        <Em>Cash flow helps diagnose a company. It does not work as a crystal ball.</Em>
      </P>

      {/* 08 */}
      <Section n="08" title="Does the market pay for the difference?" />
      <P>
        Two tests. The first uses Fama and French&apos;s portfolios sorted on profitability and investment, built from CRSP and free of survivorship bias since {String(crsp.start).slice(0, 4)}.
        Their investment measure is total asset growth, a broader idea than cash burn, but the history reaches back through the telecom and shale booms.
      </P>
      <Figure n={6} title="Quality premium by investment quintile, 1963–2026 (% per year, value-weighted)" source={`${KF}; ${CALC}. High minus low operating profitability within each quintile of asset growth, ${crsp.T} months to October 2026. Tags are Newey-West t-statistics (6 lags).`}>
        <BarH unit="%" decimals={1} labelWidth={120} rows={vw.premByInv.map((p, i) => ({ label: ["Most frugal", "2", "3", "4", "Heaviest"][i]!, value: p.m, tag: `t = ${f(p.t)}`, faint: Math.abs(p.t) < 2 }))} />
      </Figure>
      <Table head={<><Th>% per year (t)</Th><Th r>VW, full</Th><Th r>1963–92</Th><Th r>1993–2009</Th><Th r>2010–26</Th><Th r>VW, 5-factor alpha</Th><Th r>EW, full</Th></>}>
        {SPREAD.map(([k, l]) => {
          const a = vw.spreads[k], b = ew.spreads[k];
          return <Tr key={k}><Td>{l}</Td>{[a.full, a.early, a.mid, a.late, a.ff5, b.full].map((c, i) => <Td r key={i}><E b={c.m} t={c.t} /></Td>)}</Tr>;
        })}
      </Table>
      <Cap>Table 8. Extreme quintiles of the 5 × 5 profitability × investment sort. VW is value-weighted, EW equal-weighted. Newey-West t-statistics. Source: {KF}; {CALC}.</Cap>
      <P>
        Quality has mattered <em>most</em> among the big spenders. The premium for high over low profitability is {f(vw.spreads.premHi.full.m)}% a year among the heaviest
        investors (t = {f(vw.spreads.premHi.full.t)}) and {f(vw.spreads.premLo.full.m)}% among the most frugal. The mechanism matches Table 4: low-profit firms that spend heavily have
        lagged low-profit firms that do not by {f(Math.abs(vw.spreads.spendBad.full.m))}% a year, while high-profit spenders gave up {f(Math.abs(vw.spreads.spendGood.full.m))}%, which is not significant.
      </P>
      <P>
        Three qualifications apply. The difference between the two premiums is borderline when value-weighted (t = {f(vw.spreads.did.full.t)}). It comes mostly from 1993–2009, and since 2010 it cannot be
        distinguished from zero. And the free pass for good spenders belongs to large companies: equal-weighted, high-profit spenders trail by{" "}
        {f(Math.abs(ew.spreads.spendGood.full.m))}% a year (t = {f(ew.spreads.spendGood.full.t)}).
      </P>
      <P>
        The second test uses individual stocks from {String(returns.start).slice(0, 4)} to {String(returns.end).slice(0, 4)}, about {returns.avgN.toLocaleString()} a month, with accounts lagged at least four months after fiscal year-end. These
        are companies listed today, so survivorship bias is present and the results deserve less weight.
      </P>
      <Table head={<><Th>% per year (t)</Th><Th r>VW</Th><Th r>VW, 6-factor alpha</Th><Th r>Capped</Th><Th r>EW</Th><Th r>VW, 2023–26</Th></>}>
        {(["op", "fcf", "inFcf", "inInv", "inWc"] as const).map((k) => {
          const a = pr("me", k);
          return <Tr key={k}><Td>{PORT[k]}</Td>{[a.full, a.alpha, pr("cap", k).full, pr("one", k).full, a.c].map((c, i) => <Td r key={i}><E b={c.m} t={c.t} /></Td>)}</Tr>;
        })}
      </Table>
      <Cap>Table 9. Long-short portfolios, top minus bottom third, rebalanced monthly, before costs. &quot;Capped&quot; limits market caps at each month&apos;s 95th percentile. Alphas use the Fama-French five factors plus momentum. Source: {SEC}, {YH}, {KF}; {CALC}.</Cap>
      <P>
        Value-weighted, free cash flow beats accounting profitability. Regressed on the profitability portfolio and the other factors it earns {f(span("me", "fcf").a)}% a year (t = {f(span("me", "fcf").t)}),
        while profitability earns {f(span("me", "op").a)}% (t = {f(span("me", "op").t)}) in the reverse test. But once the largest companies are capped, the figure falls to{" "}
        {f(span("cap", "fcf").a)}% (t = {f(span("cap", "fcf").t)}), and equal-weighted to {f(span("one", "fcf").a)}% (t = {f(span("one", "fcf").t)}). Much of it is the record of a few very large, very cash-rich
        companies, the same ones whose cash flow is now shrinking. I also could not test literal cash burners: only about {returns.burners} listed quality stocks qualify in a typical month.
      </P>

      {/* 09 */}
      <Section n="09" title="Scorecard" />
      <P>
        With this many tests, some will look significant by luck. Table 10 lists the seven headline claims with p-values adjusted by Holm&apos;s method. These claims were chosen after exploring the data, so the
        adjustment covers the seven, not every regression I ran.
      </P>
      <Table head={<><Th>Claim</Th><Th r>t</Th><Th r>p</Th><Th r>Adjusted p</Th><Th r>Verdict</Th></>}>
        {holm.map((h) => (
          <Tr key={h.key}><Td>{TEST[h.key]}</Td><Td r>{f(h.t)}</Td><Td r>{pv(h.p)}</Td><Td r>{pv(h.holm)}</Td><Td r><span className={h.holm < 0.05 ? "text-pos" : "text-text-faint"}>{h.holm < 0.05 ? "holds" : h.holm < 0.2 ? "suggestive" : "not supported"}</span></Td></Tr>
        ))}
      </Table>
      <Cap>Table 10. Holm step-down adjustment across seven tests. Source: {CALC}.</Cap>
      <P>
        {passed === 3 ? "Three" : passed} claims hold, and all of them concern accounting outcomes. The claims about stock returns do not clear the bar.
      </P>

      {/* 10 */}
      <Section n="10" title="What to do with it" />
      <ul className="mb-4 space-y-2 font-mono text-[13px] leading-[22px] text-text">
        {[
          <><Em>Split the gap before judging it.</Em> Screen quality names on accruals rather than on raw free cash flow. A blanket free-cash-flow filter throws out the investors along with the accrual burners.</>,
          <><Em>Hold weak companies to a harder standard.</Em> Heavy spending by low-profit firms has been followed by lower operating income and weaker stock returns. The same spending by large high-profit firms has not.</>,
          <><Em>Do not pay up for the capex itself.</Em> The average extra dollar spent by a good company has bought no measurable gain within five years. The case for any one company has to come from its own unit economics.</>,
          <><Em>Restate margins for depreciation still to come.</Em> When capex runs well above depreciation, use equation 4 to see what margins look like in three years. For the hyperscalers that is roughly {usd(H.dep3["8"] - H.dep)} a year of extra expense at flat spending.</>,
          <><Em>Know what you own.</Em> A value-weighted quality portfolio is concentrated in companies whose cash generation has just changed. That is a different exposure from the one its backtest describes, and it sits beside the crowding measured in <Link href="/research/2026-09-16-ai-crowding" className="text-link no-underline hover:opacity-80">Factor or Crowd?</Link></>,
        ].map((t, i) => (
          <li key={i} className="flex gap-2"><span className="text-accent">→</span><span>{t}</span></li>
        ))}
      </ul>
      <P>
        Is quality still quality? For most companies that burn cash to build something, the record says yes. The profits last, the business usually holds its rank, and the cost shows up as lower ratios rather than
        lower income. What the record cannot say is whether that extends to five companies spending {usd(H.capex)} a year between them. Nothing in the sample is that large, and none of the averages here were
        earned at that scale.
      </P>
      <P>
        Two things would change my mind. If accruals start to rise at the hyperscalers, through customer financing or slower collections, the burn moves from the kind that has been safe to the kind that has not. And if
        operating income stops growing before capex does, the comparison to draw is the bottom row of Table 6, not the average.
      </P>

      {/* A */}
      <Section n="A" title="Data, method and limitations" />
      <div className="space-y-2 font-mono text-[11px] leading-[18px] text-text-dim">
        <p><span className="text-text-faint">Accounts.</span> SEC XBRL frames, fiscal {firm.y0}–{firm.y1}, all filers; financials (SIC 6000–6999) and utilities (4900–4999) excluded. Balance-sheet items are matched on the exact period end. D&amp;A is the largest of the reported D&amp;A tags, because some filers tag a partial line. Ratios are winsorized at 1% and 99% by year. Industries are the Fama-French 49, from current SIC codes.</p>
        <p><span className="text-text-faint">Prices.</span> Yahoo adjusted monthly closes; stocks above $2 and $300m of market value. Diluted share counts are restated for later splits, and observations with implausible market values are removed. Accounts are used from four months after fiscal year-end and dropped once 15 months old.</p>
        <p><span className="text-text-faint">Models.</span> Trees: 250 rounds, depth 3, learning rate 0.04, fixed in advance. Double machine learning: partially linear model, five folds split by firm, standard errors clustered by firm and year. Net investment&apos;s cross-fitted R² is {f(D("ninv", "doi", 3).r2t, 2)} at three years.</p>
        <p><span className="text-text-faint">Limitations.</span> (1) Frames keep the latest filed value for each period, so restated figures replace the originals and the accounting data are not strictly point-in-time. (2) Exits mix acquisitions with failures. Counting every exit as a failure leaves Table 3&apos;s conclusions unchanged. (3) With about 15 annual clusters, year-clustered standard errors are approximate. (4) None of this is a natural experiment: firms choose to invest when they expect it to pay. (5) Expensed R&amp;D is treated as cost rather than investment, which understates investment at software and drug companies. (6) Capex excludes finance leases, which understates hyperscaler spending. (7) Treating stock compensation as a cash cost raises the {pNow.year} burn rate among quality firms from {f(pNow.burn)}% to {f((firm.sbcBurn as Record<string, number>)[String(pNow.year)])}% and does not change the ordering in Table 2. (8) Average asset lives are assumed in Table 5, not disclosed.</p>
        <p><span className="text-text-faint">References.</span> Asness, C., A. Frazzini &amp; L. Pedersen (2019), “Quality Minus Junk,” <em>Review of Accounting Studies</em>. Ball, R., J. Gerakos, J. Linnainmaa &amp; V. Nikolaev (2016), “Accruals, Cash Flows, and Operating Profitability in the Cross Section of Stock Returns,” <em>JFE</em>. Chernozhukov, V. et al. (2018), “Double/Debiased Machine Learning for Treatment and Structural Parameters,” <em>Econometrics Journal</em>. Cooper, M., H. Gulen &amp; M. Schill (2008), “Asset Growth and the Cross-Section of Stock Returns,” <em>JF</em>. Fama, E. &amp; K. French (2015), “A Five-Factor Asset Pricing Model,” <em>JFE</em>. Harcourt, G. (1965), “The Accountant in a Golden Age,” <em>Oxford Economic Papers</em>. Holm, S. (1979), “A Simple Sequentially Rejective Multiple Test Procedure,” <em>Scandinavian Journal of Statistics</em>. Newey, W. &amp; K. West (1987), <em>Econometrica</em>. Novy-Marx, R. (2013), “The Other Side of Value: The Gross Profitability Premium,” <em>JFE</em>. Richardson, S., R. Sloan, M. Soliman &amp; I. Tuna (2005), “Accrual Reliability, Earnings Persistence and Stock Prices,” <em>JAE</em>. Sloan, R. (1996), “Do Stock Prices Fully Reflect Information in Accruals and Cash Flows about Future Earnings?,” <em>The Accounting Review</em>. Titman, S., K. C. J. Wei &amp; F. Xie (2004), “Capital Investments and Stock Returns,” <em>JFQA</em>.</p>
        <p><span className="text-text-faint">Code.</span> <code className="text-text-dim">analysis/quality_cash_fetch.py</code> and <code className="text-text-dim">analysis/quality_cash.py</code>.</p>
        <Disclaimer />
      </div>
    </article>
  );
}
