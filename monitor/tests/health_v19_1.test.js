// v19.1 (K2): the board's record on Health. An order held past board.held_limit_hours, and every stuck order, is the
// owner's to see. A record the kit cannot read says so. v19.2 (K8): the count of disagreements went with the kept state.
const test = require("node:test");
const assert = require("node:assert/strict");
const H = require("../static/health-logic.js");

const NOW = "2026-11-29T12:00:00+01:00";
const O = (n) => "wo" + n;
const board = (extra) => Object.assign({ disagreements: [], for_owner: [] }, extra);
const doc = (b) => ({ now: NOW, floor: { stuck: [], held: [], idle_free: [], days: [], findings: [], board: b } });

test("v19.2 (K8): the count of disagreements went: a floor document carrying one shows nothing for it", () => {
  const got = H.layoutSignals(doc(board({ disagreements: [{ task: "p1-t2-builders", kept: "claimed", worked_out: "done" }] })));
  assert.equal(got.top.filter((s) => /disagree/.test(s.text)).length, 0);
});

test("held too long and stuck orders are the floor's lines, for the owner", () => {
  const lines = H.floorLines(doc(board({ for_owner: [{ order: O(3), agent: "builders", why: "held 30 h" },
                                                     { order: O(4), agent: "readers", why: "stuck" }] })).floor, NOW);
  assert.deepEqual(lines.map((l) => [l.tone, l.text]), [["red", "held 30 h: " + O(3) + " (builders)"],
                                                         ["red", "stuck: " + O(4) + " (readers): factory board free " + O(4)]]);
});

test("a record the kit cannot read says so", () => {
  const lines = H.floorLines(doc({ unreadable: "Board/record/tasks/x.json cannot be read" }).floor, NOW);
  assert.deepEqual(lines.map((l) => l.tone), ["red"]);
  assert.match(lines[0].text, /the board's record cannot be read: Board\/record\/tasks\/x\.json/);
});
