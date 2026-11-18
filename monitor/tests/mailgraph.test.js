// v17.5 (K3): "Mail between agents". static/mailgraph-logic.js: the nodes and links from the snapshot, the layout as a
// pure function of its inputs and a step count (settle, then drift), the dot and the red rule, the strip, the list and
// the graph | list switch. The trace reducer stays logic.js's, unchanged.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const G = require("../static/mailgraph-logic.js");
const L = require("../static/logic.js");

const NOW = Date.parse("2026-11-18T12:00:00Z");
const iso = (minAgo) => new Date(NOW - minAgo * 60000).toISOString();
const ROSTER = ["vault", "orchestrator", "inspector", "pipeworks", "parcels", "dragline", "sandpit", "trove", "graph",
  "reels", "sluice", "kiln"];

function factory(extra) {
  return Object.assign({ owner: { mailbox: "amelia", name: "Amelia" }, roster: ROSTER.map((n, i) => ({ name: n, kind: i < 3 ? "core" : "trade" })),
    outside: [{ name: "millwright", kind: "millwright", mailbox: "issues" }], waiting_stale_days: 7, mail_old_hours: 24 }, extra || {});
}
function edge(from, to, letters) {
  const unread = letters.filter((l) => l.unread).length;
  return { from, to, count: letters.length, unread, read: letters.length - unread, owed: letters.length,
    oldest: letters[0].t, oldest_unread: (letters.find((l) => l.unread) || {}).t || null, letters };
}
const L1 = (min, unread) => ({ t: iso(min), unread: !!unread, owed: true });

// the first factory's shape: 13 nodes (12 and the millwright, the owner apart), 5 links
function firstFactory() {
  return { factory: factory(), mail_edges: [
    edge("orchestrator", "pipeworks", [L1(37), L1(30), L1(20, true), L1(10), L1(9), L1(8), L1(7), L1(6), L1(2, true)]),
    edge("orchestrator", "sandpit", [L1(2, true)]),
    edge("vault", "amelia", [L1(60 * 30)]),
    edge("parcels", "vault", [L1(90, true)]),
    edge("vault", "parcels", [L1(45)]),
  ] };
}

test("every agent a node, the owner and the millwright too; a link per open pair", () => {
  const g = G.graph(firstFactory(), NOW);
  assert.deepEqual(g.nodes.map((n) => n.id), ["amelia"].concat(ROSTER, ["millwright"]));
  assert.equal(g.links.length, 5);
  const dim = g.nodes.filter((n) => n.dim).map((n) => n.id);
  assert.ok(dim.includes("kiln") && !dim.includes("orchestrator"), "a node with no link is dim");
  assert.equal(g.nodes[0].accent, true, "the owner's node takes the accent while anything waits on them");
});

test("a design session is drawn only while it has a link", () => {
  const snap = firstFactory();
  assert.ok(!G.graph(snap, NOW).nodes.some((n) => n.kind === "session"));
  snap.mail_edges.push(edge("claude_alpha", "orchestrator", [L1(5)]));
  const s = G.graph(snap, NOW).nodes.find((n) => n.id === "claude_alpha");
  assert.equal(s.kind, "session");
});

test("link width grows with the count, to a cap", () => {
  assert.equal(G.linkWidth(1), 1.5);
  assert.equal(G.linkWidth(3), 3.5);
  assert.equal(G.linkWidth(500), G.WIDTH.cap);
});

test("red when the oldest letter is older than mail_old_hours; a loop keeps its red", () => {
  const g = G.graph(firstFactory(), NOW);
  const by = Object.fromEntries(g.links.map((l) => [l.key, l]));
  assert.equal(by["vault>amelia"].red, true, "30 h > 24 h");
  assert.equal(by["orchestrator>pipeworks"].red, false);
  assert.equal(by["parcels>vault"].loop, true, "parcels and vault wait on each other");
  assert.equal(by["vault>parcels"].red, true);
  const g2 = G.graph(Object.assign(firstFactory(), { factory: factory({ mail_old_hours: 48 }) }), NOW);
  assert.equal(g2.links.find((l) => l.key === "vault>amelia").red, false, "the setting moves the line");
});

test("mail both ways is two links, bowed apart", () => {
  const g = G.graph(firstFactory(), NOW);
  const a = g.links.find((l) => l.key === "parcels>vault"), b = g.links.find((l) => l.key === "vault>parcels");
  assert.equal(a.bow, 1); assert.equal(b.bow, 1);
  const p = G.linkPath({ x: 0, y: 0 }, { x: 300, y: 0 }, 1), q = G.linkPath({ x: 300, y: 0 }, { x: 0, y: 0 }, 1);
  assert.ok(p.cy * q.cy < 0, "on opposite sides");
  assert.equal(g.links.find((l) => l.key === "orchestrator>sandpit").bow, 0);
});

test("the dot travels while a link holds an unread letter, never under reduced motion", () => {
  const g = G.graph(firstFactory(), NOW);
  const by = Object.fromEntries(g.links.map((l) => [l.key, l]));
  assert.equal(G.dot(by["orchestrator>sandpit"], false), true);
  assert.equal(G.dot(by["vault>parcels"], false), false, "all read: still");
  assert.equal(G.dot(by["orchestrator>sandpit"], true), false, "reduced motion: no dot");
});

test("letters older than waiting_stale_days are hidden until show all", () => {
  const snap = firstFactory();
  snap.mail_edges.push(edge("trove", "graph", [L1(60 * 24 * 9)]));
  snap.mail_edges[0].letters.unshift(L1(60 * 24 * 8, true)); snap.mail_edges[0].count += 1; snap.mail_edges[0].unread += 1;
  const g = G.graph(snap, NOW);
  assert.equal(g.links.find((l) => l.key === "trove>graph"), undefined);
  assert.deepEqual([g.hidden.links, g.hidden.letters], [1, 2]);
  assert.equal(g.links.find((l) => l.key === "orchestrator>pipeworks").count, 9);
  assert.equal(G.graph(snap, NOW, { all: true }).links.find((l) => l.key === "orchestrator>pipeworks").count, 10);
});

function laidOut(snap, w, h, pinned) {
  const g = G.graph(snap, NOW), s = G.start(g, w, h, pinned);
  const steps = G.settle(s, 800);
  return { g, s, steps };
}
function bigFactory(n) {
  const roster = Array.from({ length: n - 1 }, (_, i) => ({ name: i < 3 ? ["vault", "orchestrator", "inspector"][i] : "t" + i, kind: i < 3 ? "core" : "trade" }));
  const edges = [];
  for (let i = 3; i < n - 1; i += 3) edges.push(edge("orchestrator", "t" + i, [L1(i)]));
  return { factory: factory({ roster, outside: [] }), mail_edges: edges };
}

test("the same roster and links give the same places", () => {
  const a = laidOut(firstFactory(), 1000, 520), b = laidOut(firstFactory(), 1000, 520);
  assert.deepEqual(G.places(a.s), G.places(b.s));
  const init = G.initialPlaces(a.g.nodes, 1000, 520);
  const mid = (id) => Math.hypot(init[id].x - 500, init[id].y - 260);
  assert.ok(mid("vault") < mid("pipeworks") && mid("orchestrator") < mid("kiln"), "the core three start near the middle");
});

for (const n of [5, 15, 40]) {
  test(`it settles within a fixed number of steps for ${n} nodes; no overlap, nothing leaves the box`, () => {
    const w = 1000, h = G.height(n), { s, steps } = laidOut(bigFactory(n), w, h);
    assert.ok(s.settled, `settled (${steps} steps)`);
    assert.ok(steps <= 800);
    for (const a of s.nodes) {
      assert.ok(a.x >= a.r - 0.01 && a.x <= w - a.r + 0.01 && a.y >= a.r - 0.01 && a.y <= h - a.r + 0.01, a.id + " inside");
      for (const b of s.nodes) if (a !== b) assert.ok(Math.hypot(a.x - b.x, a.y - b.y) >= a.r + b.r - 0.5, a.id + "/" + b.id);
    }
  });
}

test("a new link wakes it, and it settles again", () => {
  const snap = firstFactory(), { g, s } = laidOut(snap, 1000, 520), sig = G.signature(g);
  assert.equal(G.wakes(sig, G.graph(snap, NOW)), false, "nothing changed: still");
  snap.mail_edges.push(edge("kiln", "orchestrator", [L1(1, true)]));
  const g2 = G.graph(snap, NOW);
  assert.equal(G.wakes(sig, g2), true);
  const s2 = G.start(g2, 1000, 520, null, G.places(s));
  assert.ok(G.settle(s2, 800) <= 800 && s2.settled);
  const kiln = s2.nodes.find((n) => n.id === "kiln"), orch = s2.nodes.find((n) => n.id === "orchestrator");
  const before = G.places(s);
  assert.ok(Math.hypot(kiln.x - orch.x, kiln.y - orch.y) < Math.hypot(before.kiln.x - before.orchestrator.x,
    before.kiln.y - before.orchestrator.y), "its link pulled kiln in");
});

test("a dragged node keeps its place", () => {
  const { s } = laidOut(firstFactory(), 1000, 520, { kiln: { x: 120, y: 100 } });
  const k = s.nodes.find((n) => n.id === "kiln");
  assert.deepEqual([k.x, k.y], [120, 100]);
  const store = mem();
  const kept = G.savePlace(store, {}, "kiln", { x: 120.4, y: 99.6 });
  assert.deepEqual(G.loadPlaces(store), kept);
  assert.deepEqual(G.loadPlaces(store).kiln, { x: 120, y: 100 });
  assert.deepEqual(G.resetPlaces(store), {});
  assert.deepEqual(G.loadPlaces(store), {}, "reset layout forgets them");
  assert.deepEqual(G.loadPlaces(broken()), {}, "a storage that throws is no place");
});

test("after it settles only a drift of a few pixels; none under reduced motion", () => {
  const { s } = laidOut(firstFactory(), 1000, 520);
  for (const t of [0, 3, 11, 60]) {
    const d = G.drift(s, t, false);
    for (const id of Object.keys(d)) assert.ok(Math.abs(d[id].dx) <= G.DRIFT && Math.abs(d[id].dy) <= G.DRIFT);
  }
  assert.ok(Object.values(G.drift(s, 5, false)).some((o) => o.dx !== 0));
  assert.ok(Object.values(G.drift(s, 5, true)).every((o) => o.dx === 0 && o.dy === 0));
});

test("the strip says each link's counts and ages, counts and times only", () => {
  const g = G.graph(firstFactory(), NOW);
  assert.equal(G.stripText(g, { node: "orchestrator" }),
    "orchestrator: 9 to pipelines (2 unread, 7 read, oldest 37 m) · 1 to sandpit (unread 2 m)".replace("pipelines", "pipeworks"));
  const into = G.strip(g, { node: "amelia" });
  assert.deepEqual(into, [{ from: "vault", parts: [{ text: "1 to amelia (read, oldest 1 d)", href: "#/mail" }] }]);
  assert.equal(G.stripText(g, { edge: "parcels>vault" }), "parcels: 1 to vault (unread 1 h)");
  assert.doesNotMatch(G.stripText(g, null), /\.md|clock-t/);
});

test("the list: one row per link, the oldest first", () => {
  const rows = G.listRows(G.graph(firstFactory(), NOW));
  assert.deepEqual(rows.map((r) => r.key), ["vault>amelia", "parcels>vault", "vault>parcels", "orchestrator>pipeworks",
    "orchestrator>sandpit"]);
  assert.deepEqual(rows[0], { key: "vault>amelia", from: "vault", to: "amelia", count: 1, state: "read", age: "1 d",
    red: true, loop: false, href: "#/mail" });
  assert.equal(rows[1].state, "unread · loop");
  assert.equal(rows[3].state, "2 unread · 7 read");
});

test("graph | list: the list under 720 px, the switch remembered per browser", () => {
  assert.equal(G.view(null, 1200), "graph");
  assert.equal(G.view("list", 1200), "list");
  assert.equal(G.view("graph", 600), "list", "a phone-width screen shows the list");
  const store = mem();
  assert.equal(G.loadView(store), null);
  G.saveView(store, "list");
  assert.equal(G.loadView(store), "list");
  assert.equal(G.loadView(broken()), null);
  G.saveView(broken(), "list");          // no throw
});

test("the panel's height: at least 440 px, growing with the nodes", () => {
  assert.equal(G.height(5), 440);
  assert.ok(G.height(40) > G.height(15) && G.height(15) >= 440);
});

test("the trace reducer is logic.js's, unchanged, and traces the graph's links", () => {
  let s = L.traceInitial();
  s = L.traceReduce(s, { type: "enter", node: "orchestrator" });
  assert.deepEqual(L.traceActive(s), { node: "orchestrator" });
  s = L.traceReduce(s, { type: "click", node: "orchestrator" });
  assert.equal(s.pin, "orchestrator");
  s = L.traceReduce(s, { type: "key", key: "Escape" });
  assert.deepEqual(s, { hover: null, pin: null });
  const t = L.traced(G.graph(firstFactory(), NOW), { node: "sandpit" });
  assert.deepEqual(Object.keys(t.edges), ["orchestrator>sandpit"]);
  const src = fs.readFileSync(path.join(__dirname, "..", "static", "mailgraph-logic.js"), "utf8");
  assert.doesNotMatch(src, /function traceReduce/, "no second reducer");
});

function mem() {
  const m = {};
  return { getItem: (k) => (k in m ? m[k] : null), setItem: (k, v) => { m[k] = String(v); }, removeItem: (k) => { delete m[k]; } };
}
function broken() {
  const no = () => { throw new Error("blocked"); };
  return { getItem: no, setItem: no, removeItem: no };
}
