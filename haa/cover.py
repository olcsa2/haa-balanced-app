"""Data for the animated cover on top of the Backtest page.

The cover always shows the prospectus baseline (baseline parameters, frozen
snapshot), so it does not change with the Assumptions panel. It only reads
numbers that the engine has already computed; nothing here changes a result.
"""

import json

from haa import config
from haa.metrics import metrics_table, regime_series

# Short names for the crisis windows drawn on the cover
CRISIS_LABELS = {
    "GFC (partial): Aug 2008 - Mar 2009": "GFC 2008",
    "COVID: Feb - Apr 2020": "COVID 2020",
    "Inflation/rates: Jan - Dec 2022": "Rates 2022",
}

STATE_CODES = {"offensive": "o", "partial": "p", "defensive": "d"}


def spy_candles(result):
    """Monthly candles of SPY growth of 1 (total return), one per return month.

    Open is the wealth at the start of the holding period (the previous
    month-end), close the wealth at its end, high and low the extremes of the
    daily closes in between. The close of each candle equals the SPY line of
    the Backtest chart at that month-end.
    """
    daily = result.daily_wealth[config.BENCH_SPY]
    candles = []
    for month, period in result.periods.iterrows():
        window = daily.loc[period["start"]:period["end"]]
        candles.append([round(float(window.iloc[0]), 5), round(float(window.max()), 5),
                        round(float(window.min()), 5), round(float(window.iloc[-1]), 5)])
    return candles


def cover_data(result, daily_prices):
    """Everything the cover animation draws, as a JSON-ready dict.

    result: the baseline BacktestResult. daily_prices: the snapshot it ran on.
    """
    returns = result.returns
    wealth = (1 + returns[[config.HAA_NET, config.BENCH_6040, config.BENCH_SPY]]).cumprod()
    regime = regime_series(result)
    table = metrics_table(result, config.BENCH_6040)

    crises = []
    months = list(returns.index.strftime("%Y-%m"))
    for name, (start, end) in config.CRISES.items():
        inside = [i for i, month in enumerate(months) if start <= month <= end]
        if inside:
            crises.append({"label": CRISIS_LABELS.get(name, name), "a": inside[0], "b": inside[-1]})

    kpis = []
    for row, label, percent in (("CAGR", "CAGR", True), ("Sharpe ratio", "Sharpe ratio", False),
                                ("Max drawdown", "Max drawdown", True)):
        values = {}
        for key, column in (("haa", config.HAA_NET), ("b6040", config.BENCH_6040),
                            ("spy", config.BENCH_SPY)):
            value = float(table.loc[row, column])
            values[key] = round(value * 100, 2) if percent else round(value, 2)
        kpis.append({"label": label, "suffix": "%" if percent else "", **values})

    # Ticker tape: momentum and weights of the last signal in the snapshot
    last_signal = result.signal_dates[-1]
    momentum = result.momentum.loc[last_signal]
    weights = result.target_weights.loc[last_signal]
    tape = []
    for ticker in config.ALL_TICKERS:
        tape.append({"t": ticker, "m": round(float(momentum[ticker]) * 100, 2),
                     "w": round(float(weights.get(ticker, 0.0)) * 100)})

    return {
        "months": months,
        "spy": spy_candles(result),
        "haa": [round(float(v), 5) for v in wealth[config.HAA_NET]],
        "b6040": [round(float(v), 5) for v in wealth[config.BENCH_6040]],
        "state": [STATE_CODES[s] for s in regime["state"]],
        "fired": [i for i, fired in enumerate(regime["canary_fired"]) if fired],
        "crises": crises,
        "kpis": kpis,
        "tape": tape,
        "signal": f"{last_signal:%b %Y}",
        "period": f"{returns.index[0]:%b %Y} – {returns.index[-1]:%b %Y}",
        "n_months": len(returns),
        "n_closes": int(daily_prices.shape[0]),
        "n_days": int(len(result.daily_wealth) - 1),
        "n_tickers": int(daily_prices.shape[1]),
        "defensive_share": round(float((regime["state"] == "defensive").mean()) * 100, 1),
    }


def cover_json(result, daily_prices):
    """cover_data as a compact JSON string, safe to put inside a <script> tag."""
    text = json.dumps(cover_data(result, daily_prices), separators=(",", ":"))
    return text.replace("</", "<\\/")
