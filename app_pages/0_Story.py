"""Story page (home): the animated cover, then where HAA comes from, its relatives
and how it has performed.

The cover stays pinned while the story scrolls up over it like a sheet. Every
factual statement links to a numbered source at the bottom. External
performance figures are kept apart from the app's own (like-for-like) numbers.
"""

import pandas as pd
import streamlit as st

from haa import config, ui
from haa.core import Params
from haa.metrics import calc_metrics, daily_drawdown_table, metrics_table, turnover_stats

# Sources, numbered in the order they are first cited (all checked on the web)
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


def ref(*numbers):
    """Superscript links to the numbered sources."""
    links = ",".join(f'<a href="#src-{n}">{n}</a>' for n in numbers)
    return f"<sup>{links}</sup>"


CHAPTERS = [
    ("ch-idea", "01", "The idea"),
    ("ch-family", "02", "The family"),
    ("ch-blocks", "03", "Building blocks"),
    ("ch-relatives", "04", "Relatives"),
    ("ch-race", "05", "The race"),
    ("ch-results", "06", "Published results"),
    ("ch-after", "07", "After publication"),
    ("ch-sources", "08", "Sources"),
]


def overline(anchor):
    """Chapter marker: number, a line that draws in as it scrolls into view, and the chapter name."""
    number, name = next((n, t) for a, n, t in CHAPTERS if a == anchor)
    st.html(f'<div class="chapter" id="{anchor}"><span class="no">{number}</span><i></i>'
            f'<span class="nm">{name}</span></div>')


first_view = not st.session_state.get("_origins_seen")
st.session_state["_origins_seen"] = True

# ---------- 0. Cover (pinned) ----------
ui.cover()

# The story is one container: it scrolls up over the pinned cover like a sheet
with st.container(key="sheet"):

    # chapter rail: progress through the story, shown on wide screens
    rail = "".join(f'<a href="#{a}"><span>{n}</span>{t}</a>' for a, n, t in CHAPTERS)
    st.html(f'<nav class="story-rail" aria-label="Chapters"><div class="bar"><i></i></div>{rail}</nav>')

    # ---------- 1. Opening ----------
    st.html('<div class="page-head origins-hero"><p class="overline">Origins</p></div>')
    st.title("Where HAA comes from")
    st.html(f"""
<div class="origins-hero">
  <p class="standfirst">Hybrid Asset Allocation was published in 2023 by Wouter J. Keller and Jan Willem
  Keuning{ref(1, 2)}. It is a follow-up on Bold Asset Allocation and the latest in a series of
  momentum-based allocation models by the same authors{ref(1, 12)}.</p>
  <div class="pullout">
    <div><span>Published</span><b>2023</b></div>
    <div><span>Paper</span><b>SSRN 4346906</b></div>
    <div><span>Canary assets</span><b>1 (TIP)</b></div>
  </div>
</div>""")

    base = ui.baseline_result()
    base_turnover = turnover_stats(base)["avg_annual_one_way_turnover"]
    base_drawdowns = daily_drawdown_table(base).loc[config.HAA_NET]
    base_months = base.returns.index

    # ---------- 2. The idea in three steps ----------
    overline("ch-idea")
    st.subheader("The idea in three steps")
    st.html(f"""
<div class="ideas">
  <div class="idea"><div class="num">STEP 1</div><h4>Momentum ranks the assets</h4>
    <div class="stage"><div class="bars"><i></i><i class="top"></i><i class="top"></i><i></i></div></div>
    <p>Each month every ETF gets a score: the average of its 1, 3, 6 and 12-month returns. In offensive mode
    the four best of eight are held{ref(2)}.</p></div>
  <div class="idea"><div class="num">STEP 2</div><h4>The canary watches for trouble</h4>
    <div class="stage"><div class="dial"></div><div class="zero"></div><div class="needle"></div></div>
    <p>A single canary asset, TIP, turns "bad" when its momentum is not positive, which the authors link to
    rising yields and/or inflation{ref(1)}.</p></div>
  <div class="idea"><div class="num">STEP 3</div><h4>The defensive switch</h4>
    <div class="stage"><div class="flow"><i class="eq"></i><i class="eq"></i><i class="eq"></i><i class="eq"></i><i class="sh"></i></div>
    <div class="flow-labels"><span>Top 4 offensive ETFs</span><span>BIL or IEF</span></div></div>
    <p>When the canary is bad, everything goes to the better of BIL and IEF. A top-four ETF with non-positive
    momentum is replaced the same way{ref(2)}.</p></div>
</div>""")

    # ---------- 3. Timeline ----------
    overline("ch-family")
    st.subheader("A decade of Keller models")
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
    nodes = ""
    for year, short, full, line, sources in TIMELINE:
        css = "tl-node haa" if short == "HAA" else "tl-node"
        nodes += (f'<div class="{css}"><div class="yr">{year}</div><div class="dot"></div>'
                  f'<div class="name">{short}</div><div class="full">{full}</div>'
                  f"<p>{line}{ref(*sources)}</p></div>")
    st.html(f'<div class="timeline">{nodes}</div>')
    st.html('<p class="footnote">Dates are the years of the SSRN papers. FAA was written with H. van Putten, '
            "LAA and BAA by W.J. Keller alone, the others with J.W. Keuning.</p>")

    # ---------- 4. Family tree of ideas ----------
    overline("ch-blocks")
    st.subheader("The ideas HAA is built from")
    st.html(f'<p class="chart-sub">Cross-sectional momentum{ref(13)}, time-series momentum{ref(14)}, '
            f"trend-following tactical allocation{ref(15, 16)} and dual momentum{ref(17)} come before Keller's "
            f"breadth and canary models{ref(4, 6, 8, 12)} and HAA{ref(1)}. The arrows are our reading of how the "
            "ideas connect.</p>")
    ui.family_tree(animate=first_view)

    # ---------- 5. How the relatives differ ----------
    overline("ch-relatives")
    st.subheader("How the relatives differ")
    relatives = pd.DataFrame({
        "Signal": [
            "Price above its 10-month moving average, per asset",
            "12-month return: US vs non-US stocks, then vs T-bills",
            "Number of assets (VAA) or canary assets (DAA) with non-positive momentum",
            "TIP canary plus top 4 of 8 by momentum",
        ],
        "What it holds": [
            "Five asset classes, equally weighted",
            "One asset at a time",
            "Top assets of a broad universe",
            "4 of 8 ETFs at 25% each",
        ],
        "Cash usage": [
            "Each class below its average moves to T-bills",
            "Aggregate bonds when stocks trail T-bills",
            "Cash share grows with the number of bad assets, up to 100%",
            "All to BIL/IEF when TIP is bad; single slots otherwise",
        ],
        "Main drawback (our assessment)": [
            "Each asset is timed on its own; frequent switches in sideways markets",
            "Very concentrated",
            "Long periods partly or fully in cash",
            f"High turnover ({base_turnover:.0%} one-way a year in our backtest); one signal asset",
        ],
    }, index=["Faber GTAA", "Dual momentum / GEM", "Keller VAA / DAA", "HAA-Balanced"])
    ui.html_table(relatives, index_label="Strategy", text=True)
    st.html(f'<p class="footnote">Rules from the sources: Faber{ref(16)}, GEM{ref(18)}, VAA{ref(7)}, '
            f"DAA{ref(9)}, HAA{ref(2)}. The drawbacks are our own assessment. Risk parity is left out because "
            "its rule could not be verified from an accessible source.</p>")

    # ---------- 6. Like-for-like race ----------
    overline("ch-race")
    st.subheader("A like-for-like race")
    st.html('<span class="computed-label">Computed in this app — not part of the prospectus</span>')
    race_returns, race_turnover = ui.baseline_race()
    wealth = (1 + race_returns).cumprod()
    wealth.loc[base.signal_dates[0]] = 1.0
    wealth = wealth.sort_index()
    st.html(f'<p class="chart-sub">Growth of 1 from {base.signal_dates[0]:%b %Y}, net of 10 bp costs for the '
            "three strategies. Hover for the values. GEM is dashed, GTAA-5 dotted.</p>")
    ui.race_chart(wealth, animate=first_view)

    rows = {}
    for name in race_returns.columns:
        m = calc_metrics(race_returns[name], race_returns[config.BENCH_6040], base.rf)
        turnover = race_turnover.get(name)
        rows[name] = {
            "CAGR": ui.pct(m["CAGR"]),
            "Ann. volatility": ui.pct(m["Ann. volatility"]),
            "Sharpe ratio": f"{m['Sharpe ratio']:.2f}",
            "Max drawdown": ui.pct(m["Max drawdown"]),
            "Annual one-way turnover": "–" if turnover is None else ui.pct(turnover, 0),
        }
    ui.html_table(pd.DataFrame(rows).T, highlight="CAGR", index_label="Strategy")
    st.html(f"""<p class="footnote">Same snapshot, same months ({base_months[0]:%b %Y} – {base_months[-1]:%b %Y}), same timing (weights decided
at month-end t earn month t+1), same 10 bp per dollar traded and the same risk-free rate (BIL) for every
series; 60/40 and SPY are before costs, as in the notebook. GEM: the stronger of SPY and VEA by 12-month
return, held only if it beats BIL, otherwise AGG{ref(17, 18)}. GTAA-5: SPY, VEA, IEF, VNQ and DBC at 20%
each, each held only above its 10-month moving average, otherwise BIL{ref(15, 16)}. VEA stands in for EFA in
both. Max drawdown uses month-end data.</p>""")

    # ---------- 7. Published and replicated results ----------
    overline("ch-results")
    st.subheader("Published and replicated results")
    published = pd.DataFrame({
        "Data and trading": [
            "Monthly; ETF data extended with indices; hypothetical, costs disregarded",
            "Minute data; trades 30 min after the open on the first trading day of the month; fees",
            "As A, but weak top-4 slots go to BIL only",
        ],
        "Period": ["50+ years", "From 1 Jan 2009", "From 1 Jan 2008"],
        "CAGR": ["not shown", "9.39%", "7.62%"],
        "Sharpe": ["not shown", "0.65", "0.56"],
        "Max DD": ["not shown", "26.7%", "26.7%"],
    }, index=["Keller & Keuning (2023)", "QuantConnect replication A", "QuantConnect replication B"])
    ui.html_table(published, index_label="Source", text=True)
    st.html(f"""<p class="result-note">Sources: paper and authors' blog{ref(1, 2)}, replication A{ref(19)},
replication B{ref(20)}. The paper's own figures are not shown: SSRN could not be opened for verification
and the blog shows them only as images. These results use other data, periods and trading rules, so they
are not comparable with our backtest. Our month-end backtest trades at the same close as the signal and
does not see losses inside a month, which is why its max drawdown
({-base_drawdowns["Monthly data (Table 1)"]:.1%} monthly, {-base_drawdowns["Daily data"]:.1%} daily) is smaller;
the replicators also point to next-day trading and the March 2020 crash{ref(21)}.</p>""")
    st.page_link("app_pages/2_Robustness.py", label="Switch to next-day execution on the Robustness page")

    # ---------- 8. After publication ----------
    overline("ch-after")
    st.subheader("Since the paper: March 2023 onwards")
    st.html('<span class="computed-label">Computed in this app — not part of the prospectus</span>')
    after = ui.cached_backtest(Params(start="2023-03"), True)
    after_table = metrics_table(after, config.BENCH_6040)
    after_months = after.returns.loc["2023-03":]
    board = ""
    for name, label in [(config.HAA_NET, "HAA (net)"), (config.BENCH_6040, "60/40"), (config.BENCH_SPY, "SPY")]:
        board += (f'<div><span>{label}</span><b>{ui.pct(after_table.loc["CAGR", name], 1)}</b>'
                  f'<em>Sharpe {after_table.loc["Sharpe ratio", name]:.2f} · max DD '
                  f'{ui.pct(after_table.loc["Max drawdown", name], 1)}</em></div>')
    st.html(f"""<div class="pullout scoreboard">{board}</div>
<p class="result-note">CAGR, Sharpe ratio and month-end max drawdown from {after_months.index[0]:%b %Y} to
{after_months.index[-1]:%b %Y} ({len(after_months)} months), latest data snapshot, baseline parameters.
This is the only out-of-sample stretch, and it is short. Published return predictors tend to weaken: across
97 predictors of stock returns, portfolio returns were 26% lower out of sample and 58% lower after
publication{ref(22)}.</p>""")

    # ---------- 9. Sources ----------
    overline("ch-sources")
    st.subheader("Sources")
    items = "".join(f'<li id="src-{i}">{text} <a href="{url}" target="_blank" rel="noopener">{url}</a></li>'
                    for i, (text, url) in enumerate(SOURCES, start=1))
    st.html(f'<ol class="sources">{items}</ol>')
    st.html(f'<p class="footnote">{ui.DISCLAIMER}</p>')
