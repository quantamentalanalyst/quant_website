# Analysis

Research code behind the articles on the site. Each script is self-contained:
it pulls public data, runs the statistics, and writes the JSON that the
corresponding article page renders. The articles in this site never computes anything at
runtime.

| script | article | data |
| --- | --- | --- |
| `equity_duration.py` | Equity Duration Is Not Where Investors Think | FRED (DGS10, DFII10) + Yahoo daily |
| `macro_regime.py` | Macro Regimes, Not Macro Prints | FRED monthly + Yahoo monthly |
| `dupont_roe.py` | Three Roads to ROE | SEC EDGAR XBRL + Yahoo + FRED |
| `sentiment_tails.py` | Fear Buys Variance, Not Return | FRED API (needs free `FRED_API_KEY`) + Yahoo monthly |
| `ai_crowding.py` | Factor or Crowd? Measuring AI Exposure and Crowding | SEC EDGAR 10-K text + XBRL frames + Yahoo daily + Kenneth R. French Data Library (first run ~1h, cached in `analysis/.cache/`) |
| `quality_cash_fetch.py`, `quality_cash.py` | When Good Companies Burn Cash | SEC EDGAR XBRL frames (all filers) + Yahoo monthly + Kenneth R. French Data Library + Jensen-Kelly-Pedersen factors (first download ~25 min, cached in `analysis/.cache/`; set `SEC_USER_AGENT` to identify yourself to SEC) |
