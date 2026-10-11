const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const L = require("../static/logic.js");

const snap = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "design", "fleet-monitor-handoff", "sample-snapshot.json"), "utf8"));
const NOW = Date.parse(snap.now);
const byId = (id) => snap.agents.find((a) => a.id === id);
const ag = (over) => Object.assign({ id: "x", name: "x", kind: "core", parent: null, model: "Opus", state: "idle",
  last_update: snap.now, state_since: snap.now }, over);
const ids = (sec) => sec.items.map((i) => i.agent.id);

test("displayState: the five states against the sample at snapshot.now", () => {
  assert.equal(L.displayState(byId("vault"), NOW), "working");
  assert.equal(L.displayState(byId("orchestrator"), NOW), "waiting");
  assert.equal(L.displayState(byId("parsers"), NOW), "idle");
  assert.equal(L.displayState(byId("parsers/pdf_extract"), NOW), "stale");
  assert.equal(L.displayState(byId("trunk"), NOW), "offline");
});

test("displayState: stale boundary is strictly more than 60s, working only", () => {
  const w = (secAgo) => ag({ state: "working", last_update: new Date(NOW - secAgo * 1000).toISOString() });
  assert.equal(L.displayState(w(60), NOW), "working");
  assert.equal(L.displayState(w(61), NOW), "stale");
  assert.equal(L.displayState(ag({ state: "waiting", last_update: new Date(NOW - 3600e3).toISOString() }), NOW), "waiting");
  assert.equal(L.displayState(ag({ state: "idle", last_update: new Date(NOW - 3600e3).toISOString() }), NOW), "idle");
  assert.equal(L.displayState(ag({ state: "offline" }), NOW), "offline");
});

test("displayState: unknown raw state and unparsable last_update", () => {
  assert.equal(L.displayState(ag({ state: "stale" }), NOW), "offline"); // "stale" is never sent; not trusted
  assert.equal(L.displayState(ag({ state: "bogus" }), NOW), "offline");
  assert.equal(L.displayState(ag({ state: "working", last_update: "nope" }), NOW), "working");
});

test("counts: sample, every agent counted exactly once", () => {
  const c = L.counts(snap.agents, NOW);
  assert.deepEqual(c, { working: 7, waiting: 1, idle: 2, stale: 1, offline: 1 });
  assert.equal(Object.values(c).reduce((a, b) => a + b, 0), snap.agents.length);
  assert.equal(snap.agents.length, 12);
  assert.deepEqual(L.counts([], NOW), { working: 0, waiting: 0, idle: 0, stale: 0, offline: 0 });
});

test("sections: sample order, nesting and header text", () => {
  const s = L.sections(snap.agents);
  assert.deepEqual(s.map((x) => x.title), ["Core", "Trades", "Daemons", "Memory"]);
  assert.deepEqual(ids(s[0]), ["vault", "orchestrator", "inspector"]);
  assert.deepEqual(ids(s[1]), ["pipelines", "pipelines/gmail_ingest", "pipelines/attachment_store", "parsers", "parsers/pdf_extract"]);
  assert.deepEqual(s[1].items.map((i) => i.nested), [false, true, true, false, true]);
  assert.deepEqual(ids(s[2]), ["dragoman", "sandman"]);
  assert.deepEqual(ids(s[3]), ["trunk", "graph"]);
  assert.deepEqual(s.map((x) => x.text), ["3 agents", "2 trades · 3 live subagents", "2 agents", "2 agents"]);
});

test("sections: merged view joins Daemons and Memory", () => {
  const s = L.sections(snap.agents, { merge: true });
  assert.deepEqual(s.map((x) => x.title), ["Core", "Trades", "Daemons & memory"]);
  assert.deepEqual(ids(s[2]), ["dragoman", "sandman", "trunk", "graph"]);
  assert.equal(s[2].text, "4 agents");
});

test("sections: input order does not matter, input is not mutated", () => {
  const shuffled = snap.agents.slice().reverse();
  const before = shuffled.map((a) => a.id).join();
  assert.deepEqual(L.sections(shuffled).map((x) => ids(x)), L.sections(snap.agents).map((x) => ids(x)));
  assert.equal(shuffled.map((a) => a.id).join(), before);
});

test("sections: subagents ordered by state_since, ties by name", () => {
  const t = (s) => new Date(NOW - s * 1000).toISOString();
  const agents = [
    ag({ id: "pipelines", name: "pipelines", kind: "trade" }),
    ag({ id: "pipelines/c", name: "c", kind: "subagent", parent: "pipelines", state_since: t(10) }),
    ag({ id: "pipelines/b", name: "b", kind: "subagent", parent: "pipelines", state_since: t(100) }),
    ag({ id: "pipelines/a", name: "a", kind: "subagent", parent: "pipelines", state_since: t(10) }),
  ];
  assert.deepEqual(ids(L.sections(agents)[0]), ["pipelines", "pipelines/b", "pipelines/a", "pipelines/c"]);
});

test("sections: unknown agents go after the known ones, alphabetically, in their kind's section", () => {
  const agents = snap.agents.concat([
    ag({ id: "zeta", name: "zeta", kind: "core" }), ag({ id: "alpha", name: "alpha", kind: "core" }),
    ag({ id: "yarn", name: "yarn", kind: "trade" }), ag({ id: "beta", name: "beta", kind: "trade" }),
    ag({ id: "yarn/s", name: "s", kind: "subagent", parent: "yarn", state_since: snap.now }),
    ag({ id: "omega", name: "omega", kind: "daemon" }), ag({ id: "aaa", name: "aaa", kind: "daemon" }),
    ag({ id: "lore", name: "lore", kind: "memory" }),
  ]);
  const s = L.sections(agents);
  assert.deepEqual(ids(s[0]), ["vault", "orchestrator", "inspector", "alpha", "zeta"]);
  assert.deepEqual(ids(s[1]).filter((i) => !i.includes("/")), ["pipelines", "parsers", "beta", "yarn"]);
  assert.deepEqual(ids(s[1]).slice(-2), ["yarn", "yarn/s"]);
  assert.deepEqual(ids(s[2]), ["dragoman", "sandman", "aaa", "omega"]);
  assert.deepEqual(ids(s[3]), ["trunk", "graph", "lore"]);
  assert.equal(s[1].text, "4 trades · 4 live subagents");
});

test("sections: orphan subagent stays in Trades un-nested; unknown kind goes to Other; empty sections omitted", () => {
  const agents = [
    ag({ id: "ghost/s", name: "s", kind: "subagent", parent: "ghost" }),
    ag({ id: "weird", name: "weird", kind: "alien" }),
  ];
  const s = L.sections(agents);
  assert.deepEqual(s.map((x) => x.title), ["Trades", "Other"]);
  assert.deepEqual(s[0].items.map((i) => i.nested), [false]);
  assert.equal(s[0].text, "0 trades · 1 live subagent");
  assert.deepEqual(L.sections([]), []);
});

test("sections: singular header text", () => {
  const s = L.sections([ag({ id: "vault", name: "vault" }), ag({ id: "pipelines", name: "pipelines", kind: "trade" }),
    ag({ id: "pipelines/g", name: "g", kind: "subagent", parent: "pipelines" })]);
  assert.equal(s[0].text, "1 agent");
  assert.equal(s[1].text, "1 trade · 1 live subagent");
});

test("ages: format and per-state text at snapshot.now", () => {
  assert.equal(L.formatAge(0), "0s");
  assert.equal(L.formatAge(59), "59s");
  assert.equal(L.formatAge(60), "1m 00s");
  assert.equal(L.formatAge(125), "2m 05s");
  assert.equal(L.formatAge(3599), "59m 59s");
  assert.equal(L.formatAge(8040), "2h 14m");
  assert.equal(L.formatAge(-5), "0s");
  assert.equal(L.ageText(byId("orchestrator"), NOW, "strips"), "waiting 6m 40s");
  assert.equal(L.ageText(byId("orchestrator"), NOW, "wall"), "6m 40s");
  assert.equal(L.ageText(byId("orchestrator"), NOW, "lanes"), "for 6m 40s");
  assert.equal(L.ageText(byId("parsers/pdf_extract"), NOW, "strips"), "stale 1m 34s");
  assert.equal(L.ageText(byId("trunk"), NOW, "strips"), "seen 2h 14m ago");
  assert.equal(L.ageText(byId("vault"), NOW, "strips"), "3s ago");
  assert.equal(L.ageText(byId("vault"), NOW, "wall"), "3s");
});

test("mailbox: sample has three unhandled, oldest first, oldest over an hour", () => {
  const mb = L.mailbox(snap.mail, NOW);
  assert.equal(mb.count, 3);
  assert.deepEqual(mb.items.map((i) => i.msg.id), ["msg-0412", "msg-0415", "msg-0418"]);
  assert.deepEqual(mb.items.map((i) => i.ageText), ["1h 12m", "22m", "4m"]);
  assert.deepEqual(mb.items.map((i) => i.old), [true, false, false]);
  assert.equal(mb.oldestText, "1h 12m");
  const none = L.mailbox([], NOW);
  assert.equal(none.count, 0);
  assert.equal(none.oldestText, null);
});

test("pace: sample numbers (SPEC 9: pace 14.5, +1.3 ahead, projects 95, Thu 05:00, 5d 19h)", () => {
  const p = L.pace(snap.usage, NOW);
  assert.equal(p.paceNow.toFixed(1), "14.5");
  assert.equal(p.label, "+1.3 pts ahead of pace");
  assert.equal(p.tone, "bad");
  assert.equal(Math.round(p.projected), 95);
  assert.equal(p.resetText, "Thu 05:00");
  assert.equal(p.leftText, "5d 19h");
  const u = Object.assign({}, snap.usage, { used_pct: p.paceNow + 0.5 });
  assert.deepEqual([L.pace(u, NOW).label, L.pace(u, NOW).tone], ["on pace", "good"]);
  const b = Object.assign({}, snap.usage, { used_pct: 12 });
  assert.equal(L.pace(b, NOW).label, "−2.5 pts behind pace");
});

test("timeline: window positions, waiting segment, stale gap, offline, ticks", () => {
  const near = (a, b) => assert.ok(Math.abs(a - b) < 0.1, a + " vs " + b);
  const orch = L.timeline(byId("orchestrator"), NOW);
  assert.deepEqual(orch.segments.map((s) => s.kind), ["working", "waiting"]);
  near(orch.segments[0].width, 55.5);
  near(orch.segments[1].left, 55.5);
  near(orch.segments[1].width, 44.5);
  assert.ok(orch.ticks.length > 0 && orch.ticks.every((t) => t >= 0 && t <= 100));
  const pdf = L.timeline(byId("parsers/pdf_extract"), NOW);
  assert.deepEqual(pdf.segments.map((s) => s.kind), ["working", "stale"]);
  near(pdf.segments[0].left, 24);
  near(pdf.segments[1].left, 89.6);
  near(pdf.segments[1].left + pdf.segments[1].width, 100);
  assert.deepEqual(L.timeline(byId("trunk"), NOW).segments.map((s) => s.kind), ["offline"]);
  assert.deepEqual(L.timeline(byId("parsers"), NOW).segments.map((s) => s.kind), ["working"]);
  assert.deepEqual(L.timeline(ag({}), NOW), { segments: [], ticks: [] });
});
