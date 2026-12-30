// Which card shows what, and to whom.
import { test } from "node:test";
import assert from "node:assert/strict";
import { fake } from "./fake.mjs";

// The little of a browser that defining the cards needs.
const defined = new Map();
globalThis.HTMLElement = class {
  constructor() { this.style = {}; this.events = []; }
  attachShadow() { return (this.shadowRoot = fake()); }
  dispatchEvent(e) { this.events.push(e); }
  appendChild(c) { this.child = c; }
};
globalThis.CustomEvent = class { constructor(type, init) { Object.assign(this, { type }, init); } };
globalThis.customElements = { get: (k) => defined.get(k), define: (k, v) => defined.set(k, v) };
globalThis.window = globalThis;
globalThis.document = {
  createElement: (tag) => Object.assign(fake(), { tag, on: {}, addEventListener(k, f) { this.on[k] = f; } }),
};
console.info = () => {};

const { chooseAccount, sectionsFor, html, Feed, editorSchema } = await import(
  "../../custom_components/pace_rider/frontend/cards.js");

const FULL = { prefix: "pace_rider", name: "Rider One", access: "full", entities: {}, updated: {} };
const BASIC = { prefix: "pace_rider_ali", name: "Ali", access: "basic", entities: {}, updated: {} };
const load = (low, high, peak) => ({ low, high, peak, total: low + high + peak });
const DETAILS = {
  today_date: "2026-12-23",
  updated: { fitness: "2026-12-23T12:00:00Z", today: "2026-12-23T12:00:00Z", pace: "2026-12-23T12:00:00Z" },
  fitness: {
    status: "Fresh", stars: 3.4, level: "Competitive", threshold: 268.4, high_intensity: 22.4, peak_power: 1043.2,
    training: load(80, 5, 1), recovery: load(60, 4, 1), recovery_hours: 14,
  },
  pace: { kind: "pacer", state: "behind", position: -0.52, xss: -218, hours: -3.9 },
  today: {
    target: load(80, 9, 3), done: load(50, 4, 0), left: load(30, 5, 3), reason: "You are fresh.",
    workout: { name: "Steady tempo" },
    suggestions: [
      { name: "Steady tempo", duration: 3600, xss: 51 },
      { name: "Short climbs", duration: 4500, xss: 69, rating: "Difficult", fit: "Good" },
    ],
  },
  week: [
    { day: "2026-12-21", target: 68, planned: null, done: 80, kind: "target" },
    { day: "2026-12-22", target: 0, planned: null, done: 0, kind: "rest" },
    { day: "2026-12-23", target: 92, planned: null, done: 54, kind: "target" },
    { day: "2026-12-25", target: null, planned: 120, done: 0, kind: "planned" },
  ],
  history: [
    { day: "2026-12-01", planned: false, threshold_power: 266, training_load: 80 },
    { day: "2026-12-23", planned: false, threshold_power: 268, training_load: 86 },
  ],
  breakthroughs: ["2026-12-01"],
};
const context = (more = {}) => ({ details: DETAILS, account: FULL, dark: true, first: 1, config: {}, ui: {}, ...more });
const text = (markup) => markup.replace(/<style>.*?<\/style>/gs, "").replace(/<[^>]+>/g, " ").replaceAll("&#39;", "'").replace(/\s+/g, " ").trim();

test("chooseAccount: the first when unset, the chosen one, or missing", () => {
  assert.deepEqual(chooseAccount([FULL, BASIC], {}), { account: FULL, status: "ok" });
  assert.deepEqual(chooseAccount([FULL, BASIC], { account: "pace_rider_ali" }), { account: BASIC, status: "ok" });
  assert.deepEqual(chooseAccount([FULL], { account: "nobody" }), { account: null, status: "missing" });
  assert.deepEqual(chooseAccount([], {}), { account: null, status: "none" });
  assert.deepEqual(chooseAccount(null, {}), { account: null, status: "loading" });
});

test("sectionsFor: basic access leaves out what a key can't reach", () => {
  assert.deepEqual(sectionsFor(FULL), ["pace", "today", "fitness", "graph", "week"]);
  assert.deepEqual(sectionsFor(BASIC), ["today", "fitness", "graph"]);
});

test("six cards and their editor are defined, and offered in the card picker", () => {
  const types = ["pace-rider-card", "pace-rider-pace-card", "pace-rider-today-card", "pace-rider-fitness-card", "pace-rider-graph-card", "pace-rider-week-card"];
  for (const type of types) {
    const card = defined.get(type);
    assert.ok(card, type);
    assert.equal(card.getConfigElement().tag, "pace-rider-card-editor");
    assert.deepEqual(card.getStubConfig(), {});
    const element = new card();
    assert.ok(element.getCardSize() > 0);
    assert.ok(element.getGridOptions().min_columns);
  }
  assert.deepEqual(new Set(window.customCards.map((c) => c.type)), new Set(types));
  assert.ok(window.customCards.every((c) => c.name.includes("Xert") && c.description && c.preview));
});

const settle = () => new Promise((resolve) => setTimeout(resolve, 5));
const hassWith = (accounts, details = DETAILS, calls = []) => ({
  states: {}, themes: { darkMode: true }, locale: { first_weekday: "monday" }, config: { time_zone: "UTC" },
  callWS: async (msg) => { calls.push(msg); return msg.type === "pace_rider/accounts" ? structuredClone(accounts) : details; },
});

async function show(type, accounts, { config = {}, preview = false } = {}) {
  const card = new (defined.get(type))();
  card.feed = new Feed();
  card.setConfig(config);
  card.preview = preview;
  card.hass = hassWith(accounts);
  await settle();
  return card;
}

test("a section the account can't fill hides on a dashboard and explains itself in the editor", async () => {
  const hidden = await show("pace-rider-pace-card", [BASIC]);
  assert.equal(hidden.hidden, true);
  assert.equal(text(hidden.shadowRoot.innerHTML), "");
  const explained = await show("pace-rider-pace-card", [BASIC], { preview: true });
  assert.equal(explained.hidden, false);
  assert.match(text(explained.shadowRoot.innerHTML), /needs your own Xert app/);
});

test("an unknown account is said plainly", async () => {
  const card = await show("pace-rider-fitness-card", [FULL], { config: { account: "nobody" } });
  assert.match(text(card.shadowRoot.innerHTML), /Account not found/);
  const none = await show("pace-rider-fitness-card", []);
  assert.match(text(none.shadowRoot.innerHTML), /No Xert account is connected/);
});

test("while Xert is down, the account isn't called missing, and the card fills in later", async () => {
  const waiting = { ...FULL, state: "waiting" }, calls = [];
  for (const config of [{}, { account: "pace_rider" }]) {
    const card = await show("pace-rider-fitness-card", [waiting], { config });
    assert.match(text(card.shadowRoot.innerHTML), /Waiting for Xert/);
  }
  const stopped = await show("pace-rider-fitness-card", [{ ...FULL, state: "stopped" }]);
  assert.match(text(stopped.shadowRoot.innerHTML), /needs attention/);

  const card = new (defined.get("pace-rider-fitness-card"))(), hass = hassWith([waiting], DETAILS, calls);
  card.feed = new Feed();
  card.setConfig({});
  card.hass = hass;
  await settle();
  card.hass = { ...hass };
  await settle();
  assert.deepEqual(calls.map((c) => c.type), ["pace_rider/accounts"]); // Nothing to read yet, and no hammering.
  waiting.state = "ok";
  card.feed.tick(Date.now() + 15000);
  await settle();
  assert.match(text(card.shadowRoot.innerHTML), /268 W/);
});

test("fitness: values with units, and no empty places on basic access", () => {
  const full = text(html.fitness(context()));
  for (const part of ["268 W", "22.4 kJ", "1,043 W", "Fresh", "3.4", "Competitive", "14 h"]) assert.ok(full.includes(part), part);
  const basic = { ...DETAILS.fitness, stars: null, level: null, recovery_hours: null };
  const markup = text(html.fitness(context({ details: { ...DETAILS, fitness: basic } })));
  assert.doesNotMatch(markup, /null|NaN|–|Recovered/);
});

test("fitness: the status is Xert's, not a claim about the rider", () => {
  assert.match(text(html.fitness(context())), /Xert's status/);
});

const today = (more) => html.today(context({ details: { ...DETAILS, today: { ...DETAILS.today, ...more } } }));

test("today: what is left, why, the workout and the alternatives", () => {
  const words = text(today({}));
  for (const part of ["38 XSS left today", "You are fresh.", "Steady tempo", "Short climbs", "1 h 15 min", "69 XSS"]) {
    assert.ok(words.includes(part), part);
  }
  assert.equal(words.match(/Steady tempo/g).length, 1); // Not again among the alternatives.
});

test("today: done, past it, and a rest day", () => {
  assert.match(text(today({ done: load(80, 9, 3), left: load(0, 0, 0) })), /Today's target is done\./);
  assert.match(text(today({ done: load(120, 9, 3), left: load(0, 0, 0) })), /You've gone past it/);
  assert.match(text(today({ target: load(0, 0, 0), done: load(0, 0, 0), left: load(0, 0, 0) })), /Rest day/);
});

test("today: without a workout of the day, the best suggestion takes its place", () => {
  assert.match(text(today({ workout: null })), /Suggested today Steady tempo/);
  assert.doesNotMatch(text(today({ workout: null, suggestions: [] })), /Suggested|undefined/);
});

test("today: just after midnight it waits for the new day", () => {
  assert.match(text(html.today(context({ details: { ...DETAILS, today: null } }))), /Waiting for today's figures/);
});

test("week: done, rest, planned and no target", () => {
  const words = text(html.week(context()));
  assert.match(words, /Mon 80 of 68/);
  assert.match(words, /Tue Rest/);
  assert.match(words, /Wed 54 of 92/);
  assert.match(words, /Fri 120 planned/);
  assert.match(words, /Sat No target/);
  assert.match(words, /134 of 280 XSS/);
});

test("names from Xert can't add markup", () => {
  const bad = "<img src=x onerror=alert(1)>";
  const workout = { name: bad, description: bad, suitability: bad, rating: bad, duration: 60, xss: 1 };
  const markup = today({ reason: bad, workout, suggestions: [{ ...workout, name: `${bad}2` }] })
    + html.fitness(context({ details: { ...DETAILS, fitness: { ...DETAILS.fitness, status: bad, level: bad } } }));
  assert.doesNotMatch(markup, /<img/);
  assert.match(markup, /&lt;img/);
});

test("the editor asks for an account only when there is a choice", () => {
  const names = (type, accounts) => editorSchema(type, accounts).map((f) => f.name);
  assert.deepEqual(names("pace-rider-pace-card", [FULL]), ["motion"]);
  assert.deepEqual(names("pace-rider-pace-card", [FULL, BASIC]), ["account", "motion"]);
  assert.deepEqual(names("pace-rider-graph-card", [FULL]), ["range"]);
  assert.deepEqual(names("pace-rider-card", [FULL]), ["motion", "range"]);
  assert.deepEqual(names("pace-rider-fitness-card", [FULL]), []);
});

test("cards share one request, and read again when the last update changes", async () => {
  const calls = [], feed = new Feed(), account = { ...FULL, entities: { "account.last_update": "sensor.x" } };
  const hass = hassWith([account], DETAILS, calls);
  hass.states = { "sensor.x": { state: "1" } };
  const cards = [1, 2, 3].map(() => {
    const card = new (defined.get("pace-rider-fitness-card"))();
    card.feed = feed;
    card.setConfig({});
    card.hass = hass;
    return card;
  });
  await settle();
  assert.deepEqual(calls.map((c) => c.type), ["pace_rider/accounts", "pace_rider/details"]);
  for (const card of cards) card.hass = { ...hass };
  await settle();
  assert.equal(calls.length, 2);
  for (const card of cards) card.hass = { ...hass, states: { "sensor.x": { state: "2" } } };
  await settle();
  assert.equal(calls.length, 4);
});

test("a failed request is not the end: the feed asks again", async () => {
  let fail = true;
  const feed = new Feed(), hass = hassWith([FULL]);
  const { callWS } = hass;
  hass.callWS = (msg) => (fail ? Promise.reject(new Error("starting")) : callWS(msg));
  const card = new (defined.get("pace-rider-fitness-card"))();
  card.feed = feed;
  card.setConfig({});
  card.hass = hass;
  await settle();
  assert.match(text(card.shadowRoot.innerHTML), /Reading from Xert/);
  fail = false;
  feed.tick(Date.now() + 61000);
  await settle();
  assert.match(text(card.shadowRoot.innerHTML), /268 W/);
});
