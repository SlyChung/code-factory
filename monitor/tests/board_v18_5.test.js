// v18.5 (K6): a carried task on the Board says it is carried, and from which goal.
const test = require("node:test");
const assert = require("node:assert/strict");
const B = require("../static/board-logic.js");

test("a carried task's mark names the goal it came from", () => {
  assert.equal(B.carriedText({ carried_from: "p1-clock1" }), "CARRIED FROM p1-clock1");
  assert.equal(B.carriedText({ carried_from: null }), null);
  assert.equal(B.carriedText({}), null);
});

// v18.5 (K7): a task's hours by what it waited on, and the goal's
test("the time line", () => {
  assert.equal(B.timeText({ time: { text: "waiting to start 2 h" } }), "TIME · waiting to start 2 h");
  assert.equal(B.timeText({ time: null }), null);
  assert.equal(B.timeText({}), null);
});

// v18.5 (K1): a task built on a provisional decision is marked
test("the provisional mark", () => {
  assert.equal(B.provisionalText({ provisional: ["D-0007 Lag Is One Tick"] }), "ON A PROVISIONAL DECISION: D-0007");
  assert.equal(B.provisionalText({ provisional: [] }), null);
  assert.equal(B.provisionalText({}), null);
});
