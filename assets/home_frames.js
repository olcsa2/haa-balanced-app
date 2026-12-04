/* Motion and interaction of the home-page frames (DESIGN.md 10.2-10.6).
   DATA is set by haa/landing.py. The HTML is already in its final state; this
   script only animates towards it (html.motion is set only when motion is allowed)
   and handles the allocation readout and the ranking buttons. Nothing here changes the
   size of the frame or of any box. */
(function () {
"use strict";
const doc = document.documentElement;
const motion = doc.classList.contains("motion");
const $ = id => document.getElementById(id);
const pctText = (v, d, sign) => ((sign && v > 0 ? "+" : "") + (v * 100).toFixed(d) + "%").replace("-", "−");

// Reveal once when the frame first enters the view; never replay or hide again.
function revealOnce(onReveal) {
  if (!motion) { if (onReveal) onReveal(true); return; }
  const go = () => { doc.classList.add("in"); if (onReveal) onReveal(false); };
  if (!("IntersectionObserver" in window)) { go(); return; }
  const io = new IntersectionObserver(entries => {
    if (entries.some(e => e.isIntersecting)) { io.disconnect(); requestAnimationFrame(go); }
  }, { threshold: 0.3 });
  io.observe(document.body);
}

// cubic-bezier timing function (x1, y1, x2, y2), solved for x by Newton steps
function bezier(x1, y1, x2, y2) {
  const cx = 3 * x1, bx = 3 * (x2 - x1) - cx, ax = 1 - cx - bx;
  const cy = 3 * y1, by = 3 * (y2 - y1) - cy, ay = 1 - cy - by;
  const sx = t => ((ax * t + bx) * t + cx) * t, sy = t => ((ay * t + by) * t + cy) * t;
  const dx = t => (3 * ax * t + 2 * bx) * t + cx;
  return x => {
    let t = x;
    for (let i = 0; i < 8; i++) { const e = sx(t) - x, d = dx(t); if (Math.abs(e) < 1e-5 || !d) break; t -= e / d; }
    return sy(Math.min(1, Math.max(0, t)));
  };
}

// ---------- hero: history playback ----------
// The pen draws the growth of 1 month by month. Time is not spread evenly: crisis
// months take 2.6x as long, so the playback slows down where the story happens.
// The three headline numbers are measured from the start up to the pen's month,
// so they evolve with the history and land exactly on the prospectus values.
const FULL_MS = 7600, REPEAT_MS = 3200;
function hero() {
  const plot = $("plot"), lines = $("lines"), pen = $("pen"), readout = $("readout");
  const root = document.querySelector("main.hero");
  const n = DATA.n, haa = DATA.haa, lo = Math.log(DATA.lo), hi = Math.log(DATA.hi);
  const finalText = readout.textContent;
  const bands = Array.from(document.querySelectorAll(".band[data-a], .clabel[data-a]"));
  const kpiTo = $("kpi-to"), finalTo = kpiTo ? kpiTo.textContent : "";
  const kpis = Array.from(document.querySelectorAll(".kpi[data-m]")).map(el => ({
    key: el.dataset.m, v: el.querySelector(".v"), a: el.querySelector(".c6040"), b: el.querySelector(".cspy"),
    finals: [el.querySelector(".v").textContent, (el.querySelector(".c6040") || {}).textContent,
             (el.querySelector(".cspy") || {}).textContent] }));
  const ease = bezier(0.42, 0, 0.18, 1);          // gentle start, long and soft deceleration
  const yPct = v => 100 - (Math.log(v) - lo) / (hi - lo) * 100;
  let raf = 0;

  // cumulative time weight per month: crisis months are slower
  const slow = new Set(DATA.slow || []);
  const cum = [0];
  for (let i = 0; i < n; i++) cum.push(cum[i] + (slow.has(i) ? 2.6 : 1));
  const total = cum[n];
  function monthAt(share) {                        // share of elapsed time -> fractional month k
    const target = share * total;
    let a = 0, b = n;
    while (b - a > 1) { const m = (a + b) >> 1; if (cum[m] <= target) a = m; else b = m; }
    const span = cum[a + 1] - cum[a];
    return Math.min(n, a + (span ? (target - cum[a]) / span : 0));
  }

  const fmt = { cagr: v => pctText(v, 2), mdd: v => pctText(v, 2), sharpe: v => v.toFixed(2).replace("-", "−") };
  function showKpis(i) {
    kpis.forEach(k => {
      const f = fmt[k.key], get = s => DATA.run[s][k.key][i];
      const val = (x, fallback) => (x === null || x === undefined) ? "–" : f(x);
      k.v.textContent = val(get("haa"));
      if (k.a) k.a.textContent = val(get("b6040"));
      if (k.b) k.b.textContent = val(get("spy"));
    });
    if (kpiTo) kpiTo.textContent = DATA.labels[i];
  }

  function place(k) {
    const w = plot.clientWidth, h = plot.clientHeight;
    const i = Math.min(n - 1, Math.floor(k)), f = Math.min(1, k - i);
    const v = haa[i] + (haa[i + 1] - haa[i]) * f;
    const x = k / n;
    lines.style.clipPath = `inset(-8px ${((1 - x) * 100).toFixed(3)}% -8px -8px)`;
    pen.style.transform = `translate(${(x * w).toFixed(1)}px, ${(yPct(v) / 100 * h).toFixed(1)}px)`;
    const month = Math.min(n, Math.round(k));
    readout.textContent = `${DATA.labels[month]} · ×${v.toFixed(2)}`;
    showKpis(month);
    bands.forEach(b => { if (k >= +b.dataset.a) b.classList.add("on"); });
  }
  function finish() {
    cancelAnimationFrame(raf);
    lines.style.clipPath = "";
    pen.style.transform = "";
    pen.style.left = ""; pen.style.top = "";
    readout.textContent = finalText;
    kpis.forEach(k => { k.v.textContent = k.finals[0]; if (k.a) k.a.textContent = k.finals[1]; if (k.b) k.b.textContent = k.finals[2]; });
    if (kpiTo) kpiTo.textContent = finalTo;
    bands.forEach(b => b.classList.add("on"));
    root.classList.remove("playing");
    root.classList.add("done");
  }
  function play(duration, delay) {
    cancelAnimationFrame(raf);
    root.classList.remove("done");
    root.classList.add("playing");
    bands.forEach(b => b.classList.remove("on"));
    pen.style.left = "0"; pen.style.top = "0";     // from here on the pen moves only by transform
    let t0 = 0, ready = !delay;
    if (delay) delay.then(() => { ready = true; });
    const step = now => {
      if (!ready) { raf = requestAnimationFrame(step); return; }
      if (!t0) t0 = now;                           // start on the first frame after the wait
      const u = Math.min(1, (now - t0) / duration);
      place(monthAt(ease(u)));
      if (u < 1) raf = requestAnimationFrame(step); else finish();
    };
    place(0);
    raf = requestAnimationFrame(step);
  }

  $("skip").addEventListener("click", finish);
  $("replay").addEventListener("click", () => play(FULL_MS));
  const tributeClosed = tribute();                 // the playback starts only after the tribute is closed
  if (!motion) { root.classList.add("done"); $("replay").hidden = true; return; }
  let seen = false;
  try { seen = sessionStorage.getItem("haa-playback") === "1"; sessionStorage.setItem("haa-playback", "1"); } catch (e) {}
  // the start state is shown at once; the movement waits for the fonts plus a short beat
  const fonts = (document.fonts && document.fonts.ready) || Promise.resolve();
  play(seen ? REPEAT_MS : FULL_MS, Promise.all([fonts, tributeClosed]).then(() => new Promise(r => setTimeout(r, 450))));
  window.addEventListener("resize", () => { if (!root.classList.contains("playing")) finish(); });
}

// ---------- tribute: shown once per browser session, before the hero playback ----------
function tribute() {
  const box = $("tribute"), go = $("tribute-go");
  if (!box) return Promise.resolve();
  let seen = false;
  try { seen = sessionStorage.getItem("haa-tribute") === "1"; } catch (e) {}
  if (seen) return Promise.resolve();
  return new Promise(resolve => {
    box.hidden = false;
    requestAnimationFrame(() => requestAnimationFrame(() => box.classList.add("open")));
    setTimeout(() => go.focus({ preventScroll: true }), 60);
    let closed = false;
    const close = () => {
      if (closed) return;
      closed = true;
      try { sessionStorage.setItem("haa-tribute", "1"); } catch (e) {}
      box.classList.add("closing");
      setTimeout(() => { box.hidden = true; box.classList.remove("open", "closing"); resolve(); }, motion ? 380 : 0);
    };
    go.addEventListener("click", close);
    box.addEventListener("keydown", e => { if (e.key === "Escape" || e.key === "Enter") { e.preventDefault(); close(); } });
    box.addEventListener("click", e => { if (e.target === box) close(); });   // a click on the backdrop also continues
  });
}

// ---------- allocation: point at the chart to read a month ----------
function allocation() {
  const n = DATA.n, cursor = $("cursor"), charts = $("charts");
  let current = n - 1;
  const tickers = ["SPY", "IWM", "VEA", "VWO", "VNQ", "DBC", "IEF", "TLT", "BIL"];
  const colours = { SPY: "#5f8fcc", IWM: "#5f8fcc", VEA: "#5f8fcc", VWO: "#5f8fcc", VNQ: "#a98463", DBC: "#a98463",
                    IEF: "#3fb6a8", TLT: "#3fb6a8", BIL: "#6b7680" };
  const box = $("r-weights");
  box.innerHTML = tickers.map(t => `<span class="rw" data-t="${t}" style="--c:${colours[t]};--s:0">${t} <b>0%</b><i></i></span>`).join("");
  const cells = Array.from(box.children);
  function show(i) {
    i = Math.max(0, Math.min(n - 1, i | 0));
    const w = DATA.holdings[i] || {};
    $("r-month").textContent = DATA.labels[i];
    $("r-tip").textContent = DATA.text.tip.replace("{value}", pctText(DATA.tip[i], 1, true));
    const def = DATA.state[i] === "defensive";
    $("r-state").textContent = def ? DATA.text.def : DATA.text.off;
    $("r-state").className = def ? "def" : "";
    cells.forEach(c => {
      const v = w[c.dataset.t] || 0;
      c.classList.toggle("on", v > 0);
      c.style.setProperty("--s", v.toFixed(3));
      c.querySelector("b").textContent = Math.round(v * 100) + "%";
    });
    const wrap = cursor.parentElement;
    cursor.style.setProperty("--cx", ((i + 0.5) / n * wrap.clientWidth).toFixed(1) + "px");
    current = i;
  }
  // mouse hover, touch (tap or drag) and the arrow keys all move the month
  const fromPointer = e => {
    const r = cursor.parentElement.getBoundingClientRect();
    if (e.clientX >= r.left && e.clientX <= r.right) show(Math.floor((e.clientX - r.left) / r.width * n));
  };
  charts.addEventListener("pointermove", fromPointer);
  charts.addEventListener("pointerdown", fromPointer);
  charts.addEventListener("keydown", e => {
    const step = { ArrowLeft: -1, ArrowRight: 1, Home: -n, End: n }[e.key];
    if (step) { e.preventDefault(); show(current + step); }
  });
  window.addEventListener("resize", () => show(current));
  show(n - 1);
  revealOnce();
}

// ---------- ranking: month buttons ----------
function ranking() {
  const rows = $("rows"), limit = DATA.limit;
  function show(k) {
    const m = DATA.months[k];
    m.rows.forEach((r, rank) => {
      const row = rows.querySelector(`.row[data-t="${r.t}"]`);
      row.style.setProperty("--rank", rank);
      row.className = "row" + (r.top ? " top" : "") + (r.weak ? " weak" : "");
      const bar = row.querySelector(".bar");
      bar.className = "bar " + (r.m > 0 ? "pos" : "neg");
      bar.style.setProperty("--s", (Math.abs(r.m) / limit).toFixed(4));
      row.querySelector(".m").textContent = pctText(r.m, 1, true);
      row.querySelector(".tag").textContent = r.weak ? DATA.text.replaced.replace("{asset}", m.shelter) : (r.top ? DATA.text.held : "");
    });
    $("month").textContent = m.label;
    $("tipline").textContent = DATA.text.tip.replace("{value}", pctText(m.tip, 1, true));
    const w = Object.entries(m.weights).sort((a, b) => b[1] - a[1]).map(([t, v]) => `${t} ${Math.round(v * 100)}%`).join(", ");
    $("weights").textContent = DATA.text.weights.replace("{list}", w);
    document.querySelectorAll(".step").forEach(b => {
      const on = +b.dataset.k === k;
      b.classList.toggle("on", on);
      b.setAttribute("aria-pressed", String(on));
    });
  }
  document.querySelectorAll(".step").forEach(b => b.addEventListener("click", () => show(+b.dataset.k)));
  revealOnce();
}

// ---------- family tree: the arrows draw once ----------
function tree() {
  const edges = Array.from(document.querySelectorAll(".edge"));
  if (motion) edges.forEach(p => { const len = p.getTotalLength(); p.style.strokeDasharray = len; p.style.strokeDashoffset = len; });
  revealOnce(instant => {
    if (instant) return;
    edges.forEach((p, k) => p.animate([{ strokeDashoffset: p.style.strokeDashoffset }, { strokeDashoffset: 0 }],
      { duration: 800, delay: k * 80, easing: "cubic-bezier(0.65, 0, 0.35, 1)", fill: "forwards" }));
  });
}

const run = { hero, allocation, ranking, tree, drawdowns: revealOnce, race: revealOnce }[DATA.kind];
if (run) run();
})();
