"""Home page: data from the engine, chart frames and text blocks (DESIGN.md sections 9 and 10).

Everything shown comes from engine output:
- the prospectus baseline backtest (run_backtest with baseline Params),
- the like-for-like race with GEM and GTAA-5 (haa/related.py),
- the backtest from March 2023 on the latest snapshot (after publication).
All words come from content/home_copy.yaml.

Layout stability (DESIGN.md 10.3): the hero frame takes its height from CSS
(the visible window under the top bar) and every chart frame has a fixed
height set here, so nothing is resized after load. Text and tables are plain
HTML in the page. Charts are built in their final state as SVG with real
coordinates; the script only fades or wipes them in, and does nothing under
prefers-reduced-motion.

Chart SVGs use a 1000 x 100 viewBox stretched to the box
(preserveAspectRatio="none"); lines keep their width with
vector-effect: non-scaling-stroke. Labels are HTML placed at percentages, so
they stay readable on a phone.
"""

import html
import json
import math
import re

import pandas as pd

from haa import config
from haa.content import load_copy
from haa.metrics import calc_metrics, daily_drawdown_table, metrics_table, regime_series, turnover_stats

ASSETS = config.BASELINE_FILE.parent.parent / "assets"
FRAME_CSS = ASSETS / "home_frames.css"
FRAME_JS = ASSETS / "home_frames.js"

# Fixed frame heights in pixels (the chart frames never resize)
HEIGHTS = {"drawdowns": 470, "allocation": 600, "ranking": 600, "tree": 380, "race": 500}

CRISIS_LABELS = {
    "GFC (partial): Aug 2008 - Mar 2009": "GFC 2008",
    "COVID: Feb - Apr 2020": "COVID 2020",
    "Inflation/rates: Jan - Dec 2022": "Rates 2022",
}
ASSET_GROUPS = [
    # copy key, tickers, colour (equities blue, real assets earth, Treasuries teal, cash grey)
    ("group_equities", ["SPY", "IWM", "VEA", "VWO"], "#5f8fcc"),
    ("group_real", ["VNQ", "DBC"], "#a98463"),
    ("group_treasuries", ["IEF", "TLT"], "#3fb6a8"),
    ("group_cash", ["BIL"], "#6b7680"),
]
RACE_SERIES = [
    # name, label, colour, width, dash (dashes keep lines apart without colour)
    (config.BENCH_SPY, "SPY", "#c98f6b", 1.4, ""),
    (config.BENCH_6040, "60/40", "#8fb3d9", 1.4, ""),
    ("GTAA-5", "GTAA-5", "#9fb7a3", 1.6, "2 4"),
    ("GEM", "GEM", "#b5a8d6", 1.6, "7 5"),
    (config.HAA_NET, "HAA (net)", "#f2c94c", 2.6, ""),
]
FAMILY_NODES = [(10, 20), (10, 148), (10, 276), (370, 84), (370, 252), (730, 168)]   # box positions, 960 x 350
FAMILY_EDGES = [(0, 3), (1, 3), (2, 4), (3, 4), (4, 5), (3, 5)]                       # from, to (node index)
BOX_W, BOX_H = 220, 64


# ---------- small helpers ----------

def esc(text):
    return html.escape(str(text))


def pct(value, decimals=2, sign=False):
    """Percent text with a real minus sign, e.g. -0.0932 -> '−9.32%'."""
    text = f"{value * 100:+.{decimals}f}%" if sign else f"{value * 100:.{decimals}f}%"
    return text.replace("-", "−")


def ref_links(numbers):
    return "<sup>" + ",".join(f'<a href="#src-{n}">{n}</a>' for n in numbers) + "</sup>"


def fill(text, **values):
    """Copy text with {placeholders} filled, HTML-escaped, and [[1, 2]] turned into source links."""
    text = esc(text.format(**values) if values else text)
    return re.sub(r"\[\[([\d,\s]+)\]\]", lambda m: ref_links([int(x) for x in m.group(1).split(",")]), text)


def _f(v):
    return f"{v:.2f}".rstrip("0").rstrip(".")


def path(points):
    """SVG path through (x, y) points."""
    return "M" + " L".join(f"{_f(x)} {_f(y)}" for x, y in points)


def spread_labels(positions, min_gap, fixed=None):
    """Move label positions (0-100 %) apart so no two are closer than min_gap.

    Keeps the order. `fixed` is the index of a label that must not move (the
    others make room around it).
    """
    order = sorted(range(len(positions)), key=lambda i: positions[i])
    placed = dict(enumerate(positions))
    if fixed is None:
        previous = None
        for i in order:
            placed[i] = positions[i] if previous is None else max(positions[i], previous + min_gap)
            previous = placed[i]
        overflow = max(0.0, previous - 100)
        return [placed[i] - overflow for i in range(len(positions))]
    k = order.index(fixed)
    for j in range(k + 1, len(order)):               # labels below the fixed one move down
        placed[order[j]] = max(positions[order[j]], placed[order[j - 1]] + min_gap)
    for j in range(k - 1, -1, -1):                   # labels above it move up
        placed[order[j]] = min(positions[order[j]], placed[order[j + 1]] - min_gap)
    return [placed[i] for i in range(len(positions))]


def month_label(ts):
    return f"{ts:%b %Y}"


def _x(i, n):
    return i / n * 1000.0


# ---------- data from the engine ----------

def wealth_series(returns):
    """Growth of 1 including the starting 1.0 (index 0) as a plain list."""
    return [1.0] + [float(v) for v in (1 + returns).cumprod()]


def drawdowns(wealth):
    """Drawdown after each month-end (index 0 = start)."""
    out, peak = [], -math.inf
    for value in wealth:
        peak = max(peak, value)
        out.append(value / peak - 1)
    return out


def running_metrics(returns, rf):
    """CAGR, Sharpe ratio and max drawdown measured from the start up to each month-end.

    Same definitions as calc_metrics (notebook section 8), so the last values equal
    Table 1. Index 0 is the start (nothing measured yet). CAGR and Sharpe are shown
    only from month 12 on, because shorter windows give meaningless annualised figures.
    """
    cagr, sharpe, mdd = [None], [None], [0.0]
    wealth, peak, worst = 1.0, 1.0, 0.0
    excess = (returns - rf.loc[returns.index]).tolist()
    for k, r in enumerate(returns.tolist(), start=1):
        wealth *= 1 + r
        peak = max(peak, wealth)
        worst = min(worst, wealth / peak - 1)
        mdd.append(round(worst, 6))
        if k < 12:
            cagr.append(None)
            sharpe.append(None)
            continue
        cagr.append(round(wealth ** (12 / k) - 1, 6))
        window = excess[:k]
        mean = sum(window) / k
        std = math.sqrt(sum((x - mean) ** 2 for x in window) / (k - 1))
        sharpe.append(round(mean / std * math.sqrt(12), 4) if std > 0 else None)
    return {"cagr": cagr, "sharpe": sharpe, "mdd": mdd}


def crisis_windows(months):
    """Index range (first, last return month) of each crisis window."""
    labels = [m.strftime("%Y-%m") for m in months]
    windows = []
    for name, (start, end) in config.CRISES.items():
        inside = [i for i, m in enumerate(labels) if start <= m <= end]
        if inside:
            windows.append({"label": CRISIS_LABELS.get(name, name), "a": inside[0], "b": inside[-1]})
    return windows


def ranking_months(result, count=5):
    """Consecutive month-ends that show the ranking well, with their real momentum and weights.

    Among windows of `count` signal dates where the canary rule is not active,
    pick the one with the most changes in the top-4 set, with a bonus when a
    top-4 asset has a non-positive score (its slot then goes to BIL or IEF).
    """
    dates = list(result.signal_dates[:-1])
    top_n = result.params.top_n

    def snapshot(date):
        mom = result.momentum.loc[date]
        ranked = sorted(config.OFFENSIVE, key=lambda t: -mom[t])     # stable: ties keep universe order
        return mom, ranked, ranked[:top_n]

    best, best_score = None, -1
    for start in range(len(dates) - count + 1):
        window = dates[start:start + count]
        if any(result.momentum.loc[d, config.CANARY] <= 0 for d in window):
            continue
        tops = [set(snapshot(d)[2]) for d in window]
        changes = sum(len(tops[k] - tops[k - 1]) for k in range(1, count))
        weak = any(result.momentum.loc[d, t] <= 0 for d in window for t in snapshot(d)[2])
        score = changes + (2 if weak else 0)
        if score >= best_score:                      # ties: keep the later window
            best, best_score = window, score

    months = []
    for date in best:
        mom, ranked, top = snapshot(date)
        weights = result.target_weights.loc[date]
        months.append({
            "date": date.strftime("%Y-%m-%d"),
            "label": month_label(date),
            "tip": float(mom[config.CANARY]),
            "shelter": max(config.DEFENSIVE, key=lambda t: mom[t]),
            "rows": [{"t": t, "m": float(mom[t]), "top": t in top, "weak": bool(t in top and mom[t] <= 0)}
                     for t in ranked],
            "weights": {t: float(w) for t, w in weights.items() if w > 1e-9},
        })
    return months


def allocation_data(result, months=None):
    """The inputs of the allocation chart (TIP momentum, canary months, holdings, asset groups)
    for any backtest result, so the Backtest page can show the home page's chart for its settings."""
    months = result.returns.index if months is None else months
    regime = regime_series(result).loc[months]
    weights = result.executed_weights.loc[months]
    tip = [float(v) for v in regime["tip_momentum"]]
    return {
        "months": [m.strftime("%Y-%m") for m in months],
        "labels": [month_label(months[0] - pd.offsets.MonthEnd(1))] + [month_label(m) for m in months],
        "n_months": len(months),
        "tip": tip,
        "tip_nonpositive": [i for i, v in enumerate(tip) if v <= 0],
        "state": list(regime["state"]),
        "holdings": [{t: round(float(w), 4) for t, w in row.items() if w > 1e-9} for _, row in weights.iterrows()],
        "groups": [{"key": key, "colour": colour, "w": [float(weights.loc[m, tickers].sum()) for m in months]}
                   for key, tickers, colour in ASSET_GROUPS],
    }


def allocation_chart(result, months=None, copy=None):
    """The allocation frame (HTML document) for any backtest result."""
    c = copy or load_copy()
    return allocation_frame(allocation_data(result, months), c)


def landing_data(base, prices, race_returns, race_turnover, after):
    """All numbers the home page shows, as plain Python values (JSON-ready).

    base: baseline BacktestResult; prices: the baseline snapshot; race_returns /
    race_turnover: output of related.race(base); after: backtest on the latest
    snapshot with start 2023-03 (the period after publication).
    """
    months = base.returns.index
    table = metrics_table(base, config.BENCH_6040)
    regime = regime_series(base)
    dd_table = daily_drawdown_table(base)
    names = (config.HAA_NET, config.BENCH_6040, config.BENCH_SPY)
    series = {name: wealth_series(base.returns[name]) for name in names}

    weights = base.executed_weights.loc[months]
    holdings = [{t: round(float(w), 4) for t, w in row.items() if w > 1e-9} for _, row in weights.iterrows()]
    groups = [{"key": key, "colour": colour, "w": [float(weights.loc[m, tickers].sum()) for m in months]}
              for key, tickers, colour in ASSET_GROUPS]

    race_rows = {}
    for name in race_returns.columns:
        m = calc_metrics(race_returns[name], race_returns[config.BENCH_6040], base.rf)
        race_rows[name] = {"cagr": float(m["CAGR"]), "vol": float(m["Ann. volatility"]),
                           "sharpe": float(m["Sharpe ratio"]), "mdd": float(m["Max drawdown"]),
                           "turnover": race_turnover.get(name)}
    after_table = metrics_table(after, config.BENCH_6040)
    after_months = after.returns.loc[after.params.start:]
    tip = [float(v) for v in regime["tip_momentum"]]

    return {
        "months": [m.strftime("%Y-%m") for m in months],
        "labels": [month_label(base.signal_dates[0])] + [month_label(m) for m in months],
        "period": f"{months[0]:%b %Y} – {months[-1]:%b %Y}",
        "n_months": len(months),
        "start_label": month_label(base.signal_dates[0]),
        "kpis": {key: {"haa": float(table.loc[row, config.HAA_NET]), "b6040": float(table.loc[row, config.BENCH_6040]),
                       "spy": float(table.loc[row, config.BENCH_SPY])}
                 for key, row in (("cagr", "CAGR"), ("sharpe", "Sharpe ratio"), ("mdd", "Max drawdown"))},
        "wealth": series,
        "running": {name: running_metrics(base.returns[name], base.rf) for name in names},
        "crises": crisis_windows(months),
        "drawdown": {name: drawdowns(w) for name, w in series.items()},
        "daily_mdd": {name: float(dd_table.loc[name, "Daily data"]) for name in names},
        "tip": tip,
        "tip_nonpositive": [i for i, v in enumerate(tip) if v <= 0],
        "state": list(regime["state"]),
        "fired": [i for i, fired in enumerate(regime["canary_fired"]) if fired],
        "defensive_share": float((regime["state"] == "defensive").mean()),
        "holdings": holdings,
        "groups": groups,
        "ranking": ranking_months(base),
        "turnover": float(turnover_stats(base)["avg_annual_one_way_turnover"]),
        "race": {"wealth": {name: wealth_series(race_returns[name]) for name in race_returns.columns},
                 "rows": race_rows},
        "after": {
            "from": month_label(after_months.index[0]), "to": month_label(after_months.index[-1]),
            "n": len(after_months),
            "rows": {name: {"cagr": float(after_table.loc["CAGR", name]),
                            "sharpe": float(after_table.loc["Sharpe ratio", name]),
                            "mdd": float(after_table.loc["Max drawdown", name])}
                     for name in names},
        },
    }


# ---------- frames (iframes): shared head, then one builder per chart ----------

def frame(kind, body, data):
    """A complete HTML document for one chart frame: shared styles and script, plus its data."""
    css = FRAME_CSS.read_text(encoding="utf-8")
    js = FRAME_JS.read_text(encoding="utf-8")
    payload = json.dumps({"kind": kind, **data}, separators=(",", ":")).replace("</", "<\\/")
    fonts = "".join(f'<link rel="preload" href="app/static/fonts/{name}" as="font" type="font/woff2" crossorigin>'
                    for name in ("fraunces-latin-standard-normal.woff2", "hanken-grotesk-latin-wght-normal.woff2",
                                 "jetbrains-mono-latin-wght-normal.woff2"))
    return (f'<!doctype html><html lang="en" class="f-{kind}"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1"><meta name="color-scheme" content="dark">'
            f"{fonts}<style>{css}</style>"
            # decide about motion before anything is painted, so hidden start states never flash
            "<script>if(!matchMedia('(prefers-reduced-motion: reduce)').matches&&Element.prototype.animate)"
            "document.documentElement.classList.add('motion');</script></head>"
            f"<body>{body}<script>const DATA={payload};{js}</script></body></html>")


def _log_scale(values, pad=0.06):
    lo, hi = min(values) * (1 - pad), max(values) * (1 + pad)
    span = math.log(hi) - math.log(lo)
    return (lambda v: 100 - (math.log(v) - math.log(lo)) / span * 100), lo, hi


def _years(months, n, offset=0):
    """Year labels under a chart: every 2nd year, every 4th on phones."""
    out = []
    for i, m in enumerate(months):
        if m.endswith("-01"):
            year = int(m[:4])
            if year % 2:
                continue
            css = "yr" if year % 4 == 0 else "yr half"
            out.append(f'<span class="{css}" style="left:{_x(i + offset, n) / 10:.2f}%">{year}</span>')
    return f'<div class="years">{"".join(out)}</div>'


def _crises(crises, n, data_attr=False):
    """Crisis bands (SVG rects) and their labels (HTML, placed above the plot area)."""
    bands, labels = [], []
    for k, c in enumerate(crises):
        x0, x1 = _x(c["a"], n), _x(c["b"] + 1, n)
        extra = f' data-a="{c["a"]}"' if data_attr else ""
        bands.append(f'<rect class="band"{extra} x="{_f(x0)}" y="0" width="{_f(x1 - x0)}" height="100"/>')
        labels.append(f'<span class="clabel row{k % 2}"{extra} style="left:{x0 / 10:.2f}%">{esc(c["label"])}</span>')
    return "".join(bands), f'<div class="clabels">{"".join(labels)}</div>'


def _svg(content, css="layer"):
    return f'<svg class="{css}" viewBox="0 0 1000 100" preserveAspectRatio="none" aria-hidden="true">{content}</svg>'


def tribute_html(t):
    """The Warren Buffett tribute shown once per browser session before the hero playback.
    Hidden by default; the script opens it, and the playback waits until it is closed."""
    return f"""<div class="tribute" id="tribute" role="dialog" aria-modal="true" aria-labelledby="tribute-name" hidden>
  <div class="t-card">
    <p class="t-over">{esc(t['overline'])}</p>
    <h2 class="t-name" id="tribute-name">{esc(t['name'])}</h2>
    <p class="t-role">{esc(t['role'])}</p>
    <p class="t-body">{esc(t['body'])}</p>
    <blockquote class="t-quote"><p>“{esc(t['quote'])}”</p><cite>{esc(t['quote_source'])}</cite></blockquote>
    <p class="t-note">{esc(t['note'])}</p>
    <div class="t-foot"><span class="t-src">{esc(t['sources'])}</span>
      <button class="t-go" id="tribute-go" type="button">{esc(t['button'])} <span aria-hidden="true">→</span></button></div>
  </div>
</div>"""


def hero_frame(d, c):
    """The hero: static title and line, then the history playback of the growth-of-1 chart."""
    h, k, n = c["hero"], d["kpis"], d["n_months"]
    w = d["wealth"]
    y, lo, hi = _log_scale(w[config.HAA_NET] + w[config.BENCH_6040] + w[config.BENCH_SPY])
    grid = "".join(f'<line class="grid" x1="0" x2="1000" y1="{_f(y(v))}" y2="{_f(y(v))}"/>' for v in (1, 2, 4, 8) if lo < v < hi)
    ticks = "".join(f'<span class="tick" style="top:{y(v):.2f}%">×{v}</span>' for v in (1, 2, 4, 8) if lo < v < hi)
    bands, clabels = _crises(d["crises"], n, data_attr=True)
    lines = ""
    for name, css in ((config.BENCH_SPY, "spy"), (config.BENCH_6040, "b6040"), (config.HAA_NET, "haa")):
        lines += f'<path class="{css}" d="{path([(_x(i, n), y(v)) for i, v in enumerate(w[name])])}"/>'
    # end labels: the HAA readout stays at its line end; the other two make room around it
    ends = [y(w[config.HAA_NET][-1]), y(w[config.BENCH_6040][-1]), y(w[config.BENCH_SPY][-1])]
    placed = spread_labels(ends, 7, fixed=0)

    def kpi(key, label, value, sub):
        # the HTML holds the final (prospectus) values; the playback counts towards them
        return (f'<div class="kpi" data-m="{key}"><span class="k">{esc(label)}</span><b class="v">{value}</b>'
                f'<span class="vs">{sub}</span></div>')

    def compare(b6040, spy):
        return h["kpi_compare"].format(b6040=f'<i class="c6040">{b6040}</i>', spy=f'<i class="cspy">{spy}</i>')

    kpis = (kpi("cagr", h["kpi_cagr"], pct(k["cagr"]["haa"]), compare(pct(k["cagr"]["b6040"]), pct(k["cagr"]["spy"])))
            + kpi("sharpe", h["kpi_sharpe"], f"{k['sharpe']['haa']:.2f}",
                  compare(f"{k['sharpe']['b6040']:.2f}", f"{k['sharpe']['spy']:.2f}"))
            + kpi("mdd", h["kpi_mdd"], pct(k["mdd"]["haa"]), compare(pct(k["mdd"]["b6040"]), pct(k["mdd"]["spy"]))))
    caption = h["kpi_caption"].format(start=d["labels"][1], end=f'<span id="kpi-to">{esc(d["labels"][-1])}</span>')
    kpis = f'<div class="kpis"><p class="kcap">{caption}</p><div class="krow">{kpis}</div></div>'
    final = f"HAA ×{w[config.HAA_NET][-1]:.2f}"          # like the end labels of SPY and 60/40
    body = f"""
<main class="hero">
  <header class="hero-top">
    <div class="intro">
      <p class="kicker">{esc(h['kicker'].format(period=d['period']))}</p>
      <h1 class="title">{esc(h['title'])}</h1>
      <p class="subtitle">{esc(h['subtitle'])}</p>
      <p class="desc">{esc(h['descriptor'])}</p>
    </div>
    {kpis}
  </header>
  <section class="chart" aria-label="{esc(h['chart_label'])}">
    <div class="legend"><span><i class="sw haa"></i>{esc(h['legend_haa'])}</span><span><i class="sw b6040"></i>{esc(h['legend_6040'])}</span>
      <span><i class="sw spy"></i>{esc(h['legend_spy'])}</span><span class="muted">{esc(h['chart_label'])}</span>
      <button class="skip" id="skip" type="button">{esc(h['skip'])}</button></div>
    <div class="plot" id="plot">
      {clabels}
      {_svg(grid + bands)}
      <div class="lines" id="lines">{_svg(lines, "layer series")}</div>
      <div class="ticks">{ticks}</div>
      <div class="pen" id="pen" style="--x:100%;--y:{ends[0]:.2f}%"><i class="dot"></i><span class="readout" id="readout">{esc(final)}</span></div>
      <span class="endlab b6040" style="top:{placed[1]:.2f}%">60/40 ×{w[config.BENCH_6040][-1]:.2f}</span>
      <span class="endlab spy" style="top:{placed[2]:.2f}%">SPY ×{w[config.BENCH_SPY][-1]:.2f}</span>
      {_years(d['months'], n, offset=1)}
    </div>
  </section>
  <footer class="foot"><button class="replay" id="replay" type="button">{esc(h['replay'])}</button>
    <span class="next">{esc(h['next'])} ↓</span></footer>
</main>
{tribute_html(c["tribute"])}"""
    run = d["running"]
    crisis_months = sorted({i for c in d["crises"] for i in range(c["a"], c["b"] + 1)})
    data = {"haa": w[config.HAA_NET], "labels": d["labels"], "n": n, "lo": lo, "hi": hi,
            "run": {"haa": run[config.HAA_NET], "b6040": run[config.BENCH_6040], "spy": run[config.BENCH_SPY]},
            "slow": crisis_months}
    return frame("hero", body, data)


def drawdowns_frame(d, c):
    t, n = c["drawdowns"], d["n_months"]
    names = [(config.BENCH_SPY, "spy", t["legend_spy"]), (config.BENCH_6040, "b6040", t["legend_6040"]),
             (config.HAA_NET, "haa", t["legend_haa"])]
    floor = min(min(d["drawdown"][name]) for name, _, _ in names) * 1.08
    levels = [v for v in (0, -0.1, -0.2, -0.3, -0.4) if v > floor]

    def y(v):                                         # 0 at the top, the deepest fall near the bottom
        return v / floor * 100

    grid = "".join(f'<line class="grid{" zero" if v == 0 else ""}" x1="0" x2="1000" y1="{_f(y(v))}" y2="{_f(y(v))}"/>'
                   for v in levels)
    ticks = "".join(f'<span class="tick" style="top:{y(v):.2f}%">{pct(v, 0)}</span>' for v in levels)
    bands, clabels = _crises(d["crises"], n)
    areas = ""
    for name, css, _ in names:
        values = d["drawdown"][name]
        pts = [(_x(i, n), y(v)) for i, v in enumerate(values)]
        areas += f'<path class="stroke {css}" d="{path(pts)}"/>'      # lines only, as on the Backtest page
    legend = "".join(f'<span><i class="sw {css}"></i>{esc(label)}</span>' for _, css, label in names)
    body = f"""
<div class="panel">
  <div class="legend">{legend}</div>
  <div class="plot tall">{clabels}{_svg(grid + bands)}<div class="wipe">{_svg(areas, "layer series")}</div>
    <div class="ticks">{ticks}</div>{_years(d['months'], n, offset=1)}</div>
</div>"""
    return frame("drawdowns", body, {})


def allocation_frame(d, c):
    t, n = c["allocation"], d["n_months"]
    tip = d["tip"]
    limit = max(abs(v) for v in tip) * 1.1

    def ty(v):
        return 50 - v / limit * 50

    shade = "".join(f'<rect class="def" x="{_f(_x(i, n))}" y="0" width="{_f(1000 / n + 0.2)}" height="100"/>'
                    for i in d["tip_nonpositive"])
    tip_svg = (shade + '<line class="zero" x1="0" x2="1000" y1="50" y2="50"/>'
               + f'<path class="tip" d="{path([(_x(i + 0.5, n), ty(v)) for i, v in enumerate(tip)])}"/>')
    tip_ticks = "".join(f'<span class="tick" style="top:{ty(v):.2f}%">{pct(v, 0, sign=v != 0)}</span>'
                        for v in (-0.05, 0, 0.05) if abs(v) < limit)
    canary = "".join(f'<rect x="{_f(_x(i, n))}" y="0" width="{_f(1000 / n + 0.2)}" height="100"/>' for i in d["tip_nonpositive"])
    # stacked area in monthly steps: each group fills the band between the running totals
    areas, below = "", [0.0] * n
    for g in d["groups"]:
        above = [b + w for b, w in zip(below, g["w"])]
        top = []
        for i, v in enumerate(above):
            top += [(_x(i, n), 100 - v * 100), (_x(i + 1, n), 100 - v * 100)]
        bottom = []
        for i in reversed(range(n)):
            bottom += [(_x(i + 1, n), 100 - below[i] * 100), (_x(i, n), 100 - below[i] * 100)]
        areas += f'<path class="area" style="fill:{g["colour"]}" d="{path(top + bottom)} Z"/>'
        below = above
    legend = "".join(f'<span><i class="sw box" style="background:{g["colour"]}"></i>{esc(t[g["key"]])}</span>' for g in d["groups"])
    body = f"""
<div class="panel">
  <div class="readout-box" id="readout" aria-live="polite"><b id="r-month">{esc(d['labels'][-1])}</b>
    <span id="r-tip"></span><span id="r-state"></span><div class="r-weights" id="r-weights"></div></div>
  <div class="charts" id="charts" tabindex="0" aria-label="{esc(t['hint'])}">
    <div class="sub">{esc(t['tip_label'])}</div>
    <div class="plot tip-plot">{_svg(tip_svg)}<div class="ticks">{tip_ticks}</div></div>
    <div class="sub">{esc(t['canary_label'])}</div>
    <div class="plot canary-row">{_svg(canary, "layer canary")}</div>
    <div class="sub">{esc(t['area_label'])}</div>
    <div class="plot area-plot">{_svg(areas)}{_years(d['months'], n)}</div>
    <div class="cursor-wrap" aria-hidden="true"><i class="cursor" id="cursor"></i></div>
  </div>
  <div class="legend below">{legend}<span class="hint">{esc(t['hint'])}</span></div>
</div>"""
    data = {"labels": d["labels"][1:], "tip": tip, "holdings": d["holdings"], "state": d["state"], "n": n,
            "text": {"tip": t["readout_tip"], "def": t["readout_defensive"], "off": t["readout_offensive"]}}
    return frame("allocation", body, data)


def ranking_frame(d, c):
    t = c["ranking"]
    months = d["ranking"]
    limit = max(abs(r["m"]) for m in months for r in m["rows"]) * 1.05
    last = months[-1]
    rows = ""
    for rank, r in enumerate(last["rows"]):
        css = "row" + (" top" if r["top"] else "") + (" weak" if r["weak"] else "")
        tag = t["replaced"].format(asset=last["shelter"]) if r["weak"] else (t["held"] if r["top"] else "")
        side = "pos" if r["m"] > 0 else "neg"
        rows += (f'<div class="{css}" data-t="{r["t"]}" style="--rank:{rank}"><span class="t">{r["t"]}</span>'
                 f'<span class="bar-wrap"><span class="bar {side}" style="--s:{abs(r["m"]) / limit:.4f}"></span></span>'
                 f'<span class="m">{pct(r["m"], 1, sign=True)}</span><span class="tag">{esc(tag)}</span></div>')
    weights = ", ".join(f"{tk} {w:.0%}" for tk, w in sorted(last["weights"].items(), key=lambda kv: -kv[1]))
    steps = "".join(f'<button type="button" class="step{" on" if k == len(months) - 1 else ""}" data-k="{k}" '
                    f'aria-pressed="{str(k == len(months) - 1).lower()}">{esc(m["label"])}</button>'
                    for k, m in enumerate(months))
    body = f"""
<div class="panel fade">
  <div class="rank-head"><b class="month" id="month">{esc(last['label'])}</b>
    <span class="tipline" id="tipline">{esc(t['tip'].format(value=pct(last['tip'], 1, sign=True)))}</span></div>
  <div class="rows" id="rows">{rows}</div>
  <p class="weights" id="weights">{esc(t['weights'].format(list=weights))}</p>
  <div class="steps" role="group" aria-label="{esc(t['months_label'])}">{steps}</div>
</div>"""
    data = {"months": months, "limit": limit,
            "text": {"held": t["held"], "replaced": t["replaced"], "tip": t["tip"], "weights": t["weights"]}}
    return frame("ranking", body, data)


def tree_frame(c):
    t = c["origins"]
    nodes = t["tree_nodes"]
    edges, labels = [], []
    for i, ((a, b), label) in enumerate(zip(FAMILY_EDGES, t["tree_edges"])):
        (ax, ay), (bx, by) = FAMILY_NODES[a], FAMILY_NODES[b]
        if ax == bx:                                  # stacked boxes: a straight vertical arrow
            x = ax + BOX_W / 2
            d = f"M{x} {ay + BOX_H + 2} L{x} {by - 8}"
            lx, ly, anchor = x + 12, (ay + BOX_H + by) / 2 + 4, "start"
        else:                                         # next column: a curve through the gap
            x1, y1, x2, y2 = ax + BOX_W, ay + BOX_H / 2, bx, by + BOX_H / 2
            mid = (x1 + x2) / 2
            d = f"M{x1 + 2} {y1} C{mid} {y1} {mid} {y2} {x2 - 8} {y2}"
            lx, ly, anchor = mid, (y1 + y2) / 2 + 4, "middle"
        edges.append(f'<path class="edge" style="--k:{i}" d="{d}" marker-end="url(#arrow)"/>')
        width = len(label) * 6.1 + 16
        left = lx - width / 2 if anchor == "middle" else lx - 8
        labels.append(f'<g class="elabel"><rect x="{left:.1f}" y="{ly - 13:.1f}" width="{width:.1f}" height="19" rx="9.5"/>'
                      f'<text x="{lx}" y="{ly}" text-anchor="{anchor}">{esc(label)}</text></g>')
    boxes = "".join(f'<g class="node{" accent" if k == len(nodes) - 1 else ""}"><rect x="{x}" y="{y}" width="{BOX_W}" height="{BOX_H}" rx="12"/>'
                    f'<text x="{x + 16}" y="{y + 28}" class="t">{esc(node["title"])}</text>'
                    f'<text x="{x + 16}" y="{y + 48}" class="s">{esc(node["sub"])}</text></g>'
                    for k, (node, (x, y)) in enumerate(zip(nodes, FAMILY_NODES)))
    listing = "".join(f"<li><b>{esc(node['title'])}</b><span>{esc(node['sub'])}</span></li>" for node in nodes)
    body = (f'<div class="panel"><svg class="tree" viewBox="0 0 960 350" role="img" aria-label="{esc(t["tree_title"])}">'
            f'<defs><marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto">'
            f'<path d="M0 0 L10 5 L0 10 z" fill="#6b7886"/></marker></defs>{"".join(edges)}{boxes}{"".join(labels)}</svg>'
            f'<ol class="tree-list">{listing}</ol></div>')
    return frame("tree", body, {})


def race_frame(d, c):
    race = d["race"]
    names = [s for s in RACE_SERIES if s[0] in race["wealth"]]
    n = len(next(iter(race["wealth"].values()))) - 1
    hi = max(max(race["wealth"][s[0]]) for s in names) * 1.04
    lo = min(min(race["wealth"][s[0]]) for s in names) * 0.96

    def y(v):
        return 100 - (v - lo) / (hi - lo) * 100

    grid_values = list(range(math.ceil(lo), int(hi) + 1, 2 if hi - lo > 6 else 1))
    grid = "".join(f'<line class="grid" x1="0" x2="1000" y1="{_f(y(v))}" y2="{_f(y(v))}"/>' for v in grid_values)
    ticks = "".join(f'<span class="tick" style="top:{y(v):.2f}%">{v:.0f}</span>' for v in grid_values)
    layers = ""
    for k, (name, _, colour, width, dash) in enumerate(names):
        line = f'<path d="{path([(_x(i, n), y(v)) for i, v in enumerate(race["wealth"][name])])}" stroke="{colour}" stroke-width="{width}" stroke-dasharray="{dash}"/>'
        layers += f'<div class="wipe" style="--k:{k}">{_svg(line, "layer series")}</div>'
    ends = [race["wealth"][s[0]][-1] for s in names]
    placed = spread_labels([y(v) for v in ends], 7)
    end_labels = "".join(f'<span class="endlab" style="top:{p:.2f}%;color:{s[2]}">{esc(s[1])} {v:.2f}</span>'
                         for s, v, p in zip(names, ends, placed))
    legend = "".join(f'<span><i class="sw line{" dash" if s[4] else ""}" style="--c:{s[2]}"></i>{esc(s[1])}</span>' for s in names)
    body = f"""
<div class="panel">
  <div class="legend">{legend}</div>
  <div class="plot tall ends-right">{_svg(grid)}{layers}<div class="ticks">{ticks}</div>{end_labels}{_years(d['months'], n, offset=1)}</div>
</div>"""
    return frame("race", body, {})


# ---------- text blocks (plain HTML in the page) ----------

def section_head(t, **values):
    return (f'<div class="home-head"><p class="home-no">{esc(t["number"])}</p><h2 class="home-h2">{esc(t["title"])}</h2>'
            f'<p class="home-lede">{fill(t["lede"], **values)}</p></div>')


def drawdown_numbers(d, c):
    t = c["drawdowns"]
    k = d["kpis"]["mdd"]
    items = [(t["big_spy"], k["spy"], d["daily_mdd"][config.BENCH_SPY], "warm"),
             (t["big_6040"], k["b6040"], d["daily_mdd"][config.BENCH_6040], "cool"),
             (t["big_haa"], k["haa"], d["daily_mdd"][config.HAA_NET], "accent")]
    cells = "".join(f'<div class="home-big {css}"><span>{esc(label)}</span><b>{pct(v)}</b><em>{esc(t["daily"].format(value=pct(dv)))}</em></div>'
                    for label, v, dv, css in items)
    return f'<div class="home-bigs">{cells}</div><p class="home-note">{fill(t["note"])}</p>'


def timeline_html(c):
    t = c["origins"]
    cols = "".join(f'<li class="tl-col{" haa" if item["short"] == "HAA" else ""}"><span class="tl-year">{esc(item["year"])}</span>'
                   f'<span class="tl-rule"><i></i></span><b class="tl-short">{esc(item["short"])}</b>'
                   f'<span class="tl-name">{esc(item["name"])}</span><span class="tl-text">{esc(item["text"])}{ref_links(item["refs"])}</span></li>'
                   for item in t["timeline"])
    return f'<ol class="tl">{cols}</ol><p class="home-note">{fill(t["timeline_note"])}</p>'


def relatives_html(d, c):
    t = c["origins"]
    head = "".join(f"<th>{esc(h)}</th>" for h in t["relatives_head"])
    rows = ""
    for r in t["relatives"]:
        css = ' class="hl"' if r["name"] == "HAA-Balanced" else ""
        cells = [r["name"], r["signal"], r["holds"], r["cash"], r["drawback"].format(turnover=f"{d['turnover']:.0%}")]
        rows += f"<tr{css}>" + "".join(f"<td>{esc(x)}</td>" for x in cells) + "</tr>"
    return (f'<h3 class="home-h3">{esc(t["relatives_title"])}</h3><div class="home-table"><table class="text"><thead><tr>{head}</tr></thead>'
            f'<tbody>{rows}</tbody></table></div><p class="home-note">{fill(t["relatives_note"])}</p>')


def race_table_html(d, c):
    t = c["race"]
    head = "".join(f"<th>{esc(h)}</th>" for h in t["head"])
    rows = ""
    for name, label, colour, _, _ in reversed([s for s in RACE_SERIES if s[0] in d["race"]["rows"]]):
        r = d["race"]["rows"][name]
        turnover = "–" if r["turnover"] is None else f"{r['turnover']:.0%}"
        css = ' class="hl"' if name == config.HAA_NET else ""
        rows += (f'<tr{css}><td><i class="home-sw" style="background:{colour}"></i>{esc(label)}</td><td>{pct(r["cagr"])}</td>'
                 f'<td>{pct(r["vol"])}</td><td>{r["sharpe"]:.2f}</td><td>{pct(r["mdd"])}</td><td>{turnover}</td></tr>')
    return (f'<div class="home-table"><table class="num"><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div>'
            f'<p class="home-note">{fill(t["note"])}</p><p class="home-note">{fill(t["note_2"])}</p>')


def results_html(d, c):
    t = c["results"]
    head = "".join(f"<th>{esc(h)}</th>" for h in t["head"])
    rows = "".join(f'<tr><td>{esc(r["source"])}{ref_links(r["refs"])}</td><td>{esc(r["data"])}</td><td>{esc(r["period"])}</td>'
                   f'<td>{esc(r["cagr"])}</td><td>{esc(r["sharpe"])}</td><td>{esc(r["mdd"])}</td></tr>' for r in t["rows"])
    note = fill(t["note"], mdd_monthly=pct(d["kpis"]["mdd"]["haa"], 1), mdd_daily=pct(d["daily_mdd"][config.HAA_NET], 1))
    a = d["after"]
    board = ""
    for name, key, css in ((config.HAA_NET, "since_haa", "accent"), (config.BENCH_6040, "since_6040", "cool"),
                           (config.BENCH_SPY, "since_spy", "warm")):
        r = a["rows"][name]
        line = t["since_line"].format(sharpe=f"{r['sharpe']:.2f}", mdd=pct(r["mdd"], 1))
        board += f'<div class="home-big {css}"><span>{esc(t[key])}</span><b>{pct(r["cagr"], 1)}</b><em>{esc(line)}</em></div>'
    return (f'<div class="home-table"><table class="text"><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div>'
            f'<p class="home-note">{note}</p>'
            f'<h3 class="home-h3">{esc(t["since_title"].format(**{"from": a["from"], "to": a["to"]}))}</h3>'
            f'<p class="home-lede small">{fill(t["since_lede"], n=a["n"])}</p>'
            f'<span class="home-computed">{esc(c["race"]["computed"])}</span>'
            f'<div class="home-bigs">{board}</div><p class="home-note">{fill(t["since_note"])}</p>')


def sources_html(c):
    items = "".join(f'<li id="src-{i}">{esc(s["text"])} <a href="{esc(s["url"])}" target="_blank" rel="noopener">{esc(s["url"])}</a></li>'
                    for i, s in enumerate(c["sources"], start=1))
    return f'<h3 class="home-h3">{esc(c["end"]["sources_title"])}</h3><ol class="home-sources">{items}</ol>'


def build(base, prices, race_returns, race_turnover, after, copy=None):
    """Everything the home page renders, in order: frames (HTML documents) and text blocks."""
    c = copy or load_copy()
    d = landing_data(base, prices, race_returns, race_turnover, after)
    first, last = d["ranking"][0]["label"], d["ranking"][-1]["label"]
    return {
        "data": d,
        "hero": hero_frame(d, c),
        "drawdowns_head": section_head(c["drawdowns"], period=d["period"]),
        "drawdowns": drawdowns_frame(d, c),
        "drawdowns_after": drawdown_numbers(d, c),
        "allocation_head": section_head(c["allocation"], n_def=len(d["tip_nonpositive"]), n=d["n_months"]),
        "allocation": allocation_frame(d, c),
        "ranking_head": section_head(c["ranking"], first=first, last=last),
        "ranking": ranking_frame(d, c),
        "origins_head": section_head(c["origins"]),
        "timeline": timeline_html(c),
        "tree_head": (f'<h3 class="home-h3">{esc(c["origins"]["tree_title"])}</h3>'
                      f'<p class="home-note">{fill(c["origins"]["tree_note"])}</p>'),
        "tree": tree_frame(c),
        "relatives": relatives_html(d, c),
        "race_head": section_head(c["race"], start=d["start_label"]) + f'<span class="home-computed">{esc(c["race"]["computed"])}</span>',
        "race": race_frame(d, c),
        "race_after": race_table_html(d, c),
        "results_head": section_head(c["results"]),
        "results": results_html(d, c),
        "end": c["end"],
        "sources": sources_html(c),
    }
