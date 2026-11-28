"""Tests of the logic behind the pages: signals, orders, display period, AI analyst tools."""

import json
from types import SimpleNamespace

import pandas as pd
import pytest

from conftest import make_prices
from haa import agent, config
from haa.core import Params, current_signals, order_list, run_backtest
from haa.metrics import (display_daily_wealth, display_monthly_wealth, max_drawdown,
                         metrics_table, scenario_summary)


# ---------- signals ----------

def test_official_signal_is_last_backtest_signal(synthetic_prices):
    signals = current_signals(synthetic_prices)
    result = run_backtest(synthetic_prices)
    assert signals["official_date"] == result.signal_dates[-1]
    pd.testing.assert_series_equal(signals["official_weights"], result.target_weights.iloc[-1],
                                   check_names=False)


def test_provisional_signal_uses_latest_close_in_partial_month():
    prices = make_prices(end="2013-11-15")
    signals = current_signals(prices)
    assert signals["official_date"] == pd.Timestamp("2013-10-31")
    assert signals["provisional_date"] == prices.index[-1]
    assert signals["provisional_weights"].sum() == pytest.approx(1.0)


# ---------- orders ----------

def test_order_list_whole_shares_and_cash():
    weights = pd.Series({"SPY": 0.5, "IEF": 0.5, "BIL": 0.0})
    prices = pd.Series({"SPY": 300.0, "IEF": 100.0, "BIL": 90.0})
    current = pd.Series({"SPY": 10.0, "BIL": 20.0})
    orders, cash = order_list(current, weights, prices, 10000.0, tc_bps=10)
    rows = orders.set_index("Ticker")
    assert rows.loc["SPY", "Target shares"] == 16        # 5000 / 300 rounded down
    assert rows.loc["IEF", "Target shares"] == 50
    assert rows.loc["BIL", "Order"] == "Sell" and rows.loc["BIL", "Shares to trade"] == 20
    assert rows.loc["SPY", "Order"] == "Buy" and rows.loc["SPY", "Shares to trade"] == 6
    invested = 16 * 300 + 50 * 100
    assert cash == pytest.approx(10000 - invested - orders["Estimated cost"].sum())
    assert orders["Estimated cost"].sum() == pytest.approx((6 * 300 + 50 * 100 + 20 * 90) * 0.001)


# ---------- display period ----------

def test_full_display_period_matches_full_tables(synthetic_prices):
    result = run_backtest(synthetic_prices)
    wealth = display_monthly_wealth(result)
    assert wealth.iloc[0].tolist() == [1.0, 1.0, 1.0]
    daily = display_daily_wealth(result)
    pd.testing.assert_frame_equal(daily, result.daily_wealth)


def test_sub_period_rebases_and_matches_monthly(synthetic_prices):
    result = run_backtest(synthetic_prices, Params(start="2012-01", end="2012-12"))
    wealth = display_monthly_wealth(result)
    assert wealth.index[0] == pd.Timestamp("2011-12-31")
    assert wealth.iloc[0, 0] == 1.0
    net = result.net_ret.loc["2012-01":"2012-12"]
    assert wealth[config.HAA_NET].iloc[-1] == pytest.approx((1 + net).prod())
    table = metrics_table(result, config.BENCH_6040)
    assert table.loc["Max drawdown", config.HAA_NET] == pytest.approx(max_drawdown(net))
    daily = display_daily_wealth(result)
    assert daily.iloc[0].tolist() == [1.0, 1.0, 1.0]
    assert daily[config.HAA_NET].iloc[-1] == pytest.approx(wealth[config.HAA_NET].iloc[-1])


def test_scenario_summary_keys(synthetic_prices):
    summary = scenario_summary(run_backtest(synthetic_prices))
    assert {"CAGR", "Sharpe ratio", "Max drawdown (daily)", "Annual cost drag"} <= set(summary)


# ---------- AI analyst tools ----------

@pytest.fixture
def tools(synthetic_prices):
    def backtest(params, use_latest):
        return run_backtest(synthetic_prices, params)
    return backtest, (lambda: synthetic_prices)


def test_tool_run_backtest_echoes_parameters(tools):
    backtest, prices = tools
    result, is_error = agent.run_tool("run_backtest", {"top_n": 3, "use_canary": False}, backtest, prices)
    assert not is_error
    assert result["parameters"]["top_n"] == 3
    assert result["parameters"]["is_prospectus_baseline"] is False
    assert "CAGR" in result["HAA (net)"]
    json.dumps(result)     # must be serializable


def test_tool_invalid_input_returns_error(tools):
    backtest, prices = tools
    result, is_error = agent.run_tool("run_backtest", {"rebalance": "W"}, backtest, prices)
    assert is_error and "error" in result


@pytest.mark.parametrize("name,args", [
    ("compare_scenarios", {"scenarios": [{"label": "a"}, {"label": "b", "top_n": 2}]}),
    ("get_holdings", {"start": "2011-01", "end": "2013-12"}),
    ("get_current_signal", {}),
    ("get_baseline_summary", {}),
])
def test_tools_return_compact_json(tools, name, args):
    backtest, prices = tools
    result, is_error = agent.run_tool(name, args, backtest, prices)
    assert not is_error, result
    text = json.dumps(result)
    assert len(text) < 20000


def test_get_holdings_is_capped(tools):
    backtest, prices = tools
    result, _ = agent.run_tool("get_holdings", {"start": "2010-01", "end": "2013-12"}, backtest, prices)
    assert len(result["months"]) <= agent.MAX_HOLDING_ROWS


class FakeClient:
    """Stands in for anthropic.Anthropic: first asks for a tool, then answers."""

    def __init__(self):
        self.calls = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if len(self.calls) == 1:
            block = SimpleNamespace(type="tool_use", id="t1", name="get_baseline_summary", input={})
            return SimpleNamespace(stop_reason="tool_use", content=[block])
        return SimpleNamespace(stop_reason="end_turn",
                               content=[SimpleNamespace(type="text", text="CAGR was X.")])


def test_answer_loop_runs_tool_and_keeps_history_append_only(tools):
    backtest, prices = tools
    client = FakeClient()
    history = []
    text, calls = agent.answer(client, "claude-sonnet-5-5", history, "Summary?", backtest, prices)
    assert text == "CAGR was X."
    assert [c["name"] for c in calls] == ["get_baseline_summary"]
    assert [m["role"] for m in history] == ["user", "assistant", "user", "assistant"]
    assert history[2]["content"][0]["tool_use_id"] == "t1"
    assert client.calls[0]["max_tokens"] == agent.MAX_TOKENS
    assert client.calls[0]["fallbacks"] == "default"


def test_haiku_gets_no_fallbacks(tools):
    backtest, prices = tools
    client = FakeClient()
    agent.answer(client, "claude-haiku-5-5", [], "Summary?", backtest, prices)
    assert "fallbacks" not in client.calls[0]


def test_system_prompt_limits_scope():
    prompt = agent.SYSTEM_PROMPT
    assert "Scope:" in prompt
    assert "decline in one short sentence" in prompt
    assert "do not change them" in prompt
