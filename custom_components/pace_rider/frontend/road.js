// The road: you against the pace rider, and today's load as three glass tanks in the block under it.

const Q = new URL(import.meta.url).search;
const load = (name) => import(new URL(name + Q, import.meta.url).href);
const [{ ROAD: P }, { Scene, W, H, FRAMES, clamp, ease, font, inPicture, mix, onPlane }] = await Promise.all([load("./places.js"), load("./scene.js")]);

const X0 = -7.5, X1 = 7.5; // The ends of the block, in metres along the road.
const YOU = -1.25, PACE = 0.42; // The two lanes, across it.
const MIDDLE = -0.35;
const PACE_RPM = 90;
const FULL = 0.94; // How high the water stands in a full tank.
const GLOW = { behind: "#ff5566", pace: "#7be07a", ahead: "#f2b632", grey: "#9aa4ad" };
const TINT = { low: "#8fc0ff", high: "#ffe3a0", peak: "#ff9dab" };
const INK = { low: "#fff", high: "#241a02", peak: "#fff" };
const SYSTEMS = ["low", "high", "peak"];
// What passes by, in metres from the start of a stretch that repeats.
const VERGE = [["treeA", 0], ["treeB", 3.1], ["post", 4.6], ["treeA", 6.4], ["treeA", 7.9], ["treeB", 11.2], ["post", 12.6]];
const STRETCH = 16;
const TANKS = Object.fromEntries(SYSTEMS.map((s) => [s, { front: inPicture(P.tanks[s].front), back: inPicture(P.tanks[s].back) }]));

/** Where something at `x` stands in the picture, and its size there. */
function row(name, x) {
  const list = P[name], t = clamp(((x - X0) / (X1 - X0)) * (list.length - 1), 0, list.length - 1);
  const i = Math.min(list.length - 2, Math.floor(t)), a = list[i], b = list[i + 1], f = t - i;
  return [mix(a[1], b[1], f) * W, mix(a[2], b[2], f) * H, mix(a[3], b[3], f)];
}

function ground(x, y) {
  const a = row("you", x), b = row("pace", x), t = (y - YOU) / (PACE - YOU);
  return [mix(a[0], b[0], t), mix(a[1], b[1], t)];
}

export class Road extends Scene {
  get name() { return "road"; }

  base = "block";
  shade = [0.04, 0.5, 0.95, 0.5];
  rpm = PACE_RPM;
  gap = 0;
  way = 0;
  tanks = Object.fromEntries(SYSTEMS.map((s) => [s, { level: 0, speed: 0 }]));

  markup() {
    return '<div class="tag you" aria-hidden="true"><b></b><span>You</span></div><div class="tag pacer" aria-hidden="true"><span>Pace rider</span></div>';
  }

  needs() {
    return ["block", "water", "treeA", "treeB", "post", `r-${this.facts.colour}`, ...(this.facts.alone ? [] : ["r-grey"])];
  }

  place(w, h) {
    this.k = this.phone ? (w * 1.19) / W : Math.min(h / 985, (w * 0.98) / W);
    this.x = w * (this.phone ? 0.495 : 0.565) - W * this.k * 0.51;
    this.y = h - H * this.k * (this.phone ? 0.955 : 0.945);
  }

  update(facts, light) {
    this.el.querySelector(".you b").textContent = facts.tag;
    this.el.querySelector(".pacer").style.display = facts.alone ? "none" : "";
    super.update(facts, light);
  }

  step(dt) {
    const { facts } = this;
    this.gap += (facts.gap - this.gap) * ease(dt, 1.7);
    this.rpm += (facts.rpm - this.rpm) * ease(dt, 2);
    this.way += (this.rpm / PACE_RPM) * 3.1 * dt;
    for (const s of SYSTEMS) {
      const t = this.tanks[s];
      t.speed += ((facts.tanks[s].level * FULL - t.level) * 16 - t.speed * 6.2) * dt;
      t.level = clamp(t.level + t.speed * dt, 0, 0.97);
    }
  }

  settle() {
    this.gap = this.facts.gap;
    this.rpm = this.facts.rpm;
    for (const s of SYSTEMS) this.tanks[s] = { level: this.facts.tanks[s].level * FULL, speed: 0 };
  }

  get where() {
    return { you: MIDDLE + this.gap / 2, pacer: MIDDLE - this.gap / 2 };
  }

  paint(light) {
    const { you, pacer } = this.where, { alone } = this.facts;
    this.verge(light);
    this.dashes(light);
    if (!alone) this.ribbon(pacer, you, light);
    if (light === "night") {
      if (!alone) this.beam(pacer, PACE);
      this.beam(you, YOU);
    }
    if (!alone) this.rider("r-grey", light, pacer, PACE, this.turn + 0.37);
    this.rider(this.dressed(`r-${this.facts.colour}`, light), light, you, YOU, this.turn);
    for (const s of SYSTEMS) this.tank(s, light);
  }

  /** Trees and posts that grow at the front of the block and leave at its back. */
  verge(light) {
    const far = X1 - 1.6, near = X0 + 0.7;
    const list = VERGE.map(([name, at]) => [name, far - ((this.way + at + 1.2) % STRETCH)]).filter(([, x]) => x > near)
      .sort((a, b) => (a[0] === "post") - (b[0] === "post") || a[1] - b[1]);
    const grow = (v) => { const t = clamp(v, 0, 1) - 1; return 1 + 2.2 * t ** 3 + 1.2 * t ** 2; };
    for (const [name, x] of list) {
      const { ok, img } = this.pictures.get(name, light), kind = name === "post" ? "post" : "tree";
      const at = row(kind, x), foot = row(kind, 0), c = P.crops[name];
      const z = at[2] * Math.min(grow((far - x) / 1.1), clamp((x - near) / 0.9, 0, 1) ** 0.6) * (kind === "post" ? 1 : 0.78);
      if (ok && z > 0.02) this.pen.drawImage(img, at[0] + (c[0] * W - foot[0]) * z, at[1] + (c[1] * H - foot[1]) * z, c[2] * W * z, c[3] * H * z);
    }
  }

  dashes(light) {
    const { pen } = this;
    pen.fillStyle = { day: "#efede6", dusk: "#e6cbbb", night: "#8fa3c4" }[light];
    for (let x = X0 - (this.way % 2); x < X1; x += 2) {
      const a = Math.max(X0 + 0.02, x), b = Math.min(X1 - 0.02, x + 1);
      if (b <= a) continue;
      this.quad([ground(a, -0.45), ground(b, -0.45), ground(b, -0.36), ground(a, -0.36)]);
      pen.fill();
    }
  }

  /** The gap, lit on the road from the one behind to the one ahead. */
  ribbon(pacer, you, light) {
    const from = Math.min(pacer, you) + 0.2, to = Math.max(pacer, you) + 0.2, long = to - from;
    if (long < 0.5) return;
    const { pen } = this, colour = GLOW[this.facts.colour], show = clamp((long - 0.5) / 0.8, 0, 1) * this.alpha;
    const y0 = -0.68, y1 = -0.13, m = (y0 + y1) / 2;
    const band = (a, b, edge) => this.quad([ground(a, y0 - edge), ground(b, y0 - edge), ground(b, y1 + edge), ground(a, y1 + edge)]);
    const paint = pen.createLinearGradient(...ground(from, m), ...ground(to, m));
    paint.addColorStop(0, `${colour}22`);
    paint.addColorStop(1, `${colour}cc`);
    pen.globalAlpha = show * 0.5;
    pen.fillStyle = "#15181b";
    band(from - 0.06, to + 0.06, 0.05);
    pen.fill();
    pen.save();
    pen.globalAlpha = show * 0.7;
    pen.shadowColor = colour;
    pen.shadowBlur = (light === "day" ? 14 : 34) * this.k * this.ratio;
    pen.fillStyle = paint;
    band(from, to, 0);
    pen.fill();
    pen.restore();
    pen.fillStyle = "#fffaf0";
    const slide = this.resting ? 0.3 : (this.time * 0.9) % 0.62;
    for (let x = from + slide; x <= to - 0.28; x += 0.62) {
      pen.globalAlpha = show * Math.min(1, ((x - from) / long) * 3 + 0.12) * Math.min(1, (to - x) * 1.8);
      this.quad([ground(x, y0 + 0.05), ground(x + 0.13, y0 + 0.05), ground(x + 0.33, m), ground(x + 0.13, y1 - 0.05), ground(x, y1 - 0.05), ground(x + 0.2, m)]);
      pen.fill();
    }
    pen.globalAlpha = this.alpha;
  }

  /** A lamp's light on the road. Six thin fans over each other have a soft edge; Safari has no blur here. */
  beam(x, y) {
    const { pen } = this, end = Math.min(X1 - 0.1, x + 3.7), paint = pen.createLinearGradient(...ground(x + 0.9, y), ...ground(end, y));
    paint.addColorStop(0, "#fff0cf24");
    paint.addColorStop(1, "#fff0cf00");
    pen.save();
    pen.globalCompositeOperation = "lighter";
    pen.fillStyle = paint;
    for (let i = 1; i <= 6; i++) {
      const w = (0.72 * i) / 6;
      this.quad([ground(x + 0.9, y - 0.02 * i), ground(end, Math.max(-2, y - w)), ground(end, Math.min(1.2, y + w)), ground(x + 0.9, y + 0.02 * i)]);
      pen.fill();
    }
    pen.restore();
  }

  scaleAt(x, y) {
    return row(y === YOU ? "you" : "pace", x)[2];
  }

  rider(name, light, x, y, turn) {
    const { cell, crop, foot } = P.rider, at = ground(x, y), z = this.scaleAt(x, y) * (y === YOU ? 1.012 : 0.985);
    this.sprite(name, light, cell, 8, Math.floor((turn % 1) * FRAMES) % FRAMES,
      [at[0] + (crop[0] - foot[0]) * W * z, at[1] + (crop[1] - foot[1]) * H * z, crop[2] * W * z, crop[3] * H * z]);
  }

  tank(system, light) {
    const { pen, alpha } = this, { front: F, back: B } = TANKS[system], t = this.tanks[system], facts = this.facts.tanks[system];
    const calm = this.resting, at = (u, v) => onPlane(F, u, v), T = this.time + system.length * 7 + F[0][0], v0 = 1 - t.level, wet = t.level > 0.004;
    pen.save();
    this.quad(F);
    pen.clip();
    if (light !== "day") { // An empty tank has little light.
      pen.globalAlpha = alpha * (light === "night" ? 0.8 : 0.72) * (1 - clamp(t.level * 1.6, 0, 1));
      pen.fillStyle = "#1c2531";
      this.quad(F);
      pen.fill();
    }
    let water = null;
    if (wet) {
      const swing = calm ? 0 : clamp(Math.abs(t.speed) * 0.09, 0, 0.06) + 0.011;
      const wave = (u) => (Math.sin(u * 7 + T * 1.9) + 0.55 * Math.sin(u * 12.5 - T * 2.7)) * swing + (calm ? 0 : Math.sin(T * 1.3) * (u - 0.5) * 0.02);
      const line = Array.from({ length: 25 }, (_, i) => at(i / 24, v0 + wave(i / 24)));
      water = [...line, F[2], F[3]];
      this.water(system, light, line, water, B, v0, T);
    }
    // The glass.
    pen.globalAlpha = alpha * (light === "night" ? 0.05 : 0.11);
    pen.fillStyle = "#fff";
    for (const [a, b] of [[0.6, 0.8], [0.84, 0.89]]) {
      this.quad([at(a, 0), at(b, 0), at(b - 0.24, 1), at(a - 0.24, 1)]);
      pen.fill();
    }
    if (facts.line !== null) {
      const v = 1 - facts.line * FULL;
      pen.globalAlpha = alpha;
      pen.strokeStyle = INK[system];
      pen.lineWidth = 3.5;
      pen.setLineDash([13, 9]);
      pen.beginPath();
      pen.moveTo(...at(0.5, v));
      pen.lineTo(...at(1, v));
      pen.stroke();
      pen.setLineDash([]);
    }
    this.write(facts, F, light !== "day" && t.level < 0.12 ? "#f1f4f6" : "#20272d");
    if (water) {
      this.quad(water);
      pen.clip();
      this.write(facts, F, INK[system]);
    }
    pen.restore();
  }

  water(system, light, line, wet, B, v0, T) {
    const { pen, alpha } = this, { front: F } = TANKS[system], { speed } = this.tanks[system], { ok, img } = this.pictures.get("water", light);
    const tint = TINT[system], at = (u, v) => onPlane(F, u, v), c = P.crops.water;
    if (!this.resting && speed > 0.05) { // Pouring in while it rises.
      pen.globalAlpha = alpha * clamp(speed * 2.2, 0, 0.8);
      pen.strokeStyle = tint;
      pen.lineCap = "round";
      pen.lineWidth = 13;
      pen.beginPath();
      pen.moveTo(...at(0.5, 0));
      pen.lineTo(...at(0.5, v0));
      pen.stroke();
    }
    const back = [onPlane(B, 1, v0), onPlane(B, 0, v0)], top = pen.createLinearGradient(0, back[1][1], 0, line[12][1] + 20);
    top.addColorStop(0, `${tint}88`);
    top.addColorStop(1, `${tint}ee`);
    pen.globalAlpha = alpha;
    pen.fillStyle = top;
    this.quad([...line, ...back]);
    pen.fill();
    pen.save();
    this.quad(wet);
    pen.clip();
    if (ok) pen.drawImage(img, c[0] * W, c[1] * H, c[2] * W, c[3] * H);
    const deep = pen.createLinearGradient(0, line[12][1], 0, F[2][1]); // Deeper is darker.
    deep.addColorStop(0, "#ffffff30");
    deep.addColorStop(0.35, "#ffffff00");
    deep.addColorStop(1, "#00000038");
    pen.fillStyle = deep;
    pen.fillRect(0, 0, W, H);
    pen.strokeStyle = "#fff";
    pen.lineWidth = 1.4;
    pen.globalAlpha = alpha * 0.5;
    for (let i = 0; !this.resting && i < 9; i++) { // Bubbles.
      const r = Math.abs(Math.sin(i * 91.7 + F[0][0])), v = 1 - ((this.time * (0.07 + r * 0.08) + r * 7) % 1);
      if (v < v0 + 0.03) continue;
      pen.beginPath();
      pen.arc(...at(0.06 + 0.88 * ((i * 0.381 + r) % 1) + Math.sin(T * 2 + i) * 0.008, v), 2 + r * 3.4, 0, 7);
      pen.stroke();
    }
    pen.restore();
    pen.globalAlpha = alpha * 0.9;
    pen.strokeStyle = "#fff";
    pen.lineWidth = 2.6;
    pen.beginPath();
    line.forEach((p, i) => (i ? pen.lineTo(...p) : pen.moveTo(...p)));
    pen.stroke();
  }

  /** The words, painted on the glass: dark where it is empty, light on the water. */
  write({ name, number, of }, F, ink) {
    const { pen } = this, wide = Math.hypot(F[1][0] - F[0][0], F[1][1] - F[0][1]), high = Math.hypot(F[3][0] - F[0][0], F[3][1] - F[0][1]);
    const small = clamp(12.5 / this.k, 32, 44), big = number === "Rest" ? small * 1.35 : 84;
    pen.save();
    pen.transform((F[1][0] - F[0][0]) / wide, (F[1][1] - F[0][1]) / wide, (F[3][0] - F[0][0]) / high, (F[3][1] - F[0][1]) / high, ...F[0]);
    pen.fillStyle = ink;
    pen.globalAlpha = this.alpha;
    pen.font = font(600, small);
    pen.fillText(name, 20, small + 12);
    const after = of ? pen.measureText(of).width + 12 : 0;
    pen.font = font(700, big);
    const long = pen.measureText(number).width, fit = Math.min(1, (wide - 34) / (long + after)); // Large numbers shrink to the tank.
    pen.translate(18, high - 24);
    pen.scale(fit, fit);
    pen.fillText(number, 0, 0);
    pen.font = font(600, small);
    pen.fillText(of, long + 12, 0);
    pen.restore();
  }

  labels() {
    const { you, pacer } = this.where, { foot, head } = P.rider, { alone, gap } = this.facts, ahead = gap > 0.9;
    for (const [name, x, y] of [["you", you, YOU], ["pacer", pacer, PACE]]) {
      if (alone && name === "pacer") continue;
      const g = ground(x, y), z = this.scaleAt(x, y), top = [g[0] + (head[0] - foot[0]) * W * z, g[1] + (head[1] - foot[1]) * H * z - 6];
      const over = row("tree", x + (name === "you" ? 1.2 : 0))[1] - (this.phone ? 318 : 292); // Clear of the trees behind.
      this.pin(this.el.querySelector(`.${name}`), top, Math.min(top[1] - 40, over), (name === "you") === ahead ? "right" : "left");
    }
  }
}
