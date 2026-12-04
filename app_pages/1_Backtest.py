"""Backtest page: hero KPIs, growth of 1 with the regime ribbon, Tables 1 and 2,
drawdowns, holdings, crisis cards, turnover and costs."""

import streamlit as st

from haa import charts, config, ui
from haa.landing import HEIGHTS as landing_heights, allocation_chart
from haa.metrics import (RELATIVE_ROWS, cost_table, crisis_table, daily_drawdown_table,
                         display_daily_wealth, display_monthly_wealth, fmt, metrics_table,
                         regime_series, turnover_stats)

result = ui.current_result()
params = result.params
_, use_latest = ui.current_params()

ui.page_header("01 — Backtest", "Backtest",
               "How HAA-Balanced would have performed with the settings in the strip above, "
               "compared with a 60/40 SPY/AGG portfolio and SPY.")
st.html(ui.sample_line(result))
ui.show_engine_notes(result)

table1 = metrics_table(result, config.BENCH_6040)
table_spy = metrics_table(result, config.BENCH_SPY)
returns = result.returns.loc[params.start:params.end]

# ---------- hero: three HAA numbers, benchmarks as chips ----------
differs = bool(ui.differing_parameters(params, use_latest))
baseline_table = metrics_table(ui.baseline_result(), config.BENCH_6040) if differs else None

HERO = [
    # (row in Table 1, label, decimals, as percent, higher is better)
    ("CAGR", "CAGR · HAA (net)", 2, True, True),
    ("Sharpe ratio", "Sharpe ratio · HAA (net)", 2, False, True),
    ("Max drawdown", "Max drawdown · HAA (net)", 2, True, True),
]
with st.container(key="kpi_hero"):
    columns = st.columns(3, gap="medium")
    for column, (row, label, decimals, percent, higher_is_better) in zip(columns, HERO):
        scale = 100 if percent else 1
        suffix = "%" if percent else ""
        value = table1.loc[row, config.HAA_NET] * scale
        chips = []
        for name in (config.BENCH_6040, config.BENCH_SPY):
            text = f"{table1.loc[row, name] * scale:.{decimals}f}{suffix}".replace("-", "−")
            chips.append((charts.SHORT_NAMES[name], ui.SERIES_COLORS[name], text))
        delta = None
        if differs:
            base_value = baseline_table.loc[row, config.HAA_NET] * scale
            delta = ui.delta_chip(value, base_value, decimals, " pp" if percent else "",
                                  higher_is_better)
        with column:
            ui.kpi_tile(f"hero_{row}", label, value, decimals, suffix, ui.TOOLTIPS[row], chips, delta)

# ---------- growth of 1 with crisis windows and the regime ribbon ----------
ui.section("Growth of 1",
           f"HAA net of {params.tc_bps:g} bp costs. Shaded: crisis windows. The ribbon underneath "
           "shows the strategy state in each month.")
wealth = display_monthly_wealth(result)
regime = regime_series(result).loc[returns.index]
with st.container(key="cum_chart"):
    st.plotly_chart(charts.cumulative_story(wealth, regime), theme=None, config=charts.ZOOM_CONFIG)
st.html(ui.legend([
    ("HAA (net)", charts.ACCENT, "line"), ("60/40 SPY/AGG", charts.COOL, "line"),
    ("SPY", charts.WARM, "line"),
    ("Offensive", charts.REGIME_STYLE["offensive"][1], "box"),
    ("Partly defensive", charts.REGIME_STYLE["partial"][1], "box"),
    ("Fully defensive (canary)", charts.REGIME_STYLE["defensive"][1], "box"),
    ("Canary fired", charts.ACCENT, "box"),
]))
if params.use_canary:
    defensive_share = result.canary_defensive.loc[:returns.index[-1]]
    st.html(f'<p class="footnote">The canary (TIP) put the portfolio fully in defence in '
            f"{defensive_share.mean():.1%} of the {len(defensive_share)} traded months of the full sample.</p>")
else:
    st.html('<p class="footnote">Canary rule is off.</p>')

# ---------- Tables 1 and 2 ----------
ui.section("Table 1 – Performance, benchmark = 60/40 SPY/AGG",
           "Hover a measure for what it means for an investor.")
ui.html_table(fmt(table1), highlight=config.HAA_NET, meanings=ui.TOOLTIPS)
ui.section("Table 2 – Beta, alpha and information ratio against SPY")
ui.html_table(fmt(table_spy.loc[RELATIVE_ROWS]), highlight=config.HAA_NET, meanings=ui.TOOLTIPS)
st.html('<p class="footnote">A benchmark has no beta, alpha, tracking error or information ratio '
        "against itself (–). Beta is not annualized; the other measures are annualized from monthly "
        "returns.</p>")

# ---------- drawdowns ----------
ui.section("Drawdowns", "Month-end data hides losses that happen and recover inside a month.")
frequency = st.segmented_control("Data frequency", ["Monthly", "Daily"], default="Monthly",
                                 help="Month-end data hides losses that happen and recover inside a month.")
if frequency == "Daily":
    st.plotly_chart(charts.drawdown_chart(display_daily_wealth(result), "daily data"),
                    theme=None, config=charts.PLAIN_CONFIG)
else:
    st.plotly_chart(charts.drawdown_chart(wealth, "month-end data"),
                    theme=None, config=charts.PLAIN_CONFIG)
st.html(ui.legend([("HAA (net)", charts.ACCENT, "line"), ("60/40 SPY/AGG", charts.COOL, "line"),
                   ("SPY", charts.WARM, "line")]))

dd_table = daily_drawdown_table(result)
shown = dd_table.copy().astype(object)
for col in ["Monthly data (Table 1)", "Daily data"]:
    shown[col] = dd_table[col].map(ui.pct)
shown["Understatement (pp)"] = dd_table["Understatement (pp)"].map(lambda v: f"{v:.1f}")
shown["Date of daily trough"] = dd_table["Date of daily trough"].map(lambda d: d.isoformat())
ui.html_table(shown, highlight=None, index_label="Portfolio")
st.html('<p class="footnote">Max drawdown with month-end vs daily data. The daily figure is the '
        "deeper, more realistic loss.</p>")

# ---------- holdings ----------
ui.section("Holdings", "Weights held each month, grouped by asset class, with the TIP momentum behind "
                       "them. Point at the chart to read a month.")
# the same chart as on the home page, built for the current settings
st.iframe(allocation_chart(result, returns.index), height=landing_heights["allocation"])

# ---------- crisis cards ----------
ui.section("Crisis periods", "Net of costs, month-end data. The backtest starts in Aug 2008, so the "
                             "GFC window misses the decline before that.")
crises = crisis_table(result)
if crises.empty:
    st.html('<p class="footnote">No crisis window falls inside the selected display period.</p>')
else:
    cards = []
    for period in crises.index.get_level_values(0).unique():
        first_month, last_month = config.CRISES[period]
        window_returns = returns.loc[first_month:last_month]
        # daily wealth over the window, rebased to 1 (for the sparkline only)
        start_date = result.periods.loc[window_returns.index[0], "start"]
        end_date = result.periods.loc[window_returns.index[-1], "end"]
        daily = result.daily_wealth.loc[start_date:end_date]
        daily = daily / daily.iloc[0]
        rows = []
        for name in (config.HAA_NET, config.BENCH_6040, config.BENCH_SPY):
            values = crises.loc[(period, name)]
            rows.append((charts.SHORT_NAMES[name], ui.SERIES_COLORS[name],
                         ui.pct(values["Total return"], 1), ui.pct(values["Max drawdown"], 1),
                         values["Total return"]))
        title, _, when = period.partition(": ")
        cards.append({
            "title": title,
            "when": f"{when} · {len(window_returns)} months",
            "sparkline": charts.sparkline_svg({name: daily[name] for name in daily.columns}),
            "rows": rows,
        })
    ui.crisis_cards(cards)

# ---------- turnover and costs ----------
ui.section("Turnover and costs", "HAA (net) at different cost levels, benchmark 60/40. "
                                 "Slippage, fees and taxes are not included.")
stats = turnover_stats(result)
st.html(f"""
<div class="stats">
  <div class="stat"><div class="k" title="How much of the portfolio is sold (and bought back) per year. 100% = the whole portfolio once.">Average annual one-way turnover</div>
       <div class="v">{stats['avg_annual_one_way_turnover']:.0%}</div></div>
  <div class="stat"><div class="k" title="Return lost per year to trading costs of {params.tc_bps:g} bp per dollar traded.">Average annual cost drag</div>
       <div class="v">{ui.pct(stats['avg_annual_cost_drag'])}</div></div>
</div>""")
costs = fmt(cost_table(result))
current_level = f"{params.tc_bps:g} bp"
ui.html_table(costs, highlight=current_level if current_level in costs.columns else None,
              meanings=ui.TOOLTIPS)
