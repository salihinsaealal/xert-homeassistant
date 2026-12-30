// The two scenes draw every state without a wrong number, and end where the facts say.
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readdirSync, statSync } from "node:fs";
import { fake, fakePictures } from "./fake.mjs";
import { LIGHTS, roadFacts, roomFacts } from "../../custom_components/pace_rider/frontend/core.js";
import { Road } from "../../custom_components/pace_rider/frontend/road.js";
import { Pictures } from "../../custom_components/pace_rider/frontend/scene.js";
import { Room } from "../../custom_components/pace_rider/frontend/room.js";

const FOLDER = new URL("../../custom_components/pace_rider/frontend/pictures/", import.meta.url);
const load = (low, high, peak) => ({ low, high, peak, total: low + high + peak });
const TODAY = { target: load(80, 9, 3), done: load(50, 4, 0), left: load(30, 5, 3) };
const pace = (state, position, xss) => ({ kind: "pacer", state, position, xss, hours: 1 });
const ROADS = {
  behind: { pace: pace("behind", -1, -400), today: TODAY },
  level: { pace: pace("on_pace", 0, 0), today: { target: load(0, 0, 0), done: load(12, 0, 0), left: load(0, 0, 0) } },
  ahead: { pace: pace("ahead", 1, 4000), today: { target: load(1080, 9, 3), done: load(1412, 14, 9), left: load(0, 0, 0) } },
  key: { today: TODAY },
  empty: { pace: null, today: null },
};
const day = (ago) => new Date(Date.parse("2026-12-23T00:00:00Z") - ago * 864e5).toISOString().slice(0, 10);
const history = Array.from({ length: 100 }, (_, i) => ({ day: day(100 - i), planned: false, threshold_power: 250 + i / 9, peak_power: 1000, high_intensity_energy: 22 }));
const FIT = { threshold: 268, high_intensity: 22.4, peak_power: 1043 };
const curve = [[5, 902], [60, 452], [300, 318], [3600, 246]];
const ride = { name: "Hills", day: day(1), xss: 118, rating: "Hard", deep: 0.62, limit: false };
const base = { today_date: day(0), fitness: FIT, history, breakthroughs: [], performance: { last_ride: ride, curve, ride_curve: [[5, 700], [300, 280]], new_best: null } };
const ROOMS = {
  usual: base,
  gold: { ...base, breakthroughs: [day(1)], performance: { ...base.performance, medal: "gold", new_best: [300, 318] } },
  key: { ...base, performance: null },
  first: { ...base, history: [], performance: null },
  bare: { ...base, fitness: { threshold: null, high_intensity: null, peak_power: null }, history: [], performance: null },
};
const SCENES = [[Road, roadFacts, ROADS], [Room, roomFacts, ROOMS]];
const place = (width) => fake({ clientWidth: width });

test("every state draws in every light, on a phone and wide", () => {
  for (const [Kind, factsOf, states] of SCENES) {
    for (const width of [300, 390, 599, 600, 1200]) {
      for (const [name, details] of Object.entries(states)) {
        const scene = new Kind(place(width), fakePictures());
        for (const light of LIGHTS) {
          scene.update(factsOf(details), light);
          for (let i = 0; i < 70; i++) scene.frame(1 / 60);
          scene.still();
        }
        assert.ok(scene.pen.calls > 100, name);
        assert.doesNotMatch(scene.pen.words.join(" "), /NaN|undefined|null/, name);
      }
    }
  }
});

test("the numbers over the bars always have their unit", () => {
  for (const [width, words] of [[390, ["268", "W", "22.4", "kJ"]], [900, ["268 W", "", "22.4 kJ", ""]]]) {
    const scene = new Room(place(width), fakePictures());
    scene.update(roomFacts(base), "day");
    const said = ["threshold", "high"].flatMap((t) => ["b", "span"].map((n) => scene.el.querySelector(`.at-${t} ${n}`).textContent));
    assert.deepEqual(said, words);
  }
});

test("moving ends where a still picture is", () => {
  const facts = roadFacts(ROADS.behind), moving = new Road(place(900), fakePictures()), still = new Road(place(900), fakePictures());
  for (const scene of [moving, still]) scene.update(facts, "day");
  for (let i = 0; i < 1200; i++) moving.frame(1 / 60);
  still.still();
  assert.ok(Math.abs(moving.gap - still.gap) < 0.01);
  assert.ok(Math.abs(moving.tanks.low.level - still.tanks.low.level) < 0.001);
  assert.equal(still.gap, facts.gap);
});

test("a slow frame doesn't throw the water about", () => {
  const road = new Road(place(900), fakePictures());
  road.update(roadFacts(ROADS.behind), "day");
  for (let i = 0; i < 300; i++) road.frame(0.1);
  assert.ok(Math.abs(road.tanks.low.level - (50 / 80) * 0.94) < 0.001);
});

test("a scene out of view goes on without drawing", () => {
  const road = new Road(place(900), fakePictures());
  road.update(roadFacts(ROADS.behind), "day");
  road.frame(1 / 60);
  road.away = true;
  const { calls } = road.pen, { way } = road;
  road.frame(1 / 60);
  assert.equal(road.pen.calls, calls);
  assert.ok(road.way > way);
});

test("the light fades over, once the new pictures are there, and the old ones go", () => {
  const pictures = fakePictures(), road = new Road(place(900), pictures), { get } = pictures;
  road.update(roadFacts(ROADS.behind), "day");
  road.frame(1 / 60);
  pictures.get = (name, light) => ({ ...get.call(pictures, name, light), ...(light === "night" && { ok: false }) });
  road.update(roadFacts(ROADS.behind), "night");
  for (let i = 0; i < 120; i++) road.frame(1 / 60);
  assert.equal(road.fade.t, 0);
  assert.equal(road.el.attrs["data-light"], "day");
  pictures.get = get;
  road.frame(1 / 60);
  assert.ok(road.fade.t > 0 && road.fade.t < 1);
  for (let i = 0; i < 60; i++) road.frame(1 / 60);
  assert.deepEqual([road.fade.t, road.fade.from, pictures.tidied], [1, null, 1]);
});

test("the old light stays while the new one can't be had", () => {
  const pictures = fakePictures(["block-night"]), road = new Road(place(900), pictures);
  road.update(roadFacts(ROADS.behind), "day");
  road.frame(1 / 60);
  road.update(roadFacts(ROADS.behind), "night");
  for (let i = 0; i < 120; i++) road.frame(1 / 60);
  road.still();
  assert.deepEqual([road.fade.t, road.el.attrs["data-light"], road.el.classList.contains("nopic")], [0, "day", false]);
});

test("a picture that failed is asked for again, less and less often", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  let up = false, asked = 0;
  globalThis.document = { createElement: () => fake() };
  globalThis.Image = class { decode() { asked++; return up ? Promise.resolve() : Promise.reject(new Error("down")); } };
  const settle = async () => { for (let i = 0; i < 20; i++) await Promise.resolve(); };
  try {
    const pictures = new Pictures(), scene = { uses: () => ["block-day"], arrived() {} };
    pictures.watchers.add(scene);
    const picture = pictures.get("block", "day");
    await settle();
    assert.deepEqual([picture.bad, asked], [true, 2]);
    t.mock.timers.tick(15000);
    await settle();
    assert.equal(asked, 4);
    t.mock.timers.tick(15000);
    await settle();
    assert.equal(asked, 4);
    up = true;
    t.mock.timers.tick(15000);
    await settle();
    t.mock.timers.tick(20);
    await settle();
    assert.deepEqual([picture.ok, picture.bad], [true, false]);
  } finally {
    delete globalThis.Image;
    delete globalThis.document;
  }
});

test("a picture that loaded is used, even when decode() refuses it", async () => {
  globalThis.document = { createElement: () => fake() };
  globalThis.Image = class { complete = true; naturalWidth = 10; decode() { return Promise.reject(new Error("busy")); } };
  try {
    const picture = new Pictures().get("block", "day");
    await new Promise((done) => setTimeout(done, 60));
    assert.deepEqual([picture.ok, picture.bad], [true, false]);
  } finally {
    delete globalThis.Image;
    delete globalThis.document;
  }
});

test("without its picture the scene is only words, and nothing breaks", () => {
  for (const [Kind, factsOf, states] of SCENES) {
    const [details] = Object.values(states), probe = new Kind(place(390), fakePictures());
    probe.update(factsOf(details), "day");
    const names = probe.needs();
    for (const missing of [names, ...names.map((n) => [n])]) {
      const scene = new Kind(place(390), fakePictures(missing));
      scene.update(factsOf(details), "day");
      for (let i = 0; i < 5; i++) scene.frame(1 / 30);
      assert.equal(scene.waiting, false);
      assert.equal(scene.el.classList.contains("nopic"), missing.includes(scene.base));
    }
  }
});

test("every picture a scene asks for is in the package, and none is left over or huge", () => {
  const asked = new Set();
  for (const [Kind, factsOf, states] of SCENES) {
    for (const details of Object.values(states)) {
      for (const light of LIGHTS) {
        const scene = new Kind(place(390), fakePictures());
        scene.update(factsOf(details), light);
        for (const name of scene.needs()) asked.add(`${name}-${light}.avif`);
      }
    }
  }
  for (const name of asked) assert.ok(existsSync(new URL(name, FOLDER)), name);
  const files = readdirSync(FOLDER), sizes = files.map((f) => statSync(new URL(f, FOLDER)).size);
  assert.deepEqual(files.filter((f) => !asked.has(f)), []);
  assert.ok(Math.max(...sizes) < 700_000);
  assert.ok(sizes.reduce((a, b) => a + b) < 9_000_000);
});
