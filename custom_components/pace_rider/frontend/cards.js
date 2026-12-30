// Pace Rider cards. Served and loaded by the integration; no build step, no libraries.
// core.js holds the words and sums, art.js the drawing. This file is the cards.

const HERE = new URL(import.meta.url);
const VERSION = HERE.searchParams.get("v") || "dev";
const load = (name) => import(new URL(name + HERE.search, HERE).href);
const [core, art] = await Promise.all([load("./core.js"), load("./art.js")]);
const { bucket, duration, fmt, isStale, paceText, series, ticks, weekOf } = core;
const { Bucket, PALETTE, Road, Ticker } = art;
export const { chooseAccount, sectionsFor } = core;

const DOCS = "https://github.com/salihinsaealal/xert-homeassistant#cards";
const SYSTEMS = ["low", "high", "peak"];
const TICK = 15000;

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const known = (v) => typeof v === "number" && Number.isFinite(v);
const note = (words) => `<div class="small">${esc(words)}</div>`;

const CSS = `
  :host { display: block; }
  :host([hidden]) { display: none; }
  ha-card { padding: 16px; overflow: hidden; color: var(--primary-text-color); font-size: 14px; line-height: 1.45; font-variant-numeric: tabular-nums; }
  svg { display: block; width: 100%; height: auto; }
  h2 { font-size: 15px; font-weight: 600; margin: 0 0 12px; display: flex; justify-content: space-between; align-items: baseline; gap: 8px; }
  h2 span { font-weight: 400; }
  h3 { font-size: 14px; font-weight: 600; margin: 16px 0 6px; }
  .small, h2 span { font-size: 13px; color: var(--secondary-text-color); }
  .who { font-size: 13px; color: var(--secondary-text-color); margin-bottom: 8px; }
  section + section { border-top: 1px solid var(--divider-color); margin: 16px -16px 0; padding: 16px 16px 0; }
  .stale { opacity: .55; }
  .verdict { font-size: 22px; font-weight: 600; line-height: 1.3; }
  .buckets { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; text-align: center; margin-bottom: 12px; }
  .bucket-name { margin-top: 6px; font-size: 13px; color: var(--secondary-text-color); }
  .gap { margin-top: 12px; }
  .strong { font-weight: 600; }
  .clamp { display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }
  summary { cursor: pointer; padding: 6px 0; font-size: 13px; color: var(--secondary-text-color); }
  details > div { padding: 6px 0; }
  .stats { display: grid; grid-template-columns: repeat(auto-fill, minmax(92px, 1fr)); gap: 12px 8px; }
  .stat { all: unset; cursor: pointer; border-radius: 6px; min-width: 0; }
  .stat b { display: block; font-size: 19px; font-weight: 600; white-space: nowrap; }
  .stat span { font-size: 12px; color: var(--secondary-text-color); }
  .week { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 4px; text-align: center; font-size: 12px; line-height: 1.3; color: var(--secondary-text-color); }
  .week b { display: block; color: var(--primary-text-color); font-size: 13px; }
  .week span { font-size: 11px; }
  .week .day { margin: 5px 0 2px; }
  .week .now .day { color: var(--primary-text-color); font-weight: 700; }
  .chips { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px; }
  .chips button { font: inherit; font-size: 13px; color: var(--primary-text-color); background: none; border: 1px solid var(--divider-color); border-radius: 8px; padding: 5px 12px; cursor: pointer; }
  .chips button[aria-pressed=true] { background: var(--x-track); border-color: transparent; font-weight: 600; }
  button:focus-visible, summary:focus-visible { outline: 3px solid var(--x-line-a); outline-offset: 2px; }
  .plot { position: relative; height: 170px; touch-action: pan-y; }
  .plot text { font-size: 12px; fill: var(--secondary-text-color); }
  .tip { position: absolute; top: -8px; left: 0; pointer-events: none; opacity: 0; white-space: nowrap; font-size: 12px; padding: 6px 10px; border-radius: 6px; background: var(--primary-text-color); color: var(--ha-card-background, var(--card-background-color, #fff)); }
  .legend { display: flex; gap: 16px; font-size: 13px; color: var(--secondary-text-color); margin-top: 4px; }
  .legend i { display: inline-block; width: 14px; height: 3px; border-radius: 2px; margin-right: 6px; vertical-align: middle; }
  .draw { stroke-dasharray: 1; animation: draw 1.1s ease-out both; }
  @keyframes draw { from { stroke-dashoffset: 1; } to { stroke-dashoffset: 0; } }
  @media (prefers-reduced-motion: reduce) { .draw { animation: none; } }
  .source { margin-top: 14px; font-size: 12px; color: var(--secondary-text-color); }
`;

// ---------- what each section says. ctx: { details, account, dark, first, config, ui } ----------

function paceHtml({ details, dark }) {
  if (!details.pace) return note("Waiting for the pace from Xert.");
  const words = paceText(details.pace), p = dark ? PALETTE.dark : PALETTE.light;
  const colour = p[`${core.look(details.pace.state).colour}Text`];
  const label = [words.title, words.line].filter(Boolean).join(". ");
  return `<div class="verdict" style="color:${colour}">${esc(words.title)}</div>${words.line ? note(words.line) : ""}
    <svg class="road" viewBox="0 0 320 124" role="img" aria-label="${esc(label)}"></svg>${words.note ? `<div class="gap">${note(words.note)}</div>` : ""}`;
}

function leftText({ target, done, left }) {
  if (!known(target.total)) return "Xert gave no target for today.";
  if (target.total <= 0) return "Rest day. Xert asks for no load today.";
  if ((done.total ?? 0) > target.total * 1.01) return "Today's target is done. You've gone past it.";
  if (!known(left.total) || left.total < 0.5) return "Today's target is done.";
  return `${fmt(left.total)} XSS left today`;
}

const workoutFacts = (w) => [duration(w.duration), known(w.xss) && `${fmt(w.xss)} XSS`, w.rating].filter(Boolean).join(", ");

function workoutHtml(title, w) {
  const facts = workoutFacts(w), more = w.description || w.suitability;
  return `<div class="gap"><div class="small">${title}</div><div class="strong">${esc(w.name)}</div>
    ${facts ? note(facts) : ""}${more ? `<div class="small clamp">${esc(more)}</div>` : ""}</div>`;
}

function todayHtml({ details, ui }) {
  const today = details.today;
  if (!today) return `<h2>Today's load</h2>${note("Waiting for today's figures from Xert.")}`;
  const suggestions = today.suggestions || [];
  const main = today.workout || suggestions[0];
  // The workout of the day is often also the first suggestion, which knows its length and load.
  const same = suggestions.find((s) => main && s.name === main.name);
  const others = suggestions.filter((s) => s !== same);
  return `<h2>Today's load</h2><div class="buckets">${SYSTEMS.map((s) => `<div class="bucket-${s}"></div>`).join("")}</div>
    <div class="strong">${esc(leftText(today))}</div>${today.reason ? note(today.reason) : ""}
    ${main ? workoutHtml(today.workout ? "Workout of the day" : "Suggested today", { ...same, ...clean(main) }) : ""}
    ${others.length ? `<details${ui.others ? " open" : ""}><summary>${others.length === 1 ? "1 other suggestion" : `${others.length} other suggestions`}</summary>
      ${others.map((w) => `<div><div class="strong">${esc(w.name)}</div>${note(workoutFacts(w))}</div>`).join("")}</details>` : ""}`;
}

const clean = (o) => Object.fromEntries(Object.entries(o).filter(([, v]) => v !== null && v !== undefined));

function fitnessHtml({ details, account }) {
  const f = details.fitness;
  if (!f) return note("Waiting for your fitness from Xert.");
  const stats = [
    ["fitness.threshold_power", known(f.threshold) && `${fmt(f.threshold)} W`, "Threshold"],
    ["fitness.high_intensity_energy", known(f.high_intensity) && `${f.high_intensity.toFixed(1)} kJ`, "High intensity"],
    ["fitness.peak_power", known(f.peak_power) && `${fmt(f.peak_power)} W`, "Peak power"],
    ["fitness.status", f.status, "Xert's status"],
    ["fitness.stars", known(f.stars) && `${fmt(f.stars)} ★`, f.level || "Stars"],
    ["fitness.training_load", known(f.training?.total) && `${fmt(f.training.total)} XSS`, "Training load"],
    ["fitness.recovery_time", known(f.recovery_hours) && `${f.recovery_hours} h`, "Recovered in"],
  ];
  const shown = stats.filter(([, value]) => value);
  if (!shown.length) return `<h2>Fitness</h2>${note("Xert has no fitness for this account yet.")}`;
  return `<h2>Fitness</h2><div class="stats">${shown.map(([key, value, label]) =>
    `<button class="stat" data-entity="${esc(account.entities[key] || "")}"><b>${esc(value)}</b><span>${esc(label)}</span></button>`).join("")}</div>`;
}

const weekday = (day) => new Date(`${day}T00:00:00Z`).toLocaleDateString("en-US", { weekday: "short", timeZone: "UTC" });

function dayHtml(d, p, id) {
  const wanted = d.kind === "planned" ? d.planned : d.target, b = bucket(d.done, wanted);
  const height = 80 * b.level, name = weekday(d.day), future = !d.today && d.day > d.now;
  let number = fmt(d.done), under = `of ${fmt(wanted)}`;
  if (d.kind === "rest") [number, under] = [d.done > 0 ? number : "", "Rest"];
  else if (d.kind === "none") [number, under] = [d.done > 0 ? number : "", d.done > 0 ? "" : "No target"];
  else if (!d.done && (future || d.kind === "planned")) [number, under] = [fmt(wanted), "planned"];
  const empty = d.kind === "none" || d.kind === "rest";
  const line = b.targetLine === null ? "" : `<line x1="0" x2="48" y1="${80 - 80 * b.targetLine}" y2="${80 - 80 * b.targetLine}" stroke="#fff" stroke-width="1.5" stroke-dasharray="4 3"/>`;
  return `<div class="${d.today ? "now" : ""}"><svg viewBox="0 0 48 80" aria-hidden="true"><clipPath id="${id}"><rect width="48" height="80" rx="9"/></clipPath>
      <rect x=".75" y=".75" width="46.5" height="78.5" rx="8.5" ${d.kind === "none"
        ? `fill="none" stroke="${p.line}" stroke-width="1.5"` : `fill="${p.track}" opacity="${empty ? 0.45 : 1}"`}/>
      <g clip-path="url(#${id})"><rect y="${80 - height}" width="48" height="${height}" fill="${p.low}"/>${line}</g></svg>
    <div class="day">${name}</div>${number ? `<b${b.extra > 0 ? ` style="color:${p.aheadText}"` : ""}>${number}</b>` : ""}${under ? ` <span>${under}</span>` : ""}</div>`;
}

let weeks = 0;
function weekHtml({ details, dark, first }) {
  if (!details.week?.length) return `<h2>This week</h2>${note("Waiting for the calendar from Xert.")}`;
  const days = weekOf(details.week, details.today_date, first), p = dark ? PALETTE.dark : PALETTE.light;
  const sum = (f) => days.reduce((total, d) => total + (f(d) || 0), 0), id = `xw${++weeks}`;
  const total = `${fmt(sum((d) => d.done))} of ${fmt(sum((d) => d.target ?? d.planned))} XSS`;
  return `<h2>This week <span>${total}</span></h2><div class="week">${
    days.map((d, i) => dayHtml({ ...d, now: details.today_date }, p, `${id}d${i}`)).join("")}</div>`;
}

const METRICS = [
  ["threshold_power", "Threshold", "Threshold power", "W"],
  ["high_intensity_energy", "High intensity", "High intensity energy", "kJ"],
  ["peak_power", "Peak power", "Peak power", "W"],
];
const RANGES = [[30, "30 days"], [90, "90 days"], [365, "1 year"]];
const rangeOf = ({ ui, config }) => ui.range || (RANGES.some(([d]) => d === Number(config.range)) ? Number(config.range) : 90);
const metricOf = ({ ui }) => METRICS.find(([key]) => key === ui.metric) || METRICS[0];
const has = (details, key) => details.history.some((p) => !p.planned && known(p[key]));

/** The graphs this account has data for. */
function plotsOf(ctx) {
  const { details, dark } = ctx, p = dark ? PALETTE.dark : PALETTE.light, [key, , name, unit] = metricOf(ctx);
  const plots = [{ id: "main", title: `${name} (${unit})`, unit, dots: true, lines: [{ key, name, colour: p.lineA }] }];
  const loads = [["training_load", "Training load", p.lineA], ["recovery_load", "Recovery load", p.lineB]]
    .filter(([k]) => has(details, k)).map(([k, n, colour]) => ({ key: k, name: n, colour }));
  if (loads.length) plots.push({ id: "load", unit: "XSS", zero: true, lines: loads,
    title: `${loads.length > 1 ? "Training and recovery load" : "Training load"} (XSS a day)` });
  if (has(details, "form")) plots.push({ id: "form", title: "Form (XSS)", unit: "XSS", zero: true,
    lines: [{ key: "form", name: "Form", colour: p.lineA }] });
  return plots;
}

function graphHtml(ctx) {
  const past = (ctx.details.history || []).filter((p) => !p.planned);
  if (past.length < 2) {
    return `<h2>Progress</h2>${note(ctx.account.access === "basic"
      ? "Your graph grows by one reading a day. Xert only shares the past with your own Xert app."
      : "Waiting for your history from Xert.")}`;
  }
  const chip = (kind, value, label, on) => `<button data-${kind}="${value}" aria-pressed="${on}">${label}</button>`;
  const range = rangeOf(ctx), [metric] = metricOf(ctx);
  return `<h2>Progress</h2><div class="chips">${RANGES.map(([d, label]) => chip("range", d, label, d === range)).join("")}</div>
    <div class="chips">${METRICS.map(([key, label]) => chip("metric", key, label, key === metric)).join("")}</div>
    ${plotsOf(ctx).map((plot) => `<h3>${plot.title}</h3><div class="plot" data-plot="${plot.id}"></div>${plot.lines.length > 1
      ? `<div class="legend">${plot.lines.map((l) => `<span><i style="background:${l.colour}"></i>${l.name}</span>`).join("")}</div>` : ""}`).join("")}`;
}

export const html = { pace: paceHtml, today: todayHtml, fitness: fitnessHtml, graph: graphHtml, week: weekHtml };

// ---------- graphs ----------

const HEIGHT = 170, LEFT = 40, RIGHT = 10, BASE = HEIGHT - 22;
const when = (at) => (at === 0 ? "Today" : at === -1 ? "Yesterday" : at < 0 ? `${-at} days ago` : at === 1 ? "Tomorrow, planned" : `In ${at} days, planned`);

/** The same facts in words, for those who can't see the lines. */
function describe(plot, lines, days) {
  return lines.filter((l) => l.past.length).map((l) => {
    const values = l.past.map((p) => p.value);
    return `${l.name}, last ${days} days: now ${fmt(values[values.length - 1])} ${plot.unit}, lowest ${fmt(Math.min(...values))}, highest ${fmt(Math.max(...values))}.`;
  }).join(" ");
}

function drawPlot(el, plot, ctx, width, animate) {
  const { details, dark } = ctx, days = rangeOf(ctx), p = dark ? PALETTE.dark : PALETTE.light;
  const lines = plot.lines.map((line) => {
    const s = series(details.history, line.key, days, details.today_date, plot.dots ? details.breakthroughs : []);
    return { ...line, ...s, planned: s.planned.filter((point) => point.at <= days / 3) };
  });
  const points = lines.flatMap((l) => [...l.past, ...l.planned]);
  if (!points.length) {
    el.innerHTML = note("No rides in this period.");
    return;
  }
  const values = points.map((point) => point.value).concat(plot.zero ? [0] : []);
  const scale = ticks(Math.min(...values), Math.max(...values));
  const [lo, hi] = [scale[0], scale[scale.length - 1]], end = Math.max(0, ...points.map((point) => point.at));
  const X = (at) => LEFT + ((at + days) / (end + days)) * (width - LEFT - RIGHT);
  const Y = (v) => BASE - ((v - lo) / (hi - lo)) * (BASE - 8);
  const path = (list) => list.map((point, i) => `${i ? "L" : "M"}${X(point.at).toFixed(1)} ${Y(point.value).toFixed(1)}`).join("");
  const line = (l) => {
    const last = l.past[l.past.length - 1];
    const ahead = l.planned.length ? path(last ? [last, ...l.planned] : l.planned) : "";
    const alone = l.past.length === 1 ? `<circle cx="${X(last.at)}" cy="${Y(last.value)}" r="4" fill="${l.colour}"/>` : "";
    return `<path${animate ? ' class="draw"' : ""} pathLength="1" d="${path(l.past)}" fill="none" stroke="${l.colour}" stroke-width="2" stroke-linejoin="round"/>
      <path d="${ahead}" fill="none" stroke="${l.colour}" stroke-width="2" stroke-dasharray="5 5"/>${alone}${l.breakthroughs.map((b) =>
        `<circle cx="${X(b.at)}" cy="${Y(b.value)}" r="5" fill="${p.lineB}" stroke="var(--ha-card-background, ${p.card})" stroke-width="2"/>`).join("")}`;
  };
  el.innerHTML = `<svg viewBox="0 0 ${width} ${HEIGHT}" height="${HEIGHT}" role="img" aria-label="${esc(describe(plot, lines, days))}">
    ${scale.map((v) => `<line x1="${LEFT}" x2="${width - RIGHT}" y1="${Y(v)}" y2="${Y(v)}" stroke="${v === 0 && lo < 0 ? p.ink2 : p.line}"/><text x="${LEFT - 6}" y="${Y(v) + 4}" text-anchor="end">${v.toLocaleString("en-US")}</text>`).join("")}
    <line x1="${X(0)}" x2="${X(0)}" y1="6" y2="${BASE}" stroke="${p.ink2}" stroke-dasharray="2 3"/>
    <text x="${X(0)}" y="${HEIGHT - 6}" text-anchor="${end > days * 0.12 ? "middle" : "end"}">Today</text><text x="${LEFT}" y="${HEIGHT - 6}">${days} days ago</text>
    ${lines.map(line).join("")}<line class="cursor" y1="6" y2="${BASE}" stroke="${p.ink}" opacity="0"/></svg><div class="tip"></div>`;

  const days_ = [...new Set(points.map((point) => point.at))];
  const tip = el.querySelector(".tip"), cursor = el.querySelector(".cursor");
  el.onpointermove = el.onpointerdown = (e) => {
    const box = el.getBoundingClientRect(), x = e.clientX - box.left;
    const at = days_.reduce((best, d) => (Math.abs(X(d) - x) < Math.abs(X(best) - x) ? d : best));
    const at_ = (list) => [...list].reverse().find((point) => point.at === at);
    const words = lines.map((l) => [l, at_(at > 0 ? l.planned : l.past) || at_(l.planned)]).filter(([, point]) => point)
      .map(([l, point]) => `${lines.length > 1 ? `${l.name.split(" ")[0].toLowerCase()} ` : ""}${fmt(point.value)}`);
    const special = lines.some((l) => l.breakthroughs.some((b) => b.at === at));
    tip.textContent = `${when(at)}: ${words.join(", ")} ${plot.unit}${special ? ", breakthrough" : ""}`;
    cursor.setAttribute("x1", X(at));
    cursor.setAttribute("x2", X(at));
    cursor.setAttribute("opacity", 0.4);
    tip.style.opacity = 1;
    tip.style.left = `${Math.max(0, Math.min(box.width - tip.offsetWidth, X(at) - tip.offsetWidth / 2))}px`;
  };
  el.onpointerleave = el.onpointercancel = () => {
    tip.style.opacity = 0;
    cursor.setAttribute("opacity", 0);
  };
}

// ---------- the parts that live on: riders, water, graphs ----------

const mount = {
  pace(card, root, { details, dark }) {
    const svg = root.querySelector(".road");
    if (!details.pace || !svg) return;
    const road = card.keep("road", () => new Road(svg));
    road.attach(svg);
    road.update({ ...details.pace, dark });
  },

  today(card, root, { details, dark, ui }) {
    if (!details.today) return;
    for (const system of SYSTEMS) {
      const el = root.querySelector(`.bucket-${system}`);
      const tile = card.keep(system, () => new Bucket(el, system));
      tile.attach(el);
      tile.update({ done: details.today.done[system], target: details.today.target[system], dark });
    }
    root.querySelector("details")?.addEventListener("toggle", (e) => { ui.others = e.target.open; });
  },

  fitness(card, root) {
    for (const button of root.querySelectorAll("[data-entity]")) {
      button.addEventListener("click", () => {
        if (button.dataset.entity) fire(card, "hass-more-info", { entityId: button.dataset.entity });
      });
    }
  },

  graph(card, root, ctx) {
    for (const button of root.querySelectorAll(".chips button")) {
      button.addEventListener("click", () => {
        const { range, metric } = button.dataset;
        if (range) ctx.ui.range = Number(range);
        else ctx.ui.metric = metric;
        card.render(true);
        card.shadowRoot.querySelector(range ? `[data-range="${range}"]` : `[data-metric="${metric}"]`)?.focus();
      });
    }
    const plots = plotsOf(ctx).map((plot) => [root.querySelector(`[data-plot=${plot.id}]`), plot]).filter(([el]) => el);
    if (!plots.length || typeof ResizeObserver === "undefined") return;
    let drawn = 0;
    const draw = () => {
      // Drawn at the real width, so the text is as large on a phone as on a wide screen.
      const width = Math.round(plots[0][0].clientWidth);
      if (!width || width === drawn) return;
      // A hidden page has no animation clock, so there the line must not wait for one.
      const animate = !card.wasDrawn && !document.hidden && motionOf(card.config) !== "off";
      card.wasDrawn = true;
      drawn = width;
      for (const [el, plot] of plots) drawPlot(el, plot, ctx, width, animate);
    };
    draw();
    card.watcher = new ResizeObserver(draw);
    card.watcher.observe(plots[0][0]);
  },

  week() {},
};

// ---------- data: one feed for all cards on the page ----------

const today = (hass, now) => {
  try {
    return new Intl.DateTimeFormat("en-CA", { timeZone: hass.config.time_zone }).format(now);
  } catch {
    return null;
  }
};

const running = (account) => (account.state ?? "ok") === "ok";

export class Feed {
  constructor() {
    this.cards = new Set();
    this.accounts = null;
    this.details = new Map();
    this.version = 0;
  }

  /** The "Last update" sensors. When one changes, there is something new to read. */
  stamp() {
    return (this.accounts || []).map((a) => this.hass.states[a.entities["account.last_update"]]?.state).join();
  }

  wanted() {
    return new Set([...this.cards].map((c) => chooseAccount(this.accounts, c.config || {}).account)
      .filter((a) => a && running(a)).map((a) => a.prefix));
  }

  see(hass, card) {
    this.hass = hass;
    this.cards.add(card);
    if (this.busy || this.failed) return;
    if (!this.accounts || this.stamp() !== this.read || [...this.wanted()].some((p) => !this.details.has(p))) this.load();
  }

  async load() {
    if (this.busy || !this.hass) return;
    this.busy = true;
    this.failed = false;
    try {
      this.accounts = await this.hass.callWS({ type: "pace_rider/accounts" });
      this.read = this.stamp();
      const prefixes = [...this.wanted()];
      const replies = await Promise.all(prefixes.map((prefix) => this.hass.callWS({ type: "pace_rider/details", prefix })));
      this.details = new Map(prefixes.map((prefix, i) => [prefix, replies[i]]));
      this.loadedAt = Date.now();
      this.firstAt ??= this.loadedAt;
    } catch {
      this.failed = true; // Home Assistant or the integration is still starting. tick() tries again.
    }
    this.busy = false;
    this.version++;
    for (const card of this.cards) card.render();
  }

  tick(now) {
    if (!this.hass) return;
    const day = today(this.hass, now), details = [...this.details.values()];
    const starting = now - this.firstAt < 180000 && details.some((d) => "history" in d.updated && !d.updated.history);
    const nextDay = day && details.some((d) => d.today_date !== day);
    if (this.failed || starting || nextDay || !this.accounts?.length || !this.accounts.every(running) || now - this.loadedAt > 900000) this.load();
  }
}

const FEED = new Feed();

// ---------- the cards ----------

const fire = (node, type, detail) => node.dispatchEvent(new CustomEvent(type, { detail, bubbles: true, composed: true }));
const motionOf = (config) => (["open", "off"].includes(config?.motion) ? config.motion : "always");
const GROUPS = { pace: ["pace", 2], today: ["today", 2], fitness: ["fitness", 2], week: ["week", 2], graph: ["history", 8] };
const EXPLAIN = {
  pace: "Behind or ahead needs your own Xert app. This account uses a key and secret, so this card is hidden on the dashboard.",
  week: "The week needs your own Xert app. This account uses a key and secret, so this card is hidden on the dashboard.",
};

function lastUpdated(iso) {
  if (!iso) return "Not updated yet";
  const then = new Date(iso), sameDay = then.toDateString() === new Date().toDateString();
  const time = then.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  return `Last updated ${sameDay ? "" : `${then.toLocaleDateString([], { day: "numeric", month: "short" })}, `}${time}`;
}

class XertCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.feed = FEED;
    this.ui = {};
    this.live = {};
  }

  setConfig(config) {
    this.config = { ...(config || {}) };
    if (this.ticker && this.ticker.mode !== motionOf(this.config)) {
      this.ticker.stop();
      this.ticker = null;
      if (this.connected) this.move();
    }
    this.render();
  }

  set hass(hass) {
    this._hass = hass;
    this.feed.see(hass, this);
    this.render();
  }

  get hass() {
    return this._hass;
  }

  // HA sets this in the card picker and the editor, sometimes after hass and the config.
  set preview(value) {
    this._preview = !!value;
    this.render();
  }

  get preview() {
    return !!this._preview;
  }

  connectedCallback() {
    this.connected = true;
    if (this._hass) this.feed.see(this._hass, this);
    clearInterval(this.timer);
    this.timer = setInterval(() => {
      this.feed.tick(Date.now());
      this.render(); // Data can turn old without anything else changing.
    }, TICK);
    this.move();
    this.render(true);
  }

  disconnectedCallback() {
    this.connected = false;
    clearInterval(this.timer);
    this.feed.cards.delete(this);
    this.watcher?.disconnect();
    this.ticker?.stop();
    this.ticker = null;
  }

  /** Start moving what this card draws. */
  move() {
    if (!this.constructor.moves) return;
    this.ticker = new Ticker(this, motionOf(this.config));
    for (const thing of Object.values(this.live)) this.ticker.add(thing);
    this.ticker.start();
  }

  /** A rider or bucket stays the same one when the card is drawn again. */
  keep(name, make) {
    if (!this.live[name]) {
      this.live[name] = make();
      this.ticker?.add(this.live[name]);
    }
    return this.live[name];
  }

  getCardSize() {
    return this.constructor.size;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  static getConfigElement() {
    return document.createElement("pace-rider-card-editor");
  }

  static getStubConfig() {
    return {};
  }

  render(force = false) {
    if (!this._hass || !this.config) return;
    const { feed } = this, { account, status } = chooseAccount(feed.accounts, this.config);
    const details = account && feed.details.get(account.prefix), now = Date.now();
    const able = account ? sectionsFor(account) : [];
    const sections = this.constructor.sections.filter((s) => able.includes(s));
    const old = details ? sections.filter((s) => s !== "graph" || account.access !== "basic")
      .filter((s) => isStale(details.updated[GROUPS[s][0]], now, GROUPS[s][1])) : [];
    const dark = !!this._hass.themes?.darkMode, first = core.firstWeekday(this._hass.locale);
    const signature = JSON.stringify([feed.version, status, !!details, dark, first, this.preview, this.config, old]);
    if (!force && signature === this.signature) return;
    this.signature = signature;

    const ctx = { details, account, dark, first, config: this.config, ui: this.ui };
    const body = this.body(ctx, status, sections, old);
    this.show(!!body);
    this.watcher?.disconnect();
    const p = dark ? PALETTE.dark : PALETTE.light;
    this.shadowRoot.innerHTML = body && `<style>${CSS}</style><ha-card style="--x-track:${p.track};--x-line-a:${p.lineA}">${body}</ha-card>`;
    if (!details) return;
    for (const s of sections) mount[s](this, this.shadowRoot, ctx);
    this.ticker?.refresh();
  }

  body({ details, account, ...rest }, status, sections, old) {
    if (status === "missing") return note("Account not found. Pick another one in this card's settings.");
    if (status === "none") return note("No Xert account is connected right now. Look under Settings, Devices & services, Pace Rider.");
    if (account && !sections.length) return this.preview ? note(EXPLAIN[this.constructor.sections[0]]) : "";
    if (account?.state === "waiting") return note("Waiting for Xert. This fills in by itself.");
    if (account?.state === "stopped") return note("This Xert account needs attention. Look under Settings, Devices & services, Pace Rider.");
    if (!details) return note("Reading from Xert…");
    const who = this.feed.accounts.length > 1 ? `<div class="who">${esc(account.name)}</div>` : "";
    const ctx = { details, account, ...rest };
    const parts = sections.map((s) => {
      const faded = old.includes(s) && details.updated[GROUPS[s][0]];
      return `<section>${faded ? note(lastUpdated(faded)) : ""}<div${faded ? ' class="stale"' : ""}>${html[s](ctx)}</div></section>`;
    });
    return `${who}${parts.join("")}${this.constructor.sections.length > 1 ? '<div class="source">Data from Xert</div>' : ""}`;
  }

  /** Tell the dashboard when there is nothing to show, so it leaves no gap. */
  show(visible) {
    if (this.hidden === !visible) return;
    this.hidden = !visible;
    fire(this, "card-visibility-changed", { value: visible });
  }
}

// ---------- the editor ----------

const LABELS = { account: "Account", motion: "Motion", range: "Graph shows" };
const choice = (name, options) => ({
  name, selector: { select: { mode: "dropdown", options: options.map(([value, label]) => ({ value: String(value), label })) } },
});

/** The settings of a card. Each is only there when it changes something. */
export function editorSchema(type, accounts) {
  const card = customElements.get(type);
  return [
    accounts.length > 1 && choice("account", accounts.map((a) => [a.prefix, a.name])),
    card?.moves && choice("motion", [["always", "Always"], ["open", "Only when opened"], ["off", "Off"]]),
    card?.sections.includes("graph") && choice("range", RANGES),
  ].filter(Boolean);
}

class XertCardEditor extends HTMLElement {
  setConfig(config) {
    this.config = { ...(config || {}) };
    this.render();
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first) {
      hass.callWS({ type: "pace_rider/accounts" }).then((accounts) => { this.accounts = accounts; }, () => {}).then(() => this.render());
    }
    this.render();
  }

  render() {
    if (!this._hass || !this.config) return;
    const accounts = this.accounts || [];
    if (!this.form) {
      this.form = document.createElement("ha-form");
      this.form.computeLabel = (field) => LABELS[field.name];
      this.form.addEventListener("value-changed", (e) => {
        const { account, motion, range } = e.detail.value, config = { ...this.config };
        for (const key of Object.keys(LABELS)) delete config[key];
        if (account && account !== this.accounts?.[0]?.prefix) config.account = account;
        if (motion && motion !== "always") config.motion = motion;
        if (range && Number(range) !== 90) config.range = Number(range);
        this.config = config;
        fire(this, "config-changed", { config });
      });
      this.appendChild(this.form);
    }
    this.form.hass = this._hass;
    this.form.schema = editorSchema(String(this.config.type || "").replace("custom:", ""), accounts);
    this.form.data = {
      account: this.config.account || accounts[0]?.prefix,
      motion: motionOf(this.config),
      range: String(this.config.range || 90),
    };
  }
}

// ---------- registration ----------

const CARDS = [
  { type: "pace-rider-card", name: "everything", size: 22, moves: true, sections: ["pace", "today", "fitness", "week", "graph"],
    description: "Pace, today, fitness, the week and graphs in one card." },
  { type: "pace-rider-pace-card", name: "behind or ahead", size: 4, moves: true, sections: ["pace"],
    description: "You on the road against the pace rider." },
  { type: "pace-rider-today-card", name: "today", size: 6, moves: true, sections: ["today"],
    description: "Today's low, high and peak load as buckets, and what to ride." },
  { type: "pace-rider-fitness-card", name: "fitness", size: 3, moves: false, sections: ["fitness"],
    description: "Threshold, high intensity, peak power and Xert's status." },
  { type: "pace-rider-graph-card", name: "graphs", size: 11, moves: false, sections: ["graph"],
    description: "Fitness, load and form over a month, three months or a year." },
  { type: "pace-rider-week-card", name: "week", size: 4, moves: false, sections: ["week"],
    description: "Seven days, done against planned." },
];

const define = (tag, cls) => {
  if (!customElements.get(tag)) customElements.define(tag, cls);
};
window.customCards = window.customCards || [];
for (const { type, name, size, moves, sections, description } of CARDS) {
  define(type, class extends XertCard {
    static size = size;
    static moves = moves;
    static sections = sections;
  });
  if (!window.customCards.some((c) => c.type === type)) {
    window.customCards.push({ type, name: `Pace Rider: ${name} (works with Xert)`, description, preview: true, documentationURL: DOCS });
  }
}
define("pace-rider-card-editor", XertCardEditor);

console.info(`%c Pace Rider cards %c ${VERSION} `, "background:#8fe388;color:#1b1e23;font-weight:700", "");
