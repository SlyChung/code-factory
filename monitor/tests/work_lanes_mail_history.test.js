// v19.5 (K7): small additions to Lanes, Mail and History, nothing moved. Lanes and History read the one work document
// (GET /api/work, samples/fleet-monitor-work/sample-work.json); Mail reads each letter's kind from the snapshot.
const test = require("node:test");
const assert = require("node:assert/strict");
const S = require("./_samples.js");
const W = require("../static/work-logic.js");
const L = require("../static/logic.js");

const doc = () => S.load("fleet-monitor-work", "sample-work.json");

test("a lane names the order its agent has picked and that order's status", () => {
  assert.deepEqual(W.laneOrder(doc(), "builders"), { order: "p1-t1501-wo4-store-the-piece", status: "picked", text: "p1-t1501-wo4-store-the-piece · picked",
    chips: ["p1-t1501-wo4-store-the-piece · picked"] });
  assert.deepEqual(W.laneOrder(doc(), "inspector").text, "wo14-merge · picked");
});

test("a lane with no order picked shows none", () => {
  assert.equal(W.laneOrder(doc(), "gauges"), null, "held and stuck orders are not picked");
  assert.equal(W.laneOrder(doc(), "keeper"), null);
  assert.equal(W.laneOrder(doc(), "nobody"), null);
  assert.equal(W.laneOrder(null, "builders"), null, "without a board record the lane is as before");
});

test("a subagent's lane names the subagent's parent and the subagent's own model, from its order", () => {
  const sub = { kind: "subagent", name: "scout", parent: "builders", model: "Sonnet" };
  assert.equal(W.subagentLabel(sub, doc()), "subagent of builders · Haiku");
  assert.equal(W.subagentLabel({ kind: "subagent", name: "review", parent: "builders", model: "Sonnet" }, doc()),
    "subagent of builders · Sonnet");
  assert.equal(W.subagentLabel(sub, null), "subagent of builders · Sonnet", "without a record: the model the lane reports");
  assert.equal(W.subagentLabel({ kind: "subagent", name: "triage", parent: "builders", model: null }, null),
    "subagent of builders · model not reported");
  assert.equal(W.subagentLabel({ kind: "room", name: "builders", model: "Sonnet" }, doc()), null);
});

const MAIL = [
  { id: "a", from: "builders", subject: "s1", received_at: "2026-11-20T10:00:00Z", handled: false, kind: "decision" },
  { id: "b", from: "gauges", subject: "s2", received_at: "2026-11-20T09:00:00Z", handled: false, kind: "hands" },
  { id: "c", from: "ops", subject: "s3", received_at: "2026-11-20T08:00:00Z", handled: true, kind: "decision" },
  { id: "d", from: "keeper", subject: "s4", received_at: "2026-11-20T07:00:00Z", handled: false }];
const NOW = Date.parse("2026-11-20T12:00:00Z");

test("Mail: each letter's kind, and a filter by kind", () => {
  const v = L.mailView(MAIL, "all", NOW);
  assert.deepEqual(v.items.map((i) => i.kindText), ["decision", "hands", "decision", "kind not recorded"]);
  assert.deepEqual(L.mailView(MAIL, "all", NOW, "decision").items.map((i) => i.msg.id), ["a", "c"]);
  assert.deepEqual(L.mailView(MAIL, "unhandled", NOW, "decision").items.map((i) => i.msg.id), ["a"]);
  assert.deepEqual(L.mailView(MAIL, "all", NOW, "any").items.map((i) => i.msg.id), ["a", "b", "c", "d"]);
  assert.deepEqual(L.mailView(MAIL, "unhandled", NOW).kinds, [["any", 3], ["hands", 1], ["decision", 1], ["awareness", 0], ["none", 0]]);
  const v2 = L.mailView(MAIL, "unhandled", NOW, "awareness");
  assert.deepEqual([v2.items.length, v2.unhandledCount], [0, 3], "the counts above are the letters', whatever the kind");
});

test("History: the kit upgrade mark, and the orders confirmed in the range", () => {
  const from = Date.parse("2026-11-10T00:00:00Z"), to = Date.parse("2026-11-20T00:00:00Z");
  const h = W.historyMarks(doc(), from, to);
  assert.deepEqual(h.upgrades, [{ text: "kit v2.0.0", day: "2026-11-15", x: 0.5 }]);
  assert.equal(h.confirmed, "1 order confirmed in this range");
  const later = W.historyMarks(doc(), Date.parse("2026-11-19T00:00:00Z"), to);
  assert.deepEqual([later.upgrades, later.confirmed], [[], "No order confirmed in this range."]);
  assert.equal(W.historyMarks(null, from, to), null, "without a board record History is as before");
});
