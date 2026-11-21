// v17.10 (K6): the run-request panel marks a held request and what it is after, and counts held apart from waiting.
const test = require("node:test");
const assert = require("node:assert/strict");
const S = require("./_samples.js");
const B = require("../static/board-logic.js");

const sample = () => S.load("fleet-monitor-board", "sample-board.json");
const held = (q) => Object.assign({}, q, { id: "2026-10-29-pipeworks-clock-t5-restart", number: 58, from: "pipeworks",
  after: ["R-57"], held: [{ after: "R-57", why: "which is waiting" }] });

test("a held request's row: HELD, what it is after and why", () => {
  const r = B.requestRow(held(sample().queue[0]), "2026-10-30");
  assert.equal(r.after, "after R-57");
  assert.equal(r.held, "held: R-57, which is waiting");
});

test("a request after one that ran is free: it says what it is after, and is not held", () => {
  const r = B.requestRow(Object.assign(held(sample().queue[0]), { held: [] }), "2026-10-30");
  assert.equal(r.after, "after R-57");
  assert.equal(r.held, null);
});

test("a request without after: reads exactly as before", () => {
  const r = B.requestRow(sample().queue[0], "2026-10-30");
  assert.ok(!("after" in r) && !("held" in r));
});

test("the panel's head counts held apart from waiting, and reads as before when nothing is held", () => {
  const d = sample();
  assert.equal(B.queueHead(d), "RUN REQUESTS WAITING · 1");
  d.queue.push(held(d.queue[0]));
  d.queue_counts = { waiting: 1, held: 1 };
  assert.equal(B.queueHead(d), "RUN REQUESTS WAITING · 1 · HELD · 1");
});
