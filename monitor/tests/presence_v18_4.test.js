// v18.4 (K6, K7): "I'm here" and the poke on the page (static/presence-logic.js). The page sends fixed choices only.
const test = require("node:test");
const assert = require("node:assert/strict");
const P = require("../static/presence-logic.js");

const NOW = 1000000;

test("the time left, on every page, while the window is open", () => {
  assert.equal(P.leftText({ open: true, until: NOW + 42 * 60 - 10 }, NOW), "You're here · 42 min left");
  assert.equal(P.leftText({ open: true, until: NOW + 30 }, NOW), "You're here · 1 min left");
  assert.equal(P.leftText({ open: false, until: NOW - 5 }, NOW), null);
  assert.equal(P.leftText(null, NOW), null);
});

test("the three lengths as the collector gives them, and the body each sends", () => {
  assert.deepEqual(P.lengths({ lengths: [30, 60, 120] }), [30, 60, 120]);
  assert.deepEqual(P.lengths({}), []);
  assert.deepEqual(P.hereBody(60), { minutes: 60 });
  assert.deepEqual(P.endBody(), { end: true });
  assert.deepEqual(P.pokeBody("builders", false), { agent: "builders" });
  assert.deepEqual(P.pokeBody("builders", true), { agent: "builders", anyway: true });
});

test("a poke's answer: done, the gate's question, or why not", () => {
  assert.deepEqual(P.pokeResult(200, { poke: "poked toyworks-builders" }), { done: true, text: "poked toyworks-builders" });
  assert.deepEqual(P.pokeResult(409, { ask: "the usage gate is shut: poke builders anyway?" }),
    { ask: "the usage gate is shut: poke builders anyway?" });
  assert.deepEqual(P.pokeResult(409, { error: "builders was poked 12 s ago: once a minute" }),
    { error: "builders was poked 12 s ago: once a minute" });
  assert.deepEqual(P.pokeResult(500, null), { error: "not poked (500)" });
});
