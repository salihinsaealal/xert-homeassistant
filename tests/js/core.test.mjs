// What the cards say and how full things are. Run: node --test tests/js/*.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import {
  look, bucket, paceText, weekOf, series, ticks, isStale, fmt, duration, firstWeekday,
} from "../../custom_components/pace_rider/frontend/core.js";

const near = (a, b) => assert.ok(Math.abs(a - b) < 1e-9, `${a} is not ${b}`);

test("look: colour and cadence of each state", () => {
  assert.deepEqual(look("behind"), { colour: "behind", rpm: 50 });
  assert.deepEqual(look("slightly_behind"), { colour: "pace", rpm: 90 });
  assert.deepEqual(look("on_pace"), { colour: "pace", rpm: 90 });
  assert.deepEqual(look("ahead"), { colour: "ahead", rpm: 110 });
  assert.deepEqual(look("no_data"), { colour: "pace", rpm: 90 });
  assert.deepEqual(look("something new"), { colour: "pace", rpm: 90 });
});

test("bucket: under the target", () => {
  const b = bucket(38, 62);
  near(b.level, 38 / 62);
  assert.deepEqual([b.targetLine, b.extra, b.rest], [null, 0, false]);
});

test("bucket: past the target the water rises above the line", () => {
  const b = bucket(78, 62);
  assert.equal(b.level, 1);
  assert.ok(b.targetLine < b.level);
  assert.equal(b.extra, 16);
});

test("bucket: exactly at the target has no line or extra", () => {
  assert.deepEqual(bucket(62, 62), { level: 1, targetLine: null, extra: 0, rest: false });
});

test("bucket: a rest day, with and without a ride", () => {
  assert.deepEqual(bucket(0, 0), { level: 0, targetLine: null, extra: 0, rest: true });
  assert.deepEqual(bucket(12, 0), { level: 0, targetLine: null, extra: 12, rest: true });
});

test("bucket: unknown values never give NaN", () => {
  assert.equal(bucket(null, 62).level, 0);
  for (const b of [bucket(null, null), bucket(5, null), bucket(undefined, undefined)]) {
    assert.deepEqual([b.level, b.extra, b.rest], [0, 0, false]);
  }
});

test("paceText: the pacer", () => {
  assert.deepEqual(paceText({ kind: "pacer", state: "behind", xss: -218, hours: -3.9 }), {
    title: "Behind", line: "218 XSS behind pace, about 3.9 h of riding", note: "",
  });
  assert.equal(paceText({ kind: "pacer", state: "ahead", xss: 294, hours: 5 }).line, "294 XSS ahead of pace, about 5 h of riding");
  assert.equal(paceText({ kind: "pacer", state: "on_pace", xss: -3, hours: -0.1 }).line, "Right on your program's pace");
  assert.equal(paceText({ kind: "pacer", state: "behind", xss: -218, hours: null }).line, "218 XSS behind pace");
});

test("paceText: a plan", () => {
  const plan = { kind: "plan", state: "slightly_behind", completion: 0.74, day: 21, total_days: 240, outlook: "on_track" };
  assert.equal(paceText(plan).title, "Slightly behind");
  assert.equal(paceText(plan).line, "74% of the planned load done so far, day 21 of 240. Xert's outlook: on track");
  assert.equal(paceText({ ...plan, outlook: null }).line, "74% of the planned load done so far, day 21 of 240");
  assert.equal(paceText({ ...plan, state: "no_data", completion: null }).line, "Day 21 of 240. Xert's outlook: on track");
});

test("paceText: before a plan starts", () => {
  const pace = { kind: "pacer", state: "behind", xss: -50, hours: -1 };
  assert.equal(paceText({ ...pace, starts_in: 5 }).note, "Your plan starts in 5 days");
  assert.equal(paceText({ ...pace, starts_in: 1 }).note, "Your plan starts tomorrow");
});

test("paceText: nothing to say yet", () => {
  assert.equal(paceText({ kind: "plan", state: "no_data" }).title, "No training due yet");
  assert.equal(paceText({ kind: "pacer", state: "no_data" }).title, "No pace reading yet");
});

const day = (d, more = {}) => ({ day: d, target: 60, planned: null, done: 0, kind: "target", ...more });

test("weekOf: starts on the reader's first weekday", () => {
  const days = [day("2026-12-20", { done: 5 }), day("2026-12-21"), day("2026-12-26")];
  const monday = weekOf(days, "2026-12-23", 1), sunday = weekOf(days, "2026-12-23", 0);
  assert.deepEqual([monday[0].day, monday[6].day, monday.length], ["2026-12-21", "2026-12-27", 7]);
  assert.deepEqual([sunday[0].day, sunday[6].day, sunday[0].done], ["2026-12-20", "2026-12-26", 5]);
  assert.deepEqual(monday.map((d) => d.today), [false, false, true, false, false, false, false]);
  assert.deepEqual([monday[1].kind, monday[1].done], ["none", 0]);
  assert.equal(weekOf([], "2026-12-20", 1)[0].day, "2026-12-14");
  assert.equal(weekOf([], "2027-01-01", 1)[0].day, "2026-12-28");
});

test("firstWeekday: from the Home Assistant profile", () => {
  assert.equal(firstWeekday({ first_weekday: "sunday" }), 0);
  assert.equal(firstWeekday({ first_weekday: "saturday" }), 6);
  assert.equal(firstWeekday({ first_weekday: "language", language: "xx-nonsense-" }), 1);
  assert.equal(firstWeekday(undefined), 1);
});

const HISTORY = [
  { day: "2026-09-01", planned: false, threshold_power: 250 },
  { day: "2026-12-01", planned: false, threshold_power: 266 },
  { day: "2026-12-21", planned: false },
  { day: "2026-12-23", planned: false, threshold_power: 268 },
  { day: "2026-12-25", planned: true, threshold_power: 269 },
];

test("series: past, planned and breakthroughs, by days from today", () => {
  const s = series(HISTORY, "threshold_power", 30, "2026-12-23", ["2026-09-01", "2026-12-01"]);
  assert.deepEqual(s.past.map((p) => [p.at, p.value]), [[-22, 266], [0, 268]]);
  assert.deepEqual(s.planned.map((p) => [p.at, p.value]), [[2, 269]]);
  assert.deepEqual(s.breakthroughs.map((p) => p.at), [-22]);
});

test("series: without planned points or any at all", () => {
  assert.deepEqual(series(HISTORY.slice(0, 4), "threshold_power", 365, "2026-12-23").planned, []);
  assert.deepEqual(series([], "form", 90, "2026-12-23"), { past: [], planned: [], breakthroughs: [] });
});

test("ticks: round numbers that cover the range, also when it is flat", () => {
  assert.deepEqual(ticks(243, 271), [240, 250, 260, 270, 280]);
  for (const list of [ticks(260, 260), ticks(0, 0), ticks(-20, 35)]) {
    assert.ok(list.length >= 2 && list.length <= 7);
    assert.ok(list.every(Number.isFinite));
  }
  assert.ok(ticks(-20, 35).includes(0));
});

test("isStale: over two hours, or never read", () => {
  const now = Date.parse("2026-12-23T12:00:00Z");
  assert.equal(isStale("2026-12-23T10:01:00+00:00", now), false);
  assert.equal(isStale("2026-12-23T09:59:00+00:00", now), true);
  assert.equal(isStale(null, now), true);
});

test("fmt and duration", () => {
  assert.deepEqual([fmt(0), fmt(5.44), fmt(5), fmt(38.2), fmt(-3.94), fmt(null)], ["0", "5.4", "5", "38", "-3.9", "–"]);
  assert.deepEqual([duration(3900), duration(3600), duration(2700), duration(null)], ["1 h 5 min", "1 h", "45 min", ""]);
});
