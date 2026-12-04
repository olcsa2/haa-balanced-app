"""Method page: rules, data, timing, assumptions, limitations, links and AI use."""

import streamlit as st

from haa import config, ui

ui.page_header("06 — Method", "Method",
               "How the strategy and the backtest work. The numbers in this app come from the same "
               "rules as the notebook GroupDD_HAA-Balanced_Notebook.ipynb that accompanies the prospectus.")

st.html('<span class="reading-page"></span>')   # style.css sets this page in one reading column

ui.section("Strategy: HAA-Balanced (Keller and Keuning, 2023)", overline="01 — Rules")
st.markdown(f"""
- **Offensive ETFs** (held in good times): {", ".join(config.OFFENSIVE)}
- **Defensive ETFs** (held in bad times): {", ".join(config.DEFENSIVE)}
- **Canary** (signal only, never held): {config.CANARY}
- **Momentum** of an ETF = average of its 1, 3, 6 and 12-month returns, on month-end adjusted closes.

At each month-end:

1. If the momentum of TIP is not positive, 100% goes to the better of BIL and IEF.
2. Otherwise the 4 offensive ETFs with the highest momentum get 25% each.
3. If one of those 4 has non-positive momentum, its 25% goes to the better of BIL and IEF.

Source: Keller, W. J. and Keuning, J. W. (2023), *Dual and Canary Momentum with Rising Yields/Inflation:
Hybrid Asset Allocation (HAA)*, SSRN 4346906.
""")

ui.section("Data", overline="02 — Data")
st.markdown(f"""
- Yahoo Finance through `yfinance`, prices adjusted for splits and dividends (total returns).
- Daily closes are turned into month-end prices. Months where any ETF has no price yet are dropped
  (VEA starts last, in July 2007).
- The prospectus baseline uses a frozen snapshot from {config.START_DATE} to {config.END_DATE}
  (exclusive). The backtest period is Aug 2008 – Oct 2026, because the first signal needs 12 months
  of history.
- "Extend sample to latest data" switches to a snapshot that a GitHub Action refreshes every weekday.
  A month that has not finished yet is left out of the backtest.
""")

ui.section("Timing and costs", overline="03 — Timing")
st.markdown(f"""
- Weights decided at the end of month t earn the returns of month t+1, so each decision only uses
  prices known at the time.
- Baseline: the trade happens at the same month-end close that produces the signal. The robustness
  check trades at the close of the next trading day instead.
- Costs: {config.TC_BPS} bp on every dollar traded (buys and sells), on the change between consecutive
  target weights. The first month includes the purchase from cash. The drift-adjusted option also
  counts the trades needed to undo the drift of the weights inside the month.
- Benchmarks: 60/40 SPY/AGG rebalanced monthly (main) and SPY buy and hold, before costs, over exactly
  the same months. Risk-free rate: the monthly return of BIL.
- With quarterly or semi-annual rebalancing the signal is still computed every month, but the
  portfolio is only traded back to target on those dates. In between, the holdings drift with prices.
""")

ui.section("Measures", overline="04 — Measures")
for name, meaning in ui.TOOLTIPS.items():
    st.markdown(f"- **{name}**: {meaning}")

ui.section("Limitations", overline="05 — Limitations")
st.markdown("""
- **Concentration**: at most 4 ETFs are held, and in defence mode a single ETF. The canary rule
  depends on one signal asset (TIP).
- **Execution**: trading at the signal close is an idealisation. Orders sent after the close or the
  next day get different prices.
- **Survivorship bias**: the ETFs were picked with hindsight and all still exist.
- **Monthly data understates drawdowns**; the Backtest page also shows daily drawdowns.
- **Sample start**: the backtest starts in August 2008 and misses the decline from late 2007.
- **In-sample**: HAA was published in February 2023, so 2008–2022 overlaps the authors' own test
  period. Only the months after that are out of sample.
- **Data**: Yahoo adjusted prices can be revised, so a later download may differ slightly.
- **Costs**: a fixed number of basis points times turnover. Slippage, wide spreads in stress, fees and
  taxes are not included.
- **Retail access**: EEA/UK retail investors usually cannot buy US-domiciled ETFs (PRIIPs). UCITS
  equivalents would add tracking difference.
""")

ui.section("Links", overline="06 — Links")
st.markdown(f"""
- Notebook (reference implementation): [{ui.NOTEBOOK_URL}]({ui.NOTEBOOK_URL})
- Source code: [{ui.REPO_URL}]({ui.REPO_URL})
""")

ui.section("AI use", overline="07 — AI use")
st.markdown("""
This app was built with the help of Claude Code (Anthropic). The group reviewed the code, and an
automated parity test checks that the baseline numbers equal the notebook's. The AI analyst page
uses the Claude API: it can only run the backtest engine of this app and report the numbers it
returns.
""")
