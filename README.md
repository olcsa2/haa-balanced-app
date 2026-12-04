# HAA-Balanced backtest app

**Live app:** https://finmodnova.streamlit.app/

An interactive companion to our investor prospectus on **Hybrid Asset Allocation – Balanced**
(Keller and Keuning 2023, SSRN 4346906), built for the 2270 Financial Modeling group assignment at
Nova SBE. The app reproduces the prospectus backtest from the notebook `GroupDD_HAA-Balanced_Notebook.ipynb` and lets
you change the main assumptions (number of ETFs held, momentum lookbacks, transaction costs, canary
rule, rebalance frequency, execution day, turnover model, sample period). It shows how performance
and the comparison with a 60/40 SPY/AGG portfolio and SPY change. It also shows the current signal,
turns it into a whole-share order list, and has an AI analyst that answers questions by running the
backtest engine.

> Educational backtest. Not investment advice. The app never connects to a broker and never places orders.

## Pages and how they map to the notebook

| Page | What it shows | Notebook sections |
|---|---|---|
| Home | History playback of the prospectus backtest (HAA, 60/40 and SPY growth of 1 with the crisis windows), then drawdowns, the monthly allocation with a month scrubber and the canary months, the momentum ranking at five real month-ends, Keller and Keuning's earlier models (with sources), a like-for-like comparison with GEM and Faber GTAA-5 computed in the app (not part of the prospectus), published and replicated results, results since publication | 9–13 (baseline numbers) |
| Backtest | KPIs, growth of 1, Table 1 (vs 60/40), Table 2 (vs SPY), monthly/daily drawdowns, weights, crisis table, turnover and cost table | 3–13 |
| Robustness | Sharpe heatmap TOP_N × costs; canary on/off; lookback sets; execution close vs next day; full sample vs post-publication (from Mar 2023) | 11 and extensions |
| Live | Official signal (latest month-end), provisional signal (latest close), TIP momentum gauge, next rebalance date | 4–5 applied to the latest data |
| Rebalance | Order list from your holdings (whole shares, estimated costs, leftover cash), CSV download | – |
| AI Analyst | Questions in plain language, answered with tool calls to the engine (password-protected) | – |
| Method | Rules, data, timing, measures, limitations, links, AI use | 2–8, 14–15 |

Code: `haa/core.py` (momentum, allocation rule, backtest, daily valuation), `haa/metrics.py`
(measures and tables), `haa/data.py` (snapshots), `haa/charts.py`, `haa/ui.py` (shared Streamlit
helpers), `haa/agent.py` (AI analyst tools and loop), `haa/related.py` (GEM and GTAA-5 for the home page), `haa/landing.py` (builds the home page from engine
output; styles and motion in `assets/home_frames.css` and `assets/home_frames.js`). All words on the home
page and in the top bar are in `content/home_copy.yaml`, so they can be edited without touching code
(read by `haa/content.py`; every text value in double quotes). Pages live in `app_pages/` (not `pages/`, which
Streamlit would treat as its older automatic multipage folder). There is no sidebar: tabs in the top
bar switch pages, and a control strip under the top bar (analytical pages) shows the current settings,
with **Adjust** (a dialog: changes apply on **Apply**; Esc, the close icon or a click outside cancels)
and **Reset to baseline**. Settings persist across pages. The top-bar badge lists every setting that
differs from the prospectus.

## Baseline parameters and the parity guarantee

```
START_DATE = 2007-05-01, END_DATE = 2026-10-31 (exclusive)
TOP_N = 4, LOOKBACKS = 1, 3, 6, 12 months, TC = 10 bp per dollar traded
Canary TIP on, defensive BIL/IEF, monthly rebalancing at the signal close,
target-to-target turnover, benchmarks 60/40 SPY/AGG (monthly rebalanced) and SPY, RF = BIL
Backtest period: Aug 2008 – Oct 2026 (219 months)
```

With these settings and the frozen snapshot `data/prices_baseline.parquet`, the top bar shows
**"✓ Matches prospectus (notebook baseline)"**. Two automated tests back this up:

- `tests/test_core.py::test_engine_matches_notebook_code_baseline` runs a copy of the notebook code
  (`tests/notebook_reference.py`) and the app engine on the same prices and requires identical
  returns, weights, turnover and daily wealth.
- `tests/test_parity.py` compares Table 1, Table 2, the cost table, the crisis table, the daily
  drawdown table, turnover and cost drag with the numbers of the final Colab run
  (`tests/expected_baseline.json`), at the displayed precision. To fill that file, run
  `scripts/colab_export_snippet.py` in a new cell at the end of the notebook in Colab and paste the
  printed JSON. Until then those tests are skipped.

Every option collapses to the notebook when it is set to its baseline value, and the tests check this.

## Run locally

Python 3.12:

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows; on macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
pytest
```

The AI analyst needs `.streamlit/secrets.toml` (copy `.streamlit/secrets.toml.example`). All
other pages work without it.

## Deploy on Streamlit Community Cloud

1. Sign in at share.streamlit.io with GitHub and choose **Create app → Deploy a public app from GitHub**.
2. Repository `haa-balanced-app`, branch `main`, main file `app.py`. Under **Advanced settings**
   choose Python 3.12 and paste the secrets from `.streamlit/secrets.toml.example` with real values.
3. Put the app URL at the top of this README (currently https://finmodnova.streamlit.app/).

## Data and snapshot policy

- Yahoo Finance through `yfinance`, adjusted closes (`auto_adjust=True`, total returns), 11 ETFs:
  AGG, BIL, DBC, IEF, IWM, SPY, TIP, TLT, VEA, VNQ, VWO.
- `data/prices_baseline.parquet`: frozen snapshot for the prospectus, created with
  `python scripts/update_prices.py --baseline`. It is never overwritten automatically (the script
  refuses without `--force`).
- `data/prices_latest.parquet`: refreshed every weekday at 22:30 UTC by the GitHub Action
  `.github/workflows/update_prices.yml`, used by "Extend sample to latest data", Live signal and
  Rebalance. A month that has not ended yet is left out of the backtest (with a note).
- The app reads only these files at runtime. The one live Yahoo call is the refresh button on the
  Live signal page. It is cached for 15 minutes and falls back to the snapshot if it fails.
- Months where any ETF has no price yet are dropped and listed on the Backtest page.

## Limitations

The backtest is mostly in-sample (HAA was published in Feb 2023), uses ETFs chosen with hindsight,
trades at the same close as the signal, and uses month-end data, which understates drawdowns (daily
drawdowns are shown too). Costs are a fixed number of basis points times turnover, without
slippage, fees or taxes. Yahoo adjusted prices can be revised. EEA/UK retail investors usually
cannot buy US-domiciled ETFs (PRIIPs); UCITS equivalents add tracking difference. See the Method page.

## AI use

The app was built with the help of Claude Code (Anthropic). The group reviewed the code, and the
tests above check the numbers against the notebook. The AI analyst page calls the Claude API
(model set in the secrets, default `claude-sonnet-5-5`). It can only call this app's backtest
functions, and each calculation it runs is shown to the user.
