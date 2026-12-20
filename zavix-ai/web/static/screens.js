/* Prototype screens on the SYNTHETIC 50-stock market (approved 19 Dec 2026). Uses app.js helpers (h, api, post, ...).
   Every value is inserted as text; colours are set through the style object (allowed by the page's security policy). */
"use strict";

const SYN = () => h("span", { class: "status-badge status-upcoming" }, "SYNTHETIC");
const pctCls = (x) => (x > 0 ? "up" : x < 0 ? "down" : "neutral");
const signed = (x, s = "%") => (x > 0 ? "+" : "") + x + s;
const inr = (x) => "₹" + Number(x).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

function spark(values) {
  const NS = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("viewBox", "0 0 60 20"); svg.setAttribute("class", "spark"); svg.setAttribute("aria-hidden", "true");
  const pl = document.createElementNS(NS, "polyline");
  pl.setAttribute("fill", "none"); pl.setAttribute("stroke-width", "1.5");
  svg.append(pl);
  updateSpark(svg, values);
  return svg;
}

function updateSpark(svg, values) {
  const pl = svg.firstElementChild;
  if (!pl || !values.length) return;
  const lo = Math.min(...values), hi = Math.max(...values), span = hi - lo || 1;
  const pts = values.map((v, i) => `${(i / Math.max(values.length - 1, 1)) * 60},${18 - ((v - lo) / span) * 16}`).join(" ");
  pl.setAttribute("points", pts);
  pl.setAttribute("stroke", values[values.length - 1] >= values[0] ? "#34d399" : "#f87171");
}

function updateReplaySpark(cell, price, step, steps) {
  const NS = "http://www.w3.org/2000/svg";
  if (step === 0 || !cell.session) cell.session = [];
  cell.session.push(price);
  const history = cell.history.slice(0, -1);
  const values = [...history, ...cell.session];
  if (!values.length) return;
  const lo = Math.min(...values), span = Math.max(...values) - lo || 1;
  const y = value => 32 - (value - lo) / span * 28;
  const split = 72;
  const oldPoints = history.map((v, i) => [i * split / Math.max(history.length - 1, 1), y(v)]);
  const livePoints = cell.session.map((v, i) => [split + i * 46 / Math.max(steps - 1, 1), y(v)]);
  const points = list => list.map(p => p.join(",")).join(" ");
  const svg = cell.trend;
  svg.classList.add("spark-replaying");
  svg.setAttribute("viewBox", "0 0 120 36");
  const historical = svg.firstElementChild;
  historical.setAttribute("points", points(oldPoints));
  historical.setAttribute("stroke", "#8295a9");
  if (!cell.liveLine) {
    cell.liveLine = document.createElementNS(NS, "polyline");
    cell.liveLine.setAttribute("fill", "none");
    cell.liveLine.setAttribute("stroke-width", "2.5");
    cell.marker = document.createElementNS(NS, "circle");
    cell.marker.setAttribute("r", "3");
    cell.marker.setAttribute("stroke", "#fff");
    cell.marker.setAttribute("stroke-width", "1");
    svg.append(cell.liveLine, cell.marker);
  }
  const color = price >= cell.session[0] ? "#34d399" : "#f87171";
  const joined = oldPoints.length ? [oldPoints.at(-1), ...livePoints] : livePoints;
  cell.liveLine.setAttribute("points", points(joined));
  cell.liveLine.setAttribute("stroke", color);
  const [x, yy] = livePoints.at(-1);
  cell.marker.setAttribute("cx", x);
  cell.marker.setAttribute("cy", yy);
  cell.marker.setAttribute("fill", color);
}

async function practiceBook() {
  const meta = await api("/api/books");
  const books = meta.books.filter((x) => x.kind !== "manual" && x.replay_date);
  const b = books.find((x) => x.book === state.book) || books[0];
  return b ? b.book : null;
}

/* ---------- trade from any stock row (virtual order, checked then confirmed) ---------- */
function tradeSlider(stock) {
  const thumb = h("span", { class: "trade-thumb", "aria-hidden": "true" }, "→");
  const slider = h("button", { type: "button", class: "trade-slider",
    "aria-label": "Take action on " + stock.symbol,
    title: "Slide right, or press Enter or Space to open the order form" },
    h("span", { class: "trade-label" }, "Slide to Take Action →"), thumb);
  let pointer = null, start = 0, travel = 0;
  function reset() {
    pointer = null;
    slider.classList.remove("dragging");
    slider.style.removeProperty("--slide-x");
  }
  slider.addEventListener("pointerdown", event => {
    if (pointer !== null || event.button !== 0 || event.target !== thumb) return;
    travel = slider.clientWidth - thumb.offsetWidth - 8;
    if (travel <= 0) return;
    start = event.clientX;
    pointer = event.pointerId;
    slider.setPointerCapture(pointer);
    slider.classList.add("dragging");
  });
  slider.addEventListener("pointermove", event => {
    if (event.pointerId !== pointer) return;
    slider.style.setProperty("--slide-x", Math.max(0, Math.min(travel, event.clientX - start)) + "px");
  });
  slider.addEventListener("pointerup", event => {
    if (event.pointerId !== pointer) return;
    const complete = event.clientX - start >= travel * 0.95;
    reset();
    if (complete) tradeModal(stock);
  });
  slider.addEventListener("lostpointercapture", reset);
  slider.addEventListener("pointercancel", reset);
  slider.addEventListener("click", event => {
    if (event.detail === 0) tradeModal(stock);
  });
  return slider;
}

async function tradeModal(stock) {
  const book = await practiceBook();
  if (!book) { toast("Create a practice book on the Trade page first"); return; }
  const side = select([["buy", "Buy"], ["sell", "Sell"]], "buy");
  const type = select([["market", "Market"], ["limit", "Limit"], ["stop", "Stop-loss"]], "market");
  const qty = input({ inputmode: "numeric", value: "10" });
  const price = input({ inputmode: "decimal", placeholder: "limit / trigger ₹" });
  const out = h("div", { class: "muted small" }, `Last synthetic close ${inr(stock.price.ltp)} · fills on the next processed trading day.`);
  const key = newKey();
  const cost = h("div", { class: "muted small" });
  const preview = async () => {
    const px = type.value === "market" || !price.value ? stock.price.ltp : price.value;
    try {
      const c = await api(`/api/charges?side=${side.value}&qty=${encodeURIComponent(qty.value)}&price=${encodeURIComponent(px)}`);
      cost.textContent = `Value ${c.value} · charges ${c.charges.total} (STT ${c.charges.stt}, stamp ${c.charges.stamp}, GST ${c.charges.gst}) · ${c.net_label} ${c.net} - illustrative`;
    } catch (e) { cost.textContent = e.message; }
  };
  [side, type, qty, price].forEach((x) => x.addEventListener("change", preview));
  qty.addEventListener("input", preview);
  preview();
  const body = () => ({ book_id: book, request_key: key, instrument_id: stock.instrument_id, side: side.value, type: type.value,
    qty: qty.value, limit_rupees: type.value === "limit" ? price.value : "", trigger_rupees: type.value === "stop" ? price.value : "", validity: "gtc" });
  const go = h("button", { class: "glass-btn" }, "Check order…");
  const checkOrder = async () => {
    go.disabled = true;
    try {
      const order = body();
      const pv = await post("/api/paper/orders/preview", order);
      if (!pv.ok) { out.textContent = pv.message; return; }
      out.textContent = pv.message;
      go.textContent = "Place virtual order";
      go.onclick = async () => {
        go.disabled = true;
        try { toast((await post("/api/paper/orders", order)).message); $("modal").classList.remove("open"); render(); }
        catch (e) { toast(e.message); go.disabled = false; }
      };
    } catch (e) { toast(e.message); }
    finally { go.disabled = false; }
  };
  go.onclick = checkOrder;
  [side, type, qty, price].forEach(field => field.addEventListener("input", () => {
    if (go.textContent === "Place virtual order") {
      go.textContent = "Check order…";
      out.textContent = "Check the updated order before placing it.";
      go.onclick = checkOrder;
    }
  }));
  openModal(`${stock.symbol} · ${stock.name}`, h("div", {}, SYN(), h("div", { class: "form-grid" }, field("Side", side), field("Type", type),
    field("Quantity", qty), field("Price (limit / stop)", price)), cost, out, h("div", { class: "btns" }, go)));
}

/* ---------- Dashboard: Stocks & Markets ---------- */
async function stocksTab(ws) {
  const m = await api("/api/market");
  const f = state.stockFilter || "All Stocks";
  ws.append(chips(["All Stocks", "Top Gainers", "Top Losers"], f, (x) => { state.stockFilter = x; render(); }));
  const replayBox = h("div", { class: "liquid-subcard replay" });
  ws.append(replayBox);
  let rows = [...m.stocks];
  if (f === "Top Gainers") rows = rows.filter((s) => s.price.changePct > 0).sort((a, b) => b.price.changePct - a.price.changePct).slice(0, 10);
  if (f === "Top Losers") rows = rows.filter((s) => s.price.changePct < 0).sort((a, b) => a.price.changePct - b.price.changePct).slice(0, 10);
  const cells = {};
  const tbl = table(["Company", "Trend (1M)", "Last", "Day", "Sector", "Agent 06", "Action"], rows.map((s) => {
    const last = h("span", { class: "num" }, inr(s.price.ltp)), day = h("span", { class: pctCls(s.price.changePct) }, signed(s.price.changePct));
    const trend = spark(s.spark);
    cells[s.symbol] = { last, day, trend, history: s.spark };
    return [
    h("div", {}, h("div", { class: "stock-symbol" }, s.symbol), h("div", { class: "stock-name" }, s.name)),
    trend, last, day,
    s.sector, h("span", { class: "muted" }, `${s.trend}${s.rsi ? " · RSI " + s.rsi : ""}`),
    h("div", { class: "btns" }, tradeSlider(s),
      h("button", { class: "glass-btn secondary small", onclick: () => go("market", { symbol: s.symbol }) }, "Chart"))]; }));
  tbl.classList.add("listed-stocks");
  ws.append(tbl);
  const b = m.metadata.benchmark;
  ws.append(head("Stocks & Markets", m.metadata.label));
  ws.append(summary([[b.name, b.value.toLocaleString("en-IN")], ["Day", signed(b.changePct), pctCls(b.changePct)],
    ["52-week high", b.high52Week.toLocaleString("en-IN")], ["52-week low", b.low52Week.toLocaleString("en-IN")], ["As of", m.metadata.asOfDate]]));
  const ix = await api("/api/indices");
  const idxCells = {};
  ws.append(h("div", { class: "idx-strip" }, ix.indices.map((i) => {
    const val = h("strong", { class: "num" }, i.value.toLocaleString("en-IN"));
    const chg = h("small", { class: pctCls(i.changePct ?? 0) }, i.changePct != null ? signed(i.changePct) : i.unit);
    idxCells[i.symbol] = { val, chg };
    return h("div", { class: "liquid-subcard idx-card" }, h("div", { class: "muted small" }, i.name), val, chg, i.sparkline ? spark(i.sparkline) : null);
  })));
  const br = ix.breadth, fl = ix.flows;
  const globe = h("canvas", { id: "breadthScene", "aria-hidden": "true" });
  globe.changes = m.stocks.map(s => s.price.changePct);
  ws.append(h("div", { class: "card-grid" },
    card(h("h3", {}, "Market breadth"), h("p", {}, h("span", { class: "up" }, `${br.advances} advancing`), " · ", h("span", { class: "down" }, `${br.declines} declining`),
      ` · ratio ${br.advanceDeclineRatio ?? "-"}`), globe, h("p", { class: "muted small" }, "Each light represents one of the " + m.stocks.length + " synthetic stocks.")),
    card(h("h3", {}, "Institutional flows (generated)"), h("p", {}, `Foreign ₹${fl.latest.fiiNetCr} cr · Domestic ₹${fl.latest.diiNetCr} cr on ${fl.latest.date}`),
      h("p", { class: "muted small" }, `${fl.streakNote}. Month so far: foreign ₹${fl.monthToDate.fiiNetCr} cr, domestic ₹${fl.monthToDate.diiNetCr} cr.`),
      table(["Date", "Foreign (₹ cr)", "Domestic (₹ cr)"], fl.dailyTrend.map((d) => [d.date, h("span", { class: pctCls(d.fiiNetCr) }, String(d.fiiNetCr)),
        h("span", { class: pctCls(d.diiNetCr) }, String(d.diiNetCr))])))));
  ws.append(h("p", { class: "muted small" }, ix.metadata.note));
  replayControls(replayBox, tbl, cells, idxCells);
  ws.append(head("Sector heatmap", "Market-cap weighted day change of each sector (synthetic)."));
  const grid = h("div", { class: "heat" }, m.heatmap.map((x) => {
    const tile = h("button", { class: "liquid-subcard", onclick: () => { state.screen = { sector: x.sector }; go("market"); } },
      h("strong", {}, x.sector), h("small", {}, `${signed(x.changePct)} · ${x.count} stocks`));
    const a = Math.min(0.55, Math.abs(x.changePct) / 3 + 0.08);
    tile.style.background = x.changePct >= 0 ? `rgba(52,211,153,${a})` : `rgba(248,113,113,${a})`;
    return tile;
  }));
  ws.append(grid);
}

/* ---------- Replay of the generated session (deterministic, never "live") ---------- */
let replayTimer = null;
function replayControls(box, anchor, cells, idxCells) {
  clearInterval(replayTimer); replayTimer = null;
  const label = h("span", { class: "muted small" }, "Replay the generated 15-minute session of the last synthetic day. Not live - not real prices.");
  const btn = h("button", { class: "glass-btn small" }, "▶ Replay session");
  const seen = new Set();
  let step = 0;
  const tick = async () => {
    if (!document.contains(anchor)) { clearInterval(replayTimer); replayTimer = null; return; }
    try {
      const r = await api("/api/replay?step=" + step);
      label.textContent = `${r.label} · ${r.time} (${r.step + 1}/${r.steps})`;
      for (const [sym, q] of Object.entries(r.stocks)) {
        const c = cells[sym];
        if (!c) continue;
        const was = c.last.textContent;
        c.last.textContent = inr(q.ltp); c.day.textContent = signed(q.changePct); c.day.className = pctCls(q.changePct);
        // The right-hand portion shows the session as it unfolds beside the monthly history.
        updateReplaySpark(c, q.ltp, r.step, r.steps);
        if (was !== c.last.textContent) { c.last.classList.remove("flash"); void c.last.offsetWidth; c.last.classList.add("flash"); }
      }
      for (const i of r.indices) {
        const c = idxCells[i.symbol];
        if (c) { c.val.textContent = i.value.toLocaleString("en-IN"); c.chg.textContent = signed(i.changePct); c.chg.className = pctCls(i.changePct); }
      }
      for (const a of r.alerts_hit) if (!seen.has(a.alert_id)) { seen.add(a.alert_id); toast(`Replay: ${a.symbol} ${a.condition} reached at ${inr(a.replay_price)}`); }
      step = (r.step + 1) % r.steps;
    } catch (e) { label.textContent = e.message; clearInterval(replayTimer); replayTimer = null; btn.textContent = "▶ Replay session"; }
  };
  btn.addEventListener("click", () => {
    if (replayTimer) { clearInterval(replayTimer); replayTimer = null; btn.textContent = "▶ Resume replay"; return; }
    btn.textContent = "⏸ Pause"; tick(); replayTimer = setInterval(tick, 2500);
  });
  box.replaceChildren(h("div", { class: "btns" }, btn, h("span", { class: "status-badge status-upcoming" }, "SYNTHETIC REPLAY")), label);
}

/* ---------- Dashboard: ETFs ---------- */
async function etfsTab(ws) {
  const d = await api("/api/etfs");
  ws.append(head("ETFs", d.metadata.note));
  ws.append(table(["ETF", "Trend (1M)", "Last", "Day", "1Y", "Tracks", "Tracking error", "Expense", "Agent 06", ""], d.etfs.map((e) => [
    h("div", {}, h("div", { class: "stock-symbol" }, e.symbol), h("div", { class: "stock-name" }, `${e.name} · ${e.category}`)),
    spark(e.sparkline1M), inr(e.ltp), h("span", { class: pctCls(e.changePct) }, signed(e.changePct)), h("span", { class: pctCls(e.return1YPct) }, signed(e.return1YPct)),
    e.tracks, e.trackingErrorPct != null ? e.trackingErrorPct + "%" : "-", e.expenseRatioPct + "%", h("span", { class: "muted" }, `${e.trend}${e.rsi ? " · RSI " + e.rsi : ""}`),
    tradeSlider({ symbol: e.symbol, name: e.name, instrument_id: e.instrument_id, price: { ltp: e.ltp } })])));
  ws.append(h("p", { class: "muted small" }, d.label));
}

/* ---------- Dashboard: corporate calendar ---------- */
async function calendarTab(ws) {
  const d = await api("/api/calendar");
  ws.append(head("Corporate calendar", d.metadata.note));
  const f = state.calFilter || "Mine";
  ws.append(chips(["Mine", "All", "Results", "Dividends"], f, (x) => { state.calFilter = x; render(); }));
  const rows = d.events.filter(e => f === "All" || (f === "Mine" && e.mine) || (f === "Results" && e.type === "Results") || (f === "Dividends" && e.type === "Dividend"));
  const today = new Intl.DateTimeFormat("sv-SE", { timeZone: "Asia/Kolkata" }).format(new Date());
  const parse = s => new Date(s + "T00:00:00Z");
  const iso = date => date.toISOString().slice(0, 10);
  const addDays = (date, n) => { const x = new Date(date); x.setUTCDate(x.getUTCDate() + n); return x; };
  const monthStart = date => new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth(), 1));
  const weekStart = date => addDays(date, -((date.getUTCDay() + 6) % 7));
  const fmt = (date, opts) => date.toLocaleDateString("en-GB", { timeZone: "UTC", ...opts });
  if (!state.calDate) state.calDate = today;
  if (!state.calView) state.calView = "Month";
  const panel = h("div", { class: "corporate-cal" });
  ws.append(panel);
  function eventButton(e) {
    return h("button", { type: "button", class: "cal-event " + (e.type === "Dividend" ? "dividend" : "results"),
      title: e.companyName + " · " + e.title,
      onclick: () => openModal(e.symbol + " · " + e.type, h("div", {}, h("p", {}, e.companyName),
        h("p", {}, e.eventDate + " · " + e.title), h("p", { class: "muted" }, e.details))) }, e.symbol);
  }
  function move(n) {
    const date = parse(state.calDate);
    if (state.calView === "Month" || state.calView === "List") {
      state.calDate = iso(new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth() + n, 1)));
    } else state.calDate = iso(addDays(date, n * (state.calView === "Week" ? 7 : 1)));
    draw();
  }
  function draw() {
    const date = parse(state.calDate), view = state.calView;
    const control = (label, action, active = false, title = label) => h("button", {
      type: "button", class: "cal-control" + (active ? " active" : ""), title, "aria-label": title,
      onclick: action }, label);
    const heading = view === "Day" ? fmt(date, { day: "numeric", month: "long", year: "numeric" })
      : fmt(date, { month: "long", year: "numeric" });
    const toolbar = h("div", { class: "cal-toolbar" },
      h("div", { class: "cal-controls" }, control("‹", () => move(-1), false, "Previous"),
        control("›", () => move(1), false, "Next"), control("Today", () => { state.calDate = today; draw(); })),
      h("strong", { class: "cal-heading" }, heading),
      h("div", { class: "cal-controls" }, ["Month", "Week", "Day", "List"].map(v =>
        control(v, () => { state.calView = v; draw(); }, view === v))));
    let body;
    if (view === "List") {
      const prefix = state.calDate.slice(0, 7);
      const events = rows.filter(e => e.eventDate.startsWith(prefix)).sort((a, b) => a.eventDate.localeCompare(b.eventDate));
      body = h("div", { class: "cal-list" }, events.length ? events.map(e =>
        h("div", { class: "cal-list-row" }, h("span", {}, e.eventDate), eventButton(e), h("span", {}, e.title)))
        : h("p", {}, "No events for this month and filter."));
    } else {
      const start = view === "Month" ? weekStart(monthStart(date)) : view === "Week" ? weekStart(date) : date;
      const count = view === "Month" ? 42 : view === "Week" ? 7 : 1;
      const grid = h("div", { class: "cal-grid" + (view === "Day" ? " cal-single" : "") });
      const days = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"];
      const headers = view === "Day" ? [days[(date.getUTCDay() + 6) % 7]] : days;
      headers.forEach(day => grid.append(h("div", { class: "cal-weekday" }, day)));
      for (let i = 0; i < count; i++) {
        const day = addDays(start, i), key = iso(day);
        const outside = view === "Month" && day.getUTCMonth() !== date.getUTCMonth();
        const weekend = day.getUTCDay() === 0 || day.getUTCDay() === 6;
        const dayButton = h("button", { type: "button", class: "cal-date" + (key === today ? " today" : ""),
          "aria-label": "Open " + key, onclick: () => { state.calDate = key; state.calView = "Day"; draw(); } }, String(day.getUTCDate()));
        grid.append(h("div", { class: "cal-cell" + (weekend ? " weekend" : "") + (outside ? " outside" : "") },
          dayButton, rows.filter(e => e.eventDate === key).map(eventButton)));
      }
      body = grid;
    }
    panel.replaceChildren(toolbar, body);
  }
  draw();
}

/* ---------- SIP / lump-sum calculator (Mutual Funds tab) ---------- */
function calcCard(ws) {
  const kind = select([["sip", "Monthly SIP"], ["quarterly", "Quarterly SIP"], ["half_yearly", "Half-Yearly SIP"],
    ["yearly", "Yearly SIP"], ["lumpsum", "Lump sum"]], "sip");
  const amount = input({ inputmode: "decimal", value: "10000" }), rate = input({ inputmode: "decimal", value: "12" }), years = input({ inputmode: "numeric", value: "10" });
  const out = h("div", {});
  const run = async () => {
    try {
      const r = await api(`/api/calc?kind=${kind.value}&amount=${encodeURIComponent(amount.value)}&rate=${encodeURIComponent(rate.value)}&years=${encodeURIComponent(years.value)}`);
      out.replaceChildren(summary([["You put in", r.invested], ["Value at that rate", r.value], ["Gain", `${r.gain} (${r.gain_pct}%)`, "up"]]), h("p", { class: "caveat" }, r.note));
    } catch (e) { out.replaceChildren(empty(e.message)); }
  };
  ws.append(h("div", { class: "liquid-subcard card" }, h("h3", {}, "SIP & lump-sum calculator"), h("div", { class: "form-grid" }, field("Type", kind), field("Amount ₹", amount),
    field("Assumed yearly return %", rate), field("Years", years), h("div", { class: "btns" }, h("button", { class: "glass-btn small", onclick: run }, "Calculate"))), out));
  run();
}

/* ---------- Dashboard: Mutual Funds + SIP ---------- */
async function fundsTab(ws) {
  const d = await api("/api/funds");
  ws.append(head("Mutual Funds", `Synthetic funds and NAVs · practice wallet ${d.wallet} (virtual) · practice date ${d.practice_date}`));
  calcCard(ws);
  ws.append(h("div", { class: "card-grid" }, d.funds.map((f) => {
    const amount = input({ inputmode: "decimal", placeholder: "₹ amount", value: "10000" });
    const sipAmt = input({ inputmode: "decimal", value: "5000" });
    const sipStart = input({ type: "date", value: "2026-01-05" });
    return card(h("div", { class: "card-top" }, h("h3", {}, f.name), SYN()),
      h("div", { class: "metric" }, "NAV ₹" + f.nav), h("p", { class: "muted" }, `${f.category} · NAV date ${f.nav_date} · expense ${f.expense_ratio_pct}%`),
      h("p", {}, "1-year return ", h("span", { class: pctCls(f.return_1y_pct) }, signed(f.return_1y_pct)), " ", spark(f.nav_series)),
      f.factsheet ? h("p", { class: f.factsheet.fresh ? "muted small" : "caveat" }, f.factsheet.fresh
        ? `Agent 05: factsheet as of ${f.factsheet.as_of} (${f.factsheet.age_days} days) - look-through below`
        : `Agent 05: factsheet ${f.factsheet.age_days} days old - current holdings UNKNOWN`) : null,
      f.lookthrough ? list(Object.entries(f.lookthrough).slice(0, 5).map(([k, v]) => `${k} ${v}%`)) : null,
      h("p", { class: "small" }, `You hold ${f.units} units · value ${f.value} · invested ${f.invested}`),
      h("div", { class: "form-grid" }, field("Lump sum", amount), h("div", { class: "btns" },
        h("button", { class: "glass-btn small", onclick: async () => { try { toast((await post("/api/funds/invest", { fund_id: f.fund_id, amount_rupees: amount.value })).message); render(); } catch (e) { toast(e.message); } } }, "Invest"),
        h("button", { class: "glass-btn secondary small", onclick: async () => { try { toast((await post("/api/funds/redeem", { fund_id: f.fund_id })).message); render(); } catch (e) { toast(e.message); } } }, "Redeem all"))),
      h("div", { class: "form-grid" }, field("SIP / month", sipAmt), field("Start", sipStart), h("div", { class: "btns" },
        h("button", { class: "glass-btn secondary small", onclick: async () => { try { toast((await post("/api/funds/sip", { fund_id: f.fund_id, amount_rupees: sipAmt.value, start_day: sipStart.value })).message); render(); } catch (e) { toast(e.message); } } }, "Start SIP"))),
      f.sips.length ? list(f.sips.map((p) => `SIP #${p.sip_id} ${p.amount}/month from ${p.start} · ${p.status} · ${p.instalments} instalments · invested ${p.invested} → ${p.value} (${p.gain})`)) : null,
      ...f.sips.filter((p) => p.status === "active").map((p) => h("button", { class: "glass-btn secondary small", onclick: async () => { try { toast((await post("/api/funds/sip/stop", { sip_id: p.sip_id })).message); render(); } catch (e) { toast(e.message); } } }, `Stop SIP #${p.sip_id}`)));
  })));
  ws.append(h("p", { class: "muted small" }, d.note));
}

/* ---------- Dashboard: Action Taken (My Trades) ---------- */
async function tradesTab(ws) {
  const book = await practiceBook();
  ws.append(head("Action Taken (My Trades)", "Virtual orders and modelled fills of your practice book."));
  if (!book) { ws.append(empty("No practice book yet - create one on the Trade page.")); return; }
  const d = await api("/api/orders?book=" + encodeURIComponent(book));
  ws.append(summary([["Book", book], ["Value", d.summary.value], ["Free cash", d.summary.cash], ["Books balance", d.summary.reconciled ? "yes" : "NO", d.summary.reconciled ? "up" : "down"]]));
  ws.append(d.orders.length ? table(["#", "Order", "Status", "Filled"], d.orders.map((o) => [String(o.order_id),
    `${o.side.toUpperCase()} ${o.qty} ${o.instrument_id} · ${o.type}${o.limit ? " @ " + o.limit : ""}${o.trigger ? " trigger " + o.trigger : ""}`,
    o.status + (o.reason ? " - " + o.reason : ""), String(o.filled_qty)])) : empty("No orders yet."));
  ws.append(head("Fills", "MODELLED from synthetic daily bars - not real executions."));
  ws.append(d.fills.length ? table(["Date", "Order", "Qty", "Price", "Fees"], d.fills.map((f) => [f.date, "#" + f.order, String(f.qty), f.price, f.fees])) : empty("No fills yet."));
}

/* ---------- IPO practice (added under the IPO tab) ---------- */
async function ipoPractice(ws) {
  const d = await api("/api/ipos");
  const apps = await api("/api/ipo/applications");
  ws.append(head("Practice applications", `Virtual money from the practice wallet (${apps.wallet}). ${apps.note}`));
  const open = d.cards.filter((c) => c.status === "open");
  if (open.length) {
    const issue = select(open.map((c) => [c.id, `${c.company} · ${c.band} · lot ${c.lot}`]), open[0].id);
    const lots = input({ inputmode: "numeric", value: "1" });
    ws.append(h("div", { class: "liquid-subcard card form-grid" }, field("Open issue", issue), field("Lots (1-13)", lots), h("div", { class: "btns" },
      h("button", { class: "glass-btn", onclick: () => confirmBox("Practice IPO application?", ["Virtual money is blocked until allotment.", "Grey-market quotes are never used."], "Apply",
        async () => { toast((await post("/api/ipo/apply", { issue_id: issue.value, lots: lots.value })).message); render(); }) }, "Practice apply"))));
  } else ws.append(empty("No issue is open on the practice date."));
  ws.append(apps.applications.length ? h("div", { class: "trade-list" }, apps.applications.map((a) => h("div", { class: "liquid-subcard trade-row" },
    h("div", { class: "row-body" }, h("strong", {}, `#${a.app_id} ${a.company} · ${a.lots} lot(s) · ${a.amount}`),
      h("div", { class: "muted" }, a.status + (a.listing_price ? ` · synthetic listing ${a.listing_price} · result ${a.result}` : ""))),
    a.status.startsWith("applied") ? h("div", { class: "btns" },
      h("button", { class: "glass-btn small", onclick: async () => { try { toast((await post("/api/ipo/allot", { app_id: a.app_id })).message); render(); } catch (e) { toast(e.message); } } }, "Simulate allotment"),
      h("button", { class: "glass-btn secondary small", onclick: async () => { try { toast((await post("/api/ipo/cancel", { app_id: a.app_id })).message); render(); } catch (e) { toast(e.message); } } }, "Cancel")) : null))) : empty("No practice applications yet."));
}

/* ---------- Market: screener + stock detail ---------- */
async function marketScreen(ws) {
  if (!state.hasMarket) return marketPage(ws);
  let m;
  try { m = await api("/api/market"); } catch { return marketPage(ws); }  // real-data mode: Agent 06 charts only
  ws.append(head("Market screener", m.metadata.label));
  const sc = state.screen || (state.screen = {});
  const sector = select([["", "All sectors"], ...[...new Set(m.stocks.map((s) => s.sector))].sort().map((x) => [x, x])], sc.sector || "");
  const trend = select([["", "Any trend"], ["uptrend", "Uptrend"], ["downtrend", "Downtrend"], ["mixed", "Mixed"]], sc.trend || "");
  const maxPe = input({ inputmode: "decimal", placeholder: "max P/E", value: sc.maxPe || "" });
  const apply = () => { Object.assign(sc, { sector: sector.value, trend: trend.value, maxPe: maxPe.value }); render(); };
  ws.append(h("div", { class: "form-grid" }, field("Sector", sector), field("Agent 06 trend", trend), field("P/E at most", maxPe),
    h("div", { class: "btns" }, h("button", { class: "glass-btn small", onclick: apply }, "Apply"),
      h("button", { class: "glass-btn secondary small", onclick: () => { state.screen = {}; render(); } }, "Clear"))));
  const preset = sc.preset || "None";
  ws.append(chips(["None", "Near 52W high", "High dividend", "Low P/E", "Most active"], preset, (x) => { sc.preset = x; render(); }));
  let rows = m.stocks.filter((s) => (!sc.sector || s.sector === sc.sector) && (!sc.trend || s.trend === sc.trend) &&
    (!sc.maxPe || s.fundamentals.peRatio <= Number(sc.maxPe)));
  const by = { "Near 52W high": (s) => -s.price.ltp / s.range52Week.high, "High dividend": (s) => -s.fundamentals.dividendYieldPct,
    "Low P/E": (s) => s.fundamentals.peRatio, "Most active": (s) => -s.fundamentals.volume / s.fundamentals.avgVolume30D }[preset];
  if (by) rows = rows.sort((a, b) => by(a) - by(b)).slice(0, 10);
  ws.append(h("p", { class: "muted small" }, `${rows.length} of ${m.stocks.length} stocks match`));
  ws.append(table(["Stock", "Last", "Day", "1Y", "P/E", "Mkt cap (₹ cr)", ""], rows.map((s) => [
    h("div", {}, h("div", { class: "stock-symbol" }, s.symbol), h("div", { class: "stock-name" }, s.sector)), inr(s.price.ltp),
    h("span", { class: pctCls(s.price.changePct) }, signed(s.price.changePct)), h("span", { class: pctCls(s.performancePct["1Y"]) }, signed(s.performancePct["1Y"])),
    String(s.fundamentals.peRatio), s.fundamentals.marketCapCr.toLocaleString("en-IN"),
    h("button", { class: "glass-btn secondary small", onclick: () => go("market", { symbol: s.symbol }) }, "Open")])));
  const sym = state.symbol || rows[0]?.symbol;
  if (!sym) return;
  const d = await api("/api/market/" + encodeURIComponent(sym));
  const rng = state.range || "1Y";
  const detail = head(`${d.symbol} · ${d.name}`, `${d.sector} · synthetic data`);
  detail.classList.add("stock-detail");
  detail.tabIndex = -1;
  ws.append(detail);
  ws.append(summary([["Last", inr(d.price.ltp)], ["Day", signed(d.price.changePct), pctCls(d.price.changePct)], ["52W range", `${inr(d.range52Week.low)} - ${inr(d.range52Week.high)}`],
    ["P/E", String(d.fundamentals.peRatio)], ["Mkt cap", "₹" + d.fundamentals.marketCapCr.toLocaleString("en-IN") + " cr"], ["Beta", String(d.fundamentals.beta)]]));
  ws.append(chips(["1D", "1W", "1M", "1Y", "5Y"], rng, (r) => { state.range = r; render(); }));
  const series = d.charts[rng].map((c) => ({ d: c.time, o: c.open, h: c.high, l: c.low, c: c.close }));
  ws.append(h("div", { class: "liquid-subcard chart-box" }, drawChart({ name: d.name, last_date: d.charts[rng].at(-1).time, bars: series, sma50: series.map(() => null), gaps: [] })));
  ws.append(h("div", { class: "btns" }, tradeSlider(d)));
  const t = d.agent_notes.technical, fu = d.agent_notes.fundamentals;
  ws.append(h("div", { class: "card-grid" },
    t ? card(h("h3", {}, "Agent 06 · Technical"), list([`Trend: ${t.trend}`, `Weekly: ${t.weekly}`, `RSI ${t.rsi} · ATR ₹${t.atr} · volatility ${t.volatility}`,
      `Support ${t.support.join(", ") || "-"} · Resistance ${t.resistance.join(", ") || "-"}`, ...t.flags])) : null,
    fu ? card(h("h3", {}, "Agent 05 · Results"), list([`Quarter ${fu.quarter}: revenue ₹${fu.revenue_cr} cr`, `Revenue YoY ${fu.revenue_yoy ?? "unknown"}% · profit YoY ${fu.profit_yoy ?? "unknown"}%`,
      `EBITDA margin ${fu.ebitda_margin}%`, ...fu.flags])) : null,
    d.reviewed_claims.length ? card(h("h3", {}, "Agent 04 · Reviewed claims"), list(d.reviewed_claims.slice(0, 6).map((c) => `${c.verdict.toUpperCase()}: ${c.text}`))) : null));
  const dir = select([["above", "goes above"], ["below", "goes below"]], "above");
  const px = input({ inputmode: "decimal", value: String(d.price.ltp) });
  ws.append(h("div", { class: "liquid-subcard card form-grid" }, h("h3", {}, "Set a price alert"), field("When the price", dir), field("Price ₹", px),
    h("div", { class: "btns" }, h("button", { class: "glass-btn small", onclick: async () => {
      try { toast((await post("/api/alerts", { instrument_id: d.instrument_id, direction: dir.value, price_rupees: px.value })).message); } catch (e) { toast(e.message); } } }, "Add alert"))));
}

/* ---------- Watchlist page ---------- */
async function watchlistPage(ws) {
  if (!state.hasMarket) {
    portfolioWatchlist(ws, await api("/api/portfolio"));
    ws.append(h("button", { class: "glass-btn", onclick: () => go("portfolio") }, "Open portfolio"));
    return;
  }
  const [w, al, m] = await Promise.all([api("/api/watchlists"), api("/api/alerts"), api("/api/market")]);
  ws.append(head("Watchlists", "Tracked only - no quantity and no weight in any total."));
  const name = input({ placeholder: "New list name", maxlength: "40" });
  ws.append(h("div", { class: "form-grid" }, field("Create a list", name), h("div", { class: "btns" }, h("button", { class: "glass-btn small", onclick: async () => {
    try { toast((await post("/api/watchlists", { name: name.value })).message); render(); } catch (e) { toast(e.message); } } }, "Create"))));
  for (const l of w.watchlists) {
    const pick = select(m.stocks.map((s) => [s.instrument_id, `${s.symbol} · ${s.name}`]), m.stocks[0].instrument_id);
    const rename = input({ value: l.name, maxlength: "40" });
    ws.append(card(h("div", { class: "card-top" }, h("h3", {}, l.name), SYN()),
      l.items.length ? table(["Stock", "Last", "Day", ""], l.items.map((i) => [`${i.symbol || i.instrument_id} · ${i.name}`, i.ltp != null ? inr(i.ltp) : "-",
        i.changePct != null ? h("span", { class: pctCls(i.changePct) }, signed(i.changePct)) : "-",
        h("button", { class: "glass-btn secondary small", onclick: async () => { try { toast((await post("/api/watchlists/remove", { watchlist_id: l.watchlist_id, instrument_id: i.instrument_id })).message); render(); } catch (e) { toast(e.message); } } }, "Remove")])) : empty("Empty list."),
      h("div", { class: "form-grid" }, field("Add stock", pick), h("div", { class: "btns" }, h("button", { class: "glass-btn small", onclick: async () => {
        try { toast((await post("/api/watchlists/add", { watchlist_id: l.watchlist_id, instrument_id: pick.value })).message); render(); } catch (e) { toast(e.message); } } }, "Add")),
        field("Rename", rename), h("div", { class: "btns" },
          h("button", { class: "glass-btn secondary small", onclick: async () => { try { toast((await post("/api/watchlists/rename", { watchlist_id: l.watchlist_id, name: rename.value })).message); render(); } catch (e) { toast(e.message); } } }, "Rename"),
          h("button", { class: "glass-btn secondary small", onclick: () => confirmBox("Delete this watchlist?", [l.name, "Holdings are not affected."], "Delete",
            async () => { toast((await post("/api/watchlists/delete", { watchlist_id: l.watchlist_id })).message); render(); }) }, "Delete")))));
  }
  ws.append(head("Alerts & triggers", `${al.note} Practice date ${al.practice_date}.`));
  ws.append(al.alerts.length ? table(["Stock", "Condition", "Last close", "Status", ""], al.alerts.map((a) => [a.symbol, a.condition, a.last_close,
    h("span", { class: a.status.startsWith("TRIGGERED") ? "up" : "muted" }, a.status),
    h("button", { class: "glass-btn secondary small", onclick: async () => { try { toast((await post("/api/alerts/delete", { alert_id: a.alert_id })).message); render(); } catch (e) { toast(e.message); } } }, "Delete")]))
    : empty("No alerts. Open a stock on the Market page to set one."));
}

/* ---------- Tax & fee simulator (Portfolio page) ---------- */
function taxCard(ws) {
  const buy = input({ inputmode: "decimal", value: "100" }), sell = input({ inputmode: "decimal", value: "130" });
  const qty = input({ inputmode: "numeric", value: "100" }), days = input({ inputmode: "numeric", value: "200" });
  const out = h("div", {});
  const run = async () => {
    try {
      const r = await api(`/api/tax?buy=${encodeURIComponent(buy.value)}&sell=${encodeURIComponent(sell.value)}&qty=${encodeURIComponent(qty.value)}&days=${encodeURIComponent(days.value)}`);
      out.replaceChildren(summary([["Gain after charges", r.gain_after_charges], ["Type", `${r.type} (${r.rate_pct}%)`], ["Charges", `${r.buy_charges} + ${r.sell_charges}`],
        ["Estimated tax", r.estimated_tax], ["You keep", r.net, "up"]]), h("p", { class: "caveat" }, r.note));
    } catch (e) { out.replaceChildren(empty(e.message)); }
  };
  ws.append(head("Tax & fee simulator", "Illustrative only - not tax advice."));
  const calculate = h("button", { class: "glass-btn small", onclick: run }, "Calculate");
  ws.append(h("div", { class: "liquid-subcard card" }, h("div", { class: "form-grid" }, field("Buy price ₹", buy), field("Sell price ₹", sell), field("Quantity", qty),
    field("Days held", days), h("div", { class: "btns" }, calculate)), out));
  if (state.hasMarket) run();
  else {
    for (const control of [buy, sell, qty, days, calculate]) control.disabled = true;
    out.append(empty("The tax simulator is available in the synthetic demo only."));
  }
}

/* ---------- Data Lab: feed synthetic data, re-run all agents, watch each step ---------- */
async function labPage(ws) {
  if (!state.hasMarket) { ws.append(head("Data lab"), empty("The data lab runs on the synthetic market: start the site with --demo.")); return; }
  const d = await api("/api/lab");
  ws.append(head("Data lab", "Feed SYNTHETIC data to the eight agents and watch them work. Never upload real account or price data."));
  ws.append(summary([["Dataset seed", String(d.seed)], ["News scenario", d.scenario], ["Stocks", String(d.stocks)], ["Benchmark", d.benchmark],
    ["Last full run", d.last_run_ms != null ? d.last_run_ms + " ms" : "-"]]));
  // After any change the header figures (value, claims, ticker) must follow the new data too, not only this page.
  const show = (r) => { if (r.steps) state.labSteps = r.steps; toast(r.message); state.cache = {}; return loadShell().then(render); };
  const scen = select(Object.entries(d.scenarios), d.scenario in d.scenarios ? d.scenario : "crude_shock");
  const seed = input({ inputmode: "numeric", placeholder: "e.g. 7" });
  const kind = select(d.uploadable.map((k) => [k, k]), "bars");
  const file = h("input", { type: "file", accept: ".json,application/json", class: "form-control" });
  ws.append(h("div", { class: "card-grid" },
    card(h("h3", {}, "1 · News scenario (Agents 01-02)"), field("Overnight news", scen), h("div", { class: "btns" },
      h("button", { class: "glass-btn small", onclick: async () => { try { show(await post("/api/lab/scenario", { scenario: scen.value })); } catch (e) { toast(e.message); } } }, "Apply & re-run"))),
    card(h("h3", {}, "2 · New synthetic market"), field("Seed (1-999999)", seed), h("p", { class: "muted small" }, "Regenerates all 50 stocks, results, funds and the portfolio, then re-runs every agent."),
      h("div", { class: "btns" }, h("button", { class: "glass-btn small", onclick: () => confirmBox("Generate a new synthetic market?", ["Practice books, watchlists and alerts start fresh."], "Generate",
        async () => { toast("Generating a new market and re-running all agents - about 20 seconds..."); show(await post("/api/lab/regenerate", { seed: seed.value })); }) }, "Generate"),
        h("button", { class: "glass-btn secondary small", onclick: () => confirmBox("Back to the default dataset?", ["Practice books, watchlists and alerts start fresh."], "Reset",
          async () => show(await post("/api/lab/reset", {}))) }, "Reset to default"))),
    card(h("h3", {}, "3 · Upload a synthetic file"), field("File type", kind), field("JSON file", file),
      h("p", { class: "muted small" }, "Checked by the agent's own rules: mode must be SYNTHETIC or FIXTURE. Formats: docs/SYNTHETIC_DATA_GUIDE.md."),
      h("div", { class: "btns" }, h("button", { class: "glass-btn small", onclick: async () => {
        const f = file.files[0];
        if (!f) { toast("Choose a JSON file"); return; }
        if (f.size > 12 * 1024 * 1024) { toast("File larger than 12 MB"); return; }
        let data;
        try { data = JSON.parse(await f.text()); } catch { toast("Not valid JSON"); return; }
        try { show(await post("/api/lab/upload", { kind: kind.value, data })); } catch (e) { toast(e.message); } } }, "Upload & re-run"))),
    card(h("h3", {}, "4 · Re-run everything"), h("p", { class: "muted small" }, "Runs all eight agents on the current dataset."),
      h("div", { class: "btns" }, h("button", { class: "glass-btn small", onclick: async () => { try { show(await post("/api/lab/run", {})); } catch (e) { toast(e.message); } } }, "Run all agents")))));
  if (Object.keys(d.uploads).length) ws.append(list(Object.entries(d.uploads).map(([k, v]) => `Uploaded ${k}: ${v}`)));
  const steps = state.labSteps || d.last_steps;
  ws.append(head("Pipeline - last run", "Each agent, in order, with its real time and what it produced."));
  ws.append(steps.length ? h("div", { class: "trade-list" }, steps.map((s) => h("div", { class: "liquid-subcard trade-row" },
    h("div", { class: "row-body" }, h("div", { class: "muted" }, `AGENT ${s.agent} · ${s.ms} ms`), h("strong", {}, s.title),
      h("div", { class: "muted small" }, Object.entries(s.facts).map(([k, v]) => `${k.replaceAll("_", " ")}: ${v}`).join(" · ")))))) : empty("Run the agents to see the pipeline."));
}

/* ---------- wire into the app ---------- */
PAGES.market = marketScreen;
PAGES.watchlist = watchlistPage;
PAGES.lab = labPage;
const _portfolioWithTax = PAGES.portfolio;
PAGES.portfolio = async (ws) => { await _portfolioWithTax(ws); taxCard(ws); };
