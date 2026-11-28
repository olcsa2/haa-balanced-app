"""Unit tests of the engine on synthetic prices, plus engine vs notebook code."""

import numpy as np
import pandas as pd
import pytest

from conftest import make_prices
from haa import config
from haa.core import Params, haa_weights, monthly_wealth, run_backtest
from haa.data import drop_incomplete_last_month
from notebook_reference import run_notebook

OPTION_SETS = [
    Params(),
    Params(rebalance="Q"),
    Params(rebalance="S"),
    Params(execution="next_day"),
    Params(turnover_model="drift"),
    Params(use_canary=False),
    Params(top_n=2, lookbacks=(12,), tc_bps=25),
    Params(rebalance="Q", execution="next_day", turnover_model="drift"),
]


def mom_row(values):
    """Momentum row for all tickers, 0.1 unless given."""
    row = pd.Series(0.1, index=config.ALL_TICKERS)
    for ticker, value in values.items():
        row[ticker] = value
    return row


# ---------- allocation rule ----------

def test_canary_negative_goes_fully_defensive():
    row = mom_row({"TIP": -0.01, "IEF": 0.03, "BIL": 0.001})
    w = haa_weights(row, Params())
    assert w["IEF"] == 1.0
    assert w.sum() == pytest.approx(1.0)


def test_canary_zero_counts_as_defensive():
    row = mom_row({"TIP": 0.0, "BIL": 0.002, "IEF": -0.01})
    w = haa_weights(row, Params())
    assert w["BIL"] == 1.0


def test_offensive_top4_and_negative_replaced_by_defensive():
    row = mom_row({"TIP": 0.02, "SPY": 0.05, "IWM": 0.04, "VEA": 0.03, "VWO": -0.01,
                   "VNQ": -0.02, "DBC": -0.03, "IEF": -0.04, "TLT": -0.05, "BIL": 0.001})
    w = haa_weights(row, Params())
    assert w["SPY"] == w["IWM"] == w["VEA"] == 0.25
    assert w["BIL"] == 0.25                 # VWO is in the top 4 with negative momentum
    assert w["TIP"] == 0 and w["AGG"] == 0  # canary and benchmark-only ETFs are never held
    assert w.sum() == pytest.approx(1.0)


def test_canary_off_ignores_tip():
    row = mom_row({"TIP": -0.05})
    w = haa_weights(row, Params(use_canary=False))
    assert w["TIP"] == 0
    assert (w > 0).sum() == 4


@pytest.mark.parametrize("params", OPTION_SETS)
def test_weights_sum_to_one(synthetic_prices, params):
    res = run_backtest(synthetic_prices, params)
    assert np.allclose(res.target_weights.sum(axis=1), 1.0)
    assert np.allclose(res.executed_weights.sum(axis=1), 1.0)
    assert (res.executed_weights >= -1e-12).all().all()


# ---------- timing ----------

def test_no_look_ahead(synthetic_prices):
    base = run_backtest(synthetic_prices)
    cutoff = base.signal_dates[10]
    changed = synthetic_prices.copy()
    later = changed.index > cutoff
    rng = np.random.default_rng(1)
    changed.loc[later] = changed.loc[later] * rng.uniform(0.5, 1.5, changed.loc[later].shape)
    other = run_backtest(changed)
    pd.testing.assert_frame_equal(base.target_weights.loc[:cutoff],
                                  other.target_weights.loc[:cutoff])
    # weights held in the month after the cutoff were decided at the cutoff
    next_month = base.signal_dates[11]
    pd.testing.assert_frame_equal(base.executed_weights.loc[:next_month],
                                  other.executed_weights.loc[:next_month])


def test_weights_decided_at_t_held_in_t_plus_1(synthetic_prices):
    res = run_backtest(synthetic_prices)
    for k in range(1, 6):
        decided = res.target_weights.iloc[k - 1]
        held = res.executed_weights.loc[res.signal_dates[k]]
        pd.testing.assert_series_equal(decided, held, check_names=False)


def test_first_month_buys_from_cash(synthetic_prices):
    res = run_backtest(synthetic_prices)
    assert res.traded.iloc[0] == pytest.approx(1.0)


# ---------- options ----------

def test_quarterly_with_zero_returns_equals_monthly():
    flat = make_prices() * 0 + 100.0
    monthly = run_backtest(flat, Params(rebalance="M"))
    quarterly = run_backtest(flat, Params(rebalance="Q"))
    pd.testing.assert_frame_equal(monthly.returns, quarterly.returns)
    pd.testing.assert_series_equal(monthly.traded, quarterly.traded)


def test_quarterly_trades_only_at_quarter_ends(synthetic_prices):
    res = run_backtest(synthetic_prices, Params(rebalance="Q"))
    decisions = res.signal_dates[:-1]
    for k in range(1, len(res.traded)):
        if decisions[k].month not in (3, 6, 9, 12):
            assert res.traded.iloc[k] == 0.0


def test_quarterly_holdings_drift_between_rebalances(synthetic_prices):
    res = run_backtest(synthetic_prices, Params(rebalance="Q"))
    decisions = res.signal_dates[:-1]
    months = res.executed_weights.index
    for k in range(1, len(months)):
        if decisions[k].month in (3, 6, 9, 12):
            continue
        prev = res.executed_weights.iloc[k - 1]
        asset_ret = res.monthly_prices.loc[months[k - 1]] / res.monthly_prices.loc[decisions[k - 1]] - 1
        expected = prev * (1 + asset_ret) / (1 + (prev * asset_ret).sum())
        pd.testing.assert_series_equal(res.executed_weights.iloc[k], expected,
                                       check_names=False, atol=1e-12)


def test_drift_turnover_definition(synthetic_prices):
    res = run_backtest(synthetic_prices, Params(turnover_model="drift"))
    months = res.executed_weights.index
    decisions = res.signal_dates[:-1]
    for k in range(1, 6):
        prev = res.executed_weights.iloc[k - 1]
        asset_ret = res.monthly_prices.loc[months[k - 1]] / res.monthly_prices.loc[decisions[k - 1]] - 1
        before_trade = prev * (1 + asset_ret) / (1 + (prev * asset_ret).sum())
        expected = (res.target_weights.loc[decisions[k]] - before_trade).abs().sum()
        assert res.traded.iloc[k] == pytest.approx(expected)


def test_next_day_periods_chain(synthetic_prices):
    res = run_backtest(synthetic_prices, Params(execution="next_day"))
    starts = res.periods["start"].iloc[1:].values
    ends = res.periods["end"].iloc[:-1].values
    assert (starts == ends).all()
    for start in res.periods["start"]:
        assert start.day <= 7      # first trading day of a month


def test_next_day_drops_last_month_when_data_ends_at_month_end(synthetic_prices):
    res = run_backtest(synthetic_prices, Params(execution="next_day"))
    assert res.returns.index[-1] == run_backtest(synthetic_prices).returns.index[-2]
    assert any("Next-day execution" in note for note in res.notes)


@pytest.mark.parametrize("params", OPTION_SETS)
def test_daily_wealth_equals_monthly_wealth_at_period_ends(synthetic_prices, params):
    res = run_backtest(synthetic_prices, params)
    cum = monthly_wealth(res)
    for m in res.periods.index:
        end = res.periods.loc[m, "end"]
        for name in res.daily_wealth.columns:
            assert res.daily_wealth.loc[end, name] == pytest.approx(cum.loc[m, name], rel=1e-10)


def test_incomplete_last_month_is_dropped_with_note():
    prices = make_prices(end="2013-11-15")
    trimmed, note = drop_incomplete_last_month(prices)
    assert trimmed.index[-1] < pd.Timestamp("2013-11-01")
    assert "2013-11" in note
    res = run_backtest(prices)
    assert res.returns.index[-1] == pd.Timestamp("2013-10-31")
    assert any("not complete" in n for n in res.notes)


def test_complete_last_month_is_kept(synthetic_prices):
    trimmed, note = drop_incomplete_last_month(synthetic_prices)
    assert note is None
    assert len(trimmed) == len(synthetic_prices)


def test_params_baseline_flag():
    assert Params().is_baseline()
    assert not Params(top_n=3).is_baseline()
    with pytest.raises(ValueError):
        Params(rebalance="W").validate()


# ---------- engine vs notebook code ----------

def assert_same_as_notebook(prices):
    res = run_backtest(prices)
    ref = run_notebook(prices)
    pd.testing.assert_frame_equal(res.returns, ref["returns"], check_freq=False,
                                  check_names=False, atol=1e-12, rtol=0)
    pd.testing.assert_series_equal(res.traded, ref["traded"], check_freq=False,
                                   check_names=False, atol=1e-12, rtol=0)
    pd.testing.assert_frame_equal(res.executed_weights, ref["executed_weights"],
                                  check_freq=False, check_names=False, atol=1e-12, rtol=0)
    pd.testing.assert_frame_equal(res.daily_wealth, ref["daily_wealth"],
                                  check_freq=False, check_names=False, atol=1e-12, rtol=0)


@pytest.mark.parametrize("seed", [0, 1, 2])
def test_engine_matches_notebook_code_synthetic(seed):
    assert_same_as_notebook(make_prices(seed=seed))


def test_engine_matches_notebook_code_with_ties():
    # flat prices: every momentum is 0, so ranking and best-defensive choices are all ties
    flat = make_prices() * 0 + 100.0
    assert_same_as_notebook(flat)
    # partly flat: some offensive ETFs tie with each other while TIP is positive
    mixed = make_prices(seed=4)
    for ticker in ["IWM", "VEA", "VWO"]:
        mixed[ticker] = mixed["SPY"]
    assert_same_as_notebook(mixed)


def test_engine_matches_notebook_code_baseline(baseline_prices):
    assert_same_as_notebook(baseline_prices)
