// v16.1 (K1): the waiting graph, spaced. Each row is as tall as its edges need, so no two labels come closer than
// 18 px; labels never overlap a node or another label; letters older than monitor.waiting_stale_days are hidden behind
// a toggle; every ower takes its kind from the roster by mailbox as well as by name, so the millwright's mailbox,
// issues, reads as the millwright, an agent, drawn once. Pure logic (static/logic.js); no DOM.
const test = require("node:test");
const assert = require("node:assert/strict");
const L = require("../static/logic.js");

const NOW = Date.parse("2026-11-07T12:00:00Z");
const ago = (days, hours) => new Date(NOW - ((days || 0) * 86400 + (hours || 0) * 3600) * 1000).toISOString();
const FACTORY = {
  owner: { mailbox: "amelia", name: "Amelia" },
  roster: [{ name: "vault", kind: "core" }, { name: "orchestrator", kind: "core" }, { name: "inspector", kind: "core" },
    { name: "builders", kind: "trade" }],
  outside: [{ name: "millwright", kind: "millwright", mailbox: "issues" }],
  mailboxes: { issues: "millwright" },
  waiting_stale_days: 7,
};

function snap(awaiting) {
  const agents = FACTORY.roster.map((r) => ({ id: r.name, name: r.name, kind: r.kind, state: "idle",
    awaiting: awaiting[r.name] || [] }));
  return { now: new Date(NOW).toISOString(), agents, sources: { letters: { ok: true } }, factory: FACTORY };
}

test.beforeEach(() => L.configure(FACTORY));

test("the millwright's mailbox, issues, reads as the millwright, an agent, drawn once", () => {
  const s = snap({ vault: [{ to: "issues", count: 2, since: ago(1) }], builders: [{ to: "millwright", count: 1, since: ago(0, 3) }] });
  const w = L.waits(s, NOW);
  assert.deepEqual(w.edges.map((e) => [e.from, e.to, e.kind, e.count]),
    [["vault", "millwright", "agent", 2], ["builders", "millwright", "agent", 1]]);
  assert.deepEqual(w.owers, ["amelia", "millwright"], "no design session, and no issues node");
  assert.equal(w.kindOf.millwright, "millwright");
  assert.deepEqual(L.waitsText(w).rows.map((r) => [r.cls, r.l]), [["agent", "vault → millwright"], ["agent", "builders → millwright"]]);
  assert.deepEqual(L.chips(s.agents[0], w, s).map((c) => c.title), ["millwright (agent)"]);
});

test("one waiter's two edges to the millwright, by mailbox and by name, are one edge", () => {
  const s = snap({ vault: [{ to: "issues", count: 2, since: ago(1) }, { to: "millwright", count: 1, since: ago(3) }] });
  const w = L.waits(s, NOW);
  assert.deepEqual(w.edges.map((e) => [e.from, e.to, e.count, Math.round(e.ageSec / 86400)]), [["vault", "millwright", 3, 3]]);
});

function seven() {
  const to = ["amelia", "orchestrator", "inspector", "builders", "millwright", "claude_alpha", "claude_beta"];
  return snap({ vault: to.map((t, i) => ({ to: t, count: i + 1, since: ago(0, i + 1) })),
    orchestrator: [{ to: "vault", count: 1, since: ago(0, 2) }], inspector: [{ to: "amelia", count: 1, since: ago(0, 1) }] });
}

test("a waiter with seven edges: its row is seven times 20 px, and no two labels come closer than 18 px", () => {
  const g = L.ledger(L.waits(seven(), NOW));
  const vault = g.nodes.find((n) => n.side === "left" && n.id === "vault");
  const orch = g.nodes.find((n) => n.side === "left" && n.id === "orchestrator");
  assert.equal(orch.top, L.LEDGER.top + 7 * 20, "the next waiter's row starts below vault's 140 px row");
  assert.equal(vault.top, L.LEDGER.top + (7 * 20 - L.LEDGER.row) / 2, "vault's node in its row's middle");
  const ys = g.edges.map((e) => e.y1).sort((a, b) => a - b);
  for (let i = 1; i < ys.length; i++) assert.ok(ys[i] - ys[i - 1] >= 18, "labels " + ys[i - 1] + " and " + ys[i]);
});

test("labels never overlap a node or another label, at any width the page allows", () => {
  const g = L.ledger(L.waits(seven(), NOW));
  for (const width of [821, 1000, 1400, 2400]) {
    const b = L.ledgerBoxes(g, width);
    const hit = (p, q) => p.left < q.right && q.left < p.right && p.top < q.bottom && q.top < p.bottom;
    for (let i = 0; i < b.labels.length; i++) {
      for (let j = i + 1; j < b.labels.length; j++) assert.ok(!hit(b.labels[i], b.labels[j]), width + ": labels " + i + ", " + j);
      for (const n of b.nodes) assert.ok(!hit(b.labels[i], n), width + ": label " + i + " and node " + n.id);
    }
  }
});

test("an ower's row grows the same way for its incoming edges", () => {
  const s = snap({ vault: [{ to: "builders", count: 1, since: ago(0, 1) }], orchestrator: [{ to: "builders", count: 1, since: ago(0, 1) }],
    inspector: [{ to: "builders", count: 1, since: ago(0, 1) }] });
  const g = L.ledger(L.waits(s, NOW));
  const ys = g.edges.map((e) => e.y2).sort((a, b) => a - b);
  const node = g.nodes.find((n) => n.side === "right" && n.id === "builders");
  assert.ok(ys[0] >= node.top - 10 && ys[2] <= node.top + node.h + 10, "the arrows meet their node");
  assert.ok(g.height >= 30 + 3 * 20, "the graph's height follows");
});

test("letters older than waiting_stale_days are hidden, and the header says how many", () => {
  const s = snap({ vault: [{ to: "amelia", count: 3, since: ago(9) }, { to: "orchestrator", count: 2, since: ago(1) }],
    builders: [{ to: "claude_alpha", count: 49, since: ago(20) }] });
  const w = L.waits(s, NOW, { hideStale: true });
  assert.deepEqual(w.edges.map((e) => e.to), ["orchestrator"]);
  assert.deepEqual(w.hidden, { edges: 2, letters: 52, days: 7 });
  const t = L.waitsText(w);
  assert.equal(t.hidden, " · 52 older than 7 days hidden");
  assert.deepEqual(t.rows.map((r) => r.l), ["vault → orchestrator"], "the phone list follows the hiding");
  const all = L.waits(s, NOW, { hideStale: false });
  assert.equal(all.edges.length, 3);
  assert.equal(L.waitsText(all).hidden, "");
});

test("when everything is hidden the panel says so in one line", () => {
  const s = snap({ builders: [{ to: "claude_alpha", count: 74, since: ago(27) }] });
  const t = L.waitsText(L.waits(s, NOW, { hideStale: true }));
  assert.equal(t.allHidden, "All 74 owed letters are older than 7 days: show all to see them.");
  assert.equal(L.waitsText(L.waits(s, NOW, { hideStale: false })).allHidden, "");
});

test("the default is 7 days when the factory does not say", () => {
  L.configure({ owner: { mailbox: "amelia" }, roster: FACTORY.roster });
  L.configure(Object.assign({}, FACTORY, { waiting_stale_days: undefined }));
  const s = snap({ vault: [{ to: "amelia", count: 1, since: ago(8) }] });
  assert.equal(L.waits(s, NOW, { hideStale: true }).hidden.days, 7);
});
