# CLAUDE.md – HAA-Balanced Streamlit app

This file is the build guide for Claude Code. Read it fully before planning. Work in phases, show a plan for each phase, and wait for approval before implementing it.

## 1. Context

- University group assignment (2270 Financial Modeling, Nova SBE). Main deliverables: a ≤7-page investor prospectus (PDF) and a Jupyter notebook `GroupDD_HAA-Balanced_Notebook.ipynb` that runs in a fresh Google Colab session.
- This repo is the optional app (worth +2 marks). Requirements from the assignment:
  - an app around the same strategy, where the user can change a meaningful assumption and see the resulting performance and benchmark comparison;
  - calculations consistent with the notebook;
  - deployed on Streamlit Community Cloud, with source code, dependencies and run instructions in this public GitHub repo;
  - graders must be able to open both links.
- Strategy: HAA-Balanced (Keller & Keuning 2023, SSRN 4346906). The notebook in this folder (`GroupDD_HAA-Balanced_Notebook.ipynb`) is the reference implementation. Read it before writing any code.
- Audience of the app: graders (finance lecturers) and a prospective investor. They are not developers. The UI must be clear and the numbers must be right.

## 2. Hard rules

1. **Do not change the strategy.** Momentum = mean of 1, 3, 6, 12-month returns on month-end adjusted closes. Canary TIP: if its momentum is ≤ 0, 100% goes to the better of BIL and IEF. Otherwise the top 4 of SPY, IWM, VEA, VWO, VNQ, DBC, IEF, TLT get 25% each, and any of them with momentum ≤ 0 has its 25% replaced by the better of BIL and IEF. Weights decided at month-end t earn the returns of month t+1 (`shift(1)`).
2. **Parity with the notebook.** With the baseline parameters (Section 5) the app must reproduce the notebook's Table 1, Table 2, the cost table, the crisis table and the daily-drawdown table to the displayed precision. A test enforces this (Section 9). If parity fails, stop and report why. Do not "fix" numbers.
3. **The notebook stays standalone.** Do not make `GroupDD_HAA-Balanced_Notebook.ipynb` import from this repo. Do not edit the notebook unless I ask.
4. **No secrets in git.** API keys go only in `.streamlit/secrets.toml` (git-ignored), Streamlit Cloud secrets or GitHub Actions secrets. Add `.streamlit/secrets.toml` to `.gitignore` before the first commit. Commit `.streamlit/secrets.toml.example` with placeholder values.
5. **No silent data changes.** If rows, tickers or months are dropped, print or display it.
6. **No trading.** The app never connects to a broker and never places orders. It only calculates suggested weights and order lists for the user.
7. Every page shows a short disclaimer: "Educational backtest. Not investment advice."
8. Ask before adding a dependency that is not listed in Section 4.

## 3. Repository layout

```
haa-balanced-app/
├── CLAUDE.md
├── README.md                   # what the app is, live link, how to run locally, how it maps to the notebook
├── requirements.txt            # pinned versions
├── app.py                      # Streamlit entry point (st.navigation, top position), top bar, control strip, disclaimer
├── pages/
│   ├── 0_Home.py              # cinematic cover + scroll story (default page), see DESIGN.md §9
│   ├── 1_Backtest.py
│   ├── 2_Robustness.py
│   ├── 3_Live_signal.py
│   ├── 4_Rebalance.py
│   ├── 5_AI_analyst.py
│   └── 6_Method.py
├── haa/
│   ├── __init__.py
│   ├── config.py               # tickers, baseline parameters, dates
│   ├── data.py                 # load snapshot, optional live refresh
│   ├── core.py                 # momentum, weights, backtest, daily valuation
│   ├── metrics.py              # calc_metrics, max_drawdown, tables
│   ├── charts.py               # plotly figures
│   ├── related.py              # GEM and Faber GTAA-5 for the home page story (app only)
│   ├── landing.py              # prepares the JSON data for the home page component
│   └── agent.py                # Claude tool-use loop and tool definitions (Phase 4)
├── scripts/
│   └── update_prices.py        # downloads daily prices to data/prices_latest.parquet
├── data/
│   ├── prices_baseline.parquet # frozen snapshot used for the prospectus baseline (never overwritten automatically)
│   └── prices_latest.parquet   # refreshed daily by GitHub Actions
├── tests/
│   ├── expected_baseline.json  # numbers copied from the final Colab run
│   ├── test_parity.py
│   └── test_core.py
├── .github/workflows/
│   └── update_prices.yml
├── .streamlit/
│   ├── config.toml
│   └── secrets.toml.example
├── .claude/launch.json         # dev server for the Desktop browser preview
└── GroupDD_HAA-Balanced_Notebook.ipynb            # reference copy of the notebook
```

## 4. Stack

- Python 3.12, `streamlit`, `pandas`, `numpy`, `yfinance`, `pyarrow`, `plotly`, `anthropic`, `pytest`.
- Pin exact versions in `requirements.txt`.
- Code style: readable for finance students. Short functions, plain loops where they are clearer, a docstring on every public function, comments explaining the finance logic. No clever one-liners and no unnecessary abstraction.

## 5. Baseline parameters (must match the notebook)

```
START_DATE = "2007-05-01"   # download start
END_DATE   = "2026-10-31"   # exclusive in yfinance
TOP_N      = 4
LOOKBACKS  = [1, 3, 6, 12]
TC_BPS     = 10             # per dollar traded, buys and sells
CANARY     = "TIP" (on)
DEFENSIVE  = ["BIL", "IEF"]
REBALANCE  = monthly
EXECUTION  = month-end close (same close as the signal)
TURNOVER   = target-to-target (as in the notebook)
BENCHMARKS = 60/40 SPY/AGG rebalanced monthly (main), SPY buy and hold
RF         = BIL monthly return
```

The backtest period that results is Aug 2008 – Oct 2026. Show it in the UI.

## 6. Data layer (`haa/data.py`, `scripts/update_prices.py`)

- Source: Yahoo Finance via `yfinance`, `auto_adjust=True`, daily closes for all 12 tickers (`AGG, BIL, DBC, IEF, IWM, SPY, TIP, TLT, VEA, VNQ, VWO`; check the notebook for the exact list).
- `data/prices_baseline.parquet`: created once by `scripts/update_prices.py --baseline` on the same day as the final Colab run. The baseline mode of the app reads only this file. Never overwrite it automatically.
- `data/prices_latest.parquet`: refreshed by the GitHub Action every weekday after the US close. It is used when the user extends the sample to today and on the Live signal page.
- Runtime: the app reads parquet files (fast and reliable). Yahoo is rate-limited on Streamlit Cloud. A live `yfinance` call is allowed only on the Live signal page, behind a button. Wrap it in try/except, cache it with `st.cache_data(ttl=900)`, and fall back to the latest snapshot with a visible note showing the snapshot date.
- Month-end prices: `resample("ME").last()`, then drop months where any ticker is missing, exactly as in the notebook.

GitHub Action `update_prices.yml`: cron on weekdays at 22:30 UTC plus `workflow_dispatch`. It runs `scripts/update_prices.py` and commits `data/prices_latest.parquet` only if it changed. It needs `permissions: contents: write`.

## 7. Core engine (`haa/core.py`, `haa/metrics.py`)

Port the notebook logic 1:1 first and prove parity. Add options only after that. Suggested interface:

```python
@dataclass
class Params:
    top_n: int = 4
    lookbacks: tuple = (1, 3, 6, 12)
    tc_bps: float = 10
    use_canary: bool = True
    canary: str = "TIP"
    rebalance: str = "M"            # "M" monthly, "Q" quarterly, "S" semi-annual
    execution: str = "close"        # "close" = signal close, "next_day" = next trading day close
    turnover_model: str = "target"  # "target" (notebook) or "drift" (drift-adjusted)
    start: str | None = None        # optional sub-period for display
    end: str | None = None

def momentum(monthly_prices, lookbacks) -> pd.DataFrame
def haa_weights(mom_row, params) -> pd.Series
def run_backtest(daily_prices, params) -> BacktestResult
    # fields: gross_ret, net_ret, executed_weights, target_weights, traded,
    #         benchmarks (60/40, SPY), rf, daily_wealth, signal_dates
def calc_metrics(r, bench, rf) -> pd.Series     # identical definitions to notebook section 8
def metrics_table(result, bench_name) -> pd.DataFrame
def crisis_table(result) -> pd.DataFrame        # same windows as notebook section 12
def daily_drawdown_table(result) -> pd.DataFrame  # notebook section 13
```

Option details (all of them must collapse to the notebook when set to baseline):

- **Rebalance frequency.** Momentum and signals are still computed every month-end, but weights are reset to target only at rebalance month-ends. Between rebalances the holdings drift: track the dollar value of each ETF and derive the weights from it each month. Do not apply fixed target weights to every monthly return, because that would be monthly rebalancing in disguise. With `"M"` the result must equal the notebook exactly.
- **Execution.** `"close"` as in the notebook. `"next_day"`: the signal from the month-end close is traded at the close of the first trading day of the next month, so each holding period runs from that execution close to the next execution close. This uses daily prices. Explain it in the UI as the main robustness check on why independent replications report larger drawdowns.
- **Turnover model.** `"target"`: sum of |w_t − w_{t−1}| between consecutive target weights (notebook). `"drift"`: sum of |w_target − w_before_trade|, where w_before_trade are the previous weights after drifting with that month's returns. Cost = turnover × tc_bps / 10,000 in both. The first month includes the purchase from cash.
- **Canary off.** Always top-N offensive, with non-positive assets replaced by the best defensive asset.
- **Benchmarks.** Computed over exactly the same months as the strategy. The benchmark compared with itself shows "–" for beta, alpha, tracking error and IR.

## 8. Pages

No sidebar (see DESIGN.md §9.1). A control strip under the top bar on every analytical page holds the parameter controls, a **"Reset to prospectus baseline"** button, and a badge "✓ Matches prospectus (notebook baseline)" that is visible only when all parameters equal the baseline and the baseline snapshot is used. Add a toggle "Extend sample to latest data" that switches to `prices_latest.parquet`; when it is on, the badge is hidden.

0. **Home** – the default page: cinematic cover, loading intro and scroll story, which includes the Origins content (history, authors, related strategies, published results, and the like-for-like race against GEM and Faber GTAA-5). Full specification in `DESIGN.md`, Sections 4b and 9.
1. **Backtest** – KPI row (CAGR, Sharpe, max drawdown for HAA net / 60/40 / SPY). Cumulative performance chart starting at 1 with both benchmarks. Table 1 (benchmark 60/40) and Table 2 (beta, alpha, tracking error, IR vs SPY), formatted like the notebook. Drawdown chart with a monthly/daily toggle. Stacked weights chart. Crisis table. Turnover and cost drag. Every number gets a one-line plain-English tooltip saying what it means for the investor.
2. **Robustness** – Sharpe heatmap of TOP_N (2–6) × cost (0, 5, 10, 25, 50 bp). Canary on vs off. Lookback sets (1-3-6-12, 12 only, 1-3-6). Execution close vs next day. Sub-periods: full sample vs from 2023-03-01 (after the paper's publication; label it "post-publication, out of sample"). Cache expensive grids with `st.cache_data`.
3. **Live signal** – The last official signal (latest completed month-end) and its weights. A provisional signal "if the month ended today", from the latest prices. The TIP momentum value with a gauge showing its distance from zero. Provisional vs official weights side by side. The next rebalance date (last trading day of the month). Snapshot date and data source shown clearly.
4. **Rebalance** – The user enters the portfolio value (EUR or USD) and current holdings in `st.data_editor` (ticker, shares) or uploads a CSV. Choice of target: official or provisional signal. Output: an order list (ticker, current shares, target shares, whole-share buy/sell, estimated cost at tc_bps), leftover cash and a CSV download. A note that EEA/UK retail investors cannot buy US-domiciled ETFs under PRIIPs, and that UCITS equivalents would add tracking difference. No broker connection.
5. **AI analyst** – see Section 10.
6. **Method** – Strategy rules, data, timing, assumptions and limitations (taken from the notebook text), links to the notebook and the GitHub repo, and an AI-use note stating that the app was built with Claude Code and the analyst uses the Claude API.

Charts: plotly, one consistent colour per series across all pages (HAA, 60/40, SPY). Clean layout: `st.set_page_config(layout="wide")`, a short intro sentence on top of each page, no emoji clutter.

## 9. Tests (`tests/`)

- `expected_baseline.json`: I will provide the values from the final Colab run (Table 1, Table 2, cost table, crisis table, daily drawdown table, average turnover, cost drag). Until then, create the file structure with `null` values and let the parity test skip with a clear message.
- `test_parity.py`: runs `run_backtest` on `prices_baseline.parquet` with baseline Params and compares with `expected_baseline.json` at the displayed precision (percentages to 0.01 pp, ratios to 0.01).
- `test_core.py`: unit tests on small synthetic prices — weights always sum to 1; canary off when TIP momentum ≤ 0; no look-ahead (changing prices after month t does not change the weights decided at t); quarterly rebalancing with zero returns equals monthly; daily wealth at each month-end equals monthly wealth.
- Run `pytest` before every commit.

## 10. AI analyst (Phase 4, `haa/agent.py`, `pages/5_AI_analyst.py`)

- Uses the `anthropic` Python SDK, Messages API with tool use. Model from secrets: `ANTHROPIC_MODEL`, default `claude-sonnet-5-5`; `claude-haiku-5-5` is the cheaper option.
- Tools (thin wrappers around the core engine; return compact JSON, never whole time series):
  - `run_backtest(top_n, lookbacks, tc_bps, use_canary, rebalance, execution, start, end)` → metrics for HAA net, 60/40 and SPY, plus turnover and cost drag
  - `compare_scenarios(list_of_param_sets)` → side-by-side metrics
  - `get_holdings(start, end)` → monthly weights and canary state for the period (max 36 rows)
  - `get_current_signal()` → official and provisional weights, TIP momentum, snapshot date
  - `get_baseline_summary()` → the prospectus numbers
- System prompt rules:
  - Answer only with numbers returned by tools, and say which parameters were used.
  - Explain in plain English what the result means for the investor.
  - State limitations when relevant: in-sample period, month-end data, costs.
  - Never give personalised investment advice and never claim the strategy beats the market when the information ratio does not support it.
  - Reply in the user's language.
- Show each tool call in an expander ("Ran backtest with: …") so the user can see what was computed.
- Guardrails:
  - The page is gated by a password (`APP_PASSWORD` in secrets).
  - At most 15 messages per session.
  - A process-wide daily counter (`st.cache_resource`), with the limit set in secrets (`DAILY_MESSAGE_LIMIT`).
  - `max_tokens` capped.
  - If the key is missing, the page shows a friendly "AI analyst not configured" message instead of crashing.
- Suggested starter questions as buttons, e.g. "What if we hold the top 3 and switch the canary off since 2015?", "Why was the portfolio defensive in 2022?", "How much do costs matter?"

## 11. Local run and preview

- `python -m venv .venv`, activate it, `pip install -r requirements.txt`, `streamlit run app.py`.
- `.claude/launch.json` for the Desktop browser preview (adjust the Python path to the venv on this OS):

```json
{
  "version": "0.0.1",
  "configurations": [
    {
      "name": "streamlit",
      "runtimeExecutable": "python",
      "runtimeArgs": ["-m", "streamlit", "run", "app.py", "--server.port", "8501", "--server.headless", "true"],
      "port": 8501
    }
  ]
}
```

- After UI changes, open the preview, click through every page with baseline and non-baseline parameters, and check for errors and layout problems.

## 12. Phases and acceptance criteria

- **Phase 1 – Core + parity.** `haa/` engine ported from the notebook, baseline snapshot script, tests. Done when `pytest` passes and the parity test is green (or skipped only because `expected_baseline.json` is empty).
- **Phase 2 – Backtest + Robustness + Method pages, deployment files.** README, requirements, secrets example, `update_prices.yml`. Done when the app runs locally, the baseline badge shows, and every option changes the results sensibly.
- **Phase 3 – Live signal + Rebalance pages.**
- **Phase 4 – AI analyst.**

Commit after each working step with clear messages, and push at the end of each phase. Before pushing, run `pytest` and check that no secret is staged (`git diff --cached`).

## 13. README must contain

The live app URL, a one-paragraph description, how the app maps to notebook sections, the baseline parameters and the parity guarantee, how to run locally, the data source and snapshot policy, limitations, the disclaimer, and an AI-use statement.
