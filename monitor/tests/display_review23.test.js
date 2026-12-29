// The review of #23 (v17.2), its four display items, carried as v17.4's first commits:
//   1 the lines view is scaled to the largest activity, the total kept out of the plot until its legend entry is clicked
//   2 the last segment, into today's point, is dashed: a day so far is not a cliff
//   3 the drill-down's per-agent chart and the Design screen's "By kind" chart get the main chart's axis: ticks with
//     values, and the first and last day or phase labelled
//   4 a goal that hasn't opened shows no catch rate
// static/efficiency-logic.js and static/design-logic.js, no DOM.
const test = require("node:test");
const assert = require("node:assert/strict");
const E = require("../static/efficiency-logic.js");
const D = require("../static/design-logic.js");
const S = require("./_samples.js");

function doc() {
  return {
    days: [{ day: "2026-11-06", by: { code: 3000, mail: 600 } }, { day: "2026-11-07", by: { mail: 900, rework: 300 } },
      { day: "2026-11-08", by: { code: 1200 } }],
    activity_by_agent: {
      code: { builders: { weighted: 3600, subs: {}, days: { "2026-11-06": 2400, "2026-11-08": 1200 } },
        pipes: { weighted: 600, subs: {}, days: { "2026-11-06": 600 } } } },
    releases: [],
  };
}

test("1: the lines view is scaled to the largest activity shown, the total out of the plot by default", () => {
  const c = E.lines(doc(), "2026-11-08", {});
  assert.equal(c.top, 3000, "code's 3,000 sets the scale, not the total's 3,600");
  assert.deepEqual(c.ticks.map((t) => t.label), ["0", "1k", "2k", "3k"]);
  assert.equal(c.series[0].points[0].y, 100);
  assert.equal(c.showTotal, false);
  assert.equal(c.total.hidden, true, "a legend entry that is off until clicked");
  const shown = E.lines(doc(), "2026-11-08", {}, true);
  assert.equal(shown.total.hidden, false);
  assert.equal(shown.top, E.chart(doc(), "2026-11-08").top, "with the total shown, the scale holds it");
  assert.equal(E.lines(doc(), "2026-11-08", { code: true }).top, 1000, "a hidden line leaves the scale to the rest");
  assert.match(E.dayText(doc(), "2026-11-06", "2026-11-08"), /^2026-11-06: 3\.6k tokens/, "the hover keeps the total");
});

test("2: the segment into today's point is dashed; the solid line ends at yesterday", () => {
  const c = E.lines(doc(), "2026-11-08", {});
  const code = c.series[0];
  assert.deepEqual(code.solid.map((p) => p.day), ["2026-11-06", "2026-11-07"]);
  assert.deepEqual(code.tail.map((p) => p.day), ["2026-11-07", "2026-11-08"]);
  assert.deepEqual(c.total.tail.map((p) => p.day), ["2026-11-07", "2026-11-08"]);
  const past = E.lines(doc(), "2026-11-20", {}).series[0];
  assert.deepEqual([past.solid.length, past.tail.length], [3, 0], "a window without today has no dashed tail");
});

test("3: the drill-down's chart has ticks with values and its first and last day labelled", () => {
  const dr = E.drill(doc(), "code");
  assert.equal(dr.top, 3000, "2,400 + 600 on 11-06, rounded up to a round top");
  assert.deepEqual(dr.ticks.map((t) => t.label), ["0", "1k", "2k", "3k"]);
  assert.deepEqual(dr.ticks.map((t) => Math.round(t.pct)), [0, 33, 67, 100]);
  assert.deepEqual(dr.days, { first: "11-06", last: "11-08" });
  assert.equal(dr.lines[0].points[0].y, 80, "builders' 2,400 of 3,000");
});

test("3: the Design screen's By kind chart has ticks with values and its first and last phase labelled", () => {
  const c = D.kindChart(S.load("fleet-monitor-board", "sample-design.json"));
  assert.ok(c.ticks.length >= 3, JSON.stringify(c.ticks));
  assert.equal(c.ticks[0].label, "0.00");
  assert.equal(c.ticks[c.ticks.length - 1].value, c.top, "the top tick is the scale's top");
  assert.ok(c.top >= Math.max(...c.series.flatMap((s) => s.points.map((p) => p.value || 0))));
  assert.deepEqual(c.labels, { first: "p1-clock1", last: "p1-clock2" });
});

test("4: a goal that hasn't opened shows no catch rate", () => {
  const d = S.load("fleet-monitor-board", "sample-design.json");
  const rows = D.phaseRows(d);
  const g3 = rows.find((r) => r.goal === "p1-clock3");
  assert.equal(g3.place, "planned");
  assert.equal(g3.catchRate, "—", "a review gap and nothing built: no rate yet");
  d.phases.find((p) => p.goal === "p1-clock3").catch_rate = 1;
  assert.equal(D.phaseRows(d).find((r) => r.goal === "p1-clock3").catchRate, "—", "even if a collector sends one");
});
