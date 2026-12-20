/* Shared workspace. The local server uses a page token and Vercel uses Supabase Auth.
   Every order is virtual. Insert server values as text, never as HTML. */
"use strict";

const $ = (id) => document.getElementById(id);
const state = { page: "dashboard", tab: "stocks", ipoFilter: "All", chartId: null, cache: {}, token: null,
  canWrite: false, book: null };

/* ---------- tiny DOM builder: h("div", {class: "x"}, "text", child) ---------- */
function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") el.className = v;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat()) {
    if (kid === null || kid === undefined || kid === false) continue;
    el.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
  }
  return el;
}

const workspaceFetch = window.zavixCloud?.request || window.fetch.bind(window);
async function api(path) {
  if (state.cache[path]) return state.cache[path];
  const cache = state.cache;
  const r = await workspaceFetch(path, { headers: { Accept: "application/json" } });
  const data = await r.json();
  if (!r.ok) throw new Error(data.error || r.statusText);
  if (!path.startsWith("/api/ask")) cache[path] = data;
  return data;
}

async function post(path, body) {
  if (!state.token) throw new Error("this site was started read-only");
  const r = await workspaceFetch(path, { method: "POST", headers: { "Content-Type": "application/json", "X-Zavix-Token": state.token,
    Accept: "application/json" }, body: JSON.stringify(body) });
  const data = await r.json();
  if (r.status === 409) state.cache = {};
  if (!r.ok) throw new Error(data.error || r.statusText);
  if (path === "/api/chat" || path.endsWith("/preview") || body.preview) return data;
  state.cache = {};  // everything may have changed
  if (path.startsWith("/api/paper/")) {
    state.book = data.book || body.book_id || state.book;
    await refreshDashboardMetrics();
  } else if (path.startsWith("/api/funds/") || path.startsWith("/api/ipo/")) {
    await refreshDashboardMetrics();
  }
  return data;
}

const newKey = () => (crypto.randomUUID ? crypto.randomUUID() : String(Date.now()) + Math.random().toString(36).slice(2));

function confirmBox(title, lines, okLabel, onOk) {
  const ok = h("button", { class: "glass-btn" }, okLabel);
  const cancel = h("button", { class: "glass-btn secondary" }, "Cancel");
  const body = h("div", {}, lines.map((l) => h("p", {}, l)), h("div", { class: "btns" }, ok, cancel));
  ok.addEventListener("click", async () => {
    ok.disabled = true;
    try { await onOk(); $("modal").classList.remove("open"); } catch (e) { toast(e.message); ok.disabled = false; }
  });
  cancel.addEventListener("click", () => $("modal").classList.remove("open"));
  openModal(title, body);
}

const field = (label, input, hint) => h("label", { class: "form-group" }, h("span", { class: "muted" }, label), input, hint ? h("small", { class: "muted" }, hint) : null);
const input = (attrs) => h("input", Object.assign({ class: "form-control" }, attrs));
const select = (options, value) => h("select", { class: "form-control" },
  options.map(([v, t]) => h("option", { value: v, selected: v === value ? "selected" : null }, t)));

function toast(msg) {
  const t = $("toastBox");
  t.textContent = msg;
  t.classList.add("show");
  setTimeout(() => t.classList.remove("show"), 3200);
}

/* ---------- prototype-style building blocks ---------- */
const head = (title, desc) => h("div", { class: "section-head" }, h("div", {}, h("h2", {}, title), desc ? h("p", {}, desc) : null));
const segments = (items, active, fn) => h("div", { class: "segmented-tabs" },
  items.map(([key, label]) => h("button", { class: "seg-tab" + (key === active ? " active" : ""), "aria-pressed": String(key === active), onclick: e => fn(key, e.currentTarget) }, label)));
const chips = (items, active, fn) => h("div", { class: "chip-row" },
  items.map((x) => h("button", { class: "filter-chip" + (x === active ? " active" : ""), onclick: () => fn(x) }, x)));
const summary = (items) => h("div", { class: "liquid-subcard summary" },
  items.map(([k, v, cls, priv]) => h("div", {}, h("small", {}, k), h("strong", { class: [cls || "", priv ? "private" : ""].join(" ").trim() }, v))));
const mark = (m) => h("span", { class: "status-badge mark-" + m }, m === "released" ? "CHECKED" : "WITH WARNING");
const caveat = (c) => (c ? h("div", { class: "caveat" }, "⚠ " + c) : null);
const link = (href, label) => h("a", { class: "src-link", href, target: "_blank", rel: "noopener noreferrer" }, label);
const empty = (text) => h("div", { class: "empty" }, text);
const card = (...kids) => h("div", { class: "liquid-subcard card" }, ...kids);
const list = (items) => h("ul", { class: "plain-list" }, items.map((x) => h("li", {}, x)));

function table(headers, rows) {
  return h("div", { class: "table-wrap" }, h("table", { class: "glass-table stock-table" },
    h("thead", {}, h("tr", {}, headers.map((x) => h("th", {}, x)))),
    h("tbody", {}, rows.map((r) => h("tr", {}, r.map((c) => h("td", {}, c)))))));
}

function claimRows(items) {
  if (!items.length) return empty("Nothing reviewed here.");
  return h("div", { class: "trade-list" }, items.map((c) =>
    h("div", { class: "liquid-subcard trade-row" },
      h("div", { class: "row-body" }, h("strong", {}, c.text), caveat(c.caveat)),
      h("div", {}, mark(c.mark)))));
}

/* ---------- shell: strip, hero, sidebar ---------- */
const MODE_TEXT = { LIVE: "news: live official feeds", "END OF DAY": "prices: end of day", FIXTURE: "test news",
  SYNTHETIC: "synthetic figures", MANUAL: "typed by hand" };
const modesText = (modes) => modes.map((m) => MODE_TEXT[m] || m.toLowerCase()).join(" · ");
async function loadShell() {
  const o = await api(overviewPath());
  // Write requests invalidate the API cache, but the data warning must remain visible.
  state.testData = o.test_data;
  $("contextLine").textContent = modesText(o.modes);
  const label = $("modeLabel");
  // The badge describes the PRICES. "LIVE" in the modes only ever means news feeds were collected live.
  label.textContent = o.test_data ? "TEST DATA" : (o.modes.includes("END OF DAY") ? "END OF DAY PRICES" : "NO PRICES");
  label.parentElement.classList.toggle("test", o.test_data);
  const name = state.account || (o.greeting.split(", ")[1] || "").trim();
  state.greetingName = name;
  $("profileName").textContent = name || "Local";
  $("avatar").textContent = (name || "Z").charAt(0).toUpperCase();
  $("reviewSummary").textContent = `${o.review.released} checked · ${o.review.qualified} with warnings · ${o.review.held_back} held back`;

  displayDashboardMetrics(o);

  // moving strip: reviewed drivers and holding prices, each with its date and mode (doubled for a seamless loop)
  const group = () => h("div", { class: "ticker-group" }, o.ticker.length ? o.ticker.map((t) =>
    h("span", { class: "ticker-quote" }, t.label, h("strong", { class: t.cls }, t.value), h("span", { class: "note" }, t.note)))
    : h("span", { class: "ticker-quote" }, "No reviewed figures yet"));
  $("tickerTrack").replaceChildren(group(), group());

  // sidebar: drivers, data sources, review
  const side = $("sidebar");
  side.replaceChildren(
    h("div", { class: "liquid-glass index-card" }, h("h3", {}, "Figures in this briefing"),
      h("p", { class: "muted" }, "Morning briefing · as of " + o.as_of + " · " + modesText(o.modes)),
      o.ticker.map((t) => h("div", { class: "index-row" }, h("span", { class: "index-name" }, t.label),
        h("span", { class: "index-right" }, h("span", { class: "index-val" }, t.value), h("span", { class: "index-chg " + t.cls }, t.note))))),
    h("div", { class: "liquid-glass index-card" }, h("h3", {}, "Data sources"),
      o.sources.map((s) => h("div", { class: "index-row" }, h("span", { class: "index-name" }, s.name),
        h("span", { class: "index-right" }, h("span", { class: "index-chg " + (s.state === "ok" ? "up" : s.state === "problem" ? "down" : "neutral") },
          s.state === "ok" ? "ok" : s.state === "problem" ? "problem" : "not collected"),
          h("span", { class: "index-val muted" }, s.live ? "live on" : "live off"))))),
  );
  $("gapDot").hidden = !o.sources.some((s) => s.problems.length);
  $("benchmark").hidden = true;
  $("quotes").replaceChildren();
  const market = o.test_data && await api("/api/market").catch(() => null);
  state.hasMarket = !!market;
  if (market) {
    const indices = await api("/api/indices").catch(() => null);
    if (indices) showMarketSnapshot(market, indices);
  }
}

function overviewPath() {
  return state.book ? "/api/overview?book=" + encodeURIComponent(state.book) : "/api/overview";
}

async function refreshDashboardMetrics() {
  const path = overviewPath();
  const cache = state.cache;
  try {
    const overview = await api(path);
    if (cache === state.cache && path === overviewPath()) displayDashboardMetrics(overview);
  } catch {
    if (cache === state.cache && path === overviewPath()) {
      for (const id of ["kpiValue", "kpiPnl", "kpiWarnings", "holdingCount"]) $(id).textContent = "—";
      $("priceMode").textContent = "Portfolio update unavailable";
    }
  }
}

function displayDashboardMetrics(o) {
  if (o.kpis) {
    $("kpiValue").textContent = o.kpis.value;
    $("kpiPnl").textContent = o.kpis.pnl;
    $("kpiPnl").className = "kpi-value private " + o.kpis.pnl_cls;
    $("kpiPnlNote").textContent = "on " + o.kpis.pnl_count;
    $("kpiWarnings").textContent = String(o.kpis.warnings);
    $("kpiWarnings").className = "kpi-value " + (o.kpis.warnings ? "down" : "up");
    $("kpiProfile").textContent = "limits: " + o.kpis.profile;
    $("priceMode").textContent = o.kpis.price_mode + " · " + o.kpis.priced + " priced";
    $("bookName").textContent = o.kpis.book;
    $("holdingCount").textContent = o.kpis.priced.split(" of ")[1];
  } else {
    $("priceMode").textContent = "no portfolio loaded";
  }

}

function showMarketSnapshot(market, indices) {
  const { advances, declines, unchanged } = indices.breadth;
  $("contextLine").replaceChildren(
    h("span", {}, h("b", { class: "up" }, "▲ " + advances), " Advancing"),
    h("span", {}, h("b", { class: "down" }, "▼ " + declines), " Declining"),
    h("span", {}, h("b", {}, unchanged), " Unchanged"));
  const movers = [...market.stocks].sort((a, b) => b.price.changePct - a.price.changePct);
  for (const s of [movers[0], movers.at(-1)]) {
    if (!s) continue;
    $("quotes").append(h("button", { title: "Open " + s.symbol + " · synthetic day change",
      onclick: () => go("market", { symbol: s.symbol }) }, s.symbol,
      h("b", { class: pctCls(s.price.changePct) }, signed(s.price.changePct))));
  }
  const idx = indices.indices.find((i) => i.symbol === "SYN50");
  if (!idx?.sparkline?.length) return;
  const box = $("benchmark");
  const c = h("canvas", { role: "slider", tabindex: "0", "aria-label": idx.name + " intraday price",
    "aria-valuemin": "0", "aria-valuemax": String(idx.sparkline.length - 1), "aria-valuenow": "0" });
  c.width = 720;
  c.height = 220;
  const ctx = c.getContext("2d");
  if (!ctx) return;
  const low = Math.min(...idx.sparkline), high = Math.max(...idx.sparkline);
  const color = idx.changePct >= 0 ? "#2dd4a0" : "#ff8078";
  const fill = ctx.createLinearGradient(0, 20, 0, c.height);
  fill.addColorStop(0, color + "70");
  fill.addColorStop(1, color + "08");
  const points = idx.sparkline.map((v, i) => [
    6 + i * 708 / Math.max(idx.sparkline.length - 1, 1),
    194 - (v - low) / (high - low || 1) * 148
  ]);
  const tip = h("div", { class: "index-scrub-tip", "aria-hidden": "true", hidden: true });
  const plot = h("div", { class: "index-scrubber" }, c, tip);
  let selected = null, drawing = true, dragging = null;
  function readout(i) {
    const minutes = 9 * 60 + 15 + i * 15;
    const time = String(Math.floor(minutes / 60)).padStart(2, "0") + ":" + String(minutes % 60).padStart(2, "0");
    return idx.sparkline[i].toLocaleString("en-IN", { maximumFractionDigits: 2 }) + " · " + time + " IST";
  }
  function paint(progress) {
    ctx.clearRect(0, 0, c.width, c.height);
    const end = progress * (points.length - 1);
    const whole = Math.floor(end);
    const last = points[Math.min(whole, points.length - 1)];
    let x = last[0], y = last[1];
    ctx.lineJoin = "round";
    ctx.lineCap = "round";
    ctx.lineWidth = 4;
    ctx.strokeStyle = color;
    ctx.beginPath();
    ctx.moveTo(points[0][0], points[0][1]);
    for (let i = 1; i <= whole; i++) ctx.lineTo(points[i][0], points[i][1]);
    if (whole < points.length - 1) {
      const next = points[whole + 1], fraction = end - whole;
      x += (next[0] - x) * fraction;
      y += (next[1] - y) * fraction;
      ctx.lineTo(x, y);
    }
    ctx.stroke();
    ctx.lineTo(x, c.height);
    ctx.lineTo(0, c.height);
    ctx.closePath();
    ctx.fillStyle = fill;
    ctx.fill();
    if (selected !== null) {
      const [sx, sy] = points[selected];
      ctx.beginPath();
      ctx.setLineDash([5, 5]);
      ctx.strokeStyle = "#93c5dc";
      ctx.lineWidth = 1.5;
      ctx.moveTo(sx, 0);
      ctx.lineTo(sx, c.height);
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.beginPath();
      ctx.arc(sx, sy, 7, 0, Math.PI * 2);
      ctx.fillStyle = color;
      ctx.fill();
      ctx.strokeStyle = "#fff";
      ctx.lineWidth = 3;
      ctx.stroke();
    }
  }
  function selectPoint(i) {
    selected = Math.max(0, Math.min(points.length - 1, i));
    drawing = false;
    c.setAttribute("aria-valuenow", String(selected));
    c.setAttribute("aria-valuetext", readout(selected));
    tip.textContent = readout(selected);
    tip.hidden = false;
    const x = points[selected][0] / c.width * c.clientWidth;
    tip.style.left = Math.max(5, Math.min(c.clientWidth - tip.offsetWidth - 5, x - tip.offsetWidth / 2)) + "px";
    paint(1);
  }
  function selectAt(event) {
    const rect = c.getBoundingClientRect();
    const x = (event.clientX - rect.left) / rect.width * c.width;
    selectPoint(Math.round((x - 6) / 708 * (points.length - 1)));
  }
  function clearPoint() {
    selected = null;
    tip.hidden = true;
    if (!drawing) paint(1);
  }
  c.addEventListener("pointerdown", e => {
    if (e.button !== 0) return;
    dragging = e.pointerId;
    c.setPointerCapture(e.pointerId);
    selectAt(e);
  });
  c.addEventListener("pointermove", e => {
    if (e.pointerType === "mouse" || e.pointerId === dragging) selectAt(e);
  });
  c.addEventListener("pointerup", e => { if (e.pointerId === dragging) dragging = null; });
  c.addEventListener("pointercancel", () => { dragging = null; clearPoint(); });
  c.addEventListener("pointerleave", e => { if (e.pointerType === "mouse" && dragging === null) clearPoint(); });
  c.addEventListener("lostpointercapture", () => { dragging = null; });
  c.addEventListener("keydown", e => {
    const keys = { ArrowLeft: (selected ?? points.length - 1) - 1, ArrowRight: (selected ?? -1) + 1,
      Home: 0, End: points.length - 1 };
    if (e.key in keys) { e.preventDefault(); selectPoint(keys[e.key]); }
    else if (e.key === "Escape") clearPoint();
  });
  c.addEventListener("blur", clearPoint);
  c.setAttribute("aria-valuetext", readout(0));
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    drawing = false;
    paint(1);
  } else {
    let started;
    const frame = time => {
      if (!c.isConnected || !drawing) return;
      if (started === undefined) started = time;
      const t = Math.min((time - started) / 1800, 1);
      paint(1 - Math.pow(1 - t, 3));
      if (t < 1) requestAnimationFrame(frame);
      else drawing = false;
    };
    requestAnimationFrame(frame);
  }
  box.replaceChildren(h("div", { class: "card-top" }, h("h3", {}, idx.name), h("small", {}, "1D")),
    h("div", { class: "index-plot" }, h("div", {}, h("strong", {}, idx.value.toLocaleString("en-IN", { minimumFractionDigits: 2 })),
      h("b", { class: pctCls(idx.changePct) }, signed(idx.changePct), " day change")),
      h("div", { class: "index-scrub-area" }, h("span", { class: "index-scrub-label" }, "Hover / Drag to Scrub"), plot)),
    h("div", { class: "holdings-foot" }, h("span", {}, "Day low ", h("strong", {}, idx.dayLow.toLocaleString("en-IN"))),
      h("span", {}, "Day high ", h("strong", {}, idx.dayHigh.toLocaleString("en-IN")))));
  box.hidden = false;
}

/* ---------- pages ---------- */
let dashboardOpenOrigin = null;
async function dashboard(ws) {
  const synthetic = state.hasMarket;
  const tabs = synthetic
    ? [["stocks", "Stocks & Markets"], ["ipo", "IPO"], ["funds", "Mutual Funds"], ["etfs", "ETFs"], ["calendar", "Calendar"],
       ["trades", "Action Taken (My Trades)"],
       ["changes", "Market News"], ["companies", "Companies"], ["uncertain", "What's uncertain"]]
    : [["changes", "What changed"], ["companies", "Companies & Funds"], ["ipo", "IPO"], ["uncertain", "What's uncertain"]];
  if (!tabs.some(([k]) => k === state.tab)) state.tab = tabs[0][0];
  const tabBar = segments(tabs, state.tab, (t, button) => {
    dashboardOpenOrigin = { tab: t, rect: button.getBoundingClientRect() };
    state.tab = t;
    render();
  });
  tabBar.classList.add("dashboard-sections");
  const panel = h("section", { class: "dashboard-panel" });
  ws.append(tabBar, panel);
  ws = panel;
  if (state.tab === "stocks") return stocksTab(ws);
  if (state.tab === "funds") return fundsTab(ws);
  if (state.tab === "etfs") return etfsTab(ws);
  if (state.tab === "calendar") return calendarTab(ws);
  if (state.tab === "trades") return tradesTab(ws);
  if (state.tab === "ipo" && synthetic) { await ipoTab(ws); return ipoPractice(ws); }
  if (state.tab === "changes") return changesTab(ws);
  if (state.tab === "companies") return companiesTab(ws);
  if (state.tab === "ipo") return ipoTab(ws);
  return uncertainTab(ws);
}

function animateDashboardPanel(panel, origin) {
  if (!panel || !origin || matchMedia("(prefers-reduced-motion: reduce)").matches || !panel.animate) return;
  const rect = panel.getBoundingClientRect();
  const x = Math.max(0, Math.min(rect.width, origin.left + origin.width / 2 - rect.left));
  panel.style.transformOrigin = x + "px top";
  panel.classList.add("dashboard-panel-opening");
  const animation = panel.animate([
    { opacity: 0, transform: "translateY(-12px) scale(.98, .995)" },
    { opacity: 1, transform: "translateY(2px) scale(1.002, 1.001)", offset: .78 },
    { opacity: 1, transform: "translateY(0) scale(1)" }
  ], { duration: 520, easing: "cubic-bezier(.20, 1.12, .32, 1)" });
  animation.finished.catch(() => {}).finally(() => {
    panel.classList.remove("dashboard-panel-opening");
    panel.style.removeProperty("transform-origin");
  });
}

async function changesTab(ws) {
  const b = await api("/api/briefing");
  if (b.news && b.news.length) {
    const cats = ["All", ...new Set(b.news.map((n) => n.category))];
    const cat = state.newsCat && cats.includes(state.newsCat) ? state.newsCat : "All";
    ws.append(head("Market News - synthetic desk", "Headlines generated from the synthetic market data only (no real or invented events). Agent 01 reads them as media reports; Agent 04 checks every number."));
    ws.append(chips(cats, cat, (c) => { state.newsCat = c; render(); }));
    ws.append(h("div", { class: "trade-list" }, b.news.filter((n) => cat === "All" || n.category === cat).map((n) =>
      h("div", { class: "liquid-subcard trade-row" },
        h("div", { class: "row-body" }, h("div", { class: "muted" }, `${n.category} · ${n.source} · ${n.when}`),
          h("strong", {}, n.headline), h("div", { class: "muted small" }, n.summary),
          h("div", { class: "caveat" }, (n.shown ? "⚠ " : "⛔ HELD BACK: ") + n.reasons.join("; "))),
        h("div", {}, n.shown ? h("span", { class: "status-badge " + (n.sentiment === "BEARISH" ? "status-closed" : "status-open") }, n.sentiment)
          : h("span", { class: "status-badge status-closed" }, "WITHHELD"))))));
  }
  ws.append(head("What changed overnight", "Official releases, checked by the reviewer. Open the source before acting on anything."));
  ws.append(b.changes.length ? h("div", { class: "trade-list" }, b.changes.map((c) =>
    h("div", { class: "liquid-subcard trade-row" },
      h("div", { class: "row-body" }, h("div", { class: "muted" }, c.publisher + " · " + c.when + (c.revised ? " · revised" : "")),
        h("strong", {}, c.title), link(c.link, "Source ↗"), caveat(c.caveat)),
      h("div", {}, mark(c.mark))))) : empty("Nothing new from the monitored sources."));
  if (b.older_first_seen) ws.append(h("p", { class: "muted" }, `${b.older_first_seen} older release(s) were collected for the first time (not overnight news).`));

  ws.append(head("Driver changes"));
  ws.append(claimRows(b.drivers.map((d) => ({ ...d, text: d.text + (d.auto ? " (decision read from the release by keyword rule)" : "") }))));

  ws.append(head("Why it may matter to your holdings", "Untested hypotheses from the rule map. Watched stocks carry no weight."));
  if (!b.has_portfolio) ws.append(empty("No portfolio loaded."));
  else if (!b.impact.length) ws.append(empty("No reviewed note matches a holding or watched stock."));
  else ws.append(table(["Driver", "Sector", "Direction", "Your holdings (weight)", "Watched only"],
    b.impact.map((m) => [m.driver, m.sector, h("span", { class: m.cls }, m.direction), h("span", { class: "private" }, m.held.join(", ") || "-"), m.watched.join(", ") || "-"])));
  if (b.unmatched.length) ws.append(h("p", { class: "muted" }, "Not checked (sector unknown): " + b.unmatched.join(", ")));

  ws.append(head("Held back by the reviewer"));
  ws.append(b.held_back.length ? h("div", { class: "trade-list" }, b.held_back.map((x) =>
    h("div", { class: "liquid-subcard trade-row" }, h("div", { class: "row-body" }, h("strong", {}, x.text), h("div", { class: "caveat" }, x.reasons.join("; "))),
      h("span", { class: "status-badge status-closed" }, x.verdict.toUpperCase())))) : empty("Nothing was held back."));
}

async function companiesTab(ws) {
  const c = await api("/api/companies");
  ws.append(head("Company results and funds", "From filed results and fund factsheets. A stale factsheet never describes current exposure."));
  ws.append(c.has_data ? claimRows(c.items) : empty("No company or fund data loaded."));
}

async function ipoTab(ws) {
  const d = await api("/api/ipos");
  ws.append(head("IPO Centre", "From the latest filed offer documents. Grey-market quotes are never shown or used."));
  const filters = ["All", "Open", "Upcoming", "Closed", "Listed"];
  ws.append(chips(filters, state.ipoFilter, (f) => { state.ipoFilter = f; render(); }));
  const shown = d.cards.filter((c) =>
    state.ipoFilter === "All" ||
    c.status === state.ipoFilter.toLowerCase() ||
    (state.ipoFilter === "Closed" && c.status === "listed"));
  if (!shown.length) ws.append(empty("No IPOs in this group."));
  ws.append(h("div", { class: "card-grid" }, shown.map((c) => card(
    h("div", { class: "card-top" }, h("h3", {}, c.company), h("span", { class: "status-badge status-" + (c.status === "open" ? "open" : c.status === "upcoming" ? "upcoming" : "closed") }, c.status.toUpperCase())),
    h("div", { class: "metric" }, c.band),
    h("p", {}, `${c.board === "sme" ? "SME" : "Mainboard"} · lot ${c.lot} · minimum ${c.min_application}`),
    h("p", {}, `${c.dates}`),
    h("p", {}, `Issue ${c.size} · offer for sale ${c.ofs_share} · P/E ${c.pe}`),
    h("p", {}, "Subscription: " + c.subscription),
    h("p", { class: "muted" }, "From " + c.document + (c.changes.length ? " · corrected: " + c.changes.join("; ") : "")),
    c.notes.length ? list(c.notes.map((n) => n.text + (n.caveat ? " (⚠ " + n.caveat + ")" : ""))) : null,
    c.grey_market_quotes ? h("p", { class: "caveat" }, `${c.grey_market_quotes} unverified grey-market quote(s) exist - not shown, not used.`) : null,
    h("div", { class: "btns" },
      h("a", { class: "glass-btn small", href: "https://www.nseindia.in/market-data/all-upcoming-issues-ipo" }, "Practice apply (coming)"),
      link(d.asba_guide, "How real applications work (SEBI) ↗"))))));
}

async function uncertainTab(ws) {
  const u = await api("/api/uncertain");
  ws.append(head("What is uncertain", "Every known gap from every agent. Unknowns stay unknown - nothing is filled in."));
  ws.append(u.gaps.length ? list(u.gaps) : empty("No known gaps."));
  ws.append(head("Not monitored yet"));
  ws.append(list(u.not_monitored));
  const r = u.run;
  ws.append(head("How this briefing was made"));
  ws.append(summary([["As of (UTC)", r.as_of_utc], ["Rule map", "v" + r.rule_map_version], ["Claims reviewed", String(r.counts.reviewed_claims)],
    ["Fund look-through", r.fund_lookthrough.join(", ") || "none"]]));
  ws.append(list(Object.entries(r.agents).filter(([, v]) => v).map(([k, v]) => `${k} v${v}`)));
}

async function portfolioPage(ws) {
  const p = await api("/api/portfolio");
  if (!p.has_portfolio) { ws.append(head("Portfolio"), empty("No portfolio loaded. Start the site with --portfolio-db, --book and --prices.")); return; }
  ws.append(head(p.book, `Prices: ${p.mode}. Risk profile '${p.profile}' - ${p.profile_description}.`));
  ws.append(table(["Holding", "Sector", "Qty", "Price (date)", "Value", "Weight", "Cost incl. fees", "P&L"], p.rows.map((r) => [
    h("div", {}, h("div", { class: "stock-symbol" }, r.name),
      r.lookthrough ? h("div", { class: "stock-qty", title: r.lookthrough }, "split by fresh factsheet (see sectors below)") : null),
    r.sector, h("span", { class: "private num" }, r.qty),
    h("span", {}, h("span", { class: "num" }, r.price), r.price_date ? h("div", { class: "stock-qty" }, r.price_date + (r.stale ? " · STALE" : "")) : null),
    h("span", { class: "private num" }, r.value), h("span", { class: "num" }, r.weight),
    h("span", {}, h("span", { class: "private num" }, r.cost), r.basis_complete ? null : h("div", { class: "stock-qty" }, "incomplete")),
    h("span", { class: "private num " + r.pnl_cls }, r.pnl)])));
  ws.append(head("Concentration by sector"));
  ws.append(h("div", {}, p.sectors.map((s) => h("div", { class: "bar-row" }, h("span", { class: "label" }, s.sector),
    h("div", { class: "bar-track" }, h("div", { class: "bar-fill", "data-w": s.width })), h("span", { class: "val" }, s.weight)))));
  ws.querySelectorAll(".bar-fill").forEach((el) => { el.style.width = Math.min(100, parseFloat(el.dataset.w)) + "%"; });
  ws.append(head("Risk warnings"));
  ws.append(p.breaches.length ? list(p.breaches) : empty("Within all limits of your risk profile."));
  portfolioWatchlist(ws, p);
  ws.append(head("Gaps"));
  ws.append(p.gaps.length ? list(p.gaps) : empty("None."));
  await practiceBooks(ws);
}

function portfolioWatchlist(ws, p) {
  ws.append(head("Watchlist", "Tracked only - no quantity and no weight in any total."));
  if (!p.has_portfolio) return ws.append(empty("No portfolio loaded."));
  ws.append(p.watchlist.length ? h("ul", { class: "plain-list" }, p.watchlist.map((w) => h("li", {}, `${w.name} · ${w.sector} `,
    state.canWrite ? h("button", { class: "glass-btn secondary small", onclick: () => confirmBox("Remove from watchlist",
      [w.name], "Remove", async () => { toast((await post("/api/watchlist/remove", { instrument_id: w.id })).message); render(); }) }, "Remove") : null)))
    : empty("Empty."));
}

async function holdingsForms(ws) {
  if (!state.canWrite) return;
  const meta = await api("/api/books");
  ws.append(window.zavixCloud
    ? head("Add a practice holding", "Use sample figures. Your changes are saved to your account and reset with the dataset.")
    : head("Add a real holding", "From your contract note or Demat statement. Saved only on this computer, in your real-holdings record (never traded here)."));
  const f = {
    isin: input({ placeholder: "e.g. INE002A01018", maxlength: "12" }), symbol: input({ placeholder: "e.g. RELIANCE", maxlength: "30" }),
    name: input({ placeholder: "Company name", maxlength: "80" }),
    sector: select([["", "Sector unknown"], ...meta.sectors.map((x) => [x.id, x.label])], ""),
    qty: input({ inputmode: "numeric", placeholder: "Shares" }), price: input({ inputmode: "decimal", placeholder: "₹ per share" }),
    fees: input({ inputmode: "decimal", placeholder: "₹ total, optional" }), date: input({ type: "date" }),
  };
  const body = (preview) => ({ preview, instrument: { isin: f.isin.value, nse_symbol: f.symbol.value, name: f.name.value, sector: f.sector.value },
    lot: { quantity: f.qty.value, price: f.price.value, fees: f.fees.value || "0", acquired_on: f.date.value } });
  const go = h("button", { class: "glass-btn" }, "Check and save…");
  go.addEventListener("click", async () => {
    try {
      const pv = await post("/api/holdings", body(true));
      confirmBox(window.zavixCloud ? "Save this practice holding?" : "Save this real holding?", [pv.message, pv.new_company ? "New company - it will be added with the ISIN, symbol and sector you typed." : "Company already known."],
        "Save", async () => { toast((await post("/api/holdings", body(false))).message); render(); });
    } catch (e) { toast(e.message); }
  });
  ws.append(h("div", { class: "liquid-subcard card form-grid" }, field("ISIN", f.isin), field("NSE symbol", f.symbol), field("Name", f.name),
    field("Sector", f.sector, "Used to match news notes; leave unknown if unsure"), field("Quantity", f.qty), field("Buy price", f.price),
    field("Charges", f.fees), field("Purchase date", f.date), h("div", { class: "btns" }, go)));

  ws.append(head("Watch a stock", "Tracked only - no quantity, no weight in any total."));
  const w = { isin: input({ placeholder: "ISIN", maxlength: "12" }), symbol: input({ placeholder: "NSE symbol", maxlength: "30" }), name: input({ placeholder: "Name", maxlength: "80" }) };
  const add = h("button", { class: "glass-btn secondary" }, "Add to watchlist");
  add.addEventListener("click", async () => {
    try { toast((await post("/api/watchlist", { isin: w.isin.value, nse_symbol: w.symbol.value, name: w.name.value })).message); render(); } catch (e) { toast(e.message); }
  });
  ws.append(h("div", { class: "liquid-subcard card form-grid" }, field("ISIN", w.isin), field("NSE symbol", w.symbol), field("Name", w.name), h("div", { class: "btns" }, add)));

  if (!meta.demo) {
    const sync = h("button", { class: "glass-btn secondary" }, "Fetch end-of-day prices (Tej HQ)");
    sync.addEventListener("click", async () => {
      sync.disabled = true; sync.textContent = "Fetching… (about 4 seconds per stock)";
      try { const r = await post("/api/prices/sync", {}); openModal("Prices synced", list(r.log)); render(); } catch (e) { toast(e.message); sync.disabled = false; }
    });
    ws.append(head("Prices", `Latest stored trading day: ${meta.latest_prices} (END OF DAY, not live; new prices arrive after about 18:30 IST).`), sync);
  }
}

/* ---------- Trade page: VIRTUAL practice orders ---------- */
async function tradePage(ws) {
  if (!state.canWrite) { ws.append(head("Trade"), empty("This site was started read-only (--read-only).")); return; }
  const meta = await api("/api/books");
  const books = meta.books.filter((b) => b.kind !== "manual" && b.replay_date);
  ws.append(head("Practice trading (virtual money)", `Orders are virtual and fill on END OF DAY prices (latest stored day ${meta.latest_prices}). Nothing reaches a broker.`));
  ws.append(newBookCard(meta));
  if (!books.length) { ws.append(empty("No practice book yet - create one above.")); return; }
  if (!state.book || !books.some((b) => b.book === state.book)) state.book = books[0].book;
  ws.append(chips(books.map((b) => b.book), state.book, (b) => { state.book = b; refreshDashboardMetrics(); render(); }));
  const d = await api("/api/orders?book=" + encodeURIComponent(state.book));
  const s = d.summary;
  ws.append(summary([["Book", s.book], ["Replay date", s.replay_date], ["Value (" + meta.prices_mode + ")", s.value], ["Free cash", s.cash],
    ["Set aside", s.reserved], ["Mode", s.mode], ["Kill switch", s.kill_switch ? "ON" : "off", s.kill_switch ? "down" : "up"],
    ["Books balance", s.reconciled ? "yes" : "NO", s.reconciled ? "up" : "down"]]));
  if (!s.reconciled) ws.append(list(s.problems));

  const process = h("button", { class: "glass-btn" }, d.days_waiting ? `Process next trading day (${d.days_waiting} waiting)` : "Process new prices");
  process.addEventListener("click", async () => {
    try { const r = await post("/api/paper/process", { book_id: s.book }); openModal(r.message, r.log.length ? list(r.log) : empty("No fills or events that day.")); render(); }
    catch (e) { toast(e.message); }
  });
  const kill = h("button", { class: "glass-btn secondary" }, s.kill_switch ? "Turn kill switch off" : "Kill switch: cancel all orders");
  kill.addEventListener("click", () => confirmBox(s.kill_switch ? "Turn the kill switch off?" : "Cancel every open order and block new ones?", [s.book],
    s.kill_switch ? "Turn off" : "Kill switch ON", async () => { toast((await post("/api/paper/kill-switch", { book_id: s.book, on: !s.kill_switch })).message); render(); }));
  const reset = h("button", { class: "glass-btn secondary" }, "Reset this book…");
  reset.addEventListener("click", () => {
    const typed = input({ placeholder: s.book });
    const ok = h("button", { class: "glass-btn" }, "Reset");
    ok.addEventListener("click", async () => {
      try { toast((await post("/api/paper/reset", { book_id: s.book, confirm: typed.value })).message); $("modal").classList.remove("open"); render(); } catch (e) { toast(e.message); }
    });
    openModal("Reset " + s.book + "?", h("div", {}, h("p", {}, "All positions and open orders of this practice book are cleared and it starts again with its virtual cash. History is kept. Type the book name to confirm."), typed, h("div", { class: "btns" }, ok)));
  });
  ws.append(h("div", { class: "btns" }, process, kill, s.book.startsWith("PAPER") ? reset : null));

  ws.append(await orderTicket(s));
  ws.append(head("Positions"));
  ws.append(d.positions.length ? table(["Instrument", "Units", "Set aside", "Last close", "Value"],
    d.positions.map((r) => [r.instrument, String(r.units), String(r.reserved), r.price, h("span", { class: "num" }, r.value)])) : empty("No positions."));
  ws.append(head("Orders"));
  ws.append(d.orders.length ? h("div", { class: "trade-list" }, d.orders.map((o) => h("div", { class: "liquid-subcard trade-row" },
    h("div", { class: "row-body" }, h("strong", {}, `#${o.order_id} ${o.side.toUpperCase()} ${o.qty} ${o.instrument_id} · ${o.type}` +
      (o.limit ? ` · limit ${o.limit}` : "") + (o.trigger ? ` · trigger ${o.trigger}` : "") + (o.trail_pct ? ` · trail ${o.trail_pct}%` : "") + ` · ${o.validity}`),
      h("div", { class: "muted" }, `${o.status} · ${o.filled_qty} filled` + (o.reason ? " · " + o.reason : ""))),
    h("div", { class: "btns" },
      o.status === "pending_approval" ? h("button", { class: "glass-btn small", onclick: () => orderAction(s.book, o.order_id, "approve") }, "Approve") : null,
      ["open", "triggered", "partially_filled", "pending_approval"].includes(o.status)
        ? h("button", { class: "glass-btn secondary small", onclick: () => orderAction(s.book, o.order_id, "cancel") }, "Cancel") : null)))) : empty("No orders yet."));
  ws.append(head("Fills", "MODELLED from daily bars - not real executions."));
  ws.append(d.fills.length ? list(d.fills.map((f) => `${f.date} · order ${f.order}: ${f.qty} @ ${f.price} (fees ${f.fees}) · ${f.note}`)) : empty("No fills yet."));
}

async function orderAction(book, id, action) {
  try { toast((await post(`/api/paper/orders/${id}/${action}`, { book_id: book })).message); render(); } catch (e) { toast(e.message); }
}

function newBookCard(meta) {
  const kind = select([["paper", "Empty practice book"], ["clone", "Copy of my real holdings"]], "paper");
  const cash = input({ inputmode: "decimal", value: meta.default_cash });
  const name = input({ placeholder: "Name (optional)", maxlength: "60" });
  const make = h("button", { class: "glass-btn secondary" }, "Create practice book");
  make.addEventListener("click", () => confirmBox("Create a practice book?", [`${kind.selectedOptions[0].textContent} with ₹${cash.value || 0} virtual cash.`,
    "Virtual money only. A copy takes your real holdings once, at your real cost; your real record is never changed."],
    "Create", async () => { const r = await post("/api/paper/books", { kind: kind.value, cash_rupees: cash.value, name: name.value }); state.book = r.book; toast(r.message); render(); }));
  return h("div", { class: "liquid-subcard card form-grid" }, field("Type", kind), field("Virtual cash (₹)", cash), field("Name", name), h("div", { class: "btns" }, make));
}

async function orderTicket(s) {
  const inst = await api("/api/instruments");
  const priced = inst.items.filter((x) => x.has_prices);
  const box = h("div", { class: "liquid-subcard card" });
  box.append(h("h3", {}, "New virtual order"));
  if (!priced.length) { box.append(empty("No instruments with stored prices yet. Add holdings or watched stocks and fetch prices.")); return box; }
  const o = {
    instrument: select(priced.map((x) => [x.id, `${x.symbol || x.id} · ${x.name} · ${x.last_close}`]), priced[0].id),
    side: select([["buy", "Buy"], ["sell", "Sell"]], "buy"),
    type: select([["market", "Market"], ["limit", "Limit"], ["stop", "Stop-loss"], ["stop_limit", "Stop-limit"], ["trailing", "Trailing stop (sell)"]], "market"),
    qty: input({ inputmode: "numeric", placeholder: "Shares" }), limit: input({ inputmode: "decimal", placeholder: "₹" }),
    trigger: input({ inputmode: "decimal", placeholder: "₹" }), trail: input({ inputmode: "decimal", placeholder: "%" }),
    validity: select([["day", "Day"], ["gtc", "Until cancelled"]], "day"),
  };
  let key = newKey();
  const body = () => ({ book_id: s.book, request_key: key, instrument_id: o.instrument.value, side: o.side.value, type: o.type.value, qty: o.qty.value,
    limit_rupees: o.limit.value, trigger_rupees: o.trigger.value, trail_pct: o.trail.value, validity: o.validity.value });
  const check = h("button", { class: "glass-btn" }, "Check order…");
  check.addEventListener("click", async () => {
    try {
      const pv = await post("/api/paper/orders/preview", body());
      if (!pv.ok) { toast(pv.message); return; }
      const label = `${o.side.value.toUpperCase()} ${o.qty.value} ${o.instrument.selectedOptions[0].textContent.split(" · ")[0]} · ${o.type.selectedOptions[0].textContent}`;
      confirmBox("Place this VIRTUAL order?", [label, pv.message], "Place order", async () => {
        const r = await post("/api/paper/orders", body()); key = newKey(); toast(r.message); render();
      });
    } catch (e) { toast(e.message); }
  });
  box.append(h("div", { class: "form-grid" }, field("Stock", o.instrument), field("Side", o.side), field("Type", o.type), field("Quantity", o.qty),
    field("Limit price", o.limit, "limit / stop-limit"), field("Trigger price", o.trigger, "stop-loss / stop-limit"), field("Trail %", o.trail, "trailing stop"),
    field("Valid", o.validity)), h("div", { class: "btns" }, check));
  return box;
}

async function practiceBooks(ws) {
  const d = await api("/api/paper");
  ws.append(head("Practice books (virtual money)", "Virtual money only - no real orders. Fills are modelled from daily bars. Place orders on the Trade page."));
  if (!d.available || !d.books.length) { ws.append(empty("No practice books yet. Run: .\\.venv\\Scripts\\zavix-paper demo")); return; }
  for (const b of d.books) {
    ws.append(summary([["Book", `${b.book} (${b.kind})`], ["Replay date", b.replay_date], ["Value (" + d.prices + ")", b.value],
      ["Free cash", b.cash], ["Set aside", b.reserved], ["Mode", b.mode + (b.kill_switch ? " · KILL SWITCH ON" : "")],
      ["Books balance", b.reconciled ? "yes" : "NO", b.reconciled ? "up" : "down"]]));
    if (b.snapshot) ws.append(h("p", { class: "muted" }, b.snapshot));
    if (b.positions.length) ws.append(table(["Instrument", "Units", "Set aside", "Last close", "Value"],
      b.positions.map((r) => [r.instrument, r.units, r.reserved, r.price, h("span", { class: "num" }, r.value)])));
    if (b.fills.length) ws.append(list(b.fills.map((f) => `${f.date} · ${f.text} · ${f.note}`)));
    if (b.orders.length) ws.append(list(b.orders.map((o) => `#${o.id} ${o.text} → ${o.status} (${o.filled} filled)${o.reason ? " - " + o.reason : ""}`)));
    if (!b.reconciled) ws.append(list(b.problems));
  }
}

async function marketPage(ws) {
  const idx = await api("/api/charts");
  ws.append(head("Market · charts", "Daily bars only, split-adjusted, complete sessions only. Describes the past - not a forecast."));
  if (!idx.items.length) { ws.append(empty("No price history loaded for your holdings or watchlist.")); return; }
  if (!state.chartId) state.chartId = idx.items[0].id;
  ws.append(chips(idx.items.map((x) => x.name), (idx.items.find((x) => x.id === state.chartId) || idx.items[0]).name,
    (name) => { state.chartId = idx.items.find((x) => x.name === name).id; render(); }));
  const c = await api("/api/charts/" + encodeURIComponent(state.chartId));
  ws.append(summary([["Close (" + c.last_date + ")", c.close], ["Range over the last year", c.range], ["RSI (14)", c.rsi],
    ["Volatility (annual)", c.volatility], ["ATR (14)", c.atr], ["Volume vs 20-day", c.volume_ratio]]));
  ws.append(h("div", { class: "liquid-subcard chart-box" }, drawChart(c),
    h("div", { class: "chart-legend" }, h("span", {}, h("span", { class: "sw sma" }), "50-day average"),
      c.gaps.length ? h("span", {}, h("span", { class: "sw gap" }), "explained or flagged gap") : null,
      h("span", {}, c.adjusted ? `Split-adjusted · raw close ${c.raw_close}` : "No corporate actions in view"))));
  ws.append(h("p", { class: "muted" }, `Trend: ${c.trend}. Weekly: ${c.weekly}.`));
  ws.append(h("p", { class: "muted" }, `Support: ${c.support.join(", ") || "none found"} · Resistance: ${c.resistance.join(", ") || "none found"} · Patterns on the last bar: ${c.patterns_today.join(", ") || "none"}`));
  if (c.gaps.length) { ws.append(head("Big moves")); ws.append(claimRows(c.gaps.map((g) => ({ text: g.date + ": " + g.note, mark: g.mark, caveat: g.caveat })))); }
  if (c.flags.length) { ws.append(head("Notes")); ws.append(claimRows(c.flags)); }
  if (c.data_gaps.length) { ws.append(head("Data problems")); ws.append(list(c.data_gaps)); }
}

function drawChart(c) {
  const NS = "http://www.w3.org/2000/svg";
  const W = 760, H = 300, L = 8, R = 62, T = 10, B = 24;
  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  svg.setAttribute("class", "chart-svg");
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", `${c.name} daily candles to ${c.last_date}`);
  const el = (tag, attrs, text) => {
    const e = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
    if (text !== undefined) e.textContent = text;
    svg.append(e);
    return e;
  };
  const bars = c.bars.map((b) => ({ d: b.d, o: +b.o, h: +b.h, l: +b.l, c: +b.c }));
  const lo = Math.min(...bars.map((b) => b.l)), hi = Math.max(...bars.map((b) => b.h));
  const pad = (hi - lo) * 0.05 || 1;
  const y = (v) => T + (H - T - B) * (1 - (v - (lo - pad)) / (hi - lo + 2 * pad));
  const step = (W - L - R) / bars.length;
  const x = (i) => L + step * i + step / 2;
  for (let k = 0; k <= 4; k++) {
    const v = lo - pad + ((hi - lo + 2 * pad) * k) / 4;
    el("line", { x1: L, x2: W - R, y1: y(v), y2: y(v), class: "grid" });
    el("text", { x: W - R + 6, y: y(v) + 3, class: "axis-label" }, "₹" + v.toFixed(2));
  }
  for (let k = 0; k <= 6; k++) {
    const gx = L + ((W - L - R) * k) / 6;
    el("line", { x1: gx, x2: gx, y1: T, y2: H - B, class: "grid vertical-grid" });
  }
  bars.forEach((b, i) => {
    const up = b.c >= b.o;
    const wick = el("line", { x1: x(i), x2: x(i), y1: y(b.h), y2: y(b.l), class: up ? "wick-up" : "wick-down" });
    const top = y(Math.max(b.o, b.c)), height = Math.max(1, Math.abs(y(b.o) - y(b.c)));
    const candle = el("rect", { x: x(i) - step * 0.35, y: top, width: Math.max(1, step * 0.7), height, class: up ? "candle-up" : "candle-down" });
    const delay = Math.min(i * 24, 1500) + "ms";
    wick.style.animationDelay = delay;
    candle.style.animationDelay = delay;
  });
  const pts = c.sma50.map((v, i) => (v === null ? null : `${x(i).toFixed(1)},${y(+v).toFixed(1)}`)).filter(Boolean);
  if (pts.length > 1) el("polyline", { points: pts.join(" "), class: "sma" });
  const tip = el("g", { class: "chart-point-tip", visibility: "hidden", "pointer-events": "none" });
  const tipBg = document.createElementNS(NS, "rect");
  tipBg.setAttribute("width", "148"); tipBg.setAttribute("height", "27"); tipBg.setAttribute("rx", "6"); tipBg.setAttribute("class", "chart-tip-bg");
  const tipText = document.createElementNS(NS, "text");
  tipText.setAttribute("x", "8"); tipText.setAttribute("y", "18"); tipText.setAttribute("class", "chart-tip-text");
  tip.append(tipBg, tipText); svg.append(tip);
  const crosshair = document.createElementNS(NS, "g");
  crosshair.setAttribute("class", "chart-crosshair");
  crosshair.setAttribute("visibility", "hidden");
  const crossV = document.createElementNS(NS, "line");
  const crossH = document.createElementNS(NS, "line");
  crossV.setAttribute("y1", String(T)); crossV.setAttribute("y2", String(H - B));
  crossH.setAttribute("x1", String(L)); crossH.setAttribute("x2", String(W - R));
  crossV.setAttribute("class", "crosshair-line");
  crossH.setAttribute("class", "crosshair-line");
  crosshair.append(crossV, crossH);
  svg.append(crosshair);
  const showCrosshair = event => {
    const point = svg.createSVGPoint();
    point.x = event.clientX; point.y = event.clientY;
    const local = point.matrixTransform(svg.getScreenCTM().inverse());
    if (local.x < L || local.x > W - R || local.y < T || local.y > H - B) return;
    crossV.setAttribute("x1", String(local.x)); crossV.setAttribute("x2", String(local.x));
    crossH.setAttribute("y1", String(local.y)); crossH.setAttribute("y2", String(local.y));
    crosshair.setAttribute("visibility", "visible");
  };
  svg.addEventListener("pointermove", showCrosshair);
  svg.addEventListener("pointerleave", () => crosshair.setAttribute("visibility", "hidden"));
  bars.forEach((bar, i) => {
    const hit = document.createElementNS(NS, "rect");
    hit.setAttribute("x", String(x(i) - step / 2)); hit.setAttribute("y", String(T));
    hit.setAttribute("width", String(Math.max(step, 2))); hit.setAttribute("height", String(H - T - B));
    hit.setAttribute("fill", "transparent"); hit.setAttribute("tabindex", "0");
    hit.setAttribute("aria-label", `${bar.d}, close ₹${bar.c.toFixed(2)}`);
    const show = event => {
      if (event && event.type.startsWith("pointer")) showCrosshair(event);
      tip.setAttribute("transform", `translate(${Math.min(W - 154, Math.max(0, x(i) - 74))} ${Math.max(T, y(bar.c) - 34)})`);
      tipText.textContent = `₹${bar.c.toFixed(2)}`;
      tip.setAttribute("visibility", "visible");
    };
    hit.addEventListener("pointerenter", show); hit.addEventListener("focus", show);
    hit.addEventListener("pointerleave", () => tip.setAttribute("visibility", "hidden"));
    hit.addEventListener("blur", () => tip.setAttribute("visibility", "hidden"));
    hit.addEventListener("click", show); svg.append(hit);
  });
  c.gaps.forEach((g) => {
    const i = bars.findIndex((b) => b.d === g.date);
    if (i >= 0) el("line", { x1: x(i), x2: x(i), y1: T, y2: H - B, class: "gap-line" });
  });
  [0, Math.floor(bars.length / 2), bars.length - 1].forEach((i) =>
    el("text", { x: Math.min(Math.max(x(i) - 26, 0), W - R - 60), y: H - 6, class: "axis-label" }, bars[i].d));
  return svg;
}

/* ---------- Optional on-device AI (runs inside this browser; see docs/AGENT_08_CHAT_PLAN.md) ---------- */
const AI = { frame: null, state: "off", pending: new Map(), seq: 0, note: "", onState: () => {} };
const AI_LANGS = ["en", "hinglish"];  // Hindi and Gujarati keep the written answers until the small model is good enough there
const AI_BANNED = /\b(buy|sell|invest|recommend|should|must|guarantee|guaranteed|will (rise|fall|go|increase|decrease)|going to (rise|fall))\b/i;

function aiNumbers(text) { return new Set((text.match(/\d[\d,]*(?:\.\d+)?/g) || []).map((n) => n.replace(/,/g, "").replace(/\.$/, ""))); }

/* The safety net. The model's wording is shown only if ALL of these hold; otherwise the written answer is shown:
   a real sentence - about the facts (most of its words come from the facts or the question) - no number that is not in the facts -
   no advice or prediction words - it uses at least one number from the TOP fact (so it cannot skip to another line) - and it never
   quotes only one end of a range that a fact states (price band, 52-week range...). */
function aiCheck(text, facts, question = "") {
  if (!text || text.length > 900) return "empty or too long";
  if (/FACTS:|QUESTION:/i.test(text)) return "it repeated the instructions";
  if (text.trim().split(/\s+/).length < 3) return "too short to be an answer";
  if (text.includes("?")) return "it asked a question instead of answering";
  const lines = text.split("\n").map((l) => l.trim()).filter(Boolean);
  if (new Set(lines).size < lines.length) return "it repeated itself";
  if (AI_BANNED.test(text)) return "it used advice or prediction wording";
  const content = (t) => t.toLowerCase().match(/[a-z\u00c0-\u024f]{4,}/g) || [];
  const known = new Set(content(facts.join(" ") + " " + question));
  const words = content(text);
  if (words.length && words.filter((w) => known.has(w)).length / words.length < 0.6) return "it added words that are not in the facts";
  const allowed = aiNumbers(facts.join(" "));
  for (const n of aiNumbers(text)) if (!allowed.has(n)) return `the number ${n} is not in the sources`;
  const mine = aiNumbers(text), top = [...aiNumbers(facts[0] || "")];
  if (top.length && !top.some((n) => mine.has(n))) return "it did not restate the top fact";
  for (const f of facts) {
    for (const m of f.replace(/[₹,]/g, "").matchAll(/(\d+(?:\.\d+)?)\s*(?:-|to)\s*₹?(\d+(?:\.\d+)?)/g)) {
      if (mine.has(m[1]) !== mine.has(m[2]) && !/\d{4}-\d{2}/.test(m[0])) return "it quoted only one end of a range";
    }
  }
  return "";
}

function aiStart() {
  if (AI.state === "loading" || AI.state === "ready") return;
  AI.state = "loading"; AI.note = "Starting…"; AI.onState();
  if (!AI.frame) {
    AI.frame = h("iframe", { src: "/ai.html", title: "On-device AI (isolated)", hidden: "hidden" });
    window.addEventListener("message", (e) => {
      if (e.origin !== location.origin || !AI.frame || e.source !== AI.frame.contentWindow) return;
      const m = e.data || {};
      if (m.type === "hello") AI.frame.contentWindow.postMessage({ type: "load" }, location.origin);
      else if (m.type === "progress") { if (m.status === "retry") { AI.note = "The connection dropped - " + m.file; AI.onState(); } else if (m.total) { AI.note = `Downloading the model: ${Math.round((m.loaded / m.total) * 100)}% of ${m.file.split("/").pop()}`; AI.onState(); } }
      else if (m.type === "ready") { AI.state = "ready"; AI.note = "On-device AI ready"; AI.onState(); }
      else if (m.type === "result" && AI.pending.has(m.id)) { AI.pending.get(m.id).resolve(m); AI.pending.delete(m.id); }
      else if (m.type === "error") {
        if (m.id && AI.pending.has(m.id)) { AI.pending.get(m.id).reject(new Error(m.message)); AI.pending.delete(m.id); }
        else { AI.state = "error"; AI.note = m.message; AI.onState(); }
      }
    });
    document.body.append(AI.frame);
  } else AI.frame.contentWindow.postMessage({ type: "load" }, location.origin);
}

function aiGenerate(question, facts, language) {
  return new Promise((resolve, reject) => {
    const id = ++AI.seq;
    AI.pending.set(id, { resolve, reject });
    AI.frame.contentWindow.postMessage({ type: "generate", id, question, facts, language }, location.origin);
    setTimeout(() => { if (AI.pending.has(id)) { AI.pending.delete(id); reject(new Error("the on-device AI took too long")); } }, 90000);
  });
}

async function assistantPage(ws) {
  const synthetic = state.hasMarket;
  ws.append(head("Assistant", synthetic
    ? "Ask about any stock, fund, ETF, IPO, news or date in the synthetic market - in English, Hindi, Hinglish or Gujarati. Every answer lists its sources. It cannot place orders."
    : "Answers from the reviewed briefing in English, Hindi, Hinglish or Gujarati. It cannot place orders."));
  const lang = h("select", { class: "form-control", "aria-label": "Language" },
    [["auto", "Language: automatic"], ["en", "English"], ["hi", "हिन्दी"], ["hinglish", "Hinglish"], ["gu", "ગુજરાતી"]].map(([v, t]) => h("option", { value: v }, t)));
  const input = h("input", { class: "form-control", placeholder: synthetic ? "e.g. Tell me about TCS · best mutual fund · when are Reliance results?" : "e.g. How may the news affect my holdings? (add 'detailed')", maxlength: "300", "aria-label": "Your question" });
  const out = h("div", {});
  const aiLabel = h("span", { class: "muted small" }, "");
  const aiBtn = h("button", { class: "glass-btn secondary small" }, "Turn on on-device AI");
  // The runtime files are not stored in git: they are installed once with scripts/fetch_ai_runtime.py.
  const aiInstalled = synthetic && await fetch("/transformers.min.js", { method: "HEAD" }).then((r) => r.ok, () => false);
  const aiSync = () => {
    if (!aiInstalled) { aiBtn.disabled = true; aiLabel.textContent = "On-device AI is not installed (optional). Install it once: python scripts\\fetch_ai_runtime.py"; return; }
    aiBtn.textContent = AI.state === "ready" ? "On-device AI: on" : AI.state === "loading" ? "Loading…" : "Turn on on-device AI";
    aiBtn.disabled = AI.state === "loading" || AI.state === "ready";
    aiLabel.textContent = AI.state === "off" ? "Optional · downloads about 0.3 GB once · needs WebGPU · nothing is sent to an AI service" : AI.note;
  };
  AI.onState = aiSync;
  aiBtn.addEventListener("click", () => confirmBox("Turn on the on-device AI?", [
    "A small open model (SmolLM2-360M, Apache-2.0) is downloaded once, about 0.3 GB, from Hugging Face and kept by this browser.",
    "It runs on this computer: your questions are never sent to an AI service.",
    "It only rewords facts the search found. Any answer with a number that is not in the sources is replaced by the written answer.",
    "It is used for English and Hinglish questions. If this browser cannot run it, the written answers keep working."], "Download and turn on",
    async () => { aiStart(); }));
  const ask = async (q) => {
    if (!q.trim()) return;
    input.value = q;
    out.replaceChildren(empty("Searching the reviewed synthetic data…"));
    try {
      if (!synthetic) { const r = await api("/api/ask?q=" + encodeURIComponent(q) + "&lang=" + encodeURIComponent(lang.value)); out.replaceChildren(renderAnswer(r.answer)); return; }
      const r = await post("/api/chat", { q, lang: lang.value });
      const box = [renderAnswer(r.answer)];
      if (AI.state === "ready" && r.mode === "rag" && AI_LANGS.includes(r.language) && r.facts && r.facts.length) {
        out.replaceChildren(empty("Thinking on your device…"));
        let note = "";
        try {
          const g = await aiGenerate(q, r.facts, r.language);
          const why = aiCheck(g.text, r.facts, q);
          if (!why) {
            const lines = g.text.split("\n").filter(Boolean);
            box.unshift(h("div", { class: "liquid-subcard answer" }, h("span", { class: "status-badge status-open" }, `On-device AI wording (small model - may be imperfect) · checked against the sources · ${g.ms} ms`),
              ...lines.map((x) => h("p", {}, x))));
            box.splice(1, 0, h("p", { class: "muted small" }, "Written answer (rule-based) below, from the same sources:"));
          } else note = `The on-device AI's wording was discarded (${why}); the written answer is shown instead.`;
        } catch (err) { note = "On-device AI unavailable (" + err.message + "); the written answer is shown instead."; }
        if (note) box.push(h("p", { class: "caveat" }, note));
      }
      const how = { rag: "Found by searching the synthetic data", briefing: "From the reviewed briefing", refused: "Order request refused", none: "Nothing found" }[r.mode] || r.mode;
      box.push(h("p", { class: "muted small" }, `${how} · numbers checked against the sources: ${r.grounded ? "yes" : "NO"}`));
      if (r.sources.length) box.push(h("div", { class: "liquid-subcard" }, h("strong", {}, "Sources used"),
        list(r.sources.map((x) => `${x.title} · ${x.kind} · ${x.citation} · reviewer: ${x.verdict} · match ${x.score}`))));
      out.replaceChildren(...box);
    } catch (e) { out.replaceChildren(empty("Could not answer: " + e.message)); }
  };
  input.addEventListener("keydown", (e) => { if (e.key === "Enter") ask(input.value); });
  ws.append(h("div", { class: "ask-row" }, lang, input, h("button", { class: "glass-btn", onclick: () => ask(input.value) }, "Ask")));
  if (synthetic) { ws.append(h("div", { class: "btns" }, aiBtn, aiLabel)); aiSync(); }
  ws.append(chips(synthetic
    ? ["Tell me about TCS", "Best mutual fund by 1-year return", "Top gainers today", "Anjali Labtech IPO price band", "आज का सारांश बताइए", "टीसीएस के बारे में बताइए", "આઈપીઓ વિશે કહો", "Meri holdings par kya asar hai?", "Buy 10 shares"]
    : ["Give me the morning summary", "आज का सारांश बताइए", "Meri holdings par kya asar hai?", "આઈપીઓ વિશે કહો", "Buy 10 shares"], null, ask));
  ws.append(out);
}

function renderAnswer(text) {
  // The assistant replies in simple Markdown. Shown as text only: headings, bullets and notes.
  const box = h("div", { class: "liquid-subcard answer" });
  let ul = null;
  for (const raw of text.split("\n")) {
    const line = raw.trimEnd();
    if (!line) { ul = null; continue; }
    if (line.startsWith("## ")) { ul = null; box.append(h("h4", {}, line.slice(3))); continue; }
    if (/^\s*- /.test(line)) {
      if (!ul) { ul = h("ul", {}); box.append(ul); }
      const t = line.replace(/^\s*- /, "");
      ul.append(h("li", { class: t.includes("⚠") ? "warn" : "" }, t));
      continue;
    }
    ul = null;
    box.append(h("span", { class: "muted" }, line.replace(/^[>_]\s?|_$/g, "")));
  }
  return box;
}

/* ---------- routing, search, controls ---------- */
const PAGES = { dashboard, market: marketPage, portfolio: async (ws) => { await portfolioPage(ws); await holdingsForms(ws); },
  trade: tradePage, assistant: assistantPage };

const pageTitles = { dashboard: "Market overview", market: "Market", portfolio: "Portfolio", trade: "Practice trading",
  assistant: "Assistant", watchlist: "Watchlist", lab: "Data Lab" };
let renderId = 0;
function notifyView() {
  const detail = state.page === "dashboard" ? state.tab : state.page;
  document.dispatchEvent(new CustomEvent("market-view", { detail }));
}

async function render(focusChart = false) {
  const id = ++renderId;
  const home = state.page === "dashboard";
  document.body.classList.toggle("compact", !home);
  $("pageTitle").textContent = pageTitles[state.page];
  $("explore").firstElementChild.textContent = home ? "Explore market" : "Open workspace";
  document.querySelectorAll(".nav-link").forEach((b) => {
    const active = b.dataset.page === state.page;
    b.classList.toggle("active", active);
    if (active) b.setAttribute("aria-current", "page");
    else b.removeAttribute("aria-current");
  });
  const ws = $("workspace");
  if (ws.dataset.page !== state.page) {
    ws.dataset.page = state.page;
    ws.replaceChildren(empty("Loading " + pageTitles[state.page] + "…"));
    notifyView();
  }
  const fresh = h("div", {});
  if (state.testData) fresh.append(h("div", { class: "banner" }, "SYNTHETIC DATA: every price, figure, chart, fund NAV and IPO term is generated. Real company and fund names are used only as labels - this is not their real data. Not advice."));
  try { await PAGES[state.page](fresh); } catch (e) { fresh.append(empty("Could not load this page: " + e.message)); }
  if (id !== renderId) return;
  ws.replaceChildren(fresh);
  if (state.page === "dashboard" && dashboardOpenOrigin?.tab === state.tab) {
    const origin = dashboardOpenOrigin.rect;
    dashboardOpenOrigin = null;
    animateDashboardPanel(fresh.querySelector(".dashboard-panel"), origin);
  }
  notifyView();
  if (focusChart === true) {
    const title = fresh.querySelector(".stock-detail");
    title?.focus({ preventScroll: true });
    title?.scrollIntoView({ block: "start" });
  }
}

function go(page, extra) {
  Object.assign(state, { page }, extra || {});
  render(page === "market" && !!extra?.symbol);
  window.scrollTo(0, 0);
}

async function setupSearch() {
  const box = $("globalSearch"), results = $("searchResults");
  const idx = (await api("/api/search")).items;
  if (state.hasMarket) try {  // synthetic market: also stocks, funds, ETFs and news headlines
    const [m, f, e, b] = await Promise.all([api("/api/market"), api("/api/funds"), api("/api/etfs"), api("/api/briefing")]);
    idx.push(...m.stocks.map((x) => ({ name: `${x.symbol} · ${x.name}`, kind: "stock", page: "stock", id: x.symbol })),
      ...f.funds.map((x) => ({ name: x.name, kind: "fund", page: "funds" })),
      ...e.etfs.map((x) => ({ name: `${x.symbol} · ${x.name}`, kind: "ETF", page: "etfs" })),
      ...(b.news || []).map((x) => ({ name: x.headline, kind: "news", page: "news" })));
  } catch { /* Keep the reviewed search results if a supplementary feed is unavailable. */ }
  const close = () => { results.hidden = true; };
  box.addEventListener("input", () => {
    const q = box.value.trim().toLowerCase();
    if (!q) return close();
    const hits = idx.filter((x) => x.name.toLowerCase().includes(q)).slice(0, 8);
    results.replaceChildren(...(hits.length ? hits.map((x) => h("button", { onclick: () => {
      close(); box.value = "";
      if (x.page === "charts") go("market", { chartId: x.id });
      else if (x.page === "stock") go("market", { symbol: x.id });
      else if (x.page === "funds" || x.page === "etfs") go("dashboard", { tab: x.page });
      else if (x.page === "news") go("dashboard", { tab: "changes" });
      else if (x.page === "ipos") go("dashboard", { tab: "ipo" });
      else go("portfolio");
    } }, x.name, h("small", {}, x.kind))) : [h("div", { class: "empty" }, "No match in this briefing")]));
    results.hidden = false;
  });
  box.addEventListener("keydown", (e) => { if (e.key === "Escape") close(); });
  document.addEventListener("click", (e) => { if (!$("searchPill").contains(e.target)) close(); });
}

function openModal(title, body) {
  $("modalTitle").textContent = title;
  $("modalBody").replaceChildren(body);
  $("modal").classList.add("open");
}

async function showSources() {
  const o = await api("/api/overview");
  openModal("Data sources", h("div", {}, o.sources.map((s) => h("div", { class: "liquid-subcard trade-row" },
    h("div", { class: "row-body" }, h("strong", {}, s.name), h("div", { class: "muted" }, `Last success: ${s.last_success} · live retrieval ${s.live ? "on" : "off"}`),
      s.problems.length ? h("div", { class: "caveat" }, s.problems.join("; ")) : null)))));
}

async function init() {
  // The local demo receives only a display label. Its API uses its own local session.
  if (location.origin === "http://127.0.0.1:8765" && location.hash.startsWith("#greetingName=")) {
    state.account = new URLSearchParams(location.hash.slice(1)).get("greetingName")?.slice(0, 128);
    history.replaceState(null, "", location.pathname + location.search);
  }
  try {
    if (window.zavixCloud) {
      state.account = await window.zavixCloud.start();
      if (!state.account) return;
    }
    const sess = await api("/api/session");
    state.token = sess.token;
    state.canWrite = !!sess.can_write;
    state.cache = sess.initial || {};
  } catch (error) {
    $("workspace").replaceChildren(head("Workspace unavailable", error.message),
      h("button", { class: "glass-btn", onclick: () => location.reload() }, "Try again"),
      window.zavixCloud ? h("a", { class: "glass-btn secondary", href: "/#/" }, "Overview") : "");
    toast(error.message);
    return;
  }
  $("explore").addEventListener("click", () => {
    if (state.page === "dashboard") return go("market");
    $("mainGrid").focus({ preventScroll: true });
    $("mainGrid").scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth" });
  });
  document.querySelectorAll("[data-page]").forEach((b) => b.addEventListener("click", () => go(b.dataset.page)));
  $("brandHome").addEventListener("click", (e) => { e.preventDefault(); go("dashboard", { tab: "changes" }); });
  $("tickerPause").addEventListener("click", () => {
    const paused = $("tickerTrack").classList.toggle("paused");
    $("tickerPause").textContent = paused ? "▶" : "Ⅱ";
  });
  $("privacyToggle").addEventListener("click", () => {
    const on = document.body.classList.toggle("privacy");
    $("privacyLabel").textContent = on ? "Show" : "Hide";
  });
  const zone = { timeZone: "Asia/Kolkata" };
  const timeFormat = new Intl.DateTimeFormat("en-GB", {
    ...zone, hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23"
  });
  const dateFormat = new Intl.DateTimeFormat("en-GB", {
    ...zone, weekday: "short", day: "2-digit", month: "short", year: "numeric"
  });
  function updateClock() {
    const now = new Date();
    const time = timeFormat.format(now);
    $("istTime").textContent = time;
    $("asOf").textContent = time + " IST";
    const hour = Number(time.slice(0, 2));
    const period = hour < 12 ? "Good Morning" : hour < 17 ? "Good Afternoon" : "Good Evening";
    const name = state.account || state.greetingName;
    const greeting = name ? period + ", " + name : period;
    if ($("greeting").textContent !== greeting) $("greeting").textContent = greeting;
    $("istDate").textContent = dateFormat.format(now);
  }
  updateClock();
  window.setInterval(updateClock, 1000);
  $("dataBtn").addEventListener("click", showSources);
  $("modalClose").addEventListener("click", () => $("modal").classList.remove("open"));
  $("modal").addEventListener("click", (e) => { if (e.target === $("modal")) $("modal").classList.remove("open"); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") $("modal").classList.remove("open"); });
  loadShell().then(render).then(setupSearch).catch((e) => toast("Could not load workspace: " + e.message));
}

document.addEventListener("DOMContentLoaded", init);
