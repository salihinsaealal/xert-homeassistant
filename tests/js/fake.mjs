// The little of a browser that the drawing code needs.
export function fake() {
  const found = {};
  return {
    attrs: {}, style: {}, innerHTML: "", textContent: "", append() {}, addEventListener() {}, querySelectorAll: () => [],
    setAttribute(k, v) { this.attrs[k] = String(v); },
    querySelector(s) { return (found[s] ??= fake()); },
  };
}
