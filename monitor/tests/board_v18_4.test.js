// v18.4 (K9): a request's line on the Board says what it holds up, as the console does.
const test = require("node:test");
const assert = require("node:assert/strict");
const S = require("./_samples.js");
const B = require("../static/board-logic.js");

const NOW = "2026-10-30T12:00:00-04:00";
const base = () => S.load("fleet-monitor-board", "sample-board.json").queue[0];

test("a request holding more than its own task says so", () => {
  const r = B.requestLine(Object.assign({}, base(), { holds: { tasks: 2, requests: 3 } }), NOW);
  assert.equal(r.holds, "holds 2 tasks · 3 requests");
  const one = B.requestLine(Object.assign({}, base(), { holds: { tasks: 1, requests: 1 } }), NOW);
  assert.equal(one.holds, "holds 1 task · 1 request");
});

test("one holding nothing more has no such line", () => {
  assert.equal(B.requestLine(Object.assign({}, base(), { holds: undefined }), NOW).holds, null);
});

// v18.4 (K10): the badge, at the notice's crossing
test("the badge when the queue needs the owner, none otherwise", () => {
  assert.equal(B.queueBadge({ queue_notice: { due: true, waiting: 6, over: 1, hours: 4 } }), "NEEDS YOU · 6 waiting · 1 over 4 h");
  assert.equal(B.queueBadge({ queue_notice: { due: true, waiting: 5, over: 0, hours: 4 } }), "NEEDS YOU · 5 waiting");
  assert.equal(B.queueBadge({ queue_notice: { due: false, waiting: 2, over: 0, hours: 4 } }), null);
  assert.equal(B.queueBadge({}), null);
});
