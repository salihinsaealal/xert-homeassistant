// What the road and the training room share: the pictures, their size on the card, and day fading into night.
// The still parts are rendered pictures. What moves is drawn over them on a canvas.

const Q = new URL(import.meta.url).search;
const { PICTURES } = await import(new URL("./places.js" + Q, import.meta.url).href);

export const W = 1600, H = 1152; // The size the pictures were made in. All places are shares of it.
export const FRAMES = 32; // One turn of the crank.
export const mix = (a, b, t) => a + (b - a) * t;
export const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
export const ease = (dt, speed) => 1 - Math.exp(-dt * speed);
export const font = (weight, size) => `${weight} ${size}px Roboto, -apple-system, "Segoe UI", sans-serif`;
const WIDE = 600;
const FADE_SECONDS = 0.8;
const pause = (ms) => new Promise((done) => setTimeout(done, ms));

/** The pictures, loaded once for all cards on the page and only when a card needs them. */
export class Pictures {
  constructor() {
    this.all = new Map();
    this.watchers = new Set();
    this.queue = Promise.resolve();
  }

  /** A picture: `ok` once it can be drawn, `bad` when it can't be had. */
  get(name, light) {
    const key = `${name}-${light}`;
    if (!this.all.has(key)) {
      const picture = { ok: false, bad: false };
      this.all.set(key, picture);
      if (typeof Image !== "undefined") this.load(key, picture);
    }
    return this.all.get(key);
  }

  async load(key, picture, wait = 15) {
    const fetch = (again) => {
      const img = new Image();
      img.src = new URL(`./pictures/${key}.avif?v=${PICTURES}${again}`, import.meta.url).href;
      return img.decode().catch((error) => {
        if (!img.complete || !img.naturalWidth) throw error; // decode() can refuse a picture that is there.
      }).then(() => img);
    };
    try {
      // A proxy can keep a "not found" from while Home Assistant started, so the second try has its own address.
      picture.img = await fetch("").catch(() => fetch(`-${Date.now()}`));
      await (this.queue = this.queue.then(() => this.warm(picture.img)));
      picture.ok = true;
      picture.bad = false;
    } catch {
      picture.bad = true; // Later again, each time after a longer wait: Home Assistant may only be restarting.
      setTimeout(() => {
        if (this.all.get(key) !== picture) return;
        if (this.used().has(key)) this.load(key, picture, Math.min(wait * 2, 3600));
        else this.all.delete(key);
      }, wait * 1000);
    }
    for (const scene of this.watchers) scene.arrived();
  }

  used() {
    return new Set([...this.watchers].flatMap((scene) => scene.uses()));
  }

  /** Forget the pictures no scene uses any more: those of a light that is over. */
  tidy() {
    const used = this.used();
    for (const key of this.all.keys()) if (!used.has(key)) this.all.delete(key);
  }

  /** Draw it once out of sight, one picture at a time, so that its first use doesn't hold up the motion. */
  async warm(img) {
    this.pen ??= Object.assign(document.createElement("canvas"), { width: 64, height: 64 }).getContext("2d");
    this.pen?.drawImage(img, 0, 0, 64, 64);
    await pause(20);
  }
}

const SHARED = new Pictures();

/** Draws into `el`. A subclass has name, markup(), needs(light), base, step(dt), settle(), paint(light) and labels(). */
export class Scene {
  constructor(el, pictures = SHARED) {
    this.el = el;
    this.pictures = pictures;
    this.time = 0;
    this.turn = 0.1;
    this.alpha = 1;
    this.resting = true;
    el.className = `scene ${this.name}`;
    el.innerHTML = `<div class="sky day"></div><div class="sky dusk"></div><div class="sky night"></div><div class="shade"></div>
      <canvas aria-hidden="true"></canvas>${this.markup()}<div class="words"><div class="title"></div><div class="line"></div></div>`;
    this.pen = el.querySelector("canvas").getContext?.("2d");
  }

  start() {
    if (this.started) return;
    this.started = true;
    this.pictures.watchers.add(this);
    if (typeof ResizeObserver === "undefined") return;
    this.sizes = new ResizeObserver(() => this.fit());
    this.sizes.observe(this.el);
    this.sight = new IntersectionObserver((entries) => { this.away = !entries[entries.length - 1].isIntersecting; });
    this.sight.observe(this.el);
  }

  stop() {
    this.started = false;
    this.pictures.watchers.delete(this);
    this.sizes?.disconnect();
    this.sight?.disconnect();
    this.away = false;
  }

  update(facts, light) {
    this.facts = facts;
    this.el.querySelector(".title").textContent = facts.title;
    this.el.querySelector(".line").textContent = facts.line;
    if (!this.fade) this.fade = { from: null, light, t: 1 };
    else if (this.fade.light !== light) this.fade = { from: this.fade.light, light, t: 0 };
    for (const name of this.needs()) this.pictures.get(name, light);
    this.dress();
    this.fit(true);
  }

  /** The sky and the ink follow the light that is on, or coming. */
  dress() {
    const { light, from, t } = this.fade, shown = t || !from ? light : from;
    this.el.setAttribute("data-light", shown);
    this.ink = shown === "day" ? "#1a1e21" : "#fff";
    this.el.classList?.toggle("nopic", this.pictures.get(this.base, shown).bad);
  }

  /** The size of the card decides how large the scene is, and how much of the words is above it. */
  fit(force = false) {
    const w = this.el.clientWidth;
    if (!w || !this.pen) return;
    this.phone = w < WIDE;
    this.el.classList?.toggle("wide", !this.phone);
    const head = this.phone ? Math.max(0, this.el.querySelector(".words").offsetHeight - 62) : 0;
    const h = Math.round(this.phone ? w * 0.96 + head : clamp(w * 0.556, 340, 540)), ratio = Math.min(globalThis.devicePixelRatio || 1, 2);
    const size = `${w} ${h} ${ratio}`;
    if (size !== this.size) {
      this.size = size;
      this.width = w;
      this.ratio = ratio;
      this.el.style.height = `${h}px`;
      const { canvas } = this.pen;
      canvas.width = w * ratio;
      canvas.height = h * ratio;
      this.place(w, h);
      const shade = this.el.querySelector(".shade").style, [x, y, wide, high] = this.shade;
      shade.left = `${this.x + W * this.k * x}px`;
      shade.top = `${this.y + H * this.k * y}px`;
      shade.width = `${W * this.k * wide}px`;
      shade.height = `${H * this.k * high}px`;
      force = true;
    }
    if (force) this.draw();
  }

  arrived() {
    if (!this.fade) return;
    if (this.resting) this.still();
    else this.draw();
  }

  uses() {
    if (!this.fade) return [];
    const { from, light } = this.fade, names = [this.wore, ...this.needs()].filter(Boolean);
    return [from, light].filter(Boolean).flatMap((l) => names.map((name) => `${name}-${l}`));
  }

  /** Still waiting for the first pictures. */
  get waiting() {
    return !!this.facts && !this.ready(this.fade.light);
  }

  /** Whether the light may change. The old one stays while the new one can't be had. */
  get due() {
    const { from, light } = this.fade;
    return !from || (this.ready(light) && this.pictures.get(this.base, light).ok);
  }

  /** The new light is all there is now. */
  arrive() {
    if (this.fade.t < 1 || !this.fade.from) return;
    this.fade.from = null;
    this.pictures.tidy();
  }

  /** Whether everything for a light is there. What can't be had doesn't hold it up. */
  ready(light) {
    return this.needs().map((name) => this.pictures.get(name, light)).every((p) => p.ok || p.bad);
  }

  frame(dt) {
    if (!this.facts) return;
    this.resting = false;
    this.time += dt;
    this.turn = (this.turn + (this.rpm / 60) * dt) % 1;
    if (this.fade.t || this.due) this.fade.t = Math.min(1, this.fade.t + dt / FADE_SECONDS);
    this.arrive();
    this.step(dt);
    if (!this.away) this.draw(); // A long card can have one scene in view and the other not.
  }

  still() {
    if (!this.facts) return;
    this.resting = true;
    if (this.due) this.fade.t = 1;
    this.arrive();
    this.settle();
    this.draw();
  }

  draw() {
    this.dress();
    if (!this.k || !this.pen) return;
    const { pen, ratio } = this, z = this.k * ratio, { from, light, t } = this.fade;
    pen.setTransform(1, 0, 0, 1, 0, 0);
    pen.clearRect(0, 0, pen.canvas.width, pen.canvas.height);
    pen.setTransform(z, 0, 0, z, this.x * ratio, this.y * ratio);
    pen.imageSmoothingQuality = "high";
    for (const [name, alpha] of [[t < 1 && from, 1], [t > 0 && light, t]]) {
      const base = name && this.pictures.get(this.base, name);
      if (!base?.ok) continue;
      this.alpha = pen.globalAlpha = alpha;
      pen.drawImage(base.img, 0, 0, W, H);
      this.paint(name);
      pen.globalAlpha = 1;
    }
    this.labels();
  }

  // ---- drawing ----

  quad(points) {
    const { pen } = this;
    pen.beginPath();
    points.forEach(([x, y], i) => (i ? pen.lineTo(x, y) : pen.moveTo(x, y)));
    pen.closePath();
  }

  /** One frame of a sheet of movements, into a box given in picture points. */
  sprite(name, light, [w, h], columns, i, box) {
    const { ok, img } = this.pictures.get(name, light);
    if (ok) this.pen.drawImage(img, (i % columns) * w, Math.floor(i / columns) * h, w, h, ...box);
  }

  /** The rider in this colour, or the last one until its pictures are here. */
  dressed(name, light) {
    if (this.pictures.get(name, light).ok || !this.wore) this.wore = name;
    return this.wore;
  }

  /** A line up from `head` to `top`, with a label beside or above it. */
  pin(node, head, top, side) {
    const { pen, k } = this;
    pen.globalAlpha = 0.6;
    pen.strokeStyle = this.ink;
    pen.lineWidth = 1 / k;
    pen.beginPath();
    pen.moveTo(...head);
    pen.lineTo(head[0], top);
    pen.stroke();
    pen.globalAlpha = 1;
    const x = this.x + head[0] * k, y = this.y + top * k, wide = node.offsetWidth;
    const down = side === "above" ? y - node.offsetHeight - 2 : y - 2;
    let left = side === "right" ? x + 7 : side === "left" ? x - wide - 7 : x - wide / 2;
    if (side === "left") { // On the other side when the words of the scene are there.
      const words = this.el.querySelector(".words");
      if (left < words.offsetLeft + words.offsetWidth + 8 && down < words.offsetTop + words.offsetHeight) left = x + 7;
    }
    node.style.transform = `translate(${Math.round(clamp(left, 6, this.width - wide - 6))}px, ${Math.round(down)}px)`;
  }
}

/** A point on a tilted plane: `u` along its top edge, `v` down. */
export const onPlane = (F, u, v) => [0, 1].map((i) => mix(mix(F[0][i], F[1][i], u), mix(F[3][i], F[2][i], u), v));
export const inPicture = (points) => points.map(([x, y]) => [x * W, y * H]);
