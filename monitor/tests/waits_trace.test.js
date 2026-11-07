// v16.1 (K3): trace one agent's lines in the waiting graph. Pointing at a node keeps its edges, their labels and the
// nodes at their other ends at full strength (the rest dims); a click pins it; pointing at an edge keeps that edge and
// its two ends. The header reads the node's totals; its own hidden letters are said; the phone list filters to the
// edges that touch a tapped name. Pure logic (static/logic.js); no DOM.
const test = require("node:test");
const assert = require("node:assert/strict");
const L = require("../static/logic.js");

const NOW = Date.parse("2026-11-07T12:00:00Z");
const ago = (days, hours) => new Date(NOW - ((days || 0) * 86400 + (hours || 0) * 3600) * 1000).toISOString();
const FACTORY = {
  owner: { mailbox: "amelia", name: "Amelia" },
  roster: [{ name: "vault", kind: "core" }, { name: "orchestrator", kind: "core" }, { name: "inspector", kind: "core" },
    { name: "builders", kind: "trade" }],
  outside: [], mailboxes: {}, waiting_stale_days: 7,
};
function snap(awaiting) {
  const agents = FACTORY.roster.map((r) => ({ id: r.name, name: r.name, kind: r.kind, state: "idle", awaiting: awaiting[r.name] || [] }));
  return { now: new Date(NOW).toISOString(), agents, sources: { letters: { ok: true } }, factory: FACTORY };
}
// orchestrator waits on vault, amelia and claude_alpha; vault waits on orchestrator; inspector waits on amelia;
// builders waits on claude_alpha (9 days: hidden by default)
const S = () => snap({
  vault: [{ to: "orchestrator", count: 2, since: ago(0, 3) }],
  orchestrator: [{ to: "vault", count: 1, since: ago(0, 5) }, { to: "amelia", count: 20, since: ago(5, 10), oldest_id: "m-1" },
    { to: "claude_alpha", count: 5, since: ago(2) }],
  inspector: [{ to: "amelia", count: 1, since: ago(0, 1) }],
  builders: [{ to: "claude_alpha", count: 3, since: ago(9) }],
});
const keys = (t) => [Object.keys(t.nodes).sort(), Object.keys(t.edges).sort()];

test.beforeEach(() => L.configure(FACTORY));

test("a waiter: its edges and the nodes at their other ends", () => {
  const w = L.waits(S(), NOW);
  assert.deepEqual(keys(L.traced(w, { node: "inspector" })), [["amelia", "inspector"], ["inspector>amelia"]]);
});

test("an ower: every edge into it, and every waiter", () => {
  const w = L.waits(S(), NOW);
  assert.deepEqual(keys(L.traced(w, { node: "claude_alpha" })),
    [["builders", "claude_alpha", "orchestrator"], ["builders>claude_alpha", "orchestrator>claude_alpha"]]);
});

test("an agent that both waits and owes: both sides", () => {
  const w = L.waits(S(), NOW);
  assert.deepEqual(keys(L.traced(w, { node: "orchestrator" })),
    [["amelia", "claude_alpha", "orchestrator", "vault"],
      ["orchestrator>amelia", "orchestrator>claude_alpha", "orchestrator>vault", "vault>orchestrator"]]);
});

test("an edge: itself and its two ends", () => {
  const w = L.waits(S(), NOW);
  assert.deepEqual(keys(L.traced(w, { edge: "orchestrator>amelia" })), [["amelia", "orchestrator"], ["orchestrator>amelia"]]);
  assert.equal(L.traced(w, null), null, "nothing pointed at, nothing traced");
});

test("the highlight state: hover, pin, a second click, Escape, empty space, another node, keyboard", () => {
  let s = L.traceInitial();
  const go = (a) => { s = L.traceReduce(s, a); return L.traceActive(s); };
  assert.deepEqual(go({ type: "enter", node: "vault" }), { node: "vault" });
  assert.equal(go({ type: "leave" }), null);
  assert.deepEqual(go({ type: "click", node: "orchestrator" }), { node: "orchestrator" }, "a click pins");
  assert.deepEqual(go({ type: "enter", edge: "vault>orchestrator" }), { node: "orchestrator" }, "pinned: pointing elsewhere keeps it");
  assert.deepEqual(go({ type: "leave" }), { node: "orchestrator" });
  assert.deepEqual(go({ type: "click", node: "inspector" }), { node: "inspector" }, "another node moves the pin");
  assert.equal(go({ type: "click", node: "inspector" }), null, "the same node again clears it");
  go({ type: "click", node: "vault" });
  assert.equal(go({ type: "escape" }), null);
  go({ type: "click", node: "vault" });
  assert.equal(go({ type: "empty" }), null, "a click on empty space clears it");
  assert.deepEqual(go({ type: "enter", edge: "inspector>amelia" }), { edge: "inspector>amelia" });
  go({ type: "leave" });
  assert.deepEqual(go({ type: "focus", node: "builders" }), { node: "builders" }, "focus highlights as pointing does");
  assert.deepEqual(go({ type: "key", key: "Enter", node: "builders" }), { node: "builders" });
  assert.deepEqual(go({ type: "blur" }), { node: "builders" }, "Enter pinned it");
  assert.equal(go({ type: "key", key: "Escape" }), null);
});

test("the header reads the node's totals while it is highlighted", () => {
  const all = L.waits(S(), NOW);
  assert.equal(L.traceText(all, all, { node: "orchestrator" }), "orchestrator · waiting on 3 · owed by 1 · 28 letters · oldest 5d 10h");
  assert.equal(L.traceText(all, all, { node: "claude_alpha" }), "claude_alpha · owed by 2 · 8 letters · oldest 9d 0h");
  assert.equal(L.traceText(all, all, { edge: "orchestrator>amelia" }), "orchestrator → amelia · 20 letters · 5d 10h");
});

test("a stale toggle hides an edge of the pinned node: it stays hidden, and the node's line says so", () => {
  const all = L.waits(S(), NOW), shown = L.waits(S(), NOW, { hideStale: true });
  assert.deepEqual(keys(L.traced(shown, { node: "claude_alpha" })), [["claude_alpha", "orchestrator"], ["orchestrator>claude_alpha"]]);
  assert.equal(L.traceText(all, shown, { node: "claude_alpha" }), "claude_alpha · owed by 1 · 5 letters · oldest 2d 0h · 3 older hidden");
  assert.equal(L.traceText(all, shown, { node: "inspector" }), "inspector · waiting on 1 · 1 letter · oldest 1h 00m");
});

test("the phone list: a tapped name keeps the rows that touch it", () => {
  const t = L.waitsText(L.waits(S(), NOW));
  assert.deepEqual(t.rows.filter((r) => r.cls !== "loop").map((r) => r.names),
    [["orchestrator", "amelia"], ["orchestrator", "claude_alpha"], ["inspector", "amelia"], ["builders", "claude_alpha"]]);
  const loops = t.rows.filter((r) => r.cls === "loop");
  assert.deepEqual(loops.map((r) => r.names), [["vault", "orchestrator"]], "a loop row names its members");
  assert.deepEqual(L.rowsTouching(t.rows, "amelia").map((r) => r.l), ["orchestrator → amelia", "inspector → amelia"]);
  assert.deepEqual(L.rowsTouching(t.rows, "vault").map((r) => r.l), ["vault ⇄ orchestrator"]);
  assert.equal(L.rowsTouching(t.rows, null).length, t.rows.length, "no name: everyone");
});
