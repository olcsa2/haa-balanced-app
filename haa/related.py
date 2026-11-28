"""Two related strategies for the home page story (app only, not part of the prospectus).

GEM (Antonacci's Global Equities Momentum, as specified in DESIGN.md):
    at each month-end compare the 12-month returns of SPY and VEA; hold the
    winner if its 12-month return beats BIL's, otherwise hold AGG.
Faber GTAA-5: SPY, VEA, IEF, VNQ, DBC at 20% each; each is held only while
    its month-end price is above its 10-month moving average, otherwise its
    20% goes to BIL.

VEA stands in for EFA (foreign developed equities) in both. Both use exactly
the timing of the HAA backtest: weights decided at month-end t earn the
returns of month t+1, the same cost per dollar traded (target-to-target
turnover, first month bought from cash) and the same months as HAA.
"""

import pandas as pd

from haa import config

GEM_EQUITIES = ["SPY", "VEA"]
GEM_BONDS = "AGG"
GTAA_ASSETS = ["SPY", "VEA", "IEF", "VNQ", "DBC"]
CASH = "BIL"


def gem_weights(monthly_prices, lookback=12):
    """GEM target weights at every month-end with enough history (one asset at 100%)."""
    returns_12m = monthly_prices.pct_change(lookback)
    rows = []
    dates = []
    for date in returns_12m.index:
        r = returns_12m.loc[date]
        if r[GEM_EQUITIES + [CASH]].isna().any():
            continue
        w = pd.Series(0.0, index=monthly_prices.columns)
        # relative momentum: the stronger of US and foreign equities
        winner = max(GEM_EQUITIES, key=lambda t: r[t])
        # absolute momentum: the winner must beat T-bills, otherwise bonds
        if r[winner] > r[CASH]:
            w[winner] = 1.0
        else:
            w[GEM_BONDS] = 1.0
        rows.append(w)
        dates.append(date)
    return pd.DataFrame(rows, index=dates)


def gtaa5_weights(monthly_prices, window=10):
    """Faber GTAA-5 target weights: 20% per asset above its 10-month average, else BIL."""
    average = monthly_prices.rolling(window).mean()
    rows = []
    dates = []
    for date in monthly_prices.index:
        if average.loc[date, GTAA_ASSETS].isna().any():
            continue
        w = pd.Series(0.0, index=monthly_prices.columns)
        for asset in GTAA_ASSETS:
            if monthly_prices.loc[date, asset] > average.loc[date, asset]:
                w[asset] = w[asset] + 1.0 / len(GTAA_ASSETS)
            else:
                w[CASH] = w[CASH] + 1.0 / len(GTAA_ASSETS)
        rows.append(w)
        dates.append(date)
    return pd.DataFrame(rows, index=dates)


def backtest_weights(target_weights, monthly_prices, months, tc_bps):
    """Net monthly returns and turnover of a target-weight strategy over `months`.

    Same conventions as the HAA notebook: the target of month-end t is held
    in month t+1 (shift(1)); turnover is the change between consecutive
    targets, the first month counts as a purchase from cash; net return =
    gross return - turnover x tc_bps / 10,000.
    """
    monthly_ret = monthly_prices.pct_change()
    executed = target_weights.shift(1).loc[months]
    if executed.isna().any().any():
        raise ValueError("Not enough history for the first backtest month")
    gross = (executed * monthly_ret.loc[months]).sum(axis=1)
    traded = executed.diff().abs().sum(axis=1)
    traded.iloc[0] = executed.iloc[0].abs().sum()
    net = gross - traded * tc_bps / 10000
    return net, traded


def race(result):
    """Monthly net returns of HAA (net), GEM, GTAA-5, 60/40 and SPY over the HAA months.

    Returns (returns DataFrame, annual one-way turnover per strategy). Only
    valid for execution at the signal close (monthly data), as in the notebook.
    """
    if result.params.execution != "close":
        raise ValueError("The race uses month-end execution (the notebook timing)")
    months = result.returns.index
    prices = result.monthly_prices
    tc = result.params.tc_bps

    gem_net, gem_traded = backtest_weights(gem_weights(prices), prices, months, tc)
    gtaa_net, gtaa_traded = backtest_weights(gtaa5_weights(prices), prices, months, tc)
    returns = pd.DataFrame({
        config.HAA_NET: result.net_ret,
        "GEM": gem_net,
        "GTAA-5": gtaa_net,
        config.BENCH_6040: result.bench_6040,
        config.BENCH_SPY: result.bench_spy,
    })
    turnover = {
        config.HAA_NET: (result.traded / 2).mean() * 12,
        "GEM": (gem_traded / 2).mean() * 12,
        "GTAA-5": (gtaa_traded / 2).mean() * 12,
    }
    return returns, turnover
