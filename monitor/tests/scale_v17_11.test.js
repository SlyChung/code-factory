// v17.11 (K2): one outlier does not set a chart's scale. One rule, static/scale-logic.js, used by every chart of one
// value per day or per hour; a chart of shares is left alone.
const test = require("node:test");
const assert = require("node:assert/strict");
const C = require("../static/scale-logic.js");
const H = require("../static/health-logic.js");
const E = require("../static/efficiency-logic.js");
const S = require("./_samples.js");
H.configure(S.factory());

const thirty = (out) => Array.from({ length: 30 }, (_, i) => (out[i] !== undefined ? out[i] : 100 + (i * 37) % 190));
const niceH = (m) => H.niceTop(m);

test("the rule's numbers are named", () => {
  assert.deepEqual([C.OUTLIER.factor, C.OUTLIER.percentile, C.OUTLIER.room], [2, 0.95, 1.5]);
});

test("30 days, one at 4,000, the rest under 300: the ceiling is 1.5 x the 95th percentile, rounded up", () => {
  const v = thirty({ 17: 4000 });
  const r = C.ceiling(v, niceH);
  assert.equal(r.clipped, true);
  const sorted = v.slice().sort((a, b) => a - b), pos = 0.95 * 29, lo = Math.floor(pos);
  const p95 = sorted[lo] + (pos - lo) * (sorted[lo + 1] - sorted[lo]);
  assert.equal(r.top, niceH(1.5 * p95));
  assert.ok(r.top < 1000, r.top);
  assert.equal(r.max, 4000);
  const others = v.filter((x) => x !== 4000);
  assert.ok(Math.max(...others) / r.top > 0.4, "the other days are no longer flat on the axis");
});

test("no outlier and a window of three days: the axis as today; two rare far days clipped", () => {
  const plain = thirty({});
  assert.deepEqual(C.ceiling(plain, niceH), { top: niceH(Math.max(...plain)), clipped: false, max: Math.max(...plain) });
  assert.equal(C.ceiling([100, 120, 4000], niceH).clipped, false, "three days: no percentile to lean on");
  // #32's follow-up 1: in a 30-day window a second far day sits above the rest's 95th percentile too, so both are
  // clipped (each marked); in a short window (scale_v18.test.js) two far days still set the scale
  assert.equal(C.ceiling(thirty({ 5: 4000, 17: 3800 }), niceH).clipped, true, "two rare far days are clipped");
});

test("the full-scale switch draws it as today", () => {
  const v = thirty({ 17: 4000 });
  assert.deepEqual(C.ceiling(v, niceH, true), { top: niceH(4000), clipped: false, max: 4000 });
});

test("a value above the ceiling: drawn at the top edge, with its real number beside it", () => {
  const v = thirty({ 17: 4000 }), top = C.ceiling(v, niceH).top;
  assert.deepEqual(C.mark(4000, top), { y: 1, over: true, label: "4,000" });
  assert.deepEqual(C.mark(150, top), { y: 150 / top, over: false, label: null });
});

// ---------------------------------------------------------------- the charts that use it
function healthDays(letters) {
  return { days: letters.map((n, i) => ({ d: "2026-10-" + String(i + 1).padStart(2, "0"), wd: true, files: n, dist: n,
    words: n * 100, toA: 1, snd: [n, 0, 0, 0, 0, 0, 0], open: 1 })) };
}

test("Health's daily panel: the outlier day is clipped and labelled; full scale as today", () => {
  const P = H.prepare(healthDays(thirty({ 17: 4000 })));
  const W = H.windowOf(P, "30d"), cols = H.columns(P, W);
  const f = (r) => r.files;
  const top = H.chartTop(cols, [f]);
  assert.ok(top < 1000, top);
  const s = H.series(cols, f, top);
  const over = s.pts.filter((p) => p.over);
  assert.deepEqual(over.map((p) => [p.y, p.label]), [[0, "4,000"]]);
  assert.equal(H.chartTop(cols, [f], true), H.niceTop(4000));
});

test("Health's share tile is left alone", () => {
  const P = H.prepare(healthDays(thirty({ 17: 4000 })));
  const tile = H.tiles(P, H.windowOf(P, "30d")).filter((t) => t.id === "taskFile")[0];
  assert.equal(tile.spark ? tile.spark.top : 1, 1);
});

test("Efficiency's daily chart: the outlier day's bar stops at the top with its number; full scale as today", () => {
  const days = Array.from({ length: 30 }, (_, i) => ({ day: "2026-10-" + String(i + 1).padStart(2, "0"),
    by: { code: i === 17 ? 4000000 : 100000 + (i * 3700) % 190000 } }));
  const c = E.chart({ days }, "2026-10-30");
  const bar = c.bars[17];
  assert.equal(bar.height, 100);
  assert.equal(bar.over, true);
  assert.equal(bar.overLabel, "4M");
  assert.ok(c.top < 1000000, c.top);
  const full = E.chart({ days }, "2026-10-30", true);
  assert.equal(full.bars[17].over, false);
  assert.ok(full.top >= 4000000);
});

test("Efficiency's lines: the outlier day is clipped, its points over the top marked with their number; full scale as before", () => {
  const days = Array.from({ length: 30 }, (_, i) => ({ day: "2026-10-" + String(i + 1).padStart(2, "0"),
    by: { code: i === 17 ? 4000000 : 100000 + (i * 3700) % 190000, tests: i === 17 ? 2000000 : 50000 } }));
  const l = E.lines({ days }, "2026-10-30", {}, false);
  assert.ok(l.top < 1000000, l.top);
  const code = l.series.filter((s) => s.activity === "code")[0];
  const p = code.points[17];
  assert.deepEqual([p.y, p.over, p.label], [100, true, "4M"]);
  assert.equal(code.points[3].over, false);
  const full = E.lines({ days }, "2026-10-30", {}, false, true);
  assert.ok(full.top >= 4000000);
  assert.equal(full.series.filter((s) => s.activity === "code")[0].points[17].over, false);
  assert.equal(l.clipped, true);
});
