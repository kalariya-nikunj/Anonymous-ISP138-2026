let releaseAuthVideo;
// Zavix AI expo showcase. Every value is inserted as text (never HTML). Demo data is SYNTHETIC.
import { SITE } from "./site-config.js";

const $ = (s) => document.querySelector(s);
const view = $("#view");
const authOnly = document.body.classList.contains("auth-only");
let NODES = {};
let scene = { setMood() {}, setState() {}, reset() {} };
if (!authOnly && $("#scene")) {
  const pipeline = await import("./scene.js");
  NODES = pipeline.NODES;
  scene = pipeline.initScene($("#scene"));
}
const state = { cfg: null, sb: null, session: null, recorded: null, metrics: null };

function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k === "class") el.className = v;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const k of kids.flat()) if (k != null && k !== false) el.append(k instanceof Node ? k : document.createTextNode(String(k)));
  return el;
}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
function toast(msg) {
  let t = $(".toast");
  if (!t) { t = h("div", { class: "toast", role: "status" }); document.body.append(t); }
  t.textContent = msg; t.classList.add("show"); setTimeout(() => t.classList.remove("show"), 3500);
}
async function getJSON(url) { const r = await fetch(url, { headers: { Accept: "application/json" } }); if (!r.ok) throw new Error(r.statusText); return r.json(); }

// ---------------------------------------------------------------- plain-language content
const AGENTS = [
  ["01", "Event Intelligence", "t-blue", "Reads official releases (US Federal Reserve, European Central Bank) each morning, removes duplicates and keeps corrections.", "\"The Fed published its rate statement at 00:30 IST - and corrected it later.\""],
  ["02", "India Impact", "t-blue", "Works out which Indian sectors a change - oil prices, interest rates, the rupee - may help or hurt. Always marked as an untested idea.", "\"Oil up 12% → paint makers may face higher costs.\""],
  ["05", "Company & Fund", "t-violet", "Reads company results and fund factsheets: growth, margins, promoter pledges, what a fund really holds. Old factsheets count as unknown.", "\"Profit fell 21% even though sales grew 10%.\""],
  ["06", "Technical", "t-violet", "Reads price charts: trends, ranges, unusual volume. Tells a stock split apart from a crash.", "\"−80% overnight? A recorded 1-for-5 split - not a collapse.\""],
  ["07", "IPO", "t-violet", "Reads IPO offer documents, applies corrections, and ignores grey-market rumours completely.", "\"Price band corrected from ₹300-320 to ₹290-305.\""],
  ["04", "Evidence Reviewer", "t-amber", "The safety gate. Checks every claim against its source and rejects fake sources, future information and made-up confidence numbers.", "\"'80% probability' - rejected: no evidence behind that number.\""],
  ["03", "Portfolio & Risk", "t-green", "Values your holdings, shows profit or loss, and warns when too much money sits in one stock or sector.", "\"61% of your money is in one paint company - limit is 20%.\""],
  ["08", "Multilingual Assistant", "t-green", "Answers questions in English, Hindi, Hinglish and Gujarati from checked facts only. It can never place an order.", "\"Mera portfolio kaisa hai?\" → same figures in every language."],
];
const SCEN = { crude_shock: "Crude oil jumps 12% in a week", crude_fall: "Crude oil falls sharply", fed_hold: "US Fed holds interest rates",
  false_rumour: "Unconfirmed rumour of an RBI rate cut", revision: "A price signal is corrected after release", quiet_day: "A quiet day - nothing changed" };

// ---------------------------------------------------------------- auth (Supabase)
const localLogin = location.protocol === "http:" && ["127.0.0.1", "localhost"].includes(location.hostname);
const callback = localLogin ? "http://127.0.0.1:8770/" : location.origin + "/";
const workspace = localLogin ? "http://127.0.0.1:8765/" : "/workspace";
const returnedFromAuth = /(?:^#|&)access_token=/.test(location.hash) || new URLSearchParams(location.search).has("code");
let entering = false;
function enterWorkspace(session = state.session) {
  if (entering) return;
  entering = true;
  if (localLogin && session?.user) {
    const user = session.user;
    const meta = user.user_metadata || {};
    const name = [meta.full_name, meta.name, meta.display_name].find(v => typeof v === "string" && v.trim());
    const label = name?.trim() || user.email?.split("@")[0] || "Account";
    location.replace(workspace + "#greetingName=" + encodeURIComponent(label));
    return;
  }
  location.replace(workspace);
}

async function initAuth() {
  try { state.cfg = await getJSON("/api/config"); } catch { state.cfg = { login_configured: false, dev_mode: false }; }
  if (state.cfg.login_configured && window.supabase) {
    state.sb = window.supabase.createClient(state.cfg.supabase_url, state.cfg.supabase_anon_key,
      { auth: { persistSession: true, autoRefreshToken: true } });
    state.session = (await state.sb.auth.getSession()).data.session;
    state.sb.auth.onAuthStateChange((event, s) => {
      state.session = s;
      renderAccount();
      if (s && event === "SIGNED_IN") enterWorkspace();
    });
    if (state.session && (returnedFromAuth || !location.hash || /^#\/(login|signup)$/.test(location.hash))) enterWorkspace();
  }
  if (!state.session && new URLSearchParams(location.search).has("error")) location.hash = "#/login";
  renderAccount();
}
function renderAccount() {
  const a = $("#account");
  a.replaceChildren();
  if (state.session) {
    a.append(h("a", { class: "btn small", href: workspace }, "Workspace"), h("button", { class: "btn ghost small", onclick: async () => {
      await state.sb.auth.signOut(); toast("Signed out"); location.hash = "#/"; } }, "Log out"));
  } else {
    a.append(h("a", { class: "btn ghost small", href: "#/login" }, "Log in"), h("a", { class: "btn small", href: "#/signup" }, "Sign up"));
  }
}
const canRunLive = () => !!state.session || state.cfg?.dev_mode;

// ---------------------------------------------------------------- shared pieces
const block = (eyebrow, title, lede, ...kids) => h("section", { class: "block" }, h("div", { class: "wrap" },
  h("div", { class: "eyebrow" }, eyebrow), h("h2", { class: "title" }, title), lede ? h("p", { class: "lede" }, lede) : null, ...kids));
const fact = (k, v) => h("span", { class: "fact" }, `${k}: ${typeof v === "boolean" ? (v ? "yes" : "no") : v}`);

function stepRow(s) {
  const n = NODES[s.agent];
  const color = n ? "#" + n.color.toString(16).padStart(6, "0") : "#94a3b8";
  return h("div", { class: "tl-step" + (s.status === "waiting" ? " waiting" : "") },
    h("div", { class: "code", style: `color:${color};border-color:${color}55` }, s.agent),
    h("div", {}, h("div", { class: "mono small muted" }, s.name.toUpperCase()), h("strong", {}, s.title),
      h("div", { class: "facts" }, Object.entries(s.facts).map(([k, v]) => fact(k.replaceAll("_", " "), v)))),
    h("div", { class: "ms" }, `${s.ms} ms`));
}

// Plays a run's steps one by one, lighting the 3D nodes. Real timings are shown; the pace is slowed so people can follow.
async function play(run, list, { pace = 650, stopAtWaiting = true } = {}) {
  for (const s of run.steps) {
    const row = stepRow(s);
    list.append(row);
    row.classList.add("active");
    scene.setState(s.agent, s.status === "waiting" ? "waiting" : "active");
    await sleep(pace);
    row.classList.remove("active");
    if (s.status === "waiting" && stopAtWaiting) return "waiting";
    scene.setState(s.agent, "done");
  }
  return "done";
}

function outputPanel(run) {
  const o = run.output;
  return h("div", { class: "panel" },
    h("div", { class: "eyebrow" }, "Output"),
    h("h3", { style: "margin-top:8px" }, "What the pipeline produced"),
    h("dl", { class: "kv", style: "margin:12px 0 16px" },
      h("dt", {}, "Portfolio value"), h("dd", {}, o.portfolio_value),
      h("dt", {}, "Profit / loss"), h("dd", {}, o.pnl),
      h("dt", {}, "Claims checked"), h("dd", {}, `${o.reviewed.released} passed · ${o.reviewed.qualified} with a warning · ${o.reviewed.held_back} held back`),
      h("dt", {}, "Virtual order"), h("dd", {}, o.order.message)),
    o.risk_warnings.length ? h("div", {}, h("div", { class: "mono small muted" }, "RISK WARNINGS"),
      h("ul", { class: "ticks warn small", style: "margin:8px 0 14px" }, o.risk_warnings.map((w) => h("li", {}, w)))) : null,
    o.impact.length ? h("div", { class: "table-wrap" }, h("table", { class: "plain" },
      h("thead", {}, h("tr", {}, ["Driver", "Sector", "Effect", "Your holdings"].map((x) => h("th", {}, x)))),
      h("tbody", {}, o.impact.map((m) => h("tr", {}, h("td", {}, m.driver), h("td", {}, m.sector),
        h("td", { class: "dir-" + m.direction }, m.direction), h("td", {}, m.holdings.join(", ") || (m.watched.length ? "watched only" : "-"))))))) : null,
    h("div", { class: "mono small muted", style: "margin-top:16px" }, "ASSISTANT'S ANSWER"),
    h("div", { class: "answer", style: "margin-top:8px" }, o.answer));
}

// ---------------------------------------------------------------- pages
function home() {
  scene.setMood("hero");
  const screenBody = h("div", { class: "screen-body" }, h("div", { class: "timeline" }));
  const page = h("div", {},
    h("div", { class: "wrap hero" }, h("div", { class: "hero-copy" },
      h("div", { class: "eyebrow" }, `${SITE.course} · ${SITE.teamName} · ${SITE.booth}`),
      h("h1", { class: "display" }, "Eight agents. ", h("em", {}, "One honest pipeline.")),
      h("p", { class: "lede" }, SITE.oneLiner),
      h("p", { class: "muted", style: "margin-top:12px" }, SITE.forWho),
      h("div", { class: "meta-row" },
        h("span", { class: "pill" }, h("span", { class: "dot" }), "8 cooperating agents"),
        h("span", { class: "pill" }, "Every claim fact-checked"),
        h("span", { class: "pill" }, "Virtual money only"),
        h("span", { class: "pill" }, "English · हिन्दी · Hinglish · ગુજરાતી")),
      h("div", { class: "btns" }, h("a", { class: "btn", href: "#/demo" }, "Try it live →"),
        h("a", { class: "btn ghost", href: "#/how" }, "How it works")),
      h("div", { class: "scroll-hint" }, "↓ WATCH A RECORDED RUN"))),
    block("Recorded walkthrough", "Watch one real run.", "A recorded run of the real pipeline on synthetic data: news in, eight agents at work, a human approval, a virtual trade out.",
      h("div", { class: "screen", style: "margin-top:26px" },
        h("div", { class: "screen-bar" }, h("i"), h("i"), h("i"), h("span", {}, " zavix · pipeline run · "), h("span", { class: "syn-badge" }, "SYNTHETIC DATA")),
        screenBody),
      h("div", { class: "btns", style: "margin-top:18px" }, h("a", { class: "btn ghost small", href: "#/demo" }, "Run it yourself →"))),
    block("The agents", "Who does what.", null, h("div", { class: "grid g4", style: "margin-top:26px" },
      AGENTS.map(([n, name, c, what, ex]) => h("div", { class: "agent-card" }, h("div", { class: "num " + c }, "AGENT " + n),
        h("h3", { style: "margin-top:8px" }, name), h("p", {}, what), h("div", { class: "ex" }, ex))))));
  view.replaceChildren(page);
  const io = new IntersectionObserver(async (entries) => {
    if (!entries[0].isIntersecting || !state.recorded) return;
    io.disconnect();
    const list = screenBody.querySelector(".timeline");
    scene.reset();
    await play(state.recorded, list, { pace: 700, stopAtWaiting: false });
  }, { threshold: 0.25 });
  io.observe(screenBody);
}

function how() {
  scene.setMood("dim");
  const step = (code, who, title, text, cls = "") => h("div", { class: "flow-step " + cls }, h("div", { class: "flow-dot" }, code),
    h("div", { class: "flow-body" }, h("div", { class: "who" }, who), h("h3", {}, title), h("p", { class: "muted" }, text)));
  view.replaceChildren(h("div", {},
    block("How it works", "From overnight news to a safe practice trade.", "Explained without finance jargon. Each step is a separate program (an \"agent\") with one job, and they pass their work along a fixed pipeline."),
    h("div", { class: "wrap" }, h("div", { class: "grid g2", style: "margin-top:30px" },
      h("div", { class: "panel" }, h("div", { class: "eyebrow" }, "What it does for you"),
        h("ul", { class: "ticks", style: "margin-top:14px" },
          h("li", {}, "Tells you what changed overnight in official economic news"),
          h("li", {}, "Explains which kinds of Indian companies that news could help or hurt"),
          h("li", {}, "Shows what it means for the shares you own - value, profit or loss, risk"),
          h("li", {}, "Reads company results, price charts and IPO documents for you"),
          h("li", {}, "Fact-checks everything before you see it"),
          h("li", {}, "Answers questions in four languages"),
          h("li", {}, "Lets you practise buying and selling with virtual money"))),
      h("div", { class: "panel" }, h("div", { class: "eyebrow" }, "What it never does"),
        h("ul", { class: "ticks stop", style: "margin-top:14px" },
          h("li", {}, "Never places a real order or moves real money"),
          h("li", {}, "Never connects to your bank or Demat account"),
          h("li", {}, "Never predicts prices or tells you to buy or sell"),
          h("li", {}, "Never guesses: unknown information stays marked \"unknown\""),
          h("li", {}, "Never uses grey-market rumours"))))),
    block("Workflow", "The pipeline, step by step.", null,
      h("div", { class: "panel", style: "margin-top:26px" }, h("div", { class: "flow" },
        step("01", "Agent 01 · Event Intelligence", "Collect the news", "Official releases are collected, duplicates removed, corrections kept, and anything dated in the future refused."),
        step("02", "Agent 02 · India Impact", "Ask \"which sectors could this affect?\"", "A written rule map links each change (oil, rates, rupee) to sectors. These are labelled untested ideas."),
        h("div", { class: "flow-step" }, h("div", { class: "flow-dot" }, "∥"), h("div", { class: "flow-body" },
          h("div", { class: "who" }, "Agents 05 · 06 · 07 - side by side"), h("h3", {}, "Specialists add detail"),
          h("p", { class: "muted" }, "Company results and funds, price charts, and IPO documents are analysed at the same time."),
          h("div", { class: "parallel" }, h("span", { class: "tag t-violet" }, "05 Company & Fund"), h("span", { class: "tag t-violet" }, "06 Technical"), h("span", { class: "tag t-violet" }, "07 IPO")))),
        step("04", "Agent 04 · Evidence Reviewer · SAFETY GATE", "Fact-check every claim", "Each claim is released, shown with a warning, held back, or rejected. Only checked claims move on.", "gate"),
        step("03", "Agent 03 · Portfolio & Risk", "Apply it to your holdings", "Value, profit or loss, concentration warnings, and which checked notes touch the shares you own."),
        step("08", "Agent 08 · Assistant", "Explain it in your language", "Answers in English, हिन्दी, Hinglish or ગુજરાતી - the same numbers in every language."),
        step("YOU", "Human approval", "You decide", "A practice order stops and waits. Nothing happens until a person presses Approve.", "human"),
        step("P", "Paper-trading simulator", "Practise with virtual money", "The approved order fills on the next trading day's prices, with fees, and the books are re-checked.")))),
    block("Tools & data", "What it is built with.", null, h("div", { class: "panel", style: "margin-top:26px" }, h("div", { class: "table-wrap" }, h("table", { class: "plain" },
      h("thead", {}, h("tr", {}, ["Used for", "Tool or source", "Cost"].map((x) => h("th", {}, x)))),
      h("tbody", {}, [
        ["The eight agents", "Python 3.13, rule-based code (no paid AI model)", "Free"],
        ["Data checks", "Pydantic, exact decimal arithmetic in paise", "Free"],
        ["Storage", "SQLite databases", "Free"],
        ["News (in the full app)", "Official RSS feeds: US Federal Reserve, European Central Bank", "Free, public"],
        ["Prices (in the full app)", "End-of-day NSE/BSE prices via Tej HQ - kept private, never on this site", "Free"],
        ["This demo", "Synthetic companies, prices and releases built for testing", "Free"],
        ["3D graphics", "Three.js (open source)", "Free"],
        ["Login", "Supabase Auth", "Free tier"],
        ["Hosting", "Vercel", "Free tier"],
      ].map((r) => h("tr", {}, r.map((c) => h("td", {}, c))))))))),
    block("Human control", "Where a person must say yes.", null, h("div", { class: "grid g2", style: "margin-top:26px" },
      [["Every practice order", "In approval mode an order waits until you press Approve; unapproved orders expire."],
       ["Adding real holdings", "Shown as a preview first; saved only after you confirm."],
       ["Kill switch", "One press cancels every open order and blocks new ones."],
       ["Resetting a practice book", "You must type the book's exact name."],
       ["New data sources or APIs", "Never added without the owner's written approval."],
       ["Automatic trading", "Not available at all - deliberately switched off."]].map(([t, d]) =>
        h("div", { class: "panel tight" }, h("h3", {}, t), h("p", { class: "muted small" }, d)))))));
}

function demo() {
  scene.setMood("dim"); scene.reset();
  const list = h("div", { class: "timeline" });
  const out = h("div", {});
  const inputBox = h("div", {});
  const sel = (name, opts, v) => h("select", { name }, opts.map(([k, t]) => h("option", { value: k, selected: k === v ? "selected" : null }, t)));
  const form = h("form", { class: "run", onsubmit: (e) => { e.preventDefault(); runLive(); } },
    h("label", { class: "wide" }, "Overnight news (scenario)", sel("scenario", Object.entries(SCEN), "crude_shock")),
    h("label", {}, "Risk profile", sel("profile", [["conservative", "Conservative"], ["balanced", "Balanced"], ["aggressive", "Aggressive"]], "balanced")),
    h("label", {}, "Answer language", sel("lang", [["en", "English"], ["hi", "हिन्दी"], ["hinglish", "Hinglish"], ["gu", "ગુજરાતી"]], "en")),
    h("label", {}, "Question", h("input", { name: "question", maxlength: "200", value: "How may the news affect my holdings?" })),
    h("label", {}, "Practice stock", sel("stock", [["ZX-UPSTREAM", "Zavix Example Upstream (fictional)"], ["ZX-PAINTS", "Zavix Example Paints (fictional)"]], "ZX-UPSTREAM")),
    h("label", {}, "Buy or sell", sel("side", [["buy", "Buy"], ["sell", "Sell"]], "buy")),
    h("label", {}, "Quantity (1-500)", h("input", { name: "qty", inputmode: "numeric", value: "10" })),
    h("div", { class: "wide btns" }, h("button", { class: "btn", type: "submit", id: "runBtn" }, "Run the pipeline →"),
      h("button", { class: "btn ghost", type: "button", onclick: () => replay() }, "Watch the recorded walkthrough")));

  const body = () => {
    const f = new FormData(form);
    return { scenario: f.get("scenario"), profile: f.get("profile"), lang: f.get("lang"), question: f.get("question"),
      order: { instrument_id: f.get("stock"), side: f.get("side"), type: "market", qty: f.get("qty") } };
  };
  async function call(b) {
    const headers = { "Content-Type": "application/json", Accept: "application/json" };
    if (state.session) headers.Authorization = "Bearer " + state.session.access_token;
    const r = await fetch("/api/run", { method: "POST", headers, body: JSON.stringify(b) });
    const d = await r.json();
    if (!r.ok) throw new Error(d.error || r.statusText);
    return d;
  }
  function showInput(run) {
    const i = run.input;
    inputBox.replaceChildren(h("div", { class: "panel tight" }, h("div", { class: "eyebrow" }, "Input"),
      h("dl", { class: "kv", style: "margin-top:10px" },
        h("dt", {}, "News"), h("dd", {}, i.scenario_text), h("dt", {}, "Risk profile"), h("dd", {}, i.profile),
        h("dt", {}, "Question"), h("dd", {}, `${i.question} (${i.lang})`),
        h("dt", {}, "Practice order"), h("dd", {}, `${i.order.side} ${i.order.qty} × ${i.stock_name}`)),
      h("div", { style: "margin-top:10px" }, h("span", { class: "syn-badge" }, "SYNTHETIC DATA"))));
  }
  async function render(run, approveFn) {
    list.replaceChildren(); out.replaceChildren(); scene.reset(); showInput(run);
    const res = await play(run, list);
    if (res === "waiting" && approveFn) {
      out.append(h("div", { class: "approve-box" }, h("h3", {}, "Human approval needed"),
        h("p", { class: "muted small" }, "The agents prepared a virtual order, but nothing happens until a person decides."),
        h("div", { class: "btns", style: "margin-top:10px" },
          h("button", { class: "btn", onclick: (e) => { e.target.disabled = true; approveFn(true); } }, "Approve"),
          h("button", { class: "btn ghost", onclick: () => approveFn(false) }, "Reject"))));
      out.append(outputPanel({ ...run, output: { ...run.output, order: { message: "Waiting for your decision" } } }));
    } else {
      out.append(h("p", { class: "mono small muted" }, `Total ${run.timing.total_ms} ms on the server · cost ₹${run.timing.cost_inr}`), outputPanel(run));
    }
  }
  async function runLive() {
    if (!canRunLive()) { toast("Please log in to run the live demo"); location.hash = "#/login"; return; }
    const btn = $("#runBtn"); btn.disabled = true; btn.textContent = "Running…";
    try {
      const b = body();
      const run = await call({ ...b, approve: false });
      await render(run, async (yes) => {
        if (!yes) {
          scene.setState("H", "done");
          out.replaceChildren(h("div", { class: "notice" }, "Rejected. The virtual order was cancelled - nothing happened."), outputPanel({ ...run, output: { ...run.output, order: { message: "Rejected by you - nothing happened" } } }));
          return;
        }
        const done = await call({ ...b, approve: true });
        const rest = { ...done, steps: done.steps.filter((s) => s.agent === "H" || s.agent === "P") };
        scene.setState("H", "done");
        for (const s of rest.steps) { if (s.agent === "H") continue; list.append(stepRow(s)); scene.setState(s.agent, "active"); await sleep(700); scene.setState(s.agent, "done"); }
        out.replaceChildren(h("p", { class: "mono small muted" }, `Total ${done.timing.total_ms} ms on the server · cost ₹${done.timing.cost_inr}`), outputPanel(done));
      });
    } catch (e) { toast(e.message); }
    finally { btn.disabled = false; btn.textContent = "Run the pipeline →"; }
  }
  async function replay() { if (state.recorded) await render(state.recorded, null); }

  const gate = canRunLive() ? null : h("div", { class: "notice", style: "margin-bottom:16px" },
    state.cfg?.login_configured ? "Log in or sign up to run the live sandbox. The recorded walkthrough works without an account." :
      "Login is not configured on this deployment yet; the recorded walkthrough still works.", " ",
    h("a", { href: "#/login" }, "Log in"), " · ", h("a", { href: "#/signup" }, "Sign up"));

  view.replaceChildren(h("div", {},
    block("Live demo", "Run the real pipeline.", "Choose the overnight news and a practice order. The real agents run on the server, and each step lights up as it happens.",
      h("div", { class: "warn-box", style: "margin-top:22px" }, h("span", { class: "syn-badge" }, "SYNTHETIC"),
        h("div", {}, h("b", {}, "Do not enter real financial details. "), "No account numbers, PAN, passwords or real holdings. Everything here uses fictional companies and virtual money.")),
      h("div", { class: "panel", style: "margin-top:18px" }, gate, form)),
    h("div", { class: "wrap" }, h("div", { class: "io", style: "margin-top:24px" },
      h("div", {}, inputBox), h("div", {}, h("div", { class: "eyebrow", style: "margin-bottom:10px" }, "Agent steps"), list), h("div", {}, out)))));
}

function trust() {
  scene.setMood("dim");
  const m = state.metrics;
  const card = (lbl, big, note, cls = "") => h("div", { class: "metric" }, h("div", { class: "lbl" }, lbl), h("div", { class: "big " + cls }, big), h("div", { class: "muted small" }, note));
  view.replaceChildren(h("div", {},
    block("Trust & transparency", "Tested before it was shown.", m ? `Measured ${m.generated_at} from real runs on synthetic data - not hand-typed claims.` : "Loading measurements…",
      m ? h("div", { class: "grid g4", style: "margin-top:26px" },
        card("Automated tests", `${m.tests.all.passed}`, `${m.tests.all.failed} failing · ${m.tests.acceptance.passed} acceptance tests`, "t-green"),
        card("End-to-end checks", `${m.e2e.passed}/${m.e2e.passed + m.e2e.failed}`, "every tool + the website driven like a user"),
        card("Fact-checker accuracy", `${m.reviewer.correct}/${m.reviewer.total}`, `known-answer test claims · ${m.reviewer.dangerous_caught}/${m.reviewer.dangerous_total} dangerous claims rejected`, "t-amber"),
        card("Language consistency", `${m.languages.identical_figures}/${m.languages.languages}`, `languages show identical figures (${m.languages.figures_checked} checked)`),
        card("Speed per run", `${(m.speed.median_ms / 1000).toFixed(2)} s`, `median of ${m.speed.runs} full runs · slowest ${m.speed.p95_ms} ms`),
        card("Cost per run", `₹${m.cost_per_run_inr}`, m.cost_note, "t-green"),
        card("AI model calls", "0", "rule-based: the same input always gives the same output"),
        card("Real money moved", "₹0", "virtual money only - by design")) : null),
    block("How we tested", "Each agent had to pass a test before joining the pipeline.", null, h("div", { class: "panel", style: "margin-top:26px" }, h("div", { class: "table-wrap" }, h("table", { class: "plain" },
      h("thead", {}, h("tr", {}, ["Agent", "Acceptance test it must pass"].map((x) => h("th", {}, x)))),
      h("tbody", {}, [
        ["01 Event Intelligence", "Repeat imports, corrections, bad timestamps, offline sources, no future information"],
        ["02 India Impact", "Reproduce a Fed decision, oil shock, false rumour, correction and quiet day"],
        ["03 Portfolio & Risk", "A watched stock has no weight in profit/loss; unknown exposure stays unknown"],
        ["04 Evidence Reviewer", "Reject a fake citation, a future-dated filing and a made-up confidence percentage"],
        ["05 Company & Fund", "An old fund factsheet cannot describe current exposure"],
        ["06 Technical", "Ignore unfinished price bars; tell a stock split from a crash"],
        ["07 IPO", "A corrected offer document replaces old terms; grey-market quotes never drive anything"],
        ["08 Assistant", "All four languages keep amounts, dates, warnings and sources; no order permission"],
        ["Paper trading", "Books always balance; no duplicate orders; a stop can gap; no overselling; backups restore"],
      ].map((r) => h("tr", {}, r.map((c) => h("td", {}, c))))))))),
    block("Honest limits", "What can go wrong.", null, h("div", { class: "grid g2", style: "margin-top:26px" },
      h("div", { class: "panel" }, h("h3", {}, "Mistakes it can make"), h("ul", { class: "ticks warn", style: "margin-top:12px" },
        h("li", {}, "The sector rules are untested ideas - a \"headwind\" may not hurt a company at all"),
        h("li", {}, "Rate decisions are read with keyword rules; unusual wording gives \"unknown\", not a guess"),
        h("li", {}, "Practice fills are modelled from daily prices; real trades can fill at different prices"),
        h("li", {}, "Hindi, Hinglish and Gujarati phrases were drafted without a native-speaker review"),
        h("li", {}, "It only knows what its sources published - missing news stays missing"))),
      h("div", { class: "panel" }, h("h3", {}, "Limitations & controls"), h("ul", { class: "ticks", style: "margin-top:12px" },
        h("li", {}, "This demo uses synthetic data only; the full app uses end-of-day (not live) prices"),
        h("li", {}, "Every claim passes the Evidence Reviewer; rejected ones are listed, never shown as fact"),
        h("li", {}, "Orders need human approval; a kill switch and size limits stop runaway trading"),
        h("li", {}, "Login required for the live demo, checked by the server with Supabase"),
        h("li", {}, "No bank, broker or Demat connection exists in the code at all"))))),
    block("Disclaimer", "Not financial advice.", null, h("div", { class: "disclaimer", style: "margin-top:20px" },
      "Zavix AI is a student project for education and practice. It does not give investment advice or recommendations, makes no price predictions, and does not place real orders. All demo data is synthetic. Always do your own research and consult a SEBI-registered adviser before investing real money."))));
}

function team() {
  scene.setMood("dim");
  const link = (label, url) => url ? h("a", { class: "btn ghost small", href: url, target: "_blank", rel: "noopener noreferrer" }, label) : h("span", { class: "btn ghost small", style: "opacity:.5" }, label + " (coming soon)");
  view.replaceChildren(h("div", {},
    block("Team & resources", SITE.teamName, `${SITE.course} · ${SITE.booth}`,
      h("div", { class: "grid g3", style: "margin-top:26px" }, SITE.members.map((m) => h("div", { class: "panel tight member" },
        h("div", { class: "avatar" }, m.name.split(" ").map((x) => x[0]).join("").slice(0, 2)), h("div", {}, h("strong", {}, m.name), h("div", { class: "muted small" }, m.role))))),
      h("div", { class: "grid g2", style: "margin-top:22px" },
        h("div", { class: "panel" }, h("h3", {}, "Resources"), h("div", { class: "btns", style: "margin-top:14px" },
          link("GitHub repository ↗", SITE.repo), link("Slides / poster ↗", SITE.slides),
          SITE.email ? h("a", { class: "btn ghost small", href: "mailto:" + SITE.email }, SITE.email) : h("span", { class: "btn ghost small", style: "opacity:.5" }, "Contact email (coming soon)"))),
        h("div", { class: "panel", style: "display:flex;gap:20px;align-items:center;flex-wrap:wrap" },
          h("div", { class: "qr" }, h("img", { src: "/qr.svg", alt: "QR code to open this website", width: "192", height: "192" })),
          h("div", {}, h("h3", {}, "Scan to open"), h("p", { class: "muted small" }, SITE.siteUrl || "This website")))))));
}

function authPage(kind) {
  scene.setMood("dim");
  const msg = h("div", { role: "status", "aria-live": "polite" });
  if (new URLSearchParams(location.search).has("error")) {
    msg.replaceChildren(h("div", { class: "notice err" },
      "Google sign-in could not finish. Please try again, or sign in with email."));
  }
  const email = h("input", { id: "account-email", type: "email", required: true, autocomplete: "email", placeholder: "you@example.com" });
  const password = h("input", { id: "account-password", type: "password", required: true, minlength: "8",
    autocomplete: kind === "login" ? "current-password" : "new-password", placeholder: "At least 8 characters" });
  const reveal = h("button", { type: "button", class: "reveal", "aria-label": "Show password", onclick: () => {
    const show = password.type === "password";
    password.type = show ? "text" : "password";
    reveal.textContent = show ? "Hide" : "Show";
    reveal.setAttribute("aria-label", (show ? "Hide" : "Show") + " password");
  } }, "Show");
  const secret = h("div", { class: "secret-field" }, password, reveal);
  const submit = h("button", { class: "btn", type: "submit" }, kind === "login" ? "Sign in" : "Create account");
  const form = h("form", { class: "auth-form", onsubmit: async e => {
    e.preventDefault();
    if (!state.sb) {
      msg.replaceChildren(h("div", { class: "notice err" }, "Sign in is not configured on this deployment yet."));
      return;
    }
    if (submit.disabled) return;
    submit.disabled = true;
    const caption = submit.textContent;
    submit.textContent = "Please wait…";
    try {
      const result = kind === "login"
        ? await state.sb.auth.signInWithPassword({ email: email.value.trim(), password: password.value })
        : await state.sb.auth.signUp({ email: email.value.trim(), password: password.value,
          options: { emailRedirectTo: callback } });
      if (result.error) throw result.error;
      if (kind === "signup" && !result.data.session) {
        msg.replaceChildren(h("div", { class: "notice ok" }, "Open the confirmation link in your email to enter your workspace."));
      } else if (result.data.session) {
        enterWorkspace(result.data.session);
      }
    } catch (error) {
      msg.replaceChildren(h("div", { class: "notice err" }, error.message || "Something went wrong."));
    } finally {
      submit.disabled = false;
      submit.textContent = caption;
    }
  } }, h("label", { for: "account-email" }, "Email address"), email,
  h("label", { for: "account-password" }, "Password"), secret, submit, msg);

  const google = h("button", { type: "button", class: "google-auth", onclick: async () => {
    if (!state.sb) {
      msg.replaceChildren(h("div", { class: "notice err" }, "Sign in is not configured on this deployment yet."));
      return;
    }
    google.disabled = true;
    try {
      const providers = await fetch(state.cfg.supabase_url + "/auth/v1/settings", {
        headers: { apikey: state.cfg.supabase_anon_key }, cache: "no-store",
      });
      if (providers.ok && (await providers.json()).external?.google === false) {
        throw new Error("Google sign-in is unavailable. Please continue with email.");
      }
      const { error } = await state.sb.auth.signInWithOAuth({
        provider: "google", options: { redirectTo: callback },
      });
      if (error) throw error;
    } catch (error) {
      msg.replaceChildren(h("div", { class: "notice err" }, error.message || "Google sign in could not start."));
      google.disabled = false;
    }
  } }, h("img", { src: "/google-g.svg", alt: "", width: "19", height: "19" }), "Continue with Google");

  const video = h("video", { class: "auth-film", autoplay: true, muted: true, loop: true,
    playsinline: true, preload: "metadata", poster: "/media/market-core-poster.jpg", "aria-hidden": "true" },
    h("source", { src: "/media/market-core.mp4", type: "video/mp4" }));
  const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)");
  if (reduceMotion.matches) video.removeAttribute("autoplay");
  const stage = h("section", { class: "auth-stage" }, video,
    h("div", { class: "auth-film-shade" }),
    h("a", { class: "join-brand", href: authOnly ? "/#/" : "#/" }, "Zavix", h("b", {}, ".AI")),
    h("div", { class: "auth-story" },
      h("span", { class: "story-kicker" }, "ZAVIX  /  MARKET INTELLIGENCE"),
      h("h2", {}, kind === "login" ? "The market moves." : "See the signal."),
      h("p", {}, kind === "login" ? "Your research workspace is ready when you are." :
        "Research Indian equities. Practise with virtual funds.")),
    h("div", { class: "film-caption" }, h("span", {}, h("i", {}), "MARKET FLOW"),
      h("b", {}, "Signals, connected")));
  const card = h("section", { class: "join-card" },
    h("div", { class: "card-kicker" }, kind === "login" ? "YOUR WORKSPACE" : "START WITH ZAVIX"),
    h("h1", {}, kind === "login" ? "Welcome back" : "Create your account"),
    h("p", {}, kind === "login" ? "Sign in to continue to your market workspace." :
      "Get access to the Zavix AI market sandbox."),
    google, h("div", { class: "email-rule" }, "or continue with email"), form,
    h("footer", {}, kind === "login"
      ? h("span", {}, "New to Zavix? ", h("a", { href: "#/signup" }, "Create account ↗"))
      : h("span", {}, "Already have an account? ", h("a", { href: "#/login" }, "Sign in ↗"))),
    h("div", { class: "account-footnote" }, "For the live sandbox · virtual money only"));
  view.replaceChildren(h("div", { class: "join-shell" }, stage, card));
  const motionChange = () => {
    if (reduceMotion.matches) video.pause();
    else video.play().catch(() => {});
  };
  reduceMotion.addEventListener("change", motionChange);
  let pointerFrame = 0;
  const onPointer = e => {
    if (e.pointerType !== "mouse" || reduceMotion.matches || pointerFrame) return;
    pointerFrame = requestAnimationFrame(() => {
      const rect = stage.getBoundingClientRect();
      const x = (e.clientX - rect.left) / rect.width - .5;
      const y = (e.clientY - rect.top) / rect.height - .5;
      stage.style.setProperty("--pointer-x", (-x * 3.5) + "deg");
      stage.style.setProperty("--pointer-y", (y * 2.7) + "deg");
      stage.style.setProperty("--depth-x", (-x * 10) + "px");
      stage.style.setProperty("--depth-y", (y * 8) + "px");
      pointerFrame = 0;
    });
  };
  const resetPointer = () => {
    for (const [name, value] of [["--pointer-x", "0deg"], ["--pointer-y", "0deg"],
      ["--depth-x", "0px"], ["--depth-y", "0px"]]) stage.style.setProperty(name, value);
  };
  view.querySelector(".join-shell").addEventListener("pointermove", onPointer);
  view.querySelector(".join-shell").addEventListener("pointerleave", resetPointer);
  if (!reduceMotion.matches) video.play().catch(() => {});
  releaseAuthVideo = () => {
    video.pause();
    reduceMotion.removeEventListener("change", motionChange);
    cancelAnimationFrame(pointerFrame);
  };
}

// ---------------------------------------------------------------- router
const ROUTES = { "": () => authPage("login"), how, demo, trust, team, login: () => authPage("login"), signup: () => authPage("signup") };
function route() {
  releaseAuthVideo?.();
  let key = location.hash.replace(/^#\/?/, "").split("?")[0];
  if (authOnly && !["login", "signup"].includes(key)) key = "login";
  const fn = ROUTES[key] || home;
  document.body.classList.toggle("dim", key !== "");
  document.querySelectorAll(".tabs a").forEach((a) => a.classList.toggle("on", a.getAttribute("href") === "#/" + key));
  fn();
  window.scrollTo({ top: 0 });
  view.focus({ preventScroll: true });
}

async function start() {
  $("#footTeam").textContent = `${SITE.teamName} · ${SITE.booth}`;
  await initAuth();
  if (entering) return;
  if (authOnly) {
    addEventListener("hashchange", route);
    if (!/^#\/(login|signup)$/.test(location.hash)) history.replaceState(null, "", "/login.html#/login");
    route();
    return;
  }
  state.recorded = await getJSON("/data/recorded_run.json").catch(() => null);
  getJSON("/data/metrics.json").then((m) => { state.metrics = m; if (location.hash === "#/trust") trust(); }).catch(() => {});
  addEventListener("hashchange", route);
  route();
}
start();
