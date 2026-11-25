// v18.5 (K6): a carried task on the Board says it is carried, and from which goal.
const test = require("node:test");
const assert = require("node:assert/strict");
const B = require("../static/board-logic.js");

test("a carried task's mark names the goal it came from", () => {
  assert.equal(B.carriedText({ carried_from: "clock-g1" }), "CARRIED FROM clock-g1");
  assert.equal(B.carriedText({ carried_from: null }), null);
  assert.equal(B.carriedText({}), null);
});
