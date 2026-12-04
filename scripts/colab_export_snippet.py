"""Paste this into a NEW cell at the end of GroupDD_HAA-Balanced_Notebook.ipynb in Colab, after
"Restart session and run all". Do not save it into the notebook.

It prints the notebook's numbers, rounded to the displayed precision, in the
format of tests/expected_baseline.json. Copy the printed JSON into that file.
It only reads variables the notebook already created.
"""

import json

EMPTY = "–"


def _shown(value, decimals, percent):
    if pd.isna(value):
        return EMPTY
    if percent:
        value = value * 100
    return round(float(value), decimals)


def _table(table):
    out = {}
    for col in table.columns:
        out[col] = {}
        for row in table.index:
            out[col][row] = _shown(table.loc[row, col], 2, row in PCT_ROWS)
    return out


_rows_table2 = ["Beta (monthly)", "Alpha (ann.)", "Tracking error (ann.)", "Information ratio"]

_cost = {}
for _bps in [0, 5, 10, 25, 50]:
    _m = calc_metrics(gross_ret - traded * _bps / 10000, bench_6040, rf)
    _cost[f"{_bps} bp"] = {}
    for _row in ["Ann. avg return", "CAGR", "Sharpe ratio", "Alpha (ann.)", "Information ratio"]:
        _cost[f"{_bps} bp"][_row] = _shown(_m[_row], 2, _row in PCT_ROWS)

_crisis = {}
for _period in CRISES:
    _first, _last = CRISES[_period]
    _r = returns.loc[_first:_last, ["HAA (net)", "60/40 SPY/AGG", "SPY"]]
    _crisis[_period] = {}
    for _name in _r.columns:
        _crisis[_period][_name] = {
            "Total return": _shown((1 + _r[_name]).prod() - 1, 1, True),
            "Max drawdown": _shown(max_drawdown(_r[_name]), 1, True),
        }

_daily = {}
for _name in daily_wealth.columns:
    _monthly_value = summary_6040.loc["Max drawdown", _name]
    _daily[_name] = {
        "Monthly data (Table 1)": _shown(_monthly_value, 2, True),
        "Daily data": _shown(daily_max_dd[_name], 2, True),
        "Date of daily trough": daily_dd[_name].idxmin().date().isoformat(),
        "Understatement (pp)": round(float((_monthly_value - daily_max_dd[_name]) * 100), 1),
    }

_export = {
    "_how_to_fill": "Exported from the final Colab run of GroupDD_HAA-Balanced_Notebook.ipynb.",
    "backtest_period": {
        "first_month": idx[0].strftime("%Y-%m"),
        "last_month": idx[-1].strftime("%Y-%m"),
        "n_months": len(idx),
    },
    "table1_vs_6040": _table(summary_6040),
    "table2_vs_spy": _table(summary_spy.loc[_rows_table2]),
    "cost_table": _cost,
    "crisis_table": _crisis,
    "daily_drawdown_table": _daily,
    "turnover": {
        "avg_annual_one_way_turnover_pct": _shown((traded / 2).mean() * 12, 0, True),
        "avg_annual_cost_drag_pct": _shown((traded * TC_BPS / 10000).mean() * 12, 2, True),
    },
}
print(json.dumps(_export, indent=2, ensure_ascii=False))
