// Pace Rider cards: what they say and how full things are. No browser needed; tested with node --test.

export const CADENCE = { behind: 50, slightly_behind: 90, on_pace: 90, no_data: 90, ahead: 110 };
const TITLES = {
  behind: "Behind", slightly_behind: "Slightly behind", on_pace: "On pace", ahead: "Ahead", no_data: "No training due yet",
};
const OUTLOOKS = { on_track: "on track", at_risk: "at risk", unknown: "not known yet" };
const RIGHT_ON = 8; // XSS. Closer than this to the pace isn't worth a number.
const DAY = 86400000;

const known = (v) => typeof v === "number" && Number.isFinite(v);

/** The rider's colour and cadence. Only "ahead" and "behind" stand out. */
export function look(state) {
  const colour = state === "behind" || state === "ahead" ? state : "pace";
  return { colour, rpm: CADENCE[state] ?? 90 };
}

/** How full a load is. Past the target, the water is at the top and the target becomes a line below it. */
export function bucket(done, target) {
  const have = known(done) ? Math.max(0, done) : 0;
  if (!known(target)) return { level: 0, targetLine: null, extra: 0, rest: false };
  if (target <= 0) return { level: 0, targetLine: null, extra: have, rest: true };
  if (have > target * 1.01) return { level: 1, targetLine: target / have, extra: have - target, rest: false };
  return { level: Math.min(1, have / target), targetLine: null, extra: 0, rest: false };
}

/** A number as people write it: 5.4, 38, 1,043. */
export function fmt(value, digits = 1) {
  if (!known(value)) return "–";
  const rounded = Math.abs(value) < 10 ? Number(value.toFixed(digits)) : Math.round(value);
  return (rounded || 0).toLocaleString("en-US");
}

export function duration(seconds) {
  if (!known(seconds) || seconds <= 0) return "";
  const minutes = Math.round(seconds / 60), h = Math.floor(minutes / 60), m = minutes % 60;
  return [h && `${h} h`, m && `${m} min`].filter(Boolean).join(" ");
}

function pacerLine({ state, xss, hours }) {
  if (!known(xss)) return "";
  if (Math.abs(xss) < RIGHT_ON && state !== "behind" && state !== "ahead") return "Right on your program's pace";
  const riding = known(hours) && hours ? `, about ${fmt(Math.abs(hours))} h of riding` : "";
  return `${fmt(Math.abs(xss))} XSS ${xss < 0 ? "behind" : "ahead of"} pace${riding}`;
}

function planLine({ completion, day, total_days: total, outlook }) {
  const parts = [
    known(completion) && `${Math.round(completion * 100)}% of the planned load done so far`,
    known(day) && known(total) && `day ${day} of ${total}`,
  ].filter(Boolean).join(", ");
  const start = parts && parts[0].toUpperCase() + parts.slice(1);
  return [start, OUTLOOKS[outlook] && `Xert's outlook: ${OUTLOOKS[outlook]}`].filter(Boolean).join(". ");
}

/** The words of the pace card. */
export function paceText(pace) {
  const state = TITLES[pace.state] ? pace.state : "no_data";
  const title = state === "no_data" && pace.kind === "pacer" ? "No pace reading yet" : TITLES[state];
  const days = pace.starts_in;
  const note = !known(days) ? "" : days === 1 ? "Your plan starts tomorrow" : `Your plan starts in ${days} days`;
  return { title, line: pace.kind === "plan" ? planLine(pace) : pacerLine(pace), note };
}

// Dates are plain days, "2026-12-23", and counted in UTC so no clock change can shift them.
const parse = (iso) => Date.parse(`${iso}T00:00:00Z`);
const iso = (ms) => new Date(ms).toISOString().slice(0, 10);

/** The seven days around today, from the reader's first weekday (0 is Sunday). */
export function weekOf(days, today, first) {
  const byDay = new Map(days.map((d) => [d.day, d]));
  const now = parse(today);
  const start = now - ((new Date(now).getUTCDay() - first + 7) % 7) * DAY;
  return Array.from({ length: 7 }, (_, i) => {
    const day = iso(start + i * DAY);
    const empty = { day, target: null, planned: null, done: 0, kind: "none" };
    return { ...(byDay.get(day) || empty), today: day === today };
  });
}

const WEEKDAYS = ["sunday", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday"];

/** The first weekday in the reader's Home Assistant profile, or Monday. */
export function firstWeekday(locale) {
  const chosen = WEEKDAYS.indexOf(locale?.first_weekday);
  if (chosen >= 0) return chosen;
  try {
    const language = new Intl.Locale(locale.language);
    return (language.getWeekInfo?.() ?? language.weekInfo).firstDay % 7;
  } catch {
    return 1;
  }
}

/** One line of a graph, with each point placed by its days from today. */
export function series(history, key, days, today, breakthroughs = []) {
  const now = parse(today), special = new Set(breakthroughs);
  const points = history.filter((p) => known(p[key]))
    .map((p) => ({ day: p.day, at: Math.round((parse(p.day) - now) / DAY), value: p[key], planned: p.planned }));
  const past = points.filter((p) => !p.planned && p.at >= -days && p.at <= 0);
  return {
    past,
    planned: points.filter((p) => p.planned && p.at >= 0),
    breakthroughs: past.filter((p) => special.has(p.day)),
  };
}

/** Round numbers for a scale, from just below min to just above max. */
export function ticks(min, max) {
  if (!(max - min > 1e-9)) [min, max] = [min - 1, max + 1];
  const raw = (max - min) / 4, size = 10 ** Math.floor(Math.log10(raw));
  const step = size * [1, 2, 5, 10].find((n) => n * size >= raw * 0.999);
  const list = [];
  for (let i = Math.floor(min / step + 1e-9); ; i++) {
    list.push(Number((i * step).toFixed(6)));
    if (i * step >= max - 1e-9) return list;
  }
}

/** Data this old is shown faded. */
export const isStale = (when, now, hours = 2) => !when || now - Date.parse(when) > hours * 3600000;

/** The account a card shows: the one chosen, or the first. */
export function chooseAccount(accounts, config) {
  if (!accounts) return { account: null, status: "loading" };
  if (!accounts.length) return { account: null, status: "none" };
  const account = config.account ? accounts.find((a) => a.prefix === config.account) : accounts[0];
  return account ? { account, status: "ok" } : { account: null, status: "missing" };
}

/** What an account can fill. A key and secret can't read the pace or the calendar. */
export const sectionsFor = (account) => (account.access === "basic" ? ["road", "room", "graph"] : ["road", "room", "graph", "week"]);

// ---------- the light ----------

export const LIGHTS = ["day", "dusk", "night"];

/** Day, dusk or night: the one chosen, or by the height of the sun in degrees. */
export function lightNow(choice, elevation, dark) {
  if (LIGHTS.includes(choice)) return choice;
  if (!known(elevation)) return dark ? "night" : "day";
  return elevation > 6 ? "day" : elevation >= -6 ? "dusk" : "night";
}

// ---------- the road ----------

/** Metres between you and the pace rider, from Xert's position between -1 and 1. */
export function gapOf(position) {
  if (!known(position) || Math.abs(position) < 0.06) return 0;
  return Math.sign(position) * (1.7 + 4.3 * Math.min(1, Math.abs(position)));
}

const SYSTEMS = { low: "Low", high: "High", peak: "Peak" };

/** What a tank shows. `level` is 0 to 1; `line` is where the target was, once it is passed. */
export function tank(done, target) {
  const b = bucket(done, target);
  return {
    level: b.level, line: b.targetLine, rest: b.rest,
    number: b.rest ? "Rest" : fmt(done), of: b.rest || !known(target) ? "" : `of ${fmt(target)}`,
  };
}

export function leftText({ target, done, left }) {
  if (!known(target.total)) return "Xert gave no target for today.";
  if (target.total <= 0) return "Rest day. Xert asks for no load today.";
  if ((done.total ?? 0) > target.total * 1.01) return "Today's target is done. You've gone past it.";
  if (!known(left.total) || left.total < 0.5) return "Today's target is done.";
  return `${fmt(left.total)} XSS left today`;
}

const EMPTY = { low: null, high: null, peak: null, total: null };

/** Everything the road shows. Without a pace reading you ride alone, in grey. */
export function roadFacts({ pace, today }) {
  const read = pace && pace.state !== "no_data" && TITLES[pace.state];
  const words = pace ? paceText(pace) : { title: "Today", line: "", note: "" };
  const { colour, rpm } = look(pace?.state);
  const { target, done } = today || { target: EMPTY, done: EMPTY };
  const signed = read && pace.kind === "pacer" && known(pace.xss) && Math.abs(pace.xss) >= RIGHT_ON;
  return {
    ...words, rpm, colour: read ? colour : "grey", alone: !read, gap: read ? gapOf(pace.position) : 0,
    tag: signed ? `${pace.xss < 0 ? "−" : "+"}${fmt(Math.abs(pace.xss))} XSS` : "",
    tanks: Object.fromEntries(Object.entries(SYSTEMS).map(([key, name]) => [key, { name, ...tank(done[key], target[key]) }])),
    left: today ? leftText(today) : "Waiting for today's figures from Xert.",
    sum: today && target.total > 0 ? `${fmt(done.total ?? 0)} of ${fmt(target.total)} XSS` : "",
  };
}

// ---------- the training room ----------

const TUBES = [
  ["threshold", "threshold", "threshold_power", "Threshold", "W", 0],
  ["high", "high_intensity", "high_intensity_energy", "High intensity", "kJ", 1],
  ["peak", "peak_power", "peak_power", "Peak power", "W", 0],
];
export const TUBE_SENSORS = { threshold: "threshold_power", high: "high_intensity_energy", peak: "peak_power" };
const STEADY = 0.02; // Less than 2% in 30 days is no trend.

const JUMP_DAYS = 7, JUMP = 0.75;

/** Without the jumps: values that stand a third or more above a reading on both sides, within days. Real fitness fades slowly. */
function withoutJumps(points) {
  const low = (p, side) => points.some((q) => {
    const days = (p.ago - q.ago) * side;
    return days > 0 && days <= JUMP_DAYS && q.value < p.value * JUMP;
  });
  return points.filter((p) => !(low(p, 1) && low(p, -1)));
}

const daysAgo = (day, today) => Math.round((parse(today) - parse(day)) / DAY);
const agoText = (n) => (n === 0 ? "today" : n === 1 ? "yesterday" : `${n} days ago`);
const upper = (s) => s && s[0].toUpperCase() + s.slice(1);
const withUnit = (value, unit, digits) =>
  `${value.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits })} ${unit}`;

/** One tube: how full, its best in a year, where it was 30 days ago, and the change since. Filled against the rider's own year. */
function tube([, field, key, name, unit, digits], { fitness, history, today_date: now }) {
  const value = fitness?.[field];
  if (!known(value)) return null;
  const measured = (history || []).filter((p) => !p.planned && known(p[key])).map((p) => ({ ago: daysAgo(p.day, now), value: p[key] }))
    .filter((p) => p.ago > 0);
  const past = withoutJumps([...measured, { ago: 0, value }]).filter((p) => p.ago <= 365);
  const facts = { name, value, text: withUnit(value, unit, digits), level: 0.6, mark: null, change: "", share: null, best: "", top: null };
  if (!past.some((p) => p.ago >= 30)) return facts;
  const values = [value, ...past.map((p) => p.value)], lo = Math.min(...values), hi = Math.max(...values);
  const height = (v) => (hi - lo > 1e-9 ? 0.25 + (0.65 * (v - lo)) / (hi - lo) : 0.6);
  facts.level = height(value);
  facts.top = height(hi);
  facts.best = value >= hi ? "Best in a year" : `Best ${withUnit(hi, unit, digits)}`;
  const then = past.reduce((best, p) => (Math.abs(p.ago - 30) < Math.abs(best.ago - 30) ? p : best));
  if (Math.abs(then.ago - 30) > 7) return facts;
  const step = 10 ** digits, diff = Math.round((value - then.value) * step) / step;
  facts.mark = height(then.value);
  facts.share = then.value ? (value - then.value) / then.value : 0;
  facts.change = diff ? `${diff > 0 ? "+" : "−"}${withUnit(Math.abs(diff), unit, digits)} in 30 days` : "Steady for 30 days";
  return facts;
}

function lengthText(seconds) {
  if (seconds < 60) return `${seconds} s`;
  return seconds < 3600 ? `${Math.round(seconds / 60)} min` : `${fmt(seconds / 3600)} h`;
}

/** The screen in words, for screen readers and for when there is no picture. */
function powerWords({ curve, new_best: best }) {
  const some = curve.filter(([s]) => [5, 60, 300, 1200].includes(s));
  const list = (some.length ? some : curve).map(([s, w]) => `${lengthText(s)} ${fmt(w)} W`).join(", ");
  return `${best ? `New best at ${lengthText(best[0])}: ${fmt(best[1])} W. ` : ""}Best power over 90 days: ${list}.`;
}

/** The screen on the wall: best power, or without it the threshold over 90 days, or only today's number. */
function screenFacts({ performance: p, history, fitness, today_date: now }) {
  if (p?.curve?.length > 1) {
    const best = p.new_best;
    return {
      kind: "power", title: best ? `New best at ${lengthText(best[0])}` : "Best power, 90 days",
      value: best ? `${fmt(best[1])} W` : "", line: p.curve, words: powerWords(p), mine: p.ride_curve?.length > 1 ? p.ride_curve : [], best,
    };
  }
  const line = series(history || [], "threshold_power", 90, now).past.map((point) => [point.at, point.value]);
  const value = known(fitness?.threshold) ? `${fmt(fitness.threshold)} W` : "";
  return { kind: "threshold", title: line.length > 1 && line[0][0] < -80 ? "Threshold, 90 days" : "Threshold", words: "", value, line: line.length > 1 ? line : [], mine: [], best: null };
}

function rideFacts(ride, now) {
  if (!ride) return null;
  const facts = [ride.day && agoText(daysAgo(ride.day, now)), ride.rating && ride.rating.toLowerCase(), known(ride.xss) && `${fmt(ride.xss)} XSS`];
  const result = { name: ride.name, about: upper(facts.filter(Boolean).join(", ")), deep: null, share: "", near: "", note: "" };
  if (!known(ride.deep) && !ride.limit) return result;
  const deep = ride.limit ? 1 : ride.deep, atLimit = deep >= 0.95;
  // A limit can be reached with reserve left in another system. Then the share would say something else.
  const share = known(ride.deep) && (ride.deep >= 0.95 || !ride.limit) ? `${Math.round(ride.deep * 100)}% of your reserve used` : "";
  return {
    ...result, deep, share,
    near: atLimit ? "You went to your limit" : deep >= 0.4 ? "Not to your limit" : "Far from your limit",
    note: atLimit && ride.time > 0 && known(ride.power) ? `After ${lengthText(ride.time)}, at ${fmt(ride.power)} W` : "",
  };
}

/** Everything the training room shows. */
export function roomFacts(details) {
  const { fitness, performance, breakthroughs = [], today_date: now } = details;
  const days = [fitness?.last_breakthrough, ...breakthroughs].filter(Boolean).map((d) => daysAgo(d, now)).filter((n) => n >= 0);
  const since = days.length ? Math.min(...days) : null, gold = since !== null && since <= 3;
  const tubes = Object.fromEntries(TUBES.map((t) => [t[0], tube(t, details)]).filter(([, t]) => t));
  const trend = tubes.threshold?.share ?? null, medal = gold && performance?.medal;
  const title = gold ? "Breakthrough" : trend === null ? "Your numbers" : trend >= STEADY ? "Getting stronger"
    : trend <= -STEADY ? "Fading a little" : "Holding steady";
  const ride = rideFacts(performance?.last_ride, now);
  return {
    title, gold, tubes, ride, screen: screenFacts(details),
    line: since === null ? "" : gold ? upper(`${agoText(since)}${medal ? `, a ${medal} medal` : ""}`) : `Last breakthrough ${agoText(since)}`,
    rpm: gold ? 100 : ride?.deep !== null && ride?.deep < 0.4 ? 70 : 88,
  };
}
