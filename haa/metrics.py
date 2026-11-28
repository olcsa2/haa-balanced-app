"""Performance measures and tables, with the definitions of notebook sections 8-13."""

import numpy as np
import pandas as pd

from haa import config
from haa.core import REBALANCE_MONTHS

# Rows shown as percentages (notebook section 8)
PCT_ROWS = ["Ann. avg return", "CAGR", "Ann. volatility", "Alpha (ann.)",
            "Tracking error (ann.)", "Max drawdown"]
RELATIVE_ROWS = ["Beta (monthly)", "Alpha (ann.)", "Tracking error (ann.)", "Information ratio"]
COST_ROWS = ["Ann. avg return", "CAGR", "Sharpe ratio", "Alpha (ann.)", "Information ratio"]
CRISIS_PORTFOLIOS = [config.HAA_NET, config.BENCH_6040, config.BENCH_SPY]
EMPTY = "–"


def max_drawdown(r):
    """Largest fall from a previous peak. The portfolio starts at 1, so a loss
    in the first month also counts."""
    value = 1.0
    peak = 1.0
    worst = 0.0
    for x in r:
        value = value * (1 + x)
        if value > peak:
            peak = value
        drawdown = value / peak - 1
        if drawdown < worst:
            worst = drawdown
    return worst


def calc_metrics(r, bench, rf):
    """Performance measures of monthly returns r against a benchmark and the risk-free rate.

    Sharpe, alpha, tracking error and information ratio are annualized from
    monthly data; beta is not annualized.
    """
    excess_r = r - rf
    excess_b = bench - rf
    active = r - bench

    beta = excess_r.cov(excess_b) / excess_b.var()
    alpha = (excess_r.mean() - beta * excess_b.mean()) * 12
    tracking_error = active.std()
    if tracking_error > 1e-12:
        info_ratio = active.mean() / tracking_error * np.sqrt(12)
    else:
        info_ratio = np.nan

    return pd.Series({
        "Ann. avg return":       r.mean() * 12,
        "CAGR":                  (1 + r).prod() ** (12 / len(r)) - 1,
        "Ann. volatility":       r.std() * np.sqrt(12),
        "Sharpe ratio":          excess_r.mean() / excess_r.std() * np.sqrt(12),
        "Beta (monthly)":        beta,
        "Alpha (ann.)":          alpha,
        "Tracking error (ann.)": tracking_error * np.sqrt(12),
        "Information ratio":     info_ratio,
        "Max drawdown":          max_drawdown(r),
    })


def period_slice(result):
    """Return (returns, traded, rf) limited to the display period params.start/end."""
    start, end = result.params.start, result.params.end
    returns = result.returns.loc[start:end]
    if returns.empty:
        raise ValueError(f"No backtest months between {start} and {end}")
    return returns, result.traded.loc[returns.index], result.rf.loc[returns.index]


def bench_series(returns, bench_name):
    """The benchmark column of the returns table."""
    if bench_name not in (config.BENCH_6040, config.BENCH_SPY):
        raise ValueError(f"Unknown benchmark {bench_name}")
    return returns[bench_name]


def metrics_table(result, bench_name):
    """Table 1 (bench_name = 60/40) or the full table behind Table 2 (bench_name = SPY).

    The benchmark compared with itself has no beta, alpha, tracking error or
    information ratio, so those cells are NaN.
    """
    returns, _, rf = period_slice(result)
    bench = bench_series(returns, bench_name)
    table = pd.DataFrame()
    for name in returns.columns:
        table[name] = calc_metrics(returns[name], bench, rf)
    for row in RELATIVE_ROWS:
        table.loc[row, bench_name] = np.nan
    return table


def cost_table(result, levels=config.COST_LEVELS_BPS):
    """HAA results for different cost levels against 60/40 (notebook section 11)."""
    returns, traded, rf = period_slice(result)
    gross = returns[config.HAA_GROSS]
    bench = returns[config.BENCH_6040]
    columns = {}
    for bps in levels:
        r = gross - traded * bps / 10000
        columns[f"{bps} bp"] = calc_metrics(r, bench, rf)[COST_ROWS]
    return pd.DataFrame(columns)


def crisis_table(result):
    """Total return and max drawdown in the stress periods (notebook section 12).

    Periods that are outside the selected display period are left out.
    """
    returns, _, _ = period_slice(result)
    rows = []
    for period_name in config.CRISES:
        first_month, last_month = config.CRISES[period_name]
        r = returns.loc[first_month:last_month, CRISIS_PORTFOLIOS]
        if r.empty:
            continue
        for name in CRISIS_PORTFOLIOS:
            rows.append({
                "Period": period_name,
                "Portfolio": name,
                "Months": len(r),
                "Total return": (1 + r[name]).prod() - 1,
                "Max drawdown": max_drawdown(r[name]),
            })
    if not rows:
        return pd.DataFrame(columns=["Months", "Total return", "Max drawdown"])
    return pd.DataFrame(rows).set_index(["Period", "Portfolio"])


def display_monthly_wealth(result):
    """Growth of 1 at month-ends over the display period (starts at 1)."""
    returns, _, _ = period_slice(result)
    names = [config.HAA_NET, config.BENCH_6040, config.BENCH_SPY]
    wealth = (1 + returns[names]).cumprod()
    # the month-end before the first display month is the starting point
    position = result.returns.index.get_loc(returns.index[0])
    if position == 0:
        start_label = result.signal_dates[0]
    else:
        start_label = result.returns.index[position - 1]
    wealth.loc[start_label] = 1.0
    return wealth.sort_index()


def display_daily_wealth(result):
    """Daily wealth over the display period, rebased to 1 at its start."""
    returns, _, _ = period_slice(result)
    position = result.periods.index.get_loc(returns.index[0])
    if position == 0:
        start_date = result.start_point
    else:
        start_date = result.periods["end"].iloc[position - 1]
    end_date = result.periods.loc[returns.index[-1], "end"]
    wealth = result.daily_wealth.loc[start_date:end_date]
    return wealth / wealth.iloc[0]


def daily_drawdown_table(result):
    """Max drawdown from month-end data vs daily data (notebook section 13)."""
    returns, _, _ = period_slice(result)
    wealth = display_daily_wealth(result)

    daily_dd = wealth / wealth.cummax() - 1
    rows = []
    for name in wealth.columns:
        monthly_value = max_drawdown(returns[name])
        daily_value = daily_dd[name].min()
        rows.append({
            "Portfolio": name,
            "Monthly data (Table 1)": monthly_value,
            "Daily data": daily_value,
            "Date of daily trough": daily_dd[name].idxmin().date(),
            "Understatement (pp)": (monthly_value - daily_value) * 100,
        })
    return pd.DataFrame(rows).set_index("Portfolio")


def turnover_stats(result):
    """Average annual one-way turnover and average annual cost drag (notebook section 6)."""
    _, traded, _ = period_slice(result)
    return {
        "avg_annual_one_way_turnover": (traded / 2).mean() * 12,
        "avg_annual_cost_drag": (traded * result.params.tc_bps / 10000).mean() * 12,
    }


def defensive_slots(mom_row, params):
    """How many of the TOP_N slots the allocation rule sends to BIL/IEF at one month-end.

    Same rule as core.haa_weights: all slots when the canary is triggered,
    otherwise the top-N offensive assets with non-positive momentum.
    """
    if params.use_canary and mom_row[params.canary] <= 0:
        return params.top_n
    ranked = sorted(config.OFFENSIVE, key=lambda t: mom_row[t], reverse=True)
    count = 0
    for asset in ranked[:params.top_n]:
        if mom_row[asset] <= 0:
            count += 1
    return count


def regime_series(result):
    """Strategy state in each return month: offensive, partly defensive or defensive.

    The state is that of the signal the holdings were last traded on (with
    quarterly or semi-annual rebalancing the holdings keep the state of the
    last rebalance). Columns: state, defensive_share, canary_fired (first
    month of a canary defence), decided_at, tip_momentum.
    """
    params = result.params
    decisions = result.signal_dates[:-1]
    months = result.periods.index
    rows = []
    trade_date = None
    previous_state = None
    for month in months:
        decision = decisions[result.signal_dates.get_loc(month) - 1]
        if trade_date is None or decision.month in REBALANCE_MONTHS[params.rebalance]:
            trade_date = decision
        mom_row = result.momentum.loc[trade_date]
        slots = defensive_slots(mom_row, params)
        canary_on = params.use_canary and mom_row[params.canary] <= 0
        if canary_on:
            state = "defensive"
        elif slots > 0:
            state = "partial"
        else:
            state = "offensive"
        rows.append({
            "state": state,
            "defensive_share": slots / params.top_n,
            "canary_fired": canary_on and previous_state != "defensive",
            "decided_at": trade_date,
            "tip_momentum": mom_row[params.canary],
        })
        previous_state = state
    return pd.DataFrame(rows, index=months)


def scenario_summary(result, name=config.HAA_NET):
    """Key numbers of one series over the display period, as a dict of floats.

    Used for scenario comparisons on the Robustness page and by the AI analyst.
    """
    table = metrics_table(result, config.BENCH_6040)
    daily = daily_drawdown_table(result)
    stats = turnover_stats(result)
    returns, _, _ = period_slice(result)
    summary = {
        "first_month": returns.index[0].strftime("%Y-%m"),
        "last_month": returns.index[-1].strftime("%Y-%m"),
        "CAGR": table.loc["CAGR", name],
        "Ann. volatility": table.loc["Ann. volatility", name],
        "Sharpe ratio": table.loc["Sharpe ratio", name],
        "Max drawdown (monthly)": table.loc["Max drawdown", name],
        "Max drawdown (daily)": daily.loc[name, "Daily data"] if name in daily.index else np.nan,
        "Information ratio vs 60/40": table.loc["Information ratio", name],
    }
    if name in (config.HAA_NET, config.HAA_GROSS):
        summary["Annual one-way turnover"] = stats["avg_annual_one_way_turnover"]
        summary["Annual cost drag"] = stats["avg_annual_cost_drag"]
    return summary


def fmt(table, pct_rows=PCT_ROWS):
    """Numbers as text like the notebook: percentages or 2 decimals, "–" for empty cells."""
    out = table.astype(object)
    for row in table.index:
        for col in table.columns:
            value = table.loc[row, col]
            if pd.isna(value):
                text = EMPTY
            elif row in pct_rows:
                text = f"{value:.2%}"
            else:
                text = f"{value:.2f}"
            out.loc[row, col] = text
    return out
