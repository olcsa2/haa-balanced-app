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

## 9. Redesign v2 – cinematic home page, top navigation, no sidebar

This section **overrides** earlier sections wherever they conflict:
- Section 4 items 2–3: the sidebar control deck is replaced by a top bar and a control strip.
- Section 4b: Origins is no longer a separate page; it becomes the story of the home page.
- Section 5: the home page intro may run longer than 600 ms, see 9.4.

Goal: the first thing a visitor sees is a cinematic, data-driven opening that tells the HAA story as they scroll. It ends in a clear path into the analytical pages. It must look like the work of a top design studio: precise, dynamic, spectacular, and still readable. Every animation is built from **real data computed by the app's engine**, never from fake decorative data.

### 9.1 Navigation and layout

- **No sidebar on any page.**
  - Use `st.navigation(..., position="top")` if the pinned Streamlit version supports it; otherwise build a custom top bar with `st.page_link`.
  - Hide the sidebar and its toggle with CSS on `data-testid` selectors.
  - Set `initial_sidebar_state="collapsed"` as a fallback.
- **Top bar (sticky, every page):**
  - wordmark "HAA-Balanced" on the left;
  - tabs in the centre: Home, Backtest, Robustness, Live, Rebalance, AI Analyst, Method;
  - on the right: the data snapshot pill and the baseline badge.
- **Tab style:**
  - a modern segmented control, not default links;
  - the active tab gets an accent underline or pill that slides smoothly to the new tab (CSS transition on the indicator);
  - hover states are subtle;
  - on mobile it collapses into a horizontally scrollable row.
  - It must not look like a generated template: refined spacing, optical alignment, small caps or medium weight, no icons unless they add meaning.
- **Control strip (analytical pages only, under the top bar):**
  - one compact line of parameter chips summarising the current settings (e.g. "Top 4 · 1-3-6-12 · 10 bp · Canary on · Monthly · Close");
  - an "Adjust" button opening a `st.popover` (or expander) with all controls, grouped as before;
  - "Reset to baseline" sits next to it.
  - Parameters live in `st.session_state`, so they persist across pages.
  - When a parameter changes, the changed chip briefly highlights.

### 9.2 Home page = cover + loading intro + scroll story (`pages/0_Home.py`, default page)

Build the home page as **one full-bleed, self-contained HTML/CSS/JS component** rendered with `st.components.v1.html` (or a v2 custom component if the pinned version supports it):
- tall, with no internal scrollbar;
- data injected as JSON from Python (`haa/landing.py` prepares it from `run_backtest` and `haa/related.py`).

Technical rules:
- **Rendering:** canvas or SVG for charts, the Web Animations API or a vendored animation library. If a library is used (e.g. GSAP), inline a pinned copy in the HTML; do not load it from a CDN at runtime.
- **Scroll triggers:** the component sits in an iframe, so use `IntersectionObserver` (which measures against the top-level viewport) to trigger each section when it scrolls into view.
  - Continuous scroll-scrubbing is allowed only if reading the parent scroll position works both locally and on Streamlit Cloud. Test it on both, and otherwise fall back to trigger-on-enter.
  - Never hijack or slow down the user's scrolling.
- **Replay:** the full intro plays once per browser session (`sessionStorage` flag in try/catch). On later visits it shortens to about 1 s. A "Skip intro" control is visible during the intro.
- **Reduced motion:** with `prefers-reduced-motion`, everything renders in its final state immediately.
- **Performance:** 60 fps on a normal laptop, `devicePixelRatio`-aware canvas, pause animation loops when off-screen, total component under ~1.5 MB.
- **Cold start:** Streamlit Cloud's own wake-up screen cannot be customised; this intro starts once the app is running.

### 9.3 The story (top to bottom)

Use real data in every act. The text must stay on screen and readable after each animation: animations reveal content, they never remove it.

0. **Opening sequence (on load, ~3–4 s, skippable).**
   - The screen starts dark. Monthly SPY candlesticks from the backtest period rise from the baseline one after another, like a skyline being built.
   - At 2008, 2020 and 2022 the falling candles flash in `--down`.
   - A canary-yellow HAA equity curve then draws across the skyline, visibly flatter through the crashes.
   - The title "HAA-Balanced" assembles above it, and the three headline numbers (CAGR, Sharpe, max drawdown of HAA net, baseline) count up.
   - The scene does **not** stop abruptly. The camera eases out (long ease-out, ~800 ms), the candles dim into a quiet background texture, the curve keeps a very subtle idle shimmer, and a scroll cue fades in.
   - All numbers are the prospectus baseline, labelled with the period.
1. **"Markets fall. Portfolios don't have to fall with them."**
   - Drawdown curves of SPY, 60/40 and HAA fill downward as the section enters, with the three crises labelled.
   - Underneath, the max-drawdown values as large numbers.
2. **The canary.**
   - The TIP momentum line runs across the period and the zero line glows.
   - Each month the canary fires, a pulse marks it, and the portfolio weight bar below flows into shelter (BIL/IEF).
   - Uses the real monthly weights and the real TIP momentum.
3. **Momentum ranking.**
   - A short "bar chart race" of the eight offensive assets' momentum scores over 4–6 real, illustrative months (pick months with clear reshuffles).
   - The top 4 light up, and any with negative momentum are swapped for shelter.
4. **Origins.** The content of Section 4b, items 3–5: the Keller family timeline, the family tree of ideas, and how the relatives differ. Nodes reveal in sequence as they enter the view.
5. **The race.**
   - The like-for-like comparison from Section 4b item 6 (HAA vs GEM vs GTAA-5 vs 60/40 vs SPY), lines drawn one after another, HAA last and thickest.
   - Below the chart, the metrics table.
6. **What others found, and since publication.** Section 4b items 7–8: published and replicated results in their own clearly labelled table, plus the post-publication scoreboard.
7. **Call to action.** "Open the backtest lab" (primary) and "See this month's signal" (secondary), linking to the Backtest and Live pages. Below them, the disclaimer and the sources list.

### 9.4 Motion quality bar

- **Choreography, not effects:** every act has a lead element, followed by supporting elements with a 60–120 ms stagger.
- **Easing:** long ease-outs for arrivals, no linear motion, no bounce except tiny confirmations.
- **Nothing ends abruptly:** every sequence decelerates into a resting state. Idle states are allowed to breathe very subtly; they never jump.
- **Duration:** the intro sequence may run 3–4 s. Section reveals take 600–1400 ms. UI feedback stays under 300 ms.
- **Camera and depth:** subtle parallax between the background texture, the charts and the text layer is welcome, as long as the text never moves under the reader's eyes while they read.

### 9.5 Correctness and legibility (fix everywhere, not only on Home)

- **Chart accuracy:**
  - every chart on the home page and the former Origins page is generated from engine output;
  - add `tests/test_landing.py`, asserting that the JSON fed to the component matches `run_backtest` / `related.py` results (final values, max drawdowns, canary months) for the baseline;
  - re-check every external number and date against its source; remove anything unverified.
- **No overlaps:**
  - audit every page at 1440, 1024 and 390 px for text over text, labels over lines, legends over data, and annotations colliding;
  - fix by layout: margins, direct labels with collision offsets, legends moved outside the plot area, fewer tick labels on small screens;
  - for the crisis shading labels, place them above the plot area.
- **Content stays visible:** if JavaScript fails, the page must still show the text and static final-state charts (render a static fallback underneath, or build the component so its initial DOM is the final state, and animate from there).

### 9.6 Process for this redesign

Do it in one go. Do not stop for approval.
1. Read Sections 1–9.
2. Implement.
3. Self-check in the browser preview with screenshots at 1440, 1024 and 390 px, plus a short screen recording or frame sequence of the intro and of each scroll act.
4. Fix what looks wrong.
5. Run `pytest`.
6. Make one commit and push.
7. Check the deployed app on Streamlit Cloud (the intro, the scroll triggers, the fonts, no sidebar).
8. Report what you built, any compromises Streamlit forced, and anything you could not verify.

## 10. Fix round v3 (overrides Sections 4, 9.3 and 9.4 where they conflict)

Feedback on the current home page:
- the intro animation looks cheap;
- the copy reads like AI marketing;
- boxes shift after load;
- the allocation chart jumps between years on scroll;
- the timeline years collide with the dots and the line.

Fix all of the following in one go.

### 10.1 Copy: rewrite every text on the home page and in the top bar

Write like a sell-side research note or the Financial Times markets desk: plain, specific, factual. Every sentence states a fact, a rule or a number.

Banned:
- metaphors and personification ("decides when to hide", "shelters", "the canary watches");
- slogans and taglines ("Markets fall. Portfolios don't have to…");
- rhetorical questions, "not X but Y" constructions, triplets for rhythm, exclamation marks;
- adjectives like powerful, robust, elegant, smart, seamless;
- em-dash drama.

Use the prospectus terms: offensive assets, defensive assets (BIL, IEF), canary (TIP), momentum score, month-end rebalancing.

Examples:
- Bad: "Eight risk assets, two shelters and one canary that decides when to hide."
- Good: "Each month-end the strategy holds the four offensive ETFs with the highest momentum. If TIP's momentum is not positive, it holds BIL or IEF instead."

Headlines are short, descriptive labels ("Drawdowns in three crises", "How the allocation changed", "Keller and Keuning's earlier models"), not slogans.

Put all home-page copy in one file, `content/home_copy.yaml`, so the group can edit it without touching code. Keep each text block to at most two sentences.

### 10.2 Hero and intro animation: replace the current concept

Remove:
- the rising-candles skyline;
- the glow on the HAA line;
- the assembling title.

New concept, **"history playback"**:
- **The pen:**
  - The HAA (net) growth-of-1 line is drawn left to right by a small accent dot.
  - A live readout next to the dot shows the month and the value (e.g. "Mar 2009 · ×1.04"), updating as it moves.
  - SPY and 60/40 are drawn at the same time as thin, muted lines (no candles), each with its own end label.
- **Crisis bands:** they fade in only as the pen passes them, with their label placed above the plot area.
- **Timing:** the playback takes 2.8–3.2 s with an ease-in-out curve that clearly decelerates over the last 20%. When the pen reaches the end, the readout settles into the final value, and then the three headline numbers (CAGR, Sharpe, max drawdown) fade up with a 100 ms stagger. Nothing pops or snaps.
- **Static elements:** the title and the descriptive line are static, already in place when the page appears. Only opacity may fade in, over 300 ms.
- **Layout:**
  - the hero uses the full width;
  - the chart is the dominant element (at least 60% of the viewport height on desktop);
  - the title must never be clipped: there is currently overflow at the top, so fix the top padding and the line-height;
  - no large empty areas.
- **Afterwards:** a "Replay" text button under the chart. Reduced motion shows the final state.

### 10.3 Layout stability: zero layout shift

Elements must not move after load. Fix the cause, not the symptom:
- Give the component a fixed height computed in Python from the content, and never resize the iframe after load.
- Preload the fonts and use `font-display: block` with metric-compatible fallbacks, so text does not reflow when the fonts arrive.
- Reserve exact dimensions for every chart and box before data or fonts load.
- Entrance animations may only animate `opacity` and `transform` from the element's final layout position. Never animate width, height, margin, top or left.
- Make sure Streamlit reruns do not re-render the component. Pass a stable `key` and identical props.
- Verification: record the first 3 seconds after load and confirm that no box changes position or size once visible.

### 10.4 Allocation over time: no jumping between years

- Do not link discrete year steps to scroll position.
- Show the full monthly stacked-area allocation chart for the whole period at once. It reveals once (a left-to-right wipe, 900 ms) when it enters the view.
- Add a thin, user-controlled scrubber or hover: moving it shows the month's weights and the TIP momentum in a fixed-position readout. Transitions between months are tweened (150 ms), never jumpy.
- A canary-month marker row under the chart: one small tick per month in which TIP momentum was ≤ 0.

### 10.5 Timeline: fix the collisions and the structure

Rebuild the timeline on a strict grid:
- **Top row:** the year label, in the display font, with its own line height and 12 px clearance.
- **Middle:** a horizontal rule with a dot centred on each column. The dot never overlaps the year text.
- **Below:** the model name, the full name and the one-sentence description, each column with equal width and a gap of at least 24 px.

On screens under 900 px it becomes a vertical timeline. Check that no text touches the rule, a dot or a neighbouring column at 1440, 1024 and 390 px.

Shorten the descriptions to one plain sentence each, per 10.1. Keep the source superscripts, and re-verify every year and author attribution against the SSRN pages.

### 10.6 Motion rules (replace Section 9.4)

- **Fewer, better animations:**
  - one choreographed sequence in the hero;
  - one reveal per section when it first enters the view;
  - nothing else moves unless the user interacts.
- **Easing:** `cubic-bezier(0.65, 0, 0.35, 1)` for movement and `cubic-bezier(0.16, 1, 0.3, 1)` for arrivals. No bounce, no spring on content.
- **Durations:** section reveals take 500–900 ms; a text fade-up rises 8 px at most; the stagger is 60–90 ms.
- Every animation ends by decelerating into its final state, and nothing loops: remove all idle shimmer and pulsing.
- After a reveal has played, the content stays put: scrolling back up does not replay it or hide it.

### 10.7 Process

Do it in one go, without stopping for approval.
1. Implement Sections 10.1–10.6.
2. Self-check in the browser preview at 1440, 1024 and 390 px, with a frame sequence of the hero playback and of every reveal.
3. Fix what looks wrong.
4. Run `pytest`.
5. Make one commit and push.
6. Check the deployed app.
7. Report:
   - the new copy for review: paste `content/home_copy.yaml` in the report;
   - what changed;
   - anything you could not verify.

### 10.8 Control strip: two regressions to fix (part of this round)

1. **Baseline difference indicator is missing.** The old sidebar showed how many settings differ from the prospectus; bring it back in the top bar badge:
   - when everything equals the baseline: "Matches prospectus";
   - otherwise: "3 settings differ from prospectus", in the warning colour.
   - Clicking or hovering the badge lists the differing settings with their baseline values (e.g. "Top N: 3 (prospectus 4)").
   - The changed parameter chips in the control strip stay highlighted for as long as they differ, not only briefly.
   - The "Extend sample to latest data" toggle counts as a difference.
2. **The Adjust panel cannot be closed by clicking outside it.**
   - Replace it with a modal `st.dialog` holding the controls and two buttons: "Apply" (applies all changes at once, closes the dialog via `st.rerun()`) and "Cancel".
   - It must also close with Esc, the close icon and a click on the backdrop.
   - Changes inside the dialog are staged in `st.session_state` and applied only on Apply, so moving a slider does not rerun the whole backtest.
   - If the pinned Streamlit version cannot do this, use the closest native behaviour, and make sure that a click outside the panel closes it.
   - Check that no custom CSS or iframe overlay is swallowing outside clicks.
