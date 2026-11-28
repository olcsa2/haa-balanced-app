"""The home page component shows engine numbers: its data must match run_backtest and related.py."""

import json
import re

import pytest

from haa import config
from haa.core import Params, run_backtest
from haa.landing import landing_data, landing_html, spread_labels
from haa.metrics import max_drawdown, metrics_table, regime_series
from haa.related import race


@pytest.fixture(scope="module")
def built(baseline_prices):
    base = run_backtest(baseline_prices)
    race_returns, race_turnover = race(base)
    after = run_backtest(baseline_prices, Params(start="2023-03"))
    data = landing_data(base, baseline_prices, race_returns, race_turnover, after)
    return base, race_returns, data


def test_final_values_match_backtest(built):
    base, _, data = built
    for name in (config.HAA_NET, config.BENCH_6040, config.BENCH_SPY):
        assert data["wealth"][name][-1] == pytest.approx((1 + base.returns[name]).prod())
        assert data["wealth"][name][0] == 1.0
    # SPY candle closes are the SPY growth of 1 at each month-end
    assert data["candles"][-1][3] == pytest.approx((1 + base.bench_spy).prod())
    for o, h, l, c in data["candles"]:
        assert l <= min(o, c) + 1e-12 and h >= max(o, c) - 1e-12


def test_max_drawdowns_match_table_1(built):
    base, _, data = built
    table = metrics_table(base, config.BENCH_6040)
    for name, key in ((config.HAA_NET, "haa"), (config.BENCH_6040, "b6040"), (config.BENCH_SPY, "spy")):
        assert data["kpis"]["mdd"][key] == pytest.approx(table.loc["Max drawdown", name])
        assert min(data["drawdown"][name]) == pytest.approx(max_drawdown(base.returns[name]))
    assert data["kpis"]["cagr"]["haa"] == pytest.approx(table.loc["CAGR", config.HAA_NET])
    assert data["kpis"]["sharpe"]["haa"] == pytest.approx(table.loc["Sharpe ratio", config.HAA_NET])


def test_canary_months_match_regime(built):
    base, _, data = built
    regime = regime_series(base)
    assert data["fired"] == [i for i, f in enumerate(regime["canary_fired"]) if f]
    assert data["state"] == list(regime["state"])
    assert data["defensive_share"] == pytest.approx(base.canary_defensive.mean())


def test_weight_groups_add_up(built):
    _, _, data = built
    for i in range(data["n_months"]):
        assert sum(g["w"][i] for g in data["groups"]) == pytest.approx(1.0)


def test_ranking_months_match_target_weights(built):
    base, _, data = built
    assert 4 <= len(data["ranking"]) <= 6
    for month in data["ranking"]:
        weights = base.target_weights.loc[month["date"]]
        assert month["weights"] == pytest.approx({t: w for t, w in weights.items() if w > 1e-9})
        assert month["tip"] > 0                               # canary off: the ranking decides
        held = [r["t"] for r in month["rows"] if r["top"] and not r["weak"]]
        for t in held:
            assert weights[t] >= 0.25 - 1e-9
        weak = sum(r["weak"] for r in month["rows"])
        assert weights[month["shelter"]] >= 0.25 * weak - 1e-9


def test_race_matches_related(built):
    _, race_returns, data = built
    for name in race_returns.columns:
        assert data["race"]["wealth"][name][-1] == pytest.approx((1 + race_returns[name]).prod())


def test_html_is_final_state_and_json_safe(built):
    _, _, data = built
    page = landing_html(data, "Educational backtest. Not investment advice.")
    assert "__BODY__" not in page and "__DATA__" not in page
    assert "Educational backtest. Not investment advice." in page
    # the headline numbers are already in the HTML (visible without JavaScript)
    assert f'{data["kpis"]["cagr"]["haa"] * 100:.2f}%' in page
    motion = re.search(r"const DATA = (\{.*?\});\n", page).group(1)
    assert json.loads(motion)["n"] == data["n_months"]


def test_spread_labels_keeps_a_gap():
    out = spread_labels([50.0, 51.0, 52.0], 6)
    assert out[1] - out[0] >= 6 - 1e-9 and out[2] - out[1] >= 6 - 1e-9
    assert max(out) <= 100
