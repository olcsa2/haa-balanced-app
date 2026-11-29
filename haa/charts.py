"""Plotly figures with one dark template ("haa_dark") and fixed series colours.

Colours follow DESIGN.md: HAA in canary yellow (always the thickest line, drawn
last), 60/40 cool blue, SPY warm. The strategy state uses its own pair of
colours: offensive (green) and shelter (teal).
"""

import base64
import html

import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio
from plotly.subplots import make_subplots

from haa import config

INK = "#0b0f14"
SURFACE = "#11161d"
RAISED = "#18202a"
LINE = "#222c38"
LINE_STRONG = "#2f3c4b"
TEXT = "#edf1f4"
MUTED = "#8d99a6"
ACCENT = "#f2c94c"
COOL = "#8fb3d9"
WARM = "#c98f6b"
UP = "#4cc38a"
DOWN = "#ef6b6b"
SHELTER = "#3fb6a8"

BODY_FONT = "Hanken Grotesk, system-ui, -apple-system, Segoe UI, sans-serif"
DISPLAY_FONT = "Fraunces, Georgia, serif"

SERIES_COLORS = {
    config.HAA_NET: ACCENT,
    config.HAA_GROSS: "#c9a94a",
    config.BENCH_6040: COOL,
    config.BENCH_SPY: WARM,
}
SHORT_NAMES = {config.HAA_NET: "HAA", config.BENCH_6040: "60/40", config.BENCH_SPY: "SPY"}

# Asset groups: equities in cool blues, real assets in earth tones,
# Treasuries in teals close to the shelter colour, cash in neutral grey.
ASSET_GROUPS = [
    ("Cash", ["BIL"]),
    ("Treasuries", ["IEF", "TLT"]),
    ("Real assets", ["DBC", "VNQ"]),
    ("Equities", ["SPY", "IWM", "VEA", "VWO"]),
]
ASSET_COLORS = {
    "BIL": "#6b7680",
    "IEF": "#3fb6a8", "TLT": "#2b8a80",
    "DBC": "#9c7a5b", "VNQ": "#c2a283",
    "SPY": "#4f7fc0", "IWM": "#6f9ad3", "VEA": "#8fb3e0", "VWO": "#b4cdea",
    "TIP": ACCENT, "AGG": "#7d8a97",
}

REGIME_STYLE = {
    # state: (bar height, colour, label); heights differ so the ribbon reads without colour
    "offensive": (0.45, "rgba(76, 195, 138, 0.32)", "Offensive"),
    "partial": (0.72, "rgba(63, 182, 168, 0.6)", "Partly defensive"),
    "defensive": (1.0, "rgba(63, 182, 168, 0.95)", "Fully defensive (canary)"),
}

CRISIS_SHORT = {          # the same labels as on the home page
    "GFC (partial): Aug 2008 - Mar 2009": "GFC 2008",
    "COVID: Feb - Apr 2020": "COVID 2020",
    "Inflation/rates: Jan - Dec 2022": "Rates 2022",
}
CRISIS_FILL = "rgba(239, 107, 107, 0.08)"     # home page .band
CRISIS_LINE = "rgba(239, 107, 107, 0.55)"     # home page .clabel border
CRISIS_TEXT = "#f0a7a7"                       # home page .clabel text
MONO_FONT = '"JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, monospace'

pio.templates["haa_dark"] = go.layout.Template(layout=go.Layout(
    font=dict(family=BODY_FONT, color=MUTED, size=12),
    title=dict(font=dict(family=DISPLAY_FONT, color=TEXT, size=17), x=0, xanchor="left"),
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    colorway=[ACCENT, COOL, WARM, SHELTER, UP, DOWN],
    xaxis=dict(gridcolor=LINE, linecolor=LINE, zeroline=False, showline=False, ticks="",
               automargin=True, tickfont=dict(color=MUTED), title=dict(font=dict(color=MUTED))),
    yaxis=dict(gridcolor=LINE, linecolor=LINE, zeroline=False, showline=False, ticks="",
               automargin=True, tickfont=dict(color=MUTED), title=dict(font=dict(color=MUTED, size=11))),
    hoverlabel=dict(bgcolor=RAISED, bordercolor=LINE_STRONG,
                    font=dict(family=BODY_FONT, color=TEXT, size=12)),
    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0,
                font=dict(color=MUTED), bgcolor="rgba(0,0,0,0)"),
    margin=dict(l=8, r=8, t=30, b=8),
    hovermode="x unified",
))
pio.templates.default = "haa_dark"

LAYOUT = dict(height=420)
PLAIN_CONFIG = {"displayModeBar": False}
ZOOM_CONFIG = {"displayModeBar": "hover", "displaylogo": False,
               "modeBarButtonsToRemove": ["lasso2d", "select2d", "toImage"]}


def _ordered(names):
    """Benchmarks first, HAA last, so the HAA line is drawn on top."""
    first = [n for n in names if n != config.HAA_NET]
    last = [n for n in names if n == config.HAA_NET]
    return first + last


def _line(name, x, y, width=None):
    hero = name == config.HAA_NET
    return go.Scatter(
        x=x, y=y, name=SHORT_NAMES.get(name, name), mode="lines",
        line=dict(color=SERIES_COLORS.get(name, MUTED), width=width or (2.8 if hero else 1.6)),
    )


def _end_labels(fig, frame, fmt, row=None, col=None, plot_px=320, min_gap=15):
    """Direct labels at the end of each line, instead of a legend.

    Labels whose lines end close together are pushed apart (yshift in pixels),
    so they never print over each other. plot_px is the approximate plot height.
    """
    ends = []
    for name in _ordered(list(frame.columns)):
        last = frame[name].dropna()
        if not last.empty:
            ends.append((name, last.index[-1], float(last.iloc[-1])))
    if not ends:
        return
    lo, hi = float(frame.min().min()), float(frame.max().max())
    span = (hi - lo) or 1.0
    # pixel height of each end point, then spread upwards where two are too close
    order = sorted(ends, key=lambda e: e[2])
    shifts, previous = {}, None
    for name, _, value in order:
        px = (value - lo) / span * plot_px
        placed = px if previous is None else max(px, previous + min_gap)
        shifts[name] = placed - px
        previous = placed
    for name, x, value in ends:
        fig.add_annotation(
            x=x, y=value, text=f"{SHORT_NAMES.get(name, name)} {fmt(value)}",
            xanchor="left", yanchor="middle", showarrow=False, xshift=6, yshift=shifts[name],
            font=dict(color=SERIES_COLORS.get(name, MUTED), size=11.5,
                      family=BODY_FONT), row=row, col=col,
        )


def line_chart(frame, title, y_title, percent=False, log=False):
    """Line chart of several series (columns), coloured by SERIES_COLORS."""
    fig = go.Figure()
    for name in _ordered(list(frame.columns)):
        fig.add_trace(_line(name, frame.index, frame[name]))
    fig.update_layout(title=title, yaxis_title=y_title, **LAYOUT)
    if percent:
        fig.update_yaxes(tickformat=".0%")
    else:
        fig.update_yaxes(tickformat=".2f")
    if log:
        fig.update_yaxes(type="log")
    return fig


def cumulative_chart(wealth, tc_bps):
    """Growth of 1 for HAA (net), 60/40 and SPY."""
    return line_chart(wealth, f"Growth of 1 (HAA net of {tc_bps:g} bp costs)", "Portfolio value")


def cumulative_story(wealth, regime, height=520):
    """Growth of 1 with shaded crisis windows and the regime ribbon underneath.

    wealth: monthly growth of 1 (columns HAA (net), 60/40, SPY).
    regime: output of metrics.regime_series for the same months.
    """
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.87, 0.13],
                        vertical_spacing=0.035)
    for name in _ordered(list(wealth.columns)):
        fig.add_trace(_line(name, wealth.index, wealth[name]), row=1, col=1)

    # crisis windows (only those inside the plotted range)
    first, last = wealth.index[0], wealth.index[-1]
    # one label row; a window whose right-hand neighbour starts within three years gets
    # its text on the left of its tick, so labels never collide, even on a phone
    windows = []
    for crisis, (start, end) in config.CRISES.items():
        x0 = pd.Timestamp(start) - pd.offsets.MonthEnd(1)
        x1 = pd.Timestamp(end) + pd.offsets.MonthEnd(0)
        if x1 < first or x0 > last:
            continue
        windows.append((crisis, max(x0, first), min(x1, last)))
    for k, (crisis, x0, x1) in enumerate(windows):
        fig.add_vrect(x0=x0, x1=x1, fillcolor=CRISIS_FILL, line_width=0, layer="below", row=1, col=1)
        crowded = False          # one row, as on the home page (phones: see style.css, crisis labels)
        # styled like the home page: a thin red tick, light red mono text above the plot area
        fig.add_annotation(x=x0, y=1, yref="y domain", text=f"<b>{CRISIS_SHORT.get(crisis, crisis)}</b>",
                           showarrow=False, xanchor="right" if crowded else "left", yanchor="bottom",
                           xshift=-4 if crowded else 4, yshift=3,
                           font=dict(size=10.5, color=CRISIS_TEXT, family=MONO_FONT), row=1, col=1)
        fig.add_annotation(x=x0, y=1, yref="y domain", text="", showarrow=True, arrowhead=0,
                           arrowwidth=1, arrowcolor=CRISIS_LINE, ax=0, ay=-14, axref="pixel",
                           ayref="pixel", yshift=1, row=1, col=1)

    _end_labels(fig, wealth, lambda v: f"{v:.2f}", row=1, col=1, plot_px=height * 0.7)

    # regime ribbon: one bar per month
    for state, (height_value, colour, label) in REGIME_STYLE.items():
        months = regime.index[regime["state"] == state]
        if len(months) == 0:
            continue
        hover = []
        for month in months:
            row = regime.loc[month]
            hover.append(f"{month:%b %Y} · {label}<br>TIP momentum {row['tip_momentum']:+.2%}"
                         f"<br>Defensive slots {row['defensive_share']:.0%}")
        fig.add_trace(go.Bar(
            x=months, y=[height_value] * len(months), name=label, marker_color=colour,
            marker_line_width=0, width=26 * 86400000, hovertext=hover, hoverinfo="text",
            showlegend=False,
        ), row=2, col=1)
    fired = regime.index[regime["canary_fired"]]
    if len(fired) > 0:
        fig.add_trace(go.Scatter(
            x=fired, y=[1.12] * len(fired), mode="markers", name="Canary fired",
            marker=dict(symbol="line-ns", size=9, line=dict(color=ACCENT, width=1.6)),
            hovertemplate="%{x|%b %Y} · canary fired<extra></extra>", showlegend=False,
        ), row=2, col=1)

    fig.update_layout(height=height, showlegend=False, bargap=0, hovermode="x unified",
                      margin=dict(l=8, r=86, t=44, b=8))
    fig.update_yaxes(tickformat=".1f", title_text="Growth of 1", row=1, col=1)
    fig.update_yaxes(visible=False, range=[0, 1.2], row=2, col=1)
    # fixed range: the ribbon bars would otherwise pad the axis past the last month
    x_range = [first - pd.Timedelta(days=10), last + pd.Timedelta(days=20)]
    fig.update_xaxes(showgrid=False, range=x_range, row=2, col=1)
    fig.update_xaxes(showgrid=False, range=x_range, row=1, col=1)
    return fig


def drawdown_chart(wealth, label):
    """Drawdown from the previous peak (month-end or daily data)."""
    drawdown = wealth / wealth.cummax() - 1
    fig = go.Figure()
    for name in _ordered(list(drawdown.columns)):
        trace = _line(name, drawdown.index, drawdown[name])
        if name == config.HAA_NET:
            trace.update(fill="tozeroy", fillcolor="rgba(242, 201, 76, 0.08)")
        fig.add_trace(trace)
    fig.update_layout(height=360, showlegend=False, margin=dict(l=8, r=8, t=12, b=8))
    fig.update_yaxes(tickformat=".0%", title_text=f"Drawdown ({label})")
    fig.update_xaxes(showgrid=False)
    return fig


GROUP_COLORS = {
    "Cash": "#6b7680",
    "Treasuries": "#3fb6a8",
    "Real assets": "#b08f6f",
    "Equities": "#6f9ad3",
}


def weights_area(executed_weights, regime):
    """Stacked weights held each month by asset group (cash, Treasuries, real assets,
    equities). The hover lists the month's individual holdings and the TIP momentum."""
    fig = go.Figure()
    for group, tickers in ASSET_GROUPS:
        present = [t for t in tickers if t in executed_weights]
        group_weight = executed_weights[present].sum(axis=1)
        if not (group_weight > 1e-9).any():
            continue
        fig.add_trace(go.Scatter(
            x=executed_weights.index, y=group_weight, name=f"{group} ({', '.join(present)})",
            mode="lines", stackgroup="w", line=dict(width=0, shape="hv"),
            fillcolor=GROUP_COLORS[group], hoverinfo="skip",
        ))

    # one invisible trace carries the hover text for each month
    hover = []
    for month in executed_weights.index:
        held = executed_weights.loc[month]
        parts = []
        for ticker in held.index:
            if held[ticker] > 1e-9:
                parts.append(f"{ticker} {held[ticker]:.0%}")
        state = ""
        if month in regime.index:
            state = (f"<br>{REGIME_STYLE[regime.loc[month, 'state']][2]} · "
                     f"TIP momentum {regime.loc[month, 'tip_momentum']:+.2%}")
        hover.append(f"<b>{month:%b %Y}</b><br>" + " · ".join(parts) + state)
    fig.add_trace(go.Scatter(x=executed_weights.index, y=[1.0] * len(executed_weights),
                             mode="lines", line=dict(width=0), hovertext=hover,
                             hoverinfo="text", showlegend=False))

    fig.update_layout(height=360, hovermode="x", margin=dict(l=8, r=8, t=40, b=8),
                      legend=dict(orientation="h", y=1.02, yanchor="bottom", font=dict(size=11.5)))
    fig.update_yaxes(tickformat=".0%", range=[0, 1])
    fig.update_xaxes(showgrid=False)
    return fig


def weights_chart(executed_weights):
    """Stacked area of the weights held each month (only ETFs held at least once)."""
    fig = go.Figure()
    for ticker in executed_weights.columns:
        if not (executed_weights[ticker] > 1e-9).any():
            continue
        fig.add_trace(go.Scatter(
            x=executed_weights.index, y=executed_weights[ticker], name=ticker,
            mode="lines", stackgroup="one", line=dict(width=0, shape="hv"),
            fillcolor=ASSET_COLORS.get(ticker), marker=dict(color=ASSET_COLORS.get(ticker)),
        ))
    fig.update_layout(title="Portfolio weights held each month", **LAYOUT)
    fig.update_yaxes(tickformat=".0%", range=[0, 1])
    return fig


def weights_bar(weights_by_label, title):
    """Grouped bars comparing weight sets, e.g. official vs provisional."""
    fig = go.Figure()
    palette = [ACCENT, COOL, WARM]
    for i, (label, weights) in enumerate(weights_by_label.items()):
        fig.add_trace(go.Bar(x=list(weights.index), y=list(weights.values), name=label,
                             marker_color=palette[i % len(palette)],
                             text=[f"{w:.0%}" for w in weights.values], textposition="outside"))
    fig.update_layout(title=title, barmode="group", **{**LAYOUT, "hovermode": "closest"})
    fig.update_yaxes(tickformat=".0%", range=[0, 1.1])
    return fig


def heatmap(table, title, value_format=".2f"):
    """Heatmap of a table (rows x columns), with the values written in the cells."""
    text = []
    for row in table.index:
        text.append([format(v, value_format) for v in table.loc[row]])
    fig = go.Figure(go.Heatmap(
        z=table.values, x=[str(c) for c in table.columns], y=[str(r) for r in table.index],
        text=text, texttemplate="%{text}", colorscale="Blues", showscale=True,
    ))
    fig.update_layout(title=title, **{**LAYOUT, "hovermode": "closest", "height": 360})
    return fig


def sharpe_heatmap(table, benchmark_sharpe, baseline_cell):
    """Sharpe heatmap (rows TOP_N, columns cost) on a diverging scale centred on the
    60/40 Sharpe ratio: better than the benchmark leans blue, worse leans red.

    baseline_cell: (row label, column label) outlined as the prospectus baseline.
    """
    rows = [str(r) for r in table.index]
    cols = [str(c) for c in table.columns]
    low = float(table.values.min())
    high = float(table.values.max())
    reach = max(high - benchmark_sharpe, benchmark_sharpe - low, 0.05)
    fig = go.Figure(go.Heatmap(
        z=table.values, x=cols, y=rows, zmid=benchmark_sharpe,
        zmin=benchmark_sharpe - reach, zmax=benchmark_sharpe + reach,
        colorscale=[[0.0, "#b5484a"], [0.35, "#5a2f35"], [0.5, "#1a222c"],
                    [0.65, "#244a6b"], [1.0, "#4f8fd0"]],
        xgap=3, ygap=3, showscale=False,
        hovertemplate="%{y} · %{x}<br>Sharpe %{z:.2f}<extra></extra>",
    ))
    # cell labels: always light text, the darkest cells are near the benchmark value
    for i, row in enumerate(table.index):
        for j, col in enumerate(table.columns):
            value = float(table.loc[row, col])
            sign = "▲" if value > benchmark_sharpe else ("▼" if value < benchmark_sharpe else "=")
            fig.add_annotation(x=cols[j], y=rows[i], text=f"{value:.2f} <span style='font-size:9px'>{sign}</span>",
                               showarrow=False, font=dict(color=TEXT, size=13, family=BODY_FONT))
    row_label, col_label = baseline_cell
    if row_label in rows and col_label in cols:
        r, c = rows.index(row_label), cols.index(col_label)
        fig.add_shape(type="rect", x0=c - 0.5, x1=c + 0.5, y0=r - 0.5, y1=r + 0.5,
                      line=dict(color=ACCENT, width=2), xref="x", yref="y")
    fig.update_layout(height=340, hovermode="closest", margin=dict(l=8, r=8, t=8, b=8))
    fig.update_xaxes(side="top", showgrid=False, title_text="Transaction cost per dollar traded")
    fig.update_yaxes(showgrid=False, autorange="reversed", title_text="ETFs held")
    return fig


def canary_gauge(value):
    """Gauge of the canary momentum. Below zero = defence mode."""
    limit = max(0.05, abs(value) * 1.5)
    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=value * 100,
        number=dict(suffix=" %", valueformat=".2f", font=dict(color=TEXT)),
        title=dict(text="TIP momentum (0 = switch point)"),
        gauge=dict(
            axis=dict(range=[-limit * 100, limit * 100]),
            bar=dict(color=ACCENT),
            bgcolor=SURFACE,
            steps=[dict(range=[-limit * 100, 0], color="rgba(63, 182, 168, 0.25)"),
                   dict(range=[0, limit * 100], color="rgba(76, 195, 138, 0.18)")],
            threshold=dict(line=dict(color=TEXT, width=3), value=0),
        ),
    ))
    fig.update_layout(height=280, margin=dict(l=20, r=20, t=60, b=10))
    return fig


def sparkline_svg(series_by_name, width=300, height=64):
    """Small inline SVG with one line per series (same y-scale), HAA drawn last and thickest.

    series_by_name: dict name -> pandas Series (wealth starting at 1).
    """
    low = min(float(s.min()) for s in series_by_name.values())
    high = max(float(s.max()) for s in series_by_name.values())
    span = (high - low) or 1.0
    pad = 4

    def y_of(value):
        return pad + (high - value) / span * (height - 2 * pad)

    paths = ""
    # starting level (1.0) as a faint reference line
    paths += (f'<line x1="0" x2="{width}" y1="{y_of(1.0):.1f}" y2="{y_of(1.0):.1f}" '
              f'stroke="{LINE_STRONG}" stroke-dasharray="3 3" stroke-width="1"/>')
    for name in _ordered(list(series_by_name)):
        series = series_by_name[name]
        n = len(series)
        points = []
        for i, value in enumerate(series.values):
            x = i / max(n - 1, 1) * width
            points.append(f"{x:.1f},{y_of(float(value)):.1f}")
        stroke = 2.2 if name == config.HAA_NET else 1.3
        paths += (f'<polyline fill="none" stroke="{SERIES_COLORS.get(name, MUTED)}" '
                  f'stroke-width="{stroke}" stroke-linejoin="round" points="{" ".join(points)}"/>')
    label = html.escape("Growth of 1 during the window: " + ", ".join(SHORT_NAMES.get(n, n) for n in series_by_name))
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
           f'preserveAspectRatio="none">{paths}</svg>')
    # st.html removes inline <svg>, so the sparkline is embedded as an image
    encoded = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f'<img class="spark" src="data:image/svg+xml;base64,{encoded}" alt="{label}">'
