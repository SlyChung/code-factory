// v21.7: the Places screen. The words and figures (places-logic.js) on the sample the kit's own code builds
// (tools/places_sample.py), and the page's nodes (places.js) on a small stand-in for the DOM.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const S = require("./_samples.js");
const P = require("../static/places-logic.js");
const L = require("../static/logic.js");

const doc = () => S.load("fleet-monitor-places", "sample-places.json");
const rd = (f) => fs.readFileSync(path.join(__dirname, "..", "static", f), "utf8");

test("the five counts, and the places by state add up to those open", () => {
  const d = doc(), c = P.counts(d);
  assert.deepEqual(c.map((t) => [t.label, t.n, t.note]), [
    ["Places open", 10, "8 of the rooms' own · at most 12 · each costs 0.058 points of the week an hour"], ["Running", 6, "4 on own places · 2 borrowed"],
    ["Lent", 0, "own places others run on"], ["Waiting", 1, "the longest 5 min · 1 place kept"], ["Free", 3, "nobody needs them now"]]);
  assert.match(P.counts(Object.assign(doc(), { cost: null, estimating: true }))[0].note, /at most 12 · an estimate until a week is measured$/);
  assert.match(P.counts(Object.assign(doc(), { cost: null }))[0].note, /at most 12$/);
  assert.equal(P.squares(d).length, d.counts.open);
  assert.equal(P.tally(d), "4 on an own place · 2 borrowed · 1 kept for one in line · 3 free");
  assert.equal(P.counts(Object.assign(d, { holding: true }))[4].note, "none starts in the pace's hold");
  // v2.0.0 (part 4): a count that cannot be read is not 0
  Object.assign(d.counts, { running: null, own: null, borrowed: null, kept: null, free: null, lent: null, in_line: null });
  assert.deepEqual(P.counts(d).map((t) => t.n), [d.counts.open, '–', '–', '–', '–']);
  assert.equal(P.tally(d), 'who has them cannot be counted');
});

test("each running subagent says its order, its type and since when, and opens its order on the Board", () => {
  const d = doc(), of = (name) => d.agents.find((a) => a.agent === name), rows = P.rows(d, of("weavers"));
  assert.deepEqual(rows.map((r) => [r.order, r.what, r.detail, r.state]), [
    ["wo41", "builder", "shuttle_lib · 13:48 · 22 min", "Waits on its helper"],
    ["wo43", "builder", "reed_lib · 13:56 · 14 min", "Runs"],
    ["wo41", "scout", "a helper · shuttle_lib · 14:06 · 4 min", "Runs"],
    ["wo43", "reviewer", "reed_lib · 14:08 · 2 min", "Runs"]]);
  assert.equal(rows[0].href, "#/board/p1-t1841-builders");
  assert.deepEqual(L.parseRoute(rows[0].href).view, "board");
  assert.equal(P.agentHead(of("weavers")), "own 1 · running on 3, 2 borrowed");
  assert.equal(P.agentHead(of("dyers")), "own 1 · running on 1");
  assert.equal(P.foldNote(d), "3 own places · nothing running, nobody waiting");
});

test("an order in work with no subagent, and one in line, each say so", () => {
  const d = doc(), of = (name) => P.rows(d, d.agents.find((a) => a.agent === name));
  assert.deepEqual(of("spinners").map((r) => [r.order, r.what, r.state]), [["wo45", "no subagent runs", "In work"]]);
  const line = of("dyers")[1];
  assert.deepEqual([line.order, line.what, line.detail, line.state], ["wo44", "in line for a place", "14:05 · 5 min", "Waits"]);
  d.agents.find((a) => a.agent === "dyers").waiting[0].told = d.now - 60;
  assert.equal(of("dyers")[1].state, "Told: a place is free");
  const picked = { baseline: 1, own: 0, rows: [], picked: [{ order: 'wo6' }], waiting: [] };
  assert.equal(P.rows(d, picked)[0].detail, "its next has the agent's own place");
  assert.equal(P.rows(d, Object.assign(picked, { own: 1 }))[0].detail, 'its next asks for a place');
  assert.equal(P.rows(d, { rows: [{ order: null, type: null, since: null, repo: null, task: null }], picked: [], waiting: [] })[0].detail, "since: not measured");
});

test("the reports: those ruled on now, and why others are queued", () => {
  const d = doc();
  assert.equal(P.reports(d), "Ruling 1 · longest wait 12 min");
  d.reports = { ruling: 2, queued: 3, why: "the inspection has 2 places now", longest_since: d.now - 1200 };
  assert.equal(P.reports(d), "Ruling 2 · 3 reports queued: the inspection has 2 places now · longest wait 20 min");
  d.reports = { ruling: 0, queued: 0, longest_since: null };
  assert.equal(P.reports(d), "No report waits for a verdict");
});

test("24 hours: a column an hour, the events in order, and the totals with their shares", () => {
  const h = P.history(doc(), "24h");
  assert.equal(h.columns.length, 24);
  assert.equal(h.columns[0].label, "15:00");
  assert.equal(h.missing, 0);
  assert.equal(h.events, "06:40 pace hold · 11:30 hold lifted · 12:50 the most places raised to 12 · 13:24 places 8 to 10");
  assert.deepEqual(h.totals.map((t) => t.n), ["189", "92 · 49%", "21", "12", "3"]);
  assert.equal(h.columns[23].bars.reduce((a, b) => a + b.pct, 0).toFixed(3), "100.000");
});

test("14 days: a day before the record is not measured, never zero", () => {
  const h = P.history(doc(), "14d");
  assert.equal(h.columns.length, 14);
  assert.deepEqual([h.columns[0].none, h.columns[0].bars.length], [true, 0]);
  assert.match(h.columns[0].title, /: not measured$/);
  assert.match(h.note, /^Places in each day · 1 day not measured · the record starts 2026-12-10/);
  const d = doc();
  d.ranges["24h"].columns.forEach((c) => { c.places = null; });
  Object.assign(d.ranges["24h"].totals, { open: 0, own: 0, borrowed: 0, measured: false, started: 0, refused: 0 });
  d.measured_since = null;
  const none = P.history(d, "24h");
  assert.deepEqual(none.totals.map((t) => t.n), ["–", "–", "–", "0", "0"]);
  assert.match(none.note, /24 hours not measured · the record starts at the watcher's next turn/);
});

test("a release installed marks its column and is named among the events", () => {
  const d = doc();
  d.ranges["24h"].events.push({ at: "2026-12-22T09:20:00-05:00", text: "v21.7 installed", release: "v21.7" });
  const cols = P.history(d, "24h").columns.filter((c) => c.release);
  assert.equal(cols.length, 1);
  assert.match(cols[0].title, /^09:00: .*; v21.7 installed$/);
});

test("a time from before the clocks changed is shown as the clock stood then", () => {
  const change = 1793512800;                               // 2026-11-01 06:00 UTC: -04:00 to -05:00
  const d = { now: change + 12 * 3600, now_iso: "2026-11-01T13:00:00-05:00", offsets: [[change - 86400 * 200, -14400], [change, -18000]] };
  assert.equal(P.clock(d, change - 10 * 3600), "10-31 16:00");
  assert.equal(P.clock(d, change + 3600), "02:00");
  assert.equal(P.clock(Object.assign({}, d, { offsets: undefined }), change + 3600), "02:00", "a collector without them");
});

test("a halted factory or a shut gate says so, never a watcher that stopped", () => {
  const d = Object.assign(doc(), { turning: false });
  assert.match(P.status(d).text, /^The watcher has not turned/);
  assert.equal(P.status(d).bad, true);
  assert.deepEqual(P.status(Object.assign(d, { stopped: "halt" })), { bad: false,
    text: "The factory is halted by the owner: no place moves, and nothing is measured until it resumes." });
  assert.match(P.status(Object.assign(d, { stopped: "gate" })).text, /^The usage gate is shut: /);
  assert.deepEqual(P.status(Object.assign(d, { stopped: "restart" })).bad, false);
  assert.match(P.status(Object.assign(d, { stopped: "restart" })).text, /^The kit is starting the whole factory again: /);
  assert.deepEqual(P.status(Object.assign(d, { stopped: "resumed" })), { bad: false,
    text: "The halt has ended: places move again from the watcher's next turn." });
  assert.equal(P.status(doc()), null);
  assert.match(P.status(Object.assign(doc(), { uncounted: "the disk is full" })).text, /^The running subagents cannot be counted \(the disk is full\): each agent has its own/);
  assert.match(P.status(Object.assign(doc(), { most: 0 })).text, /^Subagents are not counted here/);
});

test("a halted hour is hatched for its share and says its minutes", () => {
  const HL = require("../static/halt-logic.js");
  const halt = { halted: false, spans: [{ from: "2026-12-22T09:15:00-05:00", to: "2026-12-22T10:00:00-05:00" }] };
  const h = P.history(doc(), "24h", (a, b) => HL.overlap(halt, a, b, b));
  const c = h.columns.filter((x) => x.halted);
  assert.deepEqual(c.map((x) => x.halted), [0.75]);
  assert.match(c[0].title, /; halted by the owner 45 min$/);
  assert.equal(h.halted, true);
  assert.equal(P.history(doc(), "24h").halted, false);
});

// ---------------------------------------------------------------- the page
class El {
  constructor(tag) { this.tag = tag; this.className = ""; this.children = []; this.attrs = {}; this.style = {}; this._t = ""; this.on = {}; }
  appendChild(n) { this.children.push(n); return n; }
  removeChild(n) { this.children.splice(this.children.indexOf(n), 1); return n; }
  get firstChild() { return this.children[0] || null; }
  get textContent() { return this._t + this.children.map((c) => c.textContent).join(""); }
  set textContent(v) { this._t = String(v); this.children = []; }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; }
  addEventListener(t, f) { this.on[t] = f; }
  focus(o) { this.focused = (this.focused || 0) + 1; this.kept = !!(o && o.preventScroll); }
  querySelectorAll(q) { const [a, b] = q.split(" ").map((s) => s.replace(".", ""));
    if (!b) return this.all(a);
    return this.all(a).flatMap((n) => (b === "button" ? n.children : n.all(b))); }
  all(cls, out = []) { this.children.forEach((c) => { if (c.className.split(" ").includes(cls)) out.push(c); c.all(cls, out); }); return out; }
}
async function page(answer, halt) {
  const body = new El("div"), kept = {}, urls = [];
  const box = { document: { createElement: (t) => new El(t), getElementById: (i) => (i === "body-places" ? body : null) },
    localStorage: { getItem: (k) => kept[k] || null, setItem: (k, v) => { kept[k] = v; } },
    fetch: (u) => { urls.push(u); return Promise.resolve(answer()); }, console };
  box.window = box;
  vm.createContext(box);
  for (const f of ["logic.js", "halt-logic.js", "places-logic.js", "places.js"]) vm.runInContext(rd(f), box);
  let t = 0;
  const ctx = { mono: () => t, now: () => null, offsetMin: () => 0, halt: () => halt || null };
  const settle = () => new Promise((r) => setTimeout(r, 5));
  box.FleetPlaces.show(ctx);
  await settle();
  return { box, body, urls, kept, settle, tick: (ms) => { t += ms; box.FleetPlaces.tick(ctx); } };
}
const ok = (d) => () => ({ ok: true, status: 200, json: () => Promise.resolve(d) });

test("the page draws every part, and every square and column says its state in words", async () => {
  const { body } = await page(ok(doc()));
  assert.equal(body.all("pl-tile").length, 10);
  const squares = body.all("pl-sq");
  assert.equal(squares.length, 10);
  assert.deepEqual([0, 2, 6, 9].map((n) => squares[n].attrs["aria-label"]), ["Own place: dyers", "Borrowed: weavers", "Kept for one in line", "Free"]);
  assert.equal(body.all("pl-row").length, 9);
  assert.match(body.all("pl-fold")[0].textContent, /carders · finishers · fullers/);
  assert.ok(body.all("pl-stack").every((s) => /borrowed|not measured/.test(s.attrs["aria-label"])));
});

test("the switch to 14 days redraws and is kept; the page reads again after 15 seconds, and says why when it cannot", async () => {
  let answer = ok(doc());
  const p = await page(() => answer());
  p.body.all("seg-ctl")[0].children[1].on.click();
  assert.match(p.body.textContent, /Last 14 days/);
  assert.equal(p.kept["fleet.places.range"], "14d");
  p.tick(14000);
  assert.equal(p.urls.length, 1);
  answer = () => ({ ok: false, status: 503, json: () => Promise.resolve({ error: "the board is off" }) });
  p.tick(2000);
  await p.settle();
  assert.equal(p.urls.length, 2);
  assert.match(p.body.textContent, /Not read again since 14:10: the board is off/);
  assert.equal(p.body.all("pl-row").length, 9, "the last places stay");
});

test("a halted column's hatch lies over its bars, for its share", async () => {
  const halt = { halted: false, spans: [{ from: "2026-12-22T09:15:00-05:00", to: "2026-12-22T10:00:00-05:00" }] };
  const { body } = await page(ok(doc()), halt);
  const col = body.all("pl-stack")[18];
  const over = col.children[col.children.length - 1];
  assert.deepEqual([over.className, over.style.width], ["pl-halt", "75%"]);
  assert.equal(body.all("pl-halt").length, 1);
  assert.equal(body.all("lg-halt").length, 1);
});

test("the range switch keeps the keyboard's focus when the page is read again", async () => {
  const d = doc();
  const p = await page(() => ok(d)());
  p.box.document.activeElement = p.body.all("seg-ctl")[0].children[0];
  d.now += 15;
  p.tick(16000);
  await p.settle();
  assert.equal(p.body.all("seg-ctl")[0].children[0].focused, 1);
  assert.equal(p.body.all("seg-ctl")[0].children[0].kept, true, "and the page does not scroll to it");
});

test("nothing on the screen is amber, and it never reads the browser's clock or writes markup", () => {
  const css = rd("app.css").split("Places (v21.7)")[1];
  assert.doesNotMatch(css, /--(warn|you|amber|wait)/);
  for (const f of ["places.js", "places-logic.js"]) assert.doesNotMatch(rd(f), /innerHTML|Date\.now|new Date\(\)/);
});

test("Lanes' places line opens the screen", () => {
  assert.match(rd("app.js"), /l\.places = el\("a", "lanes-places"\);[^\n]*\n\s+attr\(l\.places, "href", "#\/places"\);/);
});
