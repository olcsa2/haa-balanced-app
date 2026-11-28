"""Robustness page: how sensitive the results are to the main assumptions."""

from dataclasses import replace

import pandas as pd
import streamlit as st

from haa import charts, config, ui
from haa.metrics import calc_metrics, period_slice, scenario_summary

base_params, use_latest = ui.current_params()
base_result = ui.current_result()

ui.page_header("02 — Robustness", "Robustness",
               "Each comparison changes one assumption and keeps all other settings from the strip above. "
               "Results that hold up across these checks are more trustworthy than a single backtest.")
st.html(ui.sample_line(base_result))

PCT_KEYS = ["CAGR", "Ann. volatility", "Max drawdown (monthly)", "Max drawdown (daily)",
            "Annual cost drag"]
ROW_ORDER = ["Period", "CAGR", "Ann. volatility", "Sharpe ratio", "Max drawdown (monthly)",
             "Max drawdown (daily)", "Information ratio vs 60/40", "Annual one-way turnover",
             "Annual cost drag"]
MEANINGS = {
    "CAGR": ui.TOOLTIPS["CAGR"],
    "Ann. volatility": ui.TOOLTIPS["Ann. volatility"],
    "Sharpe ratio": ui.TOOLTIPS["Sharpe ratio"],
    "Max drawdown (monthly)": ui.TOOLTIPS["Max drawdown"],
    "Max drawdown (daily)": "Worst fall from a previous peak using daily data: the deeper, more realistic loss.",
    "Information ratio vs 60/40": ui.TOOLTIPS["Information ratio"],
    "Annual one-way turnover": "How much of the portfolio is sold (and bought back) per year.",
    "Annual cost drag": "Return lost per year to trading costs.",
}


def comparison(scenarios):
    """HAA (net) metrics, one column per scenario (label -> Params), shown as a table.

    A skeleton is shown while the backtests run (each is cached afterwards).
    """
    slot = st.empty()
    slot.html(ui.skeleton(lines=3, tall=False))
    columns = {}
    for label, params in scenarios.items():
        summary = scenario_summary(ui.cached_backtest(params, use_latest))
        first = pd.Timestamp(summary.pop("first_month"))
        last = pd.Timestamp(summary.pop("last_month"))
        summary["Period"] = f"{first:%b %Y} – {last:%b %Y}"
        columns[label] = summary
    table = pd.DataFrame(columns).reindex(ROW_ORDER)
    shown = table.astype(object)
    for row in table.index:
        for col in table.columns:
            value = table.loc[row, col]
            if row == "Period":
                shown.loc[row, col] = value
            elif row in PCT_KEYS:
                shown.loc[row, col] = ui.pct(value)
            elif row == "Annual one-way turnover":
                shown.loc[row, col] = ui.pct(value, 0)
            else:
                shown.loc[row, col] = "–" if pd.isna(value) else f"{value:.2f}"
    with slot.container():
        ui.html_table(shown, highlight=table.columns[0], meanings=MEANINGS)


# ---------- heatmap ----------
benchmark = scenario_summary(base_result, config.BENCH_6040)["Sharpe ratio"]
ui.section("Sharpe ratio: ETFs held × transaction cost",
           f"Blue cells beat the 60/40 Sharpe ratio of {benchmark:.2f} over the same months; red cells "
           "fall short. The outlined cell is the prospectus baseline (4 ETFs, 10 bp).")
heat_slot = st.empty()
heat_slot.html(ui.skeleton(lines=2))
rows = {}
for top_n in range(2, 7):
    result = ui.cached_backtest(replace(base_params, top_n=top_n), use_latest)
    returns, traded, rf = period_slice(result)
    row = {}
    for bps in config.COST_LEVELS_BPS:
        net = returns[config.HAA_GROSS] - traded * bps / 10000
        row[f"{bps} bp"] = calc_metrics(net, returns[config.BENCH_6040], rf)["Sharpe ratio"]
    rows[f"{top_n} ETFs"] = row
sharpe_grid = pd.DataFrame(rows).T
with heat_slot.container():
    st.plotly_chart(charts.sharpe_heatmap(sharpe_grid, benchmark, ("4 ETFs", "10 bp")),
                    theme=None, config=charts.PLAIN_CONFIG)
st.html('<p class="footnote">▲ above and ▼ below the 60/40 Sharpe ratio. Other settings as in the strip above.</p>')

# ---------- one-at-a-time checks ----------
ui.section("Canary rule on vs off",
           "Without the canary the strategy always holds the top offensive assets, apart from assets "
           "with negative momentum.")
comparison({
    "Canary on": replace(base_params, use_canary=True),
    "Canary off": replace(base_params, use_canary=False),
})

ui.section("Momentum lookbacks", "Which return windows feed the momentum score.")
comparison({
    "1-3-6-12 (baseline)": replace(base_params, lookbacks=(1, 3, 6, 12)),
    "12 only": replace(base_params, lookbacks=(12,)),
    "1-3-6": replace(base_params, lookbacks=(1, 3, 6)),
})

ui.section("Execution: signal close vs next trading day",
           "The notebook trades at the same close that produces the signal, which is hard to do in "
           "practice. Trading one day later is the main check on why independent replications report "
           "larger drawdowns than the paper.")
comparison({
    "Signal close (notebook)": replace(base_params, execution="close"),
    "Next trading day close": replace(base_params, execution="next_day"),
})

ui.section("Sub-periods",
           "HAA was published in February 2023. Only the months after that are truly out of sample.")
comparison({
    "Full sample": replace(base_params, start=None, end=None),
    "From Mar 2023 (post-publication, out of sample)": replace(base_params, start="2023-03", end=None),
})

st.html('<p class="footnote">All numbers are for HAA (net) against 60/40, over the display period chosen '
        "in the strip above unless the column says otherwise. The highlighted column is the first scenario "
        "of each comparison.</p>")
