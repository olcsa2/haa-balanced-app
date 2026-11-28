"""Streamlit helpers shared by all pages: shell, top bar and parameters, cached data and backtests,
and the small display components of the redesign (DESIGN.md).

Display components only format numbers that the engine already computed; they
never calculate anything themselves.
"""

import html
import json
from dataclasses import fields, replace
from pathlib import Path

import pandas as pd
import streamlit as st

from haa import config
from haa.core import REBALANCE_MONTHS, Params, run_backtest
from haa.data import last_trading_day_of_month, load_snapshot, refresh_with_live

DISCLAIMER = "Educational backtest. Not investment advice."
NOTEBOOK_URL = "https://github.com/olcsa2/haa-balanced-app/blob/main/HAA_simple.ipynb"
REPO_URL = "https://github.com/olcsa2/haa-balanced-app"
STYLE_FILE = Path(__file__).resolve().parent.parent / "assets" / "style.css"
COVER_FILE = Path(__file__).resolve().parent.parent / "assets" / "cover.html"

# Plain-English meaning of each measure, for tooltips and table columns
TOOLTIPS = {
    "Ann. avg return": "Average monthly return x 12: what the portfolio earned per year on average.",
    "CAGR": "Compound annual growth rate: the steady yearly return that gives the same final value.",
    "Ann. volatility": "How much returns swing around their average, per year. Higher means a bumpier ride.",
    "Sharpe ratio": "Return above T-bills per unit of risk. Higher means more reward for the risk taken.",
    "Beta (monthly)": "How much the portfolio moves when the benchmark moves 1%. Below 1 means less market exposure.",
    "Alpha (ann.)": "Yearly return not explained by the benchmark exposure (beta). A low-beta, bond/cash-heavy mix can show alpha without beating the benchmark.",
    "Tracking error (ann.)": "How far the returns stray from the benchmark, per year.",
    "Information ratio": "Average return above the benchmark divided by tracking error. Near zero means no consistent outperformance.",
    "Max drawdown": "Worst fall from a previous peak, using month-end data. Losses inside a month can be deeper.",
}

LOOKBACK_CHOICES = [1, 3, 6, 12]
REBALANCE_LABELS = {"M": "Monthly", "Q": "Quarterly", "S": "Semi-annual"}
EXECUTION_LABELS = {"close": "Signal close (notebook)", "next_day": "Next trading day close"}
TURNOVER_LABELS = {"target": "Target-to-target (notebook)", "drift": "Drift-adjusted"}

# Series colours (DESIGN.md): identical on every page
SERIES_COLORS = {
    config.HAA_NET: "#f2c94c",
    config.HAA_GROSS: "#f2c94c",
    config.BENCH_6040: "#8fb3d9",
    config.BENCH_SPY: "#c98f6b",
}

# Sidebar widget keys and their baseline values
DEFAULTS = {
    "w_latest": False,
    "w_top_n": config.TOP_N,
    "w_lookbacks": list(config.LOOKBACKS),
    "w_tc_bps": float(config.TC_BPS),
    "w_canary": True,
    "w_rebalance": "M",
    "w_execution": "close",
    "w_turnover": "target",
}


# ---------- data and backtests ----------

@st.cache_data(show_spinner=False)
def _read_parquet(path, modified):
    """Read a snapshot; `modified` (file time) makes the cache refresh when the file changes."""
    return load_snapshot(path)


def load_prices(use_latest):
    """Daily prices: the frozen baseline snapshot or the latest snapshot."""
    path = config.LATEST_FILE if use_latest and config.LATEST_FILE.exists() else config.BASELINE_FILE
    return _read_parquet(str(path), path.stat().st_mtime)


@st.cache_resource(show_spinner=False, max_entries=200)
def _full_backtest(params, use_latest, prices_modified):
    """Backtest over the full sample (cached; results are shared, never modified)."""
    return run_backtest(load_prices(use_latest), params)


def cached_backtest(params, use_latest):
    """Backtest for these parameters and snapshot.

    The strategy always runs on the full sample; the display period
    (params.start/end) only selects the months shown, so one cached run
    serves every display period.
    """
    path = config.LATEST_FILE if use_latest and config.LATEST_FILE.exists() else config.BASELINE_FILE
    full = _full_backtest(replace(params, start=None, end=None), use_latest, path.stat().st_mtime)
    return replace(full, params=params)


def baseline_result():
    """The prospectus baseline (baseline parameters, frozen snapshot)."""
    return cached_backtest(Params(), False)


@st.cache_data(show_spinner=False)
def baseline_race():
    """GEM, GTAA-5 and HAA on the baseline snapshot (Origins race); cached because it
    runs two more backtests. Returns (monthly returns, annual turnover per strategy)."""
    from haa.related import race
    return race(baseline_result())


@st.cache_data(ttl=900, show_spinner="Downloading latest prices from Yahoo Finance...")
def _live_download(snapshot_end):
    """Latest snapshot plus fresh Yahoo prices (cached for 15 minutes)."""
    return refresh_with_live(load_prices(use_latest=True))


def signal_prices():
    """Prices for the Live signal and Rebalance pages, with a label of their source.

    Uses the live download if the user pressed the refresh button and it
    worked; otherwise the latest snapshot.
    """
    snapshot = load_prices(use_latest=True)
    label = f"latest snapshot (GitHub Action), last close {snapshot.index[-1]:%d %b %Y}"
    if st.session_state.get("live_requested"):
        try:
            live = _live_download(str(snapshot.index[-1].date()))
            return live, f"live Yahoo Finance download, last close {live.index[-1]:%d %b %Y}"
        except Exception as error:   # Yahoo is rate-limited; never crash the page
            st.warning(f"Live download failed ({type(error).__name__}). Showing the {label}.")
    return snapshot, label


def strategy_params():
    """Sidebar parameters without the display period (signals use the full history)."""
    params, _ = current_params()
    return replace(params, start=None, end=None)


def next_rebalance_date(last_close, rebalance):
    """Next last-trading-day-of-month that is a rebalance date, after the last close."""
    month_end = last_close + pd.offsets.MonthEnd(0)
    for _ in range(13):
        day = last_trading_day_of_month(month_end)
        if month_end.month in REBALANCE_MONTHS[rebalance] and day > last_close:
            return day
        month_end = month_end + pd.offsets.MonthEnd(1)
    return None


# ---------- shell: stylesheet, top bar, entrance ----------

def inject_css():
    """Inject assets/style.css once per run (from app.py)."""
    st.html(f"<style>{STYLE_FILE.read_text(encoding='utf-8')}</style>")


ENTRANCE_CSS = """
<style>
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > * {
  animation: haa-rise 520ms var(--ease) both;
}
""" + "\n".join(
    f'[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > *:nth-child({i}) '
    f"{{ animation-delay: {min(i, 14) * 50}ms; }}"
    for i in range(1, 15)
) + """
.st-key-cum_chart [data-testid="stPlotlyChart"] { animation: haa-reveal 1100ms var(--ease) 250ms both; }
</style>
"""


def entrance(page_name):
    """Fade-and-rise entrance, only on the first view of a page in this session."""
    flag = f"_entered_{page_name}"
    if not st.session_state.get(flag):
        st.session_state[flag] = True
        st.html(ENTRANCE_CSS)


def differing_parameters(params, use_latest):
    """Names of the settings that differ from the prospectus baseline."""
    baseline = Params()
    names = []
    for field in fields(Params):
        if field.name in ("start", "end", "canary"):
            continue
        if getattr(params, field.name) != getattr(baseline, field.name):
            names.append(field.name)
    if params.start is not None or params.end is not None:
        names.append("display period")
    if use_latest:
        names.append("latest data")
    return names


def badge_html(params, use_latest, pulse=False):
    """'Matches prospectus' badge, or how many settings differ from it."""
    differing = differing_parameters(params, use_latest)
    if not differing:
        extra = " pulse" if pulse else ""
        return (f'<span class="badge match{extra}" title="All parameters equal the notebook baseline '
                f'and the frozen prospectus snapshot is used.">✓ Matches prospectus</span>')
    count = len(differing)
    word = "setting differs" if count == 1 else "settings differ"
    listed = html.escape(", ".join(differing))
    return f'<span class="badge differ" title="Differs from the prospectus: {listed}">{count} {word} from prospectus</span>'


def _badge_should_pulse(params, use_latest):
    """Pulse once when the parameters (re)turn to the baseline."""
    matches = not differing_parameters(params, use_latest)
    previous = st.session_state.get("_badge_matched")
    st.session_state["_badge_matched"] = matches
    return matches and previous is not True


def skeleton(lines=3, tall=True):
    """Shimmer placeholder HTML for content that is still being computed."""
    blocks = '<div class="tall"></div>' if tall else ""
    widths = [92, 76, 84, 60]
    for i in range(lines):
        blocks += f'<div style="width:{widths[i % 4]}%"></div>'
    return f'<div class="skeleton" aria-busy="true" aria-label="Loading">{blocks}</div>'


# ---------- top bar: brand, page tabs, parameters panel ----------

def reset_to_baseline():
    """Callback of the reset button: put every parameter control back to the baseline."""
    for key, value in DEFAULTS.items():
        st.session_state[key] = value
    st.session_state.pop("w_period", None)


def _months(params, use_latest):
    """Return months of the full backtest for these parameters (for the display period)."""
    return [m.strftime("%Y-%m") for m in cached_backtest(params, use_latest).returns.index]


def params_from_state():
    """Build (params, use_latest) from the control values in session state.

    The same function serves the panel label (before the widgets are drawn)
    and the result (after), so both always agree.
    """
    for key, value in DEFAULTS.items():
        st.session_state.setdefault(key, value)
    state = st.session_state
    lookbacks = state["w_lookbacks"] or list(config.LOOKBACKS)
    use_latest = bool(state["w_latest"])
    params = Params(top_n=int(state["w_top_n"]), lookbacks=tuple(sorted(lookbacks)),
                    tc_bps=float(state["w_tc_bps"]), use_canary=bool(state["w_canary"]),
                    rebalance=state["w_rebalance"], execution=state["w_execution"],
                    turnover_model=state["w_turnover"])
    months = _months(params, use_latest)
    period = state.get("w_period")
    if period is None or period[0] not in months or period[1] not in months:
        period = (months[0], months[-1])
        state["w_period"] = period
    start = None if period[0] == months[0] else period[0]
    end = None if period[1] == months[-1] else period[1]
    return replace(params, start=start, end=end), use_latest


def _group(title):
    st.html(f'<div class="deck-label">{title}</div>')


def parameter_controls(params, use_latest):
    """The parameter widgets, in four groups, plus the display period and reset."""
    st.html(f'<div class="deck-head"><div><div class="deck-title">Assumptions</div>'
            f'<p class="deck-note">Every page uses these settings. The strategy always runs on the full '
            f'sample; the display period only selects the months shown.</p></div>'
            f'{badge_html(params, use_latest)}</div>')
    signal, portfolio, costs, sample = st.columns(4, gap="medium")
    with signal:
        _group("Signal")
        st.toggle("Canary rule (TIP) on", key="w_canary",
                  help="When on, a non-positive TIP momentum sends 100% to the better of BIL and IEF.")
        st.multiselect("Momentum lookbacks (months)", LOOKBACK_CHOICES, key="w_lookbacks",
                       help="Momentum = average return over these windows.")
        if not st.session_state["w_lookbacks"]:
            st.warning("Choose at least one lookback; using 1, 3, 6, 12.")
    with portfolio:
        _group("Portfolio")
        st.slider("Offensive ETFs held (TOP_N)", 1, len(config.OFFENSIVE), key="w_top_n",
                  help="How many of the 8 offensive ETFs are held, 1/N each.")
        st.radio("Rebalance frequency", list(REBALANCE_LABELS), key="w_rebalance",
                 format_func=REBALANCE_LABELS.get, horizontal=True,
                 help="Signals are computed every month; holdings are reset to target only on these dates.")
    with costs:
        _group("Costs &amp; execution")
        st.number_input("Transaction cost (bp per dollar traded)", 0.0, 200.0, step=1.0, key="w_tc_bps")
        st.radio("Execution price", list(EXECUTION_LABELS), key="w_execution",
                 format_func=EXECUTION_LABELS.get,
                 help="Trade at the same close as the signal (notebook) or at the next trading day's close.")
        st.radio("Turnover model", list(TURNOVER_LABELS), key="w_turnover",
                 format_func=TURNOVER_LABELS.get,
                 help="Target-to-target ignores weight drift inside the month; drift-adjusted includes it.")
    with sample:
        _group("Sample")
        st.toggle("Extend to latest data", key="w_latest",
                  help="Use the daily-updated snapshot instead of the frozen prospectus snapshot.")
        st.select_slider("Display period", options=_months(replace(params, start=None, end=None), use_latest),
                         key="w_period",
                         help="Measures and charts use only these months. The strategy itself always runs on the full sample.")
        st.button("Reset to prospectus baseline", on_click=reset_to_baseline, width="stretch", type="primary")


def _slug(page):
    return "".join(ch for ch in page.title.lower() if ch.isalnum())


def topbar(pages, current):
    """Sticky top bar on every page: brand, page tabs, disclaimer and the parameters panel.

    Returns (params, use_latest) for the page that runs next.
    """
    params, use_latest = params_from_state()
    pulse = _badge_should_pulse(params, use_latest)
    with st.container(key="topbar", horizontal=True, vertical_alignment="center", gap="medium"):
        with st.container(key="brand", width="content", gap=None):
            st.page_link(pages[0], label="HAA Balanced")
            st.html(f'<span class="tb-disclaimer">{DISCLAIMER}</span>')
        with st.container(key="nav", horizontal=True, vertical_alignment="center", gap=None):
            for page in pages:
                with st.container(key=f"nav_{_slug(page)}", width="content"):
                    st.page_link(page, label=page.title)
        with st.container(key="tools", horizontal=True, vertical_alignment="center", width="content", gap="small"):
            st.html(badge_html(params, use_latest, pulse))
            # an expander, styled as a drop-down panel: unlike a popover it keeps its widgets
            # mounted while closed, so they always show the current values
            # one key per page, so the panel starts closed after switching tabs (values stay)
            with st.expander("Assumptions", icon=":material/tune:", width=172, key=f"assumptions_{_slug(current)}"):
                parameter_controls(params, use_latest)
    # the widgets above may have changed the values: read them again
    params, use_latest = params_from_state()
    # mark the active tab; the sliding capsule anchors to it (CSS anchor positioning),
    # and browsers without anchor positioning get the capsule on the link itself
    active = f".st-key-nav_{_slug(current)} [data-testid='stPageLink-NavLink']"
    st.html(f"<style>{active} {{ anchor-name: --nav-active; }} {active} p {{ color: var(--text) !important; }}"
            f"@supports not (anchor-name: --a) {{ {active} {{ background: rgba(242,201,76,0.12) !important;"
            f" box-shadow: inset 0 0 0 1px rgba(242,201,76,0.32); }} }}</style>")
    return params, use_latest


def current_params():
    """Parameters chosen in the top-bar panel (set by app.py before the page runs)."""
    return st.session_state["params"], st.session_state["use_latest"]


def current_result():
    """Backtest result for the chosen parameters."""
    params, use_latest = current_params()
    return cached_backtest(params, use_latest)


# ---------- page text ----------

def page_header(overline, title, lede):
    """Overline label, page title (display font) and a one-sentence introduction."""
    st.html(f'<div class="page-head"><p class="overline">{overline}</p></div>')
    st.title(title)
    st.html(f'<p class="lede">{lede}</p>')


def period_caption(result):
    """One line with the period shown and the data used."""
    returns = result.returns.loc[result.params.start:result.params.end]
    _, use_latest = current_params()
    source = "latest daily snapshot" if use_latest else "frozen prospectus snapshot"
    prices = load_prices(use_latest)
    return (f"Backtest period shown: {returns.index[0]:%b %Y} – {returns.index[-1]:%b %Y} "
            f"({len(returns)} months). Data: Yahoo Finance adjusted closes, {source} "
            f"up to {prices.index[-1]:%d %b %Y}.")


def sample_line(result):
    """Period, data source and every dropped month (no silent data changes), as HTML."""
    returns = result.returns.loc[result.params.start:result.params.end]
    _, use_latest = current_params()
    source = "latest daily snapshot" if use_latest else "frozen prospectus snapshot"
    prices = load_prices(use_latest)
    text = (f"<b>{returns.index[0]:%b %Y} – {returns.index[-1]:%b %Y}</b> · {len(returns)} months · "
            f"Yahoo Finance adjusted closes, {source} to {prices.index[-1]:%d %b %Y}")
    if result.dropped_months:
        text += ("<br>Month-ends dropped because at least one ETF had no price yet: "
                 + ", ".join(result.dropped_months))
    return f'<p class="sample-line">{text}</p>'


def show_data_notes(result):
    """Show every row, month or ticker the engine dropped (no silent data changes)."""
    if result.dropped_months:
        st.caption("Month-ends dropped because at least one ETF had no price yet: "
                   + ", ".join(result.dropped_months) + ".")
    for note in result.notes:
        st.info(note)


def show_engine_notes(result):
    """Notes from the engine (e.g. an incomplete month left out), as info boxes."""
    for note in result.notes:
        st.info(note)


def section(title, sub=None, overline=None):
    """Section heading with an optional overline and one-line explanation."""
    st.html('<hr class="section-rule">')
    if overline:
        st.html(f'<p class="overline">{overline}</p>')
    st.subheader(title)
    if sub:
        st.html(f'<p class="chart-sub">{sub}</p>')


def pct(value, decimals=2):
    """0.0962 -> '9.62%'."""
    if pd.isna(value):
        return "–"
    return f"{value:.{decimals}%}"


def with_meaning(formatted_table):
    """Add a plain-English column to a formatted metrics table."""
    table = formatted_table.copy()
    meanings = []
    for row in table.index:
        meanings.append(TOOLTIPS.get(row, ""))
    table["What it means"] = meanings
    return table


def legend(items):
    """HTML legend row. items: list of (label, colour, kind) with kind 'line' or 'box'."""
    spans = []
    for label, colour, kind in items:
        css = "sw box" if kind == "box" else "sw"
        spans.append(f'<span><i class="{css}" style="background:{colour}"></i>{html.escape(label)}</span>')
    return f'<div class="legend-row">{"".join(spans)}</div>'


# ---------- tables ----------

def html_table(table, highlight=None, meanings=None, index_label="", signed_cols=(), text=False):
    """Read-only table as HTML (formatted strings in, formatted strings out).

    table: DataFrame of already formatted text. highlight: column name shown
    in the HAA accent. meanings: dict row -> plain-English text (tooltip and,
    on wide screens, an extra column). signed_cols: columns whose values are
    coloured up/down by their sign. text=True: a table of words (left-aligned, wrapping).
    """
    head = f"<th>{html.escape(index_label)}</th>"
    for col in table.columns:
        css = ' class="hl"' if col == highlight else ""
        head += f"<th{css}>{html.escape(str(col))}</th>"
    if meanings:
        head += '<th class="meaning">What it means</th>'

    rows = ""
    for row in table.index:
        label = html.escape(str(row))
        if meanings and row in meanings:
            label = f'<abbr title="{html.escape(meanings[row])}">{label}</abbr>'
        cells = f"<td>{label}</td>"
        for col in table.columns:
            value = str(table.loc[row, col])
            classes = []
            if col == highlight:
                classes.append("hl")
            if col in signed_cols and value not in ("–", ""):
                classes.append("down" if value.startswith("-") else "up")
            css = f' class="{" ".join(classes)}"' if classes else ""
            cells += f"<td{css}>{html.escape(value)}</td>"
        if meanings:
            cells += f'<td class="meaning">{html.escape(meanings.get(row, ""))}</td>'
        rows += f"<tr>{cells}</tr>"
    css = "haa-table text" if text else "haa-table"
    st.html(f'<div class="table-wrap"><table class="{css}"><thead><tr>{head}</tr></thead>'
            f"<tbody>{rows}</tbody></table></div>")


# ---------- KPI tiles (animated, in an iframe) ----------

KPI_TEMPLATE = """<!doctype html>
<html><head><meta charset="utf-8"><meta name="color-scheme" content="dark">
<style>
@font-face { font-family: "Fraunces"; src: url("/app/static/fonts/fraunces-latin-standard-normal.woff2") format("woff2"); font-weight: 100 900; font-display: swap; }
@font-face { font-family: "Hanken Grotesk"; src: url("/app/static/fonts/hanken-grotesk-latin-wght-normal.woff2") format("woff2"); font-weight: 100 900; font-display: swap; }
:root { color-scheme: dark; }
html, body { margin: 0; background: transparent; }
body { font-family: "Hanken Grotesk", system-ui, sans-serif; color: #edf1f4; font-variant-numeric: tabular-nums; }
.tile { box-sizing: border-box; height: __H__px; padding: 18px 20px 16px; border: 1px solid #222c38; border-radius: 14px;
        background: linear-gradient(180deg, #131a22 0%, #11161d 100%); position: relative; overflow: hidden; }
.tile::before { content: ""; position: absolute; left: 0; right: 0; top: 0; height: 2px; background: #f2c94c; opacity: .85; }
.label { display: flex; align-items: center; gap: 8px; font-size: 12.5px; color: #8d99a6; letter-spacing: .02em; }
.label .dot { width: 8px; height: 8px; border-radius: 50%; background: #f2c94c; }
.label .q { margin-left: auto; width: 16px; height: 16px; border-radius: 50%; border: 1px solid #2f3c4b; font-size: 10px;
            display: grid; place-items: center; color: #8d99a6; cursor: help; }
.value { font-family: "Fraunces", Georgia, serif; font-weight: 480; font-size: 50px; line-height: 1; margin: 12px 0 12px;
         letter-spacing: -0.02em; font-variant-numeric: tabular-nums lining-nums; }
.row { display: flex; flex-wrap: wrap; gap: 6px; }
.chip { display: inline-flex; align-items: center; gap: 6px; padding: 4px 9px; border-radius: 999px; font-size: 12px;
        border: 1px solid #222c38; color: #b8c2cc; white-space: nowrap; }
.chip i { width: 7px; height: 7px; border-radius: 50%; display: inline-block; }
.chip b { font-weight: 600; color: #edf1f4; }
.delta { font-weight: 600; border-color: transparent; }
.delta.up { color: #4cc38a; background: rgba(76,195,138,.12); }
.delta.down { color: #ef6b6b; background: rgba(239,107,107,.12); }
.delta.flat { color: #8d99a6; background: rgba(141,153,166,.1); }
.delta { animation: pop 420ms cubic-bezier(0.34, 1.4, 0.5, 1) both; }
@keyframes pop { from { transform: scale(.85); opacity: 0; } to { transform: none; opacity: 1; } }
@media (prefers-reduced-motion: reduce) { .delta { animation: none; } }
</style></head>
<body>
<div class="tile" role="group" aria-label="__ARIA__">
  <div class="label"><span class="dot"></span><span>__LABEL__</span><span class="q" title="__TIP__" aria-label="__TIP__">?</span></div>
  <div class="value" id="v" aria-live="polite">__FINAL__</div>
  <div class="row">__CHIPS__</div>
</div>
<script>
(function () {
  const el = document.getElementById("v");
  const to = __TO__, from = __FROM__, decimals = __DEC__, suffix = "__SUFFIX__";
  const show = (x) => { el.textContent = x.toFixed(decimals).replace("-", "\\u2212") + suffix; };
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (reduce || from === to) { show(to); return; }
  const t0 = performance.now(), ms = 650;
  const ease = (t) => 1 - Math.pow(1 - t, 3);
  function frame(now) {
    const t = Math.min(1, (now - t0) / ms);
    show(from + (to - from) * ease(t));
    if (t < 1) requestAnimationFrame(frame);
  }
  show(from);
  requestAnimationFrame(frame);
})();
</script>
</body></html>"""


def _number_text(value, decimals, suffix):
    """Formatted number with a typographic minus sign."""
    return f"{value:.{decimals}f}".replace("-", "−") + suffix


def kpi_tile(key, label, value, decimals, suffix, tip, chips, delta=None, height=168):
    """One KPI tile with a count-up animation (only when its value changed).

    value is already in display units (e.g. 9.62 for 9.62%). chips: list of
    (name, colour, text). delta: (text, direction) or None.
    """
    store = st.session_state.setdefault("_kpi_previous", {})
    previous = store.get(key)
    start = 0.0 if previous is None else previous
    store[key] = value

    chip_html = ""
    if delta is not None:
        text, direction = delta
        chip_html += f'<span class="chip delta {direction}">{html.escape(text)}</span>'
    for name, colour, text in chips:
        chip_html += (f'<span class="chip"><i style="background:{colour}"></i>{html.escape(name)} '
                      f"<b>{html.escape(text)}</b></span>")

    page = (KPI_TEMPLATE
            .replace("__H__", str(height - 2))
            .replace("__ARIA__", html.escape(f"{label}: {_number_text(value, decimals, suffix)}"))
            .replace("__LABEL__", html.escape(label))
            .replace("__TIP__", html.escape(tip))
            .replace("__FINAL__", _number_text(value, decimals, suffix))
            .replace("__CHIPS__", chip_html)
            .replace("__TO__", json.dumps(round(float(value), 6)))
            .replace("__FROM__", json.dumps(round(float(start), 6)))
            .replace("__DEC__", str(decimals))
            .replace("__SUFFIX__", suffix))
    st.iframe(page, height=height)


def delta_chip(current, baseline, decimals, unit, higher_is_better=True):
    """('+0.04 vs baseline', 'up'|'down'|'flat') for a difference from the prospectus."""
    # difference of the displayed (rounded) values, so the chip agrees with the numbers shown
    diff = round(round(current, decimals) - round(baseline, decimals), decimals)
    if diff == 0:
        return ("= baseline", "flat")
    good = diff > 0 if higher_is_better else diff < 0
    text = f"{diff:+.{decimals}f}{unit} vs baseline".replace("-", "−")
    return (text, "up" if good else "down")


# ---------- Live signal widgets (animated, in iframes) ----------

IFRAME_HEAD = """<!doctype html><html><head><meta charset="utf-8"><meta name="color-scheme" content="dark">
<style>
@font-face { font-family: "Fraunces"; src: url("/app/static/fonts/fraunces-latin-standard-normal.woff2") format("woff2"); font-weight: 100 900; }
@font-face { font-family: "Hanken Grotesk"; src: url("/app/static/fonts/hanken-grotesk-latin-wght-normal.woff2") format("woff2"); font-weight: 100 900; }
:root { color-scheme: dark; }
html, body { margin: 0; background: transparent; color: #edf1f4; font-family: "Hanken Grotesk", system-ui, sans-serif;
             font-variant-numeric: tabular-nums; }
.panel { box-sizing: border-box; border: 1px solid #222c38; border-radius: 14px; background: #11161d; padding: 16px 18px; }
.k { font-size: 12.5px; color: #8d99a6; }
.big { font-family: "Fraunces", Georgia, serif; font-weight: 480; letter-spacing: -0.02em; }
"""


def canary_gauge(key, provisional, official, height=250):
    """Semicircle gauge of the TIP momentum around zero. The needle shows the provisional
    value and moves from its previous position; a tick marks the official value."""
    limit = max(0.05, abs(provisional) * 1.4, abs(official) * 1.4)
    store = st.session_state.setdefault("_gauge_previous", {})
    start = store.get(key, 0.0)
    store[key] = provisional

    def angle(value):
        # -limit -> -90 degrees (left), +limit -> +90 degrees (right)
        clipped = max(-limit, min(limit, value))
        return clipped / limit * 90

    state = "Offensive" if provisional > 0 else "Defensive"
    colour = "#4cc38a" if provisional > 0 else "#3fb6a8"
    page = IFRAME_HEAD + """
.wrap { display: grid; place-items: center; }
svg { width: 100%; max-width: 340px; height: auto; display: block; }
#needle { transform-origin: 160px 160px; transition: transform 700ms cubic-bezier(0.2, 0.7, 0.2, 1); }
.val { text-align: center; margin-top: -6px; }
.val .big { font-size: 40px; }
.state { display: inline-block; margin-top: 6px; padding: 3px 10px; border-radius: 999px; font-size: 12px; font-weight: 600; }
@media (prefers-reduced-motion: reduce) { #needle { transition: none; } }
</style></head><body><div class="wrap" role="img" aria-label="__ARIA__">
<svg viewBox="0 0 320 175">
  <path d="M 30 160 A 130 130 0 0 1 160 30" fill="none" stroke="rgba(63,182,168,0.55)" stroke-width="16"/>
  <path d="M 160 30 A 130 130 0 0 1 290 160" fill="none" stroke="rgba(76,195,138,0.45)" stroke-width="16"/>
  <line x1="160" y1="18" x2="160" y2="46" stroke="#edf1f4" stroke-width="2"/>
  <text x="30" y="174" fill="#8d99a6" font-size="11" text-anchor="middle">__LOW__</text>
  <text x="290" y="174" fill="#8d99a6" font-size="11" text-anchor="middle">__HIGH__</text>
  <text x="96" y="62" fill="#3fb6a8" font-size="10.5" text-anchor="middle" letter-spacing="1.2">DEFENSIVE</text>
  <text x="226" y="62" fill="#4cc38a" font-size="10.5" text-anchor="middle" letter-spacing="1.2">OFFENSIVE</text>
  <g transform="rotate(__OFFICIAL__ 160 160)"><line x1="160" y1="22" x2="160" y2="40" stroke="#8d99a6" stroke-width="3"/></g>
  <g id="needle" style="transform: rotate(__START__deg)">
    <line x1="160" y1="160" x2="160" y2="42" stroke="#f2c94c" stroke-width="3" stroke-linecap="round"/>
  </g>
  <circle cx="160" cy="160" r="7" fill="#f2c94c"/>
</svg>
<div class="val"><div class="big">__VALUE__</div>
<span class="state" style="color:__COLOUR__; background:__BG__">__STATE__ if the month ended now</span></div>
</div>
<script>
requestAnimationFrame(() => requestAnimationFrame(() => {
  document.getElementById("needle").style.transform = "rotate(__END__deg)";
}));
</script></body></html>"""
    page = (page.replace("__ARIA__", html.escape(f"TIP momentum {provisional:+.2%}, {state.lower()}"))
            .replace("__LOW__", f"{-limit:.0%}".replace("-", "−"))
            .replace("__HIGH__", f"+{limit:.0%}")
            .replace("__OFFICIAL__", f"{angle(official):.2f}")
            .replace("__START__", f"{angle(start):.2f}")
            .replace("__END__", f"{angle(provisional):.2f}")
            .replace("__VALUE__", f"{provisional:+.2%}".replace("-", "−"))
            .replace("__COLOUR__", colour)
            .replace("__BG__", "rgba(76,195,138,.12)" if provisional > 0 else "rgba(63,182,168,.14)")
            .replace("__STATE__", state))
    st.iframe(page, height=height)


def countdown(target, label, height=118):
    """Live countdown (days, hours, minutes) to a timezone-aware timestamp."""
    target_ms = int(target.timestamp() * 1000)
    page = IFRAME_HEAD + """
.big { font-size: 34px; margin-top: 8px; }
.sub { font-size: 12px; color: #8d99a6; margin-top: 6px; }
</style></head><body><div class="panel" style="height:__H__px">
<div class="k">__LABEL__</div><div class="big" id="c">–</div><div class="sub">__WHEN__</div></div>
<script>
const target = __TARGET__;
function tick() {
  let s = Math.max(0, Math.floor((target - Date.now()) / 1000));
  const d = Math.floor(s / 86400); s -= d * 86400;
  const h = Math.floor(s / 3600); s -= h * 3600;
  const m = Math.floor(s / 60);
  document.getElementById("c").textContent = d + " d " + String(h).padStart(2, "0") + " h " + String(m).padStart(2, "0") + " m";
}
tick(); setInterval(tick, 30000);
</script></body></html>"""
    page = (page.replace("__H__", str(height - 2))
            .replace("__LABEL__", html.escape(label))
            .replace("__WHEN__", html.escape(f"{target:%a %d %b %Y}, US market close (4 pm New York)"))
            .replace("__TARGET__", str(target_ms)))
    st.iframe(page, height=height)


def weight_pairs(official, provisional, official_label, provisional_label):
    """Official and provisional weights as aligned bar pairs; changed tickers are marked."""
    rows = ""
    tickers = [t for t in official.index if official[t] > 1e-9 or provisional[t] > 1e-9]
    for ticker in tickers:
        a, b = float(official[ticker]), float(provisional[ticker])
        changed = abs(a - b) > 1e-9
        mark = '<span class="chg">changes</span>' if changed else ""
        rows += f"""
<div class="wp-row{' changed' if changed else ''}">
  <div class="wp-t">{ticker}{mark}</div>
  <div class="wp-bars">
    <div class="wp-bar"><i class="o" style="width:{a * 100:.1f}%"></i><span>{a:.0%}</span></div>
    <div class="wp-bar"><i class="p" style="width:{b * 100:.1f}%"></i><span>{b:.0%}</span></div>
  </div>
</div>"""
    st.html(f"""
<div class="wp">
  <div class="wp-legend"><span><i class="o"></i>{html.escape(official_label)}</span>
  <span><i class="p"></i>{html.escape(provisional_label)}</span></div>
  {rows}
</div>""")


# ---------- AI analyst ----------

def _period_text(args):
    start = args.get("start")
    end = args.get("end")
    if not start and not end:
        return None
    return f"{start or 'start'}–{end or 'end'}"


def tool_chip_label(name, args):
    """Compact label of one analyst tool call, e.g. 'Ran backtest · top 3 · canary off · 2015-01–end'."""
    if name == "run_backtest":
        parts = ["Ran backtest"]
        if "top_n" in args:
            parts.append(f"top {args['top_n']}")
        if args.get("use_canary") is False:
            parts.append("canary off")
        if args.get("lookbacks"):
            parts.append("lookbacks " + "-".join(str(k) for k in args["lookbacks"]))
        if "tc_bps" in args:
            parts.append(f"{args['tc_bps']:g} bp")
        if args.get("rebalance") in ("Q", "S"):
            parts.append(REBALANCE_LABELS[args["rebalance"]].lower())
        if args.get("execution") == "next_day":
            parts.append("next-day execution")
        if args.get("use_latest_data"):
            parts.append("latest data")
        period = _period_text(args)
        if period:
            parts.append(period)
        if len(parts) == 1:
            parts.append("prospectus baseline")
        return " · ".join(parts)
    if name == "compare_scenarios":
        count = len(args.get("scenarios", []))
        return f"Compared {count} scenario{'s' if count != 1 else ''}"
    if name == "get_holdings":
        return "Read holdings · " + (_period_text(args) or "full sample")
    if name == "get_current_signal":
        return "Read current signal"
    if name == "get_baseline_summary":
        return "Read prospectus numbers"
    return "Ran " + name.replace("_", " ")


def analyst_closed_panel(starters):
    """What the AI analyst page shows when no API key or password is configured."""
    pills = "".join(f'<span class="q-pill">{html.escape(q)}</span>' for q in starters)
    st.html(f"""
<div class="desk-closed">
  <p class="overline">Analyst desk</p>
  <h3>AI analyst not configured</h3>
  <p>The app owner needs to set <code>ANTHROPIC_API_KEY</code> and <code>APP_PASSWORD</code> in the
  Streamlit secrets. All other pages work without it.</p>
  <p class="muted">Once configured, the analyst answers questions like these by running this app's
  backtest engine, and shows every calculation it ran:</p>
  <div class="q-row">{pills}</div>
</div>""")


# ---------- Story page widgets (iframes: inline SVG and a little JS, no libraries) ----------

RACE_STYLE = {
    # name: (colour, dash pattern, width); dashes keep the lines apart without colour
    config.BENCH_SPY: ("#c98f6b", "", 1.6),
    config.BENCH_6040: ("#8fb3d9", "", 1.6),
    "GTAA-5": ("#9fb7a3", "2 4", 1.8),
    "GEM": ("#b5a8d6", "7 5", 1.8),
    config.HAA_NET: ("#f2c94c", "", 3.0),
}
RACE_LABELS = {config.BENCH_SPY: "SPY", config.BENCH_6040: "60/40", "GTAA-5": "GTAA-5",
               "GEM": "GEM", config.HAA_NET: "HAA"}


def race_chart(wealth, animate, height=460):
    """Growth of 1 for the like-for-like race. Lines draw in one after another, HAA last
    and thickest, when the chart scrolls into view (first view only, never under reduced motion)."""
    order = [n for n in RACE_STYLE if n in wealth.columns]
    data = {
        "dates": [d.strftime("%b %Y") for d in wealth.index],
        "series": [{"name": RACE_LABELS[n], "colour": RACE_STYLE[n][0], "dash": RACE_STYLE[n][1],
                    "width": RACE_STYLE[n][2], "values": [round(float(v), 4) for v in wealth[n]]}
                   for n in order],
        "years": [[i, d.year] for i, d in enumerate(wealth.index) if d.month == 1 and d.year % 2 == 0],
    }
    page = IFRAME_HEAD + """
svg { width: 100%; height: __H__px; display: block; }
.tip { position: absolute; pointer-events: none; background: #18202a; border: 1px solid #2f3c4b; border-radius: 8px;
       padding: 8px 10px; font-size: 12px; display: none; min-width: 120px; }
.tip b { display: block; margin-bottom: 4px; }
.tip div { display: flex; justify-content: space-between; gap: 12px; }
</style></head><body style="position:relative">
<svg id="c" role="img" aria-label="Growth of 1 for HAA, GEM, GTAA-5, 60/40 and SPY"></svg>
<div class="tip" id="tip"></div>
<script>
const D = __DATA__, ANIMATE = __ANIMATE__;
const svg = document.getElementById("c"), tip = document.getElementById("tip");
const NS = "http://www.w3.org/2000/svg";
const W = svg.clientWidth || 900, H = __H__, L = 44, R = 96, T = 14, B = 30;
svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
const n = D.dates.length;
const all = D.series.flatMap(s => s.values);
const lo = Math.min(...all), hi = Math.max(...all);
const x = i => L + i / (n - 1) * (W - L - R);
const y = v => T + (hi - v) / (hi - lo) * (H - T - B);
function el(tag, attrs, parent) { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); (parent || svg).appendChild(e); return e; }
const step = hi - lo > 6 ? 2 : 1;
for (let v = Math.ceil(lo); v <= hi; v += step) {
  el("line", {x1: L, x2: W - R, y1: y(v), y2: y(v), stroke: "#222c38"});
  el("text", {x: L - 8, y: y(v) + 4, fill: "#8d99a6", "font-size": 11, "text-anchor": "end"}).textContent = v.toFixed(1);
}
for (const [i, yr] of D.years) el("text", {x: x(i), y: H - 8, fill: "#8d99a6", "font-size": 11, "text-anchor": "middle"}).textContent = yr;
const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const pending = [];
D.series.forEach((s, k) => {
  const d = s.values.map((v, i) => (i ? "L" : "M") + x(i).toFixed(1) + " " + y(v).toFixed(1)).join(" ");
  const p = el("path", {d, fill: "none", stroke: s.colour, "stroke-width": s.width, "stroke-linejoin": "round"});
  const label = el("text", {x: W - R + 8, y: y(s.values[n - 1]) + 4, fill: s.colour, "font-size": 12, "font-weight": s.width > 2 ? 700 : 500});
  label.textContent = s.name + " " + s.values[n - 1].toFixed(2);
  if (ANIMATE && !reduce) {
    const len = p.getTotalLength();
    p.style.strokeDasharray = len; p.style.strokeDashoffset = len;
    label.style.opacity = 0;
    pending.push(() => {
      const delay = 150 + k * 260;
      p.animate([{strokeDashoffset: len}, {strokeDashoffset: 0}], {duration: 1100, delay, easing: "cubic-bezier(0.2,0.7,0.2,1)", fill: "forwards"})
       .finished.then(() => { if (s.dash) { p.style.strokeDasharray = s.dash; p.style.strokeDashoffset = 0; } });
      label.animate([{opacity: 0}, {opacity: 1}], {duration: 300, delay: delay + 1000, fill: "forwards"});
    });
  } else if (s.dash) { p.setAttribute("stroke-dasharray", s.dash); }
});
// start the draw-in only when the chart is on screen
if (pending.length) {
  const io = new IntersectionObserver(es => { if (es.some(e => e.isIntersecting)) { io.disconnect(); pending.forEach(f => f()); } },
                                      {threshold: 0.4});
  io.observe(svg);
}
// end labels can collide: nudge them apart
const labels = [...svg.querySelectorAll("text[font-weight]")].sort((a, b) => a.getAttribute("y") - b.getAttribute("y"));
for (let i = 1; i < labels.length; i++) {
  const prev = +labels[i - 1].getAttribute("y"), cur = +labels[i].getAttribute("y");
  if (cur - prev < 14) labels[i].setAttribute("y", prev + 14);
}
const guide = el("line", {y1: T, y2: H - B, stroke: "#5d6975", "stroke-dasharray": "3 3", opacity: 0});
svg.addEventListener("mousemove", e => {
  const r = svg.getBoundingClientRect(); const px = (e.clientX - r.left) * W / r.width;
  const i = Math.max(0, Math.min(n - 1, Math.round((px - L) / (W - L - R) * (n - 1))));
  guide.setAttribute("x1", x(i)); guide.setAttribute("x2", x(i)); guide.setAttribute("opacity", 1);
  tip.innerHTML = "<b>" + D.dates[i] + "</b>" + D.series.slice().reverse().map(s => `<div><span style="color:${s.colour}">${s.name}</span><span>${s.values[i].toFixed(2)}</span></div>`).join("");
  tip.style.display = "block";
  tip.style.left = Math.min(e.clientX - r.left + 14, r.width - 150) + "px"; tip.style.top = "10px";
});
svg.addEventListener("mouseleave", () => { tip.style.display = "none"; guide.setAttribute("opacity", 0); });
</script></body></html>"""
    page = (page.replace("__H__", str(height - 4))
            .replace("__DATA__", json.dumps(data))
            .replace("__ANIMATE__", "true" if animate else "false"))
    st.iframe(page, height=height)


FAMILY_NODES = [
    # key, x, y, title, subtitle, accent (viewBox 960 x 350; boxes 220 x 64)
    ("jt", 10, 20, "Cross-sectional momentum", "Jegadeesh & Titman, 1993", False),
    ("mop", 10, 148, "Time-series momentum", "Moskowitz, Ooi & Pedersen, 2012", False),
    ("faber", 10, 276, "Trend-following allocation", "Faber, 2007", False),
    ("dual", 370, 84, "Dual momentum", "Antonacci, 2012", False),
    ("keller", 370, 252, "Breadth and canary models", "Keller et al., PAA 2016 – BAA 2022", False),
    ("haa", 730, 168, "Hybrid Asset Allocation", "Keller & Keuning, 2023", True),
]
FAMILY_EDGES = [
    # from, to, label (short, so it fits between the columns)
    ("jt", "dual", "relative momentum"),
    ("mop", "dual", "absolute filter"),
    ("faber", "keller", "switch to safety"),
    ("dual", "keller", "dual momentum core"),
    ("keller", "haa", "canary assets"),
    ("dual", "haa", "top 4 + filter"),
]
FAMILY_BOX = (220, 64)


def _family_edge(a, b):
    """SVG path and label position of one arrow between two boxes.

    Boxes in different columns: a curve from the right side of a to the left side
    of b, label in the middle of the gap. Boxes in the same column: a straight
    vertical arrow from the bottom of a to the top of b, label beside it.
    """
    box_w, box_h = FAMILY_BOX
    ax, ay = a
    bx, by = b
    if ax == bx:
        x = ax + box_w / 2
        y1, y2 = ay + box_h, by
        return f"M{x} {y1 + 2} L{x} {y2 - 8}", (x + 12, (y1 + y2) / 2 + 4, "start")
    x1, y1 = ax + box_w, ay + box_h / 2
    x2, y2 = bx, by + box_h / 2
    mid = (x1 + x2) / 2
    return f"M{x1 + 2} {y1} C{mid} {y1} {mid} {y2} {x2 - 8} {y2}", (mid, (y1 + y2) / 2 + 4, "middle")


def family_tree(animate, height=380):
    """SVG diagram of HAA's building blocks. The arrows draw in when the diagram scrolls
    into view (first view only). Below 640 px wide it turns into a simple list."""
    box_w, box_h = FAMILY_BOX
    nodes = {key: (x, y) for key, x, y, *_ in FAMILY_NODES}
    edges, labels = [], []
    for i, (a, b, label) in enumerate(FAMILY_EDGES):
        path, (lx, ly, anchor) = _family_edge(nodes[a], nodes[b])
        delay = 150 + i * 140
        edges.append(f'<path class="edge" style="animation-delay:{delay}ms" d="{path}" marker-end="url(#arrow)"/>')
        # the label sits on a small dark pill, drawn last, so no line or box covers the text
        width = len(label) * 6.1 + 16
        left = lx - width / 2 if anchor == "middle" else lx - 8
        labels.append(f'<g class="elabel" style="animation-delay:{delay + 500}ms">'
                      f'<rect x="{left:.1f}" y="{ly - 13:.1f}" width="{width:.1f}" height="19" rx="9.5"/>'
                      f'<text x="{lx}" y="{ly}" text-anchor="{anchor}">{label}</text></g>')
    boxes = []
    for key, x, y, title, subtitle, accent in FAMILY_NODES:
        css = "node accent" if accent else "node"
        boxes.append(f'<g class="{css}"><rect x="{x}" y="{y}" width="{box_w}" height="{box_h}" rx="12"/>'
                     f'<text x="{x + 16}" y="{y + 28}" class="t">{title}</text>'
                     f'<text x="{x + 16}" y="{y + 48}" class="s">{subtitle}</text></g>')
    items = "".join(f"<li><b>{t}</b><span>{s}</span></li>" for _, _, _, t, s, _ in FAMILY_NODES)
    page = IFRAME_HEAD + """
svg { width: 100%; max-width: 980px; height: auto; display: block; margin: 0 auto; }
.node rect { fill: #11161d; stroke: #2f3c4b; }
.node.accent rect { stroke: #f2c94c; fill: rgba(242,201,76,0.08); }
.node .t { fill: #edf1f4; font-size: 14px; font-family: "Fraunces", Georgia, serif; }
.node .s { fill: #8d99a6; font-size: 11.5px; }
.edge { fill: none; stroke: #6b7886; stroke-width: 1.4; stroke-dasharray: 600; stroke-dashoffset: __OFFSET__; }
.elabel rect { fill: #0b0f14; stroke: #2f3c4b; }
.elabel text { fill: #b6c0ca; font-size: 11px; font-style: italic; }
.elabel { opacity: __LABEL_OPACITY__; }
.go .edge { animation: draw 900ms cubic-bezier(0.2,0.7,0.2,1) forwards; }
.go .elabel { animation: fade 500ms ease forwards; }
@keyframes draw { to { stroke-dashoffset: 0; } }
@keyframes fade { to { opacity: 1; } }
ol { display: none; margin: 0; padding: 0 0 0 1.1rem; }
ol li { margin: 0 0 10px; } ol b { display: block; font-family: "Fraunces", Georgia, serif; font-weight: 500; }
ol span { color: #8d99a6; font-size: 13px; }
@media (max-width: 640px) { svg { display: none; } ol { display: block; } }
@media (prefers-reduced-motion: reduce) {
  .edge { stroke-dashoffset: 0 !important; animation: none !important; }
  .elabel { opacity: 1 !important; animation: none !important; }
}
</style></head><body>
<svg id="tree" viewBox="0 0 960 350" role="img" aria-label="Building blocks of HAA: cross-sectional and time-series momentum lead to dual momentum; trend-following and dual momentum lead to Keller's breadth and canary models; these lead to HAA.">
<defs><marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto">
<path d="M0 0 L10 5 L0 10 z" fill="#6b7886"/></marker></defs>
__EDGES__
__BOXES__
__LABELS__
</svg>
<ol>__ITEMS__</ol>
<script>
// draw the arrows when the diagram is on screen
const tree = document.getElementById("tree");
if (__ANIMATE__) {
  const io = new IntersectionObserver(es => { if (es.some(e => e.isIntersecting)) { io.disconnect(); tree.classList.add("go"); } },
                                      {threshold: 0.45});
  io.observe(tree);
}
</script>
</body></html>"""
    page = (page.replace("__EDGES__", "".join(edges))
            .replace("__BOXES__", "".join(boxes))
            .replace("__LABELS__", "".join(labels))
            .replace("__ITEMS__", items)
            .replace("__ANIMATE__", "true" if animate else "false")
            .replace("__OFFSET__", "600" if animate else "0")
            .replace("__LABEL_OPACITY__", "0" if animate else "1"))
    st.iframe(page, height=height)


# ---------- cover of the Story page ----------

@st.cache_data(show_spinner=False)
def _cover_page(modified):
    """The cover HTML with the baseline data filled in (cached; it never changes)."""
    from haa.cover import cover_json
    page = COVER_FILE.read_text(encoding="utf-8")
    return page.replace("__DATA__", cover_json(baseline_result(), load_prices(False)))


def cover():
    """Full-screen animated cover with the prospectus baseline. The page is the same on
    every rerun, so Streamlit keeps the iframe and the animation does not restart; the
    iframe itself plays the long intro only once per browser session."""
    with st.container(key="cover"):
        st.iframe(_cover_page(COVER_FILE.stat().st_mtime), height=760)


# ---------- order ticket ----------

def order_ticket(orders, leftover, holdings_value, currency, target_label, tc_bps):
    """The order list as a ticket: buys and sells in up/down colours, estimated cost and
    leftover cash. Only formats the numbers from core.order_list."""
    rows = ""
    for _, order in orders.iterrows():
        side = order["Order"]
        css = {"Buy": "buy", "Sell": "sell"}.get(side, "hold")
        rows += (f'<tr class="{css}"><td><span class="side {css}">{side}</span></td>'
                 f'<td class="tk">{html.escape(order["Ticker"])}</td>'
                 f'<td>{order["Shares to trade"]:,.0f}</td>'
                 f'<td>{order["Price"]:,.2f}</td>'
                 f'<td>{order["Trade value"]:,.0f}</td>'
                 f'<td>{order["Current shares"]:,.0f} → {order["Target shares"]:,.0f}</td>'
                 f'<td>{order["Target weight"]:.0%}</td>'
                 f'<td>{order["Estimated cost"]:,.2f}</td></tr>')
    total_cost = orders["Estimated cost"].sum()
    st.html(f"""
<div class="ticket">
  <div class="ticket-head"><span>Target: {html.escape(target_label)}</span>
    <span>Amounts in {currency} · cost estimate {tc_bps:g} bp</span></div>
  <div class="table-wrap"><table class="haa-table ticket-table">
    <thead><tr><th>Side</th><th>ETF</th><th>Shares</th><th>Price</th><th>Trade value</th>
    <th>Shares held → target</th><th>Target weight</th><th>Est. cost</th></tr></thead>
    <tbody>{rows}</tbody></table></div>
  <div class="ticket-foot">
    <div><span>Current holdings value</span><b>{holdings_value:,.0f}</b></div>
    <div><span>Estimated trading cost</span><b>{total_cost:,.2f}</b></div>
    <div title="Whole shares only, rounded down, so a small amount stays in cash."><span>Cash left after trading</span><b>{leftover:,.2f}</b></div>
  </div>
</div>""")


# ---------- crisis cards ----------

def crisis_cards(cards):
    """Three crisis cards. cards: list of dicts with title, when, sparkline (SVG) and rows
    [(name, colour, total_return_text, max_dd_text, total_return_value)]."""
    blocks = ""
    for card in cards:
        rows = ""
        for name, colour, total_text, dd_text, total_value in card["rows"]:
            direction = "up" if total_value >= 0 else "down"
            rows += (f'<tr><td><i class="sw" style="background:{colour}"></i>{html.escape(name)}</td>'
                     f'<td class="{direction}">{total_text}</td><td class="down">{dd_text}</td></tr>')
        blocks += f"""
<article class="crisis-card">
  <h4>{html.escape(card["title"])}</h4>
  <div class="when">{html.escape(card["when"])}</div>
  {card["sparkline"]}
  <table><thead><tr><th>Portfolio</th><th>Total return</th><th>Max drawdown</th></tr></thead>
  <tbody>{rows}</tbody></table>
</article>"""
    st.html(f'<div class="crisis-grid">{blocks}</div>')
