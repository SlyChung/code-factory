// Item 7, letters awaiting a reply: the pure functions in
// static/logic.js against the awaiting sample (sample-snapshot-merged.json, sample-history-owed.json) and the
// numbers its reference pages show.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const L = require("../static/logic.js");
const S = require("./_samples.js");   // the toy factory and its sample data (monitor/samples/)

const PKG = path.join(__dirname, "..", "samples", "fleet-monitor-item7-awaiting");
const merged = S.load("fleet-monitor-item7-awaiting", "sample-snapshot-merged.json");
L.configure(S.factory());
const owed = S.load("fleet-monitor-item7-awaiting", "sample-history-owed.json");
const NOW = Date.parse(merged.now);
const ref = (f) => S.text("fleet-monitor-item7-awaiting", "reference", f);
const agent = (id) => merged.agents.find((a) => a.id === id);

test("§8.1 age: truncated, days past 24 h (26 h 59 m reads 1d 2h)", () => {
  assert.deepEqual([59, 22 * 60, 41 * 60 + 42, 4 * 3600 + 20 * 60 + 59, 26 * 3600 + 59 * 60 + 32, 3 * 86400].map(L.formatOwedAge),
    ["59s", "22m", "41m", "4h 20m", "1d 2h", "3d 0h"]);
});

test("§8.6 the graph's words for the sample are the reference's", () => {
  const w = L.waits(merged, NOW), t = L.waitsText(w);
  assert.equal(t.head, "6 agents · 9 letters owed a reply · oldest 1d 2h");
  assert.equal(t.loops, " · 1 loop: vault ⇄ orchestrator");
  assert.equal(t.foot, "Not waiting on a reply: pipeworks · sandpit · trove");
  const aria = /role="img" aria-label="([^"]+)"/.exec(ref("mail-waits.html"))[1];
  assert.equal(t.aria, aria);
  assert.deepEqual(t.rows.map((r) => [r.cls, r.l, r.r, r.href]), [
    ["loop", "vault ⇄ orchestrator", "loop · 1h 21m", null],
    ["session", "vault → claude_sigma", "1 letter · 4h 20m", null],
    ["you", "orchestrator → amelia", "1 letter · 1h 12m", "#/mail/msg-0412"],
    ["you", "inspector → amelia", "1 letter · 22m", "#/mail/msg-0415"],
    ["session", "parcels → claude_alpha", "2 letters · 1d 2h", null],
    ["session", "dragline → claude_sigma", "1 letter · 41m", null],
    ["agent", "graph → trove", "1 letter · 56m", null]]);
  assert.deepEqual(w.owers, ["amelia", "claude_alpha", "claude_sigma", "vault", "orchestrator", "trove"]);
  assert.equal(w.ownerOwed, 2);
  assert.deepEqual(w.loops.map((l) => [l.members, l.title, L.formatOwedAge(l.ageSec), l.sub]),
    [[["vault", "orchestrator"], "vault ⇄ orchestrator", "1h 21m", "each is waiting on a reply from the other"]]);
});

test("§8.6 ledger geometry is the reference's: paths, node tops, bracket, height", () => {
  const g = L.ledger(L.waits(merged, NOW)), html = ref("mail-waits.html");
  const paths = [...html.matchAll(/<path class="e ([a-z]+)" d="([^"]+)"/g)].map((m) => [m[1], m[2]]);
  assert.deepEqual(g.edges.map((e) => [e.cls, e.d]), paths);
  assert.equal(g.height, Number(/class="ledger" style="height: (\d+)px"/.exec(html)[1]));
  const tops = [...html.matchAll(/class="node[^"]*"[^>]*style="(left|right): 0; width: \d+%; top: (\d+)px"/g)].map((m) => [m[1], +m[2]]);
  assert.deepEqual(g.nodes.map((n) => [n.side, n.top]), tops);
  assert.deepEqual(g.brackets, [{ top: 40, height: 76, title: "Loop: vault ⇄ orchestrator" }]);
  const labels = [...html.matchAll(/class="el ([a-z]+)"[^>]*top: (\d+)px">([^<]+)</g)].map((m) => [m[1], +m[2], m[3]]);
  assert.deepEqual(g.edges.map((e) => [e.cls, e.y1, e.label]), labels);
});

test("§8.1 chips: text, colour class, links only to Amelia, loop titles, ×count", () => {
  const w = L.waits(merged, NOW);
  const c = (id) => L.chips(agent(id), w, merged).map((x) => [x.cls, x.text, x.href, x.title, x.aria]);
  assert.deepEqual(c("vault"), [
    ["aw", "awaiting claude_sigma · 4h 20m", null, "claude_sigma (design session)", null],
    ["aw lp", "awaiting orchestrator · 1h 51m · loop", null, "orchestrator (agent) · orchestrator is also waiting on vault", null]]);
  assert.deepEqual(c("orchestrator"), [
    ["aw an", "awaiting amelia · 1h 12m", "#/mail/msg-0412", null, "awaiting amelia · 1h 12m, open the oldest letter"],
    ["aw lp", "awaiting vault · 1h 21m · loop", null, "vault (agent) · vault is also waiting on orchestrator", null]]);
  assert.deepEqual(c("parcels").map((x) => x[1]), ["awaiting claude_alpha ×2 · 1d 2h"]);
  assert.deepEqual(c("graph").map((x) => x[3]), ["trove (agent)"]);
  assert.deepEqual(c("pipeworks"), []);
  // the reference pages carry the same chip texts
  for (const t of ["awaiting claude_sigma · 4h 20m", "awaiting orchestrator · 1h 51m · loop", "awaiting amelia · 22m",
    "awaiting claude_alpha ×2 · 1d 2h", "awaiting trove · 56m"]) assert.ok(ref("strips-awaiting.html").includes(t), t);
});

test("§8.1 at most two chips, then +N with the rest in its title; subagents and a failing source show none", () => {
  const s = JSON.parse(JSON.stringify(merged));
  s.agents.find((a) => a.id === "vault").awaiting.push(
    { to: "claude_alpha", count: 1, since: "2026-10-09T08:00:00-04:00", oldest_id: null },
    { to: "trove", count: 3, since: "2026-10-09T08:30:00-04:00", oldest_id: null });
  const v = L.chips(s.agents.find((a) => a.id === "vault"), L.waits(s, NOW), s);
  assert.deepEqual(v.map((x) => x.text), ["awaiting claude_sigma · 4h 20m", "awaiting orchestrator · 1h 51m · loop", "+2"]);
  assert.equal(v[2].title, "awaiting claude_alpha · 1h 01m\nawaiting trove ×3 · 31m");
  const sub = Object.assign({}, agent("pipeworks/gmail_ingest"), { awaiting: [{ to: "amelia", count: 1, since: merged.now, oldest_id: "x" }] });
  assert.deepEqual(L.chips(sub, L.waits(s, NOW), s), []);
  s.sources.letters = { ok: false, error: "no correspondence directory" };
  const w = L.waits(s, NOW);
  assert.equal(w.edges.length, 0);
  assert.deepEqual(L.chips(s.agents.find((a) => a.id === "vault"), w, s), []);
});

test("§8.2 Others owe: every non-Amelia letter, owers by count then by age", () => {
  const o = L.othersOwe(L.waits(merged, NOW));
  assert.deepEqual([o.total, L.formatOwedAge(o.oldestSec), o.text],
    [7, "1d 2h", "claude_alpha 2 · claude_sigma 2 · orchestrator 1 · vault 1 · trove 1"]);
  assert.ok(ref("lanes-awaiting.html").includes(o.text));
});

test("§8.2 Lanes band: the highest level open wins; vault is grey from 04:41 and red from 07:40 at 6 h", () => {
  const w = L.waits(merged, NOW), isAgent = (n) => w.rank[n] !== undefined;
  const b = L.owedBands(L.awaitingSpans(merged), NOW - 6 * 3600000, NOW, NOW, isAgent);
  assert.deepEqual(b.vault, [{ left: 27.778, width: 49.528, level: 1, cls: "g" }, { left: 77.306, width: 22.694, level: 3, cls: "r" }]);
  assert.deepEqual(b.orchestrator, [{ left: 77.306, width: 22.694, level: 3, cls: "r" }]);   // the loop outranks Amelia
  assert.deepEqual(b.inspector, [{ left: 93.889, width: 6.111, level: 2, cls: "a" }]);
  assert.equal(b.pipeworks, undefined);
  const b15 = L.owedBands(L.awaitingSpans(merged), NOW - 15 * 60000, NOW, NOW, isAgent);
  for (const id of ["vault", "orchestrator"]) assert.deepEqual(b15[id], [{ left: 0, width: 100, level: 3, cls: "r" }]);
  // the reference draws the same 15 m bands
  const html = ref("lanes-awaiting.html");
  assert.equal((html.match(/class="owe r"/g) || []).length, 2);
  assert.equal((html.match(/class="owe a"/g) || []).length, 1);
});

test("§8.5 History bands from the owed spans: the reference's positions over 7 d", () => {
  const from = Date.parse("2026-10-04T19:18:00-04:00"), to = from + 7 * 86400000, now = Date.parse(owed.now);
  const agents = new Set(merged.agents.map((a) => a.id));
  const b = L.owedBands(L.historySpans({ owed: owed.owed }), from, to, now, (n) => agents.has(n));
  const html = ref("history-awaiting.html");
  const rows = [...html.matchAll(/<span class="nm">([a-z_]+)<\/span>[\s\S]*?(?:<div class="owb" aria-hidden="true">(.*?)<\/div>|<div class="share">)/g)];
  let checked = 0;
  for (const m of rows) {
    if (!m[2]) continue;
    const want = [...m[2].matchAll(/class="([agr])" style="left: ([\d.]+)%; width: max\(2px, ([\d.]+)%\)"/g)].map((x) => [x[1], +x[2], +x[3]]);
    assert.deepEqual((b[m[1]] || []).map((s) => [s.cls, s.left, s.width]), want, m[1]);
    checked++;
  }
  assert.ok(checked >= 6, "every main agent row with a band was compared (" + checked + ")");
});

test("§8.6 a longer cycle reads a → b → c → a; Amelia is never in a loop", () => {
  const s = JSON.parse(JSON.stringify(merged));
  s.agents.forEach((a) => { delete a.awaiting; });
  const set = (id, to) => { s.agents.find((a) => a.id === id).awaiting = [{ to, count: 1, since: "2026-10-09T08:00:00-04:00", oldest_id: to === "amelia" ? "m" : null }]; };
  set("vault", "orchestrator"); set("orchestrator", "inspector"); set("inspector", "vault"); set("trove", "amelia");
  const w = L.waits(s, NOW);
  assert.deepEqual(w.loops.map((l) => [l.title, l.sub]), [["vault → orchestrator → inspector → vault", "each is waiting on the next"]]);
  assert.equal(w.edges.find((e) => e.to === "amelia").loop, false);
  assert.equal(L.ledger(w).brackets.length, 1);
});

test("§8.6 nobody waiting: no edges, no graph", () => {
  const s = JSON.parse(JSON.stringify(merged));
  s.agents.forEach((a) => { delete a.awaiting; });
  const w = L.waits(s, NOW);
  assert.deepEqual([w.edges.length, w.waiting.length, w.letters, w.ownerOwed], [0, 0, 0, 0]);
  assert.deepEqual(w.owers, ["amelia"]);                   // Amelia's node is always there; the page hides an empty graph
  assert.equal(w.notWaiting.length, 9);
});

// ---- v16.8 (K2): the read hook's first reads tell an unread letter from one read and not answered
test("v16.8: an edge says unread apart from read, not answered", () => {
  const snap = JSON.parse(JSON.stringify(merged));
  const parcels = snap.agents.find((a) => a.id === "parcels");
  const row = parcels.awaiting.find((e) => e.to === "claude_alpha");
  Object.assign(row, { unread: 1, unread_since: row.since, read: 1, read_since: new Date(NOW - 3 * 3600 * 1000).toISOString() });
  const graph = snap.agents.find((a) => a.id === "graph");
  Object.assign(graph.awaiting[0], { unread: 0, unread_since: null, read: 1, read_since: graph.awaiting[0].since });
  const w = L.waits(snap, NOW), t = L.waitsText(w);
  const r = (l) => t.rows.find((x) => x.l === l).r;
  assert.equal(r("parcels → claude_alpha"), "2 letters · unread 1d 2h · read, not answered 3h 00m");
  assert.equal(r("graph → trove"), "1 letter · read, not answered 56m");
  assert.equal(r("inspector → amelia"), "1 letter · 22m", "no record: worded as before");
  assert.match(t.aria, /parcels waits on claude_alpha, 2 letters · unread 1d 2h · read, not answered 3h 00m/);
  assert.equal(L.ledger(w).edges.find((e) => e.from === "parcels").label, "2 letters · unread 1d 2h · read, not answered 3h 00m");
});

test("v16.8: Mail's Others owe counts the unread apart from the read, not answered", () => {
  const snap = JSON.parse(JSON.stringify(merged));
  const row = snap.agents.find((a) => a.id === "parcels").awaiting.find((e) => e.to === "claude_alpha");
  Object.assign(row, { unread: 1, unread_since: row.since, read: 1, read_since: row.since });
  const o = L.othersOwe(L.waits(snap, NOW));
  assert.equal(o.reads, "1 unread · 1 read, not answered");
  assert.equal(L.othersOwe(L.waits(merged, NOW)).reads, "", "no record: no words");
});
