// v18.4 (K1.7): the Board lists each standing approval: how often it ran today and in all, its last result, suspended.
const test = require("node:test");
const assert = require("node:assert/strict");
const B = require("../static/board-logic.js");

test("one line a template", () => {
  const lines = B.standingLines({ standing: [
    { name: "look", today: 2, total: 14, last: "exit 0", suspended: null, cap: 10 },
    { name: "tag", today: 0, total: 3, last: "exit 1", suspended: "r9 exited 1", cap: null }] });
  assert.deepEqual(lines, ["STANDING look · today 2 of 10 · in all 14 · last exit 0",
    "STANDING tag · today 0 · in all 3 · last exit 1 · SUSPENDED: r9 exited 1"]);
  assert.deepEqual(B.standingLines({}), []);
});

// v18.4 (K11, A4): the numbers, a line a week, a line a goal, a line a template; counts and times only.
test("the run numbers' lines", () => {
  const lines = B.runNumberLines({ run_numbers: {
    weeks: { "2026-W46": { filed: 6, clean: 4, failed: 1, denied: 1, refused: 3, hours_waited: 7.4, sittings: 2, per_sitting: 2, standing: 1, rerun: 1 } },
    goals: { "p1-clock3": { filed: 5, clean: 3, failed: 1, denied: 1, refused: 0, hours_waited: 5.4, sittings: 1, per_sitting: 3, standing: 1, rerun: 1 } },
    templates: { look: { runs: 2, suspensions: 1, refused: { list: 1 } } } } });
  assert.deepEqual(lines, [
    "WEEK 2026-W46 · filed 6 · clean 4 · failed 1 · denied 1 · refused at filing 3 · waited 7.4 h · 2 sittings, 2 a sitting · by standing approval 1 · by rerun window 1",
    "GOAL p1-clock3 · filed 5 · clean 3 · failed 1 · denied 1 · refused at filing 0 · waited 5.4 h · 1 sitting, 3 a sitting · by standing approval 1 · by rerun window 1",
    "TEMPLATE look · runs 2 · suspended 1 · refused: list 1"]);
  assert.deepEqual(B.runNumberLines({}), []);
});
