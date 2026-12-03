// v19.1 (K2, the owner's call 2026-11-29): the board's record on Health. A task with at least one order whose kept state
// and worked-out state disagree is counted, and the count opens to the list: never a list on the page. An order held
// past board.held_limit_hours, and every stuck order, is the owner's to see. A record the kit cannot read says so.
const test = require("node:test");
const assert = require("node:assert/strict");
const H = require("../static/health-logic.js");

const NOW = "2026-11-29T12:00:00+01:00";
const O = (n) => "wo-" + n;
const board = (extra) => Object.assign({ disagreements: [], for_owner: [] }, extra);
const doc = (b) => ({ now: NOW, floor: { stuck: [], held: [], idle_free: [], days: [], findings: [], board: b } });

test("disagreements are a count that opens, even for one task", () => {
  const one = H.layoutSignals(doc(board({ disagreements: [{ task: "clock-t2", kept: "claimed", worked_out: "done" }] })));
  const top = one.top.filter((s) => s.kind === "board");
  assert.equal(top.length, 1);
  assert.equal(top[0].text, "the board: 1 task whose kept state and orders disagree");
  assert.equal(top[0].more, "board");
  const list = one.last.find((l) => l.kind === "board");
  assert.deepEqual(list.rows.map((r) => r.text), ["clock-t2: kept claimed, its orders say done"]);
  const three = H.layoutSignals(doc(board({ disagreements: ["a-t1", "a-t2", "a-t3"].map((t) => (
    { task: t, kept: "claimed", worked_out: "done" })) })));
  assert.equal(three.top.filter((s) => s.kind === "board")[0].text, "the board: 3 tasks whose kept state and orders disagree");
  assert.equal(three.top.filter((s) => /a-t\d:/.test(s.text)).length, 0, "no list on the page");
});

test("none, no line", () => {
  const none = H.layoutSignals(doc(board({})));
  assert.equal(none.top.filter((s) => s.kind === "board").length, 0);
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
