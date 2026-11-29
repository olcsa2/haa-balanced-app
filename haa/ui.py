"""Streamlit helpers shared by all pages: shell (top bar, control strip, home page), cached data and backtests,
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
from haa.content import load_copy
from haa.core import REBALANCE_MONTHS, Params, run_backtest
from haa.data import last_trading_day_of_month, load_snapshot, refresh_with_live

DISCLAIMER = "Educational backtest. Not investment advice."
NOTEBOOK_URL = "https://github.com/olcsa2/haa-balanced-app/blob/main/HAA_simple.ipynb"
REPO_URL = "https://github.com/olcsa2/haa-balanced-app"
STYLE_FILE = Path(__file__).resolve().parent.parent / "assets" / "style.css"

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

# Parameter widget keys and their baseline values (the store keys are p_...)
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
    """Inject assets/fonts.css and assets/style.css once per run (from app.py).

    The font rules go in their own block: if Streamlit's HTML sanitizer ever
    drops them, the rest of the stylesheet still applies.
    """
    st.html(f"<style>{(STYLE_FILE.parent / 'fonts.css').read_text(encoding='utf-8')}</style>")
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
    return [name for name, _, _ in differences(params, use_latest)]


def _setting_text(name, params, use_latest):
    """How one setting is shown in the badge list and the chips."""
    if name == "top_n":
        return str(params.top_n)
    if name == "lookbacks":
        return "-".join(str(x) for x in params.lookbacks) + " months"
    if name == "tc_bps":
        return f"{params.tc_bps:g} bp"
    if name == "use_canary":
        return "on" if params.use_canary else "off"
    if name == "rebalance":
        return REBALANCE_LABELS[params.rebalance].lower()
    if name == "execution":
        return "signal close" if params.execution == "close" else "next trading day close"
    if name == "turnover_model":
        return "target-to-target" if params.turnover_model == "target" else "drift-adjusted"
    if name == "period":
        return f"{params.start or 'start'} – {params.end or 'end'}" if (params.start or params.end) else "full sample"
    if name == "data":
        return "latest snapshot" if use_latest else "frozen prospectus snapshot"
    raise KeyError(name)


SETTINGS = ["top_n", "lookbacks", "tc_bps", "use_canary", "rebalance", "execution", "turnover_model", "period", "data"]


def differences(params, use_latest):
    """(setting, current text, prospectus text) for every setting that differs from the baseline.
    The latest-data toggle and the display period count as differences."""
    base = Params()
    out = []
    for name in SETTINGS:
        now, then = _setting_text(name, params, use_latest), _setting_text(name, base, False)
        if now != then:
            out.append((name, now, then))
    return out


def badge_html(params, use_latest, pulse=False):
    """'Matches prospectus', or 'N settings differ from prospectus' (warning colour) with the
    list of differences on hover or click (a <details> element, no script needed)."""
    t = load_copy()["topbar"]
    diffs = differences(params, use_latest)
    if not diffs:
        extra = " pulse" if pulse else ""
        return f'<span class="badge match{extra}" title="{html.escape(t["badge_match_hint"])}">✓ {html.escape(t["badge_match"])}</span>'
    label = t["badge_differ_one"] if len(diffs) == 1 else t["badge_differ_many"].format(n=len(diffs))
    items = "".join(f"<li>{html.escape(t['diff_item'].format(label=t['diff_labels'][name], value=now, base=then))}</li>"
                    for name, now, then in diffs)
    return (f'<details class="badge-wrap"><summary class="badge differ">{html.escape(label)}</summary>'
            f'<div class="diff-list" role="tooltip"><b>{html.escape(t["badge_list_title"])}</b><ul>{items}</ul></div></details>')


def _badge_should_pulse(params, use_latest):
    """Pulse once when the parameters (re)turn to the baseline."""
    matches = not differences(params, use_latest)
    previous = st.session_state.get("_badge_matched")
    st.session_state["_badge_matched"] = matches
    return matches and previous is not True


# The mark: a bear (cool, ear, left) and a bull (accent, horn, right) locked
# together in one circle, so neither side wins: the "Balanced" in the name.
# On load the two struggle once and settle level; hovering the brand replays it.
LOGO_IMG = ('<img class="haa-mark" src="app/static/logo.svg" width="34" height="31" '
            'alt="HAA-Balanced logo: a bull and a bear locked together">')


def topbar(pages, current, params, use_latest):
    """Sticky top bar on every page: wordmark (with the disclaimer under it), page tabs,
    the data snapshot pill and the baseline badge. Words come from content/home_copy.yaml.

    The tabs are st.page_link elements (Streamlit's own top navigation can hold
    neither the pill nor the badge). The active tab carries a CSS anchor; a
    single capsule slides to it.
    """
    t = load_copy()["topbar"]
    prices = load_prices(use_latest)
    pill = (t["latest"] if use_latest else t["snapshot"]).format(date=f"{prices.index[-1]:%d %b %Y}")
    pulse = _badge_should_pulse(params, use_latest)
    with st.container(key="topbar", horizontal=True, vertical_alignment="center", gap="medium"):
        with st.container(key="brand", horizontal=True, vertical_alignment="center", width="content", gap=None):
            st.html(LOGO_IMG)       # an <img>: st.html strips inline SVG; the SVG file animates itself
            with st.container(key="brand_text", width="content", gap=None):
                st.page_link(pages[0], label=t["wordmark"])
                st.html(f'<span class="tb-disclaimer">{html.escape(t["disclaimer"])}</span>')
        with st.container(key="nav", horizontal=True, vertical_alignment="center", gap=None):
            for page in pages:
                with st.container(key=f"nav_{_slug(page)}", width="content"):
                    st.page_link(page, label=page.title)
        with st.container(key="tools", horizontal=True, vertical_alignment="center", width="content", gap="small"):
            st.html(f'<span class="pill"><span class="dot"></span>{html.escape(pill)}</span>'
                    f"{badge_html(params, use_latest, pulse)}")
    active = f".st-key-nav_{_slug(current)} [data-testid='stPageLink-NavLink']"
    st.html(f"<style>{active} {{ anchor-name: --nav-active; }} {active} p {{ color: var(--text) !important; }}"
            f"@supports not (anchor-name: --a) {{ {active} {{ background: rgba(242,201,76,0.12) !important;"
            f" box-shadow: inset 0 0 0 1px rgba(242,201,76,0.32); }} }}</style>")


def skeleton(lines=3, tall=True):
    """Shimmer placeholder HTML for content that is still being computed."""
    blocks = '<div class="tall"></div>' if tall else ""
    widths = [92, 76, 84, 60]
    for i in range(lines):
        blocks += f'<div style="width:{widths[i % 4]}%"></div>'
    return f'<div class="skeleton" aria-busy="true" aria-label="Loading">{blocks}</div>'


# ---------- parameters: the store, the control strip and the Adjust dialog ----------
#
# The settings live in "store" keys (p_...) in session state, so they persist
# across pages. The Adjust dialog edits staged copies (d_...) and writes them to
# the store only on Apply, so moving a slider reruns only the dialog, not the
# backtest.

def _store_key(widget_key):
    return "p_" + widget_key[2:]


def _dialog_key(widget_key):
    return "d_" + widget_key[2:]


def init_store():
    """Put the baseline values in the store the first time (once per session)."""
    for key, value in DEFAULTS.items():
        st.session_state.setdefault(_store_key(key), value)
    st.session_state.setdefault("p_period", None)


def reset_to_baseline():
    """Callback of the reset button: every parameter back to the prospectus baseline."""
    for key, value in DEFAULTS.items():
        st.session_state[_store_key(key)] = value
    st.session_state["p_period"] = None


def _months(params, use_latest):
    """Months of the full backtest for these parameters (choices of the display period)."""
    return [m.strftime("%Y-%m") for m in cached_backtest(params, use_latest).returns.index]


def _params_from(values):
    """Params (without display period) and use_latest from a dict of store or dialog values."""
    lookbacks = values["lookbacks"] or list(config.LOOKBACKS)
    params = Params(top_n=int(values["top_n"]), lookbacks=tuple(sorted(lookbacks)), tc_bps=float(values["tc_bps"]),
                    use_canary=bool(values["canary"]), rebalance=values["rebalance"], execution=values["execution"],
                    turnover_model=values["turnover"])
    return params, bool(values["latest"])


def params_from_store():
    """(params, use_latest) from the stored values, display period included."""
    init_store()
    s = st.session_state
    params, use_latest = _params_from({key[2:]: s[_store_key(key)] for key in DEFAULTS})
    period = s.get("p_period")
    months = _months(params, use_latest)
    if not period or period[0] not in months or period[1] not in months:
        return params, use_latest
    start = None if period[0] == months[0] else period[0]
    end = None if period[1] == months[-1] else period[1]
    return replace(params, start=start, end=end), use_latest


def _chips(params, use_latest):
    """Short labels of the current settings: (setting, text)."""
    return [
        ("top_n", f"Top {params.top_n}"),
        ("lookbacks", "-".join(str(x) for x in params.lookbacks)),
        ("tc_bps", f"{params.tc_bps:g} bp"),
        ("use_canary", "Canary on" if params.use_canary else "Canary off"),
        ("rebalance", REBALANCE_LABELS[params.rebalance]),
        ("execution", "Close" if params.execution == "close" else "Next day"),
        ("turnover_model", "Target turnover" if params.turnover_model == "target" else "Drift turnover"),
        ("data", "Latest data" if use_latest else "Prospectus data"),
        ("period", f"{params.start or 'start'} – {params.end or 'end'}" if (params.start or params.end) else "Full sample"),
    ]


def _open_adjust():
    """Callback of the Adjust button: stage the current settings for the dialog."""
    for key in DEFAULTS:
        st.session_state[_dialog_key(key)] = st.session_state[_store_key(key)]
    st.session_state["d_period"] = st.session_state.get("p_period")


def control_strip(page_slug):
    """One line under the top bar: chips with the current settings (a chip stays highlighted
    while it differs from the prospectus), Adjust (opens the dialog) and Reset to baseline."""
    t = load_copy()["topbar"]
    params, use_latest = current_params()
    differing = {name for name, _, _ in differences(params, use_latest)}
    chips = "".join(f'<span class="chip{" off" if name in differing else ""}">{html.escape(text)}</span>'
                    for name, text in _chips(params, use_latest))
    with st.container(key="strip", horizontal=True, vertical_alignment="center", gap="small"):
        st.html(f'<div class="chips" aria-label="Current settings">{chips}</div>')
        if st.button(t["adjust"], key=f"adjust_{page_slug}", icon=":material/tune:", on_click=_open_adjust):
            adjust_dialog()
        st.button(t["reset"], on_click=reset_to_baseline, key="strip_reset", type="tertiary", disabled=not differing)


def _group(title):
    st.html(f'<div class="deck-label">{title}</div>')


@st.dialog("Assumptions", width="large")
def adjust_dialog():
    """All parameter controls, staged in d_... keys; Apply writes them to the store and reruns.
    Esc, the close icon and a click on the backdrop close the dialog without applying."""
    t = load_copy()["topbar"]
    s = st.session_state
    if "d_top_n" not in s:                            # opened without the callback (should not happen)
        _open_adjust()
    st.html(f'<p class="deck-note">{html.escape(t["dialog_note"])}</p>')
    signal, portfolio, costs, sample = st.columns(4, gap="medium")
    with signal:
        _group("Signal")
        st.toggle("Canary rule (TIP) on", key="d_canary",
                  help="When on, a TIP momentum score of zero or less sends 100% to the better of BIL and IEF.")
        st.multiselect("Momentum lookbacks (months)", LOOKBACK_CHOICES, key="d_lookbacks",
                       help="Momentum score = average return over these windows.")
        if not s["d_lookbacks"]:
            st.warning("Choose at least one lookback; 1, 3, 6, 12 is used.")
    with portfolio:
        _group("Portfolio")
        st.slider("Offensive ETFs held (TOP_N)", 1, len(config.OFFENSIVE), key="d_top_n",
                  help="How many of the 8 offensive ETFs are held, 1/N each.")
        st.radio("Rebalance frequency", list(REBALANCE_LABELS), key="d_rebalance", format_func=REBALANCE_LABELS.get,
                 help="Signals are computed every month; holdings are reset to target only on these dates.")
    with costs:
        _group("Costs &amp; execution")
        st.number_input("Transaction cost (bp per dollar traded)", 0.0, 200.0, step=1.0, key="d_tc_bps")
        st.radio("Execution price", list(EXECUTION_LABELS), key="d_execution", format_func=EXECUTION_LABELS.get,
                 help="Trade at the same close as the signal (notebook) or at the next trading day's close.")
        st.radio("Turnover model", list(TURNOVER_LABELS), key="d_turnover", format_func=TURNOVER_LABELS.get,
                 help="Target-to-target ignores weight drift inside the month; drift-adjusted includes it.")
    with sample:
        _group("Sample")
        st.toggle("Extend sample to latest data", key="d_latest",
                  help="Use the daily-updated snapshot instead of the frozen prospectus snapshot.")
        staged, latest = _params_from({key[2:]: s[_dialog_key(key)] for key in DEFAULTS})
        months = _months(staged, latest)
        period = s.get("d_period")
        if not period or period[0] not in months or period[1] not in months:
            s["d_period"] = (months[0], months[-1])
        st.select_slider("Display period", options=months, key="d_period",
                         help="Measures and charts use only these months. The strategy itself always runs on the full sample.")
    with st.container(horizontal=True, horizontal_alignment="right", gap="small"):
        cancel = st.button(t["cancel"], key="d_cancel")
        apply = st.button(t["apply"], key="d_apply", type="primary")
    if apply:
        for key in DEFAULTS:
            s[_store_key(key)] = s[_dialog_key(key)]
        period = tuple(s["d_period"])
        s["p_period"] = None if period == (months[0], months[-1]) else period
        st.rerun()
    if cancel:
        st.rerun()


def _slug(page):
    return "".join(ch for ch in page.title.lower() if ch.isalnum())


def current_params():
    """Parameters set under Adjust (computed by app.py before the page runs)."""
    return st.session_state["params"], st.session_state["use_latest"]


def current_result():
    """Backtest result for the current parameters."""
    params, use_latest = current_params()
    return cached_backtest(params, use_latest)


# ---------- home page ----------

@st.cache_data(show_spinner=False, max_entries=4)
def _home_parts(files_modified):
    """Everything the home page shows (cached; rebuilt only when a source file changes)."""
    from haa.landing import build
    from haa.related import race
    base = baseline_result()
    race_returns, race_turnover = race(base)
    after = cached_backtest(Params(start="2023-03"), True)
    return build(base, load_prices(False), race_returns, race_turnover, after)


def home():
    """The home page: the hero frame (sized by CSS to the window), then the story sections.
    Every chart frame has a fixed height, so nothing moves after load."""
    from haa.content import COPY_FILE
    from haa.landing import FRAME_CSS, FRAME_JS, HEIGHTS
    files = (COPY_FILE, FRAME_CSS, FRAME_JS, config.LATEST_FILE, Path(__file__).parent / "landing.py")
    parts = _home_parts(tuple(f.stat().st_mtime for f in files))
    with st.container(key="hero"):
        st.iframe(parts["hero"], height=760)
    with st.container(key="story"):
        st.html(parts["drawdowns_head"])
        st.iframe(parts["drawdowns"], height=HEIGHTS["drawdowns"])
        st.html(parts["drawdowns_after"])
        st.html(parts["allocation_head"])
        st.iframe(parts["allocation"], height=HEIGHTS["allocation"])
        st.html(parts["ranking_head"])
        st.iframe(parts["ranking"], height=HEIGHTS["ranking"])
        st.html(parts["origins_head"] + parts["timeline"] + parts["tree_head"])
        st.iframe(parts["tree"], height=HEIGHTS["tree"])
        st.html(parts["relatives"])
        st.html(parts["race_head"])
        st.iframe(parts["race"], height=HEIGHTS["race"])
        st.html(parts["race_after"])
        st.html(parts["results_head"] + parts["results"])
        end = parts["end"]
        st.html(f'<div class="home-head"><h2 class="home-h2">{html.escape(end["title"])}</h2>'
                f'<p class="home-lede">{html.escape(end["text"])}</p></div>')
        with st.container(key="home_cta", horizontal=True, gap="small"):
            st.page_link("app_pages/1_Backtest.py", label=end["button_backtest"])
            st.page_link("app_pages/3_Live_signal.py", label=end["button_live"])
        st.html(f'<p class="home-note">{html.escape(end["disclaimer"])} {html.escape(end["no_broker"])}</p>' + parts["sources"])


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
@font-face { font-family: "Fraunces"; src: url("app/static/fonts/fraunces-latin-standard-normal.woff2") format("woff2"); font-weight: 100 900; font-display: swap; }
@font-face { font-family: "Hanken Grotesk"; src: url("app/static/fonts/hanken-grotesk-latin-wght-normal.woff2") format("woff2"); font-weight: 100 900; font-display: swap; }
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
@font-face { font-family: "Fraunces"; src: url("app/static/fonts/fraunces-latin-standard-normal.woff2") format("woff2"); font-weight: 100 900; }
@font-face { font-family: "Hanken Grotesk"; src: url("app/static/fonts/hanken-grotesk-latin-wght-normal.woff2") format("woff2"); font-weight: 100 900; }
:root { color-scheme: dark; }
html, body { margin: 0; background: transparent; color: #edf1f4; font-family: "Hanken Grotesk", system-ui, sans-serif;
             font-variant-numeric: tabular-nums; }
.panel { box-sizing: border-box; border: 1px solid #222c38; border-radius: 14px; background: #11161d; padding: 16px 18px; }
.k { font-size: 12.5px; color: #8d99a6; }
.big { font-family: "Fraunces", Georgia, serif; font-weight: 480; letter-spacing: -0.02em; }
"""


def canary_gauge(key, provisional, official, height=300):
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
.val { text-align: center; margin-top: 2px; }
.val .big { font-size: 40px; }
.state { display: inline-block; margin-top: 6px; padding: 3px 10px; border-radius: 999px; font-size: 12px; font-weight: 600; }
@media (prefers-reduced-motion: reduce) { #needle { transition: none; } }
</style></head><body><div class="wrap" role="img" aria-label="__ARIA__">
<svg viewBox="0 0 320 206">
  <path d="M 30 160 A 130 130 0 0 1 160 30" fill="none" stroke="#3fb6a8" stroke-opacity="__DEF_OP__" stroke-width="12"/>
  <path d="M 160 30 A 130 130 0 0 1 290 160" fill="none" stroke="#4cc38a" stroke-opacity="__OFF_OP__" stroke-width="12"/>
  <line x1="160" y1="20" x2="160" y2="42" stroke="#edf1f4" stroke-width="2"/>
  <text x="160" y="13" fill="#8d99a6" font-size="10.5" text-anchor="middle">0%</text>
  <text x="30" y="182" fill="#8d99a6" font-size="11" text-anchor="middle">__LOW__</text>
  <text x="290" y="182" fill="#8d99a6" font-size="11" text-anchor="middle">__HIGH__</text>
  <text x="16" y="199" fill="__DEF_TXT__" font-size="10" font-weight="600" text-anchor="start" letter-spacing="1.4">DEFENSIVE</text>
  <text x="304" y="199" fill="__OFF_TXT__" font-size="10" font-weight="600" text-anchor="end" letter-spacing="1.4">OFFENSIVE</text>
  <g transform="rotate(__OFFICIAL__ 160 160)"><line x1="160" y1="22" x2="160" y2="40" stroke="#edf1f4" stroke-opacity="0.55" stroke-width="3"/></g>
  <g id="needle" style="transform: rotate(__START__deg)">
    <line x1="160" y1="160" x2="160" y2="66" stroke="#0b0f14" stroke-width="6" stroke-linecap="round"/>
    <line x1="160" y1="160" x2="160" y2="66" stroke="#f2c94c" stroke-width="2.5" stroke-linecap="round"/>
  </g>
  <circle cx="160" cy="160" r="7" fill="#f2c94c" stroke="#0b0f14" stroke-width="2"/>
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
            .replace("__DEF_OP__", "0.25" if provisional > 0 else "0.85")
            .replace("__OFF_OP__", "0.85" if provisional > 0 else "0.25")
            .replace("__DEF_TXT__", "#5d6975" if provisional > 0 else "#3fb6a8")
            .replace("__OFF_TXT__", "#4cc38a" if provisional > 0 else "#5d6975")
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
