"""Tests of the display-only helpers added in the redesign (no engine numbers change)."""

import base64

import pandas as pd
import pytest

from haa import charts, config, ui
from haa.core import Params, run_backtest
from haa.metrics import defensive_slots, regime_series


def test_regime_defensive_months_match_canary_share(synthetic_prices):
    result = run_backtest(synthetic_prices)
    regime = regime_series(result)
    assert len(regime) == len(result.returns)
    # with monthly rebalancing, "defensive" months are exactly the canary months
    assert (regime["state"] == "defensive").mean() == pytest.approx(result.canary_defensive.mean())


def test_regime_baseline_matches_canary(baseline_prices):
    result = run_backtest(baseline_prices)
    regime = regime_series(result)
    assert (regime["state"] == "defensive").mean() == pytest.approx(result.canary_defensive.mean())


def test_partial_state_matches_weights(synthetic_prices):
    result = run_backtest(synthetic_prices)
    regime = regime_series(result)
    for month, row in regime.iterrows():
        weights = result.executed_weights.loc[month]
        best_defensive = max(config.DEFENSIVE, key=lambda t: result.momentum.loc[row["decided_at"], t])
        # the slots sent to shelter appear as weight in the best defensive ETF
        assert weights[best_defensive] >= row["defensive_share"] - 1e-12


def test_canary_fired_only_when_entering_defence(synthetic_prices):
    regime = regime_series(run_backtest(synthetic_prices))
    previous = None
    for _, row in regime.iterrows():
        if row["canary_fired"]:
            assert row["state"] == "defensive" and previous != "defensive"
        previous = row["state"]


def test_quarterly_regime_keeps_last_rebalance_state(synthetic_prices):
    regime = regime_series(run_backtest(synthetic_prices, Params(rebalance="Q")))
    for month, row in regime.iterrows():
        assert row["decided_at"].month in (3, 6, 9, 12) or row["decided_at"] == regime["decided_at"].iloc[0]


def test_defensive_slots_canary_off():
    row = pd.Series(0.1, index=config.ALL_TICKERS)
    row["TIP"] = -0.1
    row["SPY"] = -0.05
    assert defensive_slots(row, Params()) == 4
    assert defensive_slots(row, Params(use_canary=False)) == 0   # SPY not in the top 4 here
    row[:] = -0.01
    assert defensive_slots(row, Params(use_canary=False)) == 4


def test_differing_parameters():
    assert ui.differing_parameters(Params(), False) == []
    names = ui.differing_parameters(Params(top_n=3, start="2015-01"), True)
    assert names == ["top_n", "period", "data"]          # the latest-data toggle counts as a difference
    assert "Matches prospectus" in ui.badge_html(Params(), False)
    badge = ui.badge_html(Params(top_n=3, start="2015-01"), True)
    assert "3 settings differ" in badge
    # the badge lists each difference with its prospectus value
    assert "Top N: 3 (prospectus 4)" in badge
    assert "Price data: latest snapshot (prospectus frozen prospectus snapshot)" in badge
    assert ui.differences(Params(tc_bps=25), False) == [("tc_bps", "25 bp", "10 bp")]


def test_delta_chip():
    assert ui.delta_chip(9.66, 9.62, 2, " pp") == ("+0.04 pp vs baseline", "up")
    assert ui.delta_chip(-11.38, -9.32, 2, " pp")[1] == "down"
    assert ui.delta_chip(0.91, 0.91, 2, "") == ("= baseline", "flat")


def test_sparkline_is_an_image():
    index = pd.date_range("2020-01-01", periods=5)
    tag = charts.sparkline_svg({config.HAA_NET: pd.Series([1, 1.1, 0.9, 1.0, 1.2], index=index),
                                config.BENCH_SPY: pd.Series([1, 0.8, 0.7, 0.9, 1.0], index=index)})
    assert tag.startswith('<img class="spark" src="data:image/svg+xml;base64,')
    svg = base64.b64decode(tag.split("base64,")[1].split('"')[0]).decode()
    assert svg.count("<polyline") == 2


def test_tool_chip_labels():
    assert ui.tool_chip_label("run_backtest", {}) == "Ran backtest · prospectus baseline"
    label = ui.tool_chip_label("run_backtest", {"top_n": 3, "use_canary": False, "start": "2015-01"})
    assert label == "Ran backtest · top 3 · canary off · 2015-01–end"
    assert ui.tool_chip_label("compare_scenarios", {"scenarios": [{}, {}]}) == "Compared 2 scenarios"
    assert ui.tool_chip_label("get_holdings", {"start": "2022-01", "end": "2022-12"}) == "Read holdings · 2022-01–2022-12"
