"""Unit tests of GEM and Faber GTAA-5 (Origins page, app only)."""

import numpy as np
import pandas as pd
import pytest

from conftest import make_prices
from haa import config
from haa.core import run_backtest
from haa.data import to_monthly
from haa.related import (CASH, GEM_BONDS, GTAA_ASSETS, backtest_weights, gem_weights,
                         gtaa5_weights, race)


def monthly(prices):
    return to_monthly(prices)[0]


def test_weights_sum_to_one(synthetic_prices):
    prices = monthly(synthetic_prices)
    for weights in (gem_weights(prices), gtaa5_weights(prices)):
        assert np.allclose(weights.sum(axis=1), 1.0)


def test_gem_rule(synthetic_prices):
    prices = monthly(synthetic_prices)
    weights = gem_weights(prices)
    r12 = prices.pct_change(12)
    for date, w in weights.iterrows():
        winner = "SPY" if r12.loc[date, "SPY"] >= r12.loc[date, "VEA"] else "VEA"
        if r12.loc[date, winner] > r12.loc[date, CASH]:
            assert w[winner] == 1.0
        else:
            assert w[GEM_BONDS] == 1.0


def test_gtaa_rule(synthetic_prices):
    prices = monthly(synthetic_prices)
    weights = gtaa5_weights(prices)
    average = prices.rolling(10).mean()
    for date, w in weights.iterrows():
        above = [a for a in GTAA_ASSETS if prices.loc[date, a] > average.loc[date, a]]
        for asset in GTAA_ASSETS:
            expected = 0.2 if asset in above else 0.0
            assert w[asset] == pytest.approx(expected)
        assert w[CASH] == pytest.approx(0.2 * (5 - len(above)))


def test_no_look_ahead(synthetic_prices):
    prices = monthly(synthetic_prices)
    cutoff = prices.index[20]
    changed = prices.copy()
    changed.loc[changed.index > cutoff] *= 1.7
    for build in (gem_weights, gtaa5_weights):
        pd.testing.assert_frame_equal(build(prices).loc[:cutoff], build(changed).loc[:cutoff])


def test_backtest_timing_and_costs(synthetic_prices):
    prices = monthly(synthetic_prices)
    weights = gtaa5_weights(prices)
    months = prices.index[13:20]
    net, traded = backtest_weights(weights, prices, months, tc_bps=10)
    returns = prices.pct_change()
    held = weights.shift(1).loc[months[2]]
    gross = (held * returns.loc[months[2]]).sum()
    assert net.loc[months[2]] == pytest.approx(gross - traded.loc[months[2]] * 0.001)
    assert traded.iloc[0] == pytest.approx(1.0)


def test_race_uses_haa_months(synthetic_prices):
    result = run_backtest(synthetic_prices)
    returns, turnover = race(result)
    assert list(returns.index) == list(result.returns.index)
    pd.testing.assert_series_equal(returns[config.HAA_NET], result.net_ret, check_names=False)
    assert not returns.isna().any().any()
    assert set(turnover) == {config.HAA_NET, "GEM", "GTAA-5"}


def test_race_on_baseline(baseline_prices):
    returns, _ = race(run_backtest(baseline_prices))
    assert returns.index[0] == pd.Timestamp("2008-08-31")
    assert len(returns) == 219
