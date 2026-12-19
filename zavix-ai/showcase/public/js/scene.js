// The 3D pipeline: every node is a real stage of Zavix AI, every beam a real connection (same list as the backend).
import * as THREE from "../vendor/three.module.min.js";

export const NODES = {
  "01": { label: "Event Intelligence", color: 0x60a5fa, pos: [-6.4, 1.4, 0.2] },
  "02": { label: "India Impact", color: 0x38bdf8, pos: [-4.3, -0.7, 1.1] },
  "05": { label: "Company & Fund", color: 0xa78bfa, pos: [-1.7, 2.3, -1.0] },
  "06": { label: "Technical", color: 0xc084fc, pos: [-1.5, 0.0, 1.4] },
  "07": { label: "IPO", color: 0xe879f9, pos: [-1.7, -2.3, -0.6] },
  "04": { label: "Evidence Reviewer", color: 0xfbbf24, pos: [1.2, 0.1, 0.0] },
  "03": { label: "Portfolio & Risk", color: 0x34d399, pos: [3.3, 1.7, 0.9] },
  "08": { label: "Assistant", color: 0x2dd4bf, pos: [4.9, -0.7, -0.5] },
  H: { label: "You approve", color: 0xfb7185, pos: [6.5, 1.0, 0.6] },
  P: { label: "Virtual trade", color: 0x4ade80, pos: [7.9, -0.9, 0.0] },
};
export const EDGES = [["01", "02"], ["01", "04"], ["02", "04"], ["05", "04"], ["06", "04"], ["07", "04"], ["04", "03"],
  ["05", "03"], ["03", "08"], ["04", "08"], ["08", "H"], ["H", "P"]];

function glowTexture() {
  const c = document.createElement("canvas");
  c.width = c.height = 128;
  const g = c.getContext("2d");
  const r = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  r.addColorStop(0, "rgba(255,255,255,1)");
  r.addColorStop(0.25, "rgba(255,255,255,0.45)");
  r.addColorStop(1, "rgba(255,255,255,0)");
  g.fillStyle = r;
  g.fillRect(0, 0, 128, 128);
  return new THREE.CanvasTexture(c);
}

function labelSprite(code, text) {
  const c = document.createElement("canvas");
  c.width = 512; c.height = 128;
  const g = c.getContext("2d");
  g.font = "600 44px ui-sans-serif, system-ui, Segoe UI, sans-serif";
  g.fillStyle = "rgba(226,232,240,0.95)";
  g.textAlign = "center";
  g.fillText(text, 256, 60);
  g.font = "500 30px ui-monospace, Consolas, monospace";
  g.fillStyle = "rgba(148,163,184,0.9)";
  g.fillText(code.length < 3 && /\d/.test(code) ? "AGENT " + code : "STAGE", 256, 104);
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: new THREE.CanvasTexture(c), transparent: true, depthWrite: false }));
  s.scale.set(2.6, 0.65, 1);
  return s;
}

export function initScene(canvas) {
  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: "low-power" });
  } catch {
    canvas.classList.add("no-webgl");
    return { setState() {}, reset() {}, setMood() {} };
  }
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5));
  const scene = new THREE.Scene();
  scene.fog = new THREE.FogExp2(0x05070b, 0.045);
  const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 100);
  camera.position.set(0.8, 0.4, 15);

  scene.add(new THREE.AmbientLight(0x8899aa, 0.55));
  const key = new THREE.PointLight(0x9fe8ff, 60, 40); key.position.set(-4, 6, 8); scene.add(key);
  const rim = new THREE.PointLight(0x34d399, 40, 40); rim.position.set(6, -5, 4); scene.add(rim);

  const world = new THREE.Group();
  scene.add(world);
  const halo = glowTexture();
  const nodes = {};
  for (const [code, n] of Object.entries(NODES)) {
    const g = new THREE.Group();
    g.position.set(...n.pos);
    const core = new THREE.Mesh(new THREE.IcosahedronGeometry(0.46, 1),
      new THREE.MeshStandardMaterial({ color: n.color, emissive: n.color, emissiveIntensity: 0.35, metalness: 0.3,
        roughness: 0.25, flatShading: true, transparent: true, opacity: 0.95 }));
    const shell = new THREE.Mesh(new THREE.IcosahedronGeometry(0.78, 1),
      new THREE.MeshBasicMaterial({ color: n.color, wireframe: true, transparent: true, opacity: 0.18 }));
    const glow = new THREE.Sprite(new THREE.SpriteMaterial({ map: halo, color: n.color, transparent: true, opacity: 0.35,
      blending: THREE.AdditiveBlending, depthWrite: false }));
    glow.scale.set(3, 3, 1);
    const label = labelSprite(code, n.label);
    label.position.set(0, -1.15, 0);
    g.add(glow, core, shell, label);
    world.add(g);
    nodes[code] = { group: g, core, shell, glow, base: n.color, state: "idle", phase: Math.random() * 6 };
  }

  // beams with travelling particles
  const beams = EDGES.map(([a, b]) => {
    const pa = new THREE.Vector3(...NODES[a].pos), pb = new THREE.Vector3(...NODES[b].pos);
    const mid = pa.clone().lerp(pb, 0.5).add(new THREE.Vector3(0, 0.6, 0.8));
    const curve = new THREE.QuadraticBezierCurve3(pa, mid, pb);
    const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints(curve.getPoints(40)),
      new THREE.LineBasicMaterial({ color: 0x64748b, transparent: true, opacity: 0.28 }));
    world.add(line);
    const count = 6;
    const pos = new Float32Array(count * 3);
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    const pts = new THREE.Points(geo, new THREE.PointsMaterial({ color: NODES[a].color, size: 0.13, map: halo,
      transparent: true, opacity: 0.8, blending: THREE.AdditiveBlending, depthWrite: false }));
    world.add(pts);
    return { a, b, curve, line, pts, pos, count, offset: Math.random(), boost: 0 };
  });

  // star dust
  const dust = new Float32Array(900 * 3);
  for (let i = 0; i < dust.length; i++) dust[i] = (Math.random() - 0.5) * (i % 3 === 2 ? 30 : 46);
  const dg = new THREE.BufferGeometry();
  dg.setAttribute("position", new THREE.BufferAttribute(dust, 3));
  scene.add(new THREE.Points(dg, new THREE.PointsMaterial({ color: 0x94a3b8, size: 0.035, transparent: true, opacity: 0.55 })));

  let mood = "hero";
  const mouse = { x: 0, y: 0 };
  addEventListener("pointermove", (e) => { mouse.x = e.clientX / innerWidth - 0.5; mouse.y = e.clientY / innerHeight - 0.5; });

  function resize() {
    const w = innerWidth, h = innerHeight;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.position.z = w < 700 ? 24 : 15;
    camera.updateProjectionMatrix();
  }
  addEventListener("resize", resize);
  resize();

  const clock = new THREE.Clock();
  let running = true;
  document.addEventListener("visibilitychange", () => { running = !document.hidden; if (running) loop(); });

  function loop() {
    if (!running) return;
    const t = clock.getElapsedTime();
    const spin = reduced ? 0 : 1;
    world.rotation.y = spin * (Math.sin(t * 0.12) * 0.25 + mouse.x * 0.35);
    world.rotation.x = spin * (mouse.y * 0.18);
    world.position.x = mood === "hero" ? (innerWidth < 900 ? 0 : 2.6) : 0;
    world.position.y = mood === "dim" ? -0.5 : 0;
    for (const n of Object.values(nodes)) {
      const active = n.state === "active", done = n.state === "done", wait = n.state === "waiting";
      n.core.rotation.y += reduced ? 0 : 0.006 + (active ? 0.05 : 0);
      n.shell.rotation.x -= reduced ? 0 : 0.003;
      const pulse = 1 + Math.sin(t * (active || wait ? 6 : 1.4) + n.phase) * (active || wait ? 0.12 : 0.03);
      n.group.scale.setScalar(pulse * (active ? 1.25 : 1));
      n.core.material.emissiveIntensity = active ? 1.6 : done ? 0.9 : wait ? 1.1 + Math.sin(t * 8) * 0.5 : 0.35;
      n.glow.material.opacity = active ? 0.9 : done ? 0.55 : wait ? 0.7 : mood === "dim" ? 0.18 : 0.35;
      n.core.material.color.setHex(wait ? 0xfb7185 : n.base);
    }
    for (const b of beams) {
      const speed = 0.12 + b.boost * 0.9;
      b.boost = Math.max(0, b.boost - 0.004);
      for (let i = 0; i < b.count; i++) {
        const u = (b.offset + t * speed + i / b.count) % 1;
        const p = b.curve.getPoint(u);
        b.pos[i * 3] = p.x; b.pos[i * 3 + 1] = p.y; b.pos[i * 3 + 2] = p.z;
      }
      b.pts.geometry.attributes.position.needsUpdate = true;
      b.pts.material.opacity = mood === "dim" ? 0.35 : 0.5 + b.boost * 0.5;
      b.line.material.opacity = 0.2 + b.boost * 0.7;
    }
    renderer.render(scene, camera);
    requestAnimationFrame(loop);
  }
  loop();

  return {
    setState(code, state) {
      const n = nodes[code];
      if (!n) return;
      n.state = state;
      if (state === "active" || state === "done") for (const b of beams) if (b.b === code || b.a === code) b.boost = 1;
    },
    reset() { for (const n of Object.values(nodes)) n.state = "idle"; },
    setMood(m) { mood = m; },
  };
}
