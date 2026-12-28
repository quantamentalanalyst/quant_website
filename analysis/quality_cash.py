"""When Good Companies Burn Cash: Is Quality Still Quality?

    python analysis/quality_cash_fetch.py ff frames subs prices jkp   # once, ~25 min
    python analysis/quality_cash.py                                   # panel + all tests
    python analysis/quality_cash.py persist returns                   # or chosen stages

Stages: persist, burn, payoff, robust, roic, score (SEC panel), jkp and crsp (factor
returns since 1963), returns (listed-stock panel), hyper (five hyperscalers), ml, dml,
holm (scorecard; run last). Each writes one JSON file to
content/research/2026-12-27-quality-cash/data/.

Definitions, all scaled by average total assets unless stated:
  quality   top tercile of operating income / assets among non-financial,
            non-utility 10-K filers in the same calendar year
  FCF       operating cash flow - capital expenditure
  burn      FCF < 0
  identity  NI - FCF = [capex - Dep] + [NI - CFO + Dep] = net investment + accruals
            accruals = working capital - stock pay - amortization - impairments
                       - deferred tax + other
Components are winsorized and "other" is derived last, so the identity is exact.
P-values and intervals use t(G - 1), G = number of year clusters.
"""
from __future__ import annotations

import json
import re
import sys
import time
import warnings
import zipfile
from functools import lru_cache

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from scipy.optimize import brentq

import quality_cash_fetch as q

warnings.filterwarnings("ignore")
C = q.CACHE
OUT = C.parents[2] / "content" / "research" / "2026-12-27-quality-cash" / "data"
R3 = lambda x, d=3: None if x is None or not np.isfinite(x) else round(float(x), d)


def write(name, obj):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.json").write_text(json.dumps(obj, indent=1), encoding="utf-8")
    print("wrote", name)


# ---------------------------------------------------------------- panel -----
def _dur(tag):
    r = []
    for p in sorted((C / "frames").glob(tag + "__CY????.json.gz")):
        y = int(p.name.split("__CY")[1][:4])
        r += [(x[0], x[2], x[3], y) for x in q.load(p)]
    return pd.DataFrame(r, columns=["cik", "end", tag, "cy"]).drop_duplicates(["cik", "cy"], keep="last")


def _inst(tag):
    r = []
    for p in sorted((C / "frames").glob(tag + "__CY*I.json.gz")):
        r += [(x[0], x[2], x[3]) for x in q.load(p)]
    return pd.DataFrame(r, columns=["cik", "end", tag]).drop_duplicates(["cik", "end"], keep="last")


def _first(d, *cols):
    s = d[cols[0]].copy()
    for c in cols[1:]:
        s = s.fillna(d[c])
    return s


def raw_panel():
    p = C / "panel.parquet"
    if p.exists():
        return pd.read_parquet(p)
    d = None
    for t in q.DURATION:
        x = _dur(t)
        if d is None:
            d = x
        else:
            d = d.merge(x, on=["cik", "cy"], how="outer", suffixes=("", "_y"))
            d["end"] = d["end"].fillna(d.pop("end_y"))
    for t in q.INSTANT:
        d = d.merge(_inst(t), on=["cik", "end"], how="left")
    s = []
    for f in (C / "subs").glob("*.json.gz"):
        j = q.load(f)
        if j:
            s.append(dict(cik=j["cik"], name=j["name"], sic=int(j["sic"] or 0),
                          tic=(j["tickers"] or [None])[0], tenk=bool(j["tenk"])))
    d = d.merge(pd.DataFrame(s), on="cik")
    d["end"] = pd.to_datetime(d.end)
    o = d[["cik", "name", "tic", "sic", "tenk", "cy", "end"]].copy()
    o["rev"] = d[["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax",
                  "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet",
                  "SalesRevenueGoodsNet"]].max(axis=1)
    o["ni"] = _first(d, "NetIncomeLoss", "ProfitLoss")
    o["oi"] = d.OperatingIncomeLoss
    o["cfo"] = _first(d, "NetCashProvidedByUsedInOperatingActivities",
                      "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations")
    o["capex"] = _first(d, "PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets",
                        "PaymentsToAcquireOtherPropertyPlantAndEquipment")
    # Largest reported D&A figure: several filers tag a partial line (amortization
    # only, or the SG&A share) under one of these names and the total under another.
    d["_da"] = d.Depreciation + d.AmortizationOfIntangibleAssets.fillna(0)
    o["da"] = d[["DepreciationDepletionAndAmortization", "DepreciationAmortizationAndAccretionNet",
                 "DepreciationAndAmortization", "_da"]].max(axis=1)
    o["at"], o["be"], o["ppe"] = d.Assets, d.StockholdersEquity, d.PropertyPlantAndEquipmentNet
    o["cash"] = d.CashAndCashEquivalentsAtCarryingValue
    o["debt"] = _first(d, "LongTermDebt", "LongTermDebtNoncurrent").fillna(0)
    o["sbc"], o["rd"] = d.ShareBasedCompensation.fillna(0), d.ResearchAndDevelopmentExpense.fillna(0)
    o["gp"] = d.GrossProfit.fillna(o.rev - _first(d, "CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfGoodsSold"))
    o["payout"] = d.PaymentsForRepurchaseOfCommonStock.fillna(0) + _first(
        d, "PaymentsOfDividends", "PaymentsOfDividendsCommonStock").fillna(0)
    o["acq"] = d.PaymentsToAcquireBusinessesNetOfCashAcquired.fillna(0)
    z = lambda *c: _first(d, *c).fillna(0)
    P = "IncreaseDecreaseIn"
    o["amort"] = d.AmortizationOfIntangibleAssets.fillna(0).clip(lower=0)
    # Physical depreciation. The bare tag is sometimes a partial line, so fall back on D&A less amortization.
    o["dppe"] = d.Depreciation.where(d.Depreciation >= 0.4 * o.da, o.da - o.amort).clip(lower=0).clip(upper=o.da)
    ar = _first(d, P + "AccountsReceivable", P + "Receivables", P + "AccountsAndNotesReceivable",
                P + "AccountsReceivableAndOtherOperatingAssets")
    ap = _first(d, P + "AccountsPayable", P + "AccountsPayableTrade", P + "AccountsPayableAndAccruedLiabilities",
                P + "AccountsPayableAndOtherOperatingLiabilities")
    o["wcok"] = ar.notna() | ap.notna() | d[P + "Inventories"].notna()
    inv = _first(d, P + "Inventories", P + "RealEstate")
    o["d_ar"], o["d_inv"], o["d_ap"] = ar.fillna(0), inv.fillna(0), ap.fillna(0)
    both = d[P + "AccountsPayable"].isna() & d[P + "AccountsPayableTrade"].isna()
    owc = (z(P + "PrepaidDeferredExpenseAndOtherAssets", P + "PrepaidExpense") + z(P + "OtherOperatingAssets")
           + z(P + "OtherOperatingCapitalNet") + z(P + "OtherCurrentAssets") + z(P + "OtherNoncurrentAssets")
           + z(P + "ContractWithCustomerAsset", P + "UnbilledReceivables") + z(P + "IncomeTaxesReceivable")
           - z(P + "AccruedLiabilities", P + "AccruedLiabilitiesAndOtherOperatingLiabilities", P + "OtherAccruedLiabilities").where(~both, 0)
           - z(P + "OtherOperatingLiabilities") - z(P + "OtherCurrentLiabilities") - z(P + "OtherNoncurrentLiabilities")
           - z(P + "ContractWithCustomerLiability", P + "DeferredRevenue") - z(P + "CustomerDeposits")
           - z(P + "EmployeeRelatedLiabilities") - z(P + "AccruedIncomeTaxesPayable", P + "IncomeTaxes"))
    tot = d[P + "OperatingCapital"]
    o["d_owc"] = owc.where(tot.isna(), tot - o.d_ar - o.d_inv + o.d_ap)
    o["imp"] = pd.concat([d.AssetImpairmentCharges, d.GoodwillAndIntangibleAssetImpairment,
                          z("GoodwillImpairmentLoss") + z("ImpairmentOfLongLivedAssetsHeldForUse")], axis=1).max(axis=1).clip(lower=0)
    o["gain"] = (z("GainLossOnDispositionOfAssets", "GainLossOnDispositionOfAssets1", "GainLossOnSaleOfPropertyPlantEquipment")
                 + z("GainLossOnSaleOfBusiness") + z("GainLossOnInvestments", "EquitySecuritiesFvNiGainLoss")
                 + z("IncomeLossFromDiscontinuedOperationsNetOfTax") + z("GainsLossesOnExtinguishmentOfDebt"))
    o["dtx"] = z("DeferredIncomeTaxExpenseBenefit", "DeferredIncomeTaxesAndTaxCredits")
    o["finc"], o["iss"] = d.NetCashProvidedByUsedInFinancingActivities, z("ProceedsFromIssuanceOfCommonStock")
    o["flp"] = z("FinanceLeasePrincipalPayments")
    o["ic"] = (d.PropertyPlantAndEquipmentNet + z("Goodwill") + z("IntangibleAssetsNetExcludingGoodwill", "FiniteLivedIntangibleAssetsNet")
               + z("AccountsReceivableNetCurrent") + z("InventoryNet") - z("AccountsPayableCurrent"))
    o = o.sort_values(["cik", "cy"]).drop_duplicates(["cy", "at", "rev", "ni"], keep="first")
    L = o[["cik", "cy", "at", "rev", "oi", "ic"]].assign(cy=o.cy + 1)
    o = o.merge(L, on=["cik", "cy"], how="left", suffixes=("", "_l"))
    o.to_parquet(p)
    return o


def zread(name):
    z = zipfile.ZipFile(C / "ff" / f"{name}.zip")
    return z.read(z.namelist()[0]).decode("latin1").splitlines()


def ff49():
    rng, cur = [], None
    for line in zread("Siccodes49"):
        m, r = re.match(r"\s*(\d+)\s+(\w+)\s", line), re.match(r"\s+(\d{4})-(\d{4})", line)
        if r:
            rng.append((int(r[1]), int(r[2]), cur))
        elif m:
            cur = m[2]
    return lambda s: next((c for a, b, c in rng if a <= s <= b), "Other")


def wins(s, g, p=0.01):
    return s.clip(s.groupby(g).transform(lambda x: x.quantile(p)), s.groupby(g).transform(lambda x: x.quantile(1 - p)))


@lru_cache(None)
def sample():
    d = raw_panel()
    f = ff49()
    d["ind"] = d.sic.map({s: f(s) for s in d.sic.unique()})
    return d


ACC = ["ar", "inv_", "ap", "owc", "sbca", "ama", "impa", "gaina", "dtxa"]  # signed parts of accruals; "oth" closes the identity


@lru_cache(None)
def _universe(min_assets, min_rev, energy, trim, ninv):
    d = sample().copy()
    A = d["A"] = (d["at"] + d.at_l) / 2
    ok = (~d.sic.between(6000, 6999) & ~d.sic.between(4900, 4999) & (d.sic > 0) & (A >= min_assets)
          & (d.rev >= min_rev) & (d.capex >= 0) & (d.da >= 0) & d[["oi", "cfo", "ni"]].notna().all(axis=1)
          & (d.cy >= 2010))
    if not energy:
        ok &= ~d.sic.between(1300, 1399)
    u = d[ok].copy()
    A = u.A
    u["fcf"], NI, CX, DP = u.cfo - u.capex, u.ni.copy(), u.capex.copy(), u.dppe.copy()
    if ninv == "lease":
        CX, u["fcf"] = CX + u.flp, u.fcf - u.flp
    if ninv == "rd":  # R&D as investment, five-year life, steady-state amortization approximated by lagged R&D
        L = sample()[["cik", "cy", "rd"]].assign(cy=lambda x: x.cy + 1).drop_duplicates(["cik", "cy"]).rename(columns=dict(rd="rd_l"))
        u = u.merge(L, on=["cik", "cy"], how="left")
        A, x = u.A, u.rd_l.fillna(u.rd)
        NI, CX, DP = u.ni + u.rd - x, u.capex + u.rd, u.dppe + x
    if ninv == "da":
        DP = u.da
    if ninv == "acq":
        CX, u["fcf"] = CX + u.acq.clip(lower=0), u.fcf - u.acq.clip(lower=0)
    pc = lambda v: wins(v.replace([np.inf, -np.inf], np.nan), u.cy) if trim == "wins" else v.replace([np.inf, -np.inf], np.nan)
    defs = dict(op=u.oi / A, cfoa=u.cfo / A, cx=u.capex / A, dep=u.dppe / A, fcfa=u.fcf / A, nia=NI / A, ninv=(CX - DP) / A,
                ar=u.d_ar / A, inv_=u.d_inv / A, ap=-u.d_ap / A, owc=u.d_owc / A, sbca=-u.sbc / A, ama=-u.amort / A,
                impa=-u.imp.fillna(0) / A, gaina=u.gain / A, dtxa=-u.dtx / A, ag=u["at"] / u.at_l - 1, gs=u.rev / u.rev_l - 1, om=u.oi / u.rev,
                ninvr=(u.capex - u.dppe) / u.rev, dar=u.dppe / u.rev, lev=(u.debt - u.cash.fillna(0)) / A, cashA=u.cash / A,
                ppea=u.ppe / A, rda=u.rd / A, acqa=u.acq / A, paya=u.payout / A, gpa=u.gp / A,
                eqp=(u.payout - u.iss) / A, npm=u.ni / u.rev, roe=u.ni / u.be.where(u.be > 0), mult=u["at"] / u.be.where(u.be > 0),
                nde=(u.debt - u.cash.fillna(0)) / (u.oi + u.da).where(u.oi + u.da > 0), fina=u.finc / A, roic=0.79 * u.oi / ((u.ic + u.ic_l) / 2).where(lambda x: x > 0.02 * A))
    for k, v in defs.items():
        u[k] = pc(v)
    u["acc"] = u.nia - u.fcfa - u.ninv
    u["nwc"] = u[["ar", "inv_", "ap", "owc"]].sum(axis=1)
    u["oth"] = u.acc - u[ACC].sum(axis=1)
    u["nonwc"] = u.acc - u.nwc
    if trim == "drop":
        K = ["fcfa", "ninv", "acc", "op"]
        u = u[np.logical_and.reduce([u[k].between(u.groupby("cy")[k].transform(lambda x: x.quantile(.01)),
                                                  u.groupby("cy")[k].transform(lambda x: x.quantile(.99))) for k in K])].copy()
    u["lna"] = np.log(u.A)
    u["burn"] = (u.fcfa < 0) * 1.0
    u["bi"] = ((u.fcfa < 0) & (u.ninv > u.acc)) * 1.0
    u["ba"] = ((u.fcfa < 0) & (u.ninv <= u.acc)) * 1.0
    u["q"] = u.groupby("cy").op.transform(lambda x: pd.qcut(x, 3, labels=False)) + 1
    u["iy"] = u.ind + u.cy.astype(str)
    P = u[["cik", "cy", "op", "q"]].assign(cy=u.cy + 1).rename(columns=dict(op="op_l1", q="q_l1"))
    u = u.merge(P, on=["cik", "cy"], how="left")
    u = u.sort_values(["cik", "cy"]).reset_index(drop=True)
    u["mvol"] = u.groupby("cik").om.transform(lambda x: x.rolling(5, min_periods=3).std())
    L = sample()[["cik", "cy", "ic", "oi"]].drop_duplicates(["cik", "cy"]).copy()
    L["cy"] += 3
    u = u.merge(L, on=["cik", "cy"], how="left", suffixes=("", "_l3"))
    ok = (u.ic_l3 > 0.02 * u.A) & (u.ic - u.ic_l3 >= 0.15 * u.ic_l3)
    u["roiic"] = wins((0.79 * (u.oi - u.oi_l3) / (u.ic - u.ic_l3)).where(ok), u.cy)
    # base score: the six terms of the ROE article, as ranks; the adjusted score adds three
    k = lambda c, sgn=1: (sgn * u[c]).groupby(u.cy).rank(pct=True).fillna(0.5)
    u["qbase"] = k("roe") + k("npm") + k("roic") + k("mult", -1) + k("nde", -1) + k("mvol", -1)
    u["r_acc"], u["r_dep"], u["r_new"] = k("acc", -1), k("ninvr", -1), k("roiic")
    u["qadj"] = u.qbase + u.r_acc + u.r_dep + u.r_new
    return u


def universe(min_assets=50e6, min_rev=25e6, energy=True, trim="wins", ninv="ppe"):
    return _universe(min_assets, min_rev, energy, trim, ninv).copy()


def lead(u, cols, h):
    L = u[["cik", "cy"] + cols].copy()
    L["cy"] -= h
    L.columns = ["cik", "cy"] + [f"{c}_f{h}" for c in cols]
    return u.merge(L, on=["cik", "cy"], how="left")


def fe(d, y, X, fes=("iy",), w=None):
    """Within-transformed (weighted) OLS, SEs clustered by firm and year, t(G - 1) reference."""
    d = d.dropna(subset=[y] + X)
    Z = d[[y] + X].astype(float)
    W = pd.Series(1.0, d.index) if w is None else d[w] / d[w].mean()
    for _ in range(1 if len(fes) == 1 else 60):
        for f in fes:
            Z = Z - (Z.mul(W, axis=0)).groupby(d[f]).transform("sum").div(W.groupby(d[f]).transform("sum"), axis=0)
    g = np.column_stack([pd.factorize(d[c])[0] for c in ("cik", "cy")])
    R = np.sqrt(W)
    m = sm.OLS(Z[y] * R, Z[X].mul(R, axis=0)).fit(cov_type="cluster", cov_kwds={"groups": g})
    m.nn, m.G, m.g = len(d), d.cy.nunique(), g
    return m


def lin(m, w, h0=0.0):
    """Linear combination of coefficients: estimate, SE, t, small-cluster p and 95% interval."""
    r = np.array([w.get(k, 0.0) for k in m.params.index])
    b, se, df = float(r @ m.params.values), float(np.sqrt(r @ m.cov_params().values @ r)), m.G - 1
    t, c = (b - h0) / se, stats.t.ppf(0.975, df)
    return dict(b=R3(b, 4), se=R3(se, 4), t=R3(t, 2), p=float(f"{2 * stats.t.sf(abs(t), df):.3g}"),
                lo=R3(b - c * se, 3), hi=R3(b + c * se, 3), mde=R3((c + stats.t.ppf(0.8, df)) * se, 3))


def cf(m, k):
    return lin(m, {k: 1})


def tost(x, bound, df):
    """Two one-sided tests: p-value for |effect| < bound."""
    return float(f"{max(stats.t.sf((x['b'] + bound) / x['se'], df), stats.t.sf((bound - x['b']) / x['se'], df)):.3g}")


def wild(m, w, B=1999, seed=11):
    """Restricted wild cluster bootstrap by year (Webb weights) of the two-way clustered t for w'b = 0."""
    X, y = np.asarray(m.model.exog), np.asarray(m.model.endog)
    r = np.array([w.get(k, 0.0) for k in m.params.index])
    V = np.linalg.inv(X.T @ X)
    h = X @ (V @ r)
    b = V @ (X.T @ y)
    br = b - V @ r * (r @ b) / (r @ V @ r)
    e, (c1, c2) = y - X @ br, m.g.T
    c12 = np.unique(c1 * 1000 + c2, return_inverse=True)[1]

    def tstat(yy):
        bb = V @ (X.T @ yy)
        s = h * (yy - X @ bb)
        v = sum(k * (np.bincount(c, s) ** 2).sum() for k, c in ((1, c1), (1, c2), (-1, c12)))
        v = max(v, (np.bincount(c2, s) ** 2).sum())
        return (r @ bb) / np.sqrt(v)

    rng, t0, G = np.random.default_rng(seed), abs(tstat(y)), c2.max() + 1
    webb = np.array([-1.5, -1, -0.5, 0.5, 1, 1.5]) ** 1
    webb = np.sign(webb) * np.sqrt(np.abs(webb))
    return R3(np.mean([abs(tstat(X @ br + e * webb[rng.integers(0, 6, G)][c2])) >= t0 for _ in range(B)]), 4)


# ----------------------------------------------------------- firm tests -----
FULL = ["op", "op_l1", "lna", "gs", "ag", "paya", "lev", "ppea", "rda", "dep", "sbca"]
PARTS = ["fcfa", "ninv", "nwc", "sbca", "ama", "impa", "gaina", "dtxa", "oth"]


def stage_persist():
    """What kind of earnings last: the identity, its parts, and two denominators."""
    u = universe()
    res = dict(n=len(u), firms=int(u.cik.nunique()), y0=int(u.cy.min()), y1=int(u.cy.max()))
    res["goneShare"] = R3(100 * (1 - len(set(u.cik) & set(u[u.cy >= 2024].cik)) / u.cik.nunique()), 1)
    d = sample()
    A = (d["at"] + d.at_l) / 2
    steps, ok = [], d.cy.between(2010, 2025) & (d.sic > 0)
    for lab, c in [("10-K filers with total assets, fiscal 2010-25", A.notna()),
                   ("Not financial or utility", ~d.sic.between(6000, 6999) & ~d.sic.between(4900, 4999)),
                   ("Assets of $50m and revenue of $25m or more", (A >= 50e6) & (d.rev >= 25e6)),
                   ("Operating income, net income, cash flow, capex and D&A all reported",
                    (d.capex >= 0) & (d.da >= 0) & d[["oi", "cfo", "ni"]].notna().all(axis=1))]:
        ok = ok & c
        steps.append(dict(step=lab, n=int(ok.sum()), firms=int(d[ok].cik.nunique())))
    res["build"] = steps

    def row(lab, z, h=1, X=PARTS, w=None):
        z = z[z.wcok]
        m = fe(z, f"nia_f{h}", X, w=w)
        m3 = fe(z, f"nia_f{h}", ["fcfa", "ninv", "acc"], w=w)
        return dict(label=lab, n=m.nn, **{k: cf(m, k) for k in X}, acc=cf(m3, "acc"), fcfVinv=lin(m, dict(fcfa=1, ninv=-1)),
                    invVnwc=lin(m, dict(ninv=1, nwc=-1)), invVacc=lin(m3, dict(ninv=1, acc=-1)))

    z1, z3 = lead(u, ["nia"], 1), lead(u, ["nia"], 3)
    big = z1.groupby("cy").A.rank(ascending=False) <= 100
    res["rows"] = [row("All firms", z1), row("High-profit firms", z1[z1.q == 3]),
                   row("High-profit last year too", z1[(z1.q == 3) & (z1.q_l1 == 3)]),
                   row("High-profit, assets of $1bn or more", z1[(z1.q == 3) & (z1.A >= 1e9)]),
                   row("100 largest firms each year", z1[big]), row("All firms, weighted by assets", z1, w="A"),
                   row("All firms, 3 years ahead", z3, 3)]
    m = fe(z1[z1.wcok], "nia_f1", ["fcfa", "ninv", "ar", "inv_", "ap", "owc", "sbca", "ama", "impa", "gaina", "dtxa", "oth"])
    res["lines"] = {k: cf(m, k) for k in m.params.index}
    z1["eqpay"], z1["keep"] = z1.eqp, z1.fcfa - z1.eqp
    m = fe(z1[z1.wcok], "nia_f1", ["eqpay", "keep"] + PARTS[1:])
    res["payout"] = dict(eq=cf(m, "eqpay"), keep=cf(m, "keep"))
    m = fe(z1[z1.wcok & (z1.cy >= 2011)], "nia_f1", PARTS)
    res["wild"] = dict(invVnwc=wild(m, dict(ninv=1, nwc=-1)), fcfVinv=wild(m, dict(fcfa=1, ninv=-1)), nwcVoth=wild(m, dict(nwc=1, oth=-1)))
    res["nwcVoth"] = lin(m, dict(nwc=1, oth=-1))

    # holding current earnings fixed: dollars over starting assets, or return on future assets
    rec = []
    for h in (1, 3):
        z = lead(u, ["oi", "ni", "nia", "op"], h)
        z = z[z.wcok & (z.cy <= u.cy.max() - h)].copy()
        for lab, v, base in (("Operating income, dollars", z[f"oi_f{h}"] / z.A, "op"), ("Operating return on assets", z[f"op_f{h}"], "op"),
                             ("Net income, dollars", z[f"ni_f{h}"] / z.A, "nia"), ("Return on assets", z[f"nia_f{h}"], "nia")):
            z["y"] = wins(v.astype(float), z.cy)
            for f, g in (("all", z), ("low", z[z.q == 1]), ("high", z[z.q == 3])):
                m = fe(g, "y", [base, "ninv", "nwc", "nonwc"])
                rec.append(dict(y=lab, h=h, group=f, n=m.nn, **{k: cf(m, k) for k in ("ninv", "nwc", "nonwc")}))
    res["reconcile"] = rec

    # does net investment persist less once free cash flow turns negative?
    b = []
    for lab, z in (("All firms", z1), ("High-profit firms", z1[z1.q == 3])):
        z = z[z.wcok].copy()
        X = ["fcfa", "ninv", "nwc", "nonwc"]
        for k in X:
            z["b_" + k] = z[k] * z.burn
        m = fe(z, "nia_f1", X + ["burn"] + ["b_" + k for k in X])
        b.append(dict(label=lab, n=m.nn, nb=int(z[z.nia_f1.notna()].burn.sum()), **{k: dict(cash=cf(m, k), burn=lin(m, {k: 1, "b_" + k: 1}), diff=cf(m, "b_" + k)) for k in X}))
    res["burnInt"] = b
    write("persist", res)


def stage_burn():
    """Do good companies that burn cash stay good?"""
    u = universe()
    Q = u[u.q == 3]
    res = {}
    rows = []
    for y, g in Q.groupby("cy"):
        t = g.nlargest(10, "oi")
        r = g.drop(t.index)
        rows.append(dict(year=int(y), n=len(g), burn=R3(100 * g.burn.mean(), 1), top=R3(100 * t.fcf.sum() / t.oi.sum(), 1),
                         rest=R3(100 * r.fcf.sum() / r.oi.sum(), 1)))
    res["prev"] = rows
    u["b_inv"] = u.bi
    u["b_wc"] = ((u.ba == 1) & (u.nwc >= u.nonwc)) * 1.0
    u["b_oth"] = ((u.ba == 1) & (u.nwc < u.nonwc)) * 1.0
    K = ["b_inv", "b_wc", "b_oth"]
    Q = u[u.q == 3].assign(grp=lambda x: np.select([x.b_inv == 1, x.b_wc == 1, x.b_oth == 1], ["inv", "wc", "oth"], "cash"))
    a = Q.groupby("grp")[["op", "nia", "fcfa", "ninv", "nwc", "nonwc", "cx", "cfoa", "gs", "lna"]].median()
    res["anatomy"] = [dict(grp=g, n=int((Q.grp == g).sum()), assets=R3(np.exp(a.lna[g]) / 1e6, 0),
                           **{c: R3(100 * a[c][g], 1) for c in a.columns if c != "lna"}) for g in ("cash", "inv", "wc", "oth")]
    ex = Q[(Q.burn == 1) & (Q.A >= 2e9)].copy()
    pick = lambda g: [dict(name=r["name"], tic=r.tic, cy=int(r.cy), **{k: R3(getattr(r, v) / 1e9, 2) for k, v in dict(ni="ni", fcf="fcf", capex="capex", dep="dppe", cfo="cfo").items()},
                           wcbn=R3(r.nwc * r.A / 1e9, 2), op=R3(100 * r.op, 1)) for _, r in g.iterrows()]
    res["examples"] = {k: pick(ex[ex[k] == 1].nlargest(12, "A")) for k in K}

    stay = []
    for h in (1, 3, 5):
        z = lead(u, ["q", "op"], h)
        z = z[(z.cy <= u.cy.max() - h) & (z.q == 3)].copy()
        z["alive"] = z[f"op_f{h}"].notna() * 1.0
        z["stay"] = ((z[f"q_f{h}"] == 3) * 1.0).where(z.alive == 1)
        z["strict"] = (z[f"q_f{h}"] == 3) * 1.0
        g = np.select([z.b_inv == 1, z.b_wc == 1, z.b_oth == 1], ["inv", "wc", "oth"], "cash")
        r = dict(h=h, n=len(z), raw={k: R3(100 * v, 1) for k, v in z.groupby(g).stay.mean().items()},
                 cnt={k: int(v) for k, v in z.groupby(g).alive.sum().items()}, alive={k: R3(100 * v, 1) for k, v in z.groupby(g).alive.mean().items()}, m=[])
        for lab, y, c in (("none", "stay", []), ("op", "stay", ["op", "op_l1"]), ("full", "stay", FULL), ("exit", "strict", FULL)):
            m = fe(z, y, K + c)
            r["m"].append(dict(spec=lab, **{k: cf(m, k) for k in K}, wcVinv=lin(m, dict(b_inv=1, b_wc=-1)), acVinv=lin(m, dict(b_inv=1, b_wc=-.5, b_oth=-.5))))
            if lab == "full":
                r["tost"] = {k: [dict(b=b, p=tost(cf(m, k), b, m.G - 1)) for b in (.05, .10, .15)] for k in K}
                r["wild"] = {k: wild(m, {k: 1}) for k in K}
        # two-way split with the published labels, and a sharp version (one part at least twice the other)
        two = fe(z, "stay", ["bi", "ba"] + FULL)
        r["two"] = dict(inv=cf(two, "bi"), acc=cf(two, "ba"), diff=lin(two, dict(bi=1, ba=-1)), wildDiff=wild(two, dict(bi=1, ba=-1)), wildAcc=wild(two, dict(ba=1)))
        z["si"] = ((z.burn == 1) & (z.ninv >= 2 * z.acc.clip(lower=0)) & (z.ninv > 0)) * 1.0
        z["sa"] = ((z.burn == 1) & (z.acc >= 2 * z.ninv.clip(lower=0)) & (z.acc > 0)) * 1.0
        z["sm"] = z.burn - z.si - z.sa
        sh = fe(z, "stay", ["si", "sa", "sm"] + FULL)
        r["sharp"] = dict(inv=cf(sh, "si"), acc=cf(sh, "sa"), nInv=int(z.si.sum()), nAcc=int(z.sa.sum()))
        # who paid for the burn: the largest of net equity issued, other financing (mostly debt), own cash
        eq, need = -z.eqp, -z.fcfa
        debt = z.fina + z.eqp
        own = need - z.fina
        src = pd.DataFrame(dict(eq=eq, debt=debt, own=own)).where(z.burn == 1).astype(float)
        for k in src:
            z["f_" + k] = ((src[k] == src.max(axis=1)) & (z.burn == 1)) * 1.0
        F = ["f_eq", "f_debt", "f_own"]
        mf = fe(z, "stay", F + FULL)
        r["fund"] = {k[2:]: dict(cf(mf, k), n=int(z[k].sum()), raw=R3(100 * z[z[k] == 1].stay.mean(), 1)) for k in F}
        stay.append(r)
    res["stay"] = stay

    # outcomes across the free-cash-flow distribution, net of controls
    z = lead(u, ["q", "op"], 3)
    z = z[(z.cy <= u.cy.max() - 3) & (z.q == 3) & z.op_f3.notna()].dropna(subset=FULL).copy()
    z["dop"] = z.op_f3 - z.op
    for y in ("dop",):
        t = z[[y] + FULL].sub(z[[y] + FULL].groupby(z.iy).transform("mean"))
        z["r"] = t[y] - np.asarray(t[FULL]) @ np.linalg.lstsq(np.asarray(t[FULL]), np.asarray(t[y]), rcond=None)[0]
    cut = [-1, -.05, 0, .03, .06, .09, .12, .16, .22, 9]
    z["bin"] = pd.cut(z.fcfa, cut, labels=False)
    z["hi"] = z.ninv > z.groupby("cy").ninv.transform("median")
    out = []
    for (b, hi), g in z.groupby(["bin", "hi"]):
        yb = g.groupby("cy").r.mean()
        se = g.r.std() / len(g) ** .5
        out.append(dict(bin=int(b), hi=bool(hi), x=R3(100 * g.fcfa.median(), 1), y=R3(100 * g.r.mean(), 2), se=R3(100 * se, 2), n=len(g)))
    res["dist"] = out

    # matched event study: first year of negative FCF
    e = u
    for h in range(1, 6):
        e = lead(e, ["op"], h)
    L = u[["cik", "cy", "fcfa"]].assign(cy=u.cy + 1).rename(columns=dict(fcfa="fcfa_l1"))
    e = e.merge(L, on=["cik", "cy"], how="left")
    z = e[(e.q == 3) & (e.cy <= 2022)].dropna(subset=["op", "op_l1", "lna", "gs", "fcfa_l1"])
    F = ["op", "op_l1", "lna", "gs"]
    sd, ctl, ev = z[F].std(), z[(z.fcfa >= 0) & (z.fcfa_l1 >= 0)], {}
    for lab, col0 in (("inv", "bi"), ("acc", "ba")):
        E, P = z[(z[col0] == 1) & (z.fcfa_l1 >= 0)], []
        for i, r in E.iterrows():
            c = ctl[ctl.cy == r.cy]
            ci = c[c.ind == r.ind]
            c = ci if len(ci) >= 5 else c
            P.append((i, (((c[F] - r[F].astype(float)) / sd) ** 2).sum(axis=1).nsmallest(3).index))
        path = []
        for k, col in [(-1, "op_l1"), (0, "op")] + [(h, f"op_f{h}") for h in range(1, 6)]:
            gap = np.array([(z.at[i, col] - z.loc[j, col].mean()) - (z.at[i, "op"] - z.loc[j, "op"].mean()) for i, j in P])
            gap = gap[~np.isnan(gap)]
            path.append(dict(k=k, gap=R3(100 * gap.mean(), 2), se=R3(100 * gap.std(ddof=1) / len(gap) ** 0.5, 2), n=len(gap)))
        ev[lab] = dict(events=len(P), path=path)
    res["event"] = ev
    write("burn", res)


def slopes(u, h, y="oi", ctl=("op", "op_l1", "nwc", "nonwc", "lna", "gs"), qcol="q", fes=("iy",), w=None, scale=1.0):
    """Future change in operating income per dollar of net investment, by profitability tercile."""
    z = u if f"{y}_f{h}" in u else lead(u, [y], h)
    z = z[(z.cy <= u.cy.max() - h) & z[qcol].notna()].copy()
    z["dy"] = wins(scale * (z[f"{y}_f{h}"] - z[y]) / z.A, z.cy)
    for k in (1, 3):
        z[f"z{k}"] = (z[qcol] == k) * 1.0
        z[f"n{k}"] = z.ninv * z[f"z{k}"]
    m = fe(z, "dy", ["ninv", "n1", "n3", "z1", "z3"] + list(ctl), fes, w)
    return m, dict(q1=dict(ninv=1, n1=1), q2=dict(ninv=1), q3=dict(ninv=1, n3=1), gap=dict(n3=1, n1=-1))


def stage_payoff():
    """What a dollar of net investment is followed by, against zero and against a 10% hurdle."""
    u = universe()
    res = dict(rows=[])
    for lab, kw in [("Main", {}), ("Firm fixed effects", dict(fes=("cik", "iy"))), ("Terciles from the prior year", dict(qcol="q_l1"))]:
        for h in (1, 3, 5):
            m, W = slopes(u, h, **kw)
            r = dict(spec=lab, h=h, n=m.nn, **{k: lin(m, w) for k, w in W.items()})
            r["hurdle"] = {k: float(f"{stats.t.cdf(lin(m, W[k], .10)['t'], m.G - 1):.3g}") for k in ("q1", "q2", "q3")}  # H0: slope >= 0.10
            if h == 3 and lab == "Main":
                r["wild"] = {k: wild(m, W[k]) for k in ("q3", "gap")}
            res["rows"].append(r)
    # non-overlapping three-year windows, one regression per starting offset
    z, off = lead(u, ["oi"], 3), []
    for o in range(3):
        m, W = slopes_sub(z, 3, o)
        off.append({k: lin(m, W[k]) for k in ("q3", "gap")})
    res["nonoverlap"] = off
    # finer look at the top tercile and at heavy spenders inside it
    z = u.copy()
    z["dec"] = z.groupby("cy").op.transform(lambda x: pd.qcut(x, 10, labels=False)) + 1
    d = lead(z, ["oi"], 3)
    d = d[d.cy <= u.cy.max() - 3].copy()
    d["dy"] = wins((d.oi_f3 - d.oi) / d.A, d.cy)
    dd = []
    for k in range(1, 11):
        m = fe(d[d.dec == k], "dy", ["ninv", "op", "op_l1", "nwc", "nonwc", "lna", "gs"])
        dd.append(dict(dec=k, n=m.nn, **cf(m, "ninv")))
    res["deciles"] = dd
    # capex surges among large quality firms, all firm-years and one per firm
    b = u[(u.q == 3) & (u.A >= 1e9) & (u.dppe > 0)].copy()
    b["kd"] = b.capex / b.dppe
    b["bin"] = pd.cut(b.kd, [-1, 1, 1.5, 2, 3, 1e9], labels=["< 1×", "1–1.5×", "1.5–2×", "2–3×", "≥ 3×"])
    z = lead(b, [], 3).merge(u[["cik", "cy", "om", "dar", "oi", "rev", "q"]].assign(cy=u.cy - 3), on=["cik", "cy"], how="left", suffixes=("", "_f"))
    z = z[z.cy <= u.cy.max() - 3].copy()
    sur = []
    for lab, g in z.groupby("bin", observed=True):
        for once, v in ((False, g), (True, g.sort_values("kd", ascending=False).drop_duplicates("cik"))):
            w = v[v.om_f.notna()]
            sur.append(dict(bin=lab, once=once, n=len(v), firms=int(v.cik.nunique()), om0=R3(100 * w.om.median(), 1),
                            dom=R3(100 * (w.om_f - w.om).median(), 1), ddar=R3(100 * (w.dar_f - w.dar).median(), 1),
                            fall=R3(100 * (w.om_f < w.om).mean(), 0), oix=R3((w.oi_f / w.oi).median(), 2),
                            revx=R3((w.rev_f / w.rev).median(), 2), stay=R3(100 * (w.q_f == 3).mean(), 0)))
    z["dom"], z["s3"] = wins(z.om_f - z.om, z.cy), (z.kd >= 3) * 1.0
    m = fe(z, "dom", ["s3", "om", "dar", "lna", "gs"])
    res["surge"], res["surgeReg"] = sur, dict(cf(m, "s3"), wild=wild(m, dict(s3=1)), n=m.nn)
    x = u[u.cy >= 2010]
    res["support"] = dict(p99=R3(100 * x.cx.quantile(.99), 1), p95=R3(100 * x.cx.quantile(.95), 1),
                          kd99=R3((x.capex / x.dppe.where(x.dppe > 0)).quantile(.99), 1), kd95=R3((x.capex / x.dppe.where(x.dppe > 0)).quantile(.95), 1))
    write("payoff", res)


def slopes_sub(z, h, o):
    return slopes(z[((z.cy - 2010) % h == o) | (z.cy == z.cy.max())], h)


def stage_robust():
    """Two key estimates across definitions, periods, denominators and inference."""
    base = universe()
    out = []

    def add(group, lab, u, zf=None, **kw):
        z = lead(u, ["nia"], 1)
        z = z[z.wcok]
        z = z if zf is None else z[zf(z)]
        m = fe(z, "nia_f1", PARTS, w=kw.get("w"))
        v = lead(u, ["oi"], 3)
        m2, W = slopes(v if zf is None else v[zf(v) | (v.cy == v.cy.max())], 3, **kw)
        out.append(dict(group=group, label=lab, gap=lin(m, dict(ninv=1, nwc=-1)), pay=lin(m2, W["q3"])))

    add("Base case", "Base case", base)
    for lab, c in (("Gross profitability", "gpa"), ("Return on invested capital", "roic")):
        u = base[base[c].notna()].copy()
        u["q"] = u.groupby("cy")[c].transform(lambda x: pd.qcut(x, 3, labels=False)) + 1
        add("Quality", lab, u)
    u = base.copy()
    r = u.groupby("iy").op.rank(pct=True)
    u["q"] = np.select([r > 2 / 3, r > 1 / 3], [3, 2], 1)
    add("Quality", "Rank within industry", u)
    u = base.merge(base[["cik", "cy", "op"]].assign(cy=base.cy + 2).rename(columns=dict(op="op_l2")), on=["cik", "cy"], how="left")
    u["avg3"] = u[["op", "op_l1", "op_l2"]].mean(axis=1, skipna=False)
    u = u[u.avg3.notna()].copy()
    u["q"] = u.groupby("cy").avg3.transform(lambda x: pd.qcut(x, 3, labels=False)) + 1
    add("Quality", "Three-year average profitability", u)
    for lab, k in (("All D&A netted off capex", "da"), ("Plus finance-lease payments", "lease"), ("Plus acquisitions", "acq"), ("Plus capitalized R&D", "rd")):
        add("Net investment", lab, universe(ninv=k))
    add("Period", "Before 2020", base, lambda z: z.cy < 2020)
    add("Period", "2020 onward", base, lambda z: z.cy >= 2020)
    add("Sample", "Without oil and gas", universe(energy=False))
    add("Sample", "Without drug makers", base[base.ind != "Drugs"])
    add("Sample", "Assets of $1bn or more", base[base.A >= 1e9])
    add("Outliers", "Dropped rather than capped", universe(trim="drop"))
    add("Outliers", "Weighted by assets", base, w="A")
    add("Fixed effects", "Firm and industry × year", base, fes=("cik", "iy"))
    # leave one year out
    z, p = lead(base, ["nia"], 1), []
    z = z[z.wcok]
    for y in range(2011, 2025):
        p.append(fe(z[z.cy != y], "nia_f1", PARTS).params)
    p = pd.DataFrame(p)
    z = lead(base, ["oi"], 3)
    s = []
    for y in range(2011, 2023):
        m, W = slopes(z[z.cy != y], 3)
        s.append(lin(m, W["q3"])["b"])
    g = p.ninv - p.nwc
    write("robust", dict(rows=out, loo=dict(gapLo=R3(g.min()), gapHi=R3(g.max()), payLo=min(s), payHi=max(s))))


def stage_roic():
    """Return on existing capital against return on new capital."""
    u = universe()
    R = u[["cik", "cy", "roic"]].assign(cy=u.cy + 3).rename(columns=dict(roic="roic_l3"))
    u = u.merge(R, on=["cik", "cy"], how="left")
    H = 0.10
    z = lead(u, ["op", "q", "roic", "om"], 3)
    z = z[z.roiic.notna() & z.roic_l3.notna() & z.roic.notna()].copy()
    z["old"], z["new"] = z.roic_l3 >= H, z.roiic >= H
    z["quad"] = np.select([z.old & z.new, z.old & ~z.new, ~z.old & z.new], ["comp", "trap", "turn"], "low")
    f = z[(z.cy <= u.cy.max() - 3) & z.roic_f3.notna()]
    res = dict(n=len(z), defined=R3(100 * u[u.cy >= 2013].roiic.notna().mean(), 0), quads=[])
    for k in ("comp", "trap", "turn", "low"):
        g, a = f[f.quad == k], z[z.quad == k]
        res["quads"].append(dict(quad=k, share=R3(100 * len(a) / len(z), 0), n=len(g), roic0=R3(100 * g.roic_l3.median(), 1), roic=R3(100 * g.roic.median(), 1), roiic=R3(100 * g.roiic.median(), 1),
                                 roic3=R3(100 * g.roic_f3.median(), 1), dom=R3(100 * (g.om_f3 - g.om).median(), 1), good=R3(100 * (g.roic_f3 >= H).mean(), 0)))
    # among firms still earning a good return today, does a low return on new capital predict anything?
    g = f[(f.roic >= H) & f.old].copy()
    g["trap"], g["droic"], g["keep"], g["dom"] = (g.quad == "trap") * 1.0, wins(g.roic_f3 - g.roic, g.cy), (g.roic_f3 >= H) * 1.0, wins(g.om_f3 - g.om, g.cy)
    C = ["om", "lna", "gs", "ninv", "nwc"]
    B = [pd.get_dummies(pd.qcut(g[c], 10, labels=False), prefix=c).astype(float).iloc[:, 1:] for c in ("roic", "roic_l3")]
    g = pd.concat([g] + B, axis=1)
    res["test"] = {lab: {y: cf(fe(g, y, ["trap"] + c), "trap") for y in ("keep", "droic")}
                   for lab, c in (("raw", []), ("now", list(B[0]) + C), ("both", list(B[0]) + list(B[1]) + C))}
    res["testN"] = len(g)
    res["byYear"] = [dict(year=int(y), trap=R3(100 * (x[x.old].quad == "trap").mean(), 0)) for y, x in z.groupby("cy")]
    write("roic", res)


def stage_score():
    """Adjusted quality score, and a head-to-head of equal-sized exclusion screens."""
    u = universe()
    u = u[u.cy >= 2013].copy()
    z = lead(u, ["q", "op", "roic", "om"], 3)
    z["dop"], z["dom"] = wins(z.op_f3 - z.op, z.cy), wins(z.om_f3 - z.om, z.cy)
    f = z[z.cy <= u.cy.max() - 3]
    res = dict(strat=[], screen=[])
    u["qfcf"] = u.qbase + u.groupby("cy").fcfa.rank(pct=True)
    f = f.merge(u[["cik", "cy", "qfcf"]], on=["cik", "cy"])
    S = dict(base=lambda d: d.qbase, fcf=lambda d: d.qfcf, acc=lambda d: d.qbase + d.r_acc, new=lambda d: d.qbase + d.r_new, adj=lambda d: d.qadj)
    ics = {}
    for k, fn in S.items():
        a = f.assign(s=fn(f))
        t = a[a.groupby("cy").s.rank(pct=True) > 2 / 3]
        full = u.assign(s=fn(u))
        top = full[full.groupby("cy").s.rank(pct=True) > 2 / 3]
        sets = {y: set(g.cik) for y, g in top.groupby("cy")}
        alive = {y: set(g.cik) for y, g in full.groupby("cy")}
        to = np.mean([1 - len(sets[y] & sets[y + 1]) / max(1, len(sets[y] & alive[y + 1])) for y in list(sets)[:-1]])
        ics[k] = a[a.op_f3.notna()].groupby("cy").apply(lambda g: g.s.corr(g.op_f3, method="spearman"), include_groups=False)
        v = t[t.op_f3.notna()]
        res["strat"].append(dict(key=k, n=len(v), good=R3(100 * (v.q_f3 == 3).mean(), 1), roic3=R3(100 * v.roic_f3.median(), 1), dom=R3(100 * v.dom.median(), 2),
                                 turn=R3(100 * to, 0), ic=R3(ics[k].mean(), 3)))
    for x in res["strat"][1:]:
        d = ics[x["key"]] - ics["base"]
        t, n = d.mean() / (d.std(ddof=1) / len(d) ** .5), len(d)
        x["dic"] = dict(b=R3(d.mean(), 4), t=R3(t, 1), p=R3(2 * stats.t.sf(abs(t), n - 1), 3))
    # each screen drops the worst tenth of the top base-score tercile
    t = f[f.groupby("cy").qbase.rank(pct=True) > 2 / 3].copy()
    t["stay"] = ((t.q_f3 == 3) * 1.0).where(t.op_f3.notna())
    t["raq"] = t.r_acc + t.r_dep + t.r_new
    drops = {}
    for k, c, lo in (("fcf", "fcfa", True), ("acc", "acc", False), ("inv", "ninv", False), ("dep", "ninvr", False), ("new", "roiic", True), ("raq", "raq", True)):
        pr = t.groupby("cy")[c].rank(pct=True)
        d = ((pr <= .1) if lo else (pr > .9)) * 1.0
        t["d"] = d
        drops[k] = set(t.index[d == 1])
        m, m2, mc = fe(t, "stay", ["d"], ("cy",)), fe(t, "dop", ["d"], ("cy",)), fe(t, "stay", ["d", "op", "op_l1", "lna", "gs"])
        res["screen"].append(dict(key=k, n=int(d.sum()), stay=R3(100 * t[t.d == 1].stay.mean(), 1), kept=R3(100 * t[t.d == 0].stay.mean(), 1),
                                  diff=cf(m, "d"), ctl=cf(mc, "d"), dop=cf(m2, "d")))
    res["overlapFcfInv"] = R3(100 * len(drops["fcf"] & drops["inv"]) / len(drops["fcf"]), 0)
    res["overlapFcfAcc"] = R3(100 * len(drops["fcf"] & drops["acc"]) / len(drops["fcf"]), 0)
    # the 59 companies of the ROE article
    c = pd.DataFrame(json.loads((OUT.parents[1] / "2026-04-15-profit-dupont" / "data" / "companies.json").read_text(encoding="utf-8")))
    a = universe(min_assets=25e6).sort_values("cy").drop_duplicates("tic", keep="last").set_index("tic")
    c = c[c.quality.notna()].copy()
    for k in ("acc", "ninvr", "roiic"):
        c[k] = c.ticker.map(a[k])
    zz = lambda x: ((x - x.mean()) / x.std()).clip(-3, 3).fillna(0)
    c["adj"] = c.quality - zz(c.acc) - zz(c.ninvr) + zz(c.roiic)
    c["accOnly"] = c.quality - zz(c.acc)
    for k in ("quality", "adj", "accOnly"):
        c["rk_" + k] = c[k].rank(ascending=False).astype(int)
    c["mv"] = c.rk_quality - c.rk_adj
    row = lambda r: dict(tic=r.ticker, q=R3(r.quality, 1), adj=R3(r.adj, 1), r0=int(r.rk_quality), r1=int(r.rk_adj), rAcc=int(r.rk_accOnly), acc=R3(100 * r.acc, 1), dep=R3(100 * r.ninvr, 1), new=R3(100 * r.roiic, 0))
    res["dupontN"], res["dupontMatched"] = len(c), int(c.acc.notna().sum())
    res["dupont"] = [row(r) for r in c.itertuples() if r.ticker in HYP or abs(r.mv) >= 8 or r.rk_quality <= 5]
    write("score", res)


# ---------------------------------------------------------- ML and DML -----
FEAT = dict(profitability=["op", "op_l1", "gpa", "om", "indop"], growth=["gs", "ag", "acqa", "indgs"],
            size=["lna"], payout=["paya", "lev", "cashA"], intangibles=["rda", "sbca"],
            capital=["dep", "ppea"], cash=["cfoa", "fcfa", "nwc", "nonwc", "ninv", "indninv"])
ALLX = [c for v in FEAT.values() for c in v]
XGB = dict(n_estimators=250, max_depth=3, learning_rate=0.04, subsample=0.7, colsample_bytree=0.6,
           min_child_weight=20, reg_lambda=5, n_jobs=8, random_state=0)


def ml_panel():
    u = universe()
    for h in (1, 3, 5):
        u = lead(u, ["op", "oi", "q", "roic", "om"], h)
    g = u.groupby(["cy", "ind"])
    u["indop"], u["indninv"], u["indgs"] = g.op.transform("median"), g.ninv.transform("mean"), g.gs.transform("median")
    return u


def stage_ml():
    import xgboost as xgb
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    u = ml_panel()
    z = u[(u.q == 3) & (u.cy <= 2022) & u.op_f3.notna()].copy()
    z["y"] = (z.q_f3 == 3) * 1
    sets = {"all": ALLX, **{f"no_{k}": [c for c in ALLX if c not in v] for k, v in FEAT.items()}}
    parts = []
    for T in range(2016, 2023):  # train only on outcomes already known at T
        tr, te = z[z.cy <= T - 3], z[z.cy == T].copy()
        med = tr[ALLX].median()
        te["op_only"] = te.op
        for nm, c in sets.items():
            te["G_" + nm] = xgb.XGBClassifier(**XGB).fit(tr[c], tr.y).predict_proba(te[c])[:, 1]
            L = make_pipeline(StandardScaler(), LogisticRegression(C=0.1, max_iter=500))
            te["L_" + nm] = L.fit(tr[c].fillna(med[c]), tr.y).predict_proba(te[c].fillna(med[c]))[:, 1]
        parts.append(te)
    o = pd.concat(parts).reset_index(drop=True)
    cols = ["op_only"] + [f"{a}_{b}" for a in "GL" for b in sets]
    auc = lambda s: {c: roc_auc_score(s.y, s[c]) for c in cols}
    base, burn = auc(o), auc(o[o.burn == 1])
    from sklearn.metrics import brier_score_loss, log_loss
    pri = o.cy.map({T: z[z.cy <= T - 3].y.mean() for T in range(2016, 2023)})
    pr = dict(base=pri, L=o.L_all, G=o.G_all)
    yr = {c: [roc_auc_score(g.y, g[c]) for _, g in o.groupby("cy")] for c in ("op_only", "L_all", "G_all")}
    o["risk"] = 5 - o.groupby("cy").L_all.transform(lambda x: pd.qcut(x, 5, labels=False))
    extra = dict(brier={k: R3(brier_score_loss(o.y, v), 4) for k, v in pr.items()}, logloss={k: R3(log_loss(o.y, v), 4) for k, v in pr.items()},
                 yearAuc={k: dict(mean=R3(np.mean(v)), lo=R3(min(v)), hi=R3(max(v))) for k, v in yr.items()},
                 risk=[dict(q=int(k), n=len(g), pred=R3(100 * (1 - g.L_all.mean()), 0), real=R3(100 * (1 - g.y.mean()), 0), droic=R3(100 * (g.roic_f3 - g.roic).median(), 1),
                            dom=R3(100 * (g.om_f3 - g.om).median(), 1)) for k, g in o.groupby("risk")])
    rng, idx = np.random.default_rng(7), list(o.groupby("cik").indices.values())
    D, B = [], []
    for _ in range(300):
        s = o.iloc[np.concatenate([idx[i] for i in rng.integers(0, len(idx), len(idx))])]
        a, b = auc(s), auc(s[s.burn == 1])
        D.append({**{"ml_op": a["G_all"] - a["op_only"], "ml_logit": a["G_all"] - a["L_all"]},
                  **{k: a["G_all"] - a[f"G_no_{k}"] for k in FEAT}, **{"L" + k: a["L_all"] - a[f"L_no_{k}"] for k in FEAT}})
        B.append(b)
    D, B = pd.DataFrame(D), pd.DataFrame(B)
    ci = lambda s: [R3(s.quantile(0.025)), R3(s.quantile(0.975))]
    write("ml", dict(
        **extra, n=len(o), nBurn=int(o.burn.sum()), base=R3(100 * o.y.mean(), 1), baseBurn=R3(100 * o[o.burn == 1].y.mean(), 1),
        nTrainPanel=len(z), auc={k: R3(base[k]) for k in ("op_only", "L_all", "G_all")},
        aucBurn={k: dict(v=R3(burn[k]), ci=ci(B[k])) for k in ("op_only", "L_all", "G_all")},
        vsOp=dict(v=R3(base["G_all"] - base["op_only"]), ci=ci(D.ml_op)),
        vsLogit=dict(v=R3(base["G_all"] - base["L_all"]), ci=ci(D.ml_logit)),
        drop=[dict(block=k, k=len(FEAT[k]), v=R3(base["G_all"] - base[f"G_no_{k}"], 4), ci=ci(D[k]),
                   lv=R3(base["L_all"] - base[f"L_no_{k}"], 4), lci=ci(D["L" + k])) for k in FEAT]))


def stage_dml():
    """Partially linear double ML: XGBoost nuisances, 5-fold cross-fitting by firm."""
    import xgboost as xgb
    from sklearn.model_selection import GroupKFold

    u = ml_panel()
    out = []

    def dml(d, y, t, ctrl):
        d = d.dropna(subset=[y, t])
        Z = np.column_stack([d[ctrl].astype(float).values, pd.get_dummies(d.cy).astype(float).values])
        Y, T, ry, rt = d[y].values, d[t].values, np.zeros(len(d)), np.zeros(len(d))
        for a, b in GroupKFold(5).split(Z, groups=d.cik):
            ry[b] = Y[b] - xgb.XGBRegressor(**XGB).fit(Z[a], Y[a]).predict(Z[b])
            rt[b] = T[b] - xgb.XGBRegressor(**XGB).fit(Z[a], T[a]).predict(Z[b])
        g = np.column_stack([pd.factorize(d.cik)[0], pd.factorize(d.cy)[0]])
        m = sm.OLS(ry, sm.add_constant(rt)).fit(cov_type="cluster", cov_kwds={"groups": g})
        c = stats.t.ppf(0.975, d.cy.nunique() - 1) * m.bse[1]
        return dict(n=len(d), b=R3(m.params[1]), t=R3(m.tvalues[1], 2), lo=R3(m.params[1] - c), hi=R3(m.params[1] + c),
                    r2t=R3(1 - rt.var() / T.var()), r2y=R3(1 - ry.var() / Y.var()))

    base = [c for c in ALLX if c not in ("cfoa", "fcfa", "ag", "nwc", "nonwc", "ninv")]
    for h in (1, 3, 5):
        v = u[(u.cy <= u.cy.max() - h) & (u.q == 3)].copy()
        v["dop"], v["doi"] = v[f"op_f{h}"] - v.op, wins((v[f"oi_f{h}"] - v.oi) / v.A, v.cy)
        for t, other in (("ninv", ["nwc", "nonwc"]),):
            for y in ("dop", "doi"):
                out.append(dict(h=h, treat=t, y=y, **dml(v, y, t, base + other)))
    write("dml", out)


# --------------------------------------------------- CRSP sorts, 1963- -----
def blocks(name):
    L, out, title, i = zread(name), {}, "", 0
    while i < len(L):
        s = L[i]
        if s.startswith(","):
            c, rows, j = [x.strip() for x in s.split(",")[1:]], [], i + 1
            while j < len(L) and re.match(r"\s*\d{4,6}\s*,", L[j]):
                rows.append([float(x) for x in L[j].split(",")])
                j += 1
            df = pd.DataFrame(rows).set_index(0)
            df.columns, df.index = c, df.index.astype(int)
            out[title.strip() or f"b{len(out)}"] = df.where(df > -99)
            i, title = j, ""
            continue
        if s.strip():
            title = s
        i += 1
    return out


FAC = ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "MOM"]


def factors():
    F = next(iter(blocks("F-F_Research_Data_5_Factors_2x3").values()))
    M = next(iter(blocks("F-F_Momentum_Factor").values()))
    M.columns = ["MOM"]
    return F.join(M)


def nw(y, X=None, lags=6):
    X = np.ones((len(y), 1)) if X is None else sm.add_constant(X)
    return sm.OLS(y, X).fit(cov_type="HAC", cov_kwds={"maxlags": lags})


def mu(y, X=None):
    m = nw(y, X)
    return dict(m=R3(12 * m.params.iloc[0], 1), t=R3(m.tvalues.iloc[0], 1), p=R3(m.pvalues.iloc[0], 4))


def stage_crsp():
    F, b = factors(), blocks("25_Portfolios_OP_INV_5x5")
    out = dict(sets={})
    for w, key in (("vw", "Average Value Weighted Returns -- Monthly"), ("ew", "Average Equal Weighted Returns -- Monthly")):
        P = b[key]
        P.columns = [f"{o}{i}" for o in range(1, 6) for i in range(1, 6)]
        P = P.loc[P.index.isin(F.index)]
        f = F.loc[P.index]
        S = {"premLo": P["51"] - P["11"], "premHi": P["55"] - P["15"], "spendGood": P["55"] - P["51"], "spendBad": P["15"] - P["11"]}
        S["did"] = S["premHi"] - S["premLo"]
        r = dict(cells=[[R3(12 * (P[f"{o}{i}"] - f.RF).mean(), 1) for i in range(1, 6)] for o in range(1, 6)], spreads={})
        for k, s in S.items():
            r["spreads"][k] = dict(full=mu(s), early=mu(s.loc[:199212]), mid=mu(s.loc[199301:200912]), late=mu(s.loc[201001:]),
                                   ff3=mu(s, f[FAC[:3]]), ff5=mu(s, f[FAC[:5]]), ff6=mu(s, f[FAC]))
        prem = [P[f"5{i}"] - P[f"1{i}"] for i in range(1, 6)]
        r["premByInv"] = [mu(s) for s in prem]
        out["sets"][w] = r
        if w == "vw":
            c = pd.DataFrame({"hi": (1 + S["premHi"] / 100).cumprod(), "lo": (1 + S["premLo"] / 100).cumprod()})
            c = c[(c.index % 100) % 6 == 0]
            out["curve"] = [dict(date=f"{i // 100}-{i % 100:02d}-28", hi=R3(np.log10(a), 3), lo=R3(np.log10(z), 3)) for i, a, z in c.itertuples()]
            out["start"], out["end"], out["T"] = int(P.index[0]), int(P.index[-1]), len(P)
    S = blocks("32_Portfolios_ME_OP_INV_2x4x4")
    P = S["Average Value Weighted Returns -- Monthly"] if "Average Value Weighted Returns -- Monthly" in S else next(iter(S.values()))
    P.columns = [f"{s}{o}{i}" for s in "SB" for o in range(1, 5) for i in range(1, 5)]
    P = P.loc[P.index.isin(F.index)]
    out["size"] = {s: dict(premLo=mu((P[f"{s}41"] - P[f"{s}11"]).dropna()), premHi=mu((P[f"{s}44"] - P[f"{s}14"]).dropna()),
                           spendGood=mu((P[f"{s}44"] - P[f"{s}41"]).dropna()), spendBad=mu((P[f"{s}14"] - P[f"{s}11"]).dropna()),
                           did=mu((P[f"{s}44"] - P[f"{s}14"] - P[f"{s}41"] + P[f"{s}11"]).dropna())) for s in "SB"}
    write("crsp", out)


JKP = ["op_at", "cop_at", "oaccruals_at", "cowc_gr1a", "capx_gr1", "ppeinv_gr1a"]


def stage_jkp():
    """Survivorship-free check: published long-short factors (Jensen, Kelly and Pedersen), signed so that the predicted return is positive."""
    F, out = factors(), []
    for w in ("vw_cap", "ew"):
        z = zipfile.ZipFile(C / "jkp" / f"{w}.zip")
        d = pd.read_csv(z.open(z.namelist()[0]))
        t = pd.to_datetime(d.date)
        P = 100 * d.assign(m=t.dt.year * 100 + t.dt.month).pivot_table(index="m", columns="name", values="ret").loc[196307:]
        for n in JKP:
            y = P[n].dropna()
            y = y[y.index.isin(F.index)]
            out.append(dict(w=w, key=n, full=mu(y), early=mu(y.loc[:201012]), late=mu(y.loc[201101:]), alpha=mu(y, F.loc[y.index, FAC]), end=int(y.index[-1])))
        # cash-based against accrual-based profitability
        y, x = P["cop_at"].dropna(), P["op_at"]
        y = y[y.index.isin(F.index)]
        m = nw(y, pd.concat([x.loc[y.index].rename("x"), F.loc[y.index, [c for c in FAC if c != "RMW"]]], axis=1))
        l = y.loc[201101:]
        m2 = nw(l, pd.concat([x.loc[l.index].rename("x"), F.loc[l.index, [c for c in FAC if c != "RMW"]]], axis=1))
        out.append(dict(w=w, key="cop_vs_op", full=dict(m=R3(12 * m.params.iloc[0], 1), t=R3(m.tvalues.iloc[0], 1), p=R3(m.pvalues.iloc[0], 4)),
                        late=dict(m=R3(12 * m2.params.iloc[0], 1), t=R3(m2.tvalues.iloc[0], 1), p=R3(m2.pvalues.iloc[0], 4))))
    write("jkp", out)


# ------------------------------------------------------- listed stocks -----
def stock_panel():
    cache = C / "stock.parquet"
    if cache.exists():
        return pd.read_parquet(cache)
    u = universe(min_assets=25e6, min_rev=10e6)
    sh = []
    for k, t in enumerate(q.SHARES):
        for p in (C / "frames").glob(t + "__CY????.json.gz"):
            y = int(p.name.split("__CY")[1][:4])
            sh += [(r[0], y, r[3], 2000 + int(r[4].split("-")[1]), k) for r in q.load(p)]
    sh = pd.DataFrame(sh, columns=["cik", "cy", "sh", "fy", "k"]).sort_values("k").drop_duplicates(["cik", "cy"])
    u = u[u.tenk & u.tic.notna()].merge(sh.drop(columns="k"), on=["cik", "cy"], how="left")
    out = []
    for tic, g in u.groupby("tic"):
        p = C / "px" / f"{tic}.json.gz"
        j = q.load(p) if p.exists() else None
        if not j:
            continue
        d = pd.DataFrame({"c": j["close"], "a": j["adj"], "v": j["vol"]}, dtype=float,
                         index=pd.to_datetime(j["ts"], unit="s").to_period("M"))
        d = d[~d.index.duplicated(keep="first") & (d.a > 0) & (d.c > 0)]
        if len(d) < 14:
            continue
        d = d.reindex(pd.period_range(d.index.min(), d.index.max(), freq="M"))
        g = g[g.cik == g.sort_values("cy").cik.iloc[-1]].sort_values("end").drop_duplicates("end", keep="last")
        # share counts as last reported, then restated for splits after that filing
        sp = [(pd.Timestamp(s, unit="s"), f) for s, f in j["splits"]]
        fil = [pd.Timestamp(int(f) if f == f else e.year, e.month, min(e.day, 28)) + pd.DateOffset(months=2) for f, e in zip(g.fy, g.end)]
        adj = pd.Series([s * np.prod([f for t, f in sp if t > x]) for s, x in zip(g.sh, fil)], index=g.index)
        rel = adj / adj.median()
        g["shadj"] = adj.where(rel.between(1 / 30, 30)).ffill().bfill()
        m = pd.DataFrame({"per": d.index, "ret": d.a.pct_change(fill_method=None).values, "c1": d.c.shift(1).values,
                          "dv1": (d.c * d.v).shift(1).values, "mom": (d.a.shift(2) / d.a.shift(12) - 1).values})
        # usable from the month after fiscal year-end + 4 months; dropped once 15 months stale
        m["key"] = m.per.dt.to_timestamp()
        g["avail"] = ((g.end + pd.DateOffset(months=4)).dt.to_period("M") + 1).dt.to_timestamp()
        g["key"] = g.avail
        m = pd.merge_asof(m, g.sort_values("key"), on="key")
        out.append(m[(m.key - m.avail).dt.days < 455])
    s = pd.concat(out, ignore_index=True)
    s["m"] = s.per.dt.year * 100 + s.per.dt.month
    s = s.drop(columns=["per", "key", "avail"])
    s["me"] = s.c1 * s.shadj
    r = s.me / s[["rev", "at"]].max(axis=1)
    s = s[(r > 0.003) & (r < 150) & ~((r > 20) & (s.dv1 / s.me < 0.01))]  # share-unit errors
    s["bm"] = s.be / s.me
    s.to_parquet(cache)
    return s


def stage_returns():
    """Listed stocks with prices today (survivors only): how fragile is the return evidence to a few large names?"""
    F = factors()
    s = stock_panel().sort_values(["tic", "m"])
    s = s[s.ret.notna() & s.m.between(201007, F.index.max())].copy()
    s["xr"] = 100 * s.ret.clip(upper=s.ret.quantile(0.9999)) - s.m.map(F.RF)
    s["mk"] = s.m.map(F["Mkt-RF"])
    g = s.groupby("tic")
    ro = lambda c: g[c].transform(lambda x: x.shift(1).rolling(36, min_periods=12).mean())
    s["xm"], s["mm"], s["xx"] = s.xr * s.mk, s.mk ** 2, s.xr ** 2
    ex, em = ro("xr"), ro("mk")
    s["beta"] = ((ro("xm") - ex * em) / (ro("mm") - em ** 2)).clip(-1, 4)
    s["vol"] = (ro("xx") - ex ** 2).clip(lower=0) ** .5
    s = s[(s.me >= 3e8) & (s.c1 >= 2) & (s.m >= 201107)].copy()
    s["lme"], s["lbm"] = np.log(s.me), np.log(s.bm.where(s.bm > 0))
    s["rk"] = s.groupby("m").me.rank(ascending=False)
    s["r_op"] = s.groupby("m").op.rank(pct=True)
    n = s.groupby("m").size()
    out = dict(start=int(n.index[0]), end=int(n.index[-1]), T=len(n), avgN=int(n.mean()), fm=[], port=[])
    V = ["op", "ninv", "nwc", "nonwc", "lme", "lbm", "mom", "beta", "vol"]

    def fm(x, inter=False):
        B = {}
        for m, h in x.dropna(subset=V).groupby("m"):
            Z = h[V].clip(h[V].quantile(0.01), h[V].quantile(0.99), axis=1)
            Z = (Z - Z.mean()) / Z.std()
            D = pd.get_dummies(h.ind).astype(float).iloc[:, 1:]
            X = [np.ones(len(h)), Z] + ([(Z.op * Z.ninv).values] if inter else [])
            B[m] = np.linalg.lstsq(np.column_stack(X + [D]), h.xr.values, rcond=None)[0][1:len(V) + 1 + inter]
        B = pd.DataFrame(B, index=V + ["inter"] * inter).T
        return {k: mu(B[k]) for k in B if k in ("op", "ninv", "nwc", "nonwc", "inter")}

    top, tech, hyp = s.rk > 10, ~s.ind.isin(["Softw", "Hardw", "Chips", "Telcm"]), ~s.tic.isin(list(HYP) + ["GOOG"])
    for lab, k in (("All stocks", s.op.notna()), ("Without the ten largest", top), ("Without technology", tech), ("Without the five spenders", hyp)):
        out["fm"].append(dict(label=lab, **fm(s[k], True)))
    for lab, k in (("All stocks", s.op.notna()), ("Without the five largest", s.rk > 5), ("Without the ten largest", top), ("Without technology", tech), ("Without the five spenders", hyp)):
        x = s[k & (s.r_op > 2 / 3)].copy()
        for key, c, sgn in (("inv", "ninv", -1), ("acc", "acc", -1), ("fcf", "fcfa", 1)):
            r = x.groupby("m")[c].rank(pct=True)
            pf = lambda m, w: x[m].groupby("m").apply(lambda h: np.average(h.xr, weights=h[w]), include_groups=False)
            y = sgn * (pf(r > 2 / 3, "me") - pf(r < 1 / 3, "me"))
            out["port"].append(dict(label=lab, key=key, vw=mu(y)))
    write("returns", out)


# -------------------------------------------------------- hyperscalers -----
HYP = dict(MSFT=789019, GOOGL=1652044, AMZN=1018724, META=1326801, ORCL=1341439)
TAGS = dict(rev=["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet"], op=["OperatingIncomeLoss"],
            cfo=["NetCashProvidedByUsedInOperatingActivities"],
            capex=["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"],
            dep=["Depreciation", "DepreciationDepletionAndAmortization"], bb=["PaymentsForRepurchaseOfCommonStock"])


def ttm(f, tags):
    """Trailing twelve months from year-to-date facts: YTD + prior fiscal year - prior YTD."""
    r = [(x["start"], x["end"], x["val"], x["filed"], k) for k, t in enumerate(tags)
         for x in f.get(t, {}).get("units", {}).get("USD", []) if "start" in x]
    d = pd.DataFrame(r, columns=["s", "e", "v", "f", "k"])
    d["s"], d["e"] = pd.to_datetime(d.s), pd.to_datetime(d.e)
    d = d.sort_values(["k", "f"], ascending=[False, True]).drop_duplicates(["s", "e"], keep="last")
    d["n"] = ((d.e - d.s).dt.days / 30.4).round()
    fy, yr = d[d.n == 12].set_index("e").v, pd.DateOffset(years=1)
    out = dict(fy)
    for x in d[d.n.isin([3, 6, 9])].itertuples():
        pf = [e for e in fy.index if abs((x.s - e).days) <= 3]
        pr = d[(d.n == x.n) & ((d.e - (x.e - yr)).abs().dt.days <= 5) & ((d.s - (x.s - yr)).abs().dt.days <= 5)]
        if pf and len(pr):
            out.setdefault(x.e, fy[pf[0]] + x.v - pr.v.iloc[0])
    return pd.Series(out).sort_index() / 1e9


def instant(f, tags):
    for t in tags:
        r = [(x["end"], x["filed"], x["val"]) for x in f.get(t, {}).get("units", {}).get("USD", [])]
        if r:
            d = pd.DataFrame(r, columns=["e", "f", "v"]).sort_values("f").drop_duplicates("e", keep="last")
            yield pd.Series(d.v.values / 1e9, index=pd.to_datetime(d.e)).sort_index()


def at(f, tags, day):
    """First tag with a balance within ten days of a date."""
    for x in instant(f, tags):
        k = x[abs((x.index - day).days) <= 10]
        if len(k):
            return float(k.iloc[-1])
    return np.nan


def quarters(f, tags):
    """Single quarters from year-to-date facts."""
    r = [(x["start"], x["end"], x["val"], x["filed"], k) for k, t in enumerate(tags)
         for x in f.get(t, {}).get("units", {}).get("USD", []) if "start" in x]
    d = pd.DataFrame(r, columns=["s", "e", "v", "f", "k"])
    d["s"], d["e"] = pd.to_datetime(d.s), pd.to_datetime(d.e)
    d = d.sort_values(["k", "f"], ascending=[False, True]).drop_duplicates(["s", "e"], keep="last")
    d["n"], o = ((d.e - d.s).dt.days / 91.3).round().astype(int), {}
    for _, g in d[d.n.between(1, 4)].groupby("s"):
        g = g.drop_duplicates("n", keep="last").set_index("n")
        for n in range(1, 5):
            if n in g.index and (n == 1 or n - 1 in g.index):
                o[g.e[n]] = g.v[n] - (g.v[n - 1] if n > 1 else 0)
    x = pd.Series(o).sort_index() / 1e9
    x.index = x.index.to_period("Q")
    x = x[~x.index.duplicated(keep="last")]
    return x.reindex(pd.period_range(x.index[0], x.index[-1], freq="Q")).interpolate()


def vint(a, i, L, lag):
    """Trailing-year depreciation at quarter i: each quarter's capex, straight line over L years, starting lag quarters after it is paid."""
    n, tot = 4 * L, 0.0
    k = int(n)
    get = lambda j: a[j] if j >= 0 else a[:4].mean() * 0.97 ** (-j)  # before the first filing, capex shrinks 3% a quarter
    for u in range(4):
        e = i - u - lag
        tot += (sum(get(e - j) for j in range(k)) + (n - k) * get(e - k)) / n
    return tot


def life(a, i, lag, d):
    f = lambda L: vint(a, i, L, lag) - d
    return brentq(f, 1.5, 40) if f(1.5) * f(40) < 0 else None


# Read in the latest 10-Q / 10-K of each company, $bn; None = not disclosed in the filing's text or notes that were read
FILED = dict(
    MSFT=dict(servers="2-6", buildings="5-15", cip=None, later=364.6, unpaid=None),
    GOOGL=dict(servers="6", buildings="7-40", cip=145.3, later=130.5, unpaid=35.9),
    AMZN=dict(servers="5-6", buildings="40", cip=71.7, later=164.9, unpaid=None),
    META=dict(servers="5-5.5", buildings="25-30", cip=89.5, later=355.7, unpaid=21.1),
    ORCL=dict(servers="6", buildings="1-40", cip=48.8, later=263.0, unpaid=6.8))
XT = dict(ni=["NetIncomeLoss", "ProfitLoss"], sbc=["ShareBasedCompensation"], dtx=["DeferredIncomeTaxExpenseBenefit", "DeferredIncomeTaxesAndTaxCredits"])
IC = [(1, ["PropertyPlantAndEquipmentNet", "PropertyPlantAndEquipmentAndFinanceLeaseRightOfUseAssetAfterAccumulatedDepreciationAndAmortization"]), (1, ["Goodwill"]),
      (1, ["FiniteLivedIntangibleAssetsNet", "IntangibleAssetsNetExcludingGoodwill"]), (1, ["AccountsReceivableNetCurrent", "ReceivablesNetCurrent"]),
      (1, ["InventoryNet"]), (-1, ["AccountsPayableCurrent"])]


def stage_hyper():
    (C / "facts").mkdir(exist_ok=True)
    LAG, tot, rows, bt = 2, [], [], []
    u = universe()
    cut = {y: g.op.quantile([1 / 3, 2 / 3]).values for y, g in u.groupby("cy")}
    for tic, cik in HYP.items():
        p = C / "facts" / f"{cik}.json.gz"
        if not p.exists():
            r = q.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json", q.Limiter(4), q.SEC_UA)
            q.dump(p, r.json())
        f = q.load(p)["facts"]["us-gaap"]
        d = pd.DataFrame({k: ttm(f, v) for k, v in {**TAGS, **XT}.items()})
        # Amazon reports D&A (with content amortization) and property depreciation separately
        d["dep"] = ttm(f, TAGS["dep"][:1]).reindex(d.index).fillna(d.dep)
        d["fcf"] = d.cfo - d.capex
        d.dep = d.dep.astype(float)
        d = d.dropna(subset=["rev", "op", "fcf"])
        x = d.iloc[-1]
        back = lambda n: d[(d.index - (x.name - pd.DateOffset(years=n))).map(lambda t: abs(t.days) <= 6)].iloc[0]

        def snap(v):
            A = (at(f, ["Assets"], v.name) + at(f, ["Assets"], v.name - pd.DateOffset(years=1))) / 2
            pct = lambda z: R3(100 * z / A, 1)
            nv, ac = v.capex - v.dep, v.ni - v.cfo + v.dep
            c = cut[min(v.name.year, max(cut))]
            return dict(ni=pct(v.ni), ninv=pct(nv), acc=pct(ac), sbc=pct(-v.sbc), dtx=pct(-v.dtx), rest=pct(ac + v.sbc + v.dtx), fcf=pct(v.fcf), op=pct(v.op),
                        top=bool(v.op / A > c[1]), burn=None if v.fcf >= 0 else ("inv" if nv > ac else "acc"), usd=dict(ni=R3(v.ni, 1), ninv=R3(nv, 1), acc=R3(ac, 1), fcf=R3(v.fcf, 1)))
        ic = lambda day: np.nansum([sg * at(f, t, day) for sg, t in IC])
        full = d.assign(dep=d.dep.interpolate('time'))  # two companies gave depreciation only once a year in 2023
        y3 = full.loc[back(3).name]
        i1, i0 = ic(x.name), ic(x.name - pd.DateOffset(years=3))
        K = quarters(f, TAGS["capex"])
        a, D, i = K.values, x.dep, len(K) - 1
        lives = {g: life(a, i, g, D) for g in (0, 2, 4)}
        L, flat = lives[LAG], x.capex / 4
        fw = lambda k, L, g: vint(np.r_[a, k], i + 12, L, g)
        d3 = fw([flat] * 12, L, LAG)
        rows.append(dict(tic=tic, end=str(x.name.date()), **{k: R3(x[k], 1) for k in ("rev", "op", "cfo", "capex", "dep", "fcf", "bb")},
                         fcf1=R3(back(1).fcf, 1), revg=R3(100 * (x.rev / back(1).rev - 1), 1), om=R3(100 * x.op / x.rev, 1), kd=R3(x.capex / D, 1),
                         defer=R3(100 * (x.capex - D) / x.rev, 1), now=snap(x), then=snap(y3), roic=R3(79 * x.op / i1, 0), roic0=R3(79 * y3.op / i0, 0),
                         roiic=R3(79 * (x.op - y3.op) / (i1 - i0), 0), ic=R3(i1, 0), ic0=R3(i0, 0), filed=FILED[tic],
                         life=R3(L, 2), lives={str(g): R3(v, 1) for g, v in lives.items()}, dep3=R3(d3, 0),
                         dep3s={str(g): R3(fw([flat] * 12, v, g), 0) for g, v in lives.items() if v},
                         need3=R3(100 * ((d3 / D) ** (1 / 3) - 1), 0), dm0=R3(-100 * (d3 - D) / x.rev, 1),
                         dmg=R3(-100 * (d3 / (x.rev * (x.rev / back(1).rev) ** 3) - D / x.rev), 1), cap=[R3(v, 3) for v in a[-60:]], pre=R3(a[:4].mean(), 3), full=len(a) <= 60))
        # backtest: calibrate at each past date, hold capex flat, compare with depreciation later reported
        Dq = d.dep.dropna()
        Dq.index = Dq.index.to_period("Q")
        Dq, ix = Dq[~Dq.index.duplicated()], {q_: j for j, q_ in enumerate(K.index)}
        for h in (4, 8, 12):
            for g in (0, 2, 4):
                for p0 in Dq.index:
                    if p0 + h in Dq.index and p0 in ix and p0.year >= 2014 and (Lp := life(a, ix[p0], g, Dq[p0])):
                        j, act = ix[p0], Dq[p0 + h]
                        kk = a[j - 3:j + 1].mean()
                        bt.append(dict(tic=tic, h=h // 4, lag=g, known=np.log(vint(a, j + h, Lp, g) / act), flat=np.log(vint(np.r_[a[:j + 1], [kk] * h], j + h, Lp, g) / act),
                                       old=np.log((Dq[p0] * (1 - h / 32) + h / 32 * 4 * kk) / act)))
        d.index = (d.index - pd.DateOffset(months=2 if tic == "ORCL" else 0)).to_period("Q")
        tot.append(d[~d.index.duplicated(keep="last")])
    T = sum(t[["rev", "op", "cfo", "capex", "fcf"]] for t in tot).dropna()
    T = T[T.index >= "2016Q1"]
    S = lambda k: sum(r[k] or 0 for r in rows)
    b = pd.DataFrame(bt)
    b = b.groupby(["h", "lag", "tic"])[["known", "flat", "old"]].agg(["mean", lambda v: v.abs().mean(), "size"])
    b.columns = [f"{c}_{m}" for c in ("known", "flat", "old") for m in ("bias", "mae", "n")]
    b = b.groupby(["h", "lag"]).mean().reset_index()  # each company counts once
    last = dict(q=str(T.index[-1]), **{c: R3(T[c].iloc[-1], 0) for c in T}, dep=R3(S("dep"), 0), dep3=R3(S("dep3"), 0), lag=LAG,
                dep3s={g: R3(sum(r["dep3s"].get(g, np.nan) for r in rows), 0) for g in ("0", "2", "4")}, peakQ=str(T.fcf.idxmax()), peak=R3(T.fcf.max(), 0),
                op1=R3(T.op.iloc[-5], 0), fcf1=R3(T.fcf.iloc[-5], 0), bb=R3(S("bb"), 0), later=R3(sum(r["filed"]["later"] for r in rows), 0))
    write("hyper", dict(firms=rows, last=last, backtest=[dict(h=int(r.h), lag=int(r.lag), **{k: R3(100 * r[k], 0) for k in ("known_bias", "known_mae", "flat_bias", "flat_mae", "old_bias", "old_mae")}) for _, r in b.iterrows()],
                        series=[dict(date=str(i.end_time.date()), **{c: R3(v[c], 1) for c in ("op", "capex", "fcf", "cfo")}) for i, v in T.iterrows()]))


def stage_holm():
    """Scorecard: every headline test, with its small-sample p-value and a Holm step-down adjustment."""
    J = {k: json.loads((OUT / f"{k}.json").read_text(encoding="utf-8")) for k in ("persist", "burn", "payoff", "roic", "crsp", "jkp", "score")}
    A = J["persist"]["rows"][0]
    s1 = next(x for x in J["burn"]["stay"] if x["h"] == 1)["two"]
    g3 = next(x for x in J["payoff"]["rows"] if x["spec"] == "Main" and x["h"] == 3)
    V, E = (J["crsp"]["sets"][w]["spreads"] for w in ("vw", "ew"))
    cv = next(x for x in J["jkp"] if x["w"] == "vw_cap" and x["key"] == "cop_vs_op")
    ci = lambda c: dict(t=c["t"], p=c["p"], b=c["b"], lo=c["lo"], hi=c["hi"])
    mm = lambda c: dict(t=c["t"], p=c["p"], b=c["m"], lo=R3(c["m"] - 1.96 * abs(c["m"] / c["t"]), 1), hi=R3(c["m"] + 1.96 * abs(c["m"] / c["t"]), 1))
    q3 = g3["q3"]
    T = [("cashInv", ci(A["fcfVinv"])), ("invWc", ci(A["invVnwc"])), ("invBurn", ci(s1["inv"])), ("accBurn", ci(s1["acc"])), ("burnDiff", ci(s1["diff"])),
         ("payGap", ci(g3["gap"])), ("payZero", ci(q3)), ("payHurdle", dict(t=R3((q3["b"] - .1) / q3["se"], 2) if "se" in q3 else None, p=g3["hurdle"]["q3"], b=R3(q3["b"] - .1), lo=R3(q3["lo"] - .1), hi=R3(q3["hi"] - .1))),
         ("trap", ci(J["roic"]["test"]["both"]["keep"])), ("surge", ci(J["payoff"]["surgeReg"])), ("did", mm(V["did"]["full"])), ("ewSpend", mm(E["spendGood"]["full"])),
         ("cashProf", mm(cv["full"])), ("cashProfLate", mm(cv["late"]))]
    T.sort(key=lambda x: x[1]["p"])
    run, out = 0.0, []
    for i, (k, v) in enumerate(T):
        run = max(run, min(1.0, v["p"] * (len(T) - i)))
        out.append(dict(key=k, **v, holm=float(f"{run:.3g}")))
    write("holm", out)


STAGES = dict(persist=stage_persist, burn=stage_burn, payoff=stage_payoff, robust=stage_robust, roic=stage_roic, score=stage_score, jkp=stage_jkp, crsp=stage_crsp,
              returns=stage_returns, hyper=stage_hyper, ml=stage_ml, dml=stage_dml, holm=stage_holm)

if __name__ == "__main__":
    for st in sys.argv[1:] or STAGES:
        t0 = time.time()
        STAGES[st]()
        print(f"  {st}: {time.time() - t0:.0f}s", flush=True)
