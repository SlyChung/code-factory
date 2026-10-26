const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const L = require("../static/logic.js");
const S = require("./_samples.js");   // the toy factory and the design samples translated into it

const snap = S.load("fleet-monitor-handoff", "sample-snapshot.json");
L.configure(S.factory());
const NOW = Date.parse(snap.now);
const byId = (s, id) => s.agents.find((a) => a.id === id);
const ag = (over) => Object.assign({ id: "x", name: "x", kind: "core", parent: null, model: "Opus", state: "working",
  tool: "Bash", context_pct: 40, task: { title: "t", done: 1, total: 5 }, last_update: snap.now, state_since: snap.now }, over);

test("applyEvent agent: upsert by id keeps position, appends new, never mutates the input", () => {
  const before = JSON.stringify(snap);
  const upd = Object.assign({}, byId(snap, "vault"), { tool: "Bash" });
  const s2 = L.applyEvent(snap, "agent", upd);
  assert.equal(JSON.stringify(snap), before);
  assert.equal(s2.agents.length, 12);
  assert.equal(s2.agents[0].tool, "Bash");
  const s3 = L.applyEvent(s2, "agent", ag({ id: "pipeworks/new", kind: "subagent", parent: "pipeworks" }));
  assert.equal(s3.agents.length, 13);
  assert.equal(s3.agents[12].id, "pipeworks/new");
  assert.equal(L.applyEvent(snap, "agent", { name: "no id" }), snap);
});

test("applyEvent agent_removed: drops the agent; unknown id is a no-op (identity)", () => {
  const s2 = L.applyEvent(snap, "agent_removed", { id: "pipeworks/gmail_ingest" });
  assert.equal(s2.agents.length, 11);
  assert.equal(byId(s2, "pipeworks/gmail_ingest"), undefined);
  assert.equal(L.applyEvent(snap, "agent_removed", { id: "nope" }), snap);
});

test("applyEvent tool_call: sets tool, appends one tick, idempotent, trims ticks older than 15 min, keeps last_update", () => {
  const t = "2026-10-09T09:02:00-04:00";
  const s2 = L.applyEvent(snap, "tool_call", { id: "vault", t, tool: "Grep" });
  const v = byId(s2, "vault");
  assert.equal(v.tool, "Grep");
  assert.equal(v.history.tool_calls[v.history.tool_calls.length - 1], t);
  assert.equal(v.last_update, byId(snap, "vault").last_update);
  assert.equal(byId(snap, "vault").tool, "Edit");
  const s3 = L.applyEvent(s2, "tool_call", { id: "vault", t, tool: "Grep" });
  assert.equal(byId(s3, "vault").history.tool_calls.length, v.history.tool_calls.length);
  const s4 = L.applyEvent(snap, "tool_call", { id: "vault", t: "2026-10-09T10:00:00-04:00", tool: "Read" });
  assert.deepEqual(byId(s4, "vault").history.tool_calls, ["2026-10-09T10:00:00-04:00"]);
  assert.equal(L.applyEvent(snap, "tool_call", { id: "nope", t, tool: "x" }), snap);
});

test("applyEvent usage replaces; mail upserts (new first, existing replaced in place)", () => {
  const u = Object.assign({}, snap.usage, { used_pct: 20 });
  assert.equal(L.applyEvent(snap, "usage", u).usage.used_pct, 20);
  const m = Object.assign({}, snap.mail[0], { id: "msg-9999" });
  const s2 = L.applyEvent(snap, "mail", m);
  assert.equal(s2.mail.length, snap.mail.length + 1);
  assert.equal(s2.mail[0].id, "msg-9999");
  const s3 = L.applyEvent(s2, "mail", Object.assign({}, m, { handled: true }));
  assert.equal(s3.mail.length, s2.mail.length);
  assert.equal(s3.mail[0].handled, true);
});

test("applyEvent: unknown event, null and array data return the same snapshot", () => {
  assert.equal(L.applyEvent(snap, "ping", {}), snap);
  assert.equal(L.applyEvent(snap, "agent", null), snap);
  assert.equal(L.applyEvent(snap, "usage", []), snap);
});

test("diffAgent: tool, task.done, context crossing 70 each flash their own cell", () => {
  assert.deepEqual(L.diffAgent(ag(), ag({ tool: "Edit" }), NOW), { cells: ["tool"], row: null });
  assert.deepEqual(L.diffAgent(ag(), ag({ task: { title: "t", done: 2, total: 5 } }), NOW), { cells: ["task"], row: null });
  assert.deepEqual(L.diffAgent(ag({ context_pct: 69 }), ag({ context_pct: 70 }), NOW), { cells: ["context"], row: null });
  assert.deepEqual(L.diffAgent(ag({ context_pct: 40 }), ag({ context_pct: 90 }), NOW).cells, ["context"]);
  assert.deepEqual(L.diffAgent(ag({ context_pct: 80 }), ag({ context_pct: 85 }), NOW).cells, []);
  assert.deepEqual(L.diffAgent(ag({ context_pct: 80 }), ag({ context_pct: 20 }), NOW).cells, []);
  const all = L.diffAgent(ag({ context_pct: 60 }), ag({ tool: "Edit", context_pct: 75, task: { title: "t", done: 3, total: 5 } }), NOW);
  assert.deepEqual(all.cells, ["tool", "task", "context"]);
});

test("diffAgent: state changes flash the row in the new colour; idle and offline do not", () => {
  assert.equal(L.diffAgent(ag(), ag({ state: "waiting" }), NOW).row, "waiting");
  assert.equal(L.diffAgent(ag({ state: "waiting" }), ag(), NOW).row, "working");
  const stale = ag({ last_update: new Date(NOW - 90000).toISOString() });
  assert.equal(L.diffAgent(ag(), stale, NOW).row, "stale");
  assert.equal(L.diffAgent(ag(), ag({ state: "idle" }), NOW).row, null);
  assert.equal(L.diffAgent(ag(), ag({ state: "offline" }), NOW).row, null);
});

test("diffAgent: identical agents and age-only changes do not flash; a new agent is silent", () => {
  const quiet = { cells: [], row: null };
  assert.deepEqual(L.diffAgent(ag(), ag(), NOW), quiet);
  const later = new Date(NOW + 5000).toISOString();
  assert.deepEqual(L.diffAgent(ag(), ag({ last_update: later }), NOW + 5000), quiet);
  assert.deepEqual(L.diffAgent(ag(), ag({ state_since: later, name: "other", model: "Haiku", task: { title: "new title", done: 1, total: 5 } }), NOW), quiet);
  assert.deepEqual(L.diffAgent(null, ag(), NOW), quiet);
  assert.deepEqual(L.diffAgent(ag(), ag({ tool: null }), NOW).cells, ["tool"]);
});

test("connectionState: live under 5 s, reconnecting from 5 s, offline (dim) from 30 s", () => {
  for (const [ms, st] of [[null, "live"], [0, "live"], [4999, "live"], [5000, "reconnecting"], [29999, "reconnecting"], [30000, "offline"], [600000, "offline"]]) {
    assert.equal(L.connectionState(ms).state, st, String(ms));
  }
  assert.equal(L.connectionState(29999).dim, false);
  assert.equal(L.connectionState(30000).dim, true);
});

test("removalPhase: linger 8 s, collapse 300 ms, then gone", () => {
  for (const [ms, ph] of [[0, "linger"], [7999, "linger"], [8000, "collapse"], [8299, "collapse"], [8300, "gone"], [99999, "gone"]]) {
    assert.equal(L.removalPhase(ms), ph, String(ms));
  }
});

test("sections: spawn order wins over state_since, so a state change does not reorder subagents", () => {
  const agents = snap.agents.map((a) => (a.id === "pipeworks/gmail_ingest" ? Object.assign({}, a, { state_since: snap.now }) : a));
  const ids = (s) => s.find((x) => x.key === "trades").items.map((i) => i.agent.id);
  assert.deepEqual(ids(L.sections(agents)).slice(0, 3), ["pipeworks", "pipeworks/attachment_store", "pipeworks/gmail_ingest"]);
  const spawn = { "pipeworks/gmail_ingest": 1, "pipeworks/attachment_store": 2 };
  assert.deepEqual(ids(L.sections(agents, { spawn })).slice(0, 3), ["pipeworks", "pipeworks/gmail_ingest", "pipeworks/attachment_store"]);
});

test("formatTimeAt: HH:MM:SS at a fixed offset", () => {
  assert.equal(L.formatTimeAt(NOW, -240), "09:01:42");
});
