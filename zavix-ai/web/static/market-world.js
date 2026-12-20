import { paintScene, scenes, ease } from "./scenes.js";

const byId = id => document.getElementById(id);
const world = byId("world");
const canvas = byId("marketScene");
const ctx = canvas.getContext("2d");
const intro = byId("intro");
const cinema = intro.querySelector("canvas").getContext("2d");
const reduced = matchMedia("(prefers-reduced-motion: reduce)");
const motion = byId("motion");
const replay = byId("replayIntro");
const pages = {
  stocks: 0, ipo: 0, funds: 1, etfs: 2, calendar: 4, trades: 3, changes: 1, companies: 4, uncertain: 2,
  market: 2, watchlist: 1, trade: 3, portfolio: 3, assistant: 5, lab: 4,
};
let scene = 0, view, angle = 0, tilt = 0, grab;
let visible = true, paused = reduced.matches;
let elapsed = 0, last = 0, frame = 0, start = 0;
let breadth, showBreadth = false, showTerrain = false;
const terrain = document.createElement("canvas");
terrain.id = "modalScene";
terrain.setAttribute("aria-hidden", "true");
byId("modal").prepend(terrain);

function fit(c) {
  const ratio = Math.min(devicePixelRatio, 1.75, 1920 / c.clientWidth);
  c.width = Math.max(1, Math.round(c.clientWidth * ratio));
  c.height = Math.max(1, Math.round(c.clientHeight * ratio));
}

function schedule() {
  if (!ctx || !cinema) return;
  if (!frame && !document.hidden && (intro.open || visible || showBreadth || showTerrain)) frame = requestAnimationFrame(draw);
}

function draw(now) {
  frame = 0;
  if (!intro.open && !visible && !showBreadth && !showTerrain) return;
  if (!paused && !grab) elapsed += Math.max(0, Math.min(60, now - last)) / 1000;
  last = now;
  if (intro.open) {
    const u = Math.max(0, Math.min(1, (now - start) / 3900));
    const land = ease((u - .74) / .26);
    paintScene(cinema, 0, elapsed, 0, 0, u);
    intro.style.setProperty("--progress", u);
    intro.style.setProperty("--fade", 1 - ease((land - .37) / .63));
    intro.style.setProperty("--signature", 1 - ease((u - .42) / .16));
    if (land > 0) {
      const rect = canvas.getBoundingClientRect();
      const dx = rect.left + rect.width / 2 - innerWidth / 2;
      const dy = rect.top + rect.height / 2 - innerHeight / 2;
      const scale = Math.min(rect.width / 16.6, rect.height / 10.3) / Math.min(innerWidth / 16.6, innerHeight / 10.3);
      cinema.canvas.style.transform = `translate(${dx * land}px, ${dy * land}px) scale(${1 + (scale - 1) * land})`;
    }
    if (u >= 1) finish();
  } else if (showTerrain) {
    paintScene(terrain.getContext("2d"), 2, elapsed, 0, 0);
  } else {
    if (visible) paintScene(ctx, scene, elapsed, angle, tilt);
    if (showBreadth) paintScene(breadth.getContext("2d"), 1, elapsed, 0, 0);
  }
  if (intro.open || (!paused && !grab)) schedule();
}

function play() {
  if (intro.open) return;
  window.scrollTo(0, 0);
  cinema.canvas.style.transform = "";
  intro.style.setProperty("--fade", 1);
  intro.style.setProperty("--signature", 1);
  intro.style.setProperty("--progress", 0);
  intro.showModal();
  fit(cinema.canvas);
  start = performance.now();
  schedule();
}

function finish() {
  if (!intro.open) return;
  intro.close();
  // Release the full-screen backing store between plays.
  cinema.canvas.width = 1;
  paintScene(ctx, scene, elapsed, angle, tilt);
  schedule();
}

const selectors = scenes.map(([name], i) => {
  const button = document.createElement("button");
  button.setAttribute("aria-label", name);
  button.title = name;
  button.addEventListener("click", () => select(i));
  byId("sceneList").append(button);
  return button;
});

function select(i) {
  const next = (i + scenes.length) % scenes.length;
  if (scene !== next && !paused && !intro.open) {
    canvas.animate([{ opacity: .18, transform: "perspective(780px) rotateY(-12deg) scale(.9)" },
      { opacity: 1, transform: "none" }], { duration: 530, easing: "ease-out" });
  }
  scene = next;
  angle = tilt = 0;
  selectors.forEach((button, j) => button.setAttribute("aria-pressed", String(j === scene)));
  byId("quotes").hidden = scene !== 0;
  canvas.title = scenes[scene][0] + " · drag to rotate";
  schedule();
}

function setPaused(value) {
  paused = value;
  motion.textContent = paused ? "▶" : "Ⅱ";
  motion.title = (paused ? "Play" : "Pause") + " 3D animation";
  motion.setAttribute("aria-label", motion.title);
  schedule();
}

document.addEventListener("market-view", ({ detail }) => {
  if (breadth) {
    sizes.unobserve(breadth);
    visibility.unobserve(breadth);
  }
  showBreadth = false;
  breadth = byId("breadthScene");
  if (breadth) {
    sizes.observe(breadth);
    visibility.observe(breadth);
  }
  if (view === detail) return;
  view = detail;
  select(pages[view] ?? 0);
});
byId("nextScene").addEventListener("click", () => select(scene + 1));
byId("prevScene").addEventListener("click", () => select(scene - 1));
motion.addEventListener("click", () => setPaused(!paused));
byId("skipIntro").addEventListener("click", finish);
intro.addEventListener("cancel", e => { e.preventDefault(); finish(); });
replay.addEventListener("click", play);
canvas.addEventListener("pointerdown", e => {
  canvas.setPointerCapture(e.pointerId);
  grab = { x: e.clientX, y: e.clientY, angle, tilt };
});
canvas.addEventListener("pointermove", e => {
  if (!grab) return;
  angle = grab.angle - (e.clientX - grab.x) * .009;
  tilt = Math.min(.32, Math.max(-.16, grab.tilt + (e.clientY - grab.y) * .004));
  schedule();
});
canvas.addEventListener("lostpointercapture", () => { grab = null; schedule(); });
document.addEventListener("visibilitychange", schedule);
reduced.addEventListener("change", () => {
  if (reduced.matches) finish();
  setPaused(reduced.matches);
});
const sizes = new ResizeObserver(entries => {
  for (const { target } of entries) {
    if (target === world) {
      fit(canvas);
      if (intro.open) fit(cinema.canvas);
    } else fit(target);
  }
  schedule();
});
const visibility = new IntersectionObserver(entries => {
  for (const { target, isIntersecting } of entries) {
    if (target === world) visible = isIntersecting;
    if (target === breadth) showBreadth = isIntersecting;
    if (target === terrain) showTerrain = isIntersecting;
  }
  schedule();
});
for (const surface of [world, terrain]) {
  sizes.observe(surface);
  visibility.observe(surface);
}

if (ctx && cinema) {
  world.hidden = replay.hidden = false;
  fit(canvas);
  select(0);
  setPaused(paused);
  if (!paused) play();
}
