// Pace Rider cards: their colours, and what keeps the scenes moving.

export const PALETTE = {
  dark: {
    ink: "#e8eaed", ink2: "#a3a8b0", line: "#33363b", track: "#2d3035", card: "#1c1c1c",
    low: "#2e72d9", high: "#c48a12", peak: "#d4374d", aheadText: "#e2ab2e",
    lineA: "#3f86f0", lineB: "#c48a12",
  },
  light: {
    ink: "#1b1e23", ink2: "#5b626c", line: "#dcdfe4", track: "#e7e9ed", card: "#ffffff",
    low: "#2874d0", high: "#eda100", peak: "#d43b3a", aheadText: "#8a5a00",
    lineA: "#2a78d6", lineB: "#b87a00",
  },
};

// ---- motion ----

const FAST = 1 / 60, SLOW = 1 / 30;
const HEAVY = 12; // Milliseconds. When a drawing takes longer, half as many are made.
const OPEN_SECONDS = 3;

/** Moves things while someone can see them. mode: "always", "open" (a few seconds) or "off". */
export class Ticker {
  constructor(host, mode) {
    this.host = host;
    this.mode = mode;
    this.items = new Set();
    this.left = OPEN_SECONDS;
    this.cost = 0;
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
      if (last !== undefined && dt < (this.slow ? SLOW : FAST) - 0.004) return;
      last = now;
      if (!dt) return;
      const step = Math.min(dt, 0.1); // After a pause, go on from here instead of jumping.
      const from = performance.now();
      for (const item of this.items) item.frame(step);
      this.cost += (performance.now() - from - this.cost) * 0.05;
      this.slow ||= this.cost > HEAVY;
      const waiting = !this.items.size || [...this.items].some((item) => item.waiting);
      if (this.mode === "open" && !waiting && (this.left -= step) <= 0) this.sync();
    };
    this.request = requestAnimationFrame(tick);
  }
}
