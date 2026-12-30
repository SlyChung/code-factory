// Runs static/app.js against a minimal DOM stub and the sample snapshot. Not a browser: it proves the
// render code executes, writes the expected text and updates in place on the tick, not that it looks right.
// The page's clocks are injected: performance.now() is perf.t and the 1 s timer callback is captured, so a test
// advances time by hand. Date is poisoned (no-argument Date / Date.now throw) so any read of the browser's
// wall clock by logic.js or app.js fails the test.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const S = require("./_samples.js");   // the toy factory and its sample data (monitor/samples/)

const root = path.join(__dirname, "..");
// the sample as the collector would send it for the toy factory: with the factory block
const snapshot = Object.assign(S.load("fleet-monitor-handoff", "sample-snapshot.json"), { factory: S.factory() });
// the sample's design brief (its subject names the factory it was drawn for)
const BRIEF = snapshot.mail.find((m) => m.subject.startsWith("Design brief: ")).subject;
const rd = (f) => fs.readFileSync(path.join(root, "static", f), "utf8");
const VIEW_IDS = ["strips", "wall", "lanes", "history", "mail", "health", "board", "roadmap"];
// The board sample as the collector builds it (tools/board_sample.py), v11.
const boardSample = () => S.load("fleet-monitor-board", "sample-board.json");
const roadmapSample = () => S.load("fleet-monitor-board", "sample-roadmap.json");
const signoffSample = () => S.load("fleet-monitor-board", "sample-board-signoff.json");
// GET /api/runs/<id> for the sample's waiting request, with a right-to-left override in its block (W4).
const RUN_TEXT = "---\ntask: p1-t5-builders\nwo: none\nfrom: parcels\npurpose: run the ledger's load test, which needs root\ncwd: /srv/toy\n" +
  "user: root\nchanges: nothing\nundo: none\noutput: p1-t5-builders-load.txt\nnotify: inspector\n---\n\n```sh\nsudo echo load\u202etest\n```\n";
const runSample = (url) => ({ id: decodeURIComponent(url.slice("/api/runs/".length)), text: RUN_TEXT, fingerprint: "0123456789abcdef",
  names: { "202E": "RIGHT-TO-LEFT OVERRIDE" }, odd: 1, user: "root", root: true, sudo: true,
  commands: { run: "factory run 2026-10-28-parcels-t5-load-test", deny: 'factory deny 2026-10-28-parcels-t5-load-test "<reason>"' } });
// The mail health sample as tools/serve_sample.py serves it: full dates, no-record days as open: null.
function healthSample() {
  const d = S.load("fleet-monitor-mail-health", "sample-mail-health.json");
  const full = (x) => "2026-" + x;
  d.days.forEach((r) => { r.d = full(r.d); if (r.open === 0 && r.oldest === 0) { r.open = null; r.oldest = null; } });
  d.wos.forEach((w) => { w.a = full(w.a); w.b = full(w.b); });
  d.upgrades.forEach((u) => { u.d = full(u.d); });
  return Object.assign(d, { sample: true, recomputed_at: "2026-10-12T03:00:00-04:00" });
}

class Node_ {
  constructor(tag, ids) { this.tag = tag; this.ids = ids; this.children = []; this.parentNode = null; this.attrs = {}; this.className = ""; this.style = {};
    this.hidden = false; this._text = ""; this.listeners = {}; this.writes = 0;
    this.classList = { add: (c) => { if (!this.className.split(" ").includes(c)) this.className += " " + c; }, remove: (c) => { this.className = this.className.split(" ").filter((x) => x !== c).join(" "); } }; }
  // n.ins counts how often a node was put into a parent (a move counts again): a node left alone keeps its count.
  appendChild(n) { return this.insertBefore(n, null); }
  insertBefore(n, ref) {
    if (n.parentNode) n.parentNode.children.splice(n.parentNode.children.indexOf(n), 1);
    const i = ref ? this.children.indexOf(ref) : this.children.length;
    this.children.splice(i, 0, n); n.parentNode = this; n.ins = (n.ins || 0) + 1; return n;
  }
  get lastChild() { return this.children.length ? this.children[this.children.length - 1] : null; }
  removeChild(n) { this.children.splice(this.children.indexOf(n), 1); n.parentNode = null; return n; }
  get textContent() { return this.tag === "#text" ? this._text : this._text + this.children.map((c) => c.textContent).join(""); }
  set textContent(v) { this.writes++; this.children.forEach((c) => { c.parentNode = null; }); this.children = []; this._text = String(v); }
  setAttribute(k, v) { this.attrs[k] = String(v); if (k === "id") this.ids[v] = this; }
  getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; }
  removeAttribute(k) { delete this.attrs[k]; }
  addEventListener(t, f) { (this.listeners[t] = this.listeners[t] || []).push(f); }
  fire(t, ev) { (this.listeners[t] || []).forEach((f) => f(Object.assign({ target: this }, ev))); }
  scrollIntoView() { this.scrolled = (this.scrolled || 0) + 1; }
  getBoundingClientRect() { return { left: 0, top: 0, width: 1000, height: 100 }; }
  all(pred, out = []) { this.children.forEach((c) => { if (pred(c)) out.push(c); c.all(pred, out); }); return out; }
}

const POISON_DATE = `(function () {
  var D = Date;
  Date = function () { if (!arguments.length) throw new Error("browser clock read"); return new (Function.prototype.bind.apply(D, [null].concat([].slice.call(arguments))))(); };
  Date.parse = D.parse; Date.UTC = D.UTC; Date.now = function () { throw new Error("browser clock read"); };
})();`;

// A stand-in for EventSource: the test drives it with open() / error() / emit(). readyState follows the real values
// (0 connecting, 1 open, 2 closed).
class FakeEventSource {
  constructor(url) { this.url = url; this.readyState = 0; this.listeners = {}; FakeEventSource.all.push(this); }
  addEventListener(t, f) { (this.listeners[t] = this.listeners[t] || []).push(f); }
  open() { this.readyState = 1; if (this.onopen) this.onopen({}); }
  error(closed) { this.readyState = closed ? 2 : 0; if (this.onerror) this.onerror({}); }
  emit(name, data) { (this.listeners[name] || []).forEach((f) => f({ data: typeof data === "string" ? data : JSON.stringify(data) })); }
}

// opts: { mutate(snap), es: true to provide EventSource, reduced: matchMedia answer }
async function boot(mutate, opts) {
  opts = opts || {};
  const ids = {};
  const mk = (tag) => new Node_(tag, ids);
  const body = mk("body");
  for (const id of ["theme-toggle", "mail-badge", "clock-time", "conn", "mail-id", "body-mail", "body-strips", "body-wall", "body-lanes", "body-history", "body-health", "body-board", "body-roadmap", "main", "agent-note", "auth-notice", "alarm-banner"]) { const n = mk("x"); n.attrs.id = id; ids[id] = n; body.appendChild(n); }
  ids["auth-notice"].hidden = true;   // index.html ships it hidden
  ids["alarm-banner"].hidden = true;  // v17.3 (A2): and the alarm's banner
  ids["clock"] = mk("x"); ids["clock"].attrs.id = "clock";
  ids["clock"].appendChild(ids["clock-time"]); ids["clock"].appendChild(ids["conn"]);
  const tabs = VIEW_IDS.map((v) => { const t = mk("a"); t.attrs["data-view"] = v; return t; });
  const views = VIEW_IDS.map((v) => { const t = mk("section"); t.attrs["data-view"] = v; t.setAttribute("id", "view-" + v); t.hidden = true; return t; });
  const documentStub = {
    documentElement: mk("html"), title: "FLEET",
    getElementById: (id) => ids[id], createElement: mk, createElementNS: (ns, t) => { const n = mk(t); n.ns = ns; return n; },
    createTextNode: (t) => { const n = mk("#text"); n._text = String(t); return n; },
    querySelectorAll: (sel) => (sel === ".tab" ? tabs : sel === ".view" ? views : []),
  };
  const snap = JSON.parse(JSON.stringify(snapshot));
  if (mutate) mutate(snap);
  const perf = { t: 5000, now() { return this.t; } };
  const timers = [];   // setInterval callbacks
  const timeouts = []; // setTimeout callbacks: {id, f, due}; advance() runs them in order of due time
  let nextId = 1;
  const fetches = [];
  const posts = [];
  const sandbox = {
    document: documentStub, location: { hash: "hash" in opts ? opts.hash : "#/strips", host: opts.host, replace(h) { sandbox.replaced = h; } }, localStorage: opts.storage || { getItem: () => null, setItem() {} },
    addEventListener(t, f) { (sandbox.winListeners[t] = sandbox.winListeners[t] || []).push(f); }, winListeners: {}, setInterval(f, ms) { timers.push({ f, ms }); return timers.length; },
    setTimeout(f, ms) { const id = nextId++; timeouts.push({ id, f, due: perf.t + (ms || 0) }); return id; },
    clearTimeout(id) { const i = timeouts.findIndex((t) => t.id === id); if (i !== -1) timeouts.splice(i, 1); },
    console, performance: perf,
    fetch: (url, init) => { fetches.push(url); if (opts.answers && url === "/api/answers" && !init.method) return opts.answers(url, init); if (opts.work && url.startsWith("/api/work")) return opts.work(url, init); if (opts.snap && url === "/api/snapshot") return opts.snap(url, init); if (opts.history && url.startsWith("/api/history")) return opts.history(url, init); if (url.startsWith("/api/health")) return opts.health ? opts.health(url, init) : Promise.resolve({ ok: true, json: () => Promise.resolve(healthSample()) }); if (url.startsWith("/api/runs/")) return opts.runs ? opts.runs(url, init) : Promise.resolve({ ok: true, json: () => Promise.resolve(runSample(url)) }); if (url.startsWith("/api/roadmap")) return opts.roadmap ? opts.roadmap(url, init) : Promise.resolve({ ok: true, json: () => Promise.resolve(roadmapSample()) }); if (url.startsWith("/api/board")) return opts.board ? opts.board(url, init) : Promise.resolve({ ok: true, json: () => Promise.resolve(boardSample()) }); if (opts.get && url.startsWith("/api/mail/")) return opts.get(url, init); if (init && init.method === "POST") { posts.push({ url, init }); return opts.post ? opts.post(url, init) : Promise.reject(new Error("no POST handler")); } return Promise.resolve({ ok: true, json: () => Promise.resolve(JSON.parse(JSON.stringify(sandbox.nextSnap || snap))) }); },
  };
  if (opts.nav !== undefined) sandbox.navigator = opts.nav;
  if (opts.session) sandbox.sessionStorage = opts.session;           // v2.0.0 (part 5, K3): his unsent answers
  if (opts.es) { FakeEventSource.all = []; sandbox.EventSource = FakeEventSource; }
  if (opts.reduced !== undefined) sandbox.matchMedia = (q) => ({ matches: !!opts.reduced && /reduce/.test(q) });
  if (opts.width !== undefined) sandbox.innerWidth = opts.width;      // v17.5 (K3): the mail graph's list under 720 px
  sandbox.window = sandbox;
  vm.createContext(sandbox);
  vm.runInContext(POISON_DATE, sandbox);
  vm.runInContext(rd("logic.js"), sandbox);
  vm.runInContext(rd("halt-logic.js"), sandbox);     // V20 (H5): the halt, before the screens that show it
  vm.runInContext(rd("scale-logic.js"), sandbox);    // v17.11 (K2)
  vm.runInContext(rd("work-logic.js"), sandbox);     // v19.5 (K7): the page loads it before app.js
  vm.runInContext(rd("health-logic.js"), sandbox);
  vm.runInContext(rd("health.js"), sandbox);
  vm.runInContext(rd("board-logic.js"), sandbox);
  vm.runInContext(rd("board.js"), sandbox);
  vm.runInContext(rd("roadmap.js"), sandbox);
  vm.runInContext(rd("mailgraph-logic.js"), sandbox);
  vm.runInContext(rd("presence-logic.js"), sandbox);  // H-11: the poke's answer, as the page loads it before app.js
  vm.runInContext(rd("app.js"), sandbox);
  await new Promise((r) => setImmediate(r));
  await new Promise((r) => setImmediate(r));
  // Move the monotonic clock forward by sec: timeouts due on the way run at their own due time, in order, then the
  // 1 s interval callback runs once at the end (the page re-derives from the synced clock, so once is enough).
  const advance = (sec) => {
    const target = perf.t + sec * 1000;
    for (;;) {
      const due = timeouts.filter((t) => t.due <= target).sort((a, b) => a.due - b.due || a.id - b.id)[0];
      if (!due) break;
      timeouts.splice(timeouts.indexOf(due), 1);
      perf.t = Math.max(perf.t, due.due);
      due.f();
    }
    perf.t = target;
    timers.filter((t) => t.ms === 1000).forEach((t) => t.f());
  };
  const es = () => FakeEventSource.all[FakeEventSource.all.length - 1];
  const settle = async () => { for (let i = 0; i < 4; i++) await new Promise((r) => setImmediate(r)); };
  return { ids, documentStub, perf, timers, timeouts, advance, es, fetches, posts, sandbox, settle };
}
// v19.5 (K7): the page also reads GET /api/work once a snapshot is in; these count the snapshot's requests
const snapGets = (h) => h.fetches.filter((u) => u === "/api/snapshot");

const cls = (n, c) => n.all((x) => x.className.split(" ").includes(c));
const text = (n) => n.textContent.replace(/\s+/g, " ");
const rowsOf = (ids) => cls(ids["body-strips"], "row");
const nameOf = (r) => cls(r, "nm")[0].textContent;
const rowNamed = (ids, name) => rowsOf(ids).find((r) => nameOf(r) === name);
const ageOf = (ids, name) => cls(rowNamed(ids, name), "c-age")[0].textContent;
const cntText = (ids) => cls(ids["body-strips"], "cnt").map((c) => c.children[0].textContent).join(",");

test("app.js renders all three views from the sample without error", async () => {
  const { ids, documentStub } = await boot();

  // Strips
  const rows = rowsOf(ids);
  assert.equal(rows.length, 12);
  assert.equal(ageOf(ids, "orchestrator"), "waiting 6m 40s");
  assert.equal(ageOf(ids, "pdf_extract"), "stale 1m 34s");
  assert.equal(ageOf(ids, "trove"), "seen 2h 14m ago");
  assert.match(rowNamed(ids, "orchestrator").className, /s-waiting/);
  assert.match(rowNamed(ids, "pdf_extract").className, /s-stale/);
  assert.match(rowNamed(ids, "pdf_extract").className, /child/);
  assert.equal(cntText(ids), "7,1,2,1,1");
  assert.match(text(ids["body-strips"]), /2 trades · 3 live subagents/);
  assert.match(text(ids["body-strips"]), /3 unhandled · oldest 1h 12m/);
  assert.match(text(ids["body-strips"]), /pace now 14\.5% · target 87% · reset Thu 05:00 \(5d 19h\) · projects 95%/);
  assert.match(text(ids["body-strips"]), /\+1\.3 pts ahead of pace/);
  for (const v of ["body-strips", "body-wall", "body-lanes"]) {
    assert.equal(cls(ids[v], "slot").length, 0, "the reserved usage-graph slots are gone (History has the graphs)");
    assert.doesNotMatch(text(ids[v]), /RESERVED|Weekly consumption|Burn rate per hour/);
  }
  assert.equal(cls(ids["body-strips"], "msg").length, 3);

  // Wall
  const tiles = cls(ids["body-wall"], "tile");
  assert.equal(tiles.length, 12);
  assert.equal(cls(ids["body-wall"], "group").length, 2);
  assert.match(text(ids["body-wall"]), /Daemons & memory4 agents/);
  assert.match(text(ids["body-wall"]), /2 subagents/);
  assert.match(ids["body-wall"].all((n) => n.className === "ring")[0].style.background, /conic-gradient\(var\(--fg\) 0 15\.8%/);

  // Lanes
  const lanes = cls(ids["body-lanes"], "lane");
  assert.equal(lanes.length, 12);
  assert.equal(cls(ids["body-lanes"], "card").length, 2);
  assert.match(text(ids["body-lanes"]), /Waiting on you · 6m 40s/);
  assert.match(text(ids["body-lanes"]), /3 unhandled/);
  assert.equal(ids["body-lanes"].all((n) => n.className === "seg stale").length, 1);

  // Badge, title, and the top-bar clock showing the snapshot's own moment
  assert.equal(ids["mail-badge"].textContent, "3");
  assert.equal(ids["mail-badge"].hidden, false);
  assert.equal(documentStub.title, "(1·3) FLEET");
  assert.equal(ids["clock"].textContent, "Fri 09 Oct · 09:01:42 · live");
});

test("app.js, health.js, health-logic.js, board.js and board-logic.js never write data through innerHTML/outerHTML/insertAdjacentHTML/document.write", () => {
  for (const f of ["app.js", "health.js", "health-logic.js", "board.js", "board-logic.js", "roadmap.js"]) assert.doesNotMatch(rd(f), /innerHTML|outerHTML|insertAdjacentHTML|document\.write|eval\(|new Function/, f);
});

test("tick: one 1 s timer; the PACE tolerance constant lives at the top of app.js", () => {
  assert.match(rd("app.js").split("\n").slice(0, 12).join("\n"), /var PACE_TOLERANCE_PTS = 1\.0;/);
});

test("tick: clock and ages advance from snapshot.now plus elapsed monotonic time, not the browser clock", async () => {
  const { ids, timers, advance } = await boot();
  assert.equal(timers.filter((t) => t.ms === 1000).length, 1);
  advance(1);
  assert.equal(ids["clock"].textContent, "Fri 09 Oct · 09:01:43 · live");
  advance(9);
  assert.equal(ids["clock"].textContent, "Fri 09 Oct · 09:01:52 · live");
  assert.equal(ageOf(ids, "pdf_extract"), "stale 1m 44s");
  assert.equal(ageOf(ids, "orchestrator"), "waiting 6m 50s");
  assert.equal(ageOf(ids, "vault"), "13s ago");
  assert.equal(ageOf(ids, "trove"), "seen 2h 14m ago");
  assert.match(text(ids["body-lanes"]), /Waiting on you · 6m 50s/);
});

test("tick: only text changes; no row, tile, lane, section or timeline span is replaced", async () => {
  const { ids, advance } = await boot();
  const hosts = ["body-strips", "body-wall", "body-lanes"];
  const ident = () => ["row", "tile", "lane"].map((c, i) => cls(ids[hosts[i]], c));
  const before = ident();
  const rowKids = before[0].map((r) => r.children.slice());
  const segsHost = cls(ids["body-lanes"], "segs")[0];
  const segsBefore = segsHost.children.slice();
  const secHost = cls(ids["body-strips"], "secs")[0];
  const secWrites = secHost.writes;
  const ageNode = cls(rowNamed(ids, "pdf_extract"), "c-age")[0];
  const ageWrites = ageNode.writes;
  for (let i = 0; i < 5; i++) advance(1);
  const after = ident();
  before.forEach((list, k) => {
    assert.equal(after[k].length, 12);
    list.forEach((n, i) => assert.equal(after[k][i], n, "same node object"));
  });
  after[0].forEach((r, i) => r.children.forEach((c, j) => assert.equal(c, rowKids[i][j], "same child node")));
  assert.equal(secHost.writes, secWrites, "section host was not cleared and rebuilt");
  assert.equal(segsHost.children.length, segsBefore.length);
  segsBefore.forEach((n, i) => assert.equal(segsHost.children[i], n, "timeline spans reused"));
  assert.equal(ageOf(ids, "pdf_extract"), "stale 1m 39s");
  assert.equal(cls(rowNamed(ids, "pdf_extract"), "c-age")[0], ageNode);
  assert.ok(ageNode.writes > ageWrites);
});

test("tick: an age tick writes nothing but the age text (class, attributes, bars untouched)", async () => {
  const { ids, advance } = await boot();
  const row = rowNamed(ids, "orchestrator");
  const snapshotOf = () => JSON.stringify([row.className, row.attrs, cls(row, "t")[0].className, cls(row, "fill").map((f) => f.style), cls(row, "frac")[0].textContent]);
  const before = snapshotOf();
  advance(2);
  assert.equal(snapshotOf(), before);
  assert.equal(cls(row, "c-age")[0].textContent, "waiting 6m 42s");
});

test("tick: working agents go stale at the right second; counters (all three views) move and sum to 12", async () => {
  const { ids, documentStub, advance } = await boot();
  assert.equal(cntText(ids), "7,1,2,1,1");
  const seen = [];
  let elapsed = 0;
  for (const target of [30, 59, 61, 300]) {
    advance(target - elapsed); elapsed = target;
    const c = cntText(ids).split(",").map(Number);
    assert.equal(c.reduce((a, b) => a + b, 0), 12, "sum at +" + target);
    seen.push(target + ":" + c.join(","));
    assert.equal(cls(ids["body-wall"], "stat").map((x) => x.children[0].textContent).join(","), c.join(","));
    assert.equal(cls(ids["body-lanes"], "tally")[0].children.map((x) => x.children[1].textContent).join(","), c.join(","));
  }
  // +30 s: only pdf_extract. +59 s: vault, pipeworks, attachment_store and sandpit (3, 2, 5, 8 s old at snapshot) are past 60 s;
  // inspector (1 s), gmail_ingest and graph (0 s) are not. +61 s: all seven. +300 s: unchanged, waiting/idle/offline never go stale.
  assert.deepEqual(seen, ["30:7,1,2,1,1", "59:3,1,2,5,1", "61:0,1,2,8,1", "300:0,1,2,8,1"]);
  assert.match(rowNamed(ids, "vault").className, /s-stale/);
  assert.match(rowNamed(ids, "orchestrator").className, /s-waiting/);
  assert.match(rowNamed(ids, "parcels").className, /s-idle/);
  assert.match(rowNamed(ids, "trove").className, /s-offline/);
  assert.equal(documentStub.title, "(1·3) FLEET");
  assert.equal(ids["mail-badge"].textContent, "3");
});

test("tick: exactly 60 s is not stale, 61 s is; the row object is kept", async () => {
  const { ids, advance } = await boot((s) => { s.agents.find((a) => a.id === "inspector").last_update = s.now; });
  const row = rowNamed(ids, "inspector");
  assert.match(row.className, /s-working/);
  advance(60);
  assert.match(row.className, /s-working/);
  advance(1);
  assert.match(row.className, /s-stale/);
  assert.equal(rowNamed(ids, "inspector"), row);
  assert.equal(ageOf(ids, "inspector"), "stale 1m 01s");
});

test("tick: Mailbox amber threshold is strictly past 1 h and follows the synced clock", async () => {
  const { ids, advance } = await boot();
  const msgs = () => cls(ids["body-strips"], "msg");
  assert.deepEqual(msgs().map((a) => a.className), ["msg old", "msg", "msg"]);
  advance(38 * 60); // msg-0415 is now exactly 1 h old: not yet amber
  assert.deepEqual(msgs().map((a) => a.className), ["msg old", "msg", "msg"]);
  advance(1);
  assert.deepEqual(msgs().map((a) => a.className), ["msg old", "msg old", "msg"]);
  assert.match(text(ids["body-strips"]), /3 unhandled · oldest 1h 50m/);
});

test("tick: usage pace moves with the clock (tick position, label flips to on pace, footer)", async () => {
  const { ids, advance } = await boot();
  const pn = cls(ids["body-strips"], "pn")[0];
  const left0 = pn.style.left;
  assert.equal(left0.slice(0, 4), "14.5");
  assert.equal(cls(ids["body-strips"], "delta")[0].className, "delta bad");
  advance(3 * 3600); // pace_now rises about 0.52 pts/h, so +3 h puts the 15.8 used within 1 pt
  assert.notEqual(pn.style.left, left0);
  assert.equal(cls(ids["body-strips"], "delta")[0].textContent, "on pace");
  assert.equal(cls(ids["body-strips"], "delta")[0].className, "delta good");
  assert.match(text(ids["body-strips"]), /pace now 16\.\d% · target 87% · reset Thu 05:00 \(5d 16h\) · projects \d+%/);
  assert.match(text(ids["body-lanes"]), /on pace/);
});

test("tick: Lanes timeline window slides: positions shrink as time passes, spans are reused", async () => {
  const { ids, advance } = await boot();
  const orchSegs = () => cls(rowOfLane(ids, "orchestrator"), "seg");
  function rowOfLane(i, name) { return cls(i["body-lanes"], "lane").find((l) => cls(l, "nm")[0].textContent === name); }
  const first = orchSegs().map((s) => s.style.left + "/" + s.style.width);
  const nodes = orchSegs();
  advance(60);
  const second = orchSegs().map((s) => s.style.left + "/" + s.style.width);
  assert.notDeepEqual(first, second);
  orchSegs().forEach((n, i) => assert.equal(n, nodes[i]));
  assert.ok(parseFloat(second[1]) < parseFloat(first[1]), "the waiting segment's start moves left as the window slides");
});

// ---------------------------------------------------------------- Step 4: SSE, highlighting, subagents
const hasCls = (n, c) => n.className.split(" ").includes(c);
const flashed = (ids) => ["body-strips", "body-wall", "body-lanes"].flatMap((h) => ids[h].all((n) => /\bfl-/.test(n.className)));
const clone = (o) => JSON.parse(JSON.stringify(o));
const sample = (id) => clone(snapshot.agents.find((a) => a.id === id));
const subEvent = (over) => Object.assign(sample("pipeworks/gmail_ingest"),
  { id: "pipeworks/label_threads", name: "label_threads", state_since: "2026-10-09T09:01:45-04:00", last_update: "2026-10-09T09:01:45-04:00" }, over);

async function bootEs(opts) {
  const h = await boot(null, Object.assign({ es: true }, opts));
  h.es().open();
  return h;
}

test("sse: opens /events; an agent event changes only the changed cell, keeps node identity, flash ends on animationend", async () => {
  const h = await bootEs();
  assert.equal(h.es().url, "/events");
  const row = rowNamed(h.ids, "vault");
  const kids = row.children.slice(), ins = row.ins;
  const upd = sample("vault");
  upd.tool = "Bash";
  h.es().emit("agent", upd);
  assert.equal(rowNamed(h.ids, "vault"), row);
  assert.equal(row.ins, ins, "row not re-inserted");
  row.children.forEach((c, i) => assert.equal(c, kids[i]));
  const cells = cls(h.ids["body-strips"], "fl-cell");
  assert.equal(cells.length, 1);
  assert.equal(cells[0], cls(row, "c-tool")[0]);
  assert.equal(cells[0].textContent, "Bash");
  assert.equal(flashed(h.ids).filter((n) => /fl-row/.test(n.className)).length, 0, "no row flash for a tool change");
  cells[0].fire("animationend", { animationName: "flash-good" });
  assert.equal(hasCls(cells[0], "fl-cell"), false);
  h.advance(1); // an age tick afterwards flashes nothing new
  assert.equal(h.ids["body-strips"].all((n) => /\bfl-/.test(n.className)).length, 0);
});

test("sse: a missed animationend cannot leave the class stuck (safety timeout); a tick does not wipe a live flash", async () => {
  const h = await bootEs();
  const upd = sample("vault");
  upd.task.done += 1;
  h.es().emit("agent", upd);
  const cell = cls(rowNamed(h.ids, "vault"), "c-task")[0];
  assert.ok(hasCls(cell, "fl-cell"));
  h.advance(1);
  assert.ok(hasCls(cell, "fl-cell"), "still flashing after one tick (setCls keeps it)");
  h.advance(1);
  assert.equal(hasCls(cell, "fl-cell"), false);
});

test("sse: state change flashes the whole row once in the new colour; going stale on a tick flashes red once", async () => {
  const h = await bootEs();
  const insp = sample("inspector");
  insp.state = "waiting"; insp.state_since = insp.last_update;
  h.es().emit("agent", insp);
  const row = rowNamed(h.ids, "inspector");
  assert.ok(hasCls(row, "fl-row-waiting"));
  assert.match(row.className, /s-waiting/);
  row.fire("animationend", { animationName: "flash-wait" });
  assert.equal(hasCls(row, "fl-row-waiting"), false);
  const vault = rowNamed(h.ids, "vault");
  h.advance(70); // vault goes stale with no event
  assert.ok(hasCls(vault, "fl-row-stale"));
  vault.fire("animationend", { animationName: "flash-stale" });
  h.advance(10);
  assert.equal(hasCls(vault, "fl-row-stale"), false, "once, not on every tick");
});

test("sse: a subagent event inserts a nested row in all three views without reordering the others", async () => {
  const h = await bootEs();
  const before = rowsOf(h.ids).map((r) => [r, r.ins]);
  const tilesBefore = cls(h.ids["body-wall"], "tile").map((r) => [r, r.ins]);
  const lanesBefore = cls(h.ids["body-lanes"], "lane").map((r) => [r, r.ins]);
  h.es().emit("agent", subEvent());
  const rows = rowsOf(h.ids);
  assert.equal(rows.length, 13);
  before.forEach(([r, n]) => { assert.equal(r.ins, n); assert.ok(rows.includes(r)); });
  tilesBefore.forEach(([r, n]) => assert.equal(r.ins, n));
  lanesBefore.forEach(([r, n]) => assert.equal(r.ins, n));
  assert.deepEqual(rows.map(nameOf).slice(3, 9), ["pipeworks", "gmail_ingest", "attachment_store", "label_threads", "parcels", "pdf_extract"]);
  const nr = rowNamed(h.ids, "label_threads");
  assert.match(nr.className, /child/);
  assert.ok(hasCls(nr, "fl-row-new"));
  assert.equal(flashed(h.ids).filter((n) => hasCls(n, "fl-row-new")).length, 3, "one purple flash in each of Strips, Wall, Lanes");
  assert.match(text(h.ids["body-strips"]), /2 trades · 4 live subagents/);
  assert.match(text(h.ids["body-wall"]), /3 subagents/);
  assert.equal(cls(h.ids["body-lanes"], "lane").length, 13);
  assert.equal(cntText(h.ids), "8,1,2,1,1");
  // a state change of an old subagent does not move it
  const g = sample("pipeworks/gmail_ingest");
  g.state = "waiting"; g.state_since = "2026-10-09T09:01:50-04:00";
  h.es().emit("agent", g);
  assert.deepEqual(rowsOf(h.ids).map(nameOf).slice(4, 7), ["gmail_ingest", "attachment_store", "label_threads"]);
});

test("sse: agent_removed keeps the row 8 s (dimmed, age done), collapses, then removes it and the counts", async () => {
  const h = await bootEs();
  h.es().emit("agent", subEvent());
  const row = rowNamed(h.ids, "label_threads");
  h.es().emit("agent_removed", { id: "pipeworks/label_threads" });
  assert.ok(hasCls(row, "gone"));
  assert.equal(ageOf(h.ids, "label_threads"), "done");
  h.advance(7.9);
  assert.equal(rowsOf(h.ids).length, 13);
  assert.equal(hasCls(row, "collapsing"), false);
  assert.equal(cntText(h.ids), "8,1,2,1,1", "still counted while it lingers");
  h.advance(0.1);
  assert.ok(hasCls(row, "collapsing"), "collapse starts at 8 s");
  assert.equal(rowsOf(h.ids).length, 13);
  h.advance(0.3);
  assert.equal(rowsOf(h.ids).length, 12);
  assert.equal(row.parentNode, null, "node removed");
  assert.equal(cls(h.ids["body-wall"], "tile").length, 12);
  assert.equal(cls(h.ids["body-lanes"], "lane").length, 12);
  assert.equal(cntText(h.ids), "7,1,2,1,1", "leaves the counts after the collapse");
  assert.match(text(h.ids["body-strips"]), /2 trades · 3 live subagents/);
});

test("sse: tool_call adds a Lanes tick drawn fresh (class new) for 3 s, then settled", async () => {
  const h = await bootEs();
  const lane = () => cls(h.ids["body-lanes"], "lane").find((l) => cls(l, "nm")[0].textContent === "vault");
  const ticks = () => cls(lane(), "tick");
  const n0 = ticks().length;
  h.es().emit("tool_call", { id: "vault", t: "2026-10-09T09:01:42-04:00", tool: "Grep" });
  h.advance(0.1);
  assert.equal(ticks().length, n0 + 1);
  assert.equal(ticks().filter((t) => hasCls(t, "new")).length, 1);
  assert.equal(cls(rowNamed(h.ids, "vault"), "c-tool")[0].textContent, "Grep");
  h.advance(2.7);
  assert.equal(ticks().filter((t) => hasCls(t, "new")).length, 1);
  h.advance(0.4);
  assert.equal(ticks().filter((t) => hasCls(t, "new")).length, 0);
});

test("sse: usage and mail events update in place; an agent event with a newer last_update does not move the clock", async () => {
  const h = await bootEs();
  const upd = sample("vault");
  upd.last_update = "2026-10-09T09:05:00-04:00";
  h.es().emit("agent", upd);
  assert.equal(h.ids["clock"].textContent, "Fri 09 Oct · 09:01:42 · live");
  h.advance(3);
  assert.equal(h.ids["clock"].textContent, "Fri 09 Oct · 09:01:45 · live");
  const u = clone(snapshot.usage); u.used_pct = 40;
  h.es().emit("usage", u);
  assert.match(text(h.ids["body-strips"]), /40\.0%/);
  h.es().emit("mail", Object.assign({}, snapshot.mail[0], { id: "msg-9999" }));
  assert.equal(h.ids["mail-badge"].textContent, "4");
  assert.equal(h.documentStub.title, "(1·4) FLEET");
  assert.doesNotThrow(() => h.es().emit("agent", "{not json"));
});

test("sse: indicator walks live -> reconnecting… -> offline since -> live with a snapshot re-fetch", async () => {
  const h = await bootEs();
  const conn = () => h.ids["conn"].textContent;
  assert.equal(conn(), " · live");
  assert.equal(snapGets(h).length, 1);
  h.advance(10);
  h.es().error();
  h.advance(4.9);
  assert.equal(conn(), " · live");
  h.advance(0.1);
  assert.equal(conn(), " · reconnecting…");
  assert.equal(h.ids["main"].getAttribute("data-conn"), "reconnecting");
  h.advance(24.9);
  assert.equal(conn(), " · reconnecting…");
  h.advance(0.1);
  assert.equal(conn(), " · offline since 09:01:52");
  assert.equal(h.ids["conn"].className, "conn offline");
  assert.equal(h.ids["main"].getAttribute("data-conn"), "offline");
  assert.equal(h.ids["clock"].textContent, "Fri 09 Oct · 09:02:22 · offline since 09:01:52", "clock keeps running");
  h.es().error(); // a repeated error does not move the since-time
  assert.equal(conn(), " · offline since 09:01:52");
  h.sandbox.nextSnap = clone(Object.assign({}, snapshot, { now: "2026-10-09T09:10:00-04:00" }));
  h.es().open();
  assert.equal(conn(), " · live");
  assert.equal(h.ids["main"].getAttribute("data-conn"), "live");
  assert.equal(snapGets(h).length, 2, "snapshot re-fetched on open after a drop");
  await h.settle();
  assert.equal(h.ids["clock"].textContent, "Fri 09 Oct · 09:10:00 · live", "clock resynced to the new snapshot");
});

test("sse: a stream the browser closed (readyState CLOSED) is reopened after a delay", async () => {
  const h = await bootEs();
  const n = FakeEventSource.all.length;
  h.es().error(true);
  h.advance(3);
  assert.equal(FakeEventSource.all.length, n + 1);
});

test("sse: prefers-reduced-motion adds no animation classes", async () => {
  const h = await bootEs({ reduced: true });
  const upd = sample("vault");
  upd.tool = "Bash"; upd.task.done += 1; upd.state = "waiting";
  h.es().emit("agent", upd);
  h.es().emit("agent", subEvent());
  h.es().emit("tool_call", { id: "vault", t: "2026-10-09T09:01:43-04:00", tool: "Grep" });
  assert.equal(flashed(h.ids).length, 0);
  assert.equal(cls(h.ids["body-lanes"], "tick").filter((t) => hasCls(t, "new")).length, 0);
  assert.equal(cls(rowNamed(h.ids, "vault"), "c-tool")[0].textContent, "Grep");
});

// ---------------------------------------------------------------- Mail view (step 5)
const L = require("../static/logic.js");
L.configure(S.factory());
const items = (ids) => cls(ids["body-mail"], "item");
const itemId = (n) => cls(n, "subj")[0].textContent;
const sel = (ids) => items(ids).filter((n) => n.className.split(" ").includes("on"));
const note = (ids) => cls(ids["body-mail"], "note")[0];
const btn = (ids, label) => ids["body-mail"].all((n) => n.tag === "button" && n.textContent === label)[0];
const hashTo = async (h, hash) => { h.sandbox.location.hash = hash; (h.sandbox.winListeners.hashchange || []).forEach((f) => f()); await h.settle(); };
const okJson = (obj) => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(obj) });
const failJson = (status, obj) => Promise.resolve({ ok: false, status, json: () => Promise.resolve(obj) });
const clipboard = (mode) => { const w = []; return { w, nav: { clipboard: { writeText: (s) => { w.push(s); return mode === "reject" ? Promise.reject(new Error("denied")) : mode === "throw" ? (() => { throw new Error("x"); })() : Promise.resolve(); } } } }; };
const byId = (id) => snapshot.mail.find((m) => m.id === id);

test("collector mail: a message with tag '' and null from_kind/from_model renders without null text", async () => {
  const { ids } = await boot((s) => { s.mail.forEach((m) => { m.tag = ""; m.from_kind = null; m.from_model = null; }); });
  assert.doesNotMatch(text(ids["body-mail"]), /null|undefined/);
  assert.equal(items(ids).length, 3);
});

test("mail: list and viewer render from the sample", async () => {
  const { ids } = await boot();
  const body = ids["body-mail"];
  assert.match(text(body), /3 unhandled · oldest 1h 12m/);
  assert.equal(cls(body, "old")[0].textContent, "1h 12m");
  const fb = cls(body, "fbtn");
  assert.deepEqual(fb.map((n) => n.textContent), ["Unhandled 3", "All 5"]);
  assert.match(fb[0].className, /\bon\b/);
  assert.equal(fb[0].getAttribute("aria-pressed"), "true");
  assert.equal(items(ids).length, 3);
  assert.ok(items(ids).every((n) => n.tag === "button"));
  assert.deepEqual(items(ids).map(itemId), ["17 threads skipped on label mismatch", "PR #212: two blocking findings", BRIEF]);
  assert.match(items(ids)[2].className, /\bold\b/);
  assert.doesNotMatch(items(ids)[0].className, /\bold\b/);
  assert.equal(cls(items(ids)[2], "age")[0].textContent, "1h 12m");
  assert.equal(cls(items(ids)[0], "from")[0].textContent, "pipeworks › gmail_ingest");
  assert.equal(sel(ids).length, 1);
  assert.equal(itemId(sel(ids)[0]), "17 threads skipped on label mismatch"); // newest of the filter
  assert.equal(cls(body, "v-kicker")[0].textContent, "UNHANDLED · QUESTION");
  assert.match(cls(body, "v-kicker")[0].className, /\bopen\b/);
  assert.equal(cls(body, "v-title")[0].textContent, "17 threads skipped on label mismatch");
  assert.match(cls(body, "meta")[0].textContent, /^frompipeworks › gmail_ingest · subagent · HaikutoAmeliareceivedFri 09 Oct 08:57 · 4m agoidmsg-0418$/);
  assert.equal(cls(body, "empty")[0].hidden, true);
  assert.equal(cls(body, "vmsg")[0].hidden, false);
  assert.equal(note(ids).getAttribute("aria-live"), "polite");
  assert.equal(btn(ids, "Handled").tag, "button");
  assert.match(btn(ids, "Copy for Claude Design").className, /design/);
  assert.equal(cls(body, "payload")[0].tag, "details");
  assert.equal(cls(body, "payload")[0].all((n) => n.tag === "pre")[0].textContent, L.copyPayload(byId("msg-0418")));
  assert.equal(text(cls(body, "payload")[0].children[0]), "What Copy for Claude Design puts on the clipboard");
  assert.equal(cls(body, "body")[0].textContent.includes("17 of 980 threads"), true);
});

test("mail: the body is rendered as DOM nodes (headings, lists), not markup", async () => {
  const h = await boot();
  await hashTo(h, "#/mail/msg-0415");
  const b = cls(h.ids["body-mail"], "body")[0];
  assert.deepEqual(b.children.map((n) => n.tag), ["p", "h3", "ol", "h3", "p"]);
  assert.equal(b.children[1].textContent, "Blocking");
  assert.equal(b.children[2].children.length, 2);
});

test("mail: hostile Markdown shows as plain text, no script/img/a elements are created", async () => {
  const evil = "<script>alert(1)</script>\n\n[x](http://e) ![i](http://e/i.png)\n\n- <img src=x onerror=1>";
  const { ids } = await boot((s) => { s.mail[0].body_md = evil; });
  const b = cls(ids["body-mail"], "body")[0];
  assert.equal(b.all((n) => ["script", "img", "a", "iframe"].includes(n.tag)).length, 0);
  assert.match(b.textContent, /<script>alert\(1\)<\/script>/);
  assert.match(b.textContent, /\[x\]\(http:\/\/e\)/);
  assert.match(b.textContent, /<img src=x onerror=1>/);
});

test("mail: the All filter lists handled messages muted, with '· handled' on the tag", async () => {
  const { ids } = await boot();
  btn(ids, "All 5").fire("click");
  assert.equal(items(ids).length, 5);
  assert.deepEqual(items(ids).slice(3).map((n) => cls(n, "tag")[0].textContent), ["report · handled", "report · handled"]);
  assert.match(items(ids)[3].className, /\bdone\b/);
  assert.equal(cls(ids["body-mail"], "fbtn")[1].getAttribute("aria-pressed"), "true");
  assert.equal(itemId(sel(ids)[0]), "17 threads skipped on label mismatch"); // stays selected
  items(ids)[3].fire("click");
  assert.match(cls(ids["body-mail"], "v-kicker")[0].textContent, /^HANDLED · REPORT$/);
  assert.doesNotMatch(cls(ids["body-mail"], "v-kicker")[0].className, /\bopen\b/);
  assert.equal(btn(ids, "Mark unhandled").tag, "button");
  btn(ids, "Unhandled 3").fire("click"); // the selection (handled) is not in this filter: newest of the filter
  assert.equal(itemId(sel(ids)[0]), "17 threads skipped on label mismatch");
});

test("mail: #/mail/<id> selects that message; a handled id switches to All; #/mail resets to the newest", async () => {
  const h = await boot();
  await hashTo(h, "#/mail/msg-0412");
  assert.equal(cls(h.ids["body-mail"], "v-title")[0].textContent, BRIEF);
  assert.equal(cls(h.ids["body-mail"], "v-kicker")[0].textContent, "UNHANDLED · DESIGN BRIEF");
  assert.equal(itemId(sel(h.ids)[0]), BRIEF);
  await hashTo(h, "#/mail/msg-0409");
  assert.equal(items(h.ids).length, 5);
  assert.match(cls(h.ids["body-mail"], "v-kicker")[0].textContent, /^HANDLED/);
  await hashTo(h, "#/mail");
  assert.equal(cls(h.ids["body-mail"], "v-title")[0].textContent, "17 threads skipped on label mismatch");
  await hashTo(h, "#/mail/msg-nope");
  assert.equal(cls(h.ids["body-mail"], "v-title")[0].textContent, "17 threads skipped on label mismatch");
});

test("mail: clicking an item selects it and writes the hash", async () => {
  const h = await boot();
  h.sandbox.location.hash = "#/mail";
  items(h.ids)[1].fire("click");
  assert.equal(h.sandbox.location.hash, "#/mail/msg-0415");
  assert.equal(cls(h.ids["body-mail"], "v-title")[0].textContent, "PR #212: two blocking findings");
  assert.equal(items(h.ids)[1].getAttribute("aria-current"), "true");
  assert.equal(items(h.ids)[0].getAttribute("aria-current"), null);
});

test("mail: Handled is optimistic, POSTs {handled:true}, selects the next unhandled, and everything counts it", async () => {
  let release;
  const h = await boot(null, { post: (url, init) => new Promise((res) => { release = () => res({ ok: true, status: 200, json: () => Promise.resolve(Object.assign({}, byId("msg-0418"), { handled: true, handled_at: "2026-10-09T09:02:00-04:00" })) }); }) });
  const { ids, documentStub, posts } = h;
  btn(ids, "Handled").fire("click");
  // before the server answers
  assert.equal(posts.length, 1);
  assert.equal(posts[0].url, "/api/mail/msg-0418/handled");
  assert.equal(posts[0].init.method, "POST");
  assert.deepEqual(JSON.parse(posts[0].init.body), { handled: true });
  assert.equal(ids["mail-badge"].textContent, "2");
  assert.equal(documentStub.title, "(1·2) FLEET");
  assert.equal(items(ids).length, 2);
  assert.equal(cls(ids["body-mail"], "v-title")[0].textContent, "PR #212: two blocking findings");
  assert.match(text(ids["body-mail"]), /2 unhandled · oldest 1h 12m/);
  assert.match(text(ids["body-strips"]), /2 unhandled · oldest 1h 12m/);
  assert.match(text(ids["body-lanes"]), /2 unhandled/);
  btn(ids, "Handled").fire("click"); // a second click on the next message is its own request
  assert.equal(posts.length, 2);
  release();
  await h.settle();
  assert.equal(ids["mail-badge"].textContent, "1");
});

test("mail: marking handled under All keeps the selection and reads 'Mark unhandled'; a second click un-handles", async () => {
  const h = await boot(null, { post: (url, init) => okJson(Object.assign({}, byId("msg-0418"), JSON.parse(init.body), { handled_at: null })) });
  btn(h.ids, "All 5").fire("click");
  btn(h.ids, "Handled").fire("click");
  await h.settle();
  assert.equal(cls(h.ids["body-mail"], "v-title")[0].textContent, "17 threads skipped on label mismatch");
  assert.equal(h.ids["mail-badge"].textContent, "2");
  assert.equal(note(h.ids).textContent, "Copies title, sender and body as Markdown");
  btn(h.ids, "Mark unhandled").fire("click");
  assert.deepEqual(JSON.parse(h.posts[1].init.body), { handled: false });
  await h.settle();
  assert.equal(h.ids["mail-badge"].textContent, "3");
  assert.equal(btn(h.ids, "Handled").tag, "button");
});

test("mail: a failed POST (403 disabled) reverts the badge, list and selection and shows the error in red", async () => {
  const h = await boot(null, { post: () => failJson(403, { error: "handled POST is disabled" }) });
  btn(h.ids, "Handled").fire("click");
  assert.equal(h.ids["mail-badge"].textContent, "2"); // optimistic first
  await h.settle();
  assert.equal(h.ids["mail-badge"].textContent, "3");
  assert.equal(h.documentStub.title, "(1·3) FLEET");
  assert.equal(items(h.ids).length, 3);
  assert.equal(cls(h.ids["body-mail"], "v-title")[0].textContent, "17 threads skipped on label mismatch");
  assert.match(note(h.ids).textContent, /handled POST is disabled/);
  assert.match(note(h.ids).className, /\bfail\b/);
  assert.equal(btn(h.ids, "Handled").tag, "button");
});

test("mail: a network error reverts too", async () => {
  const h = await boot(null, { post: () => Promise.reject(new Error("offline")) });
  btn(h.ids, "Handled").fire("click");
  await h.settle();
  assert.equal(h.ids["mail-badge"].textContent, "3");
  assert.match(note(h.ids).textContent, /offline/);
  assert.match(note(h.ids).className, /\bfail\b/);
});

test("mail: Copy for Claude Design writes the exact payload, shows the purple note for 2.6 s", async () => {
  const c = clipboard("ok");
  const h = await boot(null, { nav: c.nav });
  btn(h.ids, "Copy for Claude Design").fire("click");
  await h.settle();
  const want = L.copyPayload(byId("msg-0418"));
  assert.deepEqual(c.w, [want]);
  assert.equal(note(h.ids).textContent, "Copied for Claude Design · Markdown, " + Array.from(want).length + " chars");
  assert.match(note(h.ids).className, /\bok\b/);
  h.advance(2.5);
  assert.match(note(h.ids).className, /\bok\b/);
  h.advance(0.2);
  assert.doesNotMatch(note(h.ids).className, /\bok\b/);
  assert.equal(note(h.ids).textContent, "Copies title, sender and body as Markdown");
});

test("mail: Copy text writes body_md only", async () => {
  const c = clipboard("ok");
  const h = await boot(null, { nav: c.nav });
  btn(h.ids, "Copy text").fire("click");
  await h.settle();
  assert.deepEqual(c.w, [byId("msg-0418").body_md]);
  assert.equal(note(h.ids).textContent, "Copied text · " + Array.from(byId("msg-0418").body_md).length + " chars");
});

test("mail: a rejecting, throwing or missing clipboard shows the red 'blocked' message; no execCommand", async () => {
  const blocked = "Clipboard blocked here. Open the preview below and select the text.";
  for (const [label, opts] of [["reject", { nav: clipboard("reject").nav }], ["throw", { nav: clipboard("throw").nav }], ["absent", {}], ["no writeText", { nav: { clipboard: {} } }]]) {
    for (const b of ["Copy for Claude Design", "Copy text"]) {
      const h = await boot(null, opts);
      btn(h.ids, b).fire("click");
      await h.settle();
      assert.equal(note(h.ids).textContent, blocked, label + " / " + b);
      assert.match(note(h.ids).className, /\bfail\b/, label);
    }
  }
  assert.doesNotMatch(rd("app.js"), /execCommand/);
});

test("mail: empty state when nothing is unhandled; badge hides, title drops the mail count", async () => {
  const h = await boot((s) => { s.mail.forEach((m) => { m.handled = true; }); });
  const body = h.ids["body-mail"];
  assert.equal(items(h.ids).length, 0);
  assert.equal(cls(body, "empty")[0].hidden, false);
  assert.equal(cls(body, "empty")[0].textContent, "Inbox clear. Nothing unhandled from the fleet.");
  assert.equal(cls(body, "vmsg")[0].hidden, true);
  assert.match(text(body), /0 unhandled/);
  assert.equal(h.ids["mail-badge"].hidden, true);
  assert.equal(h.documentStub.title, "(1·0) FLEET");
  btn(h.ids, "All 5").fire("click");
  assert.equal(items(h.ids).length, 5);
  assert.equal(cls(body, "empty")[0].hidden, true);
});

test("mail: marking the last unhandled message handled shows the empty state (and reverting brings it back)", async () => {
  const h = await boot((s) => { s.mail.forEach((m, i) => { m.handled = i !== 0; }); }, { post: () => failJson(500, { error: "boom" }) });
  assert.equal(items(h.ids).length, 1);
  btn(h.ids, "Handled").fire("click");
  assert.equal(cls(h.ids["body-mail"], "empty")[0].hidden, false);
  await h.settle();
  assert.equal(cls(h.ids["body-mail"], "empty")[0].hidden, true);
  assert.equal(items(h.ids).length, 1);
  assert.match(note(h.ids).textContent, /boom/);
});

test("mail: SSE mail events update the view in place and keep the selection", async () => {
  const h = await boot(null, { es: true });
  h.es().open();
  items(h.ids)[2].fire("click"); // msg-0412
  const keep = items(h.ids)[2];
  const incoming = Object.assign({}, byId("msg-0418"), { id: "msg-0500", subject: "Fresh one", received_at: "2026-10-09T09:01:30-04:00" });
  h.es().emit("mail", incoming);
  assert.equal(items(h.ids).length, 4);
  assert.equal(itemId(items(h.ids)[0]), "Fresh one");
  assert.equal(cls(h.ids["body-mail"], "v-title")[0].textContent, BRIEF);
  assert.equal(items(h.ids).includes(keep), true); // the node is the same one: updated in place
  assert.equal(h.ids["mail-badge"].textContent, "4");
  h.es().emit("mail", Object.assign({}, byId("msg-0412"), { handled: true, handled_at: "2026-10-09T09:02:00-04:00" }));
  assert.equal(cls(h.ids["body-mail"], "v-title")[0].textContent, BRIEF); // still shown
  assert.match(cls(h.ids["body-mail"], "v-kicker")[0].textContent, /^HANDLED/);
  assert.equal(h.ids["mail-badge"].textContent, "3");
  assert.equal(items(h.ids).length, 3);
});

test("mail: ages tick in place (list item and 'received ... ago')", async () => {
  const h = await boot();
  const age = cls(items(h.ids)[0], "age")[0];
  assert.equal(age.textContent, "4m");
  h.advance(120);
  assert.equal(age.textContent, "6m");
  assert.match(cls(h.ids["body-mail"], "meta")[0].textContent, /6m ago/);
});

test("mail: no innerHTML/execCommand in app.js (guarded elsewhere too) and the view has no external URLs", () => {
  assert.doesNotMatch(rd("app.js"), /innerHTML|execCommand/);
});

// ---- collector extensions: usage null, observed_at age, agent notice, unknown fields ----
const allText = (ids) => ["body-strips", "body-wall", "body-lanes"].map((k) => text(ids[k])).join(" | ");

test("collector: usage null shows 'usage unavailable: <reason>' in all views, no NaN anywhere, no throw on ticks", async () => {
  const { ids, advance } = await boot((s) => { s.usage = null; s.sources = { usage: { ok: false, error: "no meter file" } }; });
  for (let i = 0; i < 2; i++) {
    const t = allText(ids);
    assert.equal((t.match(/usage unavailable: no meter file/g) || []).length, 3);
    assert.doesNotMatch(t, /NaN|undefined|Infinity|projects|pace now/);
    advance(5);
  }
  assert.equal(cls(ids["body-strips"], "pn")[0].style.display, "none");
});

test("collector: usage null with no sources.usage still says unavailable", async () => {
  const { ids } = await boot((s) => { s.usage = null; });
  assert.match(text(ids["body-strips"]), /usage unavailable: no reading/);
});

test("collector: the header says whether a check or an agent's turn brought the reading (v21.6)", async () => {
  for (const [by, want] of [["check", /read 3m 12s ago by a check/], ["turn", /read 3m 12s ago by an agent's turn/]]) {
    const { ids } = await boot((s) => { s.usage.observed_at = "2026-10-09T08:58:30-04:00"; s.usage.read_by = by; });
    assert.match(text(ids["body-strips"]), want);
  }
});

test("collector: usage.observed_at gives 'read 3m 12s ago' from the synced clock and the tick advances it", async () => {
  const { ids, advance } = await boot((s) => { s.usage.observed_at = "2026-10-09T08:58:30-04:00"; });
  for (const k of ["body-strips", "body-wall", "body-lanes"]) assert.match(text(ids[k]), /read 3m 12s ago/, k);
  assert.match(text(ids["body-strips"]), /projects 95% · read 3m 12s ago/);
  advance(10);
  assert.match(text(ids["body-strips"]), /read 3m 22s ago/);
  advance(3600);
  assert.match(text(ids["body-lanes"]), /read 1h 03m ago/);
});

test("collector: the sample (no observed_at, no sources) shows no read age and no notice", async () => {
  const { ids } = await boot();
  assert.doesNotMatch(allText(ids), /read \d/);
  assert.equal(ids["agent-note"].hidden, true);
});

test("collector: empty agents with sources.agents.ok false shows the muted notice; agents arriving hides it", async () => {
  const { ids } = await boot((s) => { s.agents = []; s.sources = { agents: { ok: false, error: "no mod connected" } }; });
  assert.equal(ids["agent-note"].hidden, false);
  assert.equal(ids["agent-note"].textContent, "agent state: no mod connected");
  const h = await bootEs();
  h.es().emit("sources", { agents: { ok: false, error: "no mod connected" } });
  assert.equal(h.ids["agent-note"].hidden, true);           // the sample has agents: no notice
});

test("collector: unknown snapshot and SSE fields are ignored; usage null and sources events update the page", async () => {
  const h = await bootEs();
  h.es().emit("data_stack", { schema: 1 });                  // not subscribed: ignored
  h.es().emit("whatever", { x: 1 });
  assert.equal(cntText(h.ids), "7,1,2,1,1");
  h.es().emit("usage", Object.assign(clone(snapshot.usage), { observed_at: "2026-10-09T09:00:00-04:00", extra: 1 }));
  assert.match(text(h.ids["body-strips"]), /read 1m 42s ago/);
  h.es().emit("sources", { usage: { ok: false, error: "meter file malformed (not valid JSON)" } });
  h.es().emit("usage", null);
  assert.match(text(h.ids["body-strips"]), /usage unavailable: meter file malformed \(not valid JSON\)/);
  assert.doesNotMatch(allText(h.ids), /NaN|undefined/);
  h.es().emit("usage", clone(snapshot.usage));
  assert.match(text(h.ids["body-strips"]), /pace now 14\.5%/);
  assert.equal(cntText(h.ids), "7,1,2,1,1");
});

// ---- truncated bodies: the full text is fetched once on selection ----
const TRUNC_BODY = "## Findings\n\nFIRST PART\n\n[truncated: full text on demand]";
const FULL_BODY = "## Findings\n\nFIRST PART\n\nSECOND PART AFTER THE CUT";
const truncate = (s) => { const m = s.mail.find((x) => x.id === "msg-0418"); m.body_md = TRUNC_BODY; m.body_truncated = true; };
const mailGets = (h) => h.fetches.filter((u) => u.startsWith("/api/mail/"));
const pendingGet = () => { const q = []; return { q, get: (url) => new Promise((res, rej) => q.push({ url, ok: (b) => res({ ok: true, status: 200, json: () => Promise.resolve(b) }), status: (c) => res({ ok: false, status: c, json: () => Promise.resolve({}) }), fail: () => rej(new Error("net")) })) }; };

test("collector mail: a truncated message shows Loading, fetches /api/mail/{id} once, then swaps in the full text", async () => {
  const p = pendingGet();
  const h = await boot(truncate, { get: p.get });
  assert.deepEqual(mailGets(h), ["/api/mail/msg-0418"]);
  assert.match(text(h.ids["body-mail"]), /Loading full text…/);
  assert.match(text(h.ids["body-mail"]), /FIRST PART/);                 // the truncated text is shown at once
  assert.doesNotMatch(text(h.ids["body-mail"]), /SECOND PART/);
  h.advance(3); h.advance(3);
  assert.equal(mailGets(h).length, 1);                                  // ticks do not refetch
  p.q[0].ok(Object.assign({}, byId("msg-0418"), { body_md: FULL_BODY, body_truncated: false }));
  await h.settle();
  assert.match(text(h.ids["body-mail"]), /SECOND PART AFTER THE CUT/);
  assert.doesNotMatch(text(h.ids["body-mail"]), /Loading full text|Full text unavailable/);
  h.advance(5);
  assert.equal(mailGets(h).length, 1);                                  // cached in memory
  await hashTo(h, "#/mail/msg-0417"); await hashTo(h, "#/mail/msg-0418");
  assert.equal(mailGets(h).length, 1);
});

test("collector mail: a failed or non-200 fetch shows 'Full text unavailable' and is not retried", async () => {
  for (const how of ["fail", "status"]) {
    const p = pendingGet();
    const h = await boot(truncate, { get: p.get });
    if (how === "fail") p.q[0].fail(); else p.q[0].status(404);
    await h.settle();
    assert.match(text(h.ids["body-mail"]), /Full text unavailable/);
    assert.match(text(h.ids["body-mail"]), /FIRST PART/);
    h.advance(5);
    assert.equal(mailGets(h).length, 1, how);
  }
});

test("collector mail: Copy buttons copy the full text once loaded, the truncated text with a note before", async () => {
  const p = pendingGet();
  const c = clipboard("ok");
  const h = await boot(truncate, { get: p.get, nav: c.nav });
  btn(h.ids, "Copy text").fire("click");
  await h.settle();
  assert.deepEqual(c.w, [TRUNC_BODY]);
  assert.match(note(h.ids).textContent, /truncated, full text not loaded/);
  p.q[0].ok(Object.assign({}, byId("msg-0418"), { body_md: FULL_BODY, body_truncated: false }));
  await h.settle();
  btn(h.ids, "Copy text").fire("click");
  btn(h.ids, "Copy for Claude Design").fire("click");
  await h.settle();
  assert.equal(c.w[1], FULL_BODY);
  assert.ok(c.w[2].endsWith(FULL_BODY) && c.w[2].startsWith("# "));
  assert.doesNotMatch(note(h.ids).textContent, /truncated/);
});

test("collector mail: messages without body_truncated (the sample) never fetch", async () => {
  const p = pendingGet();
  const h = await boot(null, { get: p.get });
  h.advance(2);
  assert.deepEqual(mailGets(h), []);
  assert.doesNotMatch(text(h.ids["body-mail"]), /Loading full text/);
});

test("collector: a task with total 0 (a subagent) shows no 0/0 fraction", async () => {
  const { ids } = await boot((s) => { s.agents.find((a) => a.id === "vault").task = { title: "T", done: 0, total: 0 }; });
  assert.equal(cls(rowNamed(ids, "vault"), "frac")[0].textContent, "");
});

// ---------------------------------------------------------------- sign-in notice (collector token + cookie)
const SIGNIN_NOTICE = /^Not signed in\. Open the login link the collector printed \(open http:\/\/localhost:8765\/login#…\)\.$/;
const status401 = () => Promise.resolve({ ok: false, status: 401, json: () => Promise.resolve({ error: "unauthorized" }) });

test("401 on the first snapshot: a muted notice replaces the board, no error text, no stream, no retry loop", async () => {
  const h = await bootEs({ snap: status401, host: "localhost:8765" });
  assert.equal(h.ids["auth-notice"].hidden, false, "notice shown");
  assert.match(text(h.ids["auth-notice"]), SIGNIN_NOTICE);
  assert.equal(h.ids["main"].getAttribute("data-auth"), "required", "views hidden by css on this attribute");
  assert.equal(cls(h.ids["body-strips"], "err").length, 0, "not the generic load error");
  assert.equal(rowsOf(h.ids).length, 0);
  assert.equal(FakeEventSource.all.length, 1);
  h.es().error(true);      // EventSource cannot read the 401: it just fails and closes
  h.advance(3);
  h.advance(30);
  await h.settle();
  assert.equal(FakeEventSource.all.length, 1, "no new EventSource after the 401");
  assert.equal(snapGets(h).length, 1, "no further snapshot requests");
  assert.equal(h.timeouts.length, 0, "no retry timer pending");
});

test("without a known host the notice shows the PORT placeholder", async () => {
  const h = await bootEs({ snap: status401 });
  assert.match(text(h.ids["auth-notice"]), /^Not signed in\. Open the login link the collector printed \(open http:\/\/localhost:PORT\/login#…\)\.$/);
});

test("a closed stream whose probe snapshot answers 401 (the collector restarted with a new token) shows the notice and stops", async () => {
  let deny = false;
  const h = await bootEs({ snap: () => (deny ? status401() : okJson(clone(snapshot))) });
  assert.equal(h.ids["auth-notice"].hidden, true, "signed in: no notice");
  h.es().error(true);
  deny = true;
  h.advance(3);                       // the retry opens a stream and probes the snapshot
  await h.settle();
  assert.equal(h.ids["auth-notice"].hidden, false);
  assert.match(text(h.ids["auth-notice"]), /^Not signed in\./);
  const n = FakeEventSource.all.length, f = h.fetches.length;
  h.es().error(true);
  h.advance(60);
  await h.settle();
  assert.equal(FakeEventSource.all.length, n);
  assert.equal(h.fetches.length, f);
});

test("the re-fetch after a stream drop answering 401 shows the notice and does not retry", async () => {
  let deny = false;
  const h = await bootEs({ snap: () => (deny ? status401() : okJson(clone(snapshot))) });
  h.es().error();
  h.advance(10);
  deny = true;
  h.es().open();                      // reconnected: the page re-fetches the snapshot
  await h.settle();
  assert.equal(h.ids["auth-notice"].hidden, false);
  const f = h.fetches.length;
  h.advance(60);
  await h.settle();
  assert.equal(h.fetches.length, f, "no retry loop");
});

test("signed in (or against the sample server, which has no token): no notice, the board renders", async () => {
  const h = await bootEs();
  assert.equal(h.ids["auth-notice"].hidden, true);
  assert.equal(h.ids["main"].getAttribute("data-auth"), null);
  assert.equal(rowsOf(h.ids).length, 12);
});

test("a non-401 failure still shows the generic load error, not the sign-in notice", async () => {
  const h = await bootEs({ snap: () => failJson(500, {}) });
  assert.equal(h.ids["auth-notice"].hidden, true);
  assert.match(text(h.ids["body-strips"]), /Could not load the snapshot/);
});

test("stage 1: a working agent running one long tool reads 'running <tool> <age>' in all three views, never stale", async () => {
  const h = await bootEs();
  const base = Date.parse(snapshot.now);
  const iso = (ms) => new Date(ms).toISOString().replace(".000Z", "Z");
  const upd = sample("vault");
  upd.last_update = iso(base - 30000);
  upd.tool = "Bash";
  upd.tool_running = { tool: "Bash", since: iso(base - 31000), calls: 1 };
  h.es().emit("agent", upd);
  h.advance(40);                                   // 70 s silent: would be stale without the call in flight
  assert.equal(ageOf(h.ids, "vault"), "running Bash\n1m 11s");   // Strips: two lines in the narrow Updated column
  assert.equal(cls(rowNamed(h.ids, "vault"), "c-age")[0].className, "c-age run");
  assert.match(rowNamed(h.ids, "vault").className, /s-working/);
  const tile = cls(h.ids["body-wall"], "tile").find((t) => cls(t, "t-name")[0].textContent === "vault");
  assert.equal(cls(tile, "age")[0].textContent, "running Bash 1m 11s");
  const lane = cls(h.ids["body-lanes"], "lane").find((l) => cls(l, "nm")[0].textContent === "vault");
  assert.equal(cls(lane, "age")[0].textContent, "running Bash 1m 11s");
  assert.equal(cls(lane, "tool")[0].textContent, "", "the tool is named once, in the running label");
  // the call ends: a fresh agent event without tool_running; silence after that is stale again after 60 s
  const done = sample("vault");
  done.last_update = iso(base + 40000); done.tool = "Bash"; done.tool_running = null;
  h.es().emit("agent", done);
  assert.equal(ageOf(h.ids, "vault"), "0s ago");
  assert.equal(cls(rowNamed(h.ids, "vault"), "c-age")[0].className, "c-age");
  h.advance(61);
  assert.equal(ageOf(h.ids, "vault"), "stale 1m 01s");
});

test("stage 2: Lanes shows 'tokens / limit' per agent, red with the percentage at >= 70, nothing without a limit", async () => {
  const h = await bootEs();
  const lane = (n) => cls(h.ids["body-lanes"], "lane").find((l) => cls(l, "nm")[0].textContent === n);
  const tok = (n) => cls(lane(n), "tok")[0];
  assert.equal(tok("vault").textContent, "", "the sample carries no limit: no token text");
  const v = sample("vault");
  Object.assign(v, { context_pct: 64, context_tokens: 256000, context_limit: 400000, context_limit_kind: "compaction" });
  h.es().emit("agent", v);
  assert.equal(tok("vault").textContent, "256k / 400k");
  assert.equal(tok("vault").className, "tok");
  assert.equal(tok("vault").getAttribute("title"), "Compaction limit");
  const p = sample("parcels/pdf_extract");
  Object.assign(p, { context_pct: 71, context_tokens: 284000, context_limit: 400000, context_limit_kind: "compaction" });
  h.es().emit("agent", p);
  assert.equal(tok("pdf_extract").textContent, "284k / 400k");
  assert.equal(tok("pdf_extract").className, "tok hot");
  const t = sample("trove");
  Object.assign(t, { context_pct: null, context_tokens: null, context_limit: 500000, context_limit_kind: "compaction" });
  h.es().emit("agent", t);
  assert.equal(tok("trove").textContent, "— / 500k");
  assert.match(text(cls(lane("trove"), "ctx")[0]), /^ctx—— \/ 500k$/, "percentage — then — / 500k");
  const g = sample("graph");
  Object.assign(g, { context_pct: 9, context_tokens: 88000, context_limit: 1000000, context_limit_kind: "window" });
  h.es().emit("agent", g);
  assert.equal(tok("graph").textContent, "88k / 1.0M window");
  assert.equal(tok("graph").className, "tok win");
});


// ---- Stage 3: Lanes spans and /api/history ----
const BASE = Date.parse(snapshot.now);
const isoMs = (t) => new Date(t).toISOString().replace(".000Z", "Z");
// A /api/history answer for [to - n*bin, to): vault busy in bin 1 (12 calls, the busiest), orchestrator waiting in the
// last bin, gmail_ingest live since the last two bins.
function histDoc(url, binMin, n) {
  const q = new URL("http://x" + url).searchParams;
  const to = Math.ceil(Date.parse(q.get("to")) / 60000) * 60000, size = binMin * 60000, from = to - n * size;
  const zeros = () => new Array(n).fill(0), blanks = () => new Array(n).fill("");
  const vault = zeros(); vault[1] = 12; vault[n - 1] = 3;
  const orch = zeros(); orch[n - 2] = 4; const of = blanks(); of[n - 1] = "wait";
  const sub = zeros(); sub[n - 1] = 2;
  return { from: isoMs(from), to: isoMs(to), now: snapshot.now, bin_minutes: binMin,
    bins: Array.from({ length: n }, (_, i) => isoMs(from + i * size)), week: null, usage: null,
    agents: [{ id: "vault", kind: "core", model: "Opus", calls: vault, flags: blanks(), weighted_tokens: 0,
               segments: [{ state: "working", from: isoMs(from), to: null }] },
             { id: "orchestrator", kind: "core", model: "Opus", calls: orch, flags: of, weighted_tokens: 0,
               segments: [{ state: "waiting", from: isoMs(to - size), to: null }] }],
    specialists: [], live: [{ id: "pipeworks/gmail_ingest", parent: "pipeworks", name: "gmail_ingest", since: isoMs(to - 2 * size),
                              calls: sub, flags: blanks(), segments: [] }] };
}
const respond = (doc) => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(doc) });
const laneOf = (ids, n) => cls(ids["body-lanes"], "lane").find((l) => cls(l, "nm")[0].textContent === n);
const spanBtn = (ids, label) => ids["body-lanes"].all((n) => n.tag === "button" && n.textContent === label)[0];
const memStore = (init) => { const m = Object.assign({}, init); return { m, getItem: (k) => (k in m ? m[k] : null), setItem: (k, v) => { m[k] = String(v); } }; };

test("stage 3: 15 m is the default span: ticks, the 15 m labels and gridlines, no history read", async () => {
  const h = await bootEs();
  assert.equal(spanBtn(h.ids, "15 m").getAttribute("aria-pressed"), "true");
  for (const k of ["1 h", "6 h", "24 h"]) assert.equal(spanBtn(h.ids, k).getAttribute("aria-pressed"), "false");
  assert.equal(h.fetches.filter((u) => u.startsWith("/api/history")).length, 0);
  assert.match(text(cls(h.ids["body-lanes"], "legend")[0]), /^one tick per tool callwaiting on youstaleowed a reply: you · others · loop$/);
  assert.deepEqual(cls(h.ids["body-lanes"], "lbls")[0].children.map((c) => c.textContent), ["\u221215m", "\u221210m", "\u22125m"]);
  const v = laneOf(h.ids, "vault");
  assert.equal(cls(v, "grid-v").length, 3);
  assert.ok(cls(v, "tick").length > 0);
  assert.equal(cls(v, "bin").length, 0);
});

test("stage 3: choosing 24 h reads /api/history at 15 min, draws bars scaled to the busiest bin of all lanes, remembers it", async () => {
  const store = memStore();
  let asked = null;
  const h = await bootEs({ storage: store, history: (url) => { asked = url; return respond(histDoc(url, 15, 96)); } });
  spanBtn(h.ids, "24 h").fire("click");
  await h.settle();
  const q = new URL("http://x" + asked).searchParams;
  assert.equal(q.get("bin"), "15");
  assert.equal(Date.parse(q.get("to")) - Date.parse(q.get("from")), 24 * 3600e3);
  assert.equal(q.get("to"), "2026-10-09T09:01:42-04:00", "the page's own synced clock, at the snapshot's offset");
  assert.equal(store.m["fleet.lanesSpan"], "24h");
  assert.equal(spanBtn(h.ids, "24 h").getAttribute("aria-pressed"), "true");
  assert.equal(spanBtn(h.ids, "24 h").className, "on");
  assert.match(text(cls(h.ids["body-lanes"], "legend")[0]), /tool calls per 15 min · height √ scaled, shared across lanes · busiest bar 12/);
  const v = laneOf(h.ids, "vault");
  assert.match(cls(v, "track-l")[0].className, /binned/);
  const bars = cls(v, "bin");
  assert.equal(bars.length, 2);
  assert.equal(bars[0].style.height, "26px", "2 + round(sqrt(12/12) x 24)");
  assert.equal(bars[0].className, "bin peak");
  assert.equal(bars[1].style.height, (2 + Math.round(Math.sqrt(3 / 12) * 24)) + "px");
  assert.equal(bars[0].style.width, "calc(1.04% - 1px)");
  assert.equal(bars[0].style.left, "1.04%");
  assert.equal(cls(v, "tick").length, 0, "no raw ticks above 15 m");
  assert.ok(cls(v, "seg").some((s) => s.className === "seg workbase"), "working shows as a base line");
  const o = laneOf(h.ids, "orchestrator");
  const wait = cls(o, "seg").filter((s) => s.className === "seg waiting");
  assert.ok(wait.length >= 1);
  assert.match(wait[0].style.width, /^max\(3px, /, "never narrower than 3 px");
  // a live subagent's lane starts at its spawn: only its own bins
  assert.equal(cls(laneOf(h.ids, "gmail_ingest"), "bin").length, 1);
  // the axis: clock labels every 3 h, a midnight with its day
  const labels = cls(h.ids["body-lanes"], "lbls")[0].children.map((c) => c.textContent);
  assert.deepEqual(labels, ["12:00", "15:00", "18:00", "21:00", "Fri 00:00", "03:00", "06:00"]);
  assert.equal(cls(v, "grid-v").length, labels.length);
});

test("stage 3: the span is restored from storage; a live tool_call grows the current bar silently; the window slides", async () => {
  const h = await bootEs({ storage: memStore({ "fleet.lanesSpan": "1h" }), history: (url) => respond(histDoc(url, 1, 60)) });
  await h.settle();
  assert.equal(spanBtn(h.ids, "1 h").getAttribute("aria-pressed"), "true");
  const v = () => laneOf(h.ids, "vault");
  const lastBar = () => cls(v(), "bin").slice(-1)[0];
  assert.equal(lastBar().style.height, (2 + Math.round(Math.sqrt(3 / 12) * 24)) + "px");
  h.es().emit("tool_call", { id: "vault", t: snapshot.now, tool: "Bash" });
  assert.equal(lastBar().style.height, (2 + Math.round(Math.sqrt(4 / 12) * 24)) + "px", "3 -> 4 calls");
  assert.equal(flashed(h.ids).filter((n) => /\bbin\b/.test(n.className)).length, 0, "no flash on a bar");
  const left0 = cls(v(), "bin")[0].style.left;
  h.advance(61);                                   // past the window's end: one bin to the left
  assert.notEqual(cls(v(), "bin")[0].style.left, left0);
  assert.equal(cls(v(), "bin")[0].style.left, "0%", "bin 1 of 60 is now bin 0");
});

test("stage 3: the history is read again after 5 minutes; a failure says so and keeps the lanes; 15 m reads nothing", async () => {
  let n = 0, fail = false;
  const h = await bootEs({ storage: memStore({ "fleet.lanesSpan": "6h" }),
    history: (url) => { n++; return fail ? Promise.resolve({ ok: false, status: 503, json: () => Promise.resolve({ error: "history is off" }) }) : respond(histDoc(url, 5, 72)); } });
  await h.settle();
  assert.equal(n, 1);
  h.advance(299); await h.settle();
  assert.equal(n, 1);
  fail = true;
  h.advance(2); await h.settle();
  assert.equal(n, 2);
  assert.match(text(cls(h.ids["body-lanes"], "legend")[0]), /history unavailable: history is off/);
  assert.equal(cls(h.ids["body-lanes"], "lane").length, 12, "the lanes stay");
  assert.equal(cls(laneOf(h.ids, "vault"), "bin").length, 0);
  fail = false;
  spanBtn(h.ids, "15 m").fire("click");
  assert.equal(cls(laneOf(h.ids, "vault"), "bin").length, 0);
  assert.ok(cls(laneOf(h.ids, "vault"), "tick").length > 0, "back to ticks");
  assert.equal(n, 2, "15 m reads nothing");
});


// ---- Stage 4: History ----
// The snapshot moved to the history sample's moment (Sun 11 Oct 19:18:04, 47.9 %), as serve_sample --moment history.
const atHistoryMoment = (s) => {
  s.now = "2026-10-11T19:18:04-04:00";
  s.usage = { used_pct: 47.9, target_pct: 87, week_start: "2026-10-08T05:00:00-04:00", reset_at: "2026-10-15T05:00:00-04:00",
    burn_pct_per_h_3h: 0.62, series_hourly: [], observed_at: "2026-10-11T19:18:00-04:00", source: "meter" };
};
// A /api/history answer: 7 d at 60 min (168 bins) across the Thu 08 Oct 05:00 reset, readings from the meter until the
// reset and from the live rate limits after it; vault busiest; pipeworks with two specialist types.
function weekDoc(url) {
  const q = new URL("http://x" + url).searchParams, bin = +q.get("bin");
  const size = bin * 60000, reqTo = Date.parse(q.get("to"));   // as history_store.query: whole minutes, bins by span
  // v15 (K9): from=all starts at the first record kept, as the collector does: here, 30 days before `to`
  const reqFrom = q.get("from") === "all" ? reqTo - 30 * 864e5 : Date.parse(q.get("from"));
  const n = Math.max(1, Math.ceil((reqTo - reqFrom) / size - 1e-9));
  const to = Math.ceil(reqTo / 60000 - 1e-9) * 60000, from = to - n * size;
  const R = Date.parse("2026-10-08T05:00:00-04:00");
  const z = () => new Array(n).fill(0), e = () => new Array(n).fill("");
  const pts = [];
  for (let t = from; t < to; t += 3600000) {
    pts.push(t < R ? { t: isoMs(t), used_pct: Math.min(86, 40 + (t - from) / 3600000 * 0.5), source: "meter" }
      : { t: isoMs(t), used_pct: (t - R) / 3600000 * 0.56, source: "rate_limits" });
    if (t < R && t + 3600000 > R) { pts.push({ t: isoMs(R), used_pct: 86, source: "meter" }, { t: isoMs(R), used_pct: 0, source: "reset" }); }
  }
  const burn = z().map((_, i) => 0.3 + (i % 7) * 0.1); burn[80] = 1.18;
  const vault = z().map((_, i) => (i % 3) * 10); vault[80] = 101;
  const orch = z().map((_, i) => (i % 5)); const of = e(); of[10] = "wait"; of[11] = "wait";
  const pipe = z().map(() => 5); const trunkC = z(); const tf = e(); tf[n - 1] = "off";
  return { from: isoMs(from), to: isoMs(to), now: "2026-10-11T19:18:04-04:00", bin_minutes: bin,
    bins: Array.from({ length: n }, (_, i) => isoMs(from + i * size)), retention_days: 8, share_basis: "tokens",
    week: { start: "2026-10-08T05:00:00-04:00", reset_at: "2026-10-15T05:00:00-04:00", target_pct: 87 },
    usage: { points: pts, burn_pts: burn, burn_pct_per_h_3h: 0.6, used_pts: 90.1 },
    agents: [{ id: "vault", kind: "core", model: "Opus", calls: vault, flags: e(), usage_pts: 48, segments: [] },
             { id: "orchestrator", kind: "core", model: "Opus", calls: orch, flags: of, usage_pts: 22.3, segments: [] },
             { id: "pipeworks", kind: "trade", model: "Sonnet", calls: pipe, flags: e(), usage_pts: 3, segments: [] },
             { id: "trove", kind: "memory", model: "Sonnet", calls: trunkC, flags: tf, usage_pts: 0.1, segments: [] }],
    specialists: [{ parent: "pipeworks", name: "gmail_ingest", runs: 61, calls: z().map(() => 2), flags: e(), usage_pts: 1 },
                  { parent: "pipeworks", name: "attachment_store", runs: 79, calls: z().map((_, i) => (i === 5 ? 300 : 1)), flags: e(), usage_pts: 1.4 }],
    live: [] };
}
async function bootHistory(extra) {
  const asked = [];
  const h = await boot(atHistoryMoment, Object.assign({ es: true, hash: "#/history",
    history: (url) => { asked.push(url); return respond(weekDoc(url)); } }, extra));
  h.es().open();
  await h.settle();
  h.asked = asked;
  return h;
}
const hb = (ids) => ids["body-history"];
const svgCls = (ids, c) => hb(ids).all((n) => n.getAttribute("class") === c);
const htext = (ids, c) => cls(hb(ids), c).map((n) => text(n));

test("stage 4: History is the fifth tab; it reads 7 d at 60-minute bins by default and shows the numbers", async () => {
  const h = await bootHistory();
  assert.equal(h.asked.length, 1);
  const q = new URL("http://x" + h.asked[0]).searchParams;
  assert.equal(q.get("bin"), "60");
  assert.equal(Date.parse(q.get("to")) - Date.parse(q.get("from")), 7 * 86400e3);
  const t = text(hb(h.ids));
  // acceptance: pace 44.7%, +3.2 pts ahead, projects 93%, reset in 3d 9h (and needs 0.48 %/h)
  assert.match(t, /47\.9%/);
  assert.match(t, /\+3\.2 pts ahead of pace/);
  assert.match(t, /pace 44\.7% · target 87% at reset/);
  assert.match(t, /next reset Thu 15 Oct 05:00 · in 3d 9h/);
  assert.match(t, /needed from now 0\.48 %\/h/);
  assert.match(t, /last 3 h 0\.62 %\/h/);
  assert.match(t, /projects 93% at reset/);
  assert.match(t, /used 90\.1 pts/);
  assert.match(t, /Sun 04 Oct 19:18 → now/);
  assert.match(t, /Following live · redraws each minute/);
  assert.match(t, /readings: live rate limits \d+ · meter \d+/, "each point's source, counted");
  assert.deepEqual(cls(hb(h.ids), "lbls")[0].children.map((c) => c.textContent), ["Tue 06", "Wed 07", "Thu 08", "Fri 09", "Sat 10", "Sun 11"]);
  const chart = cls(hb(h.ids), "hchart")[0];
  // v15 re-review: the timeline has its own strip above the plot, so its labels never sit on the chart's own
  const strip = cls(hb(h.ids), "htl")[0];
  assert.ok(strip && !chart.all((x) => x === strip).length, "the timeline is not inside the plot");
  assert.ok(cls(hb(h.ids), "htlrow")[0] && cls(hb(h.ids), "htlrow")[0].all((x) => x === strip).length, "it is a row of its own");
  assert.equal(chart.getAttribute("role"), "img");
  assert.match(chart.getAttribute("aria-label"), /^Weekly usage 47\.9% against the 87% target line, \+3\.2 pts ahead of pace/);
  // the weekly reset: both lines drop to 0 there, a marker labelled with its time
  const resets = cls(hb(h.ids), "reset");
  assert.equal(resets.length, 1);
  assert.equal(text(resets[0]), "Weekly reset · Thu 08 Oct 05:00");
  assert.ok(!resets[0].className.split(" ").includes("flip"), "mid-chart, its label stays on its right")
  const used = svgCls(h.ids, "u-line")[0].getAttribute("d");
  assert.equal((used.match(/M/g) || []).length, 2, "the used line breaks at the reset");
  assert.equal((svgCls(h.ids, "u-target")[0].getAttribute("d").match(/M/g) || []).length, 2, "one target line per week");
  assert.ok(svgCls(h.ids, "u-dev")[0].getAttribute("d").endsWith("Z"), "the ahead/behind fill");
  assert.equal(svgCls(h.ids, "u-line")[0].ns.endsWith("/2000/svg"), true);
  // the bracket at now
  assert.equal(text(cls(hb(h.ids), "hbrk")[0]), "+3.2 ahead");
  // burn row and its rate
  assert.match(t, /BURN PER HOUR|Burn per hour/);
  assert.match(t, /dashed = on-pace rate \(0\.52 pts\)/);
  assert.match(t, /\d+ of 168 hours above pace rate/);
  assert.equal(cls(hb(h.ids), "hbb").filter((b) => hasCls(b, "peak")).length, 1);
});

test("stage 4: heatmap sections, levels against the busiest cell on screen, flags, shares; trades expand by type and it is remembered", async () => {
  const store = memStore();
  const h = await bootHistory({ storage: store });
  assert.deepEqual(htext(h.ids, "hsec"), ["Core", "Trades", "Memory"]);
  const rows = () => cls(hb(h.ids), "hm");
  assert.deepEqual(rows().map((r) => cls(r, "hnm")[0].textContent), ["vault", "orchestrator", "pipeworks", "trove"]);
  const vault = rows()[0], cells = cls(vault, "hc");
  assert.equal(cells.length, 168);
  assert.equal(cells[80].className, "hc l4", "the busiest cell");
  assert.equal(cells[0].className, "hc l0");
  const orch = rows()[1];
  assert.match(cls(orch, "hc")[10].className, / wait$/);
  assert.equal(cls(rows()[3], "hc")[167].className, "hc off", "offline with no calls: a dashed line");
  assert.equal(text(cls(vault, "hshare")[0]), "53.3%" + "1,860".replace("1,860", text(cls(vault, "n")[0])));
  assert.match(cls(vault, "hcells")[0].getAttribute("aria-label"), /^vault: [\d,]+ tool calls in the span, 53\.3% of usage$/);
  assert.match(cls(orch, "hcells")[0].getAttribute("aria-label"), /waited on you in 2 bins/);
  // pipeworks: its own 3 pts + its types' 2.4 pts of 90.1
  const pipe = rows()[2], x = cls(pipe, "xbtn")[0];
  assert.equal(text(cls(pipe, "hshare")[0]).slice(0, 4), "6.0%");
  assert.equal(x.getAttribute("aria-expanded"), "false");
  assert.equal(x.getAttribute("aria-label"), "Show 140 subagent runs by type");
  assert.equal(cls(x, "xc")[0].textContent, "140 runs");
  assert.equal(cls(vault, "xbtn")[0].style.display, "none", "no types: no toggle");
  x.fire("click");
  assert.equal(x.getAttribute("aria-expanded"), "true");
  assert.equal(x.getAttribute("aria-label"), "Hide 140 subagent runs by type");
  assert.equal(store.m["fleet.historyExpanded"], JSON.stringify(["pipeworks"]));
  const subs = cls(hb(h.ids), "sub").filter((r) => hasCls(r, "hm"));
  assert.deepEqual(subs.map((r) => cls(r, "hnm")[0].textContent + " " + cls(r, "hmd")[0].textContent), ["attachment_store ×79", "gmail_ingest ×61"]);
  // the type rows are on screen now: 300 calls in one cell is the new maximum, so vault's busiest is no longer l4
  assert.equal(cls(rows()[0], "hc")[80].className, "hc l3");
  assert.equal(text(cls(subs[0], "hshare")[0]).slice(0, 4), "1.6%");
});

test("stage 4: the highlighted column is the peak-burn bin; hovering moves it and the card, leaving returns it", async () => {
  const h = await bootHistory();
  const pk = () => cls(hb(h.ids), "hpk").map((p) => p.style.left);
  const want = (80 / 168 * 100).toFixed(2).replace(/0+$/, "") + "%";
  assert.ok(pk().length >= 6 && pk().every((l) => l === want), "chart, burn bars and every row: " + pk().join(","));
  const card = cls(hb(h.ids), "hrd")[0];
  assert.match(text(card), /Highlighted hour · peak burn/);
  assert.match(text(card), /\+1\.18 pts \(2\.3× pace\) · busiest vault, 101 calls/);
  const chart = cls(hb(h.ids), "hchart")[0];
  chart.fire("pointermove", { clientX: 100 });    // 10% of the 1000 px stub width: bin 16
  assert.ok(pk().every((l) => l === (16 / 168 * 100).toFixed(2).replace(/0+$/, "") + "%"));
  assert.match(text(card), /^Highlighted hour[^·]/);
  assert.match(text(card), /used [\d.]+% at end · \+[\d.]+ pts \([\d.]+× pace\) · vault \d+/);
  // v17.11 (K6): the readout is in its own strip, outside the plot, and never moves over it, wherever the highlight is
  const inside = (n, p) => { for (let x = n; x; x = x.parentNode) if (x === p) return true; return false; };
  assert.ok(!inside(card, chart), "the readout is not in the plot");
  assert.equal(card.style.left, undefined, "no position follows the column");
  chart.fire("pointermove", { clientX: 900 });
  assert.ok(!inside(card, chart));
  assert.equal(card.style.left, undefined);
  assert.equal(card.style.right, undefined);
  chart.fire("pointerleave", {});
  assert.ok(pk().every((l) => l === want));
  assert.equal(flashed(h.ids).length, 0, "History never flashes");
});

test("stage 4: spans and steps; a past window is paused; following live re-reads every minute only while shown", async () => {
  const store = memStore();
  const h = await bootHistory({ storage: store });
  const btn = (label) => hb(h.ids).all((n) => n.tag === "button" && n.textContent === label)[0];
  const earlier = hb(h.ids).all((n) => n.tag === "button" && n.getAttribute("aria-label") === "Earlier")[0];
  const later = hb(h.ids).all((n) => n.tag === "button" && n.getAttribute("aria-label") === "Later")[0];
  assert.equal(btn("7 d").getAttribute("aria-pressed"), "true");
  assert.equal(later.disabled, true, "› is disabled at now");
  assert.equal(earlier.disabled, true, "an earlier 7 d would start before the 8 days kept (as the reference)");
  h.advance(61); await h.settle();
  assert.equal(h.asked.length, 2, "following live: read again after a minute");
  btn("24 h").fire("click"); await h.settle();
  assert.equal(store.m["fleet.historySpan"], "24h");
  assert.equal(new URL("http://x" + h.asked.at(-1)).searchParams.get("bin"), "15");
  assert.equal(earlier.disabled, false);
  earlier.fire("click"); await h.settle();
  const t = text(hb(h.ids));
  assert.match(t, /Fri 09 Oct 19:1\d → Sat 10 Oct 19:1\d/);
  assert.match(t, /Paused on a past window · › returns toward now/);
  assert.equal(later.disabled, false);
  assert.equal(cls(hb(h.ids), "nowl")[0].style.display, "none", "no 'now' on a past window");
  assert.equal(cls(hb(h.ids), "hbrk")[0].style.display, "none", "no ahead/behind bracket on a past window");
  const n = h.asked.length;
  h.advance(120); await h.settle();
  assert.equal(h.asked.length, n, "a past window is not re-read");
  later.fire("click"); await h.settle();
  assert.match(text(hb(h.ids)), /Sat 10 Oct 19:\d\d → now/);
  assert.equal(cls(hb(h.ids), "hbrk")[0].style.display, "", "the bracket is back at now");
  btn("This week").fire("click"); await h.settle();
  assert.match(text(hb(h.ids)), /Thu 08 Oct 05:00 → Thu 15 Oct 05:00/);
  assert.equal(earlier.disabled, true, "the week before starts before the 8 days kept");
  assert.equal(later.disabled, true);
});

test("v14.2 K2: This week reads reset to reset, with the pace line, the projection and now", async () => {
  const h = await bootHistory();
  const btn = (label) => hb(h.ids).all((n) => n.tag === "button" && n.textContent === label)[0];
  btn("This week").fire("click"); await h.settle();
  const q = new URL("http://x" + h.asked.at(-1)).searchParams;
  assert.deepEqual([Date.parse(q.get("from")), Date.parse(q.get("to")), q.get("bin")],
    [Date.parse("2026-10-08T05:00:00-04:00"), Date.parse("2026-10-15T05:00:00-04:00"), "60"], "the whole week, at 60 minutes");
  assert.deepEqual(cls(hb(h.ids), "lbls")[0].children.map((c) => c.textContent),
    ["Thu 08", "Fri 09", "Sat 10", "Sun 11", "Mon 12", "Tue 13", "Wed 14", "Thu 15"]);
  assert.equal(svgCls(h.ids, "u-target")[0].getAttribute("d"), "M0.0 100.0L1000.0 13.0", "the pace line, across the week");
  // now: 3 d 14 h 18 min into the week; 47.9 % then projects 93 % at the week's average rate
  const nowPct = ((Date.parse("2026-10-11T19:18:04-04:00") - Date.parse("2026-10-08T05:00:00-04:00")) / (7 * 864e5) * 100);
  const proj = svgCls(h.ids, "u-proj")[0];
  assert.match(proj.getAttribute("d"), new RegExp("^M" + (nowPct * 10).toFixed(1) + " 52\\.1L1000\\.0 6\\.\\d$"));
  assert.equal(text(cls(hb(h.ids), "hproj")[0]), "93%");
  assert.equal(cls(hb(h.ids), "hproj")[0].style.display, "");
  assert.match(text(hb(h.ids)), /projects 93% at reset/, "the same figure as the label");
  assert.equal(cls(hb(h.ids), "hmk").filter((n) => hasCls(n, "now"))[0].style.left, nowPct.toFixed(2).replace(/0+$/, "") + "%");
  assert.equal(cls(hb(h.ids), "nowl")[0].style.left, nowPct.toFixed(2).replace(/0+$/, "") + "%", "now is labelled where it is");
  assert.equal(text(cls(hb(h.ids), "hbrk")[0]), "+3.2 ahead", "the bracket, unchanged");
  // a 7 d window has no projection
  btn("7 d").fire("click"); await h.settle();
  assert.equal(cls(hb(h.ids), "hproj")[0].style.display, "none");
  assert.equal(svgCls(h.ids, "u-proj")[0].getAttribute("d"), "M0 0");
});

test("stage 4: a failed read says so; the other views read nothing for History", async () => {
  const h = await bootHistory({ history: () => Promise.resolve({ ok: false, status: 503, json: () => Promise.resolve({ error: "history is off" }) }) });
  assert.match(text(cls(hb(h.ids), "hnote")[0]), /History unavailable: history is off/);
  const s = await bootEs({ history: () => { throw new Error("must not be asked"); } });
  s.advance(120);
  assert.equal(s.fetches.filter((u) => u.startsWith("/api/history")).length, 0);
});

// ---- Item 7: letters awaiting a reply ----
const merged7 = Object.assign(S.load("fleet-monitor-item7-awaiting", "sample-snapshot-merged.json"), { factory: S.factory() });
const asMerged = (s) => { Object.keys(s).forEach((k) => delete s[k]); Object.assign(s, JSON.parse(JSON.stringify(merged7))); delete s._note; };
const chipsIn = (n) => cls(n, "aw");
const chipRows = (n) => chipsIn(n).map((c) => [c.tag, c.className, c.textContent]);

test("item 7: Strips rows carry the chips on their own line; Amelia's chip is a link; the rail counts replies owed", async () => {
  const { ids } = await boot(asMerged);
  const v = rowNamed(ids, "vault");
  assert.match(v.className, /\bhas-aw\b/);
  assert.deepEqual(chipRows(v), [["span", "aw", "awaiting claude_sigma · 4h 20m"],
    ["span", "aw lp", "awaiting orchestrator · 1h 51m · loop"]]);
  assert.equal(chipsIn(v)[0].getAttribute("title"), "claude_sigma (design session)");
  const o = chipsIn(rowNamed(ids, "orchestrator"))[0];
  assert.deepEqual([o.tag, o.className, o.getAttribute("href"), o.getAttribute("aria-label")],
    ["a", "aw an", "#/mail/msg-0412", "awaiting amelia · 1h 12m, open the oldest letter"]);
  assert.doesNotMatch(rowNamed(ids, "pipeworks").className, /has-aw/);
  assert.equal(cls(rowNamed(ids, "pipeworks"), "c-aw")[0].style.display, "none");
  assert.equal(chipsIn(rowNamed(ids, "gmail_ingest")).length, 0, "subagents never carry chips");
  assert.match(text(ids["body-strips"]), /3 unhandled · 2 waiting on a reply · oldest 1h 12m/);
  assert.deepEqual(cls(ids["body-strips"], "owd").map((n) => n.textContent), ["reply owed", "reply owed", ""]);
  // Wall: the same chips, in the tile's top line
  const wall = cls(ids["body-wall"], "t-aw").filter((n) => n.children.length);
  assert.equal(wall.length, 6);
  assert.equal(chipsIn(ids["body-wall"]).length, 8);
});

test("item 7: chip ages re-render with the tick; a changed awaiting list is drawn in place, never flashed", async () => {
  const h = await boot(asMerged, { es: true });
  h.es().open();
  await h.settle();
  h.advance(20);
  assert.equal(chipsIn(rowNamed(h.ids, "dragline"))[0].textContent, "awaiting claude_sigma · 42m");
  const insp = JSON.parse(JSON.stringify(merged7.agents.find((a) => a.id === "inspector")));
  delete insp.awaiting;
  h.es().emit("agent", insp);
  assert.equal(chipsIn(rowNamed(h.ids, "inspector")).length, 0);
  assert.doesNotMatch(rowNamed(h.ids, "inspector").className, /has-aw|fl-/);
  insp.awaiting = [{ to: "claude_alpha", count: 1, since: "2026-10-09T09:00:00-04:00", oldest_id: null }];
  h.es().emit("agent", insp);
  assert.deepEqual(chipRows(rowNamed(h.ids, "inspector")), [["span", "aw", "awaiting claude_alpha · 2m"]]);
  assert.doesNotMatch(rowNamed(h.ids, "inspector").className, /fl-/);
  assert.equal(h.ids["body-lanes"].all((n) => /\bfl-/.test(n.className) && cls(n, "aw").length).length, 0);
});

test("item 7: Lanes cards LOOP, Waiting on you, Mailbox, Others owe in that order; the band and the legend key", async () => {
  const h = await boot(asMerged, { hash: "#/lanes" });
  const b = h.ids["body-lanes"], cards = cls(b, "card");
  assert.deepEqual(cards.map((c) => c.className), ["card lp", "card w", "card mb", "card ot"]);
  const part = (c, k) => cls(c, k)[0].textContent;
  assert.deepEqual([part(cards[0], "lbl"), part(cards[0], "ttl"), part(cards[0], "sub"), part(cards[0], "btn")],
    ["Loop · stuck 1h 21m", "vault ⇄ orchestrator", "each is waiting on a reply from the other", "Show"]);
  assert.equal(part(cards[2], "ttl"), "3 unhandled · 2 waiting on a reply");
  assert.deepEqual([part(cards[3], "lbl"), part(cards[3], "ttl"), part(cards[3], "sub"), part(cards[3], "btn")],
    ["Others owe · oldest 1d 2h", "7 replies", "claude_alpha 2 · claude_sigma 2 · orchestrator 1 · vault 1 · trove 1", "Who waits"]);
  const band = (n) => cls(laneOf(h.ids, n), "owe").map((s) => [s.className, s.style.left, s.style.width]);
  assert.deepEqual(band("vault"), [["owe r", "0%", "max(3px, 100%)"]]);
  assert.deepEqual(band("inspector"), [["owe a", "0%", "max(3px, 100%)"]]);
  assert.deepEqual(band("parcels"), [["owe g", "0%", "max(3px, 100%)"]]);
  assert.deepEqual(band("pipeworks"), []);
  assert.match(text(cls(b, "legend")[0]), /owed a reply: you · others · loop$/);
  assert.deepEqual(chipRows(laneOf(h.ids, "graph")), [["span", "aw", "awaiting trove · 56m"]]);
  cls(cards[0], "btn")[0].fire("click", { preventDefault() {} });
  assert.equal(h.sandbox.location.hash, "#/mail");
});

test("item 7: the LOOP and Others owe cards hide when there is nothing to show", async () => {
  const { ids } = await boot((s) => { asMerged(s); s.agents.forEach((a) => { if (a.awaiting) a.awaiting = a.awaiting.filter((e) => e.to === "amelia"); }); },
    { hash: "#/lanes" });
  assert.deepEqual(cls(ids["body-lanes"], "card").map((c) => c.className), ["card w", "card mb"]);
});

test("item 7: with sources.letters failing there are no chips, no bands, no loop cards, and Mail says why", async () => {
  const { ids } = await boot((s) => { asMerged(s); s.sources.letters = { ok: false, error: "no correspondence directory" }; }, { hash: "#/mail" });
  for (const v of ["body-strips", "body-wall", "body-lanes"]) assert.equal(cls(ids[v], "aw").length, 0, v);
  assert.equal(cls(ids["body-lanes"], "owe").length, 0);
  assert.deepEqual(cls(ids["body-lanes"], "card").map((c) => c.className), ["card w", "card mb"]);
  const g = cls(ids["body-mail"], "waits")[0];
  assert.equal(cls(g, "wnone")[0].textContent, "Letters unavailable: no correspondence directory");
  assert.equal(cls(g, "wnone")[0].hidden, false);
  assert.equal(cls(g, "wbody")[0].hidden, true);
  assert.match(text(ids["body-strips"]), /3 unhandled · oldest 1h 12m/);
});

test("item 7 §8.5: History draws each main agent's owed band from /api/history owed, the highest level winning", async () => {
  const owedSpans = [
    { agent: "vault", to: "orchestrator", since: "2026-10-09T07:10:00-04:00", until: "2026-10-09T10:20:00-04:00" },
    { agent: "orchestrator", to: "vault", since: "2026-10-09T07:40:00-04:00", until: "2026-10-09T10:05:00-04:00" },
    { agent: "orchestrator", to: "amelia", since: "2026-10-11T18:52:00-04:00", until: null },
    { agent: "pipeworks", to: "claude_alpha", since: "2026-10-05T14:00:00-04:00", until: "2026-10-06T09:30:00-04:00" }];
  const h = await bootHistory({ history: (url) => respond(Object.assign(weekDoc(url), { owed: owedSpans })) });
  const row = (n) => cls(hb(h.ids), "hm").find((r) => cls(r, "hnm")[0].textContent === n);
  const bands = (n) => (cls(row(n), "owb")[0] || { children: [] }).children.map((s) => s.className);
  assert.deepEqual(bands("vault"), ["g", "r", "g"]);
  assert.deepEqual(bands("orchestrator"), ["r", "a"]);
  assert.deepEqual(bands("pipeworks"), ["g"]);
  assert.deepEqual(bands("trove"), []);
  assert.match(cls(row("vault"), "owb")[0].children[1].style.width, /^max\(2px, /);
  assert.equal(cls(row("vault"), "owb")[0].getAttribute("aria-hidden"), "true");
  assert.match(text(cls(hb(h.ids), "hlegend")[0]), /owed a reply: you · others · loop$/);
});

// ---------------------------------------------------------------- the Health screen (mail health)
test("Health: draws the sample's 30 d window from /api/health, with the reference's figures, and no clock read", async () => {
  const { ids, fetches, settle } = await boot(null, { hash: "#/health" });
  await settle();
  assert.ok(fetches.includes("/api/health"));
  const t = text(ids["body-health"]);
  assert.match(t, /Sat 12 Sep → Sun 11 Oct · 30 days13 working days · today shown, not counted/);
  assert.match(t, /Distinct letters123per working day/);
  assert.match(t, /Since 10-10/);
  assert.match(t, /Sample data is synthetic/);
  assert.match(text(ids["clock"]), / · mail recomputed 03:00$/);
  // the default selection is 10-06
  const on = ids["body-health"].all((n) => n.tag === "button" && /^vb/.test(n.className) && n.attrs["aria-pressed"] === "true");
  assert.deepEqual(on.map((n) => n.attrs["aria-label"].split(" · ")[1]), ["10-06"]);
});

test("Health: not read until the view opens; a window button and a version badge redraw in place; the window is remembered", async () => {
  const saved = {};
  const storage = { getItem: (k) => (k in saved ? saved[k] : null), setItem: (k, v) => { saved[k] = String(v); } };
  const { ids, fetches, settle, sandbox } = await boot(null, { storage });
  await settle();
  assert.ok(!fetches.some((u) => u.startsWith("/api/health")), "no /api/health read on Strips");
  sandbox.location.hash = "#/health";
  sandbox.winListeners.hashchange.forEach((f) => f());
  await settle();
  assert.equal(fetches.filter((u) => u.startsWith("/api/health")).length, 1);
  const btn = (txt) => ids["body-health"].all((n) => n.tag === "button" && n.textContent === txt)[0];
  btn("7 d").fire("click");
  assert.match(text(ids["body-health"]), /Mon 05 Oct → Sun 11 Oct · 7 days4 working days/);
  assert.equal(saved["fleet.healthWindow"], "7d");
  const v7 = ids["body-health"].all((n) => n.tag === "button" && /^vb/.test(n.className) && n.textContent === "v7")[0];
  v7.fire("click");
  assert.match(text(ids["body-health"]), /v7 · 10-12 · proposedWork orders only from the orchestrator; vault sends tasks/);
  assert.match(text(ids["body-health"]), /Proposed, awaiting charters\./);
  assert.equal(fetches.filter((u) => u.startsWith("/api/health")).length, 1, "a redraw does not re-read");
  // leaving the view hides the recompute time in the header clock
  sandbox.location.hash = "#/strips";
  sandbox.winListeners.hashchange.forEach((f) => f());
  assert.equal(cls(ids["clock"], "hb-rc")[0].hidden, true);
});

test("Health: a failing /api/health says so on the screen and leaves the other views alone", async () => {
  const health = () => Promise.resolve({ ok: false, status: 503, json: () => Promise.resolve({ error: "mail health not computed yet" }) });
  const { ids, settle } = await boot(null, { hash: "#/health", health });
  await settle();
  assert.match(text(ids["body-health"]), /Mail health unavailable: mail health not computed yet/);
  assert.equal(cls(ids["body-health"], "hb-tile").length, 0);
  assert.equal(rowsOf(ids).length > 0, true);
});

// ---------------------------------------------------------------- the Board screen (v11)
const bd = (ids) => ids["body-board"];
const boardRow = (ids, id) => bd(ids).all((n) => n.attrs.id === "task-" + id)[0];

test("Board: draws the sample's current phase from /api/board, its rows in rank order, and no clock read", async () => {
  const { ids, fetches, settle } = await boot(null, { hash: "#/board" });
  await settle();
  assert.ok(fetches.includes("/api/board"));
  const t = text(bd(ids));
  // v16.6 (K1): "stuck" said two ways
  assert.match(t, /phase 2 of 4 · 9 tasks · 2 waiting on you · 0 waiting on a stale agent · 0 in a loop · 3 waiting on others · 2 moving · 1 broken/);
  assert.match(t, /p1-clock2The store commits each ticktarget Nov 2026 · working since 2026-10-05/);
  assert.match(t, /22%2 of 9 tasks done · 3 in progress · 2 held · 2 to do · no figure for this week/);
  assert.match(t, /Broken after done: t2-r1/);
  assert.deepEqual(cls(bd(ids), "bd-row").map((r) => r.attrs.id), ["p1-t2-builders", "p1-t3-builders", "p1-t4-builders", "p1-t5-builders", "p1-t6-builders",
    "p1-t7-builders", "p1-t8-builders", "p1-t9-builders", "p1-t10-builders"].map((x) => "task-" + x));
  assert.match(boardRow(ids, "p1-t2-builders").className, /tone-stuck/);
  assert.match(boardRow(ids, "p1-t2-builders").className, /open/, "a fresh visit opens the first row");
  assert.match(text(boardRow(ids, "p1-t2-builders")), /BROKEN AFTER DONEt2-r1 fails/);
  assert.match(text(boardRow(ids, "p1-t2-builders")), /t2-r2The store makes no commit on an empty tick\.replaced by t3-r1/);
  assert.match(text(boardRow(ids, "p1-t5-builders")), /WAITING ON YOUrun the ledger's load test, which needs rootrun request · 2 d/);
  assert.match(text(boardRow(ids, "p1-t9-builders")), /CHORE/);
  assert.match(text(boardRow(ids, "p1-t4-builders")), /NOTHING HOLDING IT/);
  assert.equal(cls(boardRow(ids, "p1-t8-builders"), "bd-hold")[0].attrs.href, "#/board/p1-t7-builders");
  assert.equal(cls(bd(ids), "bd-banner").length, 0, "no sign-off banner while the phase is working");
});

test("Board: every hold on a letter says which letter it is; yours links to Mail (the owner, 18:42)", async () => {
  const { ids, settle } = await boot(null, { hash: "#/board" });
  await settle();
  const hold = cls(boardRow(ids, "p1-t10-builders"), "bd-hold")[0];
  assert.equal(hold.attrs.href, "#/mail/2026-10-27-pipeworks-t10-which-size-unit");
  assert.match(text(hold), /WAITING ON YOUWhich unit for the store's sizefrom pipeworks · 2026-10-27 · 3 d2026-10-27-pipeworks-t10-which-size-unit/);
  const agent = cls(boardRow(ids, "p1-t9-builders"), "bd-hold")[0];
  assert.equal(agent.tag, "div", "a letter to an agent has no page in Mail, so no link");
  assert.match(text(agent), /WAITING ONThe old tests that read the ledgerto parcels · from pipeworks · 2026-10-28 · 2 d2026-10-28-pipeworks-t9-old-test-list/);
});

test("Board: the goal awaiting sign-off shows the amber banner first, with what the inspector reported", async () => {
  const board = () => Promise.resolve({ ok: true, json: () => Promise.resolve(signoffSample()) });
  const { ids, settle } = await boot(null, { hash: "#/board", board });
  await settle();
  const ban = cls(bd(ids), "bd-banner");
  assert.equal(ban.length, 1);
  assert.match(text(ban[0]), /READY FOR YOUR SIGN-OFFThe phase is ready for your sign-off1 of 1 requirements passing at 0b1c2d31 requirement broken in this phase: t2-r1p1-clock2 · The store commits each tick/);
  assert.equal(cls(ban[0], "bd-banner-t")[0].attrs.href, "#/mail/2026-10-29-vault-p1-clock2-ready-for-sign-off");
  assert.equal(cls(bd(ids), "bd")[0].children[1], ban[0], "right under the summary, above the phase");
});

test("Board: not read until the view opens; #/board/<task> opens that row; a row's button opens and closes it", async () => {
  const { ids, fetches, settle, sandbox } = await boot(null);
  await settle();
  assert.ok(!fetches.some((u) => u.startsWith("/api/board")), "no /api/board read on Strips");
  sandbox.location.hash = "#/board/p1-t4-builders";
  sandbox.winListeners.hashchange.forEach((f) => f());
  await settle();
  assert.match(boardRow(ids, "p1-t4-builders").className, /open/);
  assert.doesNotMatch(boardRow(ids, "p1-t2-builders").className, /open/, "a route to a task does not open the first row");
  assert.match(text(boardRow(ids, "p1-t4-builders")), /t4-r2A crash between ticks loses at most one tick\.waiting on your run/);
  const x = cls(boardRow(ids, "p1-t4-builders"), "bd-x")[0];
  assert.equal(x.attrs["aria-expanded"], "true");
  x.fire("click");
  assert.doesNotMatch(boardRow(ids, "p1-t4-builders").className, /open/);
  assert.equal(fetches.filter((u) => u.startsWith("/api/board")).length, 1, "opening a row does not re-read");
});

test("Board: a failing /api/board says so on the screen and leaves the other views alone", async () => {
  const board = () => Promise.resolve({ ok: false, status: 503, json: () => Promise.resolve({ error: "the board is off" }) });
  const { ids, settle } = await boot(null, { hash: "#/board", board });
  await settle();
  assert.match(text(bd(ids)), /Board unavailable: the board is off/);
  assert.equal(rowsOf(ids).length > 0, true);
});

test("Board: malformed notes are listed by name under the board", async () => {
  const board = () => { const d = boardSample(); d.sources.board.named = [{ note: "Board/Tasks/p1-t11-builders.md", why: "state is not a task's" }];
    return Promise.resolve({ ok: true, json: () => Promise.resolve(d) }); };
  const { ids, settle } = await boot(null, { hash: "#/board", board });
  await settle();
  assert.match(text(bd(ids)), /1 note not read as their format saysBoard\/Tasks\/p1-t11-builders\.md: state is not a task's/);
});

// ---------------------------------------------------------------- the Board from the record (v19.5), the review of #47
// GET /api/work answered with the work sample (tools/work_sample.py); without opts.work it falls through as before
const workSample = () => S.load("fleet-monitor-work", "sample-work.json");
const okWork = (make) => () => Promise.resolve({ ok: true, json: () => Promise.resolve(make ? make() : workSample()) });
const goalCards = (ids) => cls(bd(ids), "wk-card");

test("Board from the record (screens 5): held on the owner is amber in a goal's bar, and each card's edge says its state", async () => {
  const { ids, settle } = await boot(null, { hash: "#/board", work: okWork() });
  await settle();
  const card = (id) => goalCards(ids).find((c) => c.attrs["aria-label"] === id);
  const segs = (id) => cls(card(id), "bd-seg").map((s) => s.className.replace("bd-seg ", "") + "/" + s.style.flexGrow);
  assert.deepEqual(segs("p1-store2"), ["seg-done/1", "seg-prog/1", "seg-todo/1", "seg-held tone-you/2", "seg-held tone-other/1"]);
  assert.deepEqual(segs("p1-gauge3"), ["seg-held tone-other/3", "seg-stuck/1"]);
  assert.match(card("p1-store2").className, /tone-you/);
  assert.match(card("p1-gauge3").className, /tone-stuck/);
  assert.doesNotMatch(card("p1-gauge3").className, /tone-moving/);
  assert.match(text(card("p1-store2")), /Orders: 1 done, 1 picked, 1 open, 2 held on you, 1 held on others/);
});

test("Board from the record (screens 6): what needs the owner sits on top, above the views, each linked to its task", async () => {
  const { ids, settle } = await boot(null, { hash: "#/board", work: okWork() });
  await settle();
  const p = cls(bd(ids), "wk-you")[0];
  assert.ok(p, "the panel is there");
  const wrap = cls(bd(ids), "bd")[0];
  assert.ok(wrap.children.indexOf(p) >= 0 && wrap.children.indexOf(p) < wrap.children.indexOf(cls(bd(ids), "wk-views-root")[0]),
    "above the views");
  assert.match(text(p), /^Needs you · 5/);
  assert.deepEqual(p.all((n) => n.tag === "a").map((a) => a.attrs.href), ["#/board/p1-t1503-builders", "#/board/p1-t1502-builders",
    "#/board/:unplanned", "#/board/:unplanned", "#/board/p1-t1302-builders"]);
  assert.match(text(p), /p1-t1503-wo6-store-the-piece · p1-t1503-builders · run request run4 · 1d 6h · factory run run4/);
  assert.match(text(p), /gap1 · gap: p1-t1501-builders and p1-t1504-builders both name the reading's key · 2d · factory board gap answer gap1 "<your answer>"/);
  assert.match(text(p), /Counts every order held on you or stuck, the kit's own too, and each gap with you\./);
  assert.match(text(cls(bd(ids), "wk-goal")[0]), /Counts the phase's work orders only; the kit's own orders/);
});

test("Board from the record (the second review, screens 1): a gap's link opens Unplanned, the remembered view left", async () => {
  const saved = { "fleet.boardView": "agent" };
  const storage = { getItem: (k) => (k in saved ? saved[k] : null), setItem: (k, v) => { saved[k] = String(v); } };
  const { ids, settle } = await boot(null, { hash: "#/board/:unplanned", work: okWork(), storage });
  await settle();
  assert.ok(cls(bd(ids), "wk-unplanned")[0], "the Unplanned view is drawn");
  assert.equal(saved["fleet.boardView"], "agent");
});

test("Board from the record (screens 7): a task in the hash opens By goal and scrolls once the record is drawn", async () => {
  const saved = { "fleet.boardView": "agent" };
  const storage = { getItem: (k) => (k in saved ? saved[k] : null), setItem: (k, v) => { saved[k] = String(v); } };
  let release;
  const gate = new Promise((r) => { release = r; });
  const work = () => gate.then(() => ({ ok: true, json: () => Promise.resolve(workSample()) }));
  const { ids, settle, advance } = await boot(null, { hash: "#/board/p1-t1504-builders", work, storage });
  await settle();                                   // the v11 board is drawn; the record not yet
  release();
  await settle();
  advance(0);                                       // the second review of #47 (screens 3): after the layout settles
  const row = boardRow(ids, "p1-t1504-builders");
  assert.ok(row, "the task is on the page");
  assert.equal(cls(bd(ids), "wk-views")[0].children.find((b) => /\bon\b/.test(b.className)).textContent, "By goal");
  assert.equal(row.scrolled, 1, "scrolled to once the work view is drawn");
  assert.equal(saved["fleet.boardView"], "agent", "the remembered view is kept");
  // without a task in the hash, the remembered view opens
  const plain = await boot(null, { hash: "#/board", work: okWork(), storage });
  await plain.settle();
  assert.equal(cls(bd(plain.ids), "wk-views")[0].children.find((b) => /\bon\b/.test(b.className)).textContent, "By agent");
});

test("Board from the record (screens 9): Unplanned shows what the planner found as tiles", async () => {
  const { ids, settle } = await boot(null, { hash: "#/board", work: okWork() });
  await settle();
  cls(bd(ids), "wk-views")[0].children.find((b) => b.textContent === "Unplanned").fire("click");
  const box = cls(bd(ids), "wk-found")[0];
  assert.ok(box, "the found box is drawn");
  assert.match(text(box), /^Also found this phase \(phase 2\)/);
  assert.deepEqual(cls(box, "wk-tile").map((t) => text(t)), ["1requirement already true in the code",
    "1requirement that could not be tested as written", "1task split across trades", "1order replaced after denials"]);
});

test("Health from the record (screens 2): the top line names each order, with its action, linked to its task", async () => {
  const { ids, settle } = await boot(null, { hash: "#/health", work: okWork() });
  await settle();
  const top = cls(ids["body-health"], "hw-top")[0];
  assert.ok(top, "the top block is drawn");
  const links = top.all((n) => n.tag === "a" && /^#\/board\//.test(n.attrs.href || ""));
  assert.deepEqual(links.map((a) => [a.attrs.href, a.textContent]), [["#/board/p1-t1302-builders", "p1-t1302-wo12-store-the-piece · p1-t1302-builders"],
    ["#/board/p1-t1503-builders", "p1-t1503-wo6-store-the-piece · p1-t1503-builders"], ["#/board/p1-t1305-builders", "p1-t1305-wo11-store-the-piece · p1-t1305-builders"]]);
  assert.match(text(top), /factory board free p1-t1302-wo12-store-the-piece/);
  assert.match(text(top), /factory run run4, or factory deny run4 "<reason>"/);
  assert.ok(top.all((n) => n.tag === "a" && n.attrs.href === "#/board").length, "the full lists, on the Board");
});

test("Health from the record (screens 11): a 1580-letter day is drawn at the top with its figure, not as the scale", async () => {
  const health = () => {
    const d = healthSample();
    d.days.find((r) => r.d === "2026-10-08").files = 1580;
    return Promise.resolve({ ok: true, json: () => Promise.resolve(d) });
  };
  const { ids, settle } = await boot(null, { hash: "#/health", work: okWork(), health });
  await settle();
  const bars = cls(cls(ids["body-health"], "hw-top")[0], "hw-bars").find((b) => /^Letters each day/.test(b.attrs["aria-label"]));
  assert.deepEqual(cls(bars, "hw-brk").map((b) => b.textContent), ["1580"]);
  // the second review of #47 (screens 5): the figure once, at the top, not again at the bar's foot
  assert.equal(cls(bars, "hw-v").filter((v) => v.textContent === "1580").length, 0);
  assert.notEqual(cls(bars, "hw-sy-t")[0].textContent, "1580");
});

test("Health from the record (screens 10): the upgrade is marked on the orders-confirmed chart, on its day", async () => {
  const { ids, settle } = await boot(null, { hash: "#/health", work: okWork() });
  await settle();
  const top = cls(ids["body-health"], "hw-top")[0];
  const ups = cls(top, "hw-col").filter((c) => c.className.split(" ").includes("up"));
  assert.ok(ups.length >= 1);
  assert.equal(text(cls(ups[0], "hw-up")[0]), "kit v2.0.0");
  assert.match(ups[0].title, /^2026-11-15: 0 · kit v2\.0\.0/);
});

// ---------------------------------------------------------------- the Roadmap screen (v11)
const rm = (ids) => ids["body-roadmap"];

test("Roadmap: draws the sample's spine from /api/roadmap, oldest first, and no clock read", async () => {
  const { ids, fetches, settle } = await boot(null, { hash: "#/roadmap" });
  await settle();
  assert.ok(fetches.includes("/api/roadmap"));
  const t = text(rm(ids));
  assert.match(t, /Accomplished 1Working 1Planned 2/);
  assert.match(t, /SEPTEMBER 2026Mon 28 Sepsigned off▸p1-clock1The clock ticksACCOMPLISHED/);
  assert.match(t, /OCTOBER 2026Thu 29 Octv10Draft 3: the spec and the boardFACTORY UPGRADE/);
  assert.match(t, /Fri 30 OctNOW · PHASE 2 OF 4/);
  assert.match(t, /since Mon 05 Oct25 days▸p1-clock2The store commits each tickWORKING/);
  assert.match(t, /Dec 2026target▸p1-clock3The ledger balances nightlyPLANNED.*after: p1-clock2/);
  assert.equal(cls(rm(ids), "rm-go")[0].attrs.href, "#/board");
});

test("Roadmap: the current phase's bar, % and first hold are the Board's", async () => {
  const one = await boot(null, { hash: "#/board" });
  await one.settle();
  const two = await boot(null, { hash: "#/roadmap" });
  await two.settle();
  const pctOf = (root) => cls(root, "bd-pct")[0];
  assert.equal(pctOf(two.ids["body-roadmap"]).textContent, pctOf(one.ids["body-board"]).textContent);
  assert.equal(pctOf(two.ids["body-roadmap"]).className, pctOf(one.ids["body-board"]).className);
  const segs = (root) => cls(root, "bd-seg").map((s) => s.className + "/" + s.style.flexGrow);
  assert.deepEqual(segs(two.ids["body-roadmap"]), segs(cls(one.ids["body-board"], "bd-goal")[0]));
  const hold = text(cls(two.ids["body-roadmap"], "bd-hold")[0]);
  assert.equal(hold, text(cls(one.ids["body-board"], "bd-hold").find((h) => /run request/.test(text(h)))));
  assert.match(cls(two.ids["body-roadmap"], "rm-card").find((c) => /edge-/.test(c.className)).className, /edge-you/);
});

test("Roadmap: a toggle hides its part and is remembered; a goal opens to its spec coverage", async () => {
  const saved = {};
  const storage = { getItem: (k) => (k in saved ? saved[k] : null), setItem: (k, v) => { saved[k] = String(v); } };
  const { ids, settle } = await boot(null, { hash: "#/roadmap", storage });
  await settle();
  const btn = (re) => cls(rm(ids), "rm-tg").find((b) => re.test(b.textContent));
  btn(/^Planned/).fire("click");
  assert.equal(btn(/^Planned/).attrs["aria-pressed"], "false");
  assert.doesNotMatch(text(rm(ids)), /p1-clock3/);
  assert.equal(saved["fleet.roadmapShow"], "accomplished:1,current:1,planned:0");
  const x = cls(rm(ids), "rm-x").find((b) => /p1-clock2/.test(b.attrs["aria-label"]));
  x.fire("click");
  assert.match(text(rm(ids)), /The Tick Clock3 built · 1 pending · 0 planned/);
  assert.match(text(rm(ids)), /The Ledger0 built · 0 pending · 3 planned/);
});

test("Roadmap: not read until the view opens; a failing /api/roadmap says so", async () => {
  const roadmap = () => Promise.resolve({ ok: false, status: 503, json: () => Promise.resolve({ error: "the board is off" }) });
  const { ids, fetches, settle, sandbox } = await boot(null, { roadmap });
  await settle();
  assert.ok(!fetches.some((u) => u.startsWith("/api/roadmap")));
  sandbox.location.hash = "#/roadmap";
  sandbox.winListeners.hashchange.forEach((f) => f());
  await settle();
  assert.match(text(rm(ids)), /Roadmap unavailable: the board is off/);
});

// the review of #47 (screens 15): the record is drawn whether /api/roadmap answers or not, as the Board and Design do
test("Roadmap: with /api/roadmap at 503 and the record served, the phases are drawn from the record", async () => {
  const roadmap = () => Promise.resolve({ ok: false, status: 503, json: () => Promise.resolve({ error: "the board is off" }) });
  const { ids, settle } = await boot(null, { hash: "#/roadmap", roadmap, work: okWork() });
  await settle();
  const t = text(rm(ids));
  assert.doesNotMatch(t, /Roadmap unavailable/);
  assert.ok(cls(rm(ids), "rm-spine").length, "the spine is drawn");
  assert.match(t, /Phase 2/);
  assert.match(t, /kit v2\.0\.0/);
  // the second review of #47 (screens 6): the gaps with the owner in amber, as the mock-up drew them
  const you = cls(rm(ids), "rm-gaps-you").map((n) => [n.textContent, n.className]);
  assert.deepEqual(you, [["1 with you", "rm-gaps-you tone-you"], ["1 with you", "rm-gaps-you tone-you"]], "phase 2's gap1, phase 3's gap7");
});

// the second review of #47 (screens 3): from another screen the row was scrolled to before /api/board's part was drawn,
// so the page grew under it and the row ended at the bottom; it waits for both, then for the layout to settle
test("Board: a deep link from another screen scrolls once both the record and /api/board are drawn, after layout", async () => {
  let release;
  const gate = new Promise((r) => { release = r; });
  const board = () => gate.then(() => ({ ok: true, json: () => Promise.resolve(boardSample()) }));
  const h = await boot(null, { hash: "#/health", work: okWork(), board });
  await h.settle();
  await hashTo(h, "#/board/p1-t1504-builders");
  h.advance(0);
  const row = () => boardRow(h.ids, "p1-t1504-builders");
  assert.ok(row(), "the record's row is drawn");
  assert.equal(row().scrolled || 0, 0, "not yet: /api/board has not answered, and its part will move the row");
  release();
  await h.settle();
  assert.equal(row().scrolled || 0, 0, "not in the same pass as the drawing");
  h.advance(0);
  assert.equal(row().scrolled, 1, "once, after the layout");
});

// the second review of #47, the owner's ruling (screens 16): the record's Roadmap keeps the v11 Roadmap's tools
test("Roadmap from the record: toggles with counts, the key, each goal's bar and %, and its spec coverage", async () => {
  const saved = {};
  const storage = { getItem: (k) => (k in saved ? saved[k] : null), setItem: (k, v) => { saved[k] = String(v); } };
  const sample = S.load("fleet-monitor-board", "sample-roadmap.json");
  sample.goals.find((g) => g.id === "p1-clock2").id = "p1-store2";            // the record's goal, with its coverage
  const roadmap = () => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(sample) });
  const { ids, settle } = await boot(null, { hash: "#/roadmap", roadmap, work: okWork(), storage });
  await settle();
  const btn = (re) => cls(rm(ids), "rm-tg").find((b) => re.test(b.textContent));
  assert.deepEqual(cls(rm(ids), "rm-tg").map((b) => b.textContent), ["Finished 1", "Open 1", "To come 3"]);
  assert.ok(cls(rm(ids), "bd-key")[0], "the key");
  assert.match(text(cls(rm(ids), "bd-key")[0]), /held on you/);
  const goal = cls(rm(ids), "rm-goal").find((g) => /p1-store2/.test(text(g)));
  assert.ok(cls(goal, "bd-track")[0], "its bar");
  assert.match(text(goal), /0%/);
  btn(/^Finished/).fire("click");
  assert.equal(saved["fleet.roadmapShow"], "accomplished:0,current:1,planned:1");
  assert.doesNotMatch(text(rm(ids)), /FINISHED · CLOSED/);
  const x = cls(rm(ids), "rm-x").find((b) => /p1-store2/.test(b.attrs["aria-label"]));
  x.fire("click");
  assert.match(text(rm(ids)), /The Tick Clock3 built · 1 pending · 0 planned/);
});

// ---------------------------------------------------------------- the run-queue panel (W4)
const panel = (ids) => cls(bd(ids), "rq")[0];

test("Run queue: a panel above the tasks while requests wait, one row each, root marked", async () => {
  const { ids, settle } = await boot(null, { hash: "#/board" });
  await settle();
  const p = panel(ids);
  assert.ok(p, "the panel is there");
  const wrap = cls(bd(ids), "bd")[0];
  assert.ok(wrap.children.indexOf(p) < wrap.children.indexOf(cls(bd(ids), "bd-rows")[0]), "above the tasks");
  // v17.11 (K7): one summary line until opened; opened, one line a request; the whole purpose and the test line behind
  // "Show the request"; the handled list at the foot of the Board
  assert.equal(text(cls(p, "rq-sum")[0]), "Run requests waiting · 1 (1 root) · oldest 2 d");
  // v18.4 (K10): the sample's request has waited two days, past runs.notice_hours: the badge says so under the line
  assert.equal(text(cls(p, "rq-badge")[0]), "NEEDS YOU · 1 waiting · 1 over 4 h");
  assert.equal(cls(p, "rq-row").length, 0, "closed: the summary line only");
  cls(p, "rq-sum")[0].fire("click");
  const row = cls(panel(ids), "rq-row")[0];
  assert.match(text(row), /p1-t5-buildersparcelsROOT2 drun the ledger's load test, which needs root/);
  assert.doesNotMatch(text(row), /owner-run test/, "the test line is behind Show the request");
  // v18 (#32's follow-up 2): closed, the row is one line, "Show the request" at its end; it goes under only on a wrap
  assert.equal(row.children.length, 1, "one line: " + row.children.map((n) => n.className).join(", "));
  const line = row.children[0];
  assert.equal(line.className, "rq-line");
  assert.equal(line.children[line.children.length - 1].className, "rq-open", "the control ends the line");
  assert.doesNotMatch(text(panel(ids)), /Handled in the last 7 days/);
  assert.match(text(cls(bd(ids), "rq-handled").filter((n) => n.id === "bd-handled")[0]), /Handled in the last 7 days.*p1-t2-builders.*pipeworks.*ran, exit 0/);
});

test("Run queue: opening a request shows it as factory run would, written out, with the two commands to copy", async () => {
  const copied = [];
  const nav = { clipboard: { writeText: (s) => { copied.push(s); return Promise.resolve(); } } };
  const { ids, fetches, settle } = await boot(null, { hash: "#/board", nav });
  await settle();
  cls(panel(ids), "rq-sum")[0].fire("click");            // v17.11 (K7): the panel opens from its summary line
  cls(panel(ids), "rq-open")[0].fire("click");
  await settle();
  assert.ok(fetches.includes("/api/runs/2026-10-28-parcels-t5-load-test"));
  const t = text(panel(ids));
  assert.match(t, /run request 2026-10-28-parcels-t5-load-test, fingerprint 0123456789abcdef/);
  assert.match(t, /sudo echo load<U\+202E RIGHT-TO-LEFT OVERRIDE>test/);
  assert.doesNotMatch(t, /\u202e/, "the override itself never reaches the page");
  assert.match(t, /WARNING: 1 character that is not plain printable ASCII, written out above by code point\./);
  assert.match(t, /WARNING: the block runs sudo itself\./);
  assert.match(t, /factory run 2026-10-28-parcels-t5-load-test/);
  assert.match(t, /factory deny 2026-10-28-parcels-t5-load-test "<reason>"/);
  const copy = cls(panel(ids), "rq-copy");
  assert.equal(copy.length, 2);
  copy[1].fire("click");
  await settle();
  assert.deepEqual(copied, ['factory deny 2026-10-28-parcels-t5-load-test "<reason>"']);
  assert.equal(fetches.filter((u) => u.startsWith("/api/board")).length, 1, "opening a request does not re-read the board");
});

test("Run queue: nothing on the page changes state: no POST, no button that runs or denies", async () => {
  const { ids, posts, settle } = await boot(null, { hash: "#/board", nav: { clipboard: { writeText: () => Promise.resolve() } } });
  await settle();
  cls(panel(ids), "rq-sum")[0].fire("click");
  cls(panel(ids), "rq-open")[0].fire("click");
  await settle();
  cls(panel(ids), "rq-copy").forEach((b) => b.fire("click"));
  await settle();
  assert.equal(posts.length, 0);
  for (const b of cls(panel(ids), "rq-copy")) assert.ok(["Copy", "Copied", "Copy by hand"].includes(b.textContent), b.textContent);
  // v17.11 (K7): the summary line ("Run requests waiting · …") opens the panel; it is a disclosure, not an action
  assert.equal(panel(ids).all((n) => n.tag === "button" && !n.className.split(" ").includes("rq-sum") &&
    /\b(run|deny)\b/i.test(n.textContent)).length, 0, "no button runs or denies");
});

test("Run queue: no panel while nothing waits, the handled list still shown; a failed read of a request says so", async () => {
  const empty = () => { const d = boardSample(); d.queue = []; return Promise.resolve({ ok: true, json: () => Promise.resolve(d) }); };
  const one = await boot(null, { hash: "#/board", board: empty });
  await one.settle();
  assert.equal(panel(one.ids), undefined);
  // review of #2: the handled list no longer disappears with the panel
  assert.match(text(cls(bd(one.ids), "rq-handled")[0]), /Handled in the last 7 days.*p1-t2-builders.*ran, exit 0/);
  const runs = () => Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({ error: "no such run request waiting" }) });
  const two = await boot(null, { hash: "#/board", runs });
  await two.settle();
  cls(panel(two.ids), "rq-sum")[0].fire("click");
  cls(panel(two.ids), "rq-open")[0].fire("click");
  await two.settle();
  assert.match(text(panel(two.ids)), /Could not read the request: no such run request waiting/);
});

// ---------------------------------------------------------------- W5: Health for v10, task chips in Mail
test("Health: no work-released figure; the task-ID convention instead", async () => {
  const { ids, settle } = await boot(null, { hash: "#/health" });
  await settle();
  const t = text(ids["body-health"]);
  assert.doesNotMatch(t, /Work released by the orchestrator/);
  assert.match(t, /Task ID in filename/);
});

test("Mail: a letter whose name carries a task shows it as a chip, and the reader links to it on the Board", async () => {
  const id = "2026-10-27-pipeworks-t10-which-size-unit";
  const mutate = (snap) => { snap.mail.unshift(Object.assign({}, snap.mail[0], { id, task: "p1-t10-builders", subject: "Which unit for the store's size", handled: false,
    received_at: snap.now })); };
  const { ids, settle } = await boot(mutate, { hash: "#/mail/" + id });
  await settle();
  const item = ids["body-mail"].all((n) => n.tag === "button" && /\bitem\b/.test(n.className) && /Which unit/.test(n.textContent))[0];
  assert.equal(cls(item, "tchip")[0].textContent, "p1-t10-builders");
  assert.equal(item.all((n) => n.tag === "a").length, 0, "no link inside a button");
  const link = ids["body-mail"].all((n) => n.tag === "a" && n.attrs.href === "#/board/p1-t10-builders")[0];
  assert.ok(link, "the reader links the task to the Board");
  assert.equal(link.textContent, "p1-t10-builders");
  const other = ids["body-mail"].all((n) => n.tag === "button" && /\bitem\b/.test(n.className) && !/Which unit/.test(n.textContent));
  assert.ok(other.length && other.every((b) => !cls(b, "tchip").length || cls(b, "tchip")[0].hidden), "no chip on a letter with no task");
});

test("Board: a break in an earlier phase is listed under the tasks, not counted in the phase's summary (review of #2, item 8)", async () => {
  const board = () => { const d = boardSample(); d.broken_elsewhere = [{ task: "p1-t1-builders", goal: "p1-clock1", requirements: ["t1-r1"] }];
    return Promise.resolve({ ok: true, json: () => Promise.resolve(d) }); };
  const { ids, settle } = await boot(null, { hash: "#/board", board });
  await settle();
  const older = cls(bd(ids), "bd-older")[0];
  assert.match(text(older), /Broken after done in earlier phases.*t1-r1.*p1-t1-builders.*p1-clock1/);
  assert.equal(older.all((n) => n.tag === "a")[0].attrs.href, "#/roadmap");
  const wrap = cls(bd(ids), "bd")[0];
  assert.ok(wrap.children.indexOf(older) > wrap.children.indexOf(cls(bd(ids), "bd-rows")[0]), "below the tasks");
});

// ---------------------------------------------------------------- the owner's calls of 18:42 and 18:45 (the review of #2)
test("Board: the sign-off banner names the phase's own breaks in red, linking to the task", async () => {
  const board = () => Promise.resolve({ ok: true, json: () => Promise.resolve(signoffSample()) });
  const { ids, settle } = await boot(null, { hash: "#/board", board });
  await settle();
  const ban = cls(bd(ids), "bd-banner")[0];
  const line = cls(ban, "bd-banner-b")[0];
  assert.equal(line.textContent, "1 requirement broken in this phase: t2-r1");
  assert.equal(line.attrs.href, "#/board/p1-t2-builders");
});

test("the page starts on Lanes: no hash, an unknown one, or a remembered Strips or Wall; a remembered view in the bar is kept", async () => {
  const start = async (stored, hash) => {
    const storage = { getItem: (k) => (k === "fleet.view" ? stored : null), setItem() {} };
    const { sandbox } = await boot(null, { hash, storage });
    return sandbox.replaced;
  };
  assert.equal(await start(null, ""), "#/lanes");
  assert.equal(await start("strips", ""), "#/lanes");
  assert.equal(await start("wall", ""), "#/lanes");
  assert.equal(await start("board", ""), "#/board");
  assert.equal(await start("nope", ""), "#/lanes");
});

test("#/strips and #/wall still render, out of the bar", async () => {
  const s = await boot(null, { hash: "#/strips" });
  assert.ok(rowsOf(s.ids).length > 0);
  const w = await boot(null, { hash: "#/wall" });
  assert.ok(cls(w.ids["body-wall"], "tile").length > 0);
});

test("Health: each letter from the wrong sender is listed by its name's parts; yours link to Mail", async () => {
  const health = () => { const d = healthSample(); d.stemLetters = [
    { d: "2026-10-11", sender: "pipeworks", to: "amelia", task: "p1-t2-builders", order: null, stem: "a work package", mail_id: "2026-10-11-pipeworks-t2-for-you" },
    { d: "2026-10-11", sender: "vault", to: "pipeworks", task: "p1-t2-builders", order: "wo7", stem: "a work package", mail_id: null }];
    d.days.forEach((r) => { r.stems = r.stems || 0; r.badStem = r.badStem || 0; });
    d.days.find((r) => r.d === "2026-10-11").badStem = 2;
    return Promise.resolve({ ok: true, json: () => Promise.resolve(d) }); };
  const { ids, settle } = await boot(null, { hash: "#/health", health });
  await settle();
  const list = cls(ids["body-health"], "stem-list")[0];
  assert.ok(list, "the list under the row");
  // v17.11 (K3): a row's date as mm-dd, the brief's "builders to orchestrator · 11-20 × 14"
  assert.match(text(list), /a work package from pipeworks to amelia · p1-t2-builders · 10-11/);
  assert.ok(text(list).includes("a work package from vault to pipeworks · p1-t2-builders · " + "wo7 · 10-11"));
  const links = list.all((n) => n.tag === "a");
  assert.deepEqual(links.map((a) => a.attrs.href), ["#/mail/2026-10-11-pipeworks-t2-for-you"]);
});

test("v15 K9: History's 4 weeks and All read daily bins; All starts at the first record and does not step", async () => {
  const h = await bootHistory();
  const btn = (label) => hb(h.ids).all((n) => n.tag === "button" && n.textContent === label)[0];
  const earlier = hb(h.ids).all((n) => n.tag === "button" && n.getAttribute("aria-label") === "Earlier")[0];
  const later = hb(h.ids).all((n) => n.tag === "button" && n.getAttribute("aria-label") === "Later")[0];
  btn("4 weeks").fire("click"); await h.settle();
  // v15 re-review: a reset marker near the right edge puts its label on its left, so a phone never scrolls sideways
  const rs = cls(hb(h.ids), "reset");
  assert.ok(rs.length >= 1 && rs.every((r) => r.className.split(" ").includes("flip")), "the 8 Oct reset sits near the right edge");
  let q = new URL("http://x" + h.asked.at(-1)).searchParams;
  assert.equal(q.get("bin"), "1440");
  assert.equal(Date.parse(q.get("to")) - Date.parse(q.get("from")), 28 * 864e5);
  btn("All").fire("click"); await h.settle();
  q = new URL("http://x" + h.asked.at(-1)).searchParams;
  assert.deepEqual([q.get("from"), q.get("bin")], ["all", "1440"]);
  assert.equal(earlier.disabled, true); assert.equal(later.disabled, true);
});

// v16.1 (K1): old letters behind a toggle, its state remembered in this browser (and nothing breaks without storage)
// ---------------------------------------------------------------- v17.5 (K3): Mail between agents
// The snapshot's mail_edges (the collector's: counts and times only) for the toy factory, at the sample's now.
const NOW_MS = Date.parse(snapshot.now);
const ago = (min) => new Date(NOW_MS - min * 60000).toISOString();
const lt = (min, unread) => ({ t: ago(min), unread: !!unread, owed: true });
const mailEdge = (from, to, letters) => ({ from, to, count: letters.length, unread: letters.filter((l) => l.unread).length,
  read: letters.filter((l) => !l.unread).length, owed: letters.length, oldest: letters[0].t,
  oldest_unread: (letters.find((l) => l.unread) || {}).t || null, letters });
const withEdges = (s) => {
  s.mail_edges = [
    mailEdge("orchestrator", "pipeworks", [lt(37), lt(30), lt(20, true), lt(10), lt(9), lt(8), lt(7), lt(6), lt(2, true)]),
    mailEdge("orchestrator", "sandpit", [lt(2, true)]),
    mailEdge("vault", "amelia", [lt(60 * 30)]),
    mailEdge("parcels", "vault", [lt(90, true)]),
  ];
};
const withOld = (s) => { withEdges(s); s.mail_edges.push(mailEdge("trove", "graph", [lt(60 * 24 * 9)])); };
// SVG nodes carry their class as an attribute
const scls = (n, c) => n.all((x) => (x.getAttribute("class") || x.className || "").split(" ").includes(c));
const mgPanel = (ids) => cls(ids["body-mail"], "waits")[0];
const nodeOf = (g, name) => scls(g, "mg-n").find((n) => scls(n, "mg-name")[0].textContent === name);
const onNames = (g) => scls(g, "mg-n").filter((n) => /\bon\b/.test(n.getAttribute("class"))).map((n) => scls(n, "mg-name")[0].textContent).sort();
const tracing = (g) => /\btracing\b/.test(scls(g, "mg-svg")[0].getAttribute("class"));
const mgStore = () => { const saved = {}; return { saved, getItem: (k) => (k in saved ? saved[k] : null), setItem: (k, v) => { saved[k] = String(v); }, removeItem: (k) => { delete saved[k]; } }; };

test("v17.5 K3: Mail opens with the mail graph: every agent a node, a link per open pair, the strip under it", async () => {
  const { ids } = await boot(withEdges, { hash: "#/mail" });
  const b = ids["body-mail"], g = mgPanel(ids);
  assert.equal(b.children[0], g, "the panel sits at the top of Mail");
  assert.equal(cls(g, "wk")[0].textContent, "Mail between agents");
  assert.equal(scls(g, "mg-n").length, 10, "the owner and the toy factory's nine agents");
  assert.equal(scls(g, "mg-l").length, 4);
  assert.deepEqual(scls(g, "mg-c").map((c) => c.textContent), ["1", "1", "9", "1"]);
  assert.match(nodeOf(g, "amelia").getAttribute("class"), /\baccent\b/, "the owner's node while anything waits on them");
  assert.match(nodeOf(g, "trove").getAttribute("class"), /\bdim\b/, "no link: dim");
  assert.match(nodeOf(g, "vault").getAttribute("transform"), /^translate\([\d.]+ [\d.]+\)$/);
  assert.equal(scls(g, "mg-l").filter((l) => /\bred\b/.test(l.getAttribute("class"))).length, 1, "vault → amelia, 30 h");
  assert.equal(scls(g, "mg-dot").length, 3, "a dot on each link holding an unread letter");
  assert.match(cls(g, "mg-strip")[0].textContent, /orchestrator: 9 to pipeworks \(2 unread, 7 read, oldest 37 m\) · 1 to sandpit \(unread 2 m\)/);
  assert.deepEqual(cls(g, "mg-sl").map((a) => [a.textContent, a.getAttribute("href")]), [["1 to amelia (read, oldest 1 d)", "#/mail"]]);
  assert.match(scls(g, "mg-svg")[0].getAttribute("aria-label"), /^Mail between agents\. /);
  assert.equal(cls(g, "ws")[0].textContent, "4 links · 12 letters open");
  assert.doesNotMatch(text(g), /\.md\b/, "counts and times only");
});

test("v17.5 K3: with reduced motion the graph is drawn still: no travelling dot", async () => {
  const { ids } = await boot(withEdges, { hash: "#/mail", reduced: true });
  assert.equal(scls(mgPanel(ids), "mg-dot").length, 0);
  assert.equal(scls(mgPanel(ids), "mg-l").length, 4);
});

test("v17.5 K3: letters older than 7 days stay behind show all, which is remembered", async () => {
  const store = mgStore();
  const { ids } = await boot(withOld, { hash: "#/mail", storage: store });
  const g = mgPanel(ids);
  assert.equal(scls(g, "mg-l").length, 4);
  assert.match(cls(g, "ws")[0].textContent, / · 1 older than 7 days hidden$/);
  const t = cls(g, "wall-t")[0];
  assert.equal(t.textContent, "show all");
  t.fire("click");
  assert.equal(store.saved["fleet.waits.all"], "1");
  assert.equal(scls(g, "mg-l").length, 5);
  assert.equal(t.textContent, "hide older");
  const again = await boot(withOld, { hash: "#/mail", storage: store });
  assert.equal(scls(mgPanel(again.ids), "mg-l").length, 5, "remembered in this browser");
});

test("v17.5 K3: pointing at a node traces its links, a click pins it; Escape or empty space clears; a link traces itself", async () => {
  const { ids, sandbox } = await boot(withEdges, { hash: "#/mail" });
  const g = mgPanel(ids), s = scls(g, "mg-svg")[0];
  assert.equal(tracing(g), false);
  nodeOf(g, "sandpit").fire("mouseenter");
  assert.equal(tracing(g), true);
  assert.deepEqual(onNames(g), ["orchestrator", "sandpit"]);
  assert.equal(cls(g, "mg-strip")[0].textContent, "orchestrator: 1 to sandpit (unread 2 m)");
  nodeOf(g, "sandpit").fire("mouseleave");
  assert.equal(tracing(g), false);
  nodeOf(g, "vault").fire("click");
  nodeOf(g, "vault").fire("mouseleave");
  assert.deepEqual(onNames(g), ["amelia", "parcels", "vault"], "pinned: it stays when the pointer leaves");
  assert.equal(nodeOf(g, "vault").getAttribute("tabindex"), "0");
  sandbox.winListeners.keydown.forEach((f) => f({ key: "Escape" }));
  assert.equal(tracing(g), false);
  nodeOf(g, "vault").fire("click");
  s.fire("click", { target: s });
  assert.equal(tracing(g), false, "a click on empty space clears it");
  scls(g, "mg-l").find((l) => l._key === "parcels>vault").fire("mouseenter");
  assert.deepEqual(onNames(g), ["parcels", "vault"]);
  assert.equal(cls(g, "mg-strip")[0].textContent, "parcels: 1 to vault (unread 1 h)");
});

test("v17.5 K3: under 720 px the list, one row per link, the oldest first; on a desktop the switch, remembered", async () => {
  const phone = await boot(withEdges, { hash: "#/mail", width: 600 });
  const g = mgPanel(phone.ids);
  assert.equal(cls(g, "mg-plot")[0].style.display, "none");
  assert.equal(cls(g, "mg-sw")[0].style.display, "none", "no switch on a phone");
  assert.deepEqual(cls(g, "wrow").map((r) => text(r)), ["vault → amelia1 · read · 1 d", "parcels → vault1 · unread · 1 h",
    "orchestrator → pipeworks9 · 2 unread · 7 read · 37 m", "orchestrator → sandpit1 · unread · 2 m"]);
  const store = mgStore();
  const desk = await boot(withEdges, { hash: "#/mail", width: 1280, storage: store });
  const d = mgPanel(desk.ids);
  assert.equal(cls(d, "mg-list")[0].style.display, "none");
  cls(d, "mg-v").find((b) => b.textContent === "list").fire("click");
  assert.equal(store.saved["fleet.mail.view"], "list");
  assert.equal(cls(d, "wrow").length, 4);
  const again = await boot(withEdges, { hash: "#/mail", width: 1280, storage: store });
  assert.equal(cls(mgPanel(again.ids), "mg-plot")[0].style.display, "none", "remembered in this browser");
});

test("v17.5 K3: a dragged node stays where it is left, remembered; reset layout forgets", async () => {
  const store = mgStore();
  const { ids } = await boot(withEdges, { hash: "#/mail", storage: store });
  const g = mgPanel(ids), s = scls(g, "mg-svg")[0];
  nodeOf(g, "trove").fire("pointerdown");
  s.fire("pointermove", { clientX: 100, clientY: 10 });
  s.fire("pointerup");
  const kept = JSON.parse(store.saved["fleet.mail.places"]);
  assert.deepEqual(Object.keys(kept), ["trove"]);
  assert.equal(kept.trove.x, 100);
  assert.match(nodeOf(g, "trove").getAttribute("transform"), /^translate\(100\.0 /);
  const reset = cls(g, "mg-reset")[0];
  assert.notEqual(reset.style.display, "none");
  reset.fire("click");
  assert.equal(store.saved["fleet.mail.places"], undefined, "forgotten");
  const broken = { getItem() { throw new Error("blocked"); }, setItem() { throw new Error("blocked"); }, removeItem() { throw new Error("blocked"); } };
  const b = await boot(withEdges, { hash: "#/mail", storage: broken });
  nodeOf(mgPanel(b.ids), "trove").fire("pointerdown");
  scls(mgPanel(b.ids), "mg-svg")[0].fire("pointermove", { clientX: 50, clientY: 5 });
  scls(mgPanel(b.ids), "mg-svg")[0].fire("pointerup");
  assert.match(nodeOf(mgPanel(b.ids), "trove").getAttribute("transform"), /^translate\(50\.0 /, "a storage that throws is no place to keep it");
});

test("v17.5 K3: a mail_edges event redraws the links", async () => {
  const h = await bootEs({ hash: "#/mail" });
  await h.settle();
  const g = mgPanel(h.ids);
  assert.equal(scls(g, "mg-l").length, 0);
  assert.equal(cls(g, "ws")[0].textContent, "No mail open between agents.");
  const s = {}; withEdges(s);
  h.es().emit("mail_edges", { mail_edges: s.mail_edges });
  assert.equal(scls(g, "mg-l").length, 4);
});

// ---------------------------------------------------------------- v16.6 (K1): one snapshot, one meaning per word
// A server whose vault changes between two polls: state 1, then a task claimed (state 2). Both documents carry the
// build's stamp, as board_source builds them.
function twoStates() {
  const server = { n: 1 };
  const board = () => {
    const d = boardSample();
    d.snapshot = "s" + server.n;
    if (server.n === 2) { d.goal.progress.in_progress += 1; d.goal.progress.to_do -= 1; }
    return d;
  };
  const roadmap = () => {
    const d = roadmapSample();
    d.snapshot = "s" + server.n;
    const cur = d.goals.find((g) => g.place === "current");
    if (server.n === 2) { cur.progress.in_progress += 1; cur.progress.to_do -= 1; }
    return d;
  };
  const ok = (f) => () => Promise.resolve({ ok: true, json: () => Promise.resolve(f()) });
  return { server, opts: { board: ok(board), roadmap: ok(roadmap) } };
}
const go = async (b, hash) => { b.sandbox.location.hash = hash; b.sandbox.winListeners.hashchange.forEach((f) => f()); await b.settle(); };
const underOf = (root) => text(cls(root, "bd-under")[0]);

test("v16.6: a task claimed between two polls shows the same counts on both screens after the next event", async () => {
  const { server, opts } = twoStates();
  const b = await boot(null, Object.assign({ hash: "#/board", es: true }, opts));
  await b.settle();
  assert.match(underOf(bd(b.ids)), /^2 of 9 tasks done · 3 in progress · 2 held · 2 to do/);
  await go(b, "#/roadmap");
  assert.match(underOf(rm(b.ids)), /^2 of 9 tasks done · 3 in progress · 2 held · 2 to do/);
  server.n = 2;
  b.es().emit("board", { snapshot: "s2" });
  await b.settle();
  assert.match(underOf(rm(b.ids)), /^2 of 9 tasks done · 4 in progress · 2 held · 1 to do/, "the Roadmap redraws on the event");
  await go(b, "#/board");
  assert.equal(underOf(bd(b.ids)).split(" · ").slice(0, 4).join(" · "), underOf(rm(b.ids)).split(" · ").slice(0, 4).join(" · "),
    "the Board reads the same snapshot when it opens, not its copy of a minute ago");
});

test("v16.6: with no event, the screen opened second catches up with the newer snapshot the first one read", async () => {
  const { server, opts } = twoStates();
  const b = await boot(null, Object.assign({ hash: "#/roadmap" }, opts));
  await b.settle();
  server.n = 2;
  await go(b, "#/board");
  assert.match(underOf(bd(b.ids)), /4 in progress/);
  const before = b.fetches.filter((u) => u.startsWith("/api/roadmap")).length;
  await go(b, "#/roadmap");
  assert.equal(b.fetches.filter((u) => u.startsWith("/api/roadmap")).length, before + 1, "its copy was older: read again");
  assert.match(underOf(rm(b.ids)), /4 in progress/);
});

test("v16.6: an unchanged snapshot is not read again when the view opens", async () => {
  const { opts } = twoStates();
  const b = await boot(null, Object.assign({ hash: "#/roadmap", es: true }, opts));
  await b.settle();
  await go(b, "#/board");
  b.es().emit("board", { snapshot: "s1" });
  await b.settle();
  const n = b.fetches.filter((u) => u.startsWith("/api/")).length;
  await go(b, "#/roadmap");
  assert.equal(b.fetches.filter((u) => u.startsWith("/api/")).length, n);
});

test("v16.6: the summary's stuck parts link to the lanes of the agents they name; the legend says which is which", async () => {
  const board = () => {
    const d = boardSample();
    Object.assign(d.summary, { stuck: 3, stale: 3, loop: 0, stale_agents: ["parcels"], loop_agents: [] });
    return Promise.resolve({ ok: true, json: () => Promise.resolve(d) });
  };
  const b = await boot(null, { hash: "#/board", board });
  await b.settle();
  const line = cls(bd(b.ids), "bd-summary")[0];
  assert.match(text(line), /3 waiting on a stale agent \(parcels\) · 0 in a loop · /);
  const a = line.all((n) => n.tag === "a" && n.attrs.href === "#/lanes/parcels");
  assert.equal(a.length, 1);
  assert.equal(a[0].textContent, "parcels");
  const key = text(cls(bd(b.ids), "bd-key")[0]);
  assert.match(key, /stuck: waiting on a stale agent or in a loop, whatever its state/);
  assert.match(key, /held, not stuck/);
  assert.doesNotMatch(key, /held: loop or stale/, "one word, one meaning");
});

test("v16.6: #/lanes/<agent> opens the Lanes and marks that agent's lane", async () => {
  const b = await boot(null, { hash: "#/lanes/parcels" });
  await b.settle();
  const views = b.documentStub.querySelectorAll(".view");
  assert.equal(views.find((v) => v.attrs["data-view"] === "lanes").hidden, false);
  const lane = cls(b.ids["body-lanes"], "lane").find((n) => /^parcels,/.test(n.attrs["aria-label"] || ""));
  assert.match(lane.className, /\bhl\b/);
});

test("v16.6: the Roadmap carries the Board's key for its bars", async () => {
  const b = await boot(null, { hash: "#/roadmap" });
  await b.settle();
  assert.match(text(cls(rm(b.ids), "bd-key")[0]), /stuck: waiting on a stale agent or in a loop, whatever its state/);
});

// ---------------------------------------------------------------- v16.6 (K2): each lane says what its agent is on
test("v16.6: a lane's line under the agent's name, its task linked to the Board; the session's own task as before", async () => {
  const on = { task: "p1-t4-builders", wo: "wo12", stage: "tests", activity: "writing tests", activity_since: null, activity_last: null,
    letter: null, run: null, idle_since: null };
  const b = await boot((snap) => { snap.agents.find((a) => a.id === "parcels").on = on; }, { hash: "#/lanes" });
  await b.settle();
  const lane = cls(b.ids["body-lanes"], "lane").find((n) => /^parcels,/.test(n.attrs["aria-label"] || ""));
  const line = cls(lane, "on")[0];
  assert.ok(line, "a line in the lane");
  assert.ok(cls(lane, "who")[0].all((n) => n === line).length, "under the agent's name");
  assert.equal(text(line), "p1-t4-builders · wo12 · tests · writing tests");
  assert.equal(line.all((n) => n.tag === "a")[0].attrs.href, "#/board/p1-t4-builders");
  assert.equal(text(cls(lane, "task")[0]), "no active task", "the session's own task list shows as before");
  const vault = cls(b.ids["body-lanes"], "lane").find((n) => /^vault,/.test(n.attrs["aria-label"] || ""));
  assert.equal(text(cls(vault, "task")[0]), "Reconcile vault index after TOYWORKS docs restructure");
  assert.equal(cls(vault, "on")[0].hidden, true, "no line from the collector: none shown");
});

test("v16.6: an agent event carrying a new line redraws it in place", async () => {
  const b = await boot(null, { hash: "#/lanes", es: true });
  await b.settle();
  b.es().open();
  const a = JSON.parse(JSON.stringify(snapshot.agents.find((x) => x.id === "parcels")));
  a.on = { task: null, wo: null, stage: null, activity: null, activity_since: null, activity_last: null,
    letter: { slug: "store-question", sender: "vault" }, run: null, idle_since: null };
  b.es().emit("agent", a);
  b.advance(1);
  const lane = cls(b.ids["body-lanes"], "lane").find((n) => /^parcels,/.test(n.attrs["aria-label"] || ""));
  assert.equal(text(cls(lane, "on")[0]), "answering store-question from vault");
});

// ---- v17.3, the watch addendum (A2, 5): the fleet alarm is a red banner at the top of every screen until it clears
const ALARM = { line: "5 of 9 sessions have not answered since 23:31. Check the login, the network and the machine.",
  since: "2026-10-09T23:31:00-04:00", cause: null };
test("v17.3: the snapshot's alarm shows as a banner over every view; none, no banner", async () => {
  let h = await boot((s) => { s.alarm = ALARM; });
  assert.equal(h.ids["alarm-banner"].hidden, false);
  assert.equal(h.ids["alarm-banner"].textContent, "Alarm: " + ALARM.line);
  h = await boot((s) => { s.alarm = null; });
  assert.equal(h.ids["alarm-banner"].hidden, true);
  h = await boot();
  assert.equal(h.ids["alarm-banner"].hidden, true, "a snapshot from before v17.3: no banner");
});
test("v17.3: an alarm event raises and clears the banner without a reload", async () => {
  const h = await bootEs();
  assert.equal(h.ids["alarm-banner"].hidden, true);
  h.es().emit("alarm", ALARM);
  assert.equal(h.ids["alarm-banner"].hidden, false);
  assert.match(h.ids["alarm-banner"].textContent, /5 of 9 sessions/);
  h.es().emit("alarm", null);
  assert.equal(h.ids["alarm-banner"].hidden, true);
});

// ---------------------------------------------------------------- v17.11 (K1): a summary on top, the long list last
test("v17.11 K1: Health's section order: the summary first, the full lists last; 40 stuck letters fold at 8", async () => {
  const health = () => { const d = healthSample();
    d.now = "2026-10-12T12:00:00-04:00";
    d.stuck = Array.from({ length: 40 }, (_, i) => ({ agent: "pipeworks", letter: "2026-10-0" + (i % 9 + 1) + "-vault-n" + i + ".md", pokes: 3,
      since: "2026-10-0" + (i % 9 + 1) + "T09:00:00-04:00" }));
    return Promise.resolve({ ok: true, json: () => Promise.resolve(d) }); };
  const { ids, settle } = await boot(null, { hash: "#/health", health });
  await settle();
  const body = ids["body-health"];
  const sig = cls(body, "hb-signals")[0];
  assert.equal(cls(sig, "hb-sig").filter((p) => /^stuck: /.test(text(p))).length, 1, "one summary line on top");
  assert.match(text(sig), /stuck: 40 letters, 1 agent, the oldest 11 d/);
  const sections = body.all((n) => n.tag === "section").map((n) => n.attrs["aria-label"]);
  assert.equal(sections[sections.length - 1], "The full lists", "the long list is the page's last section");
  const last = cls(body, "hb-last")[0];
  assert.equal(cls(last, "hb-sig").length, 8, "8 of the agent's 40, then show all");
  assert.match(text(last), /show all 40/);
});

// ---------------------------------------------------------------- v17.11 (K2): one outlier does not set the scale
test("v17.11 K2: a day of 4,000 letter files is clipped with its number, and the full-scale switch draws it as before", async () => {
  const health = () => { const d = healthSample();
    const day = d.days.filter((r) => r.wd)[d.days.filter((r) => r.wd).length - 5];
    day.files = 4000;
    return Promise.resolve({ ok: true, json: () => Promise.resolve(d) }); };
  const { ids, settle } = await boot(null, { hash: "#/health", health });
  await settle();
  const body = ids["body-health"];
  const brk = () => cls(body, "brk");
  assert.ok(brk().some((b) => text(b) === "4,000"), "the clipped day's real number at the top edge");
  const sw = cls(body, "hb-full").filter((b) => b.attrs["data-hk"] === "full:mail")[0];
  assert.ok(sw, "the switch is there while a point is over the top");
  assert.equal(text(sw), "full scale");
  sw.fire("click");
  await settle();
  assert.equal(brk().filter((b) => text(b) === "4,000").length, 0, "full scale: nothing over the top");
  assert.equal(text(cls(body, "hb-full").filter((b) => b.attrs["data-hk"] === "full:mail")[0]), "fitted scale");
});

// ---------------------------------------------------------------- V20 (H5): the owner's halt, shown
const HALT = { halted: true, since: "2026-10-09T08:30:00-04:00", why: "the update is built", now: false, unknown: false,
  spans: [{ from: "2026-10-09T08:30:00-04:00", to: null, why: "the update is built", now: false }],
  days: { "2026-10-09": 32 }, interrupted: { sessions: [{ agent: "builders", order: "wo7", uncommitted: 3,
    at: "2026-10-09T08:31:00-04:00" }], skipped: 0 } };
const HALT_LINE = "Halted by the owner since Fri 09 Oct 08:30: the update is built";
const laneHalt = (ids) => cls(ids["body-lanes"], "lanes-halt")[0];

test("H5: Lanes says the factory is halted by the owner, since when, with the reason", async () => {
  const { ids } = await boot((s) => { s.halt = HALT; }, { hash: "#/lanes" });
  assert.ok(laneHalt(ids) && !laneHalt(ids).hidden, "the line is shown");
  assert.equal(laneHalt(ids).textContent, HALT_LINE);
});

test("H5: Lanes says nothing of a halt when there is none, and shows one at once from a halt event", async () => {
  const h = await boot((s) => { s.halt = { halted: false, spans: [], days: {}, interrupted: null }; }, { hash: "#/lanes", es: true });
  h.es().open();
  await h.settle();
  assert.ok(!laneHalt(h.ids) || laneHalt(h.ids).hidden);
  h.es().emit("halt", HALT);
  assert.equal(laneHalt(h.ids).textContent, HALT_LINE);
  assert.equal(laneHalt(h.ids).hidden, false);
  h.es().emit("halt", { halted: false, spans: [], days: {}, interrupted: null });
  assert.equal(laneHalt(h.ids).hidden, true);
});

const stillWork = (gate, pace) => okWork(() => { const w = workSample(); w.health.gate = gate; w.health.pace = pace; return w; });
const PACE_HOLD = { holding: true, used: 60, line: 21, ceiling: 87, words: "holding to the pace: 60 points of the week used, the line at 21, the ceiling 87; picking resumes at 18:00" };

test("H5 (ruling 9): Health's top gives one reason nothing moves, the halt; the gate and the pace below it, smaller", async () => {
  const { ids, settle } = await boot((s) => { s.halt = HALT; }, { hash: "#/health",
    work: stillWork({ shut: true, state: "gated", used: 91.2, threshold: 87, limit: "seven_day" }, PACE_HOLD) });
  await settle();
  const still = cls(ids["body-health"], "hw-still")[0];
  assert.ok(still, "drawn");
  const main = still.parentNode;
  assert.ok(main.children.indexOf(still) < main.children.indexOf(cls(ids["body-health"], "hw-top")[0]), "above everything else");
  assert.equal(cls(still, "hw-still-main")[0].textContent, HALT_LINE);
  assert.deepEqual(cls(still, "hw-still-also").map((n) => n.textContent), [
    "The usage gate is shut: the seven_day limit at 91.2% used, the threshold 87%", "Pace: " + PACE_HOLD.words]);
  assert.match(text(still), /a resume under them moves nothing until they lift/);
  assert.match(text(still), /Interrupted by the halt at 08:31: builders on wo7, 3 uncommitted changes in its repository/);
  assert.equal(cls(ids["body-health"], "hw-pace").length, 0, "the pace hold is said once, in the reasons");
});

// v20.4 (K3): a poke done no longer clears the note: it says what happened in its place
test("H-11: a refused Poke says why beside the button; a poke done says what happened instead", async () => {
  const refusal = "not poked: the factory is halted since 2026-10-09 08:30 -04:00 (the update is built); nothing is typed until the owner runs factory resume";
  let answer = refusal;
  const { ids, settle } = await boot((s) => { s.halt = HALT; }, { hash: "#/lanes", post: () => okJson({ poke: answer }) });
  await settle();
  const ln = cls(ids["body-lanes"], "lane")[0];
  const btn = cls(ln, "poke-btn")[0], note = cls(ln, "poke-said")[0];
  assert.ok(note && note.hidden, "nothing beside the button before a poke");
  btn.fire("click");
  await settle();
  assert.equal(note.hidden, false);
  assert.equal(note.textContent, refusal);
  assert.equal(btn.textContent, "Poke");
  answer = "builders: typed; its turn started";
  btn.fire("click");
  await settle();
  assert.equal(note.hidden, false, "a poke done says what happened");
  assert.equal(note.textContent, answer, "in place of the refusal");
});

// Package 19 (M-8): the note clears when the page next reads the halt as lifted, from a halt event or a snapshot,
// not only on the next poke or a reload; a reading still halted keeps it
test("M-8: a refused Poke's note clears when the page next reads the halt as lifted", async () => {
  const refusal = "not poked: the factory is halted since 2026-10-09 08:30 -04:00 (the update is built); nothing is typed until the owner runs factory resume";
  const h = await boot((s) => { s.halt = HALT; }, { es: true, hash: "#/lanes", post: () => okJson({ poke: refusal }) });
  h.es().open();
  await h.settle();
  const lane = () => cls(h.ids["body-lanes"], "lane").find((l) => cls(l, "nm")[0].textContent === "orchestrator");
  const note = () => cls(lane(), "poke-said")[0];
  cls(lane(), "poke-btn")[0].fire("click");
  await h.settle();
  assert.equal(note().hidden, false);
  assert.equal(note().textContent, refusal);
  h.es().emit("halt", HALT);
  await h.settle();
  assert.equal(note().hidden, false, "still halted: the note stays");
  h.es().emit("halt", { halted: false, since: null, why: null, now: false, unknown: false,
    spans: [{ from: "2026-10-09T08:30:00-04:00", to: "2026-10-09T09:00:00-04:00", why: "the update is built", now: false }],
    days: { "2026-10-09": 30 }, interrupted: null });
  await h.settle();
  assert.equal(note().hidden, true, "the halt event read as lifted clears it");
  // halted again, refused again; then a snapshot without the halt (the stream dropped across the resume)
  h.es().emit("halt", HALT);
  cls(lane(), "poke-btn")[0].fire("click");
  await h.settle();
  assert.equal(note().hidden, false);
  h.sandbox.nextSnap = JSON.parse(JSON.stringify(Object.assign({}, snapshot, { halt: null })));
  h.es().error();
  h.es().open();
  await h.settle();
  assert.equal(note().hidden, true, "a snapshot read as not halted clears it");
});

test("H-8: Health's top names who is still working past the halt's grace, from the watcher's own entry", async () => {
  const halt = Object.assign({}, HALT, { interrupted: null, working: { agents: ["builders", "gauges"], at: "2026-10-09T08:41:00-04:00" } });
  const { ids, settle } = await boot((s) => { s.halt = halt; }, { hash: "#/health" });
  await settle();
  const still = cls(ids["body-health"], "hw-still")[0];
  assert.equal(cls(still, "hw-working").length, 1);
  assert.equal(text(cls(still, "hw-working")[0]),
    "Still working past the halt's grace, named by the watcher at 08:41: builders, gauges. Each turn runs to its end; nothing interrupts it.");
  assert.doesNotMatch(text(still), /Interrupted by the halt/);
});

test("H5 (ruling 9): without a halt the gate is the one reason; with none of the three, no reason is drawn", async () => {
  const one = await boot(null, { hash: "#/health", work: stillWork({ shut: true, state: "missing" }, PACE_HOLD) });
  await one.settle();
  const still = cls(one.ids["body-health"], "hw-still")[0];
  assert.equal(cls(still, "hw-still-main")[0].textContent, "The usage gate is shut: its meter cannot be read");
  assert.deepEqual(cls(still, "hw-still-also").map((n) => n.textContent), ["Pace: " + PACE_HOLD.words]);
  const two = await boot(null, { hash: "#/health", work: stillWork({ shut: false, state: "ok" }, null) });
  await two.settle();
  assert.equal(cls(two.ids["body-health"], "hw-still").length, 0);
});

// V20 (H5): every time axis marks the halted spans
test("H5: Lanes lays a halted span over every lane", async () => {
  const { ids } = await boot((s) => { s.halt = HALT; }, { hash: "#/lanes" });
  const lanes = cls(ids["body-lanes"], "lane");
  assert.ok(lanes.length > 0);
  lanes.forEach((l) => {
    const seg = l.all((n) => n.className === "seg halt")[0];
    assert.ok(seg, "a halted span on " + text(cls(l, "nm")[0]));
    assert.equal(seg.style.left, "0%");
    assert.equal(seg.style.width, "100%", "08:30 to now covers the whole 15 minutes");
    assert.match(seg.attrs.title, /^halted by the owner since Fri 09 Oct 08:30/);
  });
  const none = await boot(null, { hash: "#/lanes" });
  assert.equal(cls(none.ids["body-lanes"], "lane")[0].all((n) => n.className === "seg halt").length, 0);
});

const HIST_HALT = { halted: false, since: null, why: null, now: false, unknown: false,
  spans: [{ from: "2026-10-10T10:00:00-04:00", to: "2026-10-10T14:00:00-04:00", why: "a quiet test", now: false }],
  days: { "2026-10-10": 240 }, interrupted: null };
test("H5: History marks the halted span over its chart and its burn bars", async () => {
  const h = await boot((s) => { atHistoryMoment(s); s.halt = HIST_HALT; }, { es: true, hash: "#/history",
    history: (url) => respond(weekDoc(url)) });
  h.es().open();
  await h.settle();
  // the per-agent rows' own bands (H-10 of the halt review) are counted in their own test
  const bands = cls(hb(h.ids), "hhalt").filter((b) => !hasCls(b.parentNode.parentNode, "hcells"));
  assert.equal(bands.length, 2, "over the usage chart and the burn bars");
  bands.forEach((b) => assert.ok(Math.abs(parseFloat(b.style.width) - 4 / 168 * 100) < 0.02, b.style.width));
  assert.equal(bands[0].attrs.title, "halted by the owner from Sat 10 Oct 10:00 to Sat 10 Oct 14:00: a quiet test; nothing moved and no alarm fired");
  // the strip's band and its halt and resume ticks: efficiency-logic's timeline (tests/halt_h5_axes.test.js), which
  // this stub page does not load
});

test("H5: Health's daily charts mark a halted day with its minutes", async () => {
  const halt = Object.assign({}, HALT, { days: { "2026-11-15": 240, "2026-10-09": 32 } });
  const { ids, settle } = await boot((s) => { s.halt = halt; }, { hash: "#/health", work: okWork() });
  await settle();
  const top = cls(ids["body-health"], "hw-top")[0];
  const halted = cls(top, "hw-col").filter((c) => c.className.split(" ").includes("halt"));
  assert.ok(halted.length >= 1, "the orders-confirmed chart");
  assert.match(halted[0].title, /^2026-11-15: .* · halted 4 h$/);
  const hlt = cls(ids["body-health"], "hb-hlt");
  assert.ok(hlt.length >= 1, "the mail panel's daily chart");
  assert.match(hlt[0].title, /^2026-10-09: halted 32 min$/);
});

// V20 halt review, H-10: one legend key for the hatch, shown only when the window holds a span; the per-agent rows
// marked; a daily column hatched by the day's share
const haltKey = (root) => root.all((n) => n.className === "lg-halt-key")[0];
test("H-10: Lanes' legend has the halt's key while a span is in the window, and none without", async () => {
  const { ids } = await boot((s) => { s.halt = HALT; }, { hash: "#/lanes" });
  const k = haltKey(ids["body-lanes"]);
  assert.ok(k && !k.hidden, "the key is shown");
  assert.equal(text(k), "halted by the owner");
  assert.equal(cls(k, "lg-halt").length, 1);
  const none = await boot(null, { hash: "#/lanes" });
  const k0 = haltKey(none.ids["body-lanes"]);
  assert.ok(!k0 || k0.hidden, "no key without a halt");
});

test("H-10: History's legend has the key, and every per-agent row is marked with the band", async () => {
  const h = await boot((s) => { atHistoryMoment(s); s.halt = HIST_HALT; }, { es: true, hash: "#/history",
    history: (url) => respond(weekDoc(url)) });
  h.es().open();
  await h.settle();
  const k = haltKey(hb(h.ids));
  assert.ok(k && !k.hidden);
  const rows = cls(hb(h.ids), "hm");
  assert.ok(rows.length > 0);
  rows.forEach((r) => {
    const b = cls(r, "hhalt");
    assert.equal(b.length, 1, "a band on " + text(cls(r, "hnm")[0]));
    assert.ok(Math.abs(parseFloat(b[0].style.width) - 4 / 168 * 100) < 0.02, b[0].style.width);
  });
  const plain = await boot((s) => { atHistoryMoment(s); }, { es: true, hash: "#/history", history: (url) => respond(weekDoc(url)) });
  plain.es().open();
  await plain.settle();
  const k0 = haltKey(hb(plain.ids));
  assert.ok(!k0 || k0.hidden);
  assert.equal(cls(hb(plain.ids), "hhalt").length, 0);
});

test("H-10: Health's daily columns hatch the day's share, with the key under them", async () => {
  const halt = Object.assign({}, HALT, { days: { "2026-11-15": 360, "2026-10-09": 32 } });
  const { ids, settle } = await boot((s) => { s.halt = halt; }, { hash: "#/health", work: okWork() });
  await settle();
  const top = cls(ids["body-health"], "hw-top")[0];
  const col = cls(top, "hw-col").filter((c) => c.className.split(" ").includes("halt"))[0];
  assert.equal(cls(col, "hw-area")[0].style.backgroundSize, "25% 100%", "six hours of the day");
  assert.ok(haltKey(top), "the key under the chart");
  assert.ok(cls(ids["body-health"], "hb-ph").some((p) => haltKey(p)), "and in the daily mail chart's legend");
});

// Package 19 (M-7): the key's swatch, as app.css styles it where each screen draws it (Health's daily-mail legend gave
// it a height of 0). The page's own ancestry from index.html, then the rendered nodes' own, into tests/_css_cascade.js.
const CSS = require("./_css_cascade.js");
function chainOf(n, view) {
  const out = [];
  for (let p = n; p && p.attrs.id !== "body-" + view; p = p.parentNode) out.unshift({ tag: p.tag, id: p.attrs.id || null, classes: p.className.split(" ").filter(Boolean) });
  return [{ tag: "html", classes: [] }, { tag: "body", classes: [] }, { tag: "main", id: "main", classes: [] },
    { tag: "section", id: "view-" + view, classes: ["view"] }, { tag: "div", id: "body-" + view, classes: ["vbody"] }].concat(out);
}
function swatches(root, view) {
  const css = rd("app.css");
  return cls(root, "lg-halt").map((i) => {
    const chain = chainOf(i, view);
    return { where: chain.slice(5, -2).map((c) => c.tag + (c.classes.length ? "." + c.classes.join(".") : "")).join(" > "),
      width: CSS.value(css, chain, "width").value, height: CSS.value(css, chain, "height").value };
  });
}
test("M-7: the halt key's swatch is 16 x 12 px wherever a screen draws it, Health's daily-mail legend included", async () => {
  const halt = Object.assign({}, HALT, { days: { "2026-11-15": 360, "2026-10-09": 32 } });
  const hl = await boot((s) => { s.halt = halt; }, { hash: "#/health", work: okWork() });
  await hl.settle();
  const health = swatches(hl.ids["body-health"], "health");
  assert.ok(health.some((s) => /hb-legend/.test(s.where)), "the daily-mail legend has the key: " + health.map((s) => s.where).join("; "));
  assert.ok(health.length >= 2, "and a chart's key besides");
  const ln = await boot((s) => { s.halt = HALT; }, { hash: "#/lanes" });
  const h = await boot((s) => { atHistoryMoment(s); s.halt = HIST_HALT; }, { es: true, hash: "#/history",
    history: (url) => respond(weekDoc(url)) });
  h.es().open();
  await h.settle();
  const all = health.concat(swatches(ln.ids["body-lanes"], "lanes"), swatches(hb(h.ids), "history"));
  all.forEach((s) => assert.deepEqual([s.width, s.height], ["16px", "12px"], s.where));
});

// ---- V20 (H5): no alarm fires because of a halt: a held alarm raises no banner, from the snapshot or from an event
test("V20 H5: a held alarm raises no banner", async () => {
  const held = Object.assign({}, ALARM, { held: true });
  const h = await boot((s) => { s.alarm = held; }, { es: true });
  assert.equal(h.ids["alarm-banner"].hidden, true);
  await h.settle();
  h.es().open();
  h.es().emit("alarm", ALARM);
  assert.equal(h.ids["alarm-banner"].hidden, false, "an alarm not held still shows");
  h.es().emit("alarm", held);
  assert.equal(h.ids["alarm-banner"].hidden, true);
});

// V20 addendum (package 20), check before sending: behind Tailscale Serve on a port of its own, the stream and every
// request the page makes name no address: each is a path, so the browser sends it to the page's own origin, port and all
test("v20 port: the stream and its reconnect use the page's own origin, on a public host with a port", async () => {
  const h = await bootEs({ host: "monitor.example-tailnet.invalid:8766" });
  assert.equal(h.es().url, "/events");
  const n = FakeEventSource.all.length;
  h.es().error(true);                 // closed by the browser: the page reopens it itself
  h.advance(3);
  assert.equal(FakeEventSource.all.length, n + 1);
  assert.equal(h.es().url, "/events");
  await h.settle();
  assert.ok(h.fetches.length > 0);
  for (const url of h.fetches) assert.match(url, /^\/(?!\/)/, url);
});

// ---------------------------------------------------------------- v2.0.0 (part 5, K3): the owner answers on the board
const askedSample = (items) => ({ now: 2000000, enabled: true, max_chars: 8000, items: items || [
  { kind: "question", id: "q1", text: "Which clock does the store read?", why: "the first read", by: "builders", holds: ["p1-t2-wo1-store"],
    since: 1996400, default: "the tick clock", choices: ["the tick clock", "the wall clock"] },
  { kind: "gap", id: "gap7", text: "Within a second, or within a tick?", why: "no line says", by: "vault", holds: [], since: null, default: null, choices: [] }] });
const answerJson = (doc, status) => Promise.resolve({ ok: !status || status < 400, status: status || 200, json: () => Promise.resolve(doc) });
const askCards = (ids) => cls(bd(ids), "wk-q");
const askBtn = (n, re) => n.all((x) => x.tag === "button" && re.test(x.textContent))[0];
const clickOn = (n) => (n.listeners.click || []).forEach((f) => f({ preventDefault() {} }));

test("Board: a question shows what is asked, what it holds, the choices with the asker's own marked, and a box", async () => {
  const { ids, settle } = await boot(null, { hash: "#/board", work: okWork(), answers: () => answerJson(askedSample()) });
  await settle();
  const [q, gap] = askCards(ids);
  assert.match(text(q), /q1 · Question, from builders · 1h.*Which clock does the store read\?.*the first read.*Holds up p1-t2-wo1-store/);
  assert.deepEqual(cls(q, "wk-q-pick").map((b) => b.textContent), ["the tick clock (the asker's own)", "the wall clock"]);
  assert.equal(askBtn(q, /Send this answer/).disabled, true, "nothing to send yet");
  assert.match(text(gap), /gap7 · Gap raised to you, from vault.*Holds nothing up/);
  assert.equal(cls(gap, "wk-q-pick").length, 0);
});

test("Board: he picks a choice and sends it, once", async () => {
  let open = askedSample();
  const h = await boot(null, { hash: "#/board", work: okWork(), answers: () => answerJson(open),
    post: () => { open = askedSample(open.items.slice(1)); return answerJson({ answered: "the wall clock" }); } });
  await h.settle();
  clickOn(cls(askCards(h.ids)[0], "wk-q-pick")[1]);
  const send = askBtn(askCards(h.ids)[0], /Send this answer/);
  assert.equal(send.disabled, false);
  clickOn(send); clickOn(send);
  await h.settle();
  const posts = h.posts.filter((p) => p.url === "/api/answers");
  assert.equal(posts.length, 1, "two clicks, one answer");
  assert.deepEqual(JSON.parse(posts[0].init.body), { kind: "question", id: "q1", answer: "the wall clock", since: askedSample().items[0].since || null });
  assert.deepEqual(askCards(h.ids).map((c) => c.attrs["aria-label"]), ["gap7"], "the answered one leaves");
  assert.match(text(bd(h.ids)), /q1: Answered: the wall clock/);
});

test("Board: signed out half way, his words stay in the tab; settled elsewhere, the page says what stands", async () => {
  const saved = {}, session = { getItem: (k) => (k in saved ? saved[k] : null), setItem: (k, v) => { saved[k] = String(v); } };
  let reply = () => answerJson({ error: "unauthorized" }, 401);
  const h = await boot(null, { hash: "#/board", work: okWork(), answers: () => answerJson(askedSample()), session, post: () => reply() });
  await h.settle();
  const write = (words) => { const box = cls(askCards(h.ids)[1], "wk-q-own")[0]; box.value = words; box.listeners.input.forEach((f) => f({}));
    clickOn(askBtn(askCards(h.ids)[1], /Send this answer/)); };
  write("Within a tick, always.");
  await h.settle();
  assert.match(text(askCards(h.ids)[1]), /You are signed out\. Sign in again: your words are kept here\./);
  assert.deepEqual(JSON.parse(saved["fleet.answers"]), { "gap:gap7": { text: "Within a tick, always.", since: 0 } });
  const again = await boot(null, { hash: "#/board", work: okWork(), answers: () => answerJson(askedSample()), session });
  await again.settle();
  assert.equal(cls(askCards(again.ids)[1], "wk-q-own")[0].value, "Within a tick, always.");
  reply = () => answerJson({ error: "gap7 is settled already, by owner: a second" }, 409);
  write("Within a tick, always.");
  await h.settle();
  assert.match(text(askCards(h.ids)[1]), /Not written: gap7 is settled already, by owner: a second/);
});

test("Board: a card he is in is not drawn again under him, by a refresh or by another answer coming back", async () => {
  let back;
  const h = await boot(null, { hash: "#/board", work: okWork(), answers: () => answerJson(askedSample()),
    post: () => new Promise((r) => { back = () => r({ ok: true, status: 200, json: () => Promise.resolve({ answered: "the tick clock" }) }); }) });
  await h.settle();
  const box = (n) => cls(askCards(h.ids)[n], "wk-q-own")[0];
  clickOn(cls(askCards(h.ids)[0], "wk-q-pick")[0]);
  clickOn(askBtn(askCards(h.ids)[0], /Send this answer/));
  const mine = box(1);
  h.documentStub.activeElement = mine;             // he writes the next answer while the first is on its way
  back();
  await h.settle();
  h.sandbox.FleetBoard.redraw();
  assert.ok(box(1) === mine, "the same box, and his cursor in it");
  const send = askBtn(askCards(h.ids)[1], /Send this answer/);
  h.documentStub.activeElement = send;             // he tabs to Send: still in the card
  askCards(h.ids)[1].fire("focusout");
  h.advance(1);
  assert.ok(box(1) === mine, "the button he is on stays");
  askCards(h.ids)[1].fire("pointerdown");          // a press held on it, in a browser that gives a button no focus
  h.documentStub.activeElement = null;
  askCards(h.ids)[1].fire("focusout");
  h.advance(1);
  assert.ok(box(1) === mine, "nor under a press");
  h.sandbox.FleetBoard.redraw();
  assert.ok(box(1) === mine, "nor by a refresh that lands under it");
  h.sandbox.winListeners.pointerup.forEach((f) => f({}));
  h.advance(1);
  assert.ok(box(1) !== mine, "drawn once he left it");
  assert.match(text(bd(h.ids)), /Answered: the tick clock/);
  h.sandbox.FleetBoard.redraw();
  assert.ok(box(1), "and it goes on being drawn");
});

test("Board: questions that cannot be read are said to be, first or later; the last list stays", async () => {
  const down = () => answerJson({ error: "the questions could not be read (OSError)" }, 503);
  const first = await boot(null, { hash: "#/board", work: okWork(), answers: down });
  await first.settle();
  assert.match(text(bd(first.ids)), /Questions could not be read: the questions could not be read \(OSError\)/);
  let answers = () => answerJson(askedSample());
  const h = await boot(null, { hash: "#/board", work: okWork(), answers: () => answers() });
  await h.settle();
  answers = down;
  h.advance(61);
  await h.settle();
  assert.equal(askCards(h.ids).length, 2);
  assert.match(text(bd(h.ids)), /could not be read \(OSError\)\. These are from the last read\./);
});

test("Board: a gap raised to him again does not carry the answer he gave the first time", async () => {
  const gap = (since) => askedSample([{ kind: "gap", id: "gap7", text: "Which tick?", holds: [], since, choices: ["the next"] }]);
  let list = gap(1000);
  const h = await boot(null, { hash: "#/board", work: okWork(), answers: () => answerJson(list),
    post: () => { list = askedSample([]); return answerJson({ answered: "the next" }); } });
  await h.settle();
  clickOn(cls(askCards(h.ids)[0], "wk-q-pick")[0]);
  clickOn(askBtn(askCards(h.ids)[0], /Send this answer/));
  await h.settle();
  assert.match(text(bd(h.ids)), /gap7: Answered: the next/);
  list = gap(5000);
  h.advance(61);
  await h.settle();
  assert.equal(askCards(h.ids).length, 1);
  assert.doesNotMatch(text(bd(h.ids)), /Answered:/);
});

test("Board: a refused answer's words and refusal do not come back when the gap is raised to him again", async () => {
  const gap = (since) => askedSample([{ kind: "gap", id: "gap7", text: "Which tick?", holds: [], since, choices: ["the next"] }]);
  let list = gap(1000);
  const h = await boot(null, { hash: "#/board", work: okWork(), answers: () => answerJson(list),
    post: () => { list = askedSample([]); return answerJson({ error: "gap7 is settled already, by owner: a second" }, 409); } });
  await h.settle();
  clickOn(cls(askCards(h.ids)[0], "wk-q-pick")[0]);
  clickOn(askBtn(askCards(h.ids)[0], /Send this answer/));
  await h.settle();
  assert.match(text(bd(h.ids)), /gap7: Not written: gap7 is settled already/, "said, though the card is gone");
  list = gap(5000);
  h.advance(61);
  await h.settle();
  assert.equal(cls(askCards(h.ids)[0], "wk-q-own")[0].value, "");
  assert.doesNotMatch(text(bd(h.ids)), /Not written/);
});

test("Board: a send no answer came back for is told by the next read: written, or his words kept", async () => {
  let list = askedSample(), lost = () => Promise.reject(new Error("Failed to fetch"));
  const h = await boot(null, { hash: "#/board", work: okWork(), answers: () => answerJson(list), post: () => lost() });
  await h.settle();
  const sendIt = () => { clickOn(cls(askCards(h.ids)[0], "wk-q-pick")[0]); clickOn(askBtn(askCards(h.ids)[0], /Send this answer/)); };
  sendIt();                                        // it never arrived: the question still waits
  await h.settle();
  assert.match(text(askCards(h.ids)[0]), /Not written: no answer came back\. Your words are kept: send them again\./);
  assert.equal(cls(askCards(h.ids)[0], "wk-q-own")[0].value, "the tick clock");
  lost = () => { list = askedSample(list.items.slice(1)); return Promise.resolve({ ok: false, status: 502, json: () => Promise.reject(new Error("html")) }); };
  sendIt();                                        // it was written, and the answer was lost on the way back
  await h.settle();
  assert.equal(askCards(h.ids).length, 1);
  assert.match(text(bd(h.ids)), /q1: No longer waiting as you read it: your answer was written, or it was settled elsewhere\..*You wrote: the tick clock/);
  assert.doesNotMatch(text(bd(h.ids)), /q1: Not (sent|written)/);
});

test("Board: words typed for a gap's first raising are not in the box of its second", async () => {
  const gap = (since) => askedSample([{ kind: "gap", id: "gap7", text: "Which tick?", holds: [], since, choices: ["the next"] }]);
  let list = gap(1000);
  const h = await boot(null, { hash: "#/board", work: okWork(), answers: () => answerJson(list) });
  await h.settle();
  const box = cls(askCards(h.ids)[0], "wk-q-own")[0];
  const type = (v) => { box.value = v; (box.listeners.input || []).forEach((f) => f({})); };
  h.documentStub.activeElement = box;
  type("Within a");
  list = gap(5000);
  h.advance(61);
  await h.settle();
  type("Within a tick.");                          // the card he is in is still the first raising's
  h.documentStub.activeElement = null;
  h.sandbox.FleetBoard.redraw();
  assert.equal(cls(askCards(h.ids)[0], "wk-q-own")[0].value, "");
  assert.equal(askBtn(askCards(h.ids)[0], /Send this answer/).disabled, true);
});

test("Board: an answer refused because the gap was raised again is told on the new card, his words with it", async () => {
  const gap = (since) => askedSample([{ kind: "gap", id: "gap7", text: "Which tick?", holds: [], since, choices: ["the next"] }]);
  const refused = () => answerJson({ error: "gap7 was raised to you again since: read what it asks now, then answer" }, 409);
  for (const [post, re] of [[refused, /Not written: gap7 was raised to you again since.*You wrote: the next/],
    [() => Promise.reject(new Error("lost")), /No longer waiting as you read it: your answer was written.*You wrote: the next/]]) {
    let list = gap(1000);
    const h = await boot(null, { hash: "#/board", work: okWork(), answers: () => answerJson(list), post });
    await h.settle();
    clickOn(cls(askCards(h.ids)[0], "wk-q-pick")[0]);
    list = gap(5000);
    clickOn(askBtn(askCards(h.ids)[0], /Send this answer/));
    await h.settle();
    assert.match(text(askCards(h.ids)[0]), re);
    assert.equal(cls(askCards(h.ids)[0], "wk-q-own")[0].value, "");
    list = gap(9000);
    h.advance(61);
    await h.settle();
    assert.doesNotMatch(text(bd(h.ids)), /You wrote/, "and gone with the next raising");
  }
});

test("Board: what became of a lost send is told though he left the screen before a read came back", async () => {
  let list = askedSample(), up = true;
  const h = await boot(null, { hash: "#/board", work: okWork(), answers: () => (up ? answerJson(list) : Promise.reject(new Error("off"))),
    post: () => { up = false; return Promise.reject(new Error("off")); } });
  await h.settle();
  clickOn(cls(askCards(h.ids)[0], "wk-q-pick")[0]);
  clickOn(askBtn(askCards(h.ids)[0], /Send this answer/));
  await h.settle();
  h.sandbox.FleetBoard.hide();
  up = true;
  list = askedSample(list.items.slice(1));
  h.advance(61);
  await h.settle();
  assert.match(text(bd(h.ids)), /q1: No longer waiting as you read it.*You wrote: the tick clock/);
  h.sandbox.FleetBoard.hide();
  h.sandbox.FleetBoard.redraw();
  assert.doesNotMatch(text(bd(h.ids)), /You wrote/, "told once");
});

test("Board: an older read of the questions, back late, changes nothing", async () => {
  const waiting = [];
  const h = await boot(null, { hash: "#/board", work: okWork(), answers: () => new Promise((r) => waiting.push(r)) });
  await h.settle();
  h.advance(61);
  await h.settle();
  const say = (n, doc, ok) => waiting[n]({ ok, status: ok ? 200 : 503, json: () => Promise.resolve(doc) });
  const last = waiting.length - 1;
  assert.ok(last >= 1);
  say(last, askedSample([]), true);
  await h.settle();
  say(0, askedSample(), true);
  await h.settle();
  assert.equal(askCards(h.ids).length, 0);
});

test("Board: with answering switched off the questions show and nothing can be sent; an unreadable list keeps the last", async () => {
  const h = await boot(null, { hash: "#/board", work: okWork(), answers: () => answerJson(Object.assign(askedSample(), { enabled: false })) });
  await h.settle();
  assert.equal(askCards(h.ids).length, 2);
  assert.equal(cls(bd(h.ids), "wk-q-own").length, 0);
  assert.match(text(bd(h.ids)), /Answering here is off \(monitor\.handled\): each one says how to answer it\./);
  assert.match(text(askCards(h.ids)[0]), /factory board answer q1 "<your answer>"/);
  assert.match(text(askCards(h.ids)[1]), /factory board gap answer gap7 "<your answer>"/);
});
