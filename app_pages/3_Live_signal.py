"""Live signal page: the latest official signal and a provisional one from today's prices."""

import pandas as pd
import streamlit as st

from haa import config, ui
from haa.core import current_signals
from haa.metrics import defensive_slots

ui.page_header("03 — Live signal", "Live signal",
               "The weights HAA holds this month (official signal) and what they would be if the month "
               "ended at the latest close (provisional signal). Only the official signal is traded.")

prices, source = ui.signal_prices()
params = ui.strategy_params()
signals = current_signals(prices, params)

st.html(f'<p class="sample-line">Data source: <b>{source}</b></p>')
st.button("Refresh with live Yahoo Finance prices",
          help="Downloads the last few weeks of prices. Cached for 15 minutes.",
          on_click=lambda: st.session_state.update(live_requested=True))
if not params.is_baseline():
    st.info("The signal uses the strategy settings under Assumptions, which differ from the prospectus baseline.")

official_date = signals["official_date"]
provisional_date = signals["provisional_date"]
next_date = ui.next_rebalance_date(provisional_date, params.rebalance)


def state_text(mom_row):
    """('Offensive', 'off') / ('Partly defensive', 'def') / ('Defensive', 'def') with slot count."""
    slots = defensive_slots(mom_row, params)
    if params.use_canary and mom_row[params.canary] <= 0:
        return "Defensive", "def", "Canary triggered: 100% in the better of BIL and IEF."
    if slots > 0:
        return "Partly defensive", "def", f"{slots} of {params.top_n} slots in the better of BIL and IEF."
    return "Offensive", "off", f"Top {params.top_n} offensive ETFs, {1 / params.top_n:.0%} each."


off_name, off_css, off_note = state_text(signals["official_momentum"])
pro_name, pro_css, pro_note = state_text(signals["provisional_momentum"])
st.html(f"""
<div class="signal-state">
  <div class="card"><div class="k">Official signal · month-end {official_date:%d %b %Y}</div>
    <div class="v">{off_name}<span class="state-chip {off_css}">held now</span></div>
    <div class="s">{off_note}</div></div>
  <div class="card"><div class="k">Provisional signal · latest close {provisional_date:%d %b %Y}</div>
    <div class="v">{pro_name}<span class="state-chip {pro_css}">if the month ended now</span></div>
    <div class="s">{pro_note} Changes daily until the month-end.</div></div>
</div>""")

# ---------- canary and countdown ----------
ui.section("Canary: TIP momentum",
           "The needle shows the provisional value; the grey tick shows the official value. "
           "At or below zero the canary sends the portfolio into shelter.")
tip_official = signals["official_momentum"][params.canary]
tip_provisional = signals["provisional_momentum"][params.canary]
left, right = st.columns([1.1, 1], gap="large")
with left:
    ui.canary_gauge("tip", tip_provisional, tip_official)
with right:
    if next_date is not None:
        close = pd.Timestamp(f"{next_date:%Y-%m-%d} 16:00", tz="America/New_York")
        ui.countdown(close, "Next rebalance")
    change = (tip_provisional - tip_official) * 100
    if not params.use_canary:
        reading = "The canary rule is switched off under Assumptions, so TIP does not affect the weights."
    elif tip_provisional > 0:
        reading = (f"TIP momentum is {tip_provisional * 100:.2f} pp above zero: the portfolio would stay "
                   "in offensive mode if the month ended today.")
    else:
        reading = (f"TIP momentum is {abs(tip_provisional) * 100:.2f} pp below zero: the portfolio would "
                   "move fully into the better of BIL and IEF if the month ended today.")
    st.html(f"""
<div class="stats" style="margin-top:1rem">
  <div class="stat"><div class="k">TIP momentum, provisional</div><div class="v">{ui.pct(tip_provisional).replace('-', '−')}</div></div>
  <div class="stat"><div class="k">TIP momentum, official</div><div class="v">{ui.pct(tip_official).replace('-', '−')}</div></div>
</div>
<p class="footnote">{f"{change:+.2f}".replace("-", "−")} pp since the official signal. {reading}</p>""")
    st.html('<p class="footnote">Rebalance date: last trading day of the month (approximate: weekends '
            "and US federal holidays only).</p>")

# ---------- weights ----------
ui.section("Weights: official vs provisional",
           "Solid bars: held this month. Striped bars: the weights if the month ended at the latest close.")
ui.weight_pairs(signals["official_weights"], signals["provisional_weights"],
                f"Official ({official_date:%b %Y})", f"Provisional ({provisional_date:%d %b})")


def group_of(ticker):
    """Role of an ETF in the strategy."""
    if ticker == config.CANARY:
        return "Canary"
    if ticker in config.OFFENSIVE and ticker in config.DEFENSIVE:
        return "Offensive + defensive"
    if ticker in config.OFFENSIVE:
        return "Offensive"
    if ticker in config.DEFENSIVE:
        return "Defensive"
    return "Benchmark only"


def momentum_text(value):
    """Momentum as a percentage; a value that rounds to zero is shown without a minus sign."""
    if abs(value) < 0.00005:
        return "0.00%"
    return ui.pct(value)


ui.section("Momentum scores", "Average of the 1, 3, 6 and 12-month returns (or the lookbacks chosen "
                              "under Assumptions), at the official month-end and at the latest close.")
official = signals["official_weights"]
provisional = signals["provisional_weights"]
momentum = pd.DataFrame({
    "Group": [group_of(t) for t in config.ALL_TICKERS],
    "Momentum, official": [momentum_text(signals["official_momentum"][t]) for t in config.ALL_TICKERS],
    "Momentum, provisional": [momentum_text(signals["provisional_momentum"][t]) for t in config.ALL_TICKERS],
    "Weight, official": [ui.pct(official[t], 0) for t in config.ALL_TICKERS],
    "Weight, provisional": [ui.pct(provisional[t], 0) for t in config.ALL_TICKERS],
}, index=config.ALL_TICKERS)
ui.html_table(momentum, index_label="ETF",
              signed_cols=("Momentum, official", "Momentum, provisional"))
