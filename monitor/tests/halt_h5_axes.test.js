// V20 (H5): every time axis marks the halted spans, as installs and phases are marked. The timeline strip History and
// Efficiency share (static/efficiency-logic.js timeline) draws each span as a band and each halt and resume as an event
// tick; the daily axes (Health's daily panel and its orders and mail bars, Design's open gaps) mark a halted day with
// its minutes; Lanes lays the span over every lane.
//
//   node --test tests/halt_h5_axes.test.js     (in monitor/)
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const E = require("../static/efficiency-logic.js");

const T = Date.UTC(2026, 11, 10), H = 3600000;
const iso = (t) => new Date(t).toISOString().replace(".000Z", "+00:00");
const HALT = { halted: true, since: iso(T + 20 * H), why: null, now: false, unknown: false,
  spans: [{ from: iso(T + 4 * H), to: iso(T + 6 * H), why: "a test", now: false }, { from: iso(T + 20 * H), to: null, why: null, now: false }],
  days: { "2026-12-10": 240 }, interrupted: null };

test("the timeline strip: each halted span inside the window is a band, the open one to now", () => {
  const g = E.timeline({ halt: HALT }, T, T + 24 * H, T + 22 * H, 0);
  assert.equal(g.halts.length, 2);
  assert.ok(Math.abs(g.halts[0].left - 4 / 24 * 100) < 1e-9);
  assert.ok(Math.abs(g.halts[0].width - 2 / 24 * 100) < 1e-9);
  assert.ok(Math.abs(g.halts[1].left - 20 / 24 * 100) < 1e-9);
  assert.ok(Math.abs(g.halts[1].width - 2 / 24 * 100) < 1e-9, "the open span runs to now, not to the window's end");
  assert.match(g.halts[0].title, /^halted by the owner from Thu 10 Dec 04:00 to Thu 10 Dec 06:00: a test/);
  assert.match(g.halts[1].title, /^halted by the owner since Thu 10 Dec 20:00/);
});

test("the timeline strip: each halt and each resume is an event tick", () => {
  const g = E.timeline({ halt: HALT }, T, T + 24 * H, T + 22 * H, 0);
  assert.deepEqual(g.ticks.map((t) => [t.kind, t.label]), [["halt", "halted"], ["resume", "resumed"], ["halt", "halted"]]);
  assert.ok(Math.abs(g.ticks[1].pct - 6 / 24 * 100) < 1e-9);
});

test("no halt, no band and no tick; a span outside the window is not drawn", () => {
  assert.deepEqual(E.timeline({}, T, T + 24 * H, T + 22 * H, 0).halts, []);
  const g = E.timeline({ halt: HALT }, T + 7 * H, T + 19 * H, T + 22 * H, 0);
  assert.deepEqual([g.halts.length, g.ticks.length], [0, 0]);
});

test("each screen with a time axis draws the halted spans", () => {
  const rd = (f) => fs.readFileSync(path.join(__dirname, "..", "static", f), "utf8");
  assert.match(rd("app.js"), /g\.halts\.forEach/, "History's strip");
  assert.match(rd("efficiency.js"), /g\.halts\.forEach/, "Efficiency's strip");
  assert.match(rd("design.js"), /HL\.dayMinutes/, "Design's open gaps by day");
  assert.match(rd("health.js"), /HL\.dayMinutes/, "Health's daily charts");
  const css = rd("app.css");
  for (const c of [".htl-halt", ".ef-halt", ".seg.halt", ".hhalt", ".hb-hlt", ".dz-scol.halt", ".hw-col.halt"]) assert.ok(css.includes(c), c);
});

// V20 (H5): Efficiency leaves halted time out of a release's days live (collector/efficiency.py), and says how much
test("a release's days live say the halted days they leave out", () => {
  const r = { release: "v14", t0: 0, days: 4, halted_days: 2, short: false, weighted: 0, by_activity: {} };
  assert.equal(E.relCells(r, 0).live, "4.0 d (2.0 d halted, left out)");
  assert.equal(E.relCells(Object.assign({}, r, { halted_days: 0 }), 0).live, "4.0 d");
});
