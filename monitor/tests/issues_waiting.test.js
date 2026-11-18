// v17.4 (K3): Health's issues line, "2 new · 5 waiting on the kit · oldest 14 d". The amber and red ages count the top
// only (amber from 2 days, red from 5, as before); the waiting count has its own (amber from 7 days, red from 14).
const test = require("node:test");
const assert = require("node:assert/strict");
const H = require("../static/health-logic.js");

function line(issues) {
  return H.prepare({ now: "2026-10-12T12:00:00Z", agents: [], issues: issues }).issues;
}

test("the line names the top and what waits on the kit", () => {
  assert.deepEqual(line({ count: 2, oldest_days: 1, waiting: 5, waiting_oldest_days: 14 }),
    { text: "issues: 2 new · 5 waiting on the kit · oldest 14 d", tone: "red" });
  assert.deepEqual(line({ count: 2, oldest_days: 1 }), { text: "issues: 2 new · oldest 1 d", tone: "" });
  assert.deepEqual(line({ count: 0, oldest_days: 0, waiting: 1, waiting_oldest_days: 3 }),
    { text: "issues: 1 waiting on the kit · oldest 3 d", tone: "" });
  assert.equal(line({ count: 0, oldest_days: 0 }), null);
});

test("the top's ages: amber from 2 days, red from 5", () => {
  assert.equal(line({ count: 1, oldest_days: 2 }).tone, "amber");
  assert.equal(line({ count: 1, oldest_days: 5 }).tone, "red");
});

test("waiting on the kit has its own ages: amber from 7 days, red from 14; a waiting letter of 5 days is not red", () => {
  assert.equal(line({ count: 0, oldest_days: 0, waiting: 1, waiting_oldest_days: 5 }).tone, "");
  assert.equal(line({ count: 0, oldest_days: 0, waiting: 1, waiting_oldest_days: 7 }).tone, "amber");
  assert.equal(line({ count: 0, oldest_days: 0, waiting: 1, waiting_oldest_days: 14 }).tone, "red");
  assert.equal(line({ count: 1, oldest_days: 1, waiting: 1, waiting_oldest_days: 8 }).tone, "amber");
});

test("the millwright not running still says so, at least amber", () => {
  assert.deepEqual(line({ count: 0, oldest_days: 0, waiting: 1, waiting_oldest_days: 1, millwright: "down" }),
    { text: "issues: 1 waiting on the kit · oldest 1 d · the millwright is not running", tone: "amber" });
});
