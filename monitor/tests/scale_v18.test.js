// #32's follow-up 1 (first commits of v18): the outlier rule acts on a short series too. The largest day is judged
// against the rest of the window without it, from four values up; a chart that pools series judges each day by its
// highest value.
const test = require("node:test");
const assert = require("node:assert/strict");
const C = require("../static/scale-logic.js");
const H = require("../static/health-logic.js");
const S = require("./_samples.js");
H.configure(S.factory());
const nice = (m) => H.niceTop(m);
const series = (n, far) => Array.from({ length: n }, (_, i) => (i === far ? 1500 : 120 + (i * 13) % 40));

test("7 and 14 values with one at about 10x the rest: clipped", () => {
  for (const n of [7, 14]) {
    const r = C.ceiling(series(n, 3), nice);
    assert.equal(r.clipped, true, n + " values");
    assert.ok(r.top < 500, n + ": " + r.top);
  }
});

test("a window of three days, as before; no outlier, unchanged; two far days, the axis follows them", () => {
  assert.equal(C.ceiling([100, 120, 1500], nice).clipped, false);
  const plain = series(14, -1);
  assert.deepEqual(C.ceiling(plain, nice), { top: nice(Math.max(...plain)), clipped: false, max: Math.max(...plain) });
  const two = series(14, 3);
  two[9] = 1400;
  assert.equal(C.ceiling(two, nice).clipped, false);
});

function days(n, far) {
  return { days: Array.from({ length: n }, (_, i) => {
    const f = i === far ? 1500 : 120 + (i * 13) % 40;
    return { d: "2026-10-" + String(i + 1).padStart(2, "0"), wd: true, files: f, dist: Math.round(f * 0.8), words: f * 100,
      toA: 1, snd: [f, 0, 0, 0, 0, 0, 0], open: 1 };
  }) };
}

test("the headline sparkline (14 points) clips its far day", () => {
  const P = H.prepare(days(14, 9));
  const tile = H.tiles(P, H.windowOf(P, "all")).filter((t) => t.id === "dist")[0];
  assert.ok(tile.spark.top < 500, tile.spark.top);
  // K2.2 on the sparkline too: the clipped point sits at the top edge with its real number beside it
  const over = tile.spark.pts.filter((p) => p.over);
  assert.equal(over.length, 1);
  assert.equal(over[0].y, 1);
  assert.equal(over[0].label, "1,200");
  assert.ok(tile.spark.pts.filter((p) => !p.over).every((p) => p.label === null));
});

test("the daily panel's two series over 7 days with one far day: clipped, judged by each day's highest value", () => {
  const P = H.prepare(days(7, 4));
  const cols = H.columns(P, H.windowOf(P, "all"));
  const s = H.chartScale(cols, [(r) => r.files, (r) => r.dist]);
  assert.equal(s.clipped, true);
  assert.ok(s.top < 500, s.top);
});
