"""HAA-Balanced engine: momentum, allocation rule, backtest and daily valuation.

The logic follows notebook sections 4-7 and 13. With the baseline Params the
results are the notebook's results. The options (rebalance frequency,
execution day, turnover model, canary off) all collapse to the notebook when
they are set to their baseline values.
"""

from dataclasses import dataclass, field

import pandas as pd

from haa import config
from haa.data import drop_incomplete_last_month, to_monthly

REBALANCE_MONTHS = {
    "M": list(range(1, 13)),   # every month-end
    "Q": [3, 6, 9, 12],        # quarter-ends
    "S": [6, 12],              # half-year ends
}


@dataclass(frozen=True)
class Params:
    """Strategy parameters. The defaults are the prospectus baseline."""

    top_n: int = config.TOP_N
    lookbacks: tuple = config.LOOKBACKS
    tc_bps: float = config.TC_BPS
    use_canary: bool = True
    canary: str = config.CANARY
    rebalance: str = "M"            # "M" monthly, "Q" quarterly, "S" semi-annual
    execution: str = "close"        # "close" = signal close, "next_day" = next trading day close
    turnover_model: str = "target"  # "target" (notebook) or "drift" (drift-adjusted)
    start: str | None = None        # optional sub-period for display, e.g. "2015-01"
    end: str | None = None

    def is_baseline(self):
        """True when every parameter equals the prospectus baseline."""
        return self == Params()

    def validate(self):
        """Raise ValueError if a parameter is outside its allowed values."""
        if not 1 <= self.top_n <= len(config.OFFENSIVE):
            raise ValueError(f"top_n must be between 1 and {len(config.OFFENSIVE)}")
        if len(self.lookbacks) == 0 or min(self.lookbacks) < 1:
            raise ValueError("lookbacks must be a non-empty list of positive month counts")
        if self.tc_bps < 0:
            raise ValueError("tc_bps cannot be negative")
        if self.rebalance not in REBALANCE_MONTHS:
            raise ValueError(f"rebalance must be one of {list(REBALANCE_MONTHS)}")
        if self.execution not in ("close", "next_day"):
            raise ValueError("execution must be 'close' or 'next_day'")
        if self.turnover_model not in ("target", "drift"):
            raise ValueError("turnover_model must be 'target' or 'drift'")


@dataclass
class BacktestResult:
    """Everything the tables and charts need from one backtest run.

    Monthly series are indexed by the month-end of the return month. With
    execution="next_day" the holding period of a month runs from the first
    trading day of that month to the first trading day of the next one; the
    actual dates are in `periods`.
    """

    params: Params
    gross_ret: pd.Series
    net_ret: pd.Series
    executed_weights: pd.DataFrame   # weights held at the start of each return month
    target_weights: pd.DataFrame     # weights decided at each signal date
    traded: pd.Series                # turnover (sum of |weight changes|) per month
    bench_6040: pd.Series
    bench_spy: pd.Series
    rf: pd.Series
    daily_wealth: pd.DataFrame       # HAA (net), 60/40 and SPY, all start at 1
    signal_dates: pd.DatetimeIndex
    momentum: pd.DataFrame
    monthly_prices: pd.DataFrame
    periods: pd.DataFrame            # start and end date of each holding period
    start_point: pd.Timestamp        # date where all wealth series equal 1
    dropped_months: list = field(default_factory=list)
    notes: list = field(default_factory=list)

    @property
    def returns(self):
        """Monthly returns of the four series used in the notebook tables."""
        return pd.DataFrame({
            config.HAA_GROSS: self.gross_ret,
            config.HAA_NET: self.net_ret,
            config.BENCH_6040: self.bench_6040,
            config.BENCH_SPY: self.bench_spy,
        })

    @property
    def canary_defensive(self):
        """True for each traded signal date where the canary is in defence mode."""
        decisions = self.signal_dates[:-1]
        return self.momentum.loc[decisions, self.params.canary] <= 0


def momentum(monthly_prices, lookbacks):
    """Momentum score = average of the returns over the lookback windows (months).

    Notebook section 4. With lookbacks (1, 3, 6, 12) this is
    (r1 + r3 + r6 + r12) / 4. Rows without enough history are NaN.
    """
    mom = pd.DataFrame(0.0, index=monthly_prices.index, columns=monthly_prices.columns)
    for k in lookbacks:
        mom = mom + monthly_prices.pct_change(k)
    mom = mom / len(lookbacks)
    return mom


def haa_weights(mom_row, params):
    """Target weights for the next month from one month-end of momentum scores.

    Notebook section 5:
    1. Canary (TIP) momentum not positive -> 100% in the better of BIL and IEF.
    2. Otherwise the top N offensive assets get 1/N each.
    3. Any of those with non-positive momentum gives its 1/N to the better of BIL and IEF.
    With use_canary=False step 1 is skipped.
    """
    # Plain Python dicts (fast); ties are broken like the notebook's idxmax and
    # nlargest: the ticker that comes first in the list wins.
    m = mom_row.to_dict()
    w = dict.fromkeys(config.ALL_TICKERS, 0.0)
    best_defensive = max(config.DEFENSIVE, key=lambda t: m[t])

    if params.use_canary and m[params.canary] <= 0:
        # canary warning: everything goes to the best defensive ETF
        w[best_defensive] = 1.0
    else:
        # offensive mode: top N assets, 1/N each (sorted is stable, so ties keep list order)
        ranked = sorted(config.OFFENSIVE, key=lambda t: m[t], reverse=True)
        for asset in ranked[:params.top_n]:
            if m[asset] > 0:
                w[asset] = w[asset] + 1.0 / params.top_n
            else:
                w[best_defensive] = w[best_defensive] + 1.0 / params.top_n
    return pd.Series(w)


def is_rebalance_date(date, rebalance):
    """True if the month-end `date` is a rebalance date for this frequency."""
    return date.month in REBALANCE_MONTHS[rebalance]


def next_trading_day(daily_index, date):
    """First trading day strictly after `date`, or None if the data ends before it."""
    later = daily_index[daily_index > date]
    if len(later) == 0:
        return None
    return later[0]


def _holding_periods(daily_prices, monthly_prices, decisions, months, execution, notes):
    """Start/end dates and start/end prices of each holding period.

    "close": the trade happens at the month-end close of the decision date,
    so the period of month m runs from the previous month-end close to the
    month-end close of m (the notebook).
    "next_day": the trade happens at the close of the first trading day after
    the decision date, so the period runs from that close to the close of the
    first trading day after month m.
    """
    rows = []
    for p, m in zip(decisions, months):
        if execution == "close":
            days_of_m = daily_prices.loc[m.strftime("%Y-%m")]
            rows.append({
                "month": m,
                "start": p,                      # month-end label of the decision date
                "end": days_of_m.index[-1],      # last trading day of month m
                "start_price": monthly_prices.loc[p],
                "end_price": monthly_prices.loc[m],
            })
        else:
            start = next_trading_day(daily_prices.index, p)
            end = next_trading_day(daily_prices.index, m)
            if end is None:
                notes.append(
                    f"Next-day execution: month {m:%b %Y} dropped because the data ends on "
                    f"{daily_prices.index[-1].date()}, before the next trading day after "
                    f"{m.date()}.")
                continue
            rows.append({
                "month": m,
                "start": start,
                "end": end,
                "start_price": daily_prices.loc[start],
                "end_price": daily_prices.loc[end],
            })
    return rows


def run_backtest(daily_prices, params=Params()):
    """Run HAA-Balanced on daily adjusted closes and return a BacktestResult.

    Weights decided at month-end t earn the returns of the next holding period
    (the notebook's shift(1)), so each decision only uses prices known at t.
    Net return = gross return - turnover x tc_bps / 10,000.
    """
    params.validate()
    notes = []

    daily_prices, cut_note = drop_incomplete_last_month(daily_prices)
    if cut_note:
        notes.append(cut_note)

    monthly_prices, dropped_months = to_monthly(daily_prices)
    mom = momentum(monthly_prices, params.lookbacks)
    signal_dates = mom.dropna().index

    weight_rows = []
    for date in signal_dates:
        weight_rows.append(haa_weights(mom.loc[date], params))
    target_weights = pd.DataFrame(weight_rows, index=signal_dates)

    # Decision at signal date k is held in the month of signal date k+1.
    # The last signal is never traded: it would be held after the data ends.
    decisions = signal_dates[:-1]
    months = signal_dates[1:]
    periods = _holding_periods(daily_prices, monthly_prices, decisions, months,
                               params.execution, notes)

    gross_list, traded_list, executed_rows = [], [], []
    spy_list, b6040_list, rf_list = [], [], []
    last_target = None     # target weights at the last rebalance
    drifted = None         # weights at the end of the previous period, before trading

    for k, period in enumerate(periods):
        m = period["month"]
        decision = decisions[k]
        asset_ret = period["end_price"] / period["start_price"] - 1
        target = target_weights.loc[decision]

        # Trade back to target at rebalance dates; the first month buys from cash
        if k == 0 or is_rebalance_date(decision, params.rebalance):
            w_start = target
            if k == 0:
                turnover = target.abs().sum()
            elif params.turnover_model == "target":
                # notebook: change between consecutive target weights
                turnover = (target - last_target).abs().sum()
            else:
                # drift-adjusted: change from the weights actually held before the trade
                turnover = (target - drifted).abs().sum()
            last_target = target
        else:
            # no trade: the holdings keep drifting with prices
            w_start = drifted
            turnover = 0.0

        gross = (w_start * asset_ret).sum()
        drifted = w_start * (1 + asset_ret) / (1 + gross)

        gross_list.append(gross)
        traded_list.append(turnover)
        executed_rows.append(w_start)
        spy_list.append(asset_ret["SPY"])
        b6040_list.append(0.60 * asset_ret["SPY"] + 0.40 * asset_ret["AGG"])
        rf_list.append(asset_ret[config.RF_TICKER])

    idx = pd.DatetimeIndex([p["month"] for p in periods])
    gross_ret = pd.Series(gross_list, index=idx)
    traded = pd.Series(traded_list, index=idx)
    net_ret = gross_ret - traded * params.tc_bps / 10000
    executed_weights = pd.DataFrame(executed_rows, index=idx)

    period_table = pd.DataFrame({
        "start": [p["start"] for p in periods],
        "end": [p["end"] for p in periods],
    }, index=idx)

    result = BacktestResult(
        params=params,
        gross_ret=gross_ret,
        net_ret=net_ret,
        executed_weights=executed_weights,
        target_weights=target_weights,
        traded=traded,
        bench_6040=pd.Series(b6040_list, index=idx),
        bench_spy=pd.Series(spy_list, index=idx),
        rf=pd.Series(rf_list, index=idx),
        daily_wealth=pd.DataFrame(),
        signal_dates=signal_dates,
        momentum=mom,
        monthly_prices=monthly_prices,
        periods=period_table,
        start_point=periods[0]["start"],
        dropped_months=dropped_months,
        notes=notes,
    )
    result.daily_wealth = daily_valuation(daily_prices, result, periods)
    return result


def daily_valuation(daily_prices, result, periods):
    """Daily wealth of HAA (net), 60/40 and SPY (notebook section 13).

    Each period starts from the executed weights and the weights drift with
    daily prices until the period ends. The period's cost is deducted at the
    trade. 60/40 is reset to 60/40 at the start of each period; SPY is held.
    At each period end the daily wealth equals the monthly wealth.
    """
    first_day = daily_prices.loc[:result.start_point].index[-1]
    window = daily_prices.loc[first_day:periods[-1]["end"]]
    n_missing = int(window.isna().sum().sum())
    if n_missing > 0:
        raise ValueError(f"{n_missing} missing daily prices inside the backtest window "
                         f"({window.index[0].date()} -> {window.index[-1].date()})")

    # Plain numpy arrays: same arithmetic as the notebook, much faster than
    # selecting each month with pandas date strings.
    dates = daily_prices.index
    prices = daily_prices.to_numpy()
    tickers = list(daily_prices.columns)
    spy = tickers.index("SPY")
    agg = tickers.index("AGG")

    value_haa, value_6040, value_spy = 1.0, 1.0, 1.0
    pieces = [pd.DataFrame({config.HAA_NET: [1.0], config.BENCH_6040: [1.0],
                            config.BENCH_SPY: [1.0]}, index=[result.start_point])]

    for period in periods:
        m = period["month"]
        # trading days after the trade, up to and including the end of the period
        # ("close": exactly the trading days of month m)
        first = dates.searchsorted(period["start"], side="right")
        last = dates.searchsorted(period["end"], side="right")
        start_price = period["start_price"].reindex(tickers).to_numpy()
        growth = prices[first:last] / start_price          # price growth since the trade
        w = result.executed_weights.loc[m].reindex(tickers).to_numpy()
        cost = result.traded.loc[m] * result.params.tc_bps / 10000

        haa = value_haa * ((growth * w).sum(axis=1) - cost)
        b6040 = value_6040 * (0.60 * growth[:, spy] + 0.40 * growth[:, agg])
        spy_value = value_spy * growth[:, spy]
        pieces.append(pd.DataFrame({config.HAA_NET: haa, config.BENCH_6040: b6040,
                                    config.BENCH_SPY: spy_value}, index=dates[first:last]))

        value_haa, value_6040, value_spy = haa[-1], b6040[-1], spy_value[-1]

    return pd.concat(pieces)


def current_signals(daily_prices, params=Params()):
    """Official and provisional signal from the latest prices.

    Official: the weights decided at the latest completed month-end (the
    last signal of the backtest, which is held during the current month).
    Provisional: the same rule applied as if the month ended at the last
    available close, using that close in place of the month-end price.
    """
    complete, _ = drop_incomplete_last_month(daily_prices)
    monthly_complete, _ = to_monthly(complete)
    mom_official = momentum(monthly_complete, params.lookbacks).dropna()
    official_date = mom_official.index[-1]

    monthly_live, _ = to_monthly(daily_prices)    # last row = last available close
    mom_live = momentum(monthly_live, params.lookbacks).dropna()
    provisional_date = daily_prices.dropna().index[-1]

    return {
        "official_date": official_date,
        "official_weights": haa_weights(mom_official.iloc[-1], params),
        "official_momentum": mom_official.iloc[-1],
        "provisional_date": provisional_date,
        "provisional_weights": haa_weights(mom_live.iloc[-1], params),
        "provisional_momentum": mom_live.iloc[-1],
        "last_prices": daily_prices.dropna().iloc[-1],
    }


def order_list(current_shares, target_weights, prices, portfolio_value, tc_bps):
    """Whole-share orders that move current holdings to the target weights.

    current_shares: Series ticker -> shares held now.
    target_weights: Series ticker -> target weight (sums to 1).
    prices: Series ticker -> last price, in the same currency as portfolio_value.
    portfolio_value: total value to invest (current holdings plus cash).
    Target shares are rounded down, so the portfolio never needs more cash
    than it has; what is left over stays in cash. Returns (orders, leftover_cash).
    """
    tickers = sorted(set(current_shares.index[current_shares != 0]) |
                     set(target_weights.index[target_weights > 0]))
    rows = []
    for ticker in tickers:
        price = float(prices[ticker])
        current = float(current_shares.get(ticker, 0.0))
        weight = float(target_weights.get(ticker, 0.0))
        target = int(weight * portfolio_value // price)
        trade = target - current
        if trade > 0:
            action = "Buy"
        elif trade < 0:
            action = "Sell"
        else:
            action = "Hold"
        rows.append({
            "Ticker": ticker,
            "Price": price,
            "Target weight": weight,
            "Current shares": current,
            "Target shares": target,
            "Order": action,
            "Shares to trade": abs(trade),
            "Trade value": abs(trade) * price,
            "Estimated cost": abs(trade) * price * tc_bps / 10000,
        })
    orders = pd.DataFrame(rows)
    invested = (orders["Target shares"] * orders["Price"]).sum()
    leftover_cash = portfolio_value - invested - orders["Estimated cost"].sum()
    return orders, leftover_cash


def monthly_wealth(result, names=(config.HAA_NET, config.BENCH_6040, config.BENCH_SPY)):
    """Growth of 1 at each month-end, starting at 1 at the first decision date.

    Notebook section 9. The index is the month-end label of each return month.
    """
    cum = pd.DataFrame()
    first_label = result.signal_dates[0]
    for name in names:
        wealth = (1 + result.returns[name]).cumprod()
        wealth.loc[first_label] = 1.0         # every series starts at 1
        cum[name] = wealth.sort_index()
    return cum
