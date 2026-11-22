// v17.11 (K6): the usage chart's readout leaves the plot. static/logic.js readoutLayout: the strip above the plot (under
// it below 720 px), a thin marker on the hour it describes; it never covers the usage line, the pace line or the
// projection, wherever the highlight is.
const test = require("node:test");
const assert = require("node:assert/strict");
const L = require("../static/logic.js");

const overlap = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
const plot = { x: 220, y: 60, w: 900, h: 260 };

test("the readout's box and the plot's never overlap: the left edge, the middle and now", () => {
  const n = 48;
  for (const i of [0, 24, n - 1]) {
    for (const width of [1440, 390]) {
      const r = L.readoutLayout(plot, i, n, width);
      assert.ok(!overlap(r.readout, plot), "i=" + i + " width=" + width);
      assert.ok(r.marker.x >= plot.x && r.marker.x <= plot.x + plot.w, "the marker on the hour");
    }
  }
});

test("above the plot on a wide screen, under it below 720 px", () => {
  assert.equal(L.readoutLayout(plot, 3, 48, 1440).where, "above");
  assert.ok(L.readoutLayout(plot, 3, 48, 1440).readout.y + L.readoutLayout(plot, 3, 48, 1440).readout.h <= plot.y);
  assert.equal(L.readoutLayout(plot, 3, 48, 390).where, "below");
  assert.ok(L.readoutLayout(plot, 3, 48, 390).readout.y >= plot.y + plot.h);
  assert.equal(L.readoutLayout(plot, 3, 48, 720).where, "above");
});

test("the marker sits at the centre of the hour it describes", () => {
  const r = L.readoutLayout(plot, 0, 4, 1440);
  assert.equal(r.marker.x, plot.x + plot.w / 8);
});
