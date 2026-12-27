"""When Good Companies Burn Cash: Is Quality Still Quality?

    python analysis/quality_cash_fetch.py ff frames subs prices   # once, ~25 min
    python analysis/quality_cash.py                               # panel + all tests
    python analysis/quality_cash.py firm returns                  # or chosen stages

Stages: firm (SEC panel tests), ml, dml, holm, crsp (Fama-French sorts since 1963),
returns (listed-stock panel), hyper (five hyperscalers). Each writes one JSON
file to content/research/2026-12-27-quality-cash/data/.

Definitions, all scaled by average total assets unless stated:
  quality   top tercile of operating income / assets among non-financial,
            non-utility 10-K filers in the same calendar year
  FCF       operating cash flow - capital expenditure
  burn      FCF < 0
  identity  NI - FCF = [NI - CFO + D&A] + [capex - D&A]
                     =  working-capital accruals (WC) + net investment (NINV)
"""
from __future__ import annotations

import json
import re
import sys
import time
import warnings
import zipfile

import numpy as np
import pandas as pd
import statsmodels.api as sm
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
    o = o.sort_values(["cik", "cy"]).drop_duplicates(["cy", "at", "rev", "ni"], keep="first")
    L = o[["cik", "cy", "at", "rev", "oi"]].assign(cy=o.cy + 1)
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


def universe(min_assets=50e6, min_rev=25e6, energy=True, sbc=False):
    d = raw_panel()
    f = ff49()
    d["ind"] = d.sic.map({s: f(s) for s in d.sic.unique()})
    A = d["A"] = (d["at"] + d.at_l) / 2
    ok = (~d.sic.between(6000, 6999) & ~d.sic.between(4900, 4999) & (d.sic > 0) & (A >= min_assets)
          & (d.rev >= min_rev) & (d.capex >= 0) & (d.da >= 0) & d[["oi", "cfo", "ni"]].notna().all(axis=1)
          & (d.cy >= 2010))
    if not energy:
        ok &= ~d.sic.between(1300, 1399)
    u = d[ok].copy()
    A = u.A
    u["fcf"] = u.cfo - u.capex - (u.sbc if sbc else 0)
    defs = dict(op=u.oi / A, cfoa=u.cfo / A, cx=u.capex / A, dep=u.da / A, fcfa=u.fcf / A, nia=u.ni / A,
                ninv=(u.capex - u.da) / A, wc=(u.ni - u.cfo + u.da) / A, sbca=u.sbc / A, ag=u["at"] / u.at_l - 1,
                gs=u.rev / u.rev_l - 1, om=u.oi / u.rev, ninvr=(u.capex - u.da) / u.rev, dar=u.da / u.rev,
                lev=(u.debt - u.cash.fillna(0)) / A, cashA=u.cash / A, ppea=u.ppe / A, rda=u.rd / A,
                acqa=u.acq / A, paya=u.payout / A, gpa=u.gp / A)
    for k, v in defs.items():
        u[k] = wins(v.replace([np.inf, -np.inf], np.nan), u.cy)
    u["lna"] = np.log(A)
    u["q"] = u.groupby("cy").op.transform(lambda x: pd.qcut(x, 3, labels=False)) + 1
    u["burn"] = (u.fcfa < 0) * 1.0
    u["inv"] = ((u.fcfa < 0) & (u.ninv > u.wc)) * 1.0
    u["acc"] = ((u.fcfa < 0) & (u.ninv <= u.wc)) * 1.0
    u["iy"] = u.ind + u.cy.astype(str)
    return u.sort_values(["cik", "cy"]).reset_index(drop=True)


def lead(u, cols, h):
    L = u[["cik", "cy"] + cols].copy()
    L["cy"] -= h
    L.columns = ["cik", "cy"] + [f"{c}_f{h}" for c in cols]
    return u.merge(L, on=["cik", "cy"], how="left")


def fe(d, y, X, fes=("iy",)):
    """Within-transformed OLS, standard errors clustered by firm and year."""
    d = d.dropna(subset=[y] + X)
    Z = d[[y] + X].astype(float)
    for _ in range(1 if len(fes) == 1 else 60):
        for f in fes:
            Z = Z - Z.groupby(d[f]).transform("mean")
    g = np.column_stack([pd.factorize(d[c])[0] for c in ("cik", "cy")])
    m = sm.OLS(Z[y], Z[X]).fit(cov_type="cluster", cov_kwds={"groups": g})
    m.nn = len(d)
    return m


def cf(m, k):
    return dict(b=R3(m.params[k], 4), t=R3(m.tvalues[k], 2), p=R3(m.pvalues[k], 5), se=R3(m.bse[k], 4))


def lin(m, w):
    r = np.zeros(len(m.params))
    for k, v in w.items():
        r[list(m.params.index).index(k)] = v
    t = m.t_test(r)
    lo, hi = np.ravel(t.conf_int())
    return dict(b=R3(t.effect[0], 4), t=R3(np.ravel(t.tvalue)[0], 2), p=float(f"{float(np.ravel(t.pvalue)[0]):.3g}"),
                lo=R3(lo), hi=R3(hi))


# ----------------------------------------------------------- firm tests -----
def stage_firm():
    u = universe()
    res = dict(n=len(u), firms=int(u.cik.nunique()), y0=int(u.cy.min()), y1=int(u.cy.max()))
    listed = set(u[u.cy >= 2024].cik)
    res["goneShare"] = R3(100 * (1 - len(set(u.cik) & listed) / u.cik.nunique()), 1)
    Q = u[u.q == 3]

    # 1. prevalence, and conversion of the ten largest earners against the rest
    rows = []
    for y, g in Q.groupby("cy"):
        t = g.nlargest(10, "oi")
        r = g.drop(t.index)
        rows.append(dict(year=int(y), n=len(g), burn=R3(100 * g.burn.mean(), 1), inv=R3(100 * g.inv.mean(), 1),
                         acc=R3(100 * g.acc.mean(), 1), top=R3(100 * t.fcf.sum() / t.oi.sum(), 1),
                         rest=R3(100 * r.fcf.sum() / r.oi.sum(), 1), kdTop=R3(t.capex.sum() / t.da.sum(), 2),
                         kdRest=R3(r.capex.sum() / r.da.sum(), 2), topNames=t.tic.fillna(t.name).tolist()))
    res["prev"] = rows
    s2 = universe(sbc=True)
    s2 = s2[s2.q == 3].groupby("cy").burn.mean() * 100
    res["sbcBurn"] = {int(k): R3(v, 1) for k, v in s2.items()}

    # 2. anatomy
    Q = Q.assign(grp=np.select([Q.inv == 1, Q.acc == 1], ["invest", "accrual"], "cash"))
    a = Q.groupby("grp")[["op", "nia", "cfoa", "cx", "dep", "ninv", "wc", "fcfa", "gs", "lna"]].median()
    res["anatomy"] = [dict(grp=g, n=int((Q.grp == g).sum()), assets=R3(np.exp(a.lna[g]) / 1e6, 0),
                           **{c: R3(100 * a[c][g], 1) for c in a.columns if c != "lna"}) for g in ("cash", "invest", "accrual")]
    res["gbInd"] = Q[Q.burn == 1].ind.value_counts().head(8).to_dict()

    # 3. persistence of each component of net income
    X = ["fcfa", "ninv", "wc"]
    per = []
    for lab, kw, filt, h in [("All firms", {}, None, 1), ("Quality tercile", {}, 3, 1),
                             ("Quality, assets ≥ $1bn", dict(min_assets=1e9), 3, 1), ("Ex oil & gas", dict(energy=False), None, 1),
                             ("All firms, 3 years ahead", {}, None, 3), ("All firms, 5 years ahead", {}, None, 5)]:
        z = lead(universe(**kw), ["nia"], h)
        z = z if filt is None else z[z.q == filt]
        m = fe(z, f"nia_f{h}", X)
        per.append(dict(label=lab, h=h, n=m.nn, **{k: cf(m, k) for k in X},
                        dInv=lin(m, dict(fcfa=1, ninv=-1)), dWc=lin(m, dict(ninv=1, wc=-1))))
    z = lead(u, ["nia"], 1).dropna(subset=["nia_f1"])
    fm = pd.DataFrame([sm.OLS(g.nia_f1, sm.add_constant(g[X])).fit().params for _, g in z.groupby("cy")])
    res["persist"] = per
    res["persistFM"] = dict(mean={k: R3(fm[k].mean()) for k in X}, wins=int((fm.ninv > fm.wc).sum()), years=len(fm))

    # 4. does quality survive? linear probability models, controls added in blocks
    full = ["op", "lna", "gs", "ag", "paya", "lev", "ppea", "rda", "dep", "sbca"]
    stay = []
    for h in (1, 3, 5):
        z = lead(u, ["q", "op"], h)
        z = z[(z.cy <= u.cy.max() - h) & (z.q == 3)].copy()
        alive = z[f"op_f{h}"].notna()
        z["stay"] = np.where(alive, (z[f"q_f{h}"] == 3) * 1.0, np.nan)
        z["strict"] = (z[f"q_f{h}"] == 3) * 1.0
        g = np.select([z.inv == 1, z.acc == 1], ["invest", "accrual"], "cash")
        m0, m1, m2 = (fe(z, "stay", ["inv", "acc"] + c) for c in ([], ["op"], full))
        ms = fe(z, "strict", ["inv", "acc"] + full)
        stay.append(dict(h=h, n=len(z), raw={k: R3(100 * v, 1) for k, v in z.groupby(g).stay.mean().items()},
                         alive={k: R3(100 * v, 1) for k, v in alive.groupby(g).mean().items()},
                         cnt={k: int(v) for k, v in z.groupby(g).size().items()},
                         m=[dict(inv=cf(m, "inv"), acc=cf(m, "acc")) for m in (m0, m1, m2, ms)],
                         diff=lin(m2, dict(inv=1, acc=-1))))
    res["stay"] = stay

    # 5. dollars: change in operating income per dollar of net investment, by tercile
    mar = []
    for lab, fes in (("Industry × year", ("iy",)), ("Firm and industry × year", ("cik", "iy"))):
        for h in (1, 3, 5):
            z = lead(u, ["oi"], h)
            z = z[z.cy <= u.cy.max() - h].copy()
            z["doi"] = wins((z[f"oi_f{h}"] - z.oi) / z.A, z.cy)
            for k in (1, 3):
                z[f"z{k}"] = (z.q == k) * 1.0
                z[f"n{k}"] = z.ninv * z[f"z{k}"]
            m = fe(z, "doi", ["ninv", "n1", "n3", "z1", "z3", "op", "wc", "lna", "gs"], fes)
            mar.append(dict(fe=lab, h=h, n=m.nn, q1=lin(m, dict(ninv=1, n1=1)), q2=lin(m, dict(ninv=1)),
                            q3=lin(m, dict(ninv=1, n3=1)), gap=lin(m, dict(n3=1, n1=-1))))
    res["marginal"] = mar

    # 6. capex surges among large quality firms
    b = u[(u.q == 3) & (u.A >= 1e9) & (u.da > 0)].copy()
    b["kd"] = b.capex / b.da
    b["bin"] = pd.cut(b.kd, [-1, 1, 1.5, 2, 3, 1e9], labels=["< 1×", "1–1.5×", "1.5–2×", "2–3×", "≥ 3×"])
    U = u.set_index(["cik", "cy"])
    sur, reg = [], []
    for h in (3, 5):
        z = b[b.cy <= u.cy.max() - h].copy()
        k = pd.MultiIndex.from_arrays([z.cik, z.cy + h])
        for c in ("om", "op", "dar", "oi", "rev", "q"):
            z[c + "_f"] = U[c].reindex(k).values
        for lab, g in z.groupby("bin", observed=True):
            v = g[g.om_f.notna()]
            sur.append(dict(h=h, bin=lab, n=len(g), firms=int(g.cik.nunique()), alive=R3(100 * len(v) / len(g), 0),
                            om0=R3(100 * v.om.median(), 1), dom=R3(100 * (v.om_f - v.om).median(), 1),
                            ddar=R3(100 * (v.dar_f - v.dar).median(), 1), dop=R3(100 * (v.op_f - v.op).median(), 1),
                            fall=R3(100 * (v.om_f < v.om).mean(), 0), oix=R3((v.oi_f / v.oi).median(), 2),
                            revx=R3((v.rev_f / v.rev).median(), 2), stay=R3(100 * (v.q_f == 3).mean(), 0)))
        z["dom"], z["ddar"], z["s3"] = wins(z.om_f - z.om, z.cy), wins(z.dar_f - z.dar, z.cy), (z.kd >= 3) * 1.0
        for y in ("dom", "ddar"):
            m = fe(z, y, ["ninvr", "om", "dar", "lna", "gs"])
            m2 = fe(z, y, ["s3", "om", "dar", "lna", "gs"])
            reg.append(dict(h=h, y=y, n=m.nn, pass_=cf(m, "ninvr"), surge=cf(m2, "s3")))
    res["surge"], res["surgeReg"] = sur, reg

    # 7. matched event study: first year of negative FCF
    for h in (1, 2, 3, 4, 5):
        u = lead(u, ["op"], h)
    L = u[["cik", "cy", "op", "fcfa"]].assign(cy=u.cy + 1).rename(columns=dict(op="op_l1", fcfa="fcfa_l1"))
    u = u.merge(L, on=["cik", "cy"], how="left")
    z = u[(u.q == 3) & (u.cy <= 2022)].dropna(subset=["op", "op_l1", "lna", "gs", "fcfa_l1"])
    F = ["op", "op_l1", "lna", "gs"]
    sd, ctl = z[F].std(), z[(z.fcfa >= 0) & (z.fcfa_l1 >= 0)]
    ev = {}
    for lab in ("inv", "acc"):
        E, P = z[(z[lab] == 1) & (z.fcfa_l1 >= 0)], []
        for i, r in E.iterrows():
            c = ctl[ctl.cy == r.cy]
            ci = c[c.ind == r.ind]
            c = ci if len(ci) >= 5 else c
            P.append((i, (((c[F] - r[F].astype(float)) / sd) ** 2).sum(axis=1).nsmallest(3).index))
        path = []
        for k, col in [(-1, "op_l1"), (0, "op")] + [(h, f"op_f{h}") for h in range(1, 6)]:
            gap = np.array([(z.at[i, col] - z.loc[j, col].mean()) - (z.at[i, "op"] - z.loc[j, "op"].mean()) for i, j in P])
            gap = gap[~np.isnan(gap)]
            se = gap.std(ddof=1) / len(gap) ** 0.5
            path.append(dict(k=k, gap=R3(100 * gap.mean(), 2), se=R3(100 * se, 2), n=len(gap)))
        ev[lab] = dict(events=len(P), path=path)
    res["event"] = ev

    # 8. today's screen: large quality firms ranked by the cash gap, latest fiscal year
    t = u[(u.cy == u.cy.max()) & (u.q == 3) & (u.A >= 10e9)].copy()
    t["kd"] = t.capex / t.da
    t["conv"] = t.fcf / t.oi
    t["score_rank"] = t.op.rank(ascending=False)
    keep = lambda g: [dict(tic=r.tic, name=r["name"], end=str(r.end.date()), op=R3(100 * r.op, 1), conv=R3(100 * r.conv, 0),
                           kd=R3(r.kd, 1), ninv=R3(100 * r.ninv, 1), wc=R3(100 * r.wc, 1), oi=R3(r.oi / 1e9, 1), fcf=R3(r.fcf / 1e9, 1))
                      for _, r in g.iterrows()]
    res["screen"] = keep(t.sort_values("conv").head(14))
    res["screenN"] = len(t)
    write("firm", res)
    return res


# ---------------------------------------------------------- ML and DML -----
FEAT = dict(profitability=["op", "op_l1", "gpa", "om", "indop"], growth=["gs", "ag", "acqa", "indgs"],
            size=["lna"], payout=["paya", "lev", "cashA"], intangibles=["rda", "sbca"],
            capital=["dep", "ppea"], cash=["cfoa", "fcfa", "wc", "ninv", "indninv"])
ALLX = [c for v in FEAT.values() for c in v]
XGB = dict(n_estimators=250, max_depth=3, learning_rate=0.04, subsample=0.7, colsample_bytree=0.6,
           min_child_weight=20, reg_lambda=5, n_jobs=8, random_state=0)


def ml_panel():
    u = universe()
    for h in (1, 3, 5):
        u = lead(u, ["op", "oi", "q"], h)
    u = u.merge(u[["cik", "cy", "op"]].assign(cy=u.cy + 1).rename(columns=dict(op="op_l1")), on=["cik", "cy"], how="left")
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
        n=len(o), nBurn=int(o.burn.sum()), base=R3(100 * o.y.mean(), 1), baseBurn=R3(100 * o[o.burn == 1].y.mean(), 1),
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
        lo, hi = m.conf_int()[1]
        return dict(n=len(d), b=R3(m.params[1]), t=R3(m.tvalues[1], 2), lo=R3(lo), hi=R3(hi), r2t=R3(1 - rt.var() / T.var()))

    base = [c for c in ALLX if c not in ("cfoa", "fcfa", "ag", "wc", "ninv")]
    for h in (1, 3, 5):
        v = u[(u.cy <= u.cy.max() - h) & (u.q == 3)].copy()
        v["dop"], v["doi"] = v[f"op_f{h}"] - v.op, wins((v[f"oi_f{h}"] - v.oi) / v.A, v.cy)
        for t, other in (("ninv", "wc"), ("wc", "ninv")):
            for y in ("dop", "doi"):
                out.append(dict(h=h, treat=t, y=y, **dml(v, y, t, base + [other])))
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
    F = factors()
    s = stock_panel()
    s = s[(s.me >= 3e8) & (s.c1 >= 2) & s.ret.notna() & s.m.between(201107, F.index.max())].copy()
    s["xr"] = 100 * s.ret.clip(upper=s.ret.quantile(0.9999)) - s.m.map(F.RF)
    s["one"], s["cap"] = 1.0, s.groupby("m").me.transform(lambda x: x.clip(upper=x.quantile(0.95)))
    for c in ("op", "fcfa", "gpa"):
        s["r_" + c] = s.groupby("m")[c].rank(pct=True)
    Q = s.r_op > 2 / 3
    for c in ("fcfa", "ninv", "wc"):
        s["in_" + c] = s[Q].groupby("m")[c].rank(pct=True)
    n = s.groupby("m").size()
    out = dict(start=int(n.index[0]), end=int(n.index[-1]), T=len(n), avgN=int(n.mean()), obs=len(s),
               burners=R3(s[Q & (s.fcfa < 0)].groupby("m").size().mean(), 0), port=[], span=[])

    def port(mask, w):
        return s[mask].groupby("m").apply(lambda g: np.average(g.xr, weights=g[w]), include_groups=False)

    def row(y):
        f = F.loc[y.index]
        return dict(full=mu(y), a=mu(y.loc[:201912]), b=mu(y.loc[202001:202212]), c=mu(y.loc[202301:]), alpha=mu(y, f[FAC]))

    ls, curve = {}, {}
    for w in ("me", "cap", "one"):
        for lab, hi, lo in [("inFcf", s.in_fcfa > 2 / 3, s.in_fcfa < 1 / 3), ("inInv", s.in_ninv > 2 / 3, s.in_ninv < 1 / 3),
                            ("inWc", s.in_wc > 2 / 3, s.in_wc < 1 / 3), ("op", s.r_op > 2 / 3, s.r_op < 1 / 3),
                            ("fcf", s.r_fcfa > 2 / 3, s.r_fcfa < 1 / 3)]:
            y = port(hi, w) - port(lo, w)
            ls[lab] = y
            out["port"].append(dict(w=w, key=lab, **row(y)))
        five = [c for c in FAC if c != "RMW"]
        for a, b in (("fcf", "op"), ("op", "fcf")):
            m = nw(ls[a], pd.concat([ls[b].rename("x"), F.loc[ls[a].index, five]], axis=1))
            out["span"].append(dict(w=w, y=a, x=b, a=R3(12 * m.params.iloc[0], 1), t=R3(m.tvalues.iloc[0], 1),
                                    p=R3(m.pvalues.iloc[0], 4), beta=R3(m.params.iloc[1], 2)))
        if w == "me":
            curve = {k: (1 + ls[k] / 100).cumprod() for k in ("op", "fcf")}
    out["curve"] = [dict(date=f"{i // 100}-{i % 100:02d}-28", op=R3(curve["op"][i]), fcf=R3(curve["fcf"][i])) for i in curve["op"].index]

    # Fama-MacBeth on standardized characteristics
    s["lme"], s["lbm"] = np.log(s.me), np.log(s.bm.where(s.bm > 0))
    V = ["op", "ninv", "wc", "lme", "lbm", "mom"]

    def fm(x):
        B = {}
        for m, g in x.dropna(subset=V).groupby("m"):
            Z = g[V].clip(g[V].quantile(0.01), g[V].quantile(0.99), axis=1)
            Z = (Z - Z.mean()) / Z.std()
            B[m] = np.linalg.lstsq(np.column_stack([np.ones(len(g)), Z]), g.xr.values, rcond=None)[0][1:]
        B = pd.DataFrame(B, index=V).T
        return {k: dict(m=R3(12 * B[k].mean(), 2), t=R3(nw(B[k]).tvalues.iloc[0], 1)) for k in V}

    out["fm"] = [dict(label="All stocks", **fm(s)), dict(label="Quality tercile", **fm(s[Q]))]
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


def kd_ratio(g, L):
    """Capex / depreciation in steady growth g with straight-line life L (years)."""
    return g * L / (1 - (1 + g) ** -L)


def stage_hyper():
    (C / "facts").mkdir(exist_ok=True)
    tot, rows, lives = [], [], (6, 8, 10)
    for tic, cik in HYP.items():
        p = C / "facts" / f"{cik}.json.gz"
        if not p.exists():
            r = q.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json", q.Limiter(4), q.SEC_UA)
            q.dump(p, r.json())
        f = q.load(p)["facts"]["us-gaap"]
        d = pd.DataFrame({k: ttm(f, v) for k, v in TAGS.items()})
        # Amazon reports D&A (with content amortization) and property depreciation separately
        d["dep"] = ttm(f, TAGS["dep"][:1]).reindex(d.index).fillna(d.dep)
        d["fcf"] = d.cfo - d.capex
        d = d.dropna(subset=["rev", "op", "fcf"])
        x = d.iloc[-1]
        y = d[(d.index - (x.name - pd.DateOffset(years=1))).map(lambda t: abs(t.days) <= 6)].iloc[0]
        K, D = x.capex, x.dep
        # flat capex: existing depreciation runs off linearly over L, each new vintage adds K / L
        path = lambda n, L: D * (1 - n / L) + n * K / L
        rows.append(dict(tic=tic, end=str(x.name.date()), **{k: R3(x[k], 1) for k in ("rev", "op", "cfo", "capex", "dep", "fcf")},
                         fcf1=R3(y.fcf, 1), op1=R3(y.op, 1), capex1=R3(y.capex, 1), bb=R3(x.bb, 1), bb1=R3(y.bb, 1), revg=R3(100 * (x.rev / y.rev - 1), 1),
                         kd=R3(K / D, 1), om=R3(100 * x.op / x.rev, 1), defer=R3(100 * (K - D) / x.rev, 1),
                         gstar={str(L): R3(100 * brentq(lambda g: kd_ratio(g, L) - K / D, 1e-4, 9), 0) for L in lives},
                         dep3={str(L): R3(path(3, L), 0) for L in lives},
                         need3={str(L): R3(100 * ((path(3, L) / D) ** (1 / 3) - 1), 0) for L in lives}))
        d.index = (d.index - pd.DateOffset(months=2 if tic == "ORCL" else 0)).to_period("Q")
        tot.append(d[~d.index.duplicated(keep="last")])
    T = sum(t[["rev", "op", "cfo", "capex", "fcf"]] for t in tot).dropna()
    T = T[T.index >= "2016Q1"]
    dep = sum(t.dep for t in tot)
    k = [dict(L=L, pts=[dict(g=g, v=R3(kd_ratio(g / 100, L), 2)) for g in range(2, 101, 2)]) for L in lives]
    last = dict(q=str(T.index[-1]), **{c: R3(T[c].iloc[-1], 0) for c in T}, dep=R3(sum(r["dep"] for r in rows), 0),
                dep3={str(L): R3(sum(r["dep3"][str(L)] for r in rows), 0) for L in lives},
                peakQ=str(T.fcf.idxmax()), peak=R3(T.fcf.max(), 0), opPeakQ=R3(T.op[T.fcf.idxmax()], 0),
                op1=R3(T.op.iloc[-5], 0), fcf1=R3(T.fcf.iloc[-5], 0), capex1=R3(T.capex.iloc[-5], 0),
                bb=R3(sum(r["bb"] or 0 for r in rows), 0), bb1=R3(sum(r["bb1"] or 0 for r in rows), 0))
    write("hyper", dict(firms=rows, last=last, curve=k, series=[
        dict(date=str(i.end_time.date()), **{c: R3(v[c], 1) for c in ("op", "capex", "fcf", "cfo")}) for i, v in T.iterrows()]))


def stage_holm():
    """Holm step-down adjustment across the seven headline tests."""
    J = {k: json.loads((OUT / f"{k}.json").read_text(encoding="utf-8")) for k in ("firm", "crsp", "returns")}
    f = J["firm"]
    s3 = next(x for x in f["stay"] if x["h"] == 3)["m"][2]
    g3 = next(x for x in f["marginal"] if x["h"] == 3)["gap"]
    sp = next(x for x in J["returns"]["span"] if x["w"] == "me" and x["y"] == "fcf")
    su = next(x for x in f["surgeReg"] if x["h"] == 3 and x["y"] == "dom")["surge"]
    did = J["crsp"]["sets"]["vw"]["spreads"]["did"]["full"]
    T = [("persist", f["persist"][0]["dWc"]["p"], f["persist"][0]["dWc"]["t"]), ("marginal", g3["p"], g3["t"]),
         ("accrual", s3["acc"]["p"], s3["acc"]["t"]), ("invest", s3["inv"]["p"], s3["inv"]["t"]),
         ("did", did["p"], did["t"]), ("span", sp["p"], sp["t"]), ("surge", su["p"], su["t"])]
    T.sort(key=lambda x: x[1])
    run, out = 0.0, []
    for i, (k, p, t) in enumerate(T):
        run = max(run, min(1.0, p * (len(T) - i)))
        out.append(dict(key=k, t=t, p=p, holm=float(f"{run:.3g}")))
    write("holm", out)


STAGES = dict(firm=stage_firm, crsp=stage_crsp, returns=stage_returns, hyper=stage_hyper, ml=stage_ml, dml=stage_dml, holm=stage_holm)

if __name__ == "__main__":
    for st in sys.argv[1:] or STAGES:
        t0 = time.time()
        STAGES[st]()
        print(f"  {st}: {time.time() - t0:.0f}s", flush=True)
