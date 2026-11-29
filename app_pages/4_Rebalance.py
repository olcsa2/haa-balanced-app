"""Rebalance page: turn the signal into a whole-share order list. No broker connection."""

import pandas as pd
import streamlit as st

from haa import config, ui
from haa.core import current_signals, order_list

ui.page_header("04 — Rebalance", "Rebalance",
               "Enter your portfolio and current holdings to see which whole-share orders would move it "
               "to the HAA target weights. The app never connects to a broker and never places orders.")

prices, source = ui.signal_prices()
params = ui.strategy_params()
signals = current_signals(prices, params)
last_prices_usd = signals["last_prices"]
st.html(f'<p class="sample-line">Prices: <b>{source}</b>. ETF prices are in USD.</p>')

# ---------- inputs ----------
ui.section("Your portfolio")
left, right = st.columns(2)
with left:
    currency = st.radio("Currency of your portfolio", ["USD", "EUR"], horizontal=True)
    portfolio_value = st.number_input(f"Total portfolio value incl. cash ({currency})",
                                      min_value=0.0, value=100000.0, step=1000.0)
    usd_per_eur = 1.0
    if currency == "EUR":
        usd_per_eur = st.number_input("Exchange rate: USD per 1 EUR", min_value=0.0, value=None,
                                      step=0.01, format="%.4f",
                                      help="Enter today's rate; the app does not download it.")
with right:
    target_choice = st.radio("Target weights", ["Official signal", "Provisional signal"],
                             help="Official = latest month-end signal (what HAA holds this month). "
                                  "Provisional = as if the month ended at the latest close.")
    tc_bps = st.number_input("Cost estimate (bp per amount traded)", min_value=0.0,
                             value=float(params.tc_bps), step=1.0)

if target_choice == "Official signal":
    weights = signals["official_weights"]
    target_label = f"Official signal of {signals['official_date']:%d %b %Y}"
else:
    weights = signals["provisional_weights"]
    target_label = f"Provisional signal from the close of {signals['provisional_date']:%d %b %Y}"
st.html(f'<p class="footnote">{target_label}.</p>')

ui.section("Current holdings", "Click a cell in Shares held and type the number of shares, then press Enter. "
           "You can also upload a CSV with columns ticker, shares.")
uploaded = st.file_uploader("Upload a CSV with columns ticker, shares (optional)", type="csv")
if uploaded is not None:
    holdings = pd.read_csv(uploaded)
    holdings.columns = [c.strip().lower() for c in holdings.columns]
    if not {"ticker", "shares"} <= set(holdings.columns):
        st.error("The CSV needs the columns 'ticker' and 'shares'.")
        st.stop()
    holdings = holdings[["ticker", "shares"]]
else:
    holdings = pd.DataFrame({"ticker": config.ALL_TICKERS, "shares": [0.0] * len(config.ALL_TICKERS)})
with st.container(key="holdings_editor"):        # keyed so the CSS can tidy the grid's toolbar and editor
    holdings = st.data_editor(holdings, num_rows="dynamic", hide_index=True, column_config={
        "ticker": st.column_config.TextColumn("Ticker"),
        "shares": st.column_config.NumberColumn("Shares held", min_value=0.0, step=1.0),
    })

# ---------- clean the holdings (and show what is ignored) ----------
holdings = holdings.dropna(subset=["ticker"])
holdings["ticker"] = holdings["ticker"].astype(str).str.strip().str.upper()
holdings["shares"] = pd.to_numeric(holdings["shares"], errors="coerce").fillna(0.0)
unknown = sorted(set(holdings["ticker"]) - set(config.ALL_TICKERS))
if unknown:
    st.warning("Not in the HAA universe and left out of the calculation: " + ", ".join(unknown)
               + ". Sell or keep them outside this portfolio value.")
holdings = holdings[holdings["ticker"].isin(config.ALL_TICKERS)]
current_shares = holdings.groupby("ticker")["shares"].sum()

if currency == "EUR" and not usd_per_eur:
    st.info("Enter the USD per EUR exchange rate to calculate the orders.")
    st.stop()

# Work in the portfolio currency: convert USD prices once
prices_local = last_prices_usd / usd_per_eur
holdings_value = float((current_shares * prices_local.reindex(current_shares.index)).sum())
if holdings_value > portfolio_value:
    st.warning(f"Your holdings are worth {holdings_value:,.0f} {currency}, more than the portfolio "
               f"value entered. The orders assume the value entered.")

orders, leftover = order_list(current_shares, weights, prices_local, portfolio_value, tc_bps)

# ---------- output: the order ticket ----------
ui.section("Order ticket", "Suggested whole-share orders. Nothing is sent to a broker.")
ui.order_ticket(orders, leftover, holdings_value, currency, target_label, tc_bps)

st.download_button("Download order list (CSV)", orders.to_csv(index=False).encode("utf-8"),
                   file_name="haa_orders.csv", mime="text/csv")

st.html('<p class="footnote note-box">EEA/UK retail investors usually cannot buy US-domiciled ETFs '
        "because of the PRIIPs rules (no KID). UCITS equivalents exist, but they would add tracking "
        "difference compared with this backtest. Prices are the latest closes, not live quotes, and "
        "exclude spreads.</p>")
