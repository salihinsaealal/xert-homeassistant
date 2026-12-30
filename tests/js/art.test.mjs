// The road, the buckets and what keeps them moving.
import { test, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";
import { fake } from "./fake.mjs";
import { Road, Bucket, Ticker, PALETTE } from "../../custom_components/pace_rider/frontend/art.js";

for (const [state, turns] of [["behind", 50], ["on_pace", 90], ["slightly_behind", 90], ["ahead", 110]]) {
  test(`road: ${state} pedals at ${turns} rpm, the pace rider at 90`, () => {
    const road = new Road(fake());
    road.update({ position: -0.5, state, dark: true });
    const [you, pace] = [road.turns.you, road.turns.pace];
    for (let i = 0; i < 3600; i++) road.frame(1 / 60);
    assert.ok(Math.abs(road.turns.you - you - turns) < 0.5, `${road.turns.you - you}`);
    assert.ok(Math.abs(road.turns.pace - pace - 90) < 0.5);
  });
}

test("road: moves to a new position and cadence gradually, and gets there", () => {
  const road = new Road(fake());
  road.update({ position: -1, state: "behind", dark: true });
  assert.equal(road.position, -1);
  road.update({ position: 1, state: "ahead", dark: true });
  road.frame(1 / 30);
  assert.ok(road.position > -1 && road.position < 0);
  for (let i = 0; i < 300; i++) road.frame(1 / 30);
  assert.ok(Math.abs(road.position - 1) < 0.01);
});

test("road: still shows the final position without moving", () => {
  const road = new Road(fake());
  road.update({ position: 0, state: "on_pace", dark: true });
  road.update({ position: 0.8, state: "ahead", dark: true });
  road.still();
  assert.equal(road.position, 0.8);
});

test("road: is only built again when a colour changes", () => {
  const svg = fake();
  let builds = 0;
  Object.defineProperty(svg, "innerHTML", { set() { builds++; }, get() { return ""; } });
  const road = new Road(svg);
  road.update({ position: 0, state: "on_pace", dark: true });
  road.update({ position: 0.2, state: "slightly_behind", dark: true });
  for (let i = 0; i < 100; i++) road.frame(1 / 30);
  assert.equal(builds, 1);
  road.update({ position: 0.8, state: "ahead", dark: true });
  road.update({ position: 0.8, state: "ahead", dark: false });
  assert.equal(builds, 3);
});

test("two drawings never share an id", () => {
  const ids = [];
  for (let i = 0; i < 2; i++) {
    const svg = fake(), tile = fake();
    new Road(svg).update({ position: 0, state: "ahead", dark: true });
    new Bucket(tile, "low").update({ done: 1, target: 2, dark: true });
    ids.push(...[...(svg.innerHTML + tile.innerHTML).matchAll(/ id="([^"]+)"/g)].map((m) => m[1]));
  }
  assert.ok(ids.length >= 4);
  assert.equal(new Set(ids).size, ids.length);
});

test("nothing drawn is NaN or undefined", () => {
  const svg = fake();
  const road = new Road(svg);
  road.update({ position: undefined, state: undefined, dark: false });
  road.frame(1 / 30);
  assert.equal(road.position, 0);
  for (const [done, target] of [[null, null], [5, null], [null, 5], [12, 0], [0, 0], [78, 62]]) {
    const el = fake();
    const b = new Bucket(el, "high");
    b.update({ done, target, dark: true });
    b.frame(1 / 30);
    assert.doesNotMatch(el.innerHTML + JSON.stringify(b.shown), /NaN|undefined/);
  }
  assert.doesNotMatch(svg.innerHTML, /NaN|undefined/);
});

test("bucket: fills gradually, and says what is extra", () => {
  const el = fake(), b = new Bucket(el, "low");
  b.update({ done: 20, target: 62, dark: true });
  assert.equal(b.shown.number, "20");
  b.update({ done: 78, target: 62, dark: true });
  b.frame(1 / 30);
  assert.ok(Number(b.shown.number) > 20 && Number(b.shown.number) < 78);
  b.still();
  assert.deepEqual([b.shown.number, b.shown.of, b.shown.extra], ["78", "of 62", "+16"]);
});

test("bucket: rest and no target", () => {
  const b = new Bucket(fake(), "low");
  b.update({ done: 0, target: 0, dark: true });
  assert.deepEqual([b.shown.number, b.shown.of, b.shown.extra], ["Rest", "", ""]);
  b.update({ done: 12, target: 0, dark: true });
  b.still();
  assert.deepEqual([b.shown.number, b.shown.extra], ["Rest", "+12"]);
  b.update({ done: 5, target: null, dark: true });
  b.still();
  assert.deepEqual([b.shown.number, b.shown.of], ["5", ""]);
});

test("palette: text on the water can be read", () => {
  const lum = (hex) => {
    const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
      .map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  for (const theme of [PALETTE.dark, PALETTE.light]) {
    for (const system of ["low", "high", "peak"]) {
      const [a, b] = [lum(theme[system]), lum(theme.onWater[system])].sort((x, y) => y - x);
      assert.ok((a + 0.05) / (b + 0.05) >= 4.5, `${system} ${theme[system]}`);
    }
  }
});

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

test("ticker: about 30 drawings a second, in real time", () => {
  const thing = item(), t = new Ticker({}, "always");
  t.add(thing); t.start(); seen(true); run(10);
  assert.ok(thing.count > 280 && thing.count < 310, `${thing.count}`);
  assert.ok(Math.abs(thing.time - 10) < 0.2, `${thing.time}`);
});

test("ticker: a fast screen doesn't draw more or run faster", () => {
  const thing = item(), t = new Ticker({}, "always");
  t.add(thing); t.start(); seen(true); run(10, 120);
  assert.ok(thing.count < 310);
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
