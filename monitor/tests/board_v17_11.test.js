// v17.11 (K7): the Board's run requests in one line each (static/board-logic.js).
const test = require("node:test");
const assert = require("node:assert/strict");
const S = require("./_samples.js");
const B = require("../static/board-logic.js");

const NOW = "2026-10-30T12:00:00-04:00", NOW_S = Date.parse(NOW) / 1000;
const base = () => S.load("fleet-monitor-board", "sample-board.json").queue[0];
const req = (n, extra) => Object.assign({}, base(), { id: "2026-10-29-parcels-t5-step-" + n, number: n, name: "run" + n, root: false,
  user: "amelia", batch: "fix", after: undefined, held: undefined, t: NOW_S - n * 3600 }, extra || {});

test("the panel is one summary line until opened", () => {
  const d = { now: NOW, queue: [req(1), req(2, { root: true, user: "root" }), req(3), req(4, { root: true, user: "root" })] };
  assert.equal(B.queueSummary(d), "Run requests waiting · 4 (2 root) · oldest 4 h");
  d.queue.push(req(60));
  assert.equal(B.queueSummary(d), "Run requests waiting · 5 (2 root) · oldest 2 d");
  d.queue[1] = Object.assign(d.queue[1], { held: [{ after: "run1", why: "which is waiting" }] });
  assert.match(B.queueSummary(d), /· 1 held$/);
});

test("a row's parts, and the purpose cut at 60", () => {
  const long = "run the ledger's load test, which needs root, then compare it with last week's figures";
  const r = B.requestLine(req(1, { purpose: long, root: true, user: "root" }), NOW);
  assert.deepEqual([r.number, r.task, r.from, r.who, r.age], ["run1", "p1-t5-builders", "parcels", "ROOT", "1 h"]);
  assert.equal(r.purpose.length, 60);
  assert.ok(r.purpose.endsWith("…"));
  assert.equal(r.purpose, long.slice(0, 59) + "…");
  assert.equal(B.requestLine(req(2), NOW).who, "as amelia");
  assert.equal(B.cut("short", 60), "short");
  assert.equal(B.CUT, 60);
});

test("five requests in one batch are one row, in run order; a fix request stands alone", () => {
  const q = [1, 2, 3, 4, 5].map((n) => req(n, { batch: "p1-clock2-close" })).concat([req(6), req(7)]);
  q[0].after = ["run3"];             // run1 runs after run3
  const g = B.queueGroups(q);
  assert.deepEqual(g.map((x) => [x.kind, x.members.length]), [["batch", 5], ["single", 1], ["single", 1]]);
  assert.equal(g[0].title, "BATCH p1-clock2-close · 5");
  const order = g[0].members.map((m) => m.number);
  assert.ok(order.indexOf(3) < order.indexOf(1), "dependency order: " + order);
});

test("requests joined by after: across batches are one sequence row, and a held one is marked with what it is after", () => {
  const q = [req(1), req(2, { batch: "p1-clock3-open", after: ["run1"], held: [{ after: "run1", why: "which is waiting" }] }), req(3)];
  const g = B.queueGroups(q);
  assert.deepEqual(g.map((x) => [x.kind, x.members.length]), [["sequence", 2], ["single", 1]]);
  assert.equal(g[0].title, "SEQUENCE run1 → run2");
  const held = B.requestLine(q[1], NOW);
  assert.equal(held.held, "held: run1, which is waiting");
});

test("40 handled requests with 3 failures: those 3 of the last day on top, the rest a count; the foot lists them all", () => {
  const handled = Array.from({ length: 40 }, (_, i) => ({ id: "h" + i, task: "p1-t2-builders", from: "pipeworks", date: "2026-10-29",
    verdict: "ran, exit 0", t: NOW_S - i * 3600 }));
  handled[2].verdict = "ran, exit 1";
  handled[5].verdict = "denied: not now";
  handled[9].verdict = "refused: its check failed";
  handled[30].verdict = "ran, exit 2";          // a failure older than a day: in the count, not on top
  const top = B.handledTop(handled, NOW);
  assert.deepEqual(top.shown.map((h) => h.id), ["h2", "h5", "h9"]);
  assert.equal(top.more, "37 more handled this week");
  assert.equal(B.handledTop([], NOW).more, null);
});

test("a task's own run-request box keeps its purpose, cut the same way", () => {
  const long = "x".repeat(80);
  const box = B.holdBox({ kind: "you", source: "run", text: long, since: "2026-10-29" }, "2026-10-30");
  assert.equal(box.text, "x".repeat(59) + "…");
});
