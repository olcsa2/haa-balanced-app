"""The home page shows engine numbers and the words of content/home_copy.yaml.

Its data must match run_backtest and related.py; its copy file must load and
follow the two-sentence rule of DESIGN.md 10.1.
"""

import json
import re

import pytest

from haa import config
from haa.content import load_copy, parse_copy
from haa.core import Params, run_backtest
from haa.landing import build, landing_data, spread_labels
from haa.metrics import max_drawdown, metrics_table, regime_series
from haa.related import race


@pytest.fixture(scope="module")
def built(baseline_prices):
    base = run_backtest(baseline_prices)
    race_returns, race_turnover = race(base)
    after = run_backtest(baseline_prices, Params(start="2023-03"))
    parts = build(base, baseline_prices, race_returns, race_turnover, after)
    return base, race_returns, parts["data"], parts


def test_final_values_match_backtest(built):
    base, _, data, _ = built
    for name in (config.HAA_NET, config.BENCH_6040, config.BENCH_SPY):
        assert data["wealth"][name][-1] == pytest.approx((1 + base.returns[name]).prod())
        assert data["wealth"][name][0] == 1.0


def test_max_drawdowns_match_table_1(built):
    base, _, data, _ = built
    table = metrics_table(base, config.BENCH_6040)
    for name, key in ((config.HAA_NET, "haa"), (config.BENCH_6040, "b6040"), (config.BENCH_SPY, "spy")):
        assert data["kpis"]["mdd"][key] == pytest.approx(table.loc["Max drawdown", name])
        assert min(data["drawdown"][name]) == pytest.approx(max_drawdown(base.returns[name]))
    assert data["kpis"]["cagr"]["haa"] == pytest.approx(table.loc["CAGR", config.HAA_NET])
    assert data["kpis"]["sharpe"]["haa"] == pytest.approx(table.loc["Sharpe ratio", config.HAA_NET])


def test_canary_months_match_regime(built):
    base, _, data, _ = built
    regime = regime_series(base)
    assert data["fired"] == [i for i, f in enumerate(regime["canary_fired"]) if f]
    assert data["state"] == list(regime["state"])
    assert data["defensive_share"] == pytest.approx(base.canary_defensive.mean())
    # the canary marker row: months whose deciding TIP momentum was zero or less
    assert data["tip_nonpositive"] == [i for i, v in enumerate(regime["tip_momentum"]) if v <= 0]
    assert data["tip_nonpositive"] == [i for i, s in enumerate(regime["state"]) if s == "defensive"]


def test_holdings_match_executed_weights(built):
    base, _, data, _ = built
    for i, month in enumerate(base.returns.index):
        weights = base.executed_weights.loc[month]
        assert data["holdings"][i] == pytest.approx({t: round(float(w), 4) for t, w in weights.items() if w > 1e-9})
    for i in range(data["n_months"]):
        assert sum(g["w"][i] for g in data["groups"]) == pytest.approx(1.0)


def test_ranking_months_match_target_weights(built):
    base, _, data, _ = built
    assert 4 <= len(data["ranking"]) <= 6
    for month in data["ranking"]:
        weights = base.target_weights.loc[month["date"]]
        assert month["weights"] == pytest.approx({t: w for t, w in weights.items() if w > 1e-9})
        assert month["tip"] > 0                               # canary rule not active: the ranking decides
        held = [r["t"] for r in month["rows"] if r["top"] and not r["weak"]]
        for t in held:
            assert weights[t] >= 0.25 - 1e-9
        weak = sum(r["weak"] for r in month["rows"])
        assert weights[month["shelter"]] >= 0.25 * weak - 1e-9


def test_race_matches_related(built):
    _, race_returns, data, _ = built
    for name in race_returns.columns:
        assert data["race"]["wealth"][name][-1] == pytest.approx((1 + race_returns[name]).prod())


def test_frames_are_final_state_and_json_safe(built):
    _, _, data, parts = built
    hero = parts["hero"]
    # the headline numbers and the final readout are already in the HTML (visible without JavaScript)
    assert f'{data["kpis"]["cagr"]["haa"] * 100:.2f}%' in hero
    assert f'×{data["wealth"][config.HAA_NET][-1]:.2f}' in hero
    for key in ("hero", "drawdowns", "allocation", "ranking", "tree", "race"):
        payload = re.search(r"const DATA=(\{.*?\});/\*", parts[key], re.S).group(1)
        assert json.loads(payload)["kind"] == key
    copy = load_copy()
    assert copy["hero"]["title"] in hero
    assert copy["sources"][0]["url"] in parts["sources"]


def _texts(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from _texts(v)
    elif isinstance(value, list):
        for v in value:
            yield from _texts(v)


def test_copy_file_is_complete_and_short():
    copy = load_copy()
    for section in ("topbar", "hero", "drawdowns", "allocation", "ranking", "origins", "race", "results", "end"):
        assert section in copy
    assert len(copy["sources"]) == 22
    assert [item["year"] for item in copy["origins"]["timeline"]] == ["2012", "2016", "2017", "2018", "2019", "2022", "2023"]
    # DESIGN.md 10.1: every text block has at most two sentences
    for name, section in copy.items():
        if name == "sources":
            continue
        for text in _texts(section):
            # a sentence ends with . ! or ? after a lower-case letter, digit or bracket (not after an initial like "J.")
            sentences = [s for s in re.split(r"(?<=[a-z0-9)\]][.!?])\s+(?=[A-Z])", text.strip()) if s]
            assert len(sentences) <= 2, text


def test_copy_parser_reads_the_subset():
    text = 'a:\n  b: "x: y"\n  c: [1, 2]\n  d:\n    - "one"\n    - "two"\n  e:\n    - k: "v"\n      m: 3\n'
    assert parse_copy(text) == {"a": {"b": "x: y", "c": [1, 2], "d": ["one", "two"], "e": [{"k": "v", "m": 3}]}}
    with pytest.raises(ValueError):
        parse_copy("a: unquoted text")


def test_spread_labels_keeps_a_gap():
    out = spread_labels([50.0, 51.0, 52.0], 6)
    assert out[1] - out[0] >= 6 - 1e-9 and out[2] - out[1] >= 6 - 1e-9
    assert max(out) <= 100
    fixed = spread_labels([50.0, 52.0, 30.0], 7, fixed=0)
    assert fixed[0] == 50.0 and fixed[1] - fixed[0] >= 7 - 1e-9


def test_hero_running_metrics_end_on_table_1(built):
    """The hero counts CAGR, Sharpe and max drawdown up month by month; the last values must be Table 1."""
    base, _, data, _ = built
    table = metrics_table(base, config.BENCH_6040)
    for name in (config.HAA_NET, config.BENCH_6040, config.BENCH_SPY):
        run = data["running"][name]
        assert len(run["cagr"]) == data["n_months"] + 1
        assert run["cagr"][-1] == pytest.approx(table.loc["CAGR", name], abs=1e-5)
        assert run["sharpe"][-1] == pytest.approx(table.loc["Sharpe ratio", name], abs=1e-3)
        assert run["mdd"][-1] == pytest.approx(table.loc["Max drawdown", name], abs=1e-5)
        # no annualised figure before 12 months; drawdown never improves
        assert all(v is None for v in run["cagr"][:12])
        assert all(a >= b for a, b in zip(run["mdd"], run["mdd"][1:]))



def test_backtest_allocation_chart_matches_the_home_page(built):
    """The Backtest page builds the home page's allocation chart from any result; for the
    baseline its inputs must equal the home page's."""
    from haa.landing import allocation_data
    base, _, data, _ = built
    alloc = allocation_data(base)
    for key in ("months", "labels", "n_months", "tip", "tip_nonpositive", "state", "holdings"):
        assert alloc[key] == data[key], key
    assert [g["w"] for g in alloc["groups"]] == [g["w"] for g in data["groups"]]


def test_tribute_and_lines_only_drawdowns(built):
    _, _, _, parts = built
    assert 'id="tribute"' in parts["hero"] and "hidden>" in parts["hero"].split('id="tribute"')[1][:120]
    assert 'class="fill' not in parts["drawdowns"]           # lines only, like the Backtest page
    assert 'id="scrub"' not in parts["allocation"]           # no slider; hover, tap or arrow keys
    assert ">HAA ×" in parts["hero"]                          # the end label names the strategy
