// v18.2 (K4): each task's orders on the Board with their stage and whom each waits on (static/board-logic.js).
const test = require("node:test");
const assert = require("node:assert/strict");
const B = require("../static/board-logic.js");

test("an order's line: its number, its stage, whom it waits on", () => {
  assert.equal(B.orderLine({ order: "wo11", stage: "tests with the inspector", waits_on: "inspector" }),
    "wo11 · tests with the inspector · waits on inspector");
  assert.equal(B.orderLine({ order: "wo13", stage: "code done", waits_on: null }), "wo13 · code done");
  assert.equal(B.orderLine({ order: "wo12", stage: null, waits_on: null }), "wo12");
});

test("a task's orders: from its stages when the collector sends them, else its order numbers", () => {
  assert.deepEqual(B.orderLines({ orders: ["wo11"], stages: [{ order: "wo11", stage: "code out", waits_on: "parcels" }] }),
    ["wo11 · code out · waits on parcels"]);
  assert.deepEqual(B.orderLines({ orders: ["wo11", "wo12"] }), ["wo11", "wo12"]);
  assert.deepEqual(B.orderLines({ orders: [] }), []);
});
