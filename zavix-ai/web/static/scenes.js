// Perspective renderer. Use one canvas for both the fly-through and the smaller
// interactive dioramas. Coordinates are in world units, with Y pointing up.
const { sin, cos, PI, hypot, exp, min, max } = Math;
const tau = 2 * PI;
const mint = "#65ffce", ice = "#8bd9ff", coral = "#ff827b", blue = "#719eff";
const fract = n => n - Math.floor(n);
const noise = i => fract(sin(i * 127.1 + 311.7) * 43758.54);
const clamp = u => min(1, max(0, u));
export function ease(u) {
  u = clamp(u);
  return u * u * (3 - 2 * u);
}
const mix = (a, b, u) => a + (b - a) * u;
const rgba = (color, opacity) => color + Math.round(clamp(opacity) * 255).toString(16).padStart(2, "0");
const range = (n, f) => Array.from({ length: n }, (_, i) => f(i));
const circle = (r, y, u) => [r * cos(u), y, r * sin(u)];

function camera(yaw, pitch, distance, focus) {
  const c = cos(yaw), s = sin(yaw), cp = cos(pitch), sp = sin(pitch);
  return (x, y, z) => {
    const depth = x * s + z * c;
    const k = distance / max(.3, distance - depth * cp - (y - focus) * sp);
    return [(x * c - z * s) * k, (depth * sp - (y - focus) * cp) * k, depth];
  };
}

// Soft light textures are reused by the building beacons and travelling pulses.
const sprites = new Map();
function halo(color) {
  if (sprites.has(color)) return sprites.get(color);
  const c = document.createElement("canvas");
  c.width = c.height = 128;
  const g = c.getContext("2d");
  const grad = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  for (const [at, a] of [[0, 1], [.09, .7], [.3, .28], [.6, .075], [1, 0]]) grad.addColorStop(at, rgba(color, a));
  g.fillStyle = grad;
  g.fillRect(0, 0, 128, 128);
  sprites.set(color, c);
  return c;
}

function brushes(g) {
  function path(pts, stroke, width = .018, fill = null) {
    g.beginPath();
    for (const p of pts) g.lineTo(p[0], p[1]);
    if (fill) {
      g.closePath();
      g.fillStyle = fill;
      g.fill();
    }
    if (stroke) {
      g.strokeStyle = stroke;
      g.lineWidth = width;
      g.stroke();
    }
  }
  function gradient(start, end, ...colors) {
    const grad = g.createLinearGradient(start[0], start[1], end[0], end[1]);
    colors.forEach((color, i) => grad.addColorStop(i / (colors.length - 1), color));
    return grad;
  }
  function glow([x, y], color, r, a = 1, ry = r) {
    const alpha = g.globalAlpha;
    g.globalAlpha *= clamp(a);
    g.drawImage(halo(color), x - r, y - ry, r * 2, ry * 2);
    g.globalAlpha = alpha;
  }
  function light(p, color, size = 1) {
    glow(p, color, .48 * size, .8);
    glow(p, color, .17 * size);
    g.beginPath();
    g.arc(p[0], p[1], .033 * size, 0, tau);
    g.fillStyle = "#efffff";
    g.fill();
  }
  function trace(points, color, u, weight = 1) {
    path(points, rgba(color, .1), .1 * weight);
    path(points, rgba(color, .62), .016 * weight);
    const b = fract(u) * (points.length - 1), i = Math.floor(b);
    const p = [0, 1].map(j => mix(points[i][j], points[i + 1][j], b - i));
    const trail = points.slice(max(0, i - 9), i + 1).concat([p]);
    path(trail, gradient(trail[0], p, color + "00", "#eaffff"), .036 * weight);
    light(p, color, weight * 1.25);
  }
  return { g, path, gradient, glow, light, trace };
}

const blocks = [];
for (let i = -6; i <= 6; i++) {
  for (let j = -5; j <= 5; j++) {
    const n = (i + 6) * 11 + j + 5, r = noise(n);
    const d = hypot(i * .82, j + .25);
    const h = .06 + r * .21 + (r > .42 && d < 4.6 ? (4.8 - d) * (.35 + noise(n + 510) * .66) : 0);
    blocks.push({ x: i * .8, z: j * .8, n, r, d, height: d === .25 ? 5.05 : h });
  }
}

// Back-to-front sorting is exact for the non-overlapping, axis-aligned lots.
function prism(b, project, x, z, y, w, l, h, color, power, detail = 0) {
  const { g, path, gradient } = b;
  const corners = [[-w, -l], [w, -l], [w, l], [-w, l]];
  const layer = dy => corners.map(([a, c]) => project(x + a / 2, y + dy, z + c / 2));
  const base = layer(0), roof = layer(h);
  const edge = rgba(color, power * .75 + .09);
  for (let i = 0; i < 4; i++) {
    const j = (i + 1) % 4;
    const a = roof[i], c = roof[j], f = base[j], d = base[i];
    if ((c[0] - a[0]) * (d[1] - a[1]) - (c[1] - a[1]) * (d[0] - a[0]) >= 0) continue;
    const lit = i % 2 === 0;
    const face = [a, c, f, d];
    path(face, edge, .014, gradient(a, d, lit ? "#243c41" : "#122429", "#081419", "#040b10"));
    path(face, null, 0, gradient(a, c, rgba(color, power * (lit ? .35 : .16)), color + "00",
      rgba(color, power * .11), rgba(color, power * .035), rgba(color, power * .26)));
    if (detail && h > .5) {
      // Perspective window bands and mullions, batched into a single stroke per face.
      g.beginPath();
      const line = (u, v) => [0, 1].map(k => mix(mix(a[k], c[k], u), mix(d[k], f[k], u), v));
      const levels = Math.floor(h * 9);
      for (let m = 1; m < levels; m++) {
        const v = m / levels;
        if (noise(detail * 17 + m) < .23) continue;
        g.moveTo(...line(.09, v));
        g.lineTo(...line(noise(m + detail) < .35 ? .45 : .91, v));
      }
      for (let k = 1; k < 5; k++) {
        g.moveTo(...line(k / 5, .02));
        g.lineTo(...line(k / 5, .98));
      }
      g.strokeStyle = rgba(color, .085 + power * (lit ? .22 : .09));
      g.lineWidth = .012;
      g.stroke();
      path([a, d], gradient(a, d, rgba("#e5fffb", power), rgba(color, power * .35), color + "00"), .025);
      if (detail % 4 === 1) path([a, f], edge, .018);
    }
  }
  const [a, c, f] = roof;
  if ((c[0] - a[0]) * (f[1] - a[1]) > (c[1] - a[1]) * (f[0] - a[0])) {
    path(roof, edge, .02, gradient(roof[0], roof[2], "#446063", "#101c22"));
    path(roof, null, 0, rgba(color, power * .45));
  }
}

function platform(b, project, t, power) {
  const { path, trace, glow } = b;
  const edge = (w, l, h) => [[-w, h, -l], [w, h, -l], [w, h, l], [-w, h, l], [-w, h, -l]].map(v => project(...v));
  glow(project(0, -.3, 0), "#3db8b2", 11, .65, 4.4);
  prism(b, project, 0, 0, -.42, 10.96, 9.36, .24, ice, .18);
  path(edge(5.44, 4.64, -.17), rgba(mint, .84 * power), .032);
  prism(b, project, 0, 0, -.16, 10.85, 9.25, .16, ice, .18);
  // The luminous ribbon follows the perimeter, just clear of the city blocks.
  const pts = edge(5.35, 4.55, .05);
  const loop = [];
  for (let i = 0; i < 4; i++) {
    const a = pts[i], c = pts[i + 1];
    for (let j = 0; j < 32; j++) loop.push([mix(a[0], c[0], j / 32), mix(a[1], c[1], j / 32)]);
  }
  loop.push(pts[0]);
  trace(loop, blue, t * .13, power);
  trace(loop, mint, .5 + t * .13, power * .85);
}

function city(b, t, yaw, tilt, fly, shock) {
  const { g, path, glow, light, trace } = b;
  const inFlight = fly < 1;
  const arrival = ease((fly - .12) / .66);
  const rise = inFlight ? ease((fly - .17) / .48) : 1;
  const angle = yaw * arrival, pitch = mix(.052, .305 + tilt, arrival);
  const distance = 26 + 21 * (1 - ease(fly / .48)) - 8 * sin(PI * arrival);
  const project = camera(angle, pitch, distance, mix(1, 1.58, arrival));
  const energy = .38 + .62 * ease((fly - .24) / .42);
  const pulse = inFlight ? (fly - .28) * 15 : fract(t * (shock ? .32 : .16) + .35) * 9;
  glow(project(0, 2, 0), mint, 8, .18);
  // Pin lights and circuit traces on the surrounding floor.
  for (let i = -15; i <= 15; i++) {
    const a = project(i, -.48, -12), c = project(i, -.48, 11);
    path([a, c], "#71c8e213", .014);
    path([project(-16, -.48, i), project(16, -.48, i)], "#71c8e213", .014);
    for (let j = -10; j <= 10; j += 2) {
      const p = project(i, -.46, j);
      g.fillStyle = "#9cdded55";
      g.fillRect(p[0], p[1], .032, .032);
    }
  }
  platform(b, project, t, energy);
  const lots = blocks.map(v => ({ ...v, depth: project(v.x, 0, v.z)[2] })).sort((a, c) => a.depth - c.depth);
  for (const { x, z, height, d, r, n } of lots) {
    const wave = exp(-((pulse - d) ** 2) * 1.6);
    const tower = height > .45;
    const color = shock ? (r < .72 ? coral : mint) : (n % 4 === 0 ? ice : mint);
    const h = .02 + (shock && tower ? .3 + height * (.58 + .31 * sin(t * 1.8 + n)) : height) *
      (tower ? ease(rise * 1.45 - d * .09) : 1) + wave * (shock ? .56 : .08);
    const power = min(1, (tower ? .36 + noise(n * 10) * .52 : .025 + r * .14) * energy + wave * .68);
    const w = tower ? .48 + .21 * noise(n + 723) : .71;
    prism(b, project, x, z, 0, w, w, h, color, power, shock ? 0 : n);
    if (tower && h > 1.35 && !shock) {
      const cap = d === .25 || n % 3 === 0;
      if (cap) {
        prism(b, project, x, z, h, w * .74, w * .74, .14, color, power);
        prism(b, project, x, z, h + .14, w * .5, w * .5, .12, color, power);
      }
      const top = project(x, h + (cap ? .73 : .26), z);
      path([project(x, h, z), top], rgba(color, .8), .019);
      if (cap || r > .77) light(top, color, cap ? .95 : .55);
      if (d < 1.1 || wave > .4) glow(project(x, h, z), color, 1.27, .46);
    } else if (wave > .2 || (tower && shock)) {
      glow(project(x, h, z), color, .96, power * .43);
    }
  }
  if (shock) {
    for (let k = 0; k < 3; k++) {
      const r = max(.01, pulse - k * .16);
      const ring = range(101, i => project(...circle(r, .62 + k * .06, i * tau / 100)));
      path(ring, rgba(ice, (1 - pulse / 9) * (.94 - .24 * k)), .04);
      if (!k) for (let i = 0; i < 100; i += 2) glow(ring[i], ice, .44, .34);
    }
  } else {
    // Pulses travel from the exchanges to distant points in three dimensions.
    for (let i = 0; i < 11; i++) {
      const side = i % 2 ? 1 : -1, color = [ice, mint, blue, mint][i % 4];
      const points = range(50, j => {
        const u = j / 49;
        const x = side * (1.5 + u * (5 + 2 * noise(i)));
        const z = -1 + noise(i + 2) * 3 - u * side * 2.8;
        const y = 1.3 + sin(u * PI) * (1.25 + 1.6 * noise(i + 6)) + u * (3.4 * noise(i + 3) - 1.8);
        return project(x, y * rise, z);
      });
      trace(points, color, noise(i) + t * (.14 + noise(i + 5) * .2), .68);
      light(points.at(-1), color, .53);
    }
  }
  if (fly < .58) {
    // Camera passes the last candles on the way to the trading floor.
    g.globalAlpha = 1 - ease((fly - .28) / .3);
    const track = camera(0, .055, 21, 1);
    for (const side of [-1, 1]) {
      for (let i = 0; i < 28; i++) {
        const z = -36 + i * 2.1 + fly * 88;
        if (z > 20) continue;
        const n = i + side * 3;
        const x = side * (4.9 + sin(n * .6) * .7), low = .45 + 1.3 * sin(n * .72);
        const size = .4 + noise(n) * 2, color = noise(n + 52) > .34 ? mint : coral;
        path([track(x, low - .8, z), track(x, low + size + .8, z)], color, .036);
        prism(b, track, x, z, low, .36, .36, size, color, 1);
        glow(track(x, low + size, z), color, 1.45, .7);
        const k = side * (2 + noise(n * 6) * 3);
        path([track(k, -1, z), track(k, -1, z + 1.4)], color, .026);
      }
    }
    g.globalAlpha = 1;
  }
}

// Fibonacci sampling keeps the network dense without clustering at the poles.
const globe = range(240, i => {
  const y = 1 - (i + .5) / 120;
  return circle(3.08 * Math.sqrt(1 - y * y), 3.08 * y, i * 2.399963);
});
const connections = globe.map(([x, y, z], i) => {
  const near = [];
  for (let j = i + 1; j < globe.length; j++) {
    const p = globe[j];
    if (hypot(p[0] - x, p[1] - y, p[2] - z) < .89) near.push(j);
  }
  return near;
});
function network(b, t, yaw, tilt) {
  const { path, glow, light, trace } = b;
  const changes = b.g.canvas.changes;
  const project = camera(yaw + t * .15, tilt + .24, 20, 0);
  const pts = globe.map(v => project(...v));
  glow([0, 0], ice, 6.6, .73);
  for (let i = 0; i < pts.length; i++) {
    const p = pts[i], color = i % 3 ? mint : blue;
    for (const j of connections[i]) path([p, pts[j]], rgba(color, .24 + p[2] * .053), .013);
    if (!changes && i % 7 === 0) {
      const end = globe[i].map((n, k) => n * (k === 1 ? 1.25 : 1.9));
      const arc = range(24, j => {
        const u = j / 23;
        return project(...end.map((n, k) => mix(globe[i][k], n, u) + (k === 1 ? sin(u * PI) * .48 : 0)));
      });
      trace(arc, color, noise(i) + t * .35, .62);
      light(arc.at(-1), color, 1.7);
    }
    if (!changes) light(p, i % 10 === 0 ? coral : color, .8 + .19 * p[2]);
  }
  if (changes) {
    changes.forEach((change, i) => {
      const p = pts[Math.floor(i * pts.length / changes.length)];
      const color = change > 0 ? mint : change < 0 ? coral : "#d7e2ed";
      glow(p, color, .85, .65);
      light(p, color, 1.76 + .22 * p[2]);
    });
  }
}

function terrain(b, t, yaw, tilt) {
  const { path, gradient, light } = b;
  const project = camera(Math.sin(yaw) * .42, .43 + tilt, 25, .9);
  const count = 82;
  let prev;
  for (let j = 0; j <= 64; j++) {
    const z = j * .15 - 4.8;
    const row = range(count + 1, i => {
      const x = (i / count - .5) * 15;
      const h = .78 + .18 * sin(3 * x + t) + .15 * sin(3 * z - t) + .14 * cos(2 * x + 4 * z + t)
        + .25 * cos(1.6 * x - 1.2 * z + t) + .07 * sin(5 * z + 7 * x)
        + 3.1 * exp(-((x + 2.4) ** 2 + (z + .8) ** 2)) + 2.4 * exp(-((x - 3) ** 2 + (z - .5) ** 2));
      return project(x, h, z);
    });
    const grad = gradient(row[0], row[count], mint, "#68e8ba", "#f3daba", coral, "#b85059");
    if (prev) {
      const face = row.concat(prev.slice().reverse());
      path(face, null, 0, "#0d1f24");
      b.g.globalAlpha *= .25 + .12 * sin(j * .21 + t);
      path(face, null, 0, grad);
      b.g.globalAlpha = 1;
      for (let i = 0; i <= count; i += 2) path([prev[i], row[i]], "#c0fbff4a", .012);
    }
    path(row, grad, j % 4 ? .013 : .031);
    if (j % 7 === 0) {
      const i = Math.floor(noise(j) * count);
      light(row[i], i < count / 2 ? mint : coral, 1.1);
    }
    prev = row;
  }
}

function assistant(b, t, yaw, tilt) {
  const { path, glow, gradient } = b;
  const project = camera(yaw * .4 + t * .15, tilt, 22, 0);
  glow([0, 0], "#5154fe", 6.6, .78);
  for (let i = -30; i <= 30; i++) {
    const v = i * PI / 61;
    const loop = range(101, j => {
      const a = tau * j / 100;
      const r = 2.85 + .28 * sin(5 * a + t * 2 + v * 3) * cos(v) + .25 * sin(v * 7 + t * 2);
      return project(...circle(r * cos(v), r * sin(v), a));
    });
    path(loop, gradient([0, -3], [0, 3], "#69e8ff9c", "#568fffc5", "#c793ffba"), .021);
  }
  for (let i = -16; i <= 16; i++) {
    const wave = range(166, j => {
      const x = (j / 165 - .5) * 19;
      const amp = (.38 + .68 * cos(1.2 * x + i * .076)) * (.9 + .32 * sin(x + t));
      return [x, amp * sin(x * 2.2 - t * 2 + i * .09) + i * .024];
    });
    path(wave, gradient(wave[0], wave.at(-1), "#9183ff00", "#958bfe95", "#73eeff", "#799eff87", "#7193ff00"), .017);
  }
}

function cube(b, t, yaw, tilt) {
  const { path, glow, gradient, trace, light } = b;
  const project = camera(yaw + t * .16, tilt + .22, 22, 0);
  const face = y => [[-2.5, -2.5], [-2.5, 2.5], [2.5, 2.5], [2.5, -2.5]].map(([x, z]) => project(x, y, z));
  const top = face(2.5), bottom = face(-2.5);
  glow([0, 0], "#45b6de", 7.5, .49);
  for (let i = 0; i < 16; i++) {
    const pts = range(70, j => {
      const x = j * .29 - 10;
      return [x, .52 * sin(x * .57 + t + i * .27) + (i - 8) * .14];
    });
    trace(pts, i % 3 ? ice : mint, t * .24 + noise(i), .65);
    for (let k = 0; k < 4; k++) light(pts[Math.floor(fract(t * .24 + noise(i * 7 + k)) * 70)], k ? ice : coral, .87);
  }
  for (let i = 0; i < 4; i++) {
    const j = (i + 1) % 4;
    path([top[i], top[j], bottom[j], bottom[i]], "#c0feff93", .023,
      gradient(top[i], bottom[j], "#afffff58", "#7aceef06", "#54d3ec2a", "#cfffff57"));
    light(top[i], mint, 1.3);
  }
  for (const y of [-2.5, -1.25, 0, 1.25, 2.5]) path(face(y), "#9af7ff70", .017, "#98fffc15");
}

export const scenes = [
  ["Market city", city], ["Agent network", network], ["Market terrain", terrain],
  ["Trading floor", (b, t, yaw, tilt) => city(b, t, yaw, tilt, 1, true)],
  ["Data cube", cube], ["Assistant wave", assistant],
];

export function paintScene(g, index, time, angle, tilt, flight = 1) {
  const { width, height } = g.canvas;
  const breadth = g.canvas.changes;
  const unit = breadth ? min(width, height) / 7.8 : min(width / 16.6, height / (10.3 + max(0, tilt) * 5));
  g.clearRect(0, 0, width, height);
  g.save();
  g.translate(width / 2, height / 2);
  g.scale(unit, unit);
  g.lineJoin = "round";
  const b = brushes(g);
  const yaw = .6 + angle + .14 * sin(time * .32);
  for (let i = 0; i < 190; i++) {
    const x = noise(i) * 23 - 11.5;
    const y = (fract(noise(i + 220) - time * .018) - .5) * 11;
    g.fillStyle = i % 2 ? "#b1fdec8a" : "#83bfff70";
    g.fillRect(x, y, .025, .025);
    if (i % 12 === 0) b.glow([x, y], ice, .12, .68);
  }
  scenes[index][1](b, time, yaw, tilt, flight);
  g.restore();
}
