// The little of a browser that the drawing code needs.
const paint = { addColorStop() {} };

/** A canvas pen that only counts, and refuses numbers that are none. */
export function fakePen(canvas = { width: 0, height: 0 }) {
  const pen = { canvas, words: [], drawn: [], calls: 0 };
  return new Proxy(pen, {
    get(target, key) {
      if (key in target) return target[key];
      return (...args) => {
        for (const v of args.flat()) if (typeof v === "number" && !Number.isFinite(v)) throw new Error(`${String(key)}(${args})`);
        target.calls++;
        if (key === "fillText") target.words.push(args[0]);
        if (key === "drawImage") target.drawn.push(args[0].name);
        if (key === "measureText") return { width: String(args[0]).length * 10 };
        return String(key).startsWith("create") ? paint : undefined;
      };
    },
    set(target, key, value) {
      if (typeof value === "number" && !Number.isFinite(value)) throw new Error(`${String(key)} = ${value}`);
      target[key] = value;
      return true;
    },
  });
}

/** Pictures that are there, except those named in `missing`. */
export function fakePictures(missing = []) {
  return {
    watchers: new Set(), asked: new Set(), tidied: 0, tidy() { this.tidied++; },
    get(name, light) {
      const key = `${name}-${light}`, bad = missing.includes(name) || missing.includes(key);
      this.asked.add(key);
      return { ok: !bad, bad, img: { name: key } };
    },
  };
}

export function fake(more = {}) {
  const found = {}, classes = new Set();
  let pen;
  return {
    offsetLeft: 16, offsetTop: 14, offsetWidth: 80, offsetHeight: 40, ...more, dataset: {}, classList: { toggle: (c, on) => (on ? classes.add(c) : classes.delete(c)), contains: (c) => classes.has(c) },
    getContext() { return (pen ??= fakePen(this)); }, replaceWith(el) { this.became = el; },
    attrs: {}, style: {}, innerHTML: "", textContent: "", append() {}, addEventListener() {}, querySelectorAll: () => [],
    setAttribute(k, v) { this.attrs[k] = String(v); },
    querySelector(s) { return (found[s] ??= fake()); },
  };
}
