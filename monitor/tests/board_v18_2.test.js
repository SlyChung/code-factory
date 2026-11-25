// v18.2 (K4): each task's orders on the Board with their stage and whom each waits on (static/board-logic.js).
const test = require("node:test");
const assert = require("node:assert/strict");
const B = require("../static/board-logic.js");

test("an order's line: its number, its stage, whom it waits on", () => {
  assert.equal(B.orderLine({ order: "job-11", stage: "tests with the inspector", waits_on: "inspector" }),
    "job-11 · tests with the inspector · waits on inspector");
  assert.equal(B.orderLine({ order: "job-13", stage: "code done", waits_on: null }), "job-13 · code done");
  assert.equal(B.orderLine({ order: "job-12", stage: null, waits_on: null }), "job-12");
});

test("a task's orders: from its stages when the collector sends them, else its order numbers", () => {
  assert.deepEqual(B.orderLines({ orders: ["job-11"], stages: [{ order: "job-11", stage: "code out", waits_on: "parcels" }] }),
    ["job-11 · code out · waits on parcels"]);
  assert.deepEqual(B.orderLines({ orders: ["job-11", "job-12"] }), ["job-11", "job-12"]);
  assert.deepEqual(B.orderLines({ orders: [] }), []);
});
