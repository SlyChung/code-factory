const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const L = require("../static/logic.js");
const S = require("./_samples.js");   // the toy factory and its sample data (monitor/samples/)

const snap = S.load("fleet-monitor-handoff", "sample-snapshot.json");
L.configure(S.factory());
const NOW = Date.parse(snap.now);
const byId = (id) => snap.agents.find((a) => a.id === id);
const ag = (over) => Object.assign({ id: "x", name: "x", kind: "core", parent: null, model: "Opus", state: "idle",
  last_update: snap.now, state_since: snap.now }, over);
const ids = (sec) => sec.items.map((i) => i.agent.id);

test("displayState: the five states against the sample at snapshot.now", () => {
  assert.equal(L.displayState(byId("vault"), NOW), "working");
  assert.equal(L.displayState(byId("orchestrator"), NOW), "waiting");
  assert.equal(L.displayState(byId("parcels"), NOW), "idle");
  assert.equal(L.displayState(byId("parcels/pdf_extract"), NOW), "stale");
  assert.equal(L.displayState(byId("trove"), NOW), "offline");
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
  assert.deepEqual(ids(s[1]), ["pipeworks", "pipeworks/gmail_ingest", "pipeworks/attachment_store", "parcels", "parcels/pdf_extract"]);
  assert.deepEqual(s[1].items.map((i) => i.nested), [false, true, true, false, true]);
  assert.deepEqual(ids(s[2]), ["dragline", "sandpit"]);
  assert.deepEqual(ids(s[3]), ["trove", "graph"]);
  assert.deepEqual(s.map((x) => x.text), ["3 agents", "2 trades · 3 live subagents", "2 agents", "2 agents"]);
});

test("sections: merged view joins Daemons and Memory", () => {
  const s = L.sections(snap.agents, { merge: true });
  assert.deepEqual(s.map((x) => x.title), ["Core", "Trades", "Daemons & memory"]);
  assert.deepEqual(ids(s[2]), ["dragline", "sandpit", "trove", "graph"]);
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
    ag({ id: "pipeworks", name: "pipeworks", kind: "trade" }),
    ag({ id: "pipeworks/c", name: "c", kind: "subagent", parent: "pipeworks", state_since: t(10) }),
    ag({ id: "pipeworks/b", name: "b", kind: "subagent", parent: "pipeworks", state_since: t(100) }),
    ag({ id: "pipeworks/a", name: "a", kind: "subagent", parent: "pipeworks", state_since: t(10) }),
  ];
  assert.deepEqual(ids(L.sections(agents)[0]), ["pipeworks", "pipeworks/b", "pipeworks/a", "pipeworks/c"]);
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
  assert.deepEqual(ids(s[1]).filter((i) => !i.includes("/")), ["pipeworks", "parcels", "beta", "yarn"]);
  assert.deepEqual(ids(s[1]).slice(-2), ["yarn", "yarn/s"]);
  assert.deepEqual(ids(s[2]), ["dragline", "sandpit", "aaa", "omega"]);
  assert.deepEqual(ids(s[3]), ["trove", "graph", "lore"]);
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
  const s = L.sections([ag({ id: "vault", name: "vault" }), ag({ id: "pipeworks", name: "pipeworks", kind: "trade" }),
    ag({ id: "pipeworks/g", name: "g", kind: "subagent", parent: "pipeworks" })]);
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
  assert.equal(L.ageText(byId("parcels/pdf_extract"), NOW, "strips"), "stale 1m 34s");
  assert.equal(L.ageText(byId("trove"), NOW, "strips"), "seen 2h 14m ago");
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

test("pace: sample numbers (pace 14.5, +1.3 ahead, projects 95, Thu 05:00, 5d 19h)", () => {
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
  const pdf = L.timeline(byId("parcels/pdf_extract"), NOW);
  assert.deepEqual(pdf.segments.map((s) => s.kind), ["working", "stale"]);
  near(pdf.segments[0].left, 24);
  near(pdf.segments[1].left, 89.6);
  near(pdf.segments[1].left + pdf.segments[1].width, 100);
  assert.deepEqual(L.timeline(byId("trove"), NOW).segments.map((s) => s.kind), ["offline"]);
  assert.deepEqual(L.timeline(byId("parcels"), NOW).segments.map((s) => s.kind), ["working"]);
  assert.deepEqual(L.timeline(ag({}), NOW), { segments: [], ticks: [] });
});

// ---- Step 3: moving clock, synced now, pace edge cases ----

test("syncedNow: snapshot.now plus monotonic elapsed; never backwards, never NaN", () => {
  assert.equal(L.syncedNow(NOW, 1000, 1000), NOW);
  assert.equal(L.syncedNow(NOW, 1000, 1000 + 42500), NOW + 42500);
  assert.equal(L.syncedNow(NOW, 1000, 900), NOW, "a reading before receipt does not move now backwards");
  assert.equal(L.syncedNow(NOW, 1000, NaN), NOW);
  assert.equal(L.syncedNow(NOW, undefined, 5), NOW);
});

test("clock text: shown at the snapshot's own offset, independent of browser timezone", () => {
  assert.equal(L.isoOffsetMinutes(snap.now), -240);
  assert.equal(L.isoOffsetMinutes("2026-10-09T13:01:42Z"), 0);
  assert.equal(L.isoOffsetMinutes("2026-10-09T22:01:42+09:00"), 540);
  assert.equal(L.isoOffsetMinutes("2026-10-09T22:01:42"), null);
  assert.equal(L.formatClockAt(NOW, -240), "Fri 09 Oct · 09:01:42");
  assert.equal(L.formatClockAt(NOW + 18000, -240), "Fri 09 Oct · 09:02:00");
  assert.equal(L.formatClockAt(Date.parse("2026-10-09T22:01:42+09:00"), 540), "Fri 09 Oct · 22:01:42");
  assert.equal(L.formatClockAt(Date.parse("2026-12-31T23:59:59-04:00") + 1000, -240), "Fri 01 Jan · 00:00:00");
});

test("moving clock: working agents flip to stale at the right second; counts always sum to 12", () => {
  const at = (sec) => NOW + sec * 1000;
  const expected = { 30: [7, 1, 2, 1, 1], 59: [3, 1, 2, 5, 1], 60: [2, 1, 2, 6, 1], 61: [0, 1, 2, 8, 1], 300: [0, 1, 2, 8, 1] };
  Object.keys(expected).forEach((sec) => {
    const c = L.counts(snap.agents, at(+sec));
    assert.deepEqual([c.working, c.waiting, c.idle, c.stale, c.offline], expected[sec], "+" + sec + "s");
    assert.equal(c.working + c.waiting + c.idle + c.stale + c.offline, 12);
  });
  // Per second, from the snapshot to five minutes on, the sum never changes and stale only ever grows.
  let prev = 0;
  for (let s = 0; s <= 300; s++) {
    const c = L.counts(snap.agents, at(s));
    assert.equal(c.working + c.waiting + c.idle + c.stale + c.offline, 12);
    assert.ok(c.stale >= prev);
    prev = c.stale;
  }
  // Boundary agents: inspector is 1 s old at the snapshot, so exactly 60 s old at +59 (not stale) and stale at +60.
  assert.equal(L.displayState(byId("inspector"), at(59)), "working");
  assert.equal(L.displayState(byId("inspector"), at(60)), "stale");
  assert.equal(L.displayState(byId("inspector"), at(59)), "working");
  assert.equal(L.displayState(byId("inspector"), at(59.001)), "stale");
  assert.equal(L.displayState(byId("vault"), at(57)), "working");
  assert.equal(L.displayState(byId("vault"), at(57.001)), "stale");
});

test("moving clock: ages at the sample's own now and ten seconds later", () => {
  const pdf = byId("parcels/pdf_extract"), orch = byId("orchestrator");
  assert.equal(L.ageText(pdf, NOW, "strips"), "stale 1m 34s");
  assert.equal(L.ageText(orch, NOW, "strips"), "waiting 6m 40s");
  assert.equal(L.ageText(pdf, NOW + 10000, "strips"), "stale 1m 44s");
  assert.equal(L.ageText(orch, NOW + 10000, "strips"), "waiting 6m 50s");
  // Through the synced clock rather than adding to NOW by hand
  assert.equal(L.ageText(pdf, L.syncedNow(NOW, 200, 10200), "strips"), "stale 1m 44s");
  // A fractional clock floors, so the text never runs ahead of the true second
  assert.equal(L.ageText(pdf, NOW + 999, "strips"), "stale 1m 34s");
  assert.equal(L.ageText(pdf, NOW + 1000, "strips"), "stale 1m 35s");
  // Hour format: no seconds
  assert.equal(L.formatAge(3600), "1h 00m");
  assert.equal(L.formatAge(8040 + 59), "2h 14m");
});

test("moving clock: the Mailbox amber threshold is strictly past 1 h", () => {
  const m = (sec) => L.mailbox(snap.mail, NOW + sec * 1000);
  assert.deepEqual(m(0).items.map((i) => i.old), [true, false, false]);
  assert.deepEqual(m(38 * 60).items.map((i) => i.old), [true, false, false]); // 0415 is exactly 1 h
  assert.deepEqual(m(38 * 60 + 1).items.map((i) => i.old), [true, true, false]);
});

test("pace: elapsed < 0.05 hides projected; at 0.05 it shows", () => {
  const u = { used_pct: 1, target_pct: 87, week_start: "2026-10-08T05:00:00-04:00", reset_at: "2026-10-15T05:00:00-04:00" };
  const wsMs = Date.parse(u.week_start), week = 7 * 86400000;
  assert.equal(L.pace(u, wsMs + week * 0.049).projected, null);
  assert.equal(L.pace(u, wsMs).projected, null);
  assert.ok(Math.abs(L.pace(u, wsMs + week * 0.05).projected - 20) < 1e-9);
  assert.ok(L.pace(u, wsMs + week * 0.5).projected > 0);
  assert.equal(L.pace(u, wsMs - 3600e3).elapsed, 0, "before week_start clamps to 0");
});

test("pace: hours_left <= 0 gives required null, no division by zero", () => {
  const u = Object.assign({}, snap.usage);
  const re = Date.parse(u.reset_at);
  assert.equal(L.pace(u, re).required, null);
  assert.equal(L.pace(u, re + 5000).required, null);
  const p = L.pace(u, re - 3600e3);
  assert.ok(Math.abs(p.required - (87 - 15.8)) < 1e-9, "one hour left: the whole remainder in one hour");
  assert.ok(isFinite(p.required));
});

test("pace: reset_at before now (week rolled over) gives no NaN and no negative durations", () => {
  const u = Object.assign({}, snap.usage);
  const p = L.pace(u, Date.parse(u.reset_at) + 3 * 86400e3);
  assert.equal(p.elapsed, 1);
  assert.equal(p.paceNow, 87);
  assert.equal(p.hoursLeft, 0);
  assert.equal(p.leftText, "0d 0h");
  assert.equal(p.required, null);
  for (const k of ["elapsed", "paceNow", "delta", "projected", "hoursLeft"]) assert.ok(Number.isFinite(p[k]), k);
  assert.ok(!/NaN|-\d/.test(p.leftText + p.label));
  // Unusable week bounds degrade instead of producing NaN
  const bad = L.pace(Object.assign({}, u, { week_start: "nope" }), NOW);
  assert.equal(bad.elapsed, 0);
  assert.equal(bad.projected, null);
  assert.ok(Number.isFinite(bad.paceNow) && Number.isFinite(bad.delta));
  const inverted = L.pace(Object.assign({}, u, { week_start: u.reset_at, reset_at: u.week_start }), NOW);
  assert.equal(inverted.elapsed, 0);
});

test("pace: delta of exactly +-1.0 is on pace; just beyond is not; the minus is U+2212", () => {
  const u = { used_pct: 0, target_pct: 100, week_start: "2026-10-08T05:00:00Z", reset_at: "2026-10-18T05:00:00Z" };
  const now = Date.parse("2026-10-13T05:00:00Z"); // elapsed 0.5, pace_now 50
  const at = (used) => L.pace(Object.assign({}, u, { used_pct: used }), now);
  assert.equal(at(51).label, "on pace");
  assert.equal(at(49).label, "on pace");
  assert.equal(at(50).label, "on pace");
  assert.equal(at(51.01).label, "+1.0 pts ahead of pace");
  assert.equal(at(51.01).tone, "bad");
  assert.equal(at(48.9).label, "−1.1 pts behind pace");
  assert.equal(at(48.9).label.charCodeAt(0), 0x2212);
  assert.equal(at(48.9).tone, "bad");
  assert.equal(at(50).tone, "good");
  // float noise at the edge: 0.1 + 0.2 style sums must not push exactly-1.0 out
  const w = { used_pct: 0.1 + 0.2 + 0.7, target_pct: 100, week_start: u.week_start, reset_at: u.reset_at };
  assert.equal(L.pace(w, Date.parse("2026-10-08T05:00:00Z")).label, "on pace");
  // Custom tolerance is honoured; the default is 1.0
  assert.equal(L.pace(Object.assign({}, u, { used_pct: 52 }), now, 2).label, "on pace");
  assert.equal(L.pace(Object.assign({}, u, { used_pct: 52 }), now).label, "+2.0 pts ahead of pace");
  assert.equal(L.PACE_TOLERANCE, 1.0);
});

test("pace: reset label comes from the ISO string's wall-clock fields, not the browser timezone", () => {
  assert.equal(L.isoWall("2026-10-15T05:00:00-04:00"), "Thu 05:00");
  assert.equal(L.isoWall("2026-10-15T05:00:00+09:00"), "Thu 05:00");
  assert.equal(L.isoWall("2026-10-15T05:00:00Z"), "Thu 05:00");
  assert.equal(L.isoWall("2026-10-15T23:30:00-11:00"), "Thu 23:30");
  assert.equal(L.isoWall("garbage"), "");
  const run = (tz) => require("node:child_process").execFileSync(process.execPath,
    ["-e", "const L=require(process.argv[1]);console.log(L.pace({used_pct:1,target_pct:87,week_start:'2026-10-08T05:00:00-04:00',reset_at:'2026-10-15T05:00:00-04:00'},Date.parse('2026-10-09T09:01:42-04:00')).resetText)", require.resolve("../static/logic.js")],
    { env: Object.assign({}, process.env, { TZ: tz }) }).toString().trim();
  assert.equal(run("Pacific/Auckland"), "Thu 05:00");
  assert.equal(run("PST8PDT"), "Thu 05:00");
});

test("pace: footer values of the sample are unchanged by the edge-case work", () => {
  const p = L.pace(snap.usage, NOW, 1.0);
  assert.equal(p.label, "+1.3 pts ahead of pace");
  assert.equal(Math.round(p.projected), 95);
  assert.equal(p.leftText, "5d 19h");
  assert.equal(p.required.toFixed(2), "0.51");
});

// ---- Stage 1: a tool call in flight (collector protocol v1.3 `tool_running`) ----
test("running tool: a working agent silent for > 60 s with a call in flight is working, not stale", () => {
  const ago = (s) => new Date(NOW - s * 1000).toISOString();
  const a = ag({ state: "working", last_update: ago(250), tool: "Bash", tool_running: { tool: "Bash", since: ago(252), calls: 1 } });
  assert.equal(L.displayState(a, NOW), "working");
  assert.deepEqual(L.counts([a], NOW), { working: 1, waiting: 0, idle: 0, stale: 0, offline: 0 });
  assert.equal(L.ageText(a, NOW, "strips"), "running Bash 4m 12s");
  assert.equal(L.ageText(a, NOW, "wall"), "running Bash 4m 12s");
  assert.equal(L.ageText(a, NOW, "lanes"), "running Bash 4m 12s");
  assert.deepEqual(L.longRun(a, NOW), { tool: "Bash", sec: 252, calls: 1 });
  // the 15 m lane draws no stale stripe for it
  assert.ok(!L.timeline(Object.assign({ history: { segments: [{ state: "working", from: ago(600), to: null }], tool_calls: [] } }, a), NOW)
    .segments.some((s) => s.kind === "stale"));
});

test("running tool: within 60 s the normal age shows; with no call in flight the 60 s stale rule is unchanged", () => {
  const ago = (s) => new Date(NOW - s * 1000).toISOString();
  const fresh = ag({ state: "working", last_update: ago(20), tool_running: { tool: "Bash", since: ago(20), calls: 1 } });
  assert.equal(L.ageText(fresh, NOW, "strips"), "20s ago");
  assert.equal(L.longRun(fresh, NOW), null);
  const silent = ag({ state: "working", last_update: ago(61), tool_running: null });
  assert.equal(L.displayState(silent, NOW), "stale");
  assert.equal(L.ageText(silent, NOW, "strips"), "stale 1m 01s");
  // a call in flight never changes idle, waiting or offline
  for (const st of ["idle", "waiting", "offline"]) {
    const x = ag({ state: st, last_update: ago(400), state_since: ago(400), tool_running: { tool: "Bash", since: ago(400), calls: 1 } });
    assert.equal(L.displayState(x, NOW), st);
    assert.equal(L.longRun(x, NOW), null);
  }
});

test("running tool: a malformed tool_running is ignored (stale rule applies)", () => {
  const ago = (s) => new Date(NOW - s * 1000).toISOString();
  for (const bad of [{}, { tool: "" , since: ago(70) }, { tool: "Bash", since: "nope" }, { tool: 3, since: ago(70) }, "Bash", 1]) {
    const a = ag({ state: "working", last_update: ago(70), tool_running: bad });
    assert.equal(L.displayState(a, NOW), "stale", JSON.stringify(bad));
  }
  assert.equal(L.runningOf(ag({ tool_running: { tool: "Read", since: ago(5), calls: 3 } })).calls, 3);
});

// ---- Stage 2: context as tokens / limit ----
test("formatTokens: k under 1 M, one-decimal M at or above, dash when unknown", () => {
  assert.equal(L.formatTokens(256000), "256k");
  assert.equal(L.formatTokens(88000), "88k");
  assert.equal(L.formatTokens(400000), "400k");
  assert.equal(L.formatTokens(999400), "999k");
  assert.equal(L.formatTokens(999600), "1.0M");
  assert.equal(L.formatTokens(1000000), "1.0M");
  assert.equal(L.formatTokens(1450000), "1.4M");
  assert.equal(L.formatTokens(0), "0k");
  assert.equal(L.formatTokens(300), "<1k");
  for (const x of [null, undefined, -1, NaN, "256k"]) assert.equal(L.formatTokens(x), "—");
});

test("contextOf: each agent's own limit; percent from tokens / limit when context_pct is null; hot at 70", () => {
  const c = (o) => L.contextOf(ag(o));
  assert.deepEqual(c({ context_pct: 64, context_tokens: 256000, context_limit: 400000, context_limit_kind: "compaction" }),
    { pct: 64, hot: false, tokText: "256k / 400k", limitKind: "compaction", title: "Compaction limit" });
  assert.equal(c({ context_pct: null, context_tokens: 284000, context_limit: 400000, context_limit_kind: "compaction" }).pct, 71);
  assert.equal(c({ context_pct: null, context_tokens: 284000, context_limit: 400000, context_limit_kind: "compaction" }).hot, true);
  // memory: its own 500k, tokens unknown
  assert.deepEqual(c({ context_pct: null, context_tokens: null, context_limit: 500000, context_limit_kind: "compaction" }),
    { pct: null, hot: false, tokText: "— / 500k", limitKind: "compaction", title: "Compaction limit" });
  // no compaction limit reported: the window, labelled
  const w = c({ context_pct: 9, context_tokens: 88000, context_limit: 1000000, context_limit_kind: "window" });
  assert.equal(w.tokText, "88k / 1.0M window");
  assert.equal(w.limitKind, "window");
  // no limit at all (an older collector, the sample): no token text, the percentage as before
  assert.deepEqual(c({ context_pct: 22 }), { pct: 22, hot: false, tokText: "", limitKind: null, title: "" });
  assert.equal(c({ context_pct: null, context_tokens: 5000 }).pct, null, "tokens without a limit give no percentage");
  assert.equal(c({ context_tokens: 900000, context_limit: 400000, context_limit_kind: "compaction" }).pct, 100);
});

test("contextOf: the limit is never a constant in the page", () => {
  const src = require("node:fs").readFileSync(require("node:path").join(__dirname, "..", "static", "logic.js"), "utf8") +
    require("node:fs").readFileSync(require("node:path").join(__dirname, "..", "static", "app.js"), "utf8");
  assert.doesNotMatch(src, /\b(400000|500000|400e3|500e3|4e5|5e5)\b/);
});

// ---- Stage 3: Lanes spans ----
test("axisLabels: the reference's labels for every span at Sun 11 Oct 19:18 (-04:00)", () => {
  const now = Date.parse("2026-10-11T19:18:00-04:00");
  const lab = (k) => L.axisLabels(k, now - L.LANE_SPANS[k].ms, now, -240).map((x) => x.text + "@" + x.pct.toFixed(3));
  assert.deepEqual(lab("15m"), ["−15m@0.000", "−10m@33.333", "−5m@66.667"]);
  // reference/lanes-1h.html, lanes-6h.html, lanes-24h.html (left: % of each <span>)
  assert.deepEqual(lab("1h"), ["18:20@3.333", "18:30@20.000", "18:40@36.667", "18:50@53.333", "19:00@70.000", "19:10@86.667"]);
  assert.deepEqual(lab("6h"), ["14:00@11.667", "15:00@28.333", "16:00@45.000", "17:00@61.667", "18:00@78.333"]);
  assert.deepEqual(lab("24h"), ["21:00@7.083", "Sun 00:00@19.583", "03:00@32.083", "06:00@44.583", "09:00@57.083", "12:00@69.583", "15:00@82.083"]);
  // a label under 3% of the left edge is dropped
  const t = Date.parse("2026-10-11T19:00:30-04:00");
  assert.equal(L.axisLabels("1h", t - 3600e3, t, -240)[0].text, "18:10");
  assert.equal(L.spanOf("bogus"), "15m");
});

test("spanLegend and binHeight", () => {
  assert.equal(L.spanLegend("15m", 9), "one tick per tool call");
  assert.equal(L.spanLegend("1h", 4), "tool calls per 1 min · height √ scaled, shared across lanes · busiest bar 4");
  assert.equal(L.spanLegend("24h", 40), "tool calls per 15 min · height √ scaled, shared across lanes · busiest bar 40");
  assert.equal(L.binHeight(40, 40), 26);
  assert.equal(L.binHeight(10, 40), 14);
  assert.equal(L.binHeight(1, 40), 6);
  assert.equal(L.binHeight(0, 40), 0);
  assert.equal(L.binHeight(3, 0), 0);
});

test("slideBins: whole bins at a time, new bins empty, input untouched", () => {
  const calls = [1, 2, 3], flags = ["", "wait", ""];
  assert.deepEqual(L.slideBins(0, 10, calls, flags, 29), { fromMs: 0, calls: [1, 2, 3], flags: ["", "wait", ""] });
  assert.deepEqual(L.slideBins(0, 10, calls, flags, 30), { fromMs: 10, calls: [2, 3, 0], flags: ["wait", "", ""] });
  assert.deepEqual(L.slideBins(0, 10, calls, flags, 52), { fromMs: 30, calls: [0, 0, 0], flags: ["", "", ""] });
  assert.deepEqual(calls, [1, 2, 3]);
});

test("spanSegments: history up to its read, live 15-minute history after, stale from the last update, a spawn clips", () => {
  const H = 3600e3, from = NOW - H, to = NOW;
  const iso = (t) => new Date(t).toISOString();
  const a = ag({ state: "working", last_update: iso(NOW - 90e3),
    history: { segments: [{ state: "working", from: iso(NOW - 600e3), to: null }], tool_calls: [] } });
  const hist = [{ state: "waiting", from: iso(NOW - 50 * 60e3), to: iso(NOW - 40 * 60e3) }, { state: "working", from: iso(NOW - 40 * 60e3), to: null }];
  const segs = L.spanSegments(a, NOW, from, to, hist, NOW - 300e3, null).map((s) => s.kind + ":" + s.left.toFixed(1) + "+" + s.width.toFixed(1));
  // waiting 10..20 min; working 20 min up to the read (55 min); live working from the read to the last update; stale after
  assert.deepEqual(segs, ["waiting:16.7+16.7", "workbase:33.3+58.3", "workbase:91.7+5.8", "stale:97.5+2.5"]);
  const sub = L.spanSegments(ag({ state: "working", last_update: iso(NOW) }), NOW, from, to,
    [{ state: "working", from: iso(NOW - H), to: null }], NOW, NOW - 600e3);
  assert.deepEqual(sub.map((s) => s.kind + ":" + s.left.toFixed(1)), ["workbase:83.3"], "a subagent's lane starts at its spawn");
});

// ---- Stage 4: History ----
test("history: route, spans, windows and the reference's day labels", () => {
  assert.deepEqual(L.parseRoute("#/history"), { view: "history", id: null });
  assert.equal(L.historySpanOf("nope"), "7d");
  const now = Date.parse("2026-10-11T19:18:00-04:00");
  const w = L.historyWindow("7d", now, 0);
  assert.deepEqual([w.toMs - w.fromMs, w.live], [7 * 864e5, true]);
  assert.equal(L.windowText(w, -240), "Sun 04 Oct 19:18 → now");
  const back = L.historyWindow("24h", now, 1);
  assert.equal(L.windowText(back, -240), "Fri 09 Oct 19:18 → Sat 10 Oct 19:18");
  assert.equal(back.live, false);
  assert.equal(L.HISTORY_SPANS.reset.label, "This week", "v14.2: Since reset is now the whole week");
  // reference/history.html: Tue 06 at 17.083% ... Sun 11 at 88.512%
  assert.deepEqual(L.historyAxis("7d", w.fromMs, w.toMs, -240).map((x) => x.text + "@" + x.pct.toFixed(3)),
    ["Tue 06@17.083", "Wed 07@31.369", "Thu 08@45.655", "Fri 09@59.940", "Sat 10@74.226", "Sun 11@88.512"]);
  assert.deepEqual(L.historyAxis("24h", now - 864e5, now, -240).map((x) => x.text)[1], "Sun 00:00");
  assert.equal(L.binRangeText(Date.parse("2026-10-08T12:18:00-04:00"), 3600e3, -240), "Thu 08 Oct 12:18–13:18");
});

// v14.2, K2: This week runs from the reset to the next, on a fixed axis, with the pace line, the projection and now
test("history: This week is week_start to reset_at; ‹ and › step whole weeks", () => {
  const ws = Date.parse("2026-10-08T05:00:00-04:00"), re = Date.parse("2026-10-15T05:00:00-04:00");
  const now = Date.parse("2026-10-11T19:18:00-04:00");
  const w = L.historyWindow("reset", now, 0, ws, re);
  assert.deepEqual([w.fromMs, w.toMs, w.live], [ws, re, true]);
  assert.equal(L.windowText(w, -240), "Thu 08 Oct 05:00 → Thu 15 Oct 05:00", "the week's end, not now");
  const back = L.historyWindow("reset", now, 2, ws, re);
  assert.deepEqual([back.fromMs, back.toMs, back.live], [ws - 2 * 7 * 864e5, re - 2 * 7 * 864e5, false]);
  assert.equal(L.windowText(back, -240), "Thu 24 Sep 05:00 → Thu 01 Oct 05:00");
  const guess = L.historyWindow("reset", now, 0, ws);
  assert.equal(guess.toMs, ws + 7 * 864e5, "no reset_at: a week after the start");
  // day labels from the reset day to the next, at the reset's hour; the ends sit inside the axis
  assert.deepEqual(L.historyAxis("reset", ws, re, -240).map((x) => x.text + "@" + x.pct.toFixed(1) + (x.edge || "")),
    ["Thu 08@0.0l", "Fri 09@14.3", "Sat 10@28.6", "Sun 11@42.9", "Mon 12@57.1", "Tue 13@71.4", "Wed 14@85.7", "Thu 15@100.0r"]);
});

test("history: This week's pace line runs 0 at week_start to target_pct at reset_at", () => {
  const ws = Date.parse("2026-10-08T05:00:00-04:00"), re = Date.parse("2026-10-15T05:00:00-04:00");
  const iso = (t) => new Date(t).toISOString();
  const doc = { week: { start: iso(ws), reset_at: iso(re), target_pct: 87 },
    usage: { points: [{ t: iso(ws + 864e5), used_pct: 10, source: "meter" }] } };
  const g = L.chartGeometry(doc, ws, re);
  assert.equal(g.target, "M0.0 100.0L1000.0 13.0");
  assert.equal(g.targetAt(ws), 0);
  assert.equal(g.targetAt(re - 1).toFixed(2), "87.00");
});

test("history: the projection runs from now's reading to reset_at at the week's average rate, its end labelled", () => {
  const ws = Date.parse("2026-10-08T05:00:00-04:00"), re = ws + 7 * 864e5, half = ws + 3.5 * 864e5;
  const usage = (used) => ({ used_pct: used, target_pct: 87, week_start: new Date(ws).toISOString(), reset_at: new Date(re).toISOString() });
  const p = L.projection(usage(40), half, ws, re);
  assert.deepEqual([p.d, p.end, p.text, p.top], ["M500.0 60.0L1000.0 20.0", 80, "80%", 20]);
  assert.equal(p.end, L.pace(usage(40), half).projected, "the same figure as 'projects N% at reset'");
  const over = L.projection(usage(65), half, ws, re);
  assert.deepEqual([over.d, over.text, over.top], ["M500.0 35.0L1000.0 0.0", "130%", 0], "past 100%: drawn to the top, labelled as it is");
  assert.equal(L.projection(usage(40), half, ws - 7 * 864e5, re - 7 * 864e5), null, "an earlier week has no projection");
});

test("history: an empty week's first hour", () => {
  const ws = Date.parse("2026-10-08T05:00:00-04:00"), re = ws + 7 * 864e5, now = ws + 30 * 60000;
  const iso = (t) => new Date(t).toISOString();
  const w = L.historyWindow("reset", now, 0, ws, re);
  assert.deepEqual([w.fromMs, w.toMs], [ws, re], "the whole week shows from its first minute");
  const doc = { week: { start: iso(ws), reset_at: iso(re), target_pct: 87 }, usage: { points: [] } };
  const g = L.chartGeometry(doc, w.fromMs, w.toMs);
  assert.deepEqual([g.used, g.dev, g.target], ["", "", "M0.0 100.0L1000.0 13.0"]);
  const usage = { used_pct: 0, target_pct: 87, week_start: iso(ws), reset_at: iso(re) };
  assert.equal(L.projection(usage, now, w.fromMs, w.toMs), null, "too early to project (as 'projects', under 5% of the week)");
  assert.equal(L.pace(usage, now).label, "on pace");
  assert.ok(Math.abs(L.nowPct(now, w.fromMs, w.toMs) - 100 / 336) < 1e-9, "now sits half an hour into the week");
});

test("history: cell levels, burn geometry (the reference's 0.52-pt rate), readout wording", () => {
  assert.deepEqual([0, 1, 9, 36, 64, 100].map((c) => L.heatLevel(c, 100)), ["l0", "l1", "l2", "l3", "l4", "l4"]);
  assert.equal(L.heatLevel(3, 0), "l0");
  const g = L.burnGeometry([0.5, 1.18, 0.2, 0.6], 60, 87);
  assert.equal(g.rate.toFixed(2), "0.52");
  assert.equal(g.peak, 1);
  assert.equal(g.above, 2);
  assert.equal(g.heights[1], 100);
  assert.equal(g.ratePct.toFixed(1), "43.9", "reference/history.html draws the rate at bottom 43.94%");
  assert.deepEqual([L.binWords(60), L.binWords(15), L.binsWords(60), L.binsWords(15), L.binsWords(1)], ["hour", "15 min", "hours", "bins", "bins"]);
  // the references' rates: 1 h 0.009, 6 h 0.043, 24 h 0.13, 7 d 0.52
  assert.deepEqual([1, 5, 15, 60].map((b) => L.formatRate(L.burnGeometry([], b, 87).rate)), ["0.009", "0.043", "0.13", "0.52"]);
  const doc = { from: "2026-10-08T12:18:00-04:00", bin_minutes: 60, week: { target_pct: 87 },
    usage: { burn_pts: [1.18], points: [{ t: "2026-10-08T13:00:00-04:00", used_pct: 4.2, source: "meter" }] },
    agents: [{ id: "vault", calls: [101] }, { id: "inspector", calls: [12] }, { id: "dragline", calls: [0] }] };
  const ro = L.historyReadout(doc, 0, -240);
  assert.equal(ro.range, "Thu 08 Oct 12:18–13:18");
  assert.equal(ro.peakText, "+1.18 pts (2.3× pace) · busiest vault, 101 calls");
  assert.equal(ro.hoverText, "used 4.2% at end · +1.18 pts (2.3× pace) · vault 101, inspector 12");
});

test("history: the chart breaks both lines at a reset and knows each week's target", () => {
  const R = Date.parse("2026-10-08T05:00:00-04:00"), from = R - 864e5, to = R + 864e5;
  const iso = (t) => new Date(t).toISOString();
  const doc = { week: { start: iso(R), reset_at: iso(R + 7 * 864e5), target_pct: 87 },
    usage: { points: [{ t: iso(from), used_pct: 80, source: "meter" }, { t: iso(R), used_pct: 86, source: "meter" },
      { t: iso(R), used_pct: 0, source: "reset" }, { t: iso(to - 1), used_pct: 13, source: "rate_limits" }] } };
  const g = L.chartGeometry(doc, from, to);
  assert.equal(g.used, "M0.0 20.0L500.0 14.0M500.0 100.0L1000.0 87.0");
  assert.equal(g.target, "M0.0 25.4L500.0 13.0M500.0 100.0L1000.0 87.6");
  assert.equal((g.dev.match(/Z/g) || []).length, 2);
  assert.deepEqual(g.resets.map((r) => r.pct), [50]);
  assert.equal(g.targetAt(R + 864e5).toFixed(1), "12.4");
  assert.equal(L.usageAt(L.pointsOf(doc), R + 1), 0);
  assert.equal(L.usageSources(doc), "readings: live rate limits 1 · meter 2");
  assert.equal(L.usageSources({ usage: { points: [] } }), "no readings in this span");
});

test("history: rows by section; a trade's share includes its types; type rows only when open; the shared maximum", () => {
  const doc = { usage: { used_pts: 10 }, share_basis: "calls",
    agents: [{ id: "vault", kind: "core", model: "Opus", calls: [5, 1], flags: ["", ""], usage_pts: 5 },
             { id: "pipeworks", kind: "trade", model: "Sonnet", calls: [1, 1], flags: ["", "wait"], usage_pts: 1 },
             { id: "x", kind: "weird", calls: [0, 0], flags: ["", ""], usage_pts: 0 }],
    specialists: [{ parent: "pipeworks", name: "a", runs: 2, calls: [9, 0], flags: ["", ""], usage_pts: 1 },
                  { parent: "pipeworks", name: "b", runs: 7, calls: [0, 1], flags: ["", ""], usage_pts: 2 }] };
  const shut = L.historyRows(doc, {});
  assert.deepEqual(shut.rows.map((r) => r.type === "section" ? "#" + r.title : r.name), ["#Core", "vault", "#Trades", "pipeworks", "#Other", "x"]);
  const p = shut.rows[3];
  assert.deepEqual([p.runs, p.types, p.share, p.open, p.total], [9, 2, 0.4, false, 2]);
  assert.equal(shut.max, 5);
  assert.equal(shut.basis, "calls");
  const open = L.historyRows(doc, { pipeworks: true });
  assert.deepEqual(open.rows.filter((r) => r.type === "spec").map((r) => r.name + "x" + r.runs + "@" + r.share), ["bx7@0.2", "ax2@0.1"]);
  assert.equal(open.max, 9, "an open type row counts toward the maximum");
});

test("v15 K9: History's 4 weeks and All, at daily bins; 4 weeks steps by 4 weeks", () => {
  const now = Date.parse("2026-11-20T12:00:00Z");
  assert.deepEqual(["4w", "all"].map((k) => [L.HISTORY_SPANS[k].label, L.HISTORY_SPANS[k].bin]), [["4 weeks", 1440], ["All", 1440]]);
  assert.deepEqual(L.HISTORY_SPAN_KEYS, ["1h", "6h", "24h", "7d", "reset", "4w", "all"]);
  const w = L.historyWindow("4w", now, 0);
  assert.deepEqual([w.toMs - w.fromMs, w.live], [28 * 864e5, true]);
  const back = L.historyWindow("4w", now, 1);
  assert.equal(back.toMs, now - 28 * 864e5);
  const all = L.historyWindow("all", now, 0, undefined, undefined, Date.parse("2026-09-01T00:00:00Z"));
  assert.deepEqual([all.fromMs, all.toMs, all.all], [Date.parse("2026-09-01T00:00:00Z"), now, true]);
  const labels = L.historyAxis("4w", w.fromMs, w.toMs, 0).map((x) => x.text);
  assert.ok(labels.length >= 4 && labels.length <= 8, "a label every few days: " + labels.join(","));
});
