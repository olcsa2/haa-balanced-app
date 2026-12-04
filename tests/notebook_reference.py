"""Notebook sections 3-13 copied as closely as possible into one function.

Used only by the tests, to check that haa.core gives the same numbers as the
notebook code on the same prices. Do not "improve" this file: it should stay
a copy of GroupDD_HAA-Balanced_Notebook.ipynb.
"""

import pandas as pd

TOP_N = 4
LOOKBACKS = [1, 3, 6, 12]
TC_BPS = 10
OFFENSIVE = ["SPY", "IWM", "VEA", "VWO", "VNQ", "DBC", "IEF", "TLT"]
DEFENSIVE = ["BIL", "IEF"]
CANARY = "TIP"
BENCHMARKS = ["SPY", "AGG"]
RF_TICKER = "BIL"
ALL_TICKERS = sorted(set(OFFENSIVE + DEFENSIVE + [CANARY] + BENCHMARKS))


def run_notebook(daily_prices):
    """Return a dict with the notebook's main objects for these daily prices."""
    daily_prices = daily_prices[ALL_TICKERS]

    # section 3
    monthly_all = daily_prices.resample("ME").last()
    monthly_prices = monthly_all.dropna()
    monthly_ret = monthly_prices.pct_change()

    # section 4
    mom = pd.DataFrame(0.0, index=monthly_prices.index, columns=monthly_prices.columns)
    for k in LOOKBACKS:
        mom = mom + monthly_prices.pct_change(k)
    mom = mom / len(LOOKBACKS)
    signal_dates = mom.dropna().index

    # section 5
    def haa_weights(m):
        w = pd.Series(0.0, index=ALL_TICKERS)
        best_defensive = m[DEFENSIVE].idxmax()
        if m[CANARY] <= 0:
            w[best_defensive] = 1.0
        else:
            top_assets = m[OFFENSIVE].nlargest(TOP_N)
            for asset in top_assets.index:
                if top_assets[asset] > 0:
                    w[asset] = w[asset] + 1.0 / TOP_N
                else:
                    w[best_defensive] = w[best_defensive] + 1.0 / TOP_N
        return w

    weight_rows = []
    for date in signal_dates:
        weight_rows.append(haa_weights(mom.loc[date]))
    target_weights = pd.DataFrame(weight_rows, index=signal_dates)

    # section 6
    executed_weights = target_weights.shift(1).dropna()
    idx = executed_weights.index
    gross_ret = (executed_weights * monthly_ret.loc[idx]).sum(axis=1)
    traded = executed_weights.diff().abs().sum(axis=1)
    traded.iloc[0] = executed_weights.iloc[0].abs().sum()
    net_ret = gross_ret - traded * TC_BPS / 10000

    # section 7
    bench_spy = monthly_ret.loc[idx, "SPY"]
    bench_6040 = 0.60 * monthly_ret.loc[idx, "SPY"] + 0.40 * monthly_ret.loc[idx, "AGG"]
    rf = monthly_ret.loc[idx, RF_TICKER]
    returns = pd.DataFrame({
        "HAA (gross)": gross_ret,
        "HAA (net)": net_ret,
        "60/40 SPY/AGG": bench_6040,
        "SPY": bench_spy,
    })

    # section 13
    start_point = target_weights.index[0]
    prev_close = monthly_prices.shift(1)
    value_haa, value_6040, value_spy = 1.0, 1.0, 1.0
    pieces = [pd.DataFrame({"HAA (net)": [1.0], "60/40 SPY/AGG": [1.0], "SPY": [1.0]},
                           index=[start_point])]
    for m in idx:
        days = daily_prices.loc[m.strftime("%Y-%m")]
        growth = days / prev_close.loc[m]
        w = executed_weights.loc[m]
        cost = traded.loc[m] * TC_BPS / 10000
        month = pd.DataFrame(index=days.index)
        month["HAA (net)"] = value_haa * ((growth * w).sum(axis=1) - cost)
        month["60/40 SPY/AGG"] = value_6040 * (0.60 * growth["SPY"] + 0.40 * growth["AGG"])
        month["SPY"] = value_spy * growth["SPY"]
        value_haa = month["HAA (net)"].iloc[-1]
        value_6040 = month["60/40 SPY/AGG"].iloc[-1]
        value_spy = month["SPY"].iloc[-1]
        pieces.append(month)
    daily_wealth = pd.concat(pieces)

    return {
        "target_weights": target_weights,
        "executed_weights": executed_weights,
        "traded": traded,
        "returns": returns,
        "rf": rf,
        "daily_wealth": daily_wealth,
    }
