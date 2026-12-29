// V20 (K3): Health's lines most urgent first, the series' findings placed among the old. A floor finding the kit serves
// red (an agent not working: no lanes, stopped, the planner down, a clear owed; a board nothing can move) is a "loop"
// line, after the watcher's and before the meter's, shown in full at the top; an amber one stays with the floor's lines.
const test = require("node:test");
const assert = require("node:assert/strict");
const H = require("../static/health-logic.js");

const NOW = "2026-12-01T12:00:00+01:00";
const DOC = {
  now: NOW,
  watch: { alarm: { line: "3 of 5 sessions silent" } },
  permissions: [{ tone: "amber", text: "keeper: 2 refusals today" }],
  stuck: [{ agent: "builders", letter: "2026-11-30-keeper-a-note.md", since: "2026-11-30T09:00:00+01:00", pokes: 3 }],
  floor: {
    findings: [
      { letter: "builders", what: "builders has an order picked and its session is not up", kind: "stopped", tone: "red" },
      { letter: "p1-t4-builders", what: "p1-t4-builders has waited 30 h for the planner", kind: "planner wait", tone: "amber" },
    ],
  },
};

test("a red finding is a loop line, after the watcher's and before the meter's and the stuck letters", () => {
  const got = H.signals(DOC);
  const kinds = got.map((s) => s.kind);
  const loop = got.filter((s) => s.kind === "loop");
  assert.deepEqual(loop.map((s) => [s.tone, s.text]),
                   [["red", "builders has an order picked and its session is not up"]]);
  assert.ok(kinds.indexOf("watch") < kinds.indexOf("loop"));
  assert.ok(kinds.indexOf("loop") < kinds.indexOf("permission"));
  assert.ok(kinds.indexOf("loop") < kinds.indexOf("stuck"));
});

test("an amber finding stays with the floor's lines", () => {
  const floor = H.signals(DOC).filter((s) => s.kind === "floor");
  assert.deepEqual(floor.map((s) => [s.tone, s.text]), [["amber", "the floor: p1-t4-builders has waited 30 h for the planner"]]);
});

test("a loop line is shown in full at the top", () => {
  const top = H.layoutSignals(DOC).top.filter((s) => s.kind === "loop");
  assert.equal(top.length, 1);
  assert.equal(top[0].more, undefined);
});
