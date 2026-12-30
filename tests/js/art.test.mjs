// What keeps the scenes moving.
import { test, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";
import { Ticker } from "../../custom_components/pace_rider/frontend/art.js";

// ---- the ticker, with a browser we control ----

let frames, now, seen, listeners, reduced;
const saved = {};
beforeEach(() => {
  frames = []; now = 0; listeners = {};
  reduced = { matches: false, addEventListener(_, f) { this.changed = f; }, removeEventListener() {} };
  const world = {
    requestAnimationFrame: (f) => frames.push(f),
    cancelAnimationFrame: (id) => { frames[id - 1] = null; },
    matchMedia: () => reduced,
    document: {
      hidden: false,
      addEventListener: (k, f) => { listeners[k] = f; },
      removeEventListener: (k) => { delete listeners[k]; },
    },
    IntersectionObserver: class {
      constructor(f) { seen = (yes) => f([{ isIntersecting: yes }]); }
      observe() {} disconnect() { seen = null; }
    },
  };
  for (const [k, v] of Object.entries(world)) { saved[k] = globalThis[k]; globalThis[k] = v; }
});
afterEach(() => Object.assign(globalThis, saved));

const run = (seconds, hz = 60) => {
  for (let i = 0; i < seconds * hz; i++) {
    now += 1000 / hz;
    const due = frames;
    frames = [];
    due.forEach((f) => f && f(now));
  }
};
const item = () => ({ time: 0, count: 0, stills: 0, frame(dt) { this.time += dt; this.count++; }, still() { this.stills++; } });

test("ticker: about 60 drawings a second, in real time", () => {
  const thing = item(), t = new Ticker({}, "always");
  t.add(thing); t.start(); seen(true); run(10);
  assert.ok(thing.count > 580 && thing.count < 610, `${thing.count}`);
  assert.ok(Math.abs(thing.time - 10) < 0.2, `${thing.time}`);
});

test("ticker: a fast screen doesn't draw more or run faster", () => {
  const thing = item(), t = new Ticker({}, "always");
  t.add(thing); t.start(); seen(true); run(10, 120);
  assert.ok(thing.count < 610);
  assert.ok(Math.abs(thing.time - 10) < 0.2);
});

test("ticker: stops off screen, in a hidden tab and when removed", () => {
  const thing = item(), t = new Ticker({}, "always");
  t.add(thing); t.start(); seen(true); run(1);
  const check = (what, off, on) => {
    off(); run(0.1);
    const before = thing.count;
    run(1);
    assert.equal(thing.count, before, what);
    on(); run(1);
    assert.ok(thing.count > before, `${what}, and back`);
  };
  check("off screen", () => seen(false), () => seen(true));
  check("hidden tab", () => { document.hidden = true; listeners.visibilitychange(); },
    () => { document.hidden = false; listeners.visibilitychange(); });
  t.stop(); run(0.1);
  const before = thing.count;
  run(1);
  assert.equal(thing.count, before);
  assert.deepEqual(listeners, {});
});

test("ticker: reduced motion and off show a still picture", () => {
  reduced.matches = true;
  const a = item(), t = new Ticker({}, "always");
  t.add(a); t.start(); seen(true); run(1);
  assert.deepEqual([a.count, a.stills > 0], [0, true]);
  reduced.matches = false;
  const b = item(), u = new Ticker({}, "off");
  u.add(b); u.start(); seen(true); run(1);
  assert.deepEqual([b.count, b.stills > 0], [0, true]);
});

test("ticker: only when opened runs for three seconds, then rests on the final picture", () => {
  const thing = item(), t = new Ticker({}, "open");
  t.add(thing); t.start(); seen(true); run(10);
  assert.ok(thing.time > 2.8 && thing.time < 3.3, `${thing.time}`);
  assert.ok(thing.stills > 0);
});

test("ticker: new data shows even when nothing moves", () => {
  const thing = item(), t = new Ticker({}, "off");
  t.add(thing); t.start(); seen(true);
  const before = thing.stills;
  t.refresh();
  assert.equal(thing.stills, before + 1);
});

test("ticker: half as many drawings on a slow device", () => {
  const thing = item(), t = new Ticker({}, "always"), clock = performance.now;
  let busy = 0;
  performance.now = () => (busy += 10); // Each drawing seems to take 10 ms, then 20.
  try {
    t.add(thing); t.start(); seen(true); run(2);
    assert.ok(thing.count > 110);
    performance.now = () => (busy += 20);
    run(3);
    const before = thing.count;
    run(10);
    assert.ok(thing.count - before > 280 && thing.count - before < 310, `${thing.count - before}`);
  } finally {
    performance.now = clock;
  }
});

test("ticker: only when opened starts counting once the pictures are there", () => {
  const thing = { ...item(), waiting: true }, t = new Ticker({}, "open");
  t.start(); seen(true); run(10); // Nothing to show yet: the data is still on its way.
  t.add(thing); run(10);
  assert.ok(thing.time > 9);
  thing.waiting = false;
  const before = thing.time;
  run(10);
  assert.ok(thing.time - before > 2.8 && thing.time - before < 3.3);
});
