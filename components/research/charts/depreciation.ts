// Vintage depreciation: each quarter's capex is written off in equal parts over
// its life, starting `lag` quarters after it is paid. Mirrors vint() in
// analysis/quality_cash.py; purchases after today may have a different life.
export type Vintage = { cap: number[]; pre: number; full: boolean; life: number };

/** Depreciation over the four quarters ending `ahead` quarters from the last actual quarter. */
export function depreciation(v: Vintage, future: number[], lifeNew: number, lag: number, ahead: number): number {
  const n0 = v.cap.length;
  const spend = (j: number) => {
    if (j >= n0) return future[j - n0] ?? 0;
    if (j >= 0) return v.cap[j]!;
    return v.full ? v.pre * Math.pow(0.97, -j) : v.cap[0]!; // before the first filing, capex shrinks 3% a quarter
  };
  let total = 0;
  for (let u = 0; u < 4; u++) {
    const last = n0 - 1 + ahead - u - lag;
    const oldest = last - Math.ceil(4 * Math.max(v.life, lifeNew));
    for (let j = last; j >= oldest; j--) {
      const n = 4 * (j >= n0 ? lifeNew : v.life);
      total += (spend(j) * Math.max(0, Math.min(1, n - (last - j)))) / n;
    }
  }
  return total;
}

/** Quarterly capex path from the trailing-year average, growing at an annual rate. */
export const capexPath = (v: Vintage, growth: number, quarters: number) => {
  const q = v.cap.slice(-4).reduce((a, b) => a + b, 0) / 4;
  return Array.from({ length: quarters }, (_, i) => q * Math.pow(1 + growth, (i + 1) / 4));
};
