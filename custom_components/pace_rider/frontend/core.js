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
export const sectionsFor = (account) =>
  account.access === "basic" ? ["today", "fitness", "graph"] : ["pace", "today", "fitness", "graph", "week"];
