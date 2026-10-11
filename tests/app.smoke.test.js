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

const root = path.join(__dirname, "..");
const snapshot = JSON.parse(fs.readFileSync(path.join(root, "design/fleet-monitor-handoff/sample-snapshot.json"), "utf8"));
const rd = (f) => fs.readFileSync(path.join(root, "static", f), "utf8");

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
  removeChild(n) { this.children.splice(this.children.indexOf(n), 1); n.parentNode = null; return n; }
  get textContent() { return this.tag === "#text" ? this._text : this._text + this.children.map((c) => c.textContent).join(""); }
  set textContent(v) { this.writes++; this.children.forEach((c) => { c.parentNode = null; }); this.children = []; this._text = String(v); }
  setAttribute(k, v) { this.attrs[k] = String(v); if (k === "id") this.ids[v] = this; }
  getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; }
  removeAttribute(k) { delete this.attrs[k]; }
  addEventListener(t, f) { (this.listeners[t] = this.listeners[t] || []).push(f); }
  fire(t, ev) { (this.listeners[t] || []).forEach((f) => f(Object.assign({ target: this }, ev))); }
  scrollIntoView() {}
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
  for (const id of ["theme-toggle", "mail-badge", "clock-time", "conn", "mail-id", "body-strips", "body-wall", "body-lanes", "main"]) { const n = mk("x"); n.attrs.id = id; ids[id] = n; body.appendChild(n); }
  ids["clock"] = mk("x"); ids["clock"].attrs.id = "clock";
  ids["clock"].appendChild(ids["clock-time"]); ids["clock"].appendChild(ids["conn"]);
  const tabs = ["strips", "wall", "lanes", "mail"].map((v) => { const t = mk("a"); t.attrs["data-view"] = v; return t; });
  const views = ["strips", "wall", "lanes", "mail"].map((v) => { const t = mk("section"); t.attrs["data-view"] = v; t.hidden = true; return t; });
  const documentStub = {
    documentElement: mk("html"), title: "FLEET",
    getElementById: (id) => ids[id], createElement: mk,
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
  const sandbox = {
    document: documentStub, location: { hash: "#/strips", replace() {} }, localStorage: { getItem: () => null, setItem() {} },
    addEventListener() {}, setInterval(f, ms) { timers.push({ f, ms }); return timers.length; },
    setTimeout(f, ms) { const id = nextId++; timeouts.push({ id, f, due: perf.t + (ms || 0) }); return id; },
    clearTimeout(id) { const i = timeouts.findIndex((t) => t.id === id); if (i !== -1) timeouts.splice(i, 1); },
    console, performance: perf,
    fetch: (url) => { fetches.push(url); return Promise.resolve({ ok: true, json: () => Promise.resolve(JSON.parse(JSON.stringify(sandbox.nextSnap || snap))) }); },
  };
  if (opts.es) { FakeEventSource.all = []; sandbox.EventSource = FakeEventSource; }
  if (opts.reduced !== undefined) sandbox.matchMedia = (q) => ({ matches: !!opts.reduced && /reduce/.test(q) });
  sandbox.window = sandbox;
  vm.createContext(sandbox);
  vm.runInContext(POISON_DATE, sandbox);
  vm.runInContext(rd("logic.js"), sandbox);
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
  return { ids, documentStub, perf, timers, timeouts, advance, es, fetches, sandbox, settle };
}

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
  assert.equal(ageOf(ids, "trunk"), "seen 2h 14m ago");
  assert.match(rowNamed(ids, "orchestrator").className, /s-waiting/);
  assert.match(rowNamed(ids, "pdf_extract").className, /s-stale/);
  assert.match(rowNamed(ids, "pdf_extract").className, /child/);
  assert.equal(cntText(ids), "7,1,2,1,1");
  assert.match(text(ids["body-strips"]), /2 trades · 3 live subagents/);
  assert.match(text(ids["body-strips"]), /3 unhandled · oldest 1h 12m/);
  assert.match(text(ids["body-strips"]), /pace now 14\.5% · target 87% · reset Thu 05:00 \(5d 19h\) · projects 95%/);
  assert.match(text(ids["body-strips"]), /\+1\.3 pts ahead of pace/);
  assert.equal(cls(ids["body-strips"], "slot").length, 2);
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

test("app.js never writes data through innerHTML/outerHTML/insertAdjacentHTML/document.write", () => {
  assert.doesNotMatch(rd("app.js"), /innerHTML|outerHTML|insertAdjacentHTML|document\.write|eval\(|new Function/);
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
  assert.equal(ageOf(ids, "trunk"), "seen 2h 14m ago");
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
  // +30 s: only pdf_extract. +59 s: vault, pipelines, attachment_store and sandman (3, 2, 5, 8 s old at snapshot) are past 60 s;
  // inspector (1 s), gmail_ingest and graph (0 s) are not. +61 s: all seven. +300 s: unchanged, waiting/idle/offline never go stale.
  assert.deepEqual(seen, ["30:7,1,2,1,1", "59:3,1,2,5,1", "61:0,1,2,8,1", "300:0,1,2,8,1"]);
  assert.match(rowNamed(ids, "vault").className, /s-stale/);
  assert.match(rowNamed(ids, "orchestrator").className, /s-waiting/);
  assert.match(rowNamed(ids, "parsers").className, /s-idle/);
  assert.match(rowNamed(ids, "trunk").className, /s-offline/);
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

test("tick: usage pace moves with the clock (tick position, label flips to on pace, footer, burn line)", async () => {
  const { ids, advance } = await boot();
  const pn = cls(ids["body-strips"], "pn")[0];
  const left0 = pn.style.left;
  assert.equal(left0.slice(0, 4), "14.5");
  assert.equal(cls(ids["body-strips"], "delta")[0].className, "delta bad");
  assert.match(text(ids["body-wall"]), /Last 3h 0\.62 %\/h vs required 0\.51 %\/h to land on 87%\./);
  advance(3 * 3600); // pace_now rises about 0.52 pts/h, so +3 h puts the 15.8 used within 1 pt
  assert.notEqual(pn.style.left, left0);
  assert.equal(cls(ids["body-strips"], "delta")[0].textContent, "on pace");
  assert.equal(cls(ids["body-strips"], "delta")[0].className, "delta good");
  assert.match(text(ids["body-strips"]), /pace now 16\.\d% · target 87% · reset Thu 05:00 \(5d 16h\) · projects \d+%/);
  assert.match(text(ids["body-lanes"]), /on pace/);
  assert.match(text(ids["body-wall"]), /required 0\.5\d %\/h/);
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
const subEvent = (over) => Object.assign(sample("pipelines/gmail_ingest"),
  { id: "pipelines/label_threads", name: "label_threads", state_since: "2026-10-09T09:01:45-04:00", last_update: "2026-10-09T09:01:45-04:00" }, over);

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
  assert.deepEqual(rows.map(nameOf).slice(3, 9), ["pipelines", "gmail_ingest", "attachment_store", "label_threads", "parsers", "pdf_extract"]);
  const nr = rowNamed(h.ids, "label_threads");
  assert.match(nr.className, /child/);
  assert.ok(hasCls(nr, "fl-row-new"));
  assert.equal(flashed(h.ids).filter((n) => hasCls(n, "fl-row-new")).length, 3, "one purple flash in each of Strips, Wall, Lanes");
  assert.match(text(h.ids["body-strips"]), /2 trades · 4 live subagents/);
  assert.match(text(h.ids["body-wall"]), /3 subagents/);
  assert.equal(cls(h.ids["body-lanes"], "lane").length, 13);
  assert.equal(cntText(h.ids), "8,1,2,1,1");
  // a state change of an old subagent does not move it
  const g = sample("pipelines/gmail_ingest");
  g.state = "waiting"; g.state_since = "2026-10-09T09:01:50-04:00";
  h.es().emit("agent", g);
  assert.deepEqual(rowsOf(h.ids).map(nameOf).slice(4, 7), ["gmail_ingest", "attachment_store", "label_threads"]);
});

test("sse: agent_removed keeps the row 8 s (dimmed, age done), collapses, then removes it and the counts", async () => {
  const h = await bootEs();
  h.es().emit("agent", subEvent());
  const row = rowNamed(h.ids, "label_threads");
  h.es().emit("agent_removed", { id: "pipelines/label_threads" });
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
  assert.equal(h.fetches.length, 1);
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
  assert.equal(h.fetches.length, 2, "snapshot re-fetched on open after a drop");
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
