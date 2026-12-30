// The training room: best power on the wall, three tubes for what you can do, and a medal for a breakthrough.

const Q = new URL(import.meta.url).search;
const load = (name) => import(new URL(name + Q, import.meta.url).href);
const [{ ROOM: P }, { Scene, W, H, FRAMES, clamp, ease, font, inPicture, mix, onPlane }] = await Promise.all([load("./places.js"), load("./scene.js")]);

export const TUBE_INK = { threshold: "#3b8cff", high: "#ffc24a", peak: "#ff5a72" };
const TUBES = Object.keys(TUBE_INK), KEY = { threshold: "T", high: "H", peak: "P" };
const GOLD = "#f3cd6e", BLUE = "#7db4ff", PLAIN = "#c3ccd6";
const SCREEN = inPicture(P.screen), WALL = inPicture(P.wall), FLOOR = inPicture(P.floorlight), CASE = P.case.map(inPicture);
const PLANE = Object.fromEntries(TUBES.map((t) => [t, inPicture(P.tubes[KEY[t]])]));
const box = (c) => [c[0] * W, c[1] * H, c[2] * W, c[3] * H];
const RINGS = Array.from({ length: 16 }, (_, i) => [44 + i * 8, 0.1 * (1 - i / 16)]); // A soft glow, from wide thin lines.
const SW = 1000, SH = 394; // The screen's own points.
const MARKS = [[5, "5 s"], [30, "30 s"], [60, "1 min"], [300, "5 min"], [1200, "20 min"], [3600, "1 h"]];

/** A smooth line through the points. */
function smooth(p) {
  const out = [];
  for (let i = 0; i < p.length - 1; i++) {
    const a = p[Math.max(0, i - 1)], b = p[i], c = p[i + 1], d = p[Math.min(p.length - 1, i + 2)];
    for (let u = 0; u < 1; u += 0.1) {
      out.push([mix(b[0], c[0], u), 0.5 * (2 * b[1] + (c[1] - a[1]) * u + (2 * a[1] - 5 * b[1] + 4 * c[1] - d[1]) * u * u + (3 * b[1] - a[1] - 3 * c[1] + d[1]) * u ** 3)]);
    }
  }
  return [...out, p[p.length - 1]];
}

export class Room extends Scene {
  get name() { return "room"; }

  base = "lab-room";
  shade = [0.03, 0.6, 0.95, 0.38];
  rpm = 88;
  drawn = 0; // How much of the lines on the screen is drawn.
  shown = 0; // The medal.
  spin = 0.12;
  tubes = Object.fromEntries(TUBES.map((t) => [t, { level: 0, speed: 0 }]));

  markup() {
    return TUBES.map((t) => `<div class="tag at-${t}" aria-hidden="true"><b></b><span></span></div>`).join("");
  }

  needs() {
    return ["lab-room", "lab-tubes", this.facts.gold ? "lab-champion" : "lab-rider", ...(this.facts.gold ? ["lab-medal"] : [])];
  }

  place(w, h) {
    this.k = this.phone ? (w * 1.13) / W : Math.min(h / 985, (w * 0.98) / W);
    this.x = w * (this.phone ? 0.5 : 0.555) - W * this.k * 0.503;
    this.y = h - H * this.k * 0.945;
  }

  /** On a phone the units stand under the numbers, as there is no room beside them. */
  dress() {
    super.dress();
    const names = JSON.stringify([this.phone, TUBES.map((t) => this.facts.tubes[t]?.text ?? "")]);
    if (names === this.names) return;
    this.names = names;
    for (const t of TUBES) {
      const text = this.facts.tubes[t]?.text ?? "";
      const [number, unit = ""] = this.phone ? text.split(" ") : [text];
      this.el.querySelector(`.at-${t} b`).textContent = number;
      this.el.querySelector(`.at-${t} span`).textContent = unit;
    }
  }

  update(facts, light) {
    const lines = JSON.stringify(facts.screen);
    if (lines !== this.lines) {
      this.lines = lines;
      this.drawn = 0;
      this.plot = this.plan(facts.screen);
    }
    super.update(facts, light);
  }

  /** The screen's lines in its own points. */
  plan({ kind, line, mine, best }) {
    const all = [...line, ...mine];
    if (line.length < 2) return null;
    const log = kind === "power" ? Math.log : (v) => v, xs = all.map(([x]) => log(x)), ys = all.map(([, y]) => y);
    const x0 = Math.min(...xs), x1 = Math.max(...xs), pad = Math.max((Math.max(...ys) - Math.min(...ys)) * 0.12, 1);
    const y0 = Math.min(...ys) - pad, y1 = Math.max(...ys) + pad, left = 46, right = SW - 40, top = 134, low = SH - 62;
    const X = (x) => left + ((right - left) * (log(x) - x0)) / (x1 - x0 || 1), Y = (y) => low - ((low - top) * (y - y0)) / (y1 - y0);
    const place = (list) => (list.length > 1 ? smooth(list.map(([x, y]) => [X(x), Y(y)])) : []);
    const marks = kind === "power" ? MARKS.filter(([s]) => log(s) >= x0 - 0.01 && log(s) <= x1 + 0.01).map(([s, text]) => [X(s), text])
      : [[left, `${-line[0][0]} days ago`], [right, "Today"]];
    return { left, right, top, low, line: place(line), mine: place(mine), marks, best: best && [X(best[0]), Y(best[1])], names: kind === "power" };
  }

  step(dt) {
    const { facts } = this;
    this.rpm += (facts.rpm - this.rpm) * ease(dt, 2);
    this.drawn = Math.min(1, this.drawn + dt / 1.8);
    this.shown += ((facts.gold ? 1 : 0) - this.shown) * ease(dt, 4);
    this.spin = (this.spin + dt / 3.4) % 1;
    for (const t of TUBES) {
      const p = this.tubes[t];
      p.speed += (((facts.tubes[t]?.level ?? 0) - p.level) * 14 - p.speed * 6) * dt;
      p.level = clamp(p.level + p.speed * dt, 0, 1);
    }
  }

  settle() {
    this.rpm = this.facts.rpm;
    this.drawn = 1;
    this.shown = this.facts.gold ? 1 : 0;
    this.spin = 0.12;
    for (const t of TUBES) this.tubes[t] = { level: this.facts.tubes[t]?.level ?? 0, speed: 0 };
  }

  paint(light) {
    this.screen(light);
    for (const t of TUBES) if (this.facts.tubes[t]) this.tube(t, light);
    if (this.facts.ride?.deep != null) this.floorlight(light);
    this.pen.globalAlpha = this.alpha;
    const name = this.dressed(this.facts.gold ? "lab-champion" : "lab-rider", light);
    this.sprite(name, light, P.cells.rider, 8, Math.floor(this.turn * FRAMES) % FRAMES, box(P.crops.rider));
    this.trophy(light);
  }

  screen(light) {
    const { pen, alpha, plot } = this, { title, value, best } = this.facts.screen, [p0, p1, , p3] = SCREEN, big = this.phone;
    pen.save();
    this.quad(SCREEN);
    pen.clip();
    pen.transform((p1[0] - p0[0]) / SW, (p1[1] - p0[1]) / SW, (p3[0] - p0[0]) / SH, (p3[1] - p0[1]) / SH, ...p0);
    const glass = pen.createLinearGradient(0, 0, 0, SH);
    glass.addColorStop(0, "#0d1622ee");
    glass.addColorStop(1, "#0a1019ee");
    pen.globalAlpha = alpha;
    pen.fillStyle = glass;
    pen.fillRect(-20, -20, SW + 60, SH + 60);
    const say = (text, x, y, colour, style, align = "left") => {
      pen.font = style;
      pen.fillStyle = colour;
      pen.textAlign = align;
      pen.fillText(text, x, y);
    };
    say(title, 46, 66, "#eaf0f6", font(600, big ? 46 : 36));
    if (plot && value) say(value, SW - 40, 72, best ? GOLD : BLUE, font(700, big ? 60 : 52), "right");
    if (!plot && value) say(value, 46, 230, BLUE, font(700, 130));
    if (plot) this.curve(plot, say, big);
    pen.globalAlpha = alpha * (light === "day" ? 0.07 : 0.035);
    pen.fillStyle = "#fff";
    this.quad([[SW * 0.62, 0], [SW * 0.86, 0], [SW * 0.66, SH], [SW * 0.42, SH]]);
    pen.fill();
    pen.restore();
    pen.textAlign = "left";
  }

  curve({ left, right, top, low, line, mine, marks, best, names }, say, big) {
    const { pen, alpha } = this, drawn = 1 - (1 - this.drawn) ** 3, own = best ? GOLD : PLAIN;
    const trace = (points) => {
      pen.beginPath();
      points.forEach(([x, y], i) => (i ? pen.lineTo(x, y) : pen.moveTo(x, y)));
    };
    if (names && mine.length && !big) {
      let x = left;
      for (const [name, colour] of [["Last 90 days", BLUE], ["Last ride day", own]]) {
        pen.fillStyle = colour;
        pen.fillRect(x, 95, 26, 5);
        say(name, x + 36, 105, "#aab6c3", font(500, 22));
        x += 60 + pen.measureText(name).width;
      }
    }
    pen.strokeStyle = "#ffffff14";
    pen.lineWidth = 2;
    for (let i = 0; i < 4; i++) trace([[left, mix(top, low, i / 3)], [right, mix(top, low, i / 3)]]), pen.stroke();
    marks.forEach(([x, text], i) => {
      if (big && marks.length > 4 && text === "30 s") return; // No room for it on a phone.
      say(text, x, SH - 18, "#93a1b0", font(500, big ? 32 : 25), i === 0 ? "left" : i === marks.length - 1 ? "right" : "center");
    });
    pen.save();
    pen.beginPath();
    pen.rect(0, 0, left + (right - left) * drawn + 4, SH);
    pen.clip();
    const under = pen.createLinearGradient(0, top, 0, low);
    under.addColorStop(0, "#3b8cff66");
    under.addColorStop(1, "#3b8cff05");
    trace([...line, [line[line.length - 1][0], low], [line[0][0], low]]);
    pen.fillStyle = under;
    pen.fill();
    pen.lineJoin = pen.lineCap = "round";
    for (const [colour, width] of [["#3b8cff40", 16], [BLUE, 5]]) {
      trace(line);
      pen.strokeStyle = colour;
      pen.lineWidth = width;
      pen.stroke();
    }
    if (mine.length) {
      trace(mine);
      pen.strokeStyle = own;
      pen.lineWidth = 4;
      pen.globalAlpha = alpha * (best ? 1 : 0.7);
      if (!best) pen.setLineDash([14, 12]);
      pen.stroke();
      pen.setLineDash([]);
    }
    pen.restore();
    const dot = ([x, y], r) => { pen.beginPath(); pen.arc(x, y, r, 0, 7); };
    if (best && drawn > 0.75) {
      const beat = this.resting ? 0.5 : (this.time * 0.7) % 1, show = alpha * clamp((drawn - 0.75) * 5, 0, 1);
      pen.globalAlpha = show * (1 - beat) * 0.8;
      pen.strokeStyle = GOLD;
      pen.lineWidth = 4;
      dot(best, 12 + beat * 34);
      pen.stroke();
      pen.globalAlpha = show;
      pen.fillStyle = "#fff6dc";
      dot(best, 11);
      pen.fill();
    } else if (!this.resting && this.drawn >= 1) { // A light that runs along the line.
      pen.globalAlpha = alpha * 0.9;
      pen.fillStyle = "#dbeaff";
      dot(line[Math.floor(((this.time * 0.16) % 1) * (line.length - 1))], 8);
      pen.fill();
    }
  }

  tube(name, light) {
    const { pen, alpha } = this, F = PLANE[name], facts = this.facts.tubes[name], { level } = this.tubes[name], colour = TUBE_INK[name];
    const at = (u, v) => onPlane(F, u, v), beat = name.length, { ok, img } = this.pictures.get("lab-tubes", light);
    const breath = this.resting ? 1 : 0.93 + 0.07 * Math.sin(this.time * 1.7 + beat);
    pen.save(); // Its glow on the wall, only as far as it is full.
    this.quad(WALL);
    pen.clip();
    pen.globalCompositeOperation = "lighter";
    pen.strokeStyle = colour;
    pen.lineCap = "round";
    for (const [width, strength] of RINGS) {
      pen.globalAlpha = alpha * strength * (light === "day" ? 0.3 : 0.5) * breath;
      pen.lineWidth = width;
      pen.beginPath();
      pen.moveTo(...at(0.5, 1));
      pen.lineTo(...at(0.5, 1 - level));
      pen.stroke();
    }
    pen.restore();
    pen.save();
    this.quad([at(-0.3, 1 - level), at(1.3, 1 - level), at(1.3, 1.03), at(-0.3, 1.03)]);
    pen.clip();
    pen.globalAlpha = alpha;
    if (ok) pen.drawImage(img, ...box(P.crops.tubes));
    for (let i = 0; !this.resting && i < 3; i++) { // Sparks: up when it grew, down when it fell.
      const t = (this.time * 0.22 + i / 3 + beat * 0.13) % 1, up = facts.mark === null || facts.level >= facts.mark - 0.02 ? t : 1 - t;
      const [x, y] = at(0.5, 1 - up * level), r = 26, spark = pen.createRadialGradient(x, y, 0, x, y, r);
      spark.addColorStop(0, "#ffffffb0");
      spark.addColorStop(1, "#ffffff00");
      pen.globalAlpha = alpha * Math.sin(t * Math.PI) * 0.75;
      pen.fillStyle = spark;
      pen.fillRect(x - r, y - r, 2 * r, 2 * r);
    }
    pen.restore();
    pen.globalAlpha = alpha * 0.95;
    pen.strokeStyle = pen.fillStyle = "#fff";
    pen.lineWidth = 3;
    pen.lineCap = "round";
    pen.beginPath();
    pen.moveTo(...at(0.12, 1 - level));
    pen.lineTo(...at(0.88, 1 - level));
    pen.stroke();
    if (facts.top !== null) { // The best in a year.
      pen.strokeStyle = "#ffd257";
      pen.lineWidth = 5;
      pen.beginPath();
      pen.moveTo(...at(-0.2, 1 - facts.top));
      pen.lineTo(...at(1.2, 1 - facts.top));
      pen.stroke();
    }
    if (facts.mark === null) return;
    const [x, y] = at(-0.75, 1 - facts.mark); // Where it was 30 days ago.
    this.quad([at(-0.12, 1 - facts.mark), [x, y - 8], [x, y + 8]]);
    pen.fill();
  }

  /** The light the trainer throws on the floor: blue for an easy ride, then violet, and red at the limit. */
  floorlight(light) {
    const { pen } = this, [a, b, c, d] = FLOOR, middle = [0, 1].map((i) => (a[i] + b[i] + c[i] + d[i]) / 4), t = this.facts.ride.deep;
    const colour = [mix(40, 255, t), mix(130, 50, t), mix(255, 70, t)].map(Math.round).join(), beat = this.resting ? 1 : 0.86 + 0.14 * Math.sin(this.turn * Math.PI * 4);
    pen.save();
    pen.globalCompositeOperation = "lighter";
    pen.globalAlpha = this.alpha * beat * (light === "day" ? 0.5 : 0.85);
    pen.transform((b[0] - a[0]) / 2, (b[1] - a[1]) / 2, (d[0] - c[0]) / 2, (d[1] - c[1]) / 2, ...middle);
    const glow = pen.createRadialGradient(0, 0, 0, 0, 0, 1.15);
    for (const [at, o] of [[0, 0.8], [0.35, 0.5], [0.7, 0.16], [1, 0]]) glow.addColorStop(at, `rgba(${colour},${o})`);
    pen.fillStyle = glow;
    pen.fillRect(-1.2, -1.2, 2.4, 2.4);
    pen.restore();
  }

  /** The medal in its glass case. The case is there without one, too. */
  trophy(light) {
    const { pen, alpha, shown } = this, [low, top] = CASE, dim = light === "day" ? 1 : 0.6;
    if (shown > 0.01) {
      const x = P.medal[0] * W, y = P.medal[1] * H, glow = pen.createRadialGradient(x, y, 4, x, y, 92);
      glow.addColorStop(0, "#ffd98a");
      glow.addColorStop(1, "#ffd98a00");
      pen.save();
      pen.globalCompositeOperation = "lighter";
      pen.globalAlpha = alpha * shown * (light === "day" ? 0.22 : 0.42);
      pen.fillStyle = glow;
      pen.fillRect(x - 95, y - 95, 190, 190);
      pen.restore();
      pen.globalAlpha = alpha * shown;
      this.sprite("lab-medal", light, P.cells.medal, 4, Math.floor(this.spin * 16) % 16, box(P.crops.medal));
    }
    for (const [face, strength] of [[[top[0], top[1], low[1], low[0]], 0.16], [[top[1], top[2], low[2], low[1]], 0.24], [top, 0.3]]) {
      const shine = pen.createLinearGradient(...face[0], ...face[2]);
      for (const [at, colour] of [[0, "#ffffff"], [0.45, "#ffffff30"], [1, "#ffffff90"]]) shine.addColorStop(at, colour);
      this.quad(face);
      pen.globalAlpha = alpha * strength * dim;
      pen.fillStyle = shine;
      pen.fill();
    }
    pen.lineJoin = "round";
    pen.strokeStyle = "#fff";
    pen.lineWidth = 2;
    const edges = [[[low[3], top[3]], 0.3], [[...top, top[0]], 0.8], ...[0, 1, 2].map((i) => [[low[i], top[i]], 0.8])];
    for (const [points, strength] of edges) {
      pen.globalAlpha = alpha * strength * dim;
      pen.beginPath();
      points.forEach((p, i) => (i ? pen.lineTo(...p) : pen.moveTo(...p)));
      pen.stroke();
    }
  }

  labels() {
    for (const t of TUBES) {
      if (!this.facts.tubes[t]) continue;
      const [x, y] = P.wallTop[KEY[t]], head = [x * W, y * H - 4];
      this.pin(this.el.querySelector(`.at-${t}`), head, head[1] - 23, "above");
    }
  }
}
