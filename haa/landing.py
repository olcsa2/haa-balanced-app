"""Data and static HTML for the home page (cover, intro and scroll story).

Everything drawn on the home page comes from the engine:
- the prospectus baseline backtest (run_backtest with baseline Params),
- the like-for-like race with GEM and GTAA-5 (haa/related.py),
- the backtest from March 2023 on the latest snapshot (after publication).

The page is built in its final state here, in Python: every chart is an SVG
with real coordinates and every number is already in the HTML. The JavaScript
in assets/landing.html only animates from that state (and does nothing under
prefers-reduced-motion), so the page still reads correctly if the script fails.

Charts use a 1000-unit wide viewBox stretched to the box (preserveAspectRatio
"none"); lines keep their width with vector-effect: non-scaling-stroke. Text is
never inside a stretched SVG: labels are HTML placed at percentages, so they
stay readable on a phone.
"""

import html
import json
import math

import pandas as pd

from haa import config
from haa.metrics import calc_metrics, daily_drawdown_table, metrics_table, regime_series, turnover_stats

TEMPLATE_FILE = config.BASELINE_FILE.parent.parent / "assets" / "landing.html"

# ---------- verified sources (re-checked on Crossref and the linked pages) ----------

SOURCES = [
    ("Keller, W.J. and Keuning, J.W. (2023). Dual and Canary Momentum with Rising Yields/Inflation: "
     "Hybrid Asset Allocation (HAA). SSRN 4346906.", "https://doi.org/10.2139/ssrn.4346906"),
    ("TrendXplorer (2023). Introducing Hybrid Asset Allocation (HAA). Blog post, February 2023.",
     "https://indexswingtrader.blogspot.com/2023/02/introducing-hybrid-asset-allocation-haa.html"),
    ("Keller, W.J. and van Putten, H. (2012). Generalized Momentum and Flexible Asset Allocation (FAA): "
     "An Heuristic Approach. SSRN 2193735.", "https://doi.org/10.2139/ssrn.2193735"),
    ("Keller, W.J. and Keuning, J.W. (2016). Protective Asset Allocation (PAA): A Simple Momentum-Based "
     "Alternative for Term Deposits. SSRN 2759734.", "https://doi.org/10.2139/ssrn.2759734"),
    ("CXO Advisory. Dual Momentum with Multi-market Breadth Crash Protection (summary of PAA).",
     "https://www.cxoadvisory.com/?p=28414"),
    ("Keller, W.J. and Keuning, J.W. (2017). Breadth Momentum and Vigilant Asset Allocation (VAA): "
     "Winning More by Losing Less. SSRN 3002624.", "https://doi.org/10.2139/ssrn.3002624"),
    ("TrendXplorer (2017). Breadth Momentum and Vigilant Asset Allocation (VAA). Blog post.",
     "https://indexswingtrader.blogspot.com/2017/07/breadth-momentum-and-vigilant-asset.html"),
    ("Keller, W.J. and Keuning, J.W. (2018). Breadth Momentum and the Canary Universe: Defensive Asset "
     "Allocation (DAA). SSRN 3212862.", "https://doi.org/10.2139/ssrn.3212862"),
    ("TrendXplorer (2018). Announcing Defensive Asset Allocation (DAA). Blog post.",
     "https://indexswingtrader.blogspot.com/2018/07/announcing-defensive-asset-allocation.html"),
    ("Keller, W.J. (2019). Growth-Trend Timing and 60-40 Variations: Lethargic Asset Allocation (LAA). "
     "SSRN 3498092.", "https://doi.org/10.2139/ssrn.3498092"),
    ("CXO Advisory (2021). Combining an All Weather Portfolio, Crash Protection and Unemployment Trend "
     "(summary of LAA).",
     "https://www.cxoadvisory.com/strategic-allocation/combining-an-all-weather-portfolio-crash-protection-and-unemployment-trend/"),
    ("Keller, W.J. (2022). Relative and Absolute Momentum in Times of Rising/Low Yields: Bold Asset "
     "Allocation (BAA). SSRN 4166845.", "https://doi.org/10.2139/ssrn.4166845"),
    ("Jegadeesh, N. and Titman, S. (1993). Returns to Buying Winners and Selling Losers: Implications for "
     "Stock Market Efficiency. Journal of Finance 48(1), 65–91.",
     "https://doi.org/10.1111/j.1540-6261.1993.tb04702.x"),
    ("Moskowitz, T.J., Ooi, Y.H. and Pedersen, L.H. (2012). Time series momentum. Journal of Financial "
     "Economics 104(2), 228–250.", "https://doi.org/10.1016/j.jfineco.2011.11.003"),
    ("Faber, M.T. (2007). A Quantitative Approach to Tactical Asset Allocation. Journal of Wealth "
     "Management 9(4), 69–79.", "https://doi.org/10.3905/jwm.2007.674809"),
    ("CXO Advisory (2013). Asset Allocation Based on Trends Defined by Moving Averages (summary of "
     "Faber's February 2013 update).", "https://www.cxoadvisory.com/?p=1115"),
    ("Antonacci, G. (2012). Risk Premia Harvesting Through Dual Momentum. SSRN 2042750.",
     "https://doi.org/10.2139/ssrn.2042750"),
    ("TrendXplorer (2016). Prospecting Dual Momentum with GEM. Blog post.",
     "https://indexswingtrader.blogspot.com/2016/10/prospecting-dual-momentum-with-gem.html"),
    ("QuantConnect. HAA-Balanced replication A (embedded backtest, start 1 Jan 2009).",
     "https://www.quantconnect.com/terminal/cache/embedded_backtest_a19a59ed5b74553a01b491a5ff04f2df.html"),
    ("QuantConnect. HAA-Balanced replication B (embedded backtest, start 1 Jan 2008).",
     "https://www.quantconnect.com/terminal/cache/embedded_backtest_0e52000227f0fdf6a1a5f88c316f262d.html"),
    ("QuantConnect forum. Hybrid Asset Allocation (discussion of the replications).",
     "https://www.quantconnect.com/forum/discussion/14842/hybrid-asset-allocation/"),
    ("McLean, R.D. and Pontiff, J. (2016). Does Academic Research Destroy Stock Return Predictability? "
     "Journal of Finance 71(1), 5–32.", "https://doi.org/10.1111/jofi.12365"),
]

TIMELINE = [
    ("2012", "FAA", "Flexible Asset Allocation", "Adds absolute, volatility and correlation momentum to "
     "relative momentum.", (3,)),
    ("2016", "PAA", "Protective Asset Allocation", "The safe share rises with the number of risky assets "
     "with non-positive momentum.", (4, 5)),
    ("2017", "VAA", "Vigilant Asset Allocation", "Breadth momentum: the cash fraction grows with the number "
     "of “bad” assets.", (6, 7)),
    ("2018", "DAA", "Defensive Asset Allocation", "A separate canary universe decides the move to safety.",
     (8, 9)),
    ("2019", "LAA", "Lethargic Asset Allocation", "Times a 60/40-style mix with the trend in US "
     "unemployment.", (10, 11)),
    ("2022", "BAA", "Bold Asset Allocation", "Slow relative and fast absolute momentum with canary crash "
     "protection; about 60% of the time defensive.", (12,)),
    ("2023", "HAA", "Hybrid Asset Allocation", "One canary, TIP, plus dual momentum; cash fractions about "
     "half of BAA's.", (1,)),
]

# Family tree: boxes in a 960 x 350 viewBox (this SVG keeps its aspect ratio)
FAMILY_NODES = [
    ("jt", 10, 20, "Cross-sectional momentum", "Jegadeesh & Titman, 1993"),
    ("mop", 10, 148, "Time-series momentum", "Moskowitz, Ooi & Pedersen, 2012"),
    ("faber", 10, 276, "Trend-following allocation", "Faber, 2007"),
    ("dual", 370, 84, "Dual momentum", "Antonacci, 2012"),
    ("keller", 370, 252, "Breadth and canary models", "Keller et al., PAA 2016 – BAA 2022"),
    ("haa", 730, 168, "Hybrid Asset Allocation", "Keller & Keuning, 2023"),
]
FAMILY_EDGES = [
    ("jt", "dual", "relative momentum"),
    ("mop", "dual", "absolute filter"),
    ("faber", "keller", "switch to safety"),
    ("dual", "keller", "dual momentum core"),
    ("keller", "haa", "canary assets"),
    ("dual", "haa", "top 4 + filter"),
]
BOX_W, BOX_H = 220, 64

# Published and replicated results (QuantConnect statistics read from the linked pages)
PUBLISHED = [
    ("Keller &amp; Keuning (2023)", "Monthly; ETF data extended with indices; hypothetical, costs disregarded",
     "50+ years", "not shown", "not shown", "not shown", (1, 2)),
    ("QuantConnect replication A", "Minute data; trades 30 min after the open on the first trading day of "
     "the month; fees", "From 1 Jan 2009", "9.39%", "0.65", "26.7%", (19,)),
    ("QuantConnect replication B", "As A, but weak top-4 slots go to BIL only", "From 1 Jan 2008",
     "7.62%", "0.56", "26.7%", (20,)),
]

CRISIS_LABELS = {
    "GFC (partial): Aug 2008 - Mar 2009": "GFC 2008",
    "COVID: Feb - Apr 2020": "COVID 2020",
    "Inflation/rates: Jan - Dec 2022": "Rates 2022",
}
ASSET_GROUPS = [
    # name, tickers, colour (DESIGN.md: equities blue, real assets earth, Treasuries teal, cash grey)
    ("Equities", ["SPY", "IWM", "VEA", "VWO"], "#5f8fcc"),
    ("Real assets", ["VNQ", "DBC"], "#a98463"),
    ("Treasuries", ["IEF", "TLT"], "#3fb6a8"),
    ("Cash", ["BIL"], "#6b7680"),
]
RACE_SERIES = [
    # name, label, colour, width, dash (dashes keep lines apart without colour)
    (config.BENCH_SPY, "SPY", "#c98f6b", 1.6, ""),
    (config.BENCH_6040, "60/40", "#8fb3d9", 1.6, ""),
    ("GTAA-5", "GTAA-5", "#9fb7a3", 1.8, "2 4"),
    ("GEM", "GEM", "#b5a8d6", 1.8, "7 5"),
    (config.HAA_NET, "HAA (net)", "#f2c94c", 3.0, ""),
]


# ---------- small helpers ----------

def esc(text):
    return html.escape(str(text))


def pct(value, decimals=2, sign=False):
    """Percent text with a real minus sign, e.g. -9.32 -> '−9.32%'."""
    text = f"{value * 100:+.{decimals}f}%" if sign else f"{value * 100:.{decimals}f}%"
    return text.replace("-", "−")


def ref(*numbers):
    links = ",".join(f'<a href="#src-{n}">{n}</a>' for n in numbers)
    return f"<sup>{links}</sup>"


def _f(v):
    """Short number for SVG coordinates."""
    return f"{v:.2f}".rstrip("0").rstrip(".")


def path(points):
    """SVG path through (x, y) points."""
    return "M" + " L".join(f"{_f(x)} {_f(y)}" for x, y in points)


def spread_labels(positions, min_gap):
    """Move label positions (0-100 %, top to bottom) apart so no two are closer than min_gap.

    Keeps the order, pushes overlapping labels down, then pulls the whole group
    back up if the last one fell off the bottom.
    """
    order = sorted(range(len(positions)), key=lambda i: positions[i])
    placed = {}
    previous = None
    for i in order:
        y = positions[i] if previous is None else max(positions[i], previous + min_gap)
        placed[i] = y
        previous = y
    overflow = max(0.0, previous - 100) if previous is not None else 0
    return [placed[i] - overflow for i in range(len(positions))]


def month_label(ts):
    return f"{ts:%b %Y}"


# ---------- data from the engine ----------

def wealth_series(returns):
    """Growth of 1 including the starting 1.0 (index 0) as a plain list."""
    return [1.0] + list((1 + returns).cumprod())


def drawdowns(wealth):
    """Drawdown after each month-end (index 0 = start)."""
    out, peak = [], -math.inf
    for value in wealth:
        peak = max(peak, value)
        out.append(value / peak - 1)
    return out


def crisis_windows(months):
    """Index range (first, last month) of each crisis window in the return months."""
    labels = [m.strftime("%Y-%m") for m in months]
    windows = []
    for name, (start, end) in config.CRISES.items():
        inside = [i for i, m in enumerate(labels) if start <= m <= end]
        if inside:
            windows.append({"label": CRISIS_LABELS.get(name, name), "a": inside[0], "b": inside[-1]})
    return windows


def spy_candles(result):
    """Monthly candles of SPY growth of 1: open = previous month-end, close = month-end,
    high/low = extremes of the daily closes in between."""
    daily = result.daily_wealth[config.BENCH_SPY]
    candles = []
    for _, period in result.periods.iterrows():
        window = daily.loc[period["start"]:period["end"]]
        candles.append((float(window.iloc[0]), float(window.max()), float(window.min()), float(window.iloc[-1])))
    return candles


def ranking_months(result, count=5):
    """Consecutive month-ends that show the ranking well, with their real momentum and weights.

    Among windows of `count` signal dates where the canary stays off, pick the
    one with the most changes in the top-4 set, with a bonus when a top-4 asset
    has non-positive momentum (its slot then goes to shelter).
    """
    dates = list(result.signal_dates[:-1])          # dates whose weights earn a month in the backtest
    params = result.params

    def snapshot(date):
        mom = result.momentum.loc[date]
        ranked = sorted(config.OFFENSIVE, key=lambda t: -mom[t])     # stable: ties keep universe order
        top = ranked[:params.top_n]
        return mom, ranked, top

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
        shelter = max(config.DEFENSIVE, key=lambda t: mom[t])
        weights = result.target_weights.loc[date]
        months.append({
            "date": date.strftime("%Y-%m-%d"),
            "label": month_label(date),
            "tip": float(mom[config.CANARY]),
            "shelter": shelter,
            "rows": [{"t": t, "m": float(mom[t]), "top": t in top, "weak": bool(t in top and mom[t] <= 0)}
                     for t in ranked],
            "weights": {t: float(w) for t, w in weights.items() if w > 1e-9},
        })
    return months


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

    series = {name: wealth_series(base.returns[name]) for name in (config.HAA_NET, config.BENCH_6040, config.BENCH_SPY)}
    groups = []
    for name, tickers, colour in ASSET_GROUPS:
        groups.append({"name": name, "colour": colour,
                       "w": [float(base.executed_weights.loc[m, tickers].sum()) for m in months]})

    race_wealth = {name: wealth_series(race_returns[name]) for name in race_returns.columns}
    race_rows = {}
    for name in race_returns.columns:
        m = calc_metrics(race_returns[name], race_returns[config.BENCH_6040], base.rf)
        race_rows[name] = {"cagr": float(m["CAGR"]), "vol": float(m["Ann. volatility"]),
                           "sharpe": float(m["Sharpe ratio"]), "mdd": float(m["Max drawdown"]),
                           "turnover": race_turnover.get(name)}

    after_table = metrics_table(after, config.BENCH_6040)
    after_months = after.returns.loc[after.params.start:]

    return {
        "months": [m.strftime("%Y-%m") for m in months],
        "period": f"{months[0]:%b %Y} – {months[-1]:%b %Y}",
        "n_months": len(months),
        "start_label": month_label(base.signal_dates[0]),
        "kpis": {key: {"haa": float(table.loc[row, config.HAA_NET]), "b6040": float(table.loc[row, config.BENCH_6040]),
                       "spy": float(table.loc[row, config.BENCH_SPY])}
                 for key, row in (("cagr", "CAGR"), ("sharpe", "Sharpe ratio"), ("mdd", "Max drawdown"))},
        "wealth": series,
        "candles": spy_candles(base),
        "crises": crisis_windows(months),
        "drawdown": {name: drawdowns(w) for name, w in series.items()},
        "daily_mdd": {name: float(dd_table.loc[name, "Daily data"]) for name in series},
        "tip": [float(v) for v in regime["tip_momentum"]],
        "state": list(regime["state"]),
        "fired": [i for i, fired in enumerate(regime["canary_fired"]) if fired],
        "defensive_share": float((regime["state"] == "defensive").mean()),
        "groups": groups,
        "ranking": ranking_months(base),
        "turnover": float(turnover_stats(base)["avg_annual_one_way_turnover"]),
        "race": {"wealth": race_wealth, "rows": race_rows},
        "after": {
            "from": month_label(after_months.index[0]), "to": month_label(after_months.index[-1]),
            "n": len(after_months),
            "rows": {name: {"cagr": float(after_table.loc["CAGR", name]),
                            "sharpe": float(after_table.loc["Sharpe ratio", name]),
                            "mdd": float(after_table.loc["Max drawdown", name])}
                     for name in (config.HAA_NET, config.BENCH_6040, config.BENCH_SPY)},
        },
    }


# ---------- static HTML (final state) ----------

def _log_scale(values, top=0.0, bottom=100.0, pad=0.06):
    lo, hi = min(values) * (1 - pad), max(values) * (1 + pad)
    span = math.log(hi) - math.log(lo)
    return lambda v: bottom - (math.log(v) - math.log(lo)) / span * (bottom - top), lo, hi


def _x(i, n, width=1000.0):
    return i / n * width


def _year_ticks(months, n, every=2):
    """HTML year labels under a chart (every second year; odd ones hide on phones)."""
    out = []
    for i, m in enumerate(months):
        if m.endswith("-01"):
            year = int(m[:4])
            # odd years hide on tablets, all but every fourth year on phones
            css = "yr" if year % 4 == 0 else ("yr half" if year % every == 0 else "yr minor")
            out.append(f'<span class="{css}" style="left:{_x(i, n) / 10:.2f}%">{year}</span>')
    return "".join(out)


def _crisis_marks(crises, n, top_labels=True):
    """Shaded crisis bands (SVG) and their labels placed above the plot area (HTML)."""
    bands, labels = [], []
    for k, c in enumerate(crises):
        x0, x1 = _x(c["a"], n), _x(c["b"] + 1, n)
        bands.append(f'<rect class="crisis" x="{_f(x0)}" y="0" width="{_f(x1 - x0)}" height="100"/>')
        labels.append(f'<span class="crisis-label row{k % 2}" style="left:{x0 / 10:.2f}%">{esc(c["label"])}</span>')
    return "".join(bands), "".join(labels)


def hero_html(d):
    n = d["n_months"]
    haa = d["wealth"][config.HAA_NET]
    lows = [c[2] for c in d["candles"]]
    highs = [c[1] for c in d["candles"]]
    y, lo, hi = _log_scale(haa + lows + highs)
    candles = []
    crisis_months = {i for c in d["crises"] for i in range(c["a"], c["b"] + 1)}
    for i, (o, h, l, c) in enumerate(d["candles"]):
        x = _x(i + 0.5, n)
        width = 1000 / n * 0.6
        top, bottom = min(y(o), y(c)), max(y(o), y(c))
        css = "cd up" if c >= o else ("cd dn cr" if i in crisis_months else "cd dn")
        candles.append(f'<g class="{css}" style="--i:{i}"><line x1="{_f(x)}" x2="{_f(x)}" y1="{_f(y(h))}" y2="{_f(y(l))}"/>'
                       f'<rect x="{_f(x - width / 2)}" y="{_f(top)}" width="{_f(width)}" height="{_f(max(bottom - top, 0.25))}"/></g>')
    line = path([(_x(k, n), y(v)) for k, v in enumerate(haa)])
    area = line + f" L1000 100 L0 100 Z"
    grid = "".join(f'<line class="grid" x1="0" x2="1000" y1="{_f(y(v))}" y2="{_f(y(v))}"/>'
                   for v in (1, 2, 4, 8) if lo < v < hi)
    grid_labels = "".join(f'<span class="glabel" style="top:{y(v):.2f}%">×{v}</span>' for v in (1, 2, 4, 8) if lo < v < hi)
    bands, crisis_labels = _crisis_marks(d["crises"], n)
    spy_end = d["candles"][-1][3]
    end_y = spread_labels([y(haa[-1]), y(spy_end)], 9)
    k = d["kpis"]
    return f"""
<section class="hero" id="hero" aria-label="HAA-Balanced, prospectus baseline">
  <div class="hero-copy">
    <p class="kicker"><span class="rule"></span>Investor prospectus · backtest {esc(d['period'])}</p>
    <h1 class="title" aria-label="HAA-Balanced">{''.join(f'<span class="ch">{esc(ch)}</span>' for ch in 'HAA-Balanced')}</h1>
    <p class="hero-sub">Hybrid Asset Allocation: eight risk assets, two shelters and one canary that decides when to hide.
       Month-end rebalancing, net of 10 bp costs.</p>
    <div class="kpis">
      <div class="kpi"><span class="k">CAGR · HAA (net)</span><b class="v" data-count="{k['cagr']['haa'] * 100:.2f}" data-suffix="%">{pct(k['cagr']['haa'])}</b>
        <span class="vs">60/40 {pct(k['cagr']['b6040'])} · SPY {pct(k['cagr']['spy'])}</span></div>
      <div class="kpi"><span class="k">Sharpe ratio</span><b class="v" data-count="{k['sharpe']['haa']:.2f}">{k['sharpe']['haa']:.2f}</b>
        <span class="vs">60/40 {k['sharpe']['b6040']:.2f} · SPY {k['sharpe']['spy']:.2f}</span></div>
      <div class="kpi"><span class="k">Max drawdown (month-end)</span><b class="v" data-count="{k['mdd']['haa'] * 100:.2f}" data-suffix="%">{pct(k['mdd']['haa'])}</b>
        <span class="vs">60/40 {pct(k['mdd']['b6040'])} · SPY {pct(k['mdd']['spy'])}</span></div>
    </div>
  </div>
  <div class="hero-chart">
    <div class="legend"><span><i class="sw line accent"></i>HAA (net), growth of 1</span><span><i class="sw candle"></i>SPY, monthly candles</span><span class="muted">log scale</span></div>
    <div class="plot" id="hero-plot">
      <div class="crisis-labels">{crisis_labels}</div>
      <svg class="layer" viewBox="0 0 1000 100" preserveAspectRatio="none" aria-hidden="true">{grid}{bands}</svg>
      <svg class="layer candles" id="hero-candles" viewBox="0 0 1000 100" preserveAspectRatio="none" aria-hidden="true">{''.join(candles)}</svg>
      <svg class="layer reveal" id="hero-line" viewBox="0 0 1000 100" preserveAspectRatio="none" aria-hidden="true">
        <defs><linearGradient id="haa-area" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#f2c94c" stop-opacity="0.18"/><stop offset="1" stop-color="#f2c94c" stop-opacity="0"/></linearGradient></defs>
        <path class="area" d="{area}" fill="url(#haa-area)"/>
        <path class="glow" d="{line}"/><path class="haa" d="{line}"/>
      </svg>
      <div class="glabels">{grid_labels}</div>
      <span class="end accent" style="top:{end_y[0]:.2f}%">×{haa[-1]:.2f} <small>HAA</small></span>
      <span class="end warm" style="top:{end_y[1]:.2f}%">×{spy_end:.2f} <small>SPY</small></span>
      <div class="years">{_year_ticks(d['months'], n)}</div>
    </div>
  </div>
  <button class="skip" id="skip" type="button">Skip intro</button>
  <a class="cue" id="cue" href="#act-falls">Scroll for the story <span aria-hidden="true">↓</span></a>
</section>"""


def act_falls_html(d):
    n = d["n_months"]
    names = [(config.BENCH_SPY, "SPY", "warm"), (config.BENCH_6040, "60/40", "cool"), (config.HAA_NET, "HAA (net)", "accent")]
    floor = min(min(d["drawdown"][name]) for name, _, _ in names) * 1.1
    y = lambda v: v / floor * 100          # 0 at the top, the worst drawdown near the bottom
    layers = []
    for name, label, css in names:
        pts = [(_x(k, n), y(v)) for k, v in enumerate(d["drawdown"][name])]
        layers.append(f'<svg class="layer reveal dd-{css}" viewBox="0 0 1000 100" preserveAspectRatio="none" aria-hidden="true">'
                      f'<path class="fill" d="{path(pts)} L1000 0 L0 0 Z"/><path class="stroke" d="{path(pts)}"/></svg>')
    ticks = "".join(f'<span class="glabel" style="top:{y(v):.2f}%">{pct(v, 0)}</span>'
                    for v in (-0.1, -0.2, -0.3, -0.4) if v > floor)
    grid = "".join(f'<line class="grid" x1="0" x2="1000" y1="{_f(y(v))}" y2="{_f(y(v))}"/>' for v in (0, -0.1, -0.2, -0.3, -0.4) if v > floor)
    bands, crisis_labels = _crisis_marks(d["crises"], n)
    k = d["kpis"]["mdd"]
    big = "".join(
        f'<div class="bignum {css}"><span class="k">{label}</span><b>{pct(k[key])}</b>'
        f'<span class="sub">daily data {pct(d["daily_mdd"][name])}</span></div>'
        for (name, label, css), key in zip(names, ("spy", "b6040", "haa")))
    return f"""
<section class="act" id="act-falls" data-act="falls">
  <div class="act-head"><p class="act-no">01</p>
    <h2>Markets fall. Portfolios don't have to fall with them.</h2>
    <p class="lede">Drawdown: how far each portfolio stood below its previous peak at each month-end, {esc(d['period'])}.</p></div>
  <div class="legend"><span><i class="sw line warm"></i>SPY</span><span><i class="sw line cool"></i>60/40</span><span><i class="sw line accent"></i>HAA (net)</span></div>
  <div class="plot plot-dd">
    <div class="crisis-labels">{crisis_labels}</div>
    <svg class="layer" viewBox="0 0 1000 100" preserveAspectRatio="none" aria-hidden="true">{grid}{bands}</svg>
    {''.join(layers)}
    <div class="glabels">{ticks}</div>
    <div class="years">{_year_ticks(d['months'], n)}</div>
  </div>
  <div class="bignums">{big}</div>
  <p class="note">Largest fall from a peak. Month-end values as in Table 1 of the prospectus; with daily prices the falls are deeper.</p>
</section>"""


def act_canary_html(d):
    n = d["n_months"]
    tip = d["tip"]
    limit = max(abs(v) for v in tip) * 1.1
    y = lambda v: 50 - v / limit * 50
    pts = [(_x(i + 0.5, n), y(v)) for i, v in enumerate(tip)]
    below = "".join(f'<rect class="shelter-band" x="{_f(_x(i, n))}" y="0" width="{_f(1000 / n + 0.3)}" height="100"/>'
                    for i, s in enumerate(d["state"]) if s == "defensive")
    pulses = "".join(f'<span class="pulse" style="left:{_x(i + 0.5, n) / 10:.2f}%;top:{y(tip[i]):.2f}%;--d:{i / n:.3f}"></span>'
                     for i in d["fired"])
    bars = []
    for i in range(n):
        top = 0.0
        for g in d["groups"]:
            w = g["w"][i]
            if w > 1e-9:
                bars.append(f'<rect x="{_f(_x(i, n))}" y="{_f(top * 100)}" width="{_f(1000 / n + 0.3)}" height="{_f(w * 100)}" fill="{g["colour"]}"/>')
                top += w
    group_legend = "".join(f'<span><i class="sw box" style="background:{g["colour"]}"></i>{g["name"]}</span>' for g in d["groups"])
    ticks = "".join(f'<span class="glabel" style="top:{y(v):.2f}%">{pct(v, 0, sign=True)}</span>'
                    for v in (-0.05, 0.05) if abs(v) < limit)
    return f"""
<section class="act" id="act-canary" data-act="canary">
  <div class="act-head"><p class="act-no">02</p>
    <h2>The canary.</h2>
    <p class="lede">TIP's momentum (average of its 1, 3, 6 and 12-month returns) at each decision. When it is not positive,
    the whole portfolio moves to the better of BIL and IEF. That happened in {d['defensive_share']:.0%} of the
    {n} months; the dots mark the {len(d['fired'])} months the canary fired.</p></div>
  <div class="legend"><span><i class="sw line accent"></i>TIP momentum</span><span><i class="sw dot"></i>canary fired</span><span><i class="sw box shelter"></i>in shelter</span></div>
  <div class="plot plot-tip">
    <svg class="layer reveal" viewBox="0 0 1000 100" preserveAspectRatio="none" aria-hidden="true">
      {below}<line class="zero" x1="0" x2="1000" y1="50" y2="50"/><path class="tip" d="{path(pts)}"/></svg>
    <div class="pulses">{pulses}</div>
    <div class="glabels">{ticks}<span class="glabel zero-label" style="top:50%">0</span></div>
  </div>
  <p class="strip-title">What the portfolio held, month by month</p>
  <div class="plot plot-weights">
    <svg class="layer reveal" viewBox="0 0 1000 100" preserveAspectRatio="none" aria-hidden="true">{''.join(bars)}</svg>
    <div class="years">{_year_ticks(d['months'], n)}</div>
  </div>
  <div class="legend legend-below">{group_legend}</div>
</section>"""


def act_ranking_html(d):
    months = d["ranking"]
    last = months[-1]
    limit = max(abs(r["m"]) for m in months for r in m["rows"]) * 1.05

    def rows(month):
        out = []
        for rank, r in enumerate(month["rows"]):
            width = abs(r["m"]) / limit * 50
            side = "pos" if r["m"] > 0 else "neg"
            css = "row" + (" top" if r["top"] else "") + (" weak" if r["weak"] else "")
            tag = (f"→ {month['shelter']}" if r["weak"] else ("held" if r["top"] else ""))
            out.append(f'<div class="{css}" data-t="{r["t"]}" style="--rank:{rank}"><span class="t">{r["t"]}</span>'
                       f'<span class="bar-wrap"><span class="bar {side}" style="--w:{width:.2f}%"></span></span>'
                       f'<span class="m">{pct(r["m"], 1, sign=True)}</span><span class="tag">{tag}</span></div>')
        return "".join(out)

    weights = " · ".join(f"{t} {w:.0%}" for t, w in sorted(last["weights"].items(), key=lambda kv: -kv[1]))
    steps = "".join(f'<button type="button" class="step{" on" if k == len(months) - 1 else ""}" data-k="{k}">{esc(m["label"])}</button>'
                    for k, m in enumerate(months))
    return f"""
<section class="act" id="act-rank" data-act="rank">
  <div class="act-head"><p class="act-no">03</p>
    <h2>Momentum picks the four.</h2>
    <p class="lede">At each month-end the eight offensive ETFs are ranked by momentum. The top four get 25% each; a top-four
    ETF with momentum at or below zero hands its slot to the better of BIL and IEF. Five consecutive real month-ends,
    chosen because the ranking reshuffles.</p></div>
  <div class="rank-panel">
    <div class="rank-head"><b class="rank-month" id="rank-month">{esc(last['label'])}</b>
      <span class="rank-tip" id="rank-tip">TIP momentum {pct(last['tip'], 1, sign=True)} · canary off</span></div>
    <div class="rank-rows" id="rank-rows">{rows(last)}</div>
    <p class="rank-weights" id="rank-weights">Weights decided: {esc(weights)}</p>
    <div class="steps" role="group" aria-label="Month">{steps}</div>
  </div>
</section>"""


def _family_tree_svg():
    nodes = {key: (x, y) for key, x, y, *_ in FAMILY_NODES}
    edges, labels = [], []
    for i, (a, b, label) in enumerate(FAMILY_EDGES):
        (ax, ay), (bx, by) = nodes[a], nodes[b]
        if ax == bx:
            x = ax + BOX_W / 2
            d = f"M{x} {ay + BOX_H + 2} L{x} {by - 8}"
            lx, ly, anchor = x + 12, (ay + BOX_H + by) / 2 + 4, "start"
        else:
            x1, y1, x2, y2 = ax + BOX_W, ay + BOX_H / 2, bx, by + BOX_H / 2
            mid = (x1 + x2) / 2
            d = f"M{x1 + 2} {y1} C{mid} {y1} {mid} {y2} {x2 - 8} {y2}"
            lx, ly, anchor = mid, (y1 + y2) / 2 + 4, "middle"
        edges.append(f'<path class="edge" style="--k:{i}" d="{d}" marker-end="url(#arrow)"/>')
        width = len(label) * 6.1 + 16
        left = lx - width / 2 if anchor == "middle" else lx - 8
        labels.append(f'<g class="elabel" style="--k:{i}"><rect x="{left:.1f}" y="{ly - 13:.1f}" width="{width:.1f}" height="19" rx="9.5"/>'
                      f'<text x="{lx}" y="{ly}" text-anchor="{anchor}">{esc(label)}</text></g>')
    boxes = "".join(f'<g class="node{" accent" if key == "haa" else ""}"><rect x="{x}" y="{y}" width="{BOX_W}" height="{BOX_H}" rx="12"/>'
                    f'<text x="{x + 16}" y="{y + 28}" class="t">{esc(t)}</text><text x="{x + 16}" y="{y + 48}" class="s">{esc(s)}</text></g>'
                    for key, x, y, t, s in FAMILY_NODES)
    return (f'<svg class="tree" viewBox="0 0 960 350" role="img" aria-label="Building blocks of HAA: cross-sectional and '
            f'time-series momentum lead to dual momentum; trend-following and dual momentum lead to Keller\'s breadth and '
            f'canary models; these lead to HAA."><defs><marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" '
            f'markerHeight="7" orient="auto"><path d="M0 0 L10 5 L0 10 z" fill="#6b7886"/></marker></defs>'
            f'{"".join(edges)}{boxes}{"".join(labels)}</svg>')


def act_origins_html(d):
    nodes = "".join(
        f'<li class="tl{" haa" if short == "HAA" else ""}" style="--k:{k}"><span class="yr">{year}</span><span class="dot"></span>'
        f'<b>{short}</b><span class="full">{full}</span><p>{line}{ref(*src)}</p></li>'
        for k, (year, short, full, line, src) in enumerate(TIMELINE))
    tree_list = "".join(f"<li><b>{esc(t)}</b><span>{esc(s)}</span></li>" for _, _, _, t, s in FAMILY_NODES)
    rel = [
        ("Faber GTAA", "Price above its 10-month moving average, per asset", "Five asset classes, equally weighted",
         "Each class below its average moves to T-bills", "Each asset is timed on its own; frequent switches in sideways markets"),
        ("Dual momentum / GEM", "12-month return: US vs non-US stocks, then vs T-bills", "One asset at a time",
         "Aggregate bonds when stocks trail T-bills", "Very concentrated"),
        ("Keller VAA / DAA", "Number of assets (VAA) or canary assets (DAA) with non-positive momentum",
         "Top assets of a broad universe", "Cash share grows with the number of bad assets, up to 100%",
         "Long periods partly or fully in cash"),
        ("HAA-Balanced", "TIP canary plus top 4 of 8 by momentum", "4 of 8 ETFs at 25% each",
         "All to BIL/IEF when TIP is bad; single slots otherwise",
         f"High turnover ({d['turnover']:.0%} one-way a year in our backtest); one signal asset"),
    ]
    head = "".join(f"<th>{h}</th>" for h in ("Strategy", "Signal", "What it holds", "Cash usage", "Main drawback (our assessment)"))
    body = "".join("<tr" + (' class="hl"' if r[0] == "HAA-Balanced" else "") + ">" + "".join(f"<td>{esc(c)}</td>" for c in r) + "</tr>" for r in rel)
    return f"""
<section class="act" id="act-origins" data-act="origins">
  <div class="act-head"><p class="act-no">04</p>
    <h2>Where HAA comes from.</h2>
    <p class="lede">Hybrid Asset Allocation was published in 2023 by Wouter J. Keller and Jan Willem Keuning{ref(1, 2)}.
    It follows Bold Asset Allocation and is the latest in a series of momentum-based allocation models by the same
    authors{ref(1, 12)}.</p></div>
  <h3>A decade of Keller models</h3>
  <ol class="timeline">{nodes}</ol>
  <p class="note">Years of the SSRN papers. FAA was written with H. van Putten, LAA and BAA by W.J. Keller alone, the others with J.W. Keuning.</p>
  <h3>The ideas HAA is built from</h3>
  <p class="note">Cross-sectional momentum{ref(13)}, time-series momentum{ref(14)}, trend-following tactical
  allocation{ref(15, 16)} and dual momentum{ref(17)} come before Keller's breadth and canary models{ref(4, 6, 8, 12)} and
  HAA{ref(1)}. The arrows are our reading of how the ideas connect.</p>
  <div class="tree-wrap">{_family_tree_svg()}<ol class="tree-list">{tree_list}</ol></div>
  <h3>How the relatives differ</h3>
  <div class="table-wrap"><table class="t text"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>
  <p class="note">Rules from the sources: Faber{ref(16)}, GEM{ref(18)}, VAA{ref(7)}, DAA{ref(9)}, HAA{ref(2)}. The drawbacks are
  our own assessment. Risk parity is left out because its rule could not be verified from an accessible source.</p>
</section>"""


def act_race_html(d):
    race = d["race"]
    names = [s for s in RACE_SERIES if s[0] in race["wealth"]]
    n = len(next(iter(race["wealth"].values()))) - 1
    hi = max(max(race["wealth"][s[0]]) for s in names) * 1.04
    lo = min(min(race["wealth"][s[0]]) for s in names) * 0.96
    y = lambda v: 100 - (v - lo) / (hi - lo) * 100
    layers, ends = [], []
    for k, (name, label, colour, width, dash) in enumerate(names):
        pts = [(_x(i, n), y(v)) for i, v in enumerate(race["wealth"][name])]
        layers.append(f'<svg class="layer reveal race-line" style="--k:{k}" viewBox="0 0 1000 100" preserveAspectRatio="none" aria-hidden="true">'
                      f'<path d="{path(pts)}" stroke="{colour}" stroke-width="{width}" stroke-dasharray="{dash}"/></svg>')
        ends.append(race["wealth"][name][-1])
    positions = spread_labels([y(v) for v in ends], 7.5)
    end_labels = "".join(f'<span class="end" style="top:{p:.2f}%;color:{s[2]};--k:{k}">{esc(s[1])} {v:.2f}</span>'
                         for k, (s, v, p) in enumerate(zip(names, ends, positions)))
    step = 2 if hi - lo > 6 else 1
    grid_values = [v for v in range(math.ceil(lo), int(hi) + 1, step)]
    grid = "".join(f'<line class="grid" x1="0" x2="1000" y1="{_f(y(v))}" y2="{_f(y(v))}"/>' for v in grid_values)
    glabels = "".join(f'<span class="glabel" style="top:{y(v):.2f}%">{v:.0f}</span>' for v in grid_values)
    rows = ""
    for name, label, colour, _, _ in reversed(names):
        r = race["rows"][name]
        turnover = "–" if r["turnover"] is None else f"{r['turnover']:.0%}"
        rows += (f'<tr class="{"hl" if name == config.HAA_NET else ""}"><td><i class="sw line" style="background:{colour}"></i>{esc(label)}</td>'
                 f'<td>{pct(r["cagr"])}</td><td>{pct(r["vol"])}</td><td>{r["sharpe"]:.2f}</td><td>{pct(r["mdd"])}</td><td>{turnover}</td></tr>')
    legend = "".join(f'<span><i class="sw line{" dash" if s[4] else ""}" style="background:{s[2]}"></i>{esc(s[1])}</span>' for s in names)
    return f"""
<section class="act" id="act-race" data-act="race">
  <div class="act-head"><p class="act-no">05</p>
    <h2>Same data, same rules: a like-for-like race.</h2>
    <p class="lede">Growth of 1 from {esc(d['start_label'])}, all net of 10 bp per dollar traded, weights decided at each month-end and
    held for the next month. <span class="computed">Computed in this app — not part of the prospectus</span></p></div>
  <div class="legend">{legend}</div>
  <div class="plot plot-race">
    <svg class="layer" viewBox="0 0 1000 100" preserveAspectRatio="none" aria-hidden="true">{grid}</svg>
    {''.join(layers)}
    <div class="glabels">{glabels}</div>
    <div class="ends">{end_labels}</div>
    <div class="years">{_year_ticks(d['months'], n)}</div>
  </div>
  <div class="table-wrap"><table class="t num"><thead><tr><th>Strategy</th><th>CAGR</th><th>Ann. volatility</th><th>Sharpe ratio</th>
  <th>Max drawdown</th><th>One-way turnover / yr</th></tr></thead><tbody>{rows}</tbody></table></div>
  <p class="note">Same snapshot, same months, same risk-free rate (BIL). 60/40 and SPY are before costs, as in the notebook.
  GEM: the stronger of SPY and VEA by 12-month return, held only if it beats BIL, otherwise AGG{ref(17, 18)}. GTAA-5: SPY, VEA,
  IEF, VNQ and DBC at 20% each, each held only above its 10-month moving average, otherwise BIL{ref(15, 16)}. VEA stands in for
  EFA in both. Max drawdown uses month-end data.</p>
</section>"""


def act_results_html(d):
    rows = "".join(f"<tr><td>{src}{ref(*refs)}</td><td>{esc(data)}</td><td>{period}</td><td>{cagr}</td><td>{sharpe}</td><td>{mdd}</td></tr>"
                   for src, data, period, cagr, sharpe, mdd, refs in PUBLISHED)
    a = d["after"]
    board = "".join(
        f'<div class="score {css}"><span class="k">{label}</span><b>{pct(a["rows"][name]["cagr"], 1)}</b>'
        f'<span class="sub">CAGR · Sharpe {a["rows"][name]["sharpe"]:.2f} · max DD {pct(a["rows"][name]["mdd"], 1)}</span></div>'
        for name, label, css in ((config.HAA_NET, "HAA (net)", "accent"), (config.BENCH_6040, "60/40", "cool"), (config.BENCH_SPY, "SPY", "warm")))
    k = d["kpis"]["mdd"]
    return f"""
<section class="act" id="act-results" data-act="results">
  <div class="act-head"><p class="act-no">06</p>
    <h2>What others found, and what happened since.</h2>
    <p class="lede">Results from the authors and from independent replications. Other data, periods and trading rules, so they
    are not comparable with our backtest.</p></div>
  <div class="table-wrap"><table class="t text"><thead><tr><th>Source</th><th>Data and trading</th><th>Period</th><th>CAGR</th>
  <th>Sharpe</th><th>Max DD</th></tr></thead><tbody>{rows}</tbody></table></div>
  <p class="note">The paper's own figures are not shown: SSRN could not be opened for verification and the blog shows them only as
  images. Our backtest trades at the same month-end close as the signal and does not see losses inside a month, which is why its
  max drawdown ({pct(k['haa'], 1)} monthly, {pct(d['daily_mdd'][config.HAA_NET], 1)} daily) is smaller; the replicators also point to
  next-day trading and the March 2020 crash{ref(21)}. The Robustness page can switch the backtest to next-day execution.</p>
  <h3>Since the paper: {esc(a['from'])} – {esc(a['to'])}</h3>
  <span class="computed">Computed in this app — not part of the prospectus</span>
  <div class="scores">{board}</div>
  <p class="note">{a['n']} months on the latest data snapshot, baseline parameters, month-end max drawdown. This is the only
  out-of-sample stretch, and it is short. Published return predictors tend to weaken: across 97 predictors of stock returns,
  portfolio returns were 26% lower out of sample and 58% lower after publication{ref(22)}.</p>
</section>"""


def act_end_html(disclaimer):
    items = "".join(f'<li id="src-{i}">{esc(text)} <a href="{esc(url)}" target="_blank" rel="noopener">{esc(url)}</a></li>'
                    for i, (text, url) in enumerate(SOURCES, start=1))
    return f"""
<section class="act finale" id="act-end" data-act="end">
  <h2>Now test it yourself.</h2>
  <p class="lede">Change the number of ETFs, the costs, the canary rule or the execution day, and see what holds up.</p>
  <div class="cta">
    <a class="btn primary" href="/Backtest" target="_top" data-nav="backtest">Open the backtest lab <span aria-hidden="true">→</span></a>
    <a class="btn ghost" href="/Live_signal" target="_top" data-nav="live">See this month's signal <span aria-hidden="true">→</span></a>
  </div>
  <p class="disclaimer">{esc(disclaimer)} The app never connects to a broker and never places orders.</p>
  <h3>Sources</h3>
  <ol class="sources">{items}</ol>
</section>"""


def landing_html(data, disclaimer):
    """The full home page: template (styles and motion script) + final-state HTML + data."""
    body = (hero_html(data) + act_falls_html(data) + act_canary_html(data) + act_ranking_html(data)
            + act_origins_html(data) + act_race_html(data) + act_results_html(data) + act_end_html(disclaimer))
    motion = {"ranking": data["ranking"], "n": data["n_months"]}
    page = TEMPLATE_FILE.read_text(encoding="utf-8")
    return (page.replace("__BODY__", body)
            .replace("__DATA__", json.dumps(motion, separators=(",", ":")).replace("</", "<\\/")))
