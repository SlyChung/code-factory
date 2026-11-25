// v18.5 (K4): a refused or waiting session on Health: a session waiting at a permission prompt is stopped, so its line
// is red and urgent (shown in full on top); refusals alone are amber.
const test = require("node:test");
const assert = require("node:assert/strict");
const H = require("../static/health-logic.js");

const DOC = { permissions: [
  { agent: "builders", tone: "red", text: "builders: waiting at a permission prompt since 14:05" },
  { agent: "keeper", tone: "amber", text: "keeper: 1 permission refusal today, the last at 10:00" },
] };

test("the permission lines are signals of their own kind, with their tone", () => {
  const mine = H.signals(DOC).filter((s) => s.kind === "permission");
  assert.deepEqual(mine.map((s) => s.tone), ["red", "amber"]);
  assert.match(mine[0].text, /waiting at a permission prompt since 14:05/);
});

test("a session waiting at a prompt is urgent: its line is on top in full", () => {
  const top = H.layoutSignals(DOC).top;
  assert.ok(top.some((s) => /waiting at a permission prompt since 14:05/.test(s.text)), JSON.stringify(top));
});

test("nothing without them", () => {
  assert.deepEqual(H.signals({}).filter((s) => s.kind === "permission"), []);
});

test("the provisional decisions line", () => {
  const mine = H.signals({ provisional: "provisional decisions: 2 unconfirmed, the oldest 3 d" }).filter((s) => s.kind === "provisional");
  assert.equal(mine.length, 1);
  assert.equal(mine[0].tone, "amber");
});

// v18.5 (K9): a held order on Health, with whom it waits on
test("a held order's line", () => {
  const lines = H.floorLines({ held: [{ order: "wo-" + 12, task: "clock-t2", stage: "code out", on: "owner", who: "owner",
    since: "2026-11-25T14:00:00+00:00" }] }, "2026-11-25T15:00:00+00:00");
  assert.equal(lines.length, 1);
  assert.equal(lines[0].text, "held: wo-" + 12 + " (clock-t2) at code out since 11-25, on the owner");
  assert.equal(lines[0].tone, "amber");
});

// v18.5 (K12): a trade idle with a free order; today's figures per trade
test("a trade idle with a free order, and today's figures", () => {
  const lines = H.floorLines({ idle_free: [{ trade: "builders", free: "wo-" + 3, hours: 25 }],
    trades_today: { builders: { idle_free_hours: 3.5, holds_first_hour: 1, holds_later: 2 } } }, "2026-11-25T15:00:00+00:00");
  const texts = lines.map((l) => l.text);
  assert.ok(texts.includes("builders: idle 25 h with a free order, wo-" + 3), texts);
  assert.ok(texts.includes("builders today: idle with a free order 3.5 h · holds filed in an order's first hour 1, later 2"), texts);
  assert.equal(lines.find((l) => /idle 25 h/.test(l.text)).tone, "red");
});
