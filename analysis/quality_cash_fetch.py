"""Download layer for `quality_cash.py` (When Good Companies Burn Cash).

    python analysis/quality_cash_fetch.py frames   # SEC XBRL frames, every filer
    python analysis/quality_cash_fetch.py subs     # SIC, tickers, 10-K dates per filer
    python analysis/quality_cash_fetch.py prices   # Yahoo monthly prices
    python analysis/quality_cash_fetch.py ff       # Kenneth R. French Data Library
    python analysis/quality_cash_fetch.py jkp      # Jensen-Kelly-Pedersen factor returns

Everything is cached under analysis/.cache/quality_cash/, so reruns are free.
SEC asks automated clients to identify themselves. Set SEC_USER_AGENT in your
environment to do so; the default is a generic client name.
"""
from __future__ import annotations

import gzip
import json
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

CACHE = Path(__file__).parent / ".cache" / "quality_cash"
SEC_UA = os.environ.get("SEC_USER_AGENT", "research-script/1.0")
YEARS = range(2009, 2026)

DURATION = """NetIncomeLoss ProfitLoss OperatingIncomeLoss Revenues
RevenueFromContractWithCustomerExcludingAssessedTax
RevenueFromContractWithCustomerIncludingAssessedTax SalesRevenueNet SalesRevenueGoodsNet
GrossProfit CostOfRevenue CostOfGoodsAndServicesSold CostOfGoodsSold
ResearchAndDevelopmentExpense
NetCashProvidedByUsedInOperatingActivities
NetCashProvidedByUsedInOperatingActivitiesContinuingOperations
PaymentsToAcquirePropertyPlantAndEquipment PaymentsToAcquireProductiveAssets
PaymentsToAcquireOtherPropertyPlantAndEquipment
DepreciationDepletionAndAmortization DepreciationAmortizationAndAccretionNet
DepreciationAndAmortization Depreciation AmortizationOfIntangibleAssets
ShareBasedCompensation PaymentsForRepurchaseOfCommonStock PaymentsOfDividends
PaymentsOfDividendsCommonStock PaymentsToAcquireBusinessesNetOfCashAcquired
AssetImpairmentCharges GoodwillImpairmentLoss GoodwillAndIntangibleAssetImpairment
ImpairmentOfLongLivedAssetsHeldForUse
DeferredIncomeTaxExpenseBenefit DeferredIncomeTaxesAndTaxCredits
IncreaseDecreaseInOperatingCapital IncreaseDecreaseInAccountsReceivable IncreaseDecreaseInReceivables
IncreaseDecreaseInAccountsAndNotesReceivable IncreaseDecreaseInInventories
IncreaseDecreaseInAccountsPayable IncreaseDecreaseInAccountsPayableTrade
IncreaseDecreaseInAccountsPayableAndAccruedLiabilities IncreaseDecreaseInAccruedLiabilities
IncreaseDecreaseInPrepaidDeferredExpenseAndOtherAssets IncreaseDecreaseInPrepaidExpense
IncreaseDecreaseInOtherOperatingAssets IncreaseDecreaseInOtherOperatingLiabilities
IncreaseDecreaseInContractWithCustomerLiability IncreaseDecreaseInDeferredRevenue
IncreaseDecreaseInOtherOperatingCapitalNet IncreaseDecreaseInEmployeeRelatedLiabilities
IncreaseDecreaseInAccruedIncomeTaxesPayable
NetCashProvidedByUsedInFinancingActivities ProceedsFromIssuanceOfCommonStock
FinanceLeasePrincipalPayments
IncreaseDecreaseInOtherCurrentAssets IncreaseDecreaseInOtherNoncurrentAssets
IncreaseDecreaseInOtherCurrentLiabilities IncreaseDecreaseInOtherNoncurrentLiabilities
IncreaseDecreaseInAccountsReceivableAndOtherOperatingAssets
IncreaseDecreaseInAccountsPayableAndOtherOperatingLiabilities
IncreaseDecreaseInAccruedLiabilitiesAndOtherOperatingLiabilities
IncreaseDecreaseInOtherAccruedLiabilities IncreaseDecreaseInIncomeTaxesReceivable
IncreaseDecreaseInIncomeTaxes
IncreaseDecreaseInContractWithCustomerAsset IncreaseDecreaseInUnbilledReceivables
IncreaseDecreaseInRealEstate IncreaseDecreaseInCustomerDeposits
GainLossOnDispositionOfAssets GainLossOnSaleOfPropertyPlantEquipment GainLossOnDispositionOfAssets1
GainLossOnSaleOfBusiness GainLossOnInvestments GainsLossesOnExtinguishmentOfDebt
IncomeLossFromDiscontinuedOperationsNetOfTax IncomeLossFromEquityMethodInvestments
EquitySecuritiesFvNiGainLoss UnrealizedGainLossOnDerivatives
BusinessCombinationContingentConsiderationArrangementsChangeInAmountOfContingentConsiderationLiability1
""".split()
SHARES = ["WeightedAverageNumberOfDilutedSharesOutstanding", "WeightedAverageNumberOfSharesOutstandingBasic"]
INSTANT = """Assets StockholdersEquity CashAndCashEquivalentsAtCarryingValue
PropertyPlantAndEquipmentNet LongTermDebt LongTermDebtNoncurrent
LiabilitiesCurrent AssetsCurrent
Goodwill IntangibleAssetsNetExcludingGoodwill FiniteLivedIntangibleAssetsNet
AccountsReceivableNetCurrent InventoryNet AccountsPayableCurrent LongTermDebtCurrent""".split()
FF = ["F-F_Research_Data_5_Factors_2x3", "F-F_Momentum_Factor", "25_Portfolios_OP_INV_5x5",
      "49_Industry_Portfolios", "Portfolios_Formed_on_OP", "Portfolios_Formed_on_INV",
      "32_Portfolios_ME_OP_INV_2x4x4", "Siccodes49"]


class Limiter:
    """Global request spacing, shared across worker threads."""

    def __init__(self, per_sec: float):
        self.gap, self.next, self.lock = 1 / per_sec, 0.0, threading.Lock()

    def wait(self):
        with self.lock:
            now = time.monotonic()
            t = max(now, self.next)
            self.next = t + self.gap
        time.sleep(max(0, t - now))


def get(url: str, lim: Limiter, ua: str, tries: int = 4):
    for k in range(tries):
        lim.wait()
        try:
            r = requests.get(url, headers={"User-Agent": ua}, timeout=60)
        except requests.RequestException:
            time.sleep(2 * (k + 1))
            continue
        if r.status_code == 200:
            return r
        if r.status_code == 404:
            return None
        time.sleep(5 * (k + 1))
    raise RuntimeError(f"gave up on {url}")


def dump(path: Path, obj):
    tmp = path.with_suffix(".tmp")
    with gzip.open(tmp, "wt") as f:
        json.dump(obj, f)
    tmp.replace(path)


def load(path: Path):
    with gzip.open(path, "rt") as f:
        return json.load(f)


def run(jobs, fn, workers):
    errs = 0
    with ThreadPoolExecutor(workers) as ex:
        for i, res in enumerate(ex.map(lambda j: safe(fn, j), jobs)):
            errs += res is not None
            if res is not None and errs <= 5:
                print("  error:", res, flush=True)
            if (i + 1) % 500 == 0:
                print(f"  {i + 1}/{len(jobs)} errors={errs}", flush=True)
    print(f"done {len(jobs)} jobs, {errs} errors", flush=True)


def safe(fn, j):
    try:
        fn(j)
    except Exception as e:  # reported by run()
        return f"{j}: {e}"


def frames():
    out = CACHE / "frames"
    out.mkdir(parents=True, exist_ok=True)
    jobs = [(t, f"CY{y}") for t in DURATION for y in YEARS]
    jobs += [(t, f"CY{y}Q{q}I") for t in INSTANT for y in YEARS for q in (1, 2, 3, 4)]
    jobs += [(t, "CY2026Q1I") for t in INSTANT]
    jobs += [(t, f"CY{y}") for t in SHARES for y in YEARS]
    lim = Limiter(8)

    def one(job):
        tag, per = job
        p = out / f"{tag}__{per}.json.gz"
        if p.exists():
            return
        r = get(f"https://data.sec.gov/api/xbrl/frames/us-gaap/{tag}/{'shares' if tag in SHARES else 'USD'}/{per}.json", lim, SEC_UA)
        rows = [] if r is None else [[d["cik"], d.get("start"), d["end"], d["val"], d["accn"]] for d in r.json()["data"]]
        dump(p, rows)

    run([j for j in jobs if not (out / f"{j[0]}__{j[1]}.json.gz").exists()], one, 16)


def subs():
    """SIC, tickers and 10-K filing dates for every filer with positive assets >= $25m."""
    out = CACHE / "subs"
    out.mkdir(parents=True, exist_ok=True)
    big: set[int] = set()
    for y in YEARS:
        for q in (1, 2, 3, 4):
            big |= {r[0] for r in load(CACHE / "frames" / f"Assets__CY{y}Q{q}I.json.gz") if r[3] >= 25e6}

    def filers(*tags, floor=None):
        return {r[0] for t in tags for y in YEARS for r in load(CACHE / "frames" / f"{t}__CY{y}.json.gz")
                if floor is None or r[3] >= floor}

    big &= filers("Revenues", "SalesRevenueNet", "SalesRevenueGoodsNet",
                  "RevenueFromContractWithCustomerExcludingAssessedTax",
                  "RevenueFromContractWithCustomerIncludingAssessedTax", floor=10e6)
    big &= filers("OperatingIncomeLoss")
    cap = filers("PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets",
                 "PaymentsToAcquireOtherPropertyPlantAndEquipment")
    ciks = sorted(big & cap)
    print(len(ciks), "filers", flush=True)
    lim = Limiter(8)

    def one(cik):
        p = out / f"{cik}.json.gz"
        if p.exists():
            return
        r = get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json", lim, SEC_UA)
        if r is None:
            dump(p, {})
            return
        j = r.json()

        def tenk(f):
            return [[a, d, rep] for form, a, d, rep in
                    zip(f["form"], f["accessionNumber"], f["filingDate"], f["reportDate"])
                    if form in ("10-K", "10-K405", "10-KT")]

        k = tenk(j["filings"]["recent"])
        dump(p, {"cik": cik, "name": j["name"], "sic": j.get("sic"), "tickers": j.get("tickers"),
                 "exchanges": j.get("exchanges"), "last": max(j["filings"]["recent"]["filingDate"], default=None),
                 "forms25": [d for form, d in zip(j["filings"]["recent"]["form"], j["filings"]["recent"]["filingDate"])
                             if form in ("25", "25-NSE", "15-12B", "15-12G")],
                 "tenk": k, "more": [f["name"] for f in j["filings"].get("files", [])]})

    run(ciks, one, 32)


def prices():
    out = CACHE / "px"
    out.mkdir(parents=True, exist_ok=True)
    tics = set()
    for p in (CACHE / "subs").glob("*.json.gz"):
        s = load(p)
        ex = s.get("exchanges") or []
        for t, e in list(zip(s.get("tickers") or [], ex))[:1]:
            if e in ("NYSE", "Nasdaq", "NYSE American", "CBOE"):
                tics.add(t)
    tics = sorted(tics | {"SPY", "QUAL"})
    print(len(tics), "tickers", flush=True)
    lim = Limiter(8)

    def one(t):
        p = out / f"{t}.json.gz"
        if p.exists():
            return
        u = (f"https://query1.finance.yahoo.com/v8/finance/chart/{t}"
             f"?period1=1230768000&period2={int(time.time())}&interval=1mo&events=split")
        r = get(u, lim, "Mozilla/5.0", 3)
        res = r and (r.json()["chart"]["result"] or [None])[0]
        if not res or "timestamp" not in res:
            dump(p, {})
            return
        dump(p, {"ts": res["timestamp"], "close": res["indicators"]["quote"][0]["close"],
                 "vol": res["indicators"]["quote"][0]["volume"],
                 "adj": res["indicators"]["adjclose"][0]["adjclose"],
                 "splits": [[s["date"], s["numerator"] / s["denominator"]]
                            for s in res.get("events", {}).get("splits", {}).values()]})

    run(tics, one, 16)


def ff():
    out = CACHE / "ff"
    out.mkdir(parents=True, exist_ok=True)
    for f in FF:
        p = out / f"{f}.zip"
        if p.exists():
            continue
        for name in (f + "_CSV.zip", f + ".zip"):
            r = get(f"https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/{name}", Limiter(2), "Mozilla/5.0")
            if r is not None:
                p.write_bytes(r.content)
                print(f, len(r.content))
                break


def jkp():
    """Published US factor returns, Jensen, Kelly and Pedersen (jkpfactors.com)."""
    out = CACHE / "jkp"
    out.mkdir(parents=True, exist_ok=True)
    for w in ("vw_cap", "ew"):
        p = out / f"{w}.zip"
        if not p.exists():
            p.write_bytes(get("https://jkpfactors-data.s3.amazonaws.com/public/%5Busa%5D_%5Ball_factors%5D_%5Bmonthly%5D_"
                              f"%5B{w}%5D.zip", Limiter(2), "Mozilla/5.0").content)


if __name__ == "__main__":
    for stage in sys.argv[1:]:
        t0 = time.time()
        {"frames": frames, "subs": subs, "prices": prices, "ff": ff, "jkp": jkp}[stage]()
        print(stage, f"{time.time() - t0:.0f}s", flush=True)
