// Pace Rider cards: the road, the buckets, and what keeps them moving.
// Each picture is built once. After that only transforms and the riders' legs change.

const { bucket, fmt, look } = await import(new URL("./core.js" + new URL(import.meta.url).search, import.meta.url).href);

const WATER_INK = { low: "#ffffff", high: "#1b1e23", peak: "#ffffff" };
export const PALETTE = {
  dark: {
    ink: "#e8eaed", ink2: "#a3a8b0", line: "#33363b", track: "#2d3035", hill: "#262a2f", card: "#1c1c1c",
    low: "#2e72d9", high: "#c48a12", peak: "#d4374d", onWater: WATER_INK,
    behind: "#e0455a", pace: "#8fe388", behindText: "#f0687a", paceText: "#8fe388", aheadText: "#e2ab2e",
    lineA: "#3f86f0", lineB: "#c48a12",
  },
  light: {
    ink: "#1b1e23", ink2: "#5b626c", line: "#dcdfe4", track: "#e7e9ed", hill: "#f1f3f5", card: "#ffffff",
    low: "#2874d0", high: "#eda100", peak: "#d43b3a", onWater: WATER_INK,
    behind: "#e34948", pace: "#4fb64a", behindText: "#c42f35", paceText: "#2b7a2b", aheadText: "#8a5a00",
    lineA: "#2a78d6", lineB: "#b87a00",
  },
};
const FONT = "font-family:inherit";

let count = 0;
const uniqueId = () => `pace-rider-${++count}`; // Two cards on one page must not share gradients.
const f1 = (v) => v.toFixed(1);
const ease = (dt, speed) => 1 - Math.exp(-dt * speed);

// ---- the riders ----

const METAL = [[0, "#fff0b8"], [0.22, "#e2ab2e"], [0.48, "#a8700f"], [0.62, "#f3cf6b"], [1, "#b57a12"]];
const metal = (id) => `<linearGradient id="${id}" gradientUnits="userSpaceOnUse" x1="10" y1="0" x2="60" y2="80">${
  METAL.map(([at, c]) => `<stop offset="${at}" stop-color="${c}"/>`).join("")}</linearGradient>`;

// Bottom bracket and hip, in the rider's own coordinates.
const BX = 42, BY = 62, HX = 36, HY = 33;

/** One leg with its crank, bent at the knee so both ends always meet. */
function leg(angle) {
  const x = BX + 7 * Math.cos(angle), y = BY + 7 * Math.sin(angle);
  const dx = x - HX, dy = y - 2 - HY, d = Math.hypot(dx, dy), length = 19;
  const h = Math.sqrt(Math.max(0, length * length - (d * d) / 4));
  const kx = HX + dx / 2 + (dy / d) * h, ky = HY + dy / 2 - (dx / d) * h;
  return {
    crank: `M${BX} ${BY}L${f1(x)} ${f1(y)}`,
    thigh: `M${HX} ${HY}L${f1(kx)} ${f1(ky)}`,
    shin: `M${f1(kx)} ${f1(ky)}L${f1(x)} ${f1(y - 2)}`,
    foot: `M${f1(x - 2.5)} ${f1(y - 1.5)}L${f1(x + 4.5)} ${f1(y)}`,
  };
}

const PARTS = [["crank", 2.4], ["thigh", 8], ["shin", 6], ["foot", 5]];

function bikeSvg(name, colour, ink, opacity, card) {
  const limb = (side, shade) => `<g stroke="${ink}" opacity="${shade}">${PARTS.map(([part, width]) =>
    `<path class="${name}-${side}-${part}" stroke-width="${width}"${
      part === "foot" && shade === 1 ? ` stroke="${colour}"` : ""}/>`).join("")}</g>`;
  const spokes = [0, 1, 2].map((k) => {
    const u = 9.5 * Math.cos((k * Math.PI) / 3), v = 9.5 * Math.sin((k * Math.PI) / 3);
    return `M${f1(-u)} ${f1(-v)}L${f1(u)} ${f1(v)}`;
  }).join("");
  const wheel = (cx, end) => `<circle cx="${cx}" cy="62" r="16" stroke="${ink}" stroke-width="3.4"/>
    <circle cx="${cx}" cy="62" r="11.8" stroke="${colour}" stroke-width="3.6"/>
    <path class="${name}-${end}" d="${spokes}" stroke="${ink}" stroke-width="1.1" opacity=".6"/>
    <circle cx="${cx}" cy="62" r="2.2" fill="${ink}"/>`;
  return `<g class="${name}" fill="none" stroke-linecap="round" stroke-linejoin="round" opacity="${opacity}">
    ${limb("far", 0.45)}${wheel(19, "rear")}${wheel(71, "front")}
    <path d="M19 62L36 43M19 62L42 62" stroke="${colour}" stroke-width="2.6"/>
    <path d="M35.5 40L42 62L62.5 45M36 42.5L61.5 41" stroke="${colour}" stroke-width="4.4"/>
    <path d="M61 38L63.5 46Q65 54 71 62" stroke="${colour}" stroke-width="3.8"/>
    <path d="M35 40L34 36M28 35.5H40" stroke="${ink}" stroke-width="3.2"/>
    <circle cx="42" cy="62" r="4.8" stroke="${ink}" stroke-width="2.2"/>
    <path d="M61 37.5L66 35.5H70.5C76.5 35.5 77 45 71 46H67.5" stroke="${ink}" stroke-width="2.8"/>
    <path d="M71 35L74.5 31.5" stroke="${ink}" stroke-width="3"/>
    ${limb("near", 1)}
    <g class="${name}-body">
      <path d="M29.5 32.5Q31 25.5 38.5 22Q46 18.2 54 19Q60 20.5 58.5 26.5Q55.5 31 48.5 32Q44 33 41 36.5Q33.5 40 29.5 32.5Z" fill="${colour}"/>
      <path d="M54.5 24.5L59 33" stroke="${colour}" stroke-width="6.4"/>
      <path d="M59.5 33.5L70.5 33" stroke="${ink}" stroke-width="4.8"/>
      <g class="${name}-head"><circle cx="63.5" cy="13.5" r="8.6" fill="${ink}"/>
        <path d="M50 10Q53 1.5 63 1Q73.5 1.2 74.5 11.2Q63 9.2 55.5 13.2Q51.5 13.2 50 10Z" fill="${colour}"/>
        <path d="M57 7.5Q62 4.5 68 5.5" stroke="${card}" stroke-width="1.6" opacity=".55"/></g>
    </g></g>`;
}

/** The moving parts of one rider. */
class Rider {
  constructor(root, name) {
    const get = (part) => root.querySelector(`.${name}${part}`);
    this.all = get("");
    this.body = get("-body");
    this.head = get("-head");
    this.wheels = [[get("-rear"), 19], [get("-front"), 71]];
    this.legs = ["near", "far"].map((side) => PARTS.map(([part]) => [part, get(`-${side}-${part}`)]));
  }

  draw(x, y, scale, angle) {
    this.all.setAttribute("transform", `translate(${(x - 45 * scale).toFixed(2)} ${(y - 79.7 * scale).toFixed(2)}) scale(${scale})`);
    this.body.setAttribute("transform", `translate(0 ${f1(Math.sin(angle * 2) * 0.6)})`);
    this.head.setAttribute("transform", `translate(-2.5 4.5) rotate(${f1(Math.sin(angle * 2 + 0.8) * 1.2)} 58 20)`);
    const turn = f1(((angle * 1.8 * 180) / Math.PI) % 360);
    for (const [wheel, cx] of this.wheels) wheel.setAttribute("transform", `translate(${cx} 62) rotate(${turn})`);
    this.legs.forEach((parts, i) => {
      const paths = leg(angle + i * Math.PI);
      for (const [part, node] of parts) node.setAttribute("d", paths[part]);
    });
  }
}

// ---- the road ----

const HILL_LENGTH = 320;
const HILL = (() => {
  let d = "M0 84";
  for (let x = 0; x <= HILL_LENGTH * 2; x += 8) {
    const q = (x * 2 * Math.PI) / HILL_LENGTH;
    d += `L${x} ${f1(58 + 12 * Math.sin(q) + 6 * Math.sin(q * 3))}`;
  }
  return `${d}V84Z`;
})();
const PACE_RPM = 90;

/** You against the pace rider. Draws into an svg with viewBox 0 0 320 124. */
export class Road {
  constructor(svg) {
    this.svg = svg;
    this.id = uniqueId();
    this.you = 1; // Crank angles, a little apart so the two don't move as one.
    this.pace = 0;
    this.travelled = 0;
    this.target = { position: 0, rpm: PACE_RPM };
  }

  /** Go on in another svg, from where we were. */
  attach(svg) {
    this.svg = svg;
    this.built = undefined;
  }

  get turns() {
    return { you: this.you / (2 * Math.PI), pace: this.pace / (2 * Math.PI) };
  }

  update({ position, state, dark }) {
    const { colour, rpm } = look(state);
    this.target = { position: Number.isFinite(position) ? Math.max(-1, Math.min(1, position)) : 0, rpm };
    if (this.position === undefined) [this.position, this.rpm] = [this.target.position, rpm];
    const built = `${colour} ${dark}`;
    if (built !== this.built) {
      this.built = built;
      this.build(colour, dark ? PALETTE.dark : PALETTE.light);
    }
    this.draw();
  }

  build(colour, p) {
    const paint = colour === "ahead" ? `url(#${this.id}m)` : p[colour];
    const text = `text-anchor="middle" y="121" style="font-size:12px;${FONT}"`;
    this.svg.innerHTML = `<defs>${metal(`${this.id}m`)}</defs>
      <path class="hill" d="${HILL}" fill="${p.hill}"/>
      <rect y="84" width="320" height="20" rx="4" fill="${p.track}"/>
      <line class="lane" x1="0" x2="320" y1="94" y2="94" stroke="${p.ink2}" stroke-width="2" stroke-dasharray="14 12"/>
      ${bikeSvg("pace", p.ink2, p.ink2, 0.5, p.card)}${bikeSvg("you", paint, p.ink, 1, p.card)}
      <text class="pace-label" x="160" ${text} fill="${p.ink2}"></text>
      <text class="you-label" ${text} font-weight="600" fill="${p.ink}"></text>`;
    const get = (c) => this.svg.querySelector(`.${c}`);
    this.nodes = { hill: get("hill"), lane: get("lane"), paceLabel: get("pace-label"), youLabel: get("you-label") };
    this.riders = { you: new Rider(this.svg, "you"), pace: new Rider(this.svg, "pace") };
    this.apart = undefined;
  }

  frame(dt) {
    this.position += (this.target.position - this.position) * ease(dt, 4);
    this.rpm += (this.target.rpm - this.rpm) * ease(dt, 3);
    this.you += (dt * this.rpm * Math.PI) / 30;
    this.pace += (dt * PACE_RPM * Math.PI) / 30;
    this.travelled += dt * this.rpm * 0.8;
    this.draw();
  }

  still() {
    if (!this.nodes) return;
    [this.position, this.rpm] = [this.target.position, this.target.rpm];
    this.draw();
  }

  draw() {
    const x = 160 + this.position * 126, { hill, lane, paceLabel, youLabel } = this.nodes;
    hill.setAttribute("transform", `translate(${(-((this.travelled * 0.18) % HILL_LENGTH)).toFixed(2)} 0)`);
    lane.setAttribute("stroke-dashoffset", f1(this.travelled % 26));
    this.riders.pace.draw(160, 90, 0.62, this.pace);
    this.riders.you.draw(x, 92, 0.76, this.you);
    const apart = Math.abs(x - 160) > 36;
    if (apart !== this.apart) {
      this.apart = apart;
      paceLabel.textContent = apart ? "Pace" : "You and pace";
      youLabel.textContent = apart ? "You" : "";
    }
    youLabel.setAttribute("x", f1(x));
  }
}

// ---- the buckets ----

const TOP = 14, BOTTOM = 132, FULL = BOTTOM - TOP;
const WAVE = 2 * Math.PI * 15; // Length of one wave.
const NAMES = { low: "Low", high: "High", peak: "Peak" };

function wavePath(height, offset) {
  let d = "M-100 140";
  for (let x = -100; x <= 200; x += 5) d += `L${x} ${f1(height * Math.sin(x / 15 + offset))}`;
  return `${d}L200 140Z`;
}

/** One system's load for the day, as a tile that fills with water. */
export class Bucket {
  constructor(el, system) {
    this.el = el;
    this.system = system;
    this.id = uniqueId();
    this.time = 0;
    this.shown = {};
  }

  attach(el) {
    this.el = el;
    this.dark = undefined;
  }

  update({ done, target, dark }) {
    this.done = Number.isFinite(done) ? done : null;
    this.target = Number.isFinite(target) ? target : null;
    if (this.level === undefined) this.level = this.done ?? 0;
    if (dark !== this.dark) {
      this.dark = dark;
      this.build(dark ? PALETTE.dark : PALETTE.light);
    }
    this.draw();
  }

  build(p) {
    const { id, system } = this, i = Object.keys(NAMES).indexOf(system), water = p[system];
    const text = (name, colour) => `<text class="${name}" x="50" y="66" font-size="25" fill="${colour}"></text>
      <text class="${name}-of" x="50" y="85" font-size="12" fill="${colour}"></text>`;
    this.el.innerHTML = `<svg viewBox="0 0 100 132" role="img" text-anchor="middle" font-weight="700" style="${FONT}">
      <defs><clipPath id="${id}t"><rect width="100" height="132" rx="14"/></clipPath>
        <clipPath id="${id}w"><path class="clip" d="${wavePath(2.4, i)}"/></clipPath></defs>
      <g clip-path="url(#${id}t)"><rect width="100" height="132" fill="${p.track}"/>${text("dry", p.ink)}
        <g class="water"><path class="back" d="${wavePath(3.8, i + 2)}" fill="${water}" opacity=".4"/>
          <path class="front" d="${wavePath(2.4, i)}" fill="${water}"/>
          <g clip-path="url(#${id}w)">${text("wet", p.onWater[system])}</g></g>
        <line class="goal" x1="0" x2="100" y1="0" y2="0" stroke="${p.onWater[system]}" stroke-width="2" stroke-dasharray="5 4"/></g></svg>
      <div class="bucket-name">${NAMES[system]} <b class="extra" style="color:${p.aheadText}"></b></div>`;
    const get = (c) => this.el.querySelector(`.${c}`);
    this.nodes = Object.fromEntries(
      ["clip", "front", "back", "water", "goal", "dry", "wet", "dry-of", "wet-of", "extra"].map((c) => [c, get(c)]));
    this.svg = this.el.querySelector("svg");
    this.shown = {};
  }

  frame(dt) {
    this.level += ((this.done ?? 0) - this.level) * ease(dt, 4);
    this.time += dt;
    this.draw();
  }

  still() {
    if (!this.nodes) return;
    this.level = this.done ?? 0;
    this.draw();
  }

  draw() {
    const n = this.nodes, b = bucket(this.level, this.target);
    const top = BOTTOM - FULL * b.level;
    const move = (speed) => `translate(${(-((this.time * speed * 15) % WAVE)).toFixed(2)} ${top.toFixed(2)})`;
    const front = move(1.7);
    n.front.setAttribute("transform", front);
    n.clip.setAttribute("transform", front);
    n.back.setAttribute("transform", move(-1.2));
    n.water.setAttribute("opacity", b.level > 0.004 ? 1 : 0);
    n.goal.setAttribute("opacity", b.targetLine === null ? 0 : 1);
    n.goal.setAttribute("transform", `translate(0 ${(BOTTOM - FULL * (b.targetLine ?? 0)).toFixed(2)})`);
    this.say({
      number: b.rest ? "Rest" : this.done === null ? "–" : fmt(this.level),
      of: b.rest || this.target === null ? "" : `of ${fmt(this.target)}`,
      extra: b.extra >= 0.05 ? `+${fmt(b.extra)}` : "",
    });
  }

  /** Text is only touched when it changes. */
  say(words) {
    if (Object.keys(words).every((k) => words[k] === this.shown[k])) return;
    this.shown = words;
    const n = this.nodes;
    n.dry.textContent = n.wet.textContent = words.number;
    n["dry-of"].textContent = n["wet-of"].textContent = words.of;
    n.extra.textContent = words.extra;
    this.svg.setAttribute("aria-label", [NAMES[this.system], words.number, words.of, words.extra].filter(Boolean).join(" "));
  }
}

// ---- motion ----

const FRAME = 1 / 30;
const OPEN_SECONDS = 3;

/** Moves things while someone can see them. mode: "always", "open" (a few seconds) or "off". */
export class Ticker {
  constructor(host, mode) {
    this.host = host;
    this.mode = mode;
    this.items = new Set();
    this.left = OPEN_SECONDS;
    this.visible = false;
    this.check = () => this.sync();
  }

  add(item) {
    this.items.add(item);
  }

  start() {
    this.reduced = matchMedia("(prefers-reduced-motion: reduce)");
    this.reduced.addEventListener("change", this.check);
    document.addEventListener("visibilitychange", this.check);
    this.observer = new IntersectionObserver((entries) => {
      this.visible = entries[entries.length - 1].isIntersecting;
      this.sync();
    });
    this.observer.observe(this.host);
    this.started = true;
    this.sync();
  }

  stop() {
    if (!this.started) return;
    this.started = false;
    this.reduced.removeEventListener("change", this.check);
    document.removeEventListener("visibilitychange", this.check);
    this.observer.disconnect();
    this.pause();
  }

  /** Show new data, when nothing is moving towards it. */
  refresh() {
    if (!this.running) this.rest();
  }

  get mayMove() {
    return this.mode !== "off" && !this.reduced.matches && !(this.mode === "open" && this.left <= 0);
  }

  sync() {
    if (!this.started) return;
    if (!this.mayMove) {
      this.pause();
      this.rest();
    } else if (this.visible && !document.hidden) this.run();
    else this.pause();
  }

  rest() {
    for (const item of this.items) item.still();
  }

  pause() {
    this.running = false;
    cancelAnimationFrame(this.request);
  }

  run() {
    if (this.running) return;
    this.running = true;
    let last;
    const tick = (now) => {
      if (!this.running) return;
      this.request = requestAnimationFrame(tick);
      const dt = last === undefined ? 0 : (now - last) / 1000;
      if (last !== undefined && dt < FRAME - 0.004) return;
      last = now;
      if (!dt) return;
      const step = Math.min(dt, 0.1); // After a pause, go on from here instead of jumping.
      for (const item of this.items) item.frame(step);
      if (this.mode === "open" && (this.left -= step) <= 0) this.sync();
    };
    this.request = requestAnimationFrame(tick);
  }
}
