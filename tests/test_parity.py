"""Parity: the baseline app numbers must equal the final Colab run of the notebook.

tests/expected_baseline.json holds the notebook's numbers as displayed:
percentages in percent units (9.62 means 9.62%), ratios as plain numbers,
"–" for a benchmark compared with itself, null for values not filled in yet.
Each value is compared after rounding the app's number to the notebook's
displayed precision. A section with any null value is skipped.
"""

import json
from pathlib import Path

import pytest

from haa import config
from haa.core import Params, run_backtest
from haa.metrics import (EMPTY, PCT_ROWS, RELATIVE_ROWS, cost_table, crisis_table,
                         daily_drawdown_table, metrics_table, turnover_stats)

EXPECTED_FILE = Path(__file__).with_name("expected_baseline.json")


def load_expected():
    with open(EXPECTED_FILE, encoding="utf-8") as f:
        return json.load(f)


def has_nulls(obj):
    """True if any value inside the (nested) dict is None."""
    if isinstance(obj, dict):
        return any(has_nulls(v) for v in obj.values())
    return obj is None


def check_section(name):
    """Return the expected section, or skip the test if it is not filled in."""
    section = load_expected()[name]
    if has_nulls(section):
        pytest.skip(f"expected_baseline.json section '{name}' has null values: "
                    f"paste the output of scripts/colab_export_snippet.py from the final Colab run")
    return section


def shown(value, decimals, percent):
    """The value as the notebook displays it, as a number."""
    if percent:
        value = value * 100
    return round(float(value), decimals)


def compare_table(table, expected, decimals_for_row):
    """Compare a metrics table (rows x columns) with the expected nested dict."""
    errors = []
    for col, rows in expected.items():
        for row, want in rows.items():
            got = table.loc[row, col]
            if want == EMPTY:
                if got == got:    # not NaN
                    errors.append(f"{col} / {row}: expected empty, got {got}")
                continue
            decimals, percent = decimals_for_row(row)
            if shown(got, decimals, percent) != want:
                errors.append(f"{col} / {row}: app {shown(got, decimals, percent)}, notebook {want}")
    assert not errors, "Parity failed:\n" + "\n".join(errors)


def table_precision(row):
    return 2, row in PCT_ROWS


@pytest.fixture(scope="module")
def result(baseline_prices):
    return run_backtest(baseline_prices, Params())


def test_backtest_period(result):
    want = check_section("backtest_period")
    assert result.returns.index[0].strftime("%Y-%m") == want["first_month"]
    assert result.returns.index[-1].strftime("%Y-%m") == want["last_month"]
    assert len(result.returns) == want["n_months"]


def test_table1(result):
    want = check_section("table1_vs_6040")
    compare_table(metrics_table(result, config.BENCH_6040), want, table_precision)


def test_table2(result):
    want = check_section("table2_vs_spy")
    compare_table(metrics_table(result, config.BENCH_SPY).loc[RELATIVE_ROWS], want,
                  table_precision)


def test_cost_table(result):
    want = check_section("cost_table")
    compare_table(cost_table(result), want, table_precision)


def test_crisis_table(result):
    want = check_section("crisis_table")
    table = crisis_table(result)
    errors = []
    for period, portfolios in want.items():
        for portfolio, values in portfolios.items():
            for col, expected in values.items():
                got = shown(table.loc[(period, portfolio), col], 1, True)
                if got != expected:
                    errors.append(f"{period} / {portfolio} / {col}: app {got}, notebook {expected}")
    assert not errors, "Parity failed:\n" + "\n".join(errors)


def test_daily_drawdown_table(result):
    want = check_section("daily_drawdown_table")
    table = daily_drawdown_table(result)
    errors = []
    for portfolio, values in want.items():
        row = table.loc[portfolio]
        got = {
            "Monthly data (Table 1)": shown(row["Monthly data (Table 1)"], 2, True),
            "Daily data": shown(row["Daily data"], 2, True),
            "Date of daily trough": row["Date of daily trough"].isoformat(),
            "Understatement (pp)": round(float(row["Understatement (pp)"]), 1),
        }
        for col, expected in values.items():
            if got[col] != expected:
                errors.append(f"{portfolio} / {col}: app {got[col]}, notebook {expected}")
    assert not errors, "Parity failed:\n" + "\n".join(errors)


def test_turnover_and_cost_drag(result):
    want = check_section("turnover")
    stats = turnover_stats(result)
    assert shown(stats["avg_annual_one_way_turnover"], 0, True) == want["avg_annual_one_way_turnover_pct"]
    assert shown(stats["avg_annual_cost_drag"], 2, True) == want["avg_annual_cost_drag_pct"]
