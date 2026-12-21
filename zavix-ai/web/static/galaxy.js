// Stock Market Galaxy: an optional 3D navigation layer shown after the intro.
// It never changes the intro or the pages. Choosing a planet clicks the matching
// existing nav button, so the app's own navigation runs exactly as before.
// Turn it off with <html data-galaxy="off"> or ?galaxy=0.
import { planets } from "./galaxy-config.js";

const byId = id => document.getElementById(id);
const intro = byId("intro");
const off = document.documentElement.dataset.galaxy === "off" || new URLSearchParams(location.search).get("galaxy") === "0";
const reduced = matchMedia("(prefers-reduced-motion: reduce)");

const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
const easeIO = t => { t = clamp(t); return t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; };
const rgb = hex => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16)).join(",");
const el = (tag, attrs = {}, ...kids) => {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) k === "class" ? node.className = v : node.setAttribute(k, v);
  node.append(...kids);
  return node;
};

// Seeded random numbers keep the galaxy identical on every visit.
let seed = 9;
const rand = () => (seed = (seed * 9301 + 49297) % 233280) / 233280;
const lite = innerWidth < 700 || (navigator.hardwareConcurrency || 8) <= 4;
const dust = Array.from({ length: lite ? 1100 : 2400 }, (_, i) => {
  const t = rand() * 6.5, arm = i % 3;
  return { r: 3 + t * 4.6, a: arm * 2.094 + t * 1.05 + (rand() - .5) * .6, y: (rand() - .5) * 1.4, up: rand() > .38, s: rand() };
});
const ribbons = Array.from({ length: 5 }, (_, i) => ({ y: 1 + i * 2.5, z: 30 + i * 6, ph: rand() * 6, col: i % 2 ? "74,168,255" : "126,240,176" }));
const streaks = Array.from({ length: lite ? 380 : 700 }, () => ({ x: (rand() - .5) * 80, y: (rand() - .5) * 46, z: rand() * 200, up: rand() > .35 }));
planets.forEach((p, i) => { p.a0 = i * .9 + .4; });

// ---------- DOM ----------
const canvas = el("canvas", { "aria-hidden": "true" });
const ctx = canvas.getContext("2d");
const tipName = el("strong"), tipNote = el("small");
const tip = el("div", { class: "galaxy-tip", "aria-hidden": "true" }, tipName, tipNote, el("em", {}, "Click to travel"));
const status = el("span", { class: "galaxy-status" });
const travelName = el("div", { class: "galaxy-travel-name" });
const travelSub = el("div", { class: "galaxy-travel-sub" });
const travel = el("div", { class: "galaxy-travel", "aria-live": "polite" }, el("div", { class: "galaxy-travel-kicker" }, "TRAVEL THE MARKET"), travelName, travelSub);
const flash = el("div", { class: "galaxy-flash" });
const close = el("button", { class: "galaxy-close", type: "button" }, "Skip to workspace ✕");
const list = el("nav", { class: "galaxy-planets", "aria-label": "Workspace planets" });
const buttons = planets.map((p, i) => {
  const b = el("button", { type: "button", "aria-label": "Open " + p.name }, el("span", {}, p.name));
  b.addEventListener("pointerenter", () => { hovered = i; schedule(); });
  b.addEventListener("pointerleave", () => { if (hovered === i) hovered = -1; schedule(); });
  b.addEventListener("focus", () => { if (b.matches(":focus-visible")) { hovered = i; schedule(); } });
  b.addEventListener("blur", () => { if (hovered === i) hovered = -1; });
  b.addEventListener("click", e => { e.stopPropagation(); travelTo(i); });
  list.append(b);
  return b;
});
const root = el("div", { id: "galaxy", class: "galaxy", tabindex: "-1", role: "dialog", "aria-modal": "true", "aria-label": "Stock market galaxy", hidden: "" },
  canvas,
  el("div", { class: "galaxy-brand" }, el("b", {}, "Zavix", el("span", {}, ".AI")), el("small", {}, "// Stock market galaxy")),
  el("div", { class: "galaxy-top-right" }, status, close),
  list, tip, travel, flash,
  el("div", { class: "galaxy-hint" }, "Choose a world · select a planet to travel"));

// ---------- state ----------
let open = false, hovered = -1, chosen = -1, travelStart = 0, raf = 0, t0 = 0, last = 0, clock = 0;
let W = 1, H = 1, dpr = 1, pointer = { x: 0, y: 0 };
const cam = { x: 0, y: 9, z: -34, pitch: -.26, f: 760, cx: 0, cy: 0, depth: 1 };
let planetBoost = 1;

function project(px, py, pz) {
  let X = px - cam.x, Y = py - cam.y, Z = pz - cam.z;
  const c = Math.cos(cam.pitch), s = Math.sin(cam.pitch);
  [Y, Z] = [Y * c - Z * s, Y * s + Z * c];
  if (Z < .3) return null;
  const f = cam.f / Z;
  return [cam.cx + X * f, cam.cy - Y * f, Z, f];
}

function resize() {
  W = innerWidth; H = innerHeight;
  dpr = Math.min(devicePixelRatio || 1, 2);
  canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr);
  canvas.style.width = W + "px"; canvas.style.height = H + "px";
  const portrait = H > W * 1.1;
  // Fit the outermost orbit inside the screen; look further down on tall screens.
  // On tall phone screens the orbits are stretched front-to-back and seen from higher up,
  // so the planets spread over the screen instead of sitting in a thin band.
  cam.basePitch = portrait ? -.9 : -.26;
  cam.baseY = portrait ? 30 : 9;
  cam.depth = portrait ? 2.6 : 1;
  cam.f = Math.min(W * .44 * 34 / 24.5, H * 1.05);
  cam.cx = W / 2; cam.cy = H * (portrait ? .5 : .52);
  planetBoost = clamp(760 / cam.f, 1, H < 500 ? 1.3 : 2.6);
}

// ---------- drawing ----------
function drawPlanet(p, at, T, alpha, hover, scale = 1) {
  const r = p.radius * at[3] * planetBoost * scale;
  if (r < 1) return;
  const [x, y] = at, c = rgb(p.color);
  ctx.globalAlpha = alpha;
  const glow = ctx.createRadialGradient(x, y, r * .8, x, y, r * (hover ? 2.3 : 1.7));
  glow.addColorStop(0, `rgba(${c},.45)`); glow.addColorStop(1, `rgba(${c},0)`);
  ctx.fillStyle = glow; ctx.beginPath(); ctx.arc(x, y, r * 2.3, 0, 7); ctx.fill();
  const ring = (rx, ry, rot, w, col, back) => {
    ctx.strokeStyle = col; ctx.lineWidth = w; ctx.beginPath();
    ctx.ellipse(x, y, rx, ry, rot, back ? Math.PI : 0, back ? 2 * Math.PI : Math.PI); ctx.stroke();
  };
  const slices = (back) => ["#ffd27a", "#7ef0b0", "#4aa8ff", "#b49bff", "#ff8a7a"].forEach((col, k) => {
    ctx.strokeStyle = col; ctx.lineWidth = r * .12; ctx.beginPath();
    const s = (back ? Math.PI : 0) + k * .62; ctx.ellipse(x, y, r * 1.9, r * .45, -.2, s, s + .56); ctx.stroke();
  });
  if (p.style === "twin") { ring(r * 1.9, r * .42, -.3, 2, "rgba(255,138,122,.8)", 1); ring(r * 2.3, r * .5, .25, 2, "rgba(126,240,176,.8)", 1); }
  if (p.style === "pie") slices(true);
  const body = ctx.createRadialGradient(x - r * .4, y - r * .45, r * .08, x, y, r);
  body.addColorStop(0, p.color); body.addColorStop(.5, p.dark); body.addColorStop(1, "#020406");
  ctx.fillStyle = body; ctx.beginPath(); ctx.arc(x, y, r, 0, 7); ctx.fill();
  // Surface detail tied to what each section does.
  ctx.save(); ctx.beginPath(); ctx.arc(x, y, r, 0, 7); ctx.clip();
  ctx.strokeStyle = `rgba(${c},.55)`; ctx.fillStyle = `rgba(${c},.6)`; ctx.lineWidth = Math.max(1, r * .025);
  const rot = T * .4;
  if (p.style === "grid") for (let k = -3; k <= 3; k++) {
    ctx.beginPath(); ctx.ellipse(x, y, r * Math.abs(Math.cos(k * .45 + rot % .45)), r, 0, 0, 7); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(x - r, y + k * r * .28); ctx.lineTo(x + r, y + k * r * .28); ctx.stroke();
  }
  if (p.style === "candles") for (let k = 0; k < 14; k++) {
    const u = ((k / 14 + rot * .08) % 1) * 2 - 1, h = r * (.15 + .35 * Math.abs(Math.sin(k * 1.7)));
    ctx.fillStyle = Math.sin(k * 2.3) > -.2 ? "rgba(126,240,176,.85)" : "rgba(255,110,110,.85)";
    ctx.fillRect(x + u * r - r * .035, y - h / 2 + Math.sin(k) * r * .25, r * .07, h);
  }
  if (p.style === "radar") {
    for (let k = 1; k < 4; k++) { ctx.beginPath(); ctx.arc(x, y, r * k / 3.2, 0, 7); ctx.stroke(); }
    if (ctx.createConicGradient) {
      const sweep = ctx.createConicGradient(T * 2, x, y);
      sweep.addColorStop(0, `rgba(${c},.55)`); sweep.addColorStop(.15, `rgba(${c},0)`);
      ctx.fillStyle = sweep; ctx.fillRect(x - r, y - r, r * 2, r * 2);
    }
  }
  if (p.style === "pie") for (let k = 0; k < 4; k++) {
    ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x + Math.cos(k * 1.57 + rot) * r, y + Math.sin(k * 1.57 + rot) * r * .6); ctx.stroke();
  }
  if (p.style === "twin") [[-.2, `rgba(${c},.55)`, 0], [.2, "rgba(126,240,176,.6)", 1]].forEach(([dy, col, ph]) => {
    ctx.strokeStyle = col; ctx.beginPath();
    for (let k = 0; k <= 40; k++) { const u = k / 40; ctx.lineTo(x - r + u * 2 * r, y + Math.sin(u * 12 + T * 3 + ph) * r * .12 + dy * r); }
    ctx.stroke();
  });
  if (p.style === "neural") {
    const nodes = Array.from({ length: 9 }, (_, k) => [x + Math.cos(k * 2.4 + rot) * r * .7 * ((k % 3 + 1) / 3), y + Math.sin(k * 1.9 + rot) * r * .6 * ((k % 3 + 1) / 3)]);
    nodes.forEach((a, i) => nodes.forEach((b, j) => { if (j > i && (i + j) % 3 === 0) { ctx.beginPath(); ctx.moveTo(...a); ctx.lineTo(...b); ctx.stroke(); } }));
    nodes.forEach(n => { ctx.beginPath(); ctx.arc(n[0], n[1], r * .05, 0, 7); ctx.fill(); });
  }
  if (p.style === "hex") {
    const s = r * .22, shift = (rot * 20) % (s * 1.75);
    for (let i = -5; i <= 5; i++) for (let j = -5; j <= 5; j++) {
      const hx = x + i * s * 1.75 + (j % 2) * s * .87 + shift, hy = y + j * s * 1.5;
      ctx.beginPath();
      for (let k = 0; k < 6; k++) { const a = k * 1.047 + .52; ctx.lineTo(hx + Math.cos(a) * s * .8, hy + Math.sin(a) * s * .8); }
      ctx.closePath(); ctx.stroke();
    }
  }
  ctx.restore();
  const shade = ctx.createRadialGradient(x + r * .5, y + r * .5, r * .2, x, y, r * 1.05);
  shade.addColorStop(0, "rgba(0,0,0,.55)"); shade.addColorStop(.6, "rgba(0,0,0,0)");
  ctx.fillStyle = shade; ctx.beginPath(); ctx.arc(x, y, r, 0, 7); ctx.fill();
  if (p.style === "twin") { ring(r * 1.9, r * .42, -.3, 2, "rgba(255,138,122,.9)", 0); ring(r * 2.3, r * .5, .25, 2, "rgba(126,240,176,.9)", 0); }
  if (p.style === "pie") slices(false);
  if (p.style === "candles") { ctx.strokeStyle = `rgba(${c},.7)`; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.ellipse(x, y, r * 1.8, r * .4, .15, 0, Math.PI); ctx.stroke(); }
  if (hover) {
    ctx.strokeStyle = `rgba(${c},${.6 + .4 * Math.sin(T * 6)})`; ctx.lineWidth = 1.5; ctx.setLineDash([4, 4]);
    ctx.beginPath(); ctx.arc(x, y, r * 1.45, 0, 7); ctx.stroke(); ctx.setLineDash([]);
  }
  ctx.globalAlpha = 1;
  return r;
}

function frame(now) {
  raf = 0;
  if (!open) return;
  const still = reduced.matches;
  const T = still ? 4 : (now - t0) / 1000;
  const dt = Math.min(.05, (now - last) / 1000); last = now;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.fillStyle = "#020406"; ctx.fillRect(0, 0, W, H);
  const neb = ctx.createRadialGradient(W * .55, H * .45, 20, W * .5, H * .5, Math.max(W, H) * .6);
  neb.addColorStop(0, "rgba(30,80,70,.35)"); neb.addColorStop(.45, "rgba(50,40,110,.16)"); neb.addColorStop(1, "rgba(0,0,0,0)");
  ctx.fillStyle = neb; ctx.fillRect(0, 0, W, H);

  const k = chosen >= 0 && !still ? (now - travelStart) / 1000 : 0;
  const focus = chosen >= 0 ? (still ? 1 : easeIO(k / 1.2)) : 0;
  const warp = still ? 0 : clamp((k - 1.2) / 2);
  const fade = 1 - focus;
  // Gentle parallax from the pointer, eased so it never jumps.
  cam.x += ((pointer.x * 2.2) - cam.x) * Math.min(1, dt * 3);
  cam.y = cam.baseY - focus * 2 + pointer.y * -1.2;
  cam.z = -34 + focus * 6 + (still ? 0 : Math.sin(T * .2));
  cam.pitch = cam.basePitch + focus * .08;

  const spin = T * .035;
  for (const d of dust) {
    const a = d.a + spin, p = project(Math.cos(a) * d.r, d.y - 1.5, Math.sin(a) * d.r * cam.depth);
    if (!p) continue;
    const s = Math.max(.7, p[3] * .045);
    ctx.fillStyle = d.up ? `rgba(126,240,176,${(.2 + d.s * .55) * (.35 + fade * .65)})` : `rgba(255,120,120,${(.18 + d.s * .5) * (.35 + fade * .65)})`;
    ctx.fillRect(p[0], p[1], s, s * (d.up ? 2.6 : 1.7));
  }
  for (const rb of ribbons) {
    ctx.strokeStyle = `rgba(${rb.col},${.22 * fade})`; ctx.lineWidth = 1.4; ctx.beginPath();
    for (let i = 0; i <= 60; i++) {
      const p = project(-40 + i * 80 / 60, rb.y + Math.sin(i * .25 + T * .4 + rb.ph) * 1.5 + Math.sin(i * .07) * 2, rb.z);
      if (p) i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1]);
    }
    ctx.stroke();
  }
  for (let i = 0; i < 26; i++) {
    const a = i * .24 + T * .02, rr = 27 + (i % 4) * 2;
    const p = project(Math.cos(a) * rr, 3 + Math.sin(i * 1.7 + T * .5) * 2, Math.sin(a) * rr * .6 + 8);
    if (!p) continue;
    const h = p[3] * (.8 + Math.abs(Math.sin(i)) * 1.2);
    ctx.globalAlpha = .75 * fade; ctx.fillStyle = Math.sin(i * 2.1) > -.3 ? "#7ef0b0" : "#ff6e6e";
    ctx.shadowColor = ctx.fillStyle; ctx.shadowBlur = lite ? 0 : 12;
    ctx.fillRect(p[0] - p[3] * .12, p[1] - h / 2, p[3] * .24, h); ctx.fillRect(p[0] - .5, p[1] - h * .8, 1, h * 1.6);
    ctx.shadowBlur = 0; ctx.globalAlpha = 1;
  }
  const core = project(0, 0, 0);
  if (core) {
    const cr = core[3] * 2.2 * Math.min(planetBoost, 1.6);
    const g = ctx.createRadialGradient(core[0], core[1], 0, core[0], core[1], cr * 3);
    g.addColorStop(0, `rgba(235,255,245,${fade})`); g.addColorStop(.18, `rgba(126,240,176,${.8 * fade})`); g.addColorStop(1, "rgba(126,240,176,0)");
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(core[0], core[1], cr * 3, 0, 7); ctx.fill();
  }
  for (const p of planets) {
    ctx.strokeStyle = `rgba(255,255,255,${.07 * fade})`; ctx.lineWidth = 1; ctx.beginPath();
    for (let i = 0; i <= 80; i++) {
      const a = i / 80 * Math.PI * 2, q = project(Math.cos(a) * p.orbit, 0, Math.sin(a) * p.orbit * .62 * cam.depth);
      if (q) i ? ctx.lineTo(q[0], q[1]) : ctx.moveTo(q[0], q[1]);
    }
    ctx.stroke();
  }
  const pos = planets.map((p, i) => {
    const a = p.a0 + T * p.speed;
    return project(Math.cos(a) * p.orbit, Math.sin(a * 1.3 + i) * .8, Math.sin(a) * p.orbit * .62 * cam.depth);
  });
  const order = pos.map((q, i) => [i, q]).filter(o => o[1]).sort((a, b) => b[1][2] - a[1][2]);
  ctx.font = `600 ${W < 600 ? 12 : 14}px Inter, "Segoe UI", system-ui, sans-serif`; ctx.textAlign = "center";
  for (const [i, q] of order) {
    if (i === chosen) continue;
    const r = drawPlanet(planets[i], q, T, fade, i === hovered);
    const b = buttons[i], size = Math.max(48, (r || 0) * 2.6);
    Object.assign(b.style, { left: q[0] - size / 2 + "px", top: q[1] - size / 2 + "px", width: size + "px", height: size + "px" });
    if (r > 5 && fade > .05) { ctx.globalAlpha = fade; ctx.fillStyle = "#eaf3ef"; ctx.fillText(planets[i].name, q[0], q[1] + r + 18); ctx.globalAlpha = 1; }
  }
  ctx.textAlign = "left";
  if (chosen >= 0 && pos[chosen]) {
    const q = pos[chosen], tx = q[0] + (W / 2 - q[0]) * focus, ty = q[1] + (H / 2 - q[1]) * focus;
    const grow = 1 + focus * 3.2 + warp * 6 * (W < 600 ? .6 : 1);
    drawPlanet(planets[chosen], [tx, ty, q[2], q[3]], T, 1 - clamp((warp - .35) / .25), false, grow);
  }
  // Tooltip follows the hovered planet.
  if (hovered >= 0 && chosen < 0 && pos[hovered]) {
    const q = pos[hovered], right = q[0] + 260 < W;
    const left = clamp(right ? q[0] + 36 : q[0] - 236, 8, W - 228);
    tip.style.transform = `translate(${left}px, ${clamp(q[1] - 90, 70, H - 120)}px)`;
    tipName.textContent = planets[hovered].name; tipNote.textContent = note(planets[hovered]);
    tip.classList.add("on");
  } else tip.classList.remove("on");
  // Hyperspace: candlestick streaks rushing past.
  if (warp > 0) {
    const travelled = Math.pow(warp, 1.6) * 190, scale = Math.min(W, H) / 720;
    for (const s of streaks) {
      let z = (s.z - travelled) % 200; if (z < 0) z += 200;
      const f = 520 * scale / (z + 2), f2 = 520 * scale / (z + 3 + 6 * warp);
      const a = clamp(1 - z / 200) * clamp(warp * 3) * (1 - clamp((warp - .85) / .15));
      ctx.strokeStyle = s.up ? `rgba(126,240,176,${a})` : `rgba(255,110,110,${a * .8})`;
      ctx.lineWidth = Math.max(1, f * .06); ctx.beginPath();
      ctx.moveTo(W / 2 + s.x * f, H / 2 + s.y * f); ctx.lineTo(W / 2 + s.x * f2, H / 2 + s.y * f2); ctx.stroke();
    }
  }
  if (chosen >= 0 && !still) {
    travel.style.opacity = clamp((k - 1.2) / .4) * (1 - clamp((k - 3.0) / .3));
    flash.style.opacity = clamp((k - 3.1) / .2) * (1 - clamp((k - 3.5) / .3));
    if (k >= 3.3) arrive();
  }
  root.style.setProperty("--chrome", fade);
  if (!still || chosen >= 0) schedule();
}

function schedule() { if (!raf && open && !document.hidden) raf = requestAnimationFrame(frame); }

function note(p) {
  if (p.page === "portfolio") {
    const value = byId("kpiValue")?.textContent.trim();
    if (value && value !== "—" && !document.body.classList.contains("privacy")) return "Priced value " + value;
  }
  return p.note;
}

function updateStatus() {
  const mode = byId("modeLabel")?.textContent.trim();
  const time = byId("istTime")?.textContent.trim();
  status.textContent = [mode && mode !== "LOADING" ? mode : "", time ? time + " IST" : ""].filter(Boolean).join(" · ");
}

function show(fromBack = false) {
  if (off || open) return;
  open = true; chosen = -1; hovered = -1;
  root.hidden = false; root.classList.remove("leaving");
  travel.style.opacity = 0; flash.style.opacity = 0;
  document.documentElement.classList.add("galaxy-open");
  resize(); updateStatus(); clock = setInterval(updateStatus, 1000);
  t0 = last = performance.now();
  if (!fromBack) history.replaceState({ ...(history.state || {}), zavix: "galaxy" }, "");
  requestAnimationFrame(() => root.focus({ preventScroll: true }));
  schedule();
}

function hide() {
  open = false; chosen = -1;
  clearInterval(clock);
  cancelAnimationFrame(raf); raf = 0;
  document.documentElement.classList.remove("galaxy-open");
  root.classList.add("leaving");
  setTimeout(() => { if (!open) { root.hidden = true; canvas.width = canvas.height = 1; } }, reduced.matches ? 0 : 450);
}

function travelTo(i) {
  if (chosen >= 0) return arrive();  // A second click skips the transition.
  chosen = i; hovered = -1; travelStart = performance.now();
  travelName.textContent = planets[i].name; travelSub.textContent = planets[i].subtitle;
  if (reduced.matches) return arrive();
  schedule();
}

function arrive() {
  if (chosen < 0) return;
  const page = planets[chosen].page;
  history.pushState({ zavix: "page", page }, "");
  hide();
  // Use the existing nav button so the app's own navigation handler runs.
  document.querySelector(`.nav-link[data-page="${page}"]`)?.click();
}

function leave() {
  history.pushState({ zavix: "page" }, "");
  hide();
}

if (!off) {
  document.body.append(root);
  close.addEventListener("click", leave);
  root.addEventListener("click", e => { if (chosen >= 0 && e.target === root.querySelector("canvas")) arrive(); });
  root.addEventListener("keydown", e => {
    if (e.key === "Escape") { e.preventDefault(); chosen >= 0 ? arrive() : leave(); }
    if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
      const i = buttons.indexOf(document.activeElement), d = e.key === "ArrowRight" ? 1 : -1;
      buttons[(i + d + buttons.length) % buttons.length].focus();
    }
  });
  root.addEventListener("pointermove", e => {
    if (e.pointerType !== "mouse") return;
    pointer = { x: e.clientX / W - .5, y: e.clientY / H - .5 };
  });
  addEventListener("resize", () => { if (open) { resize(); schedule(); } });
  document.addEventListener("visibilitychange", schedule);
  reduced.addEventListener("change", schedule);
  addEventListener("popstate", e => { if (e.state?.zavix === "galaxy") show(true); else if (open) hide(); });

  // Start right after the existing intro closes (finished, skipped or Escape).
  intro?.addEventListener("close", () => show());
  // With reduced motion the intro does not play, so show the still galaxy instead.
  if (reduced.matches) addEventListener("load", () => show());

  // A small button to reopen the galaxy, beside "Replay intro".
  const again = el("button", { id: "openGalaxy", class: "galaxy-reopen", type: "button" }, "Galaxy view");
  again.addEventListener("click", () => show());
  byId("replayIntro")?.after(again);
}
