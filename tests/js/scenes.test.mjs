// The rules of the road and the training room: what they show, and what they leave out.
import { test } from "node:test";
import assert from "node:assert/strict";
import { gapOf, lightNow, roadFacts, roomFacts, tank } from "../../custom_components/pace_rider/frontend/core.js";

const load = (low, high, peak) => ({ low, high, peak, total: low + high + peak });
const NOW = "2026-12-23";
const day = (ago) => new Date(Date.parse(`${NOW}T00:00:00Z`) - ago * 864e5).toISOString().slice(0, 10);

test("light: chosen, by the sun, or by the theme", () => {
  assert.equal(lightNow("dusk", 40, false), "dusk");
  assert.deepEqual([40, 6.1, 6, -6, -6.1].map((e) => lightNow("sun", e, false)), ["day", "day", "dusk", "dusk", "night"]);
  assert.deepEqual([lightNow(undefined, undefined, true), lightNow(undefined, null, false)], ["night", "day"]);
});

test("gap: none on pace, and never off the road", () => {
  assert.deepEqual([0, 0.05, null, undefined, NaN].map(gapOf), [0, 0, 0, 0, 0]);
  assert.ok(gapOf(0.5) > 1.7 && gapOf(-0.5) < -1.7);
  assert.equal(gapOf(9), 6);
});

test("tank: filling, past the target, rest and no target", () => {
  assert.deepEqual(tank(50, 80), { level: 0.625, line: null, rest: false, number: "50", of: "of 80" });
  const past = tank(94, 80);
  assert.equal(past.level, 1);
  assert.ok(past.line > 0.8 && past.line < 0.9);
  assert.deepEqual([tank(0, 0).number, tank(0, 0).of], ["Rest", ""]);
  assert.deepEqual([tank(5, null).number, tank(5, null).of, tank(5, null).level], ["5", "", 0]);
  assert.equal(tank(null, null).number, "–");
});

const TODAY = { target: load(80, 9, 3), done: load(50, 4, 0), left: load(30, 5, 3) };

test("road: behind, on pace and ahead", () => {
  const facts = (pace) => roadFacts({ pace: { kind: "pacer", ...pace }, today: TODAY });
  const behind = facts({ state: "behind", position: -0.6, xss: -218, hours: -3.9 });
  assert.deepEqual([behind.title, behind.colour, behind.tag, behind.rpm, behind.alone], ["Behind", "behind", "−218 XSS", 50, false]);
  assert.ok(behind.gap < 0);
  const ahead = facts({ state: "ahead", position: 0.5, xss: 164, hours: 2.8 });
  assert.deepEqual([ahead.colour, ahead.tag], ["ahead", "+164 XSS"]);
  const pace = facts({ state: "on_pace", position: 0.02, xss: 3, hours: 0 });
  assert.deepEqual([pace.colour, pace.tag, pace.gap], ["pace", "", 0]);
  assert.deepEqual([pace.left, pace.sum], ["38 XSS left today", "54 of 92 XSS"]);
});

test("road: a plan has no XSS, and keeps its words", () => {
  const plan = roadFacts({ pace: { kind: "plan", state: "ahead", position: 0.4, completion: 1.24, day: 12, total_days: 90, outlook: "on_track", xss: null }, today: TODAY });
  assert.equal(plan.tag, "");
  assert.match(plan.line, /124% of the planned load.*day 12 of 90.*on track/);
});

test("road: without a pace reading you ride alone", () => {
  const key = roadFacts({ today: TODAY });
  assert.deepEqual([key.title, key.alone, key.colour, key.gap], ["Today", true, "grey", 0]);
  const none = roadFacts({ pace: { kind: "pacer", state: "no_data", position: 0, xss: null, hours: null, starts_in: 5 }, today: TODAY });
  assert.deepEqual([none.title, none.alone, none.note], ["No pace reading yet", true, "Your plan starts in 5 days"]);
});

test("road: before the day's figures, and without a target", () => {
  const early = roadFacts({ today: null });
  assert.match(early.left, /Waiting/);
  assert.equal(early.tanks.low.level, 0);
  const none = roadFacts({ today: { target: load(null, null, null), done: load(5, 0, 0), left: {} } });
  assert.equal(none.sum, "");
  assert.doesNotMatch(JSON.stringify([early, none]), /NaN|undefined/);
});

const history = Array.from({ length: 200 }, (_, i) => ({
  day: day(200 - i), planned: false, threshold_power: 250 + i / 10, high_intensity_energy: 22, peak_power: 1000 + (i % 7),
}));
const FIT = { threshold: 268, high_intensity: 22.4, peak_power: 1043 };
const room = (more = {}) => roomFacts({ today_date: NOW, fitness: FIT, history, breakthroughs: [], performance: null, ...more });

test("room: the title follows the threshold, or a breakthrough", () => {
  const at = (threshold) => room({ fitness: { ...FIT, threshold } }).title;
  const month = history.find((p) => p.day === day(30)).threshold_power;
  assert.deepEqual([at(month * 1.021), at(month * 1.019), at(month * 0.981), at(month * 0.979)],
    ["Getting stronger", "Holding steady", "Holding steady", "Fading a little"]);
  for (const [ago, title] of [[0, "Breakthrough"], [3, "Breakthrough"], [4, "Getting stronger"]]) {
    const found = room({ breakthroughs: [day(ago)], fitness: { ...FIT, threshold: month * 1.1 } });
    assert.deepEqual([found.title, found.gold], [title, ago <= 3]);
  }
  assert.equal(room({ breakthroughs: [day(9)] }).line, "Last breakthrough 9 days ago");
  assert.equal(room({ breakthroughs: [day(1)], performance: { medal: "silver" } }).line, "Yesterday, a silver medal");
  assert.equal(room().line, "");
});

test("room: tubes are filled against the rider's own year", () => {
  const { threshold, high } = room({ fitness: { ...FIT, threshold: 280 } }).tubes;
  assert.ok(Math.abs(threshold.level - 0.9) < 1e-9);
  assert.ok(threshold.mark < threshold.level && threshold.mark > 0.25);
  assert.match(threshold.change, /^\+\d+ W in 30 days$/);
  assert.deepEqual([threshold.best, threshold.top], ["Best in a year", threshold.level]);
  const below = room({ fitness: { ...FIT, threshold: 252 } }).tubes.threshold;
  assert.equal(below.best, "Best 270 W");
  assert.ok(below.top > below.level && below.top <= 1);
  assert.equal(high.text, "22.4 kJ");
  assert.equal(high.change, "+0.4 kJ in 30 days");
  assert.equal(room({ fitness: { ...FIT, high_intensity: 22.01 } }).tubes.high.change, "Steady for 30 days");
});

const highOn = (days, today = 15) => room({
  fitness: { ...FIT, high_intensity: today }, history: days.map(([ago, high]) => ({ day: day(ago), high_intensity_energy: high })),
}).tubes.high;

test("room: a jump that is gone within days is not a best", () => {
  const high = highOn([[300, 22.5], [130, 19], [127, 19.2], [125, 34], [124, 34.6], [122, 12], [118, 14.5], [30, 14]]);
  assert.equal(high.best, "Best 22.5 kJ");
  assert.ok(Math.abs(high.top - 0.9) < 1e-9);
});

test("room: a best that fades slowly, or that came just now, still counts", () => {
  assert.equal(highOn([[100, 15], [98, 24], [95, 23.5], [90, 22], [60, 18]]).best, "Best 24.0 kJ");
  assert.equal(highOn([[100, 15], [98, 24], [60, 15]]).best, "Best 24.0 kJ", "nothing measured soon after it");
  assert.equal(highOn([[40, 15], [2, 15]], 24).best, "Best in a year");
});

test("room: the arrow of 30 days ago never stands on such a jump", () => {
  const high = highOn([[60, 15], [32, 15], [30, 32], [28, 15]]);
  assert.equal(high.change, "Steady for 30 days");
});

test("room: a new rider has tubes without marks", () => {
  const { tubes, title } = room({ history: history.slice(-10) });
  assert.equal(title, "Your numbers");
  for (const t of Object.values(tubes)) assert.deepEqual([t.level, t.mark, t.change, t.best, t.top], [0.6, null, "", "", null]);
});

test("room: no mark when nothing was measured about 30 days ago", () => {
  const { threshold } = room({ history: history.filter((p) => p.day < day(60) || p.day > day(10)) }).tubes;
  assert.deepEqual([threshold.mark, threshold.change], [null, ""]);
  assert.ok(threshold.level > 0);
});

const P = {
  last_ride: { name: "Hill repeats", day: day(1), xss: 118, rating: "Very Hard", deep: 1, limit: true, time: 1440, power: 412 },
  medal: "gold", curve: [[5, 902], [300, 326], [1200, 272]], ride_curve: [[5, 610], [300, 326]], new_best: [300, 326],
};

test("room: the last ride, and how deep it went", () => {
  const { ride, screen } = room({ performance: P });
  assert.deepEqual([ride.name, ride.about, ride.near, ride.note, ride.deep],
    ["Hill repeats", "Yesterday, very hard, 118 XSS", "You went to your limit", "After 24 min, at 412 W", 1]);
  assert.deepEqual([screen.title, screen.value, screen.mine.length], ["New best at 5 min", "326 W", 2]);
  const deep = (d) => room({ performance: { ...P, last_ride: { ...P.last_ride, limit: false, deep: d } } }).ride;
  assert.deepEqual([0.95, 0.94, 0.4, 0.39].map((d) => deep(d).near),
    ["You went to your limit", "Not to your limit", "Not to your limit", "Far from your limit"]);
  assert.equal(deep(0.5).note, "");
});

test("room: at the limit with reserve left, no share is said", () => {
  const { ride } = room({ performance: { ...P, last_ride: { ...P.last_ride, deep: 0.5 } } });
  assert.deepEqual([ride.near, ride.deep, ride.share], ["You went to your limit", 1, ""]);
  assert.equal(room({ performance: P }).ride.share, "100% of your reserve used");
});

test("room: the screen has words, and says how far back it goes", () => {
  assert.equal(room({ performance: P }).screen.words, "New best at 5 min: 326 W. Best power over 90 days: 5 s 902 W, 5 min 326 W, 20 min 272 W.");
  assert.equal(room().screen.title, "Threshold, 90 days");
  const short = room({ history: history.slice(-10) }).screen;
  assert.deepEqual([short.title, short.line[0][0]], ["Threshold", -10]);
});

test("room: what Xert leaves out is left out", () => {
  const bare = { name: "Ride", day: null, xss: null, rating: null, deep: null, limit: false, time: null, power: null };
  const { ride, screen } = room({ performance: { last_ride: bare, medal: null, curve: [], ride_curve: [], new_best: null } });
  assert.deepEqual([ride.about, ride.deep, ride.near], ["", null, ""]);
  assert.equal(screen.kind, "threshold");
  assert.ok(screen.line.length > 50);
  const nothing = roomFacts({ today_date: NOW, fitness: null, history: [], performance: null });
  assert.deepEqual([nothing.title, nothing.tubes, nothing.ride, nothing.screen.line], ["Your numbers", {}, null, []]);
  assert.doesNotMatch(JSON.stringify([ride, screen, nothing]), /NaN|undefined/);
});
