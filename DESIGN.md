# DESIGN.md – visual redesign of the HAA-Balanced app

The app works, but it looks like a default Streamlit / AI-generated dashboard: light grey, stock widgets, generic heatmap, no hierarchy. The goal of this redesign is a product that looks professionally designed — bold, modern and calm, with motion that means something. It should not be a show. Think of an institutional quant research terminal crossed with good editorial data design.

Quality bar: my earlier "M&A Simulator" app was bold, animated, polished and still easy to use. Aim for that level of craft, but do not copy its look. This app gets its own visual identity, built around the strategy's own story: a canary that watches for danger, and a portfolio that switches between offence and shelter. Section 3 gives a starting direction; you may refine it if you can make it better, as long as the result stays coherent and the rules in Sections 1, 2 and 5 hold.

## 1. Hard constraints

- **It stays a Streamlit app.** The assignment requires deployment on Streamlit Community Cloud. Do not rewrite it in React or another framework, and do not move the logic out of Python.
- **No change to calculations, parameters or numbers.** `pytest` (including the parity test) must pass after every step. The baseline badge must still work.
- **Styling approach:**
  - theme colours and fonts in `.streamlit/config.toml`;
  - one stylesheet `assets/style.css`, injected once from `app.py` (`st.html("<style>…</style>")`);
  - target Streamlit's stable `data-testid` attributes, never the hashed `st-emotion-cache-*` class names;
  - pin the Streamlit version in `requirements.txt`, so selectors do not break after an upgrade.
- **Custom animated widgets** (count-up numbers, gauges): small self-contained HTML/CSS/JS snippets via `st.components.v1.html`, each in its own function in `haa/ui.py`. They render in an iframe, so each carries its own styles and a fixed height. No external JS libraries unless I approve them.
- **Fonts:**
  - if the installed Streamlit version supports custom font faces in `config.toml`, self-host them in `static/` with `server.enableStaticServing = true`;
  - otherwise use `@font-face` in `style.css` pointing at the same files;
  - always keep a system-font fallback.
- **Accessibility:**
  - text contrast WCAG AA;
  - visible focus states;
  - every chart readable without colour alone;
  - `prefers-reduced-motion: reduce` disables all non-essential animation.
- **Performance:** no animation may block interaction or slow page load noticeably; the app must stay within Streamlit Cloud's 1 GB memory limit.

## 2. Design direction

- **Dark only.** Set `base = "dark"` in the theme, with deep ink layers instead of flat grey.
- **Strong typographic hierarchy:**
  - a display font for page titles and hero numbers;
  - a clean sans for text;
  - tabular figures everywhere numbers appear.
- **Layout:**
  - generous whitespace;
  - a clear reading order: headline number → chart → table → detail;
  - content max-width ~1280 px.
- **Less boxing:** use spacing and thin hairlines rather than putting everything in cards. Cards only where grouping helps (KPI tiles, crisis cases).
- **Colour carries meaning only:** HAA, 60/40 and SPY each have one fixed colour across every chart and table; gains and losses use up/down colours; the offensive/defensive state of the strategy has its own pair of colours.
- **Copy:** short, precise, investor-facing. No emoji, no exclamation marks, no marketing adjectives.

## 3. Visual identity (starting direction)

Concept: **"canary"**. Deep, quiet, ink-dark surfaces; one warm canary-yellow accent that belongs to HAA and the canary signal; cool, restrained tones for everything else. The accent is rare, so it always means "this is the strategy" or "this is the signal".

```
--ink: #0b0f14;      --surface: #11161d;   --raised: #18202a;
--line: #222c38;     --line-strong: #2f3c4b;
--text: #edf1f4;     --muted: #8d99a6;     --dim: #5d6975;
--accent: #f2c94c;   /* canary yellow: HAA and the canary signal only */
--accent-soft: rgba(242, 201, 76, 0.14);
--cool: #8fb3d9;     /* 60/40 */
--warm: #c98f6b;     /* SPY */
--up: #4cc38a;       --down: #ef6b6b;
--shelter: #3fb6a8;  /* defensive state (BIL/IEF) */

display font: an editorial serif with character for headlines and hero numbers (e.g. "Fraunces" or "Instrument Serif")
body font: a clean grotesk (e.g. "Hanken Grotesk" or "Geist")
numbers: tabular figures; a mono (e.g. "JetBrains Mono") is allowed for dense tables
Do not use Inter, Roboto, Sora or IBM Plex: they make it look generic or like my other app.
radius: controls 8px, panels 14px, hero 20px
easing: --ease cubic-bezier(0.2, 0.7, 0.2, 1); --spring cubic-bezier(0.34, 1.4, 0.5, 1)
```

Series colours, used identically everywhere:
- **HAA (net):** `--accent`, the hero line, thickest.
- **60/40:** `--cool`.
- **SPY:** `--warm`.

Asset-group colours for the weights chart:
- **equities** (SPY, IWM, VEA, VWO): cool blues;
- **real assets** (VNQ, DBC): muted earth tones;
- **Treasuries** (IEF, TLT): teals close to `--shelter`;
- **cash** (BIL): neutral grey.

Strategy state:
- **offensive:** `--up` at low opacity;
- **defensive (canary triggered):** `--shelter` at low opacity, with a thin `--accent` tick marking the month the canary fired.

## 4. Signature elements (the things people should remember)

1. **Ambient background.** A slow drifting radial-gradient glow behind the content (40 s loop, very subtle). Off under reduced motion.
2. **Top bar instead of the default look.** The app name "HAA-Balanced", a one-line descriptor, the data snapshot date as a small pill, and the baseline badge. Blurred glass background, sticky.
3. **Control deck (sidebar).**
   - Parameters grouped under small uppercase labels: Signal, Portfolio, Costs & execution, Sample.
   - The "Reset to prospectus baseline" button is styled as the primary action.
   - When the parameters match the baseline, the badge reads "Matches prospectus" with a one-time soft pulse. When they do not, it shows how many parameters differ.
4. **Hero on the Backtest page.**
   - Three large KPI numbers for HAA (CAGR, Sharpe, max drawdown) with a count-up animation on load and on parameter change.
   - Under each number, small chips with the same metric for 60/40 and SPY.
   - When the parameters differ from the baseline, a delta chip ("+0.04 vs baseline") in up/down colour.
5. **Cumulative chart with a story.**
   - The HAA line draws in on first load (plotly animation or a short reveal).
   - The GFC, COVID and 2022 windows are shaded with tiny labels.
   - Directly underneath sits a thin **regime ribbon**: one bar per month, coloured offensive / partly defensive / fully defensive. This makes the canary rule visible at a glance and is the most important new visual.
6. **Weights over time.** Smooth stacked area in the asset-group colours, with a hover that lists the month's holdings and the TIP momentum.
7. **Robustness heatmap, done properly.**
   - Diverging scale centred on the 60/40 Sharpe ratio: cells better than the benchmark lean blue, worse ones lean red.
   - Readable labels on every cell (the current version has unreadable text on dark cells).
   - The baseline cell outlined.
   - One sentence above it saying what to look for.
8. **Crisis cards.** Three cards (GFC partial, COVID, 2022), each with total return and max drawdown for the three portfolios and a mini drawdown sparkline.
9. **Live signal page.**
   - A semicircle gauge for TIP momentum around zero, animated needle, with offensive/defensive zones.
   - A countdown to the next rebalance.
   - Provisional vs official weights as two aligned bar sets, with a subtle transition when they differ.
10. **Rebalance page.** The order list as a clean ticket: buys and sells in up/down colours, an estimated-cost line and leftover cash, plus a CSV download.
11. **AI analyst.** An "analyst desk" look: messages in the display/body fonts, each tool call shown as a compact chip ("Ran backtest · top 3 · canary off · 2015–2026") that expands to show the parameters, and the starter questions as quiet pill buttons.
12. **Page entrance.** Main blocks fade and rise in with a 40–60 ms stagger on page load only, not on every rerun.
13. **Loading.** Skeleton shimmer placeholders where computations take noticeable time, instead of the default spinner.

## 4b. The "Origins" page (new page, `pages/7_Origins.py`)

Purpose: a beautiful, calm, editorial page where the user can explore where HAA comes from, who designed it, how it relates to similar strategies, and how it has performed. It should read like a well-designed long-form feature in a financial publication, not like a dashboard. It uses the same tokens, fonts and motion rules as the rest of the app.

### Content rules (strict)

- **Every factual statement needs a source link** in a sources list at the bottom of the page: dates, authors, published results.
- **Verify every claim on the web before writing it.** If it cannot be verified, leave it out. Do not fill gaps from memory.
- **External performance figures** (from the paper or from replications) are shown only with their source, period and method, in a clearly labelled "Published and replicated results" block. Never mix them into the same table as our own backtest numbers, because the periods and methods differ.
- **Our own comparisons** use the app's engine on the same data and the same period, so they are like-for-like. Label them "Computed in this app — not part of the prospectus".
- **No photos of people.** Use typography, timelines and diagrams instead.
- Tone: factual and neutral. Name the weaknesses as clearly as the strengths.

### Sections, in scroll order

1. **Opening.** A large display headline (e.g. "Where HAA comes from") and a two-sentence standfirst: HAA was published in February 2023 by Wouter J. Keller and Jan Willem Keuning (SSRN 4346906). It is the latest in a series of momentum-based allocation models by the same authors.
2. **The idea in three steps.** Three small animated panels:
   - momentum ranks the assets;
   - the canary (TIP) watches for trouble;
   - the defensive switch moves to BIL or IEF.

   Each panel has a short line of text and a tiny looping-once illustration (e.g. bars re-ordering, a dial crossing zero, weights flowing into cash). Built with CSS/SVG, no external libraries.
3. **Timeline of the Keller family.** A horizontal (on mobile: vertical) timeline. The starting list, to be verified:
   - FAA (2012)
   - PAA (2016)
   - VAA (2017)
   - DAA (2018/2019 — check which date the SSRN paper carries)
   - LAA (2020)
   - BAA (2022)
   - HAA (2023)

   Each node: year, name, one line on what it added (e.g. "breadth-based crash protection", "canary assets", "single TIP canary with partial cash"), and a source link. Nodes reveal on scroll: use CSS `animation-timeline: view()` as progressive enhancement, and in browsers without support everything is simply visible.
4. **Family tree of ideas.** A clean SVG diagram showing how HAA's building blocks evolved. Starting points, to be verified:
   - cross-sectional momentum (Jegadeesh and Titman, 1993);
   - time-series momentum (Moskowitz, Ooi and Pedersen, 2012);
   - trend-following tactical allocation (Faber, 2007);
   - dual momentum (Antonacci, 2014);
   - Keller's canary and breadth models;
   - HAA.

   Short labels on the arrows ("adds an absolute filter", "adds canary assets"). Draw the lines in on first view.
5. **How the relatives differ.** A compact comparison table with columns Strategy, Signal, What it holds, Cash usage, Main drawback, covering Faber GTAA, Dual Momentum/GEM, Keller VAA/DAA, Risk parity and HAA. Content comes from the prospectus outline (Section 5 of `HAA_prospectus_outline.pdf`, if present in the repo) and verified sources. Qualitative only.
6. **Same data, same rules: a like-for-like race.**
   - An animated cumulative-performance chart over the app's sample (Aug 2008 onwards), starting at 1, comparing:
     - HAA (net);
     - GEM: SPY vs VEA by 12-month return, the winner is held only if its 12-month return beats BIL, otherwise AGG;
     - Faber GTAA-5: SPY, VEA, IEF, VNQ, DBC at 20% each, each held only if above its 10-month moving average, otherwise BIL;
     - 60/40;
     - SPY.
   - Below the chart, a metrics table: CAGR, volatility, Sharpe, max drawdown, turnover.
   - All series use the same data snapshot, the same monthly timing (`shift(1)`), the same cost assumption and the same risk-free rate.
   - Implement GEM and GTAA-5 in `haa/related.py`, reusing `calc_metrics`, with unit tests. VEA stands in for EFA in both. Document this substitution in a footnote.
   - This is the page's main visual. The lines draw in one after another with a short stagger, and the HAA line comes last and is thickest.
7. **Published and replicated results.** A small table:

   | Source | Data and trading | Period | CAGR | Sharpe | Max DD |
   |---|---|---|---|---|---|
   | Keller & Keuning (2023) | monthly, index-extended, no costs | 50+ years | figures only if verified from the paper | | |
   | QuantConnect replication A | daily, next-day trading, fees | from Jan 2009 | ~9.4% | 0.65 | 26.7% |
   | QuantConnect replication B | daily, next-day trading, fees | from Jan 2009 | ~7.6% | 0.56 | 26.7% |

   - Verify the replication figures from their pages before using them.
   - Add one sentence explaining why these differ from our backtest: month-end data, same-close execution and costs.
   - Link to the Robustness page, where the user can switch to next-day execution and see the effect.
8. **After publication.** A small live scoreboard computed from the data: HAA vs 60/40 vs SPY from 2023-03-01 to the latest snapshot (CAGR, Sharpe, max drawdown). Add a short note that published strategies often weaken after publication (cite McLean and Pontiff, 2016, if verified) and that this period is still short.
9. **Sources.** A numbered list with links. Small superscript numbers in the text link to it.

### Look and feel

- A single centred reading column (~720 px), with full-width breakouts for the timeline, the family tree and the race chart.
- Display font for headlines, generous line height for text, pull-out numbers in large tabular figures.
- Section dividers as thin hairlines, with a small uppercase overline label for each section ("01 — The idea").
- Motion only on first view of each element (session flag), and none under reduced motion.

## 5. Motion rules

- Motion explains change: numbers updating, a chart drawing, a state switching. Never decoration for its own sake.
- Durations 180–600 ms with `--ease`. `--spring` only for small confirmations (the badge, chips).
- The only looping animation is the ambient background.
- Everything respects `prefers-reduced-motion`.
- Streamlit reruns the script on every interaction, so entrance animations must not replay on each slider move. Trigger them once per session (session_state flag), or only on the elements whose values changed.

## 6. Charts

- One custom plotly template, e.g. `haa_dark` in `haa/charts.py`, applied to every chart:
  - transparent background;
  - faint gridlines (`--line`);
  - muted axis text;
  - hover label in `--raised` with `--text`;
  - display font for titles;
  - no chart borders.
- Percent axes formatted as in the notebook. Legends horizontal and above the plot, or replaced by direct labels at the line ends where possible.
- `config={"displayModeBar": False}` unless the chart benefits from zoom (the cumulative chart can keep zoom).

## 7. What to avoid

- Purple/pink "AI" gradients, neon glows, glassmorphism everywhere, 3D, confetti.
- Cards inside cards, every element boxed.
- Emoji icons, stock illustrations, generic hero copy.
- Changing wording that carries financial meaning (metric names, definitions) without asking.

## 8. Process

1. **Audit.** Start the app in the Desktop browser preview, screenshot every page at 1440 px and 390 px width, and list the concrete problems you see.
2. **Plan.** Propose the plan: file changes, the CSS approach, the new `haa/ui.py` components, and which `data-testid` selectors you will target. Wait for my approval.
3. **Pilot.** Build the global shell (theme, fonts, background, top bar, control deck) plus the full Backtest page first. Show me screenshots before rolling out to the other pages.
4. **Roll out** to the remaining pages, one page per commit.
5. **Check after each page:**
   - `pytest`;
   - screenshots at 1440 and 390 px;
   - reduced-motion check;
   - click every control and confirm there are no console errors and no layout jumps.
6. **Cloud check.** Push, open the deployed Streamlit Cloud app, and confirm fonts, CSS and animations work there too (not only locally).
