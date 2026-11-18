// The review of #25 (v17.4), item 6: the drill-down's per-agent chart ends in a cliff. Like the main chart (#23's item
// 2), each agent's line is solid to yesterday and its segment into today's point dashed: a day so far is not a cliff.
// static/efficiency-logic.js, and the view drawing the tail.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const E = require("../static/efficiency-logic.js");

function doc() {
  return {
    days: [{ day: "2026-11-06", by: { code: 3000 } }, { day: "2026-11-07", by: { code: 900 } },
      { day: "2026-11-08", by: { code: 1200 } }],
    activity_by_agent: {
      code: { builders: { weighted: 3600, subs: {}, days: { "2026-11-06": 2400, "2026-11-07": 900, "2026-11-08": 300 } },
        pipes: { weighted: 600, subs: {}, days: { "2026-11-06": 600 } } } },
  };
}

test("6: each agent's line is solid to yesterday, its segment into today's point dashed", () => {
  const dr = E.drill(doc(), "code", "2026-11-08");
  for (const line of dr.lines) {
    assert.deepEqual(line.solid.map((p) => p.day), ["2026-11-06", "2026-11-07"], line.agent);
    assert.deepEqual(line.tail.map((p) => p.day), ["2026-11-07", "2026-11-08"], line.agent);
    assert.equal(line.points[2].hollow, true, "today's point is hollow, so far");
  }
});

test("6: a window without today has no dashed tail", () => {
  const dr = E.drill(doc(), "code", "2026-11-20");
  assert.deepEqual(dr.lines.map((l) => [l.solid.length, l.tail.length]), [[3, 0], [3, 0]]);
});

test("6: the view draws the drill-down's tail dashed, as the main chart's", () => {
  const src = fs.readFileSync(path.join(__dirname, "..", "static", "efficiency.js"), "utf8");
  const node = src.slice(src.indexOf("function drillNode"), src.indexOf("function releaseNode"));
  assert.match(node, /E\.drill\(d, S\.activity, todayDay\(\)\)/, "the drill-down is told today");
  assert.match(node, /sr\.tail/, "it draws each line's tail");
  assert.match(node, /ef-tail/, "dashed, by the main chart's class");
});
