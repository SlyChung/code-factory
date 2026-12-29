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

test("the five counts, and the last four add up to the first", () => {
  const c = P.counts(doc());
  assert.deepEqual(c.map((t) => [t.label, t.n, t.note]), [
    ["Places open", 14, "6 own · 8 extra, ceiling 8"], ["Working", 1, "weavers"],
    ["Lent to the inspector", 1, "ruling 1 of 4"], ["Could be filled now", 4, "oldest ready 77 min"],
    ["Free, no work", 8, "5 own · 3 extra"]]);
  assert.equal(c.slice(1).reduce((a, t) => a + t.n, 0), c[0].n);
  assert.equal(c[3].stripe, true);
});

test("each row says its place, its state and since when, and opens its order on the Board", () => {
  const d = doc(), rows = d.trades[0].rows.map((r) => P.row(d, r));
  assert.deepEqual(rows.map((r) => [r.place, r.order, r.repo, r.detail, r.state]), [
    ["Own", "wo41", "shuttle_lib", "picked 14:00 · 10 min", "Working"],
    ["Extra", "wo42", "warp_lib", "reported 13:58 · 12 min", "Lent to inspector"],
    ["Extra", "wo43", "reed_lib", "score 5: a single order 5 · ready 77 min", "Could be filled"],
    ["Extra", "wo44", "heddle_lib", "score 5: a single order 5 · ready 77 min", "Could be filled"],
    ["Extra", "wo45", "beam_lib", "score 5: a single order 5 · ready 76 min", "Could be filled"],
    ["Extra", "wo46", "treadle_lib", "score 5: a single order 5 · ready 74 min", "Could be filled"],
    ["Waits", "wo47", "shuttle_lib", "behind wo41", "Repository in use"]]);
  assert.equal(rows[0].href, "#/board/p1-t1841-builders");
  assert.deepEqual(L.parseRoute(rows[0].href).view, "board");
  assert.equal(P.tradeHead(d.trades[0]), "holds 2 places · could fill 4 more");
  assert.equal(P.foldNote(d), "5 own places free · no work");
});

test("a place that could be filled is plain with its words, and striped only when the document says 10 minutes", () => {
  const d = doc(), r = Object.assign({}, d.trades[0].rows[2]);
  assert.match(P.row(d, r).cls, /stripe-stale-soft/);
  r.stripe = false;
  assert.equal(P.row(d, r).cls, "could");
  assert.equal(P.row(d, r).state, "Could be filled");
});

test("an order open since before the record reads not measured, in every state", () => {
  const d = doc(), of = (state) => P.row(d, { state, order: "wo1", repo: null, place: "own", at: null });
  assert.equal(of("working").detail, "picked: not measured");
  assert.equal(of("lent").detail, "reported: not measured");
  assert.equal(of("denied").detail, "verdict: not measured");
  assert.equal(of("denied").state, "Denied, back in work");
  assert.equal(of("working").repo, "repository not named");
  assert.match(P.slots(Object.assign(d, { inspector: { names: ["inspector"], limit: 1, ruling: 1, queue: [], longest_since: null,
    slots: [{ order: "wo1", repo: "a_lib", agent: "weavers", reported: null, ruling: null, mark: 1 }] } }))[0].detail, /ruling: not measured/);
});

test("the inspector: a slot for each report it may rule, then the queue with its longest wait", () => {
  const d = doc();
  assert.deepEqual(P.slots(d).map((s) => [s.title, s.detail]), [["wo42 · warp_lib", "from weavers · ruling 6 min"],
    ["Free", "no report waiting"], ["Free", "no report waiting"], ["Free", "no report waiting"]]);
  assert.equal(P.queueNote(d), "Queued 0 · longest wait 12 min");
  assert.equal(P.slots(Object.assign(doc(), { inspector: Object.assign(doc().inspector, { queue: [{ order: "wo9" }] }) }))[1].detail,
    "the queued reports wait for their repository");
  d.inspector.queue = [{ order: "wo9", repo: "loom_lib", agent: "dyers", reported: d.now - 1200, mark: 5 }];
  assert.deepEqual(P.queue(d)[0], { mark: 5, title: "wo9 · loom_lib", detail: "from dyers · waiting 20 min" });
});

test("no ceiling: the own places alone, and extra places are off", () => {
  const d = doc();
  Object.assign(d, { ceiling: 0, pool: [], why: null });
  Object.assign(d.counts, { open: 6, extra: 0, could: 0, could_since: null, could_stripe: false, free_extra: 0 });
  assert.equal(P.counts(d)[0].note, "6 own · extra places are off");
  assert.equal(P.counts(d)[4].note, "5 own");
});

test("24 hours: a column an hour, the events in order, and the totals with their shares", () => {
  const h = P.history(doc(), "24h");
  assert.equal(h.columns.length, 24);
  assert.equal(h.columns[0].label, "15:00");
  assert.equal(h.missing, 0);
  assert.equal(h.events, "06:40 pace hold · 11:30 hold lifted · 12:50 ceiling raised to 8 · 13:36 extra places 0 to 8");
  assert.deepEqual(h.totals.map((t) => t.n), ["152", "48 · 32%", "14 · 9%", "6", "14 min"]);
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
  Object.assign(d.ranges["24h"].totals, { open: 0, working: 0, lent: 0, could: 0, measured: 0, picks: 0, tell_minutes: null });
  d.measured_since = null;
  const none = P.history(d, "24h");
  assert.deepEqual(none.totals.map((t) => t.n), ["–", "–", "–", "–", "–"]);
  assert.match(none.note, /24 hours not measured · the record starts at the watcher's next turn/);
});

test("a release installed marks its column and is named among the events", () => {
  const d = doc();
  d.ranges["24h"].events.push({ at: "2026-12-22T09:20:00-05:00", text: "v21.7 installed", release: "v21.7" });
  const cols = P.history(d, "24h").columns.filter((c) => c.release);
  assert.equal(cols.length, 1);
  assert.match(cols[0].title, /^09:00: .*; v21.7 installed$/);
});

test("no place to fill is no lack of work while nothing is matched to one", () => {
  const d = (o) => { const x = Object.assign(doc(), { turning: true, stopped: null, trades: [] }, o); x.counts = Object.assign({}, x.counts, { could: 0 }); return x; };
  const words = (o) => { const c = P.counts(d(o)); return [c[3].note, c[4].label]; };
  assert.deepEqual(words({}), ["no order waits for one", "Free, no work"]);
  assert.deepEqual(words({ holding: true }), ["picks wait for the hold to lift", "Free"]);
  assert.deepEqual(words({ stopped: "halt", turning: false }), ["none while the factory is halted", "Free"]);
  assert.deepEqual(words({ stopped: "gate" }), ["none while the usage gate is shut", "Free"]);
  assert.deepEqual(words({ stopped: "restart", turning: false }), ["none while the kit starts the whole factory again", "Free"]);
  assert.deepEqual(words({ stopped: "resumed" }), ["from the watcher's next turn", "Free"]);
  assert.deepEqual(words({ turning: false }), ["not known: the watcher has not turned", "Free"]);
  assert.deepEqual(words({ behind: 1 }), ["not known: the record has failed", "Free"]);
});

test("orders that wait are never said to be none", () => {
  const words = (trades) => { const d = doc(); const c = P.counts(Object.assign(d, { trades, counts: Object.assign({}, d.counts, { could: 0 }) }));
    return [c[3].note, c[4].label]; };
  const t = (holds, state) => ({ agent: "weavers", holds, could: 0, rows: [{ state }] });
  assert.deepEqual(words([t(1, "working")]), ["no order waits for one", "Free, no work"]);
  assert.deepEqual(words([t(0, "waits")]), ["no order that waits can take one", "Free"], "its trade is down");
  assert.deepEqual(words([t(1, "waits")]), ["no order that waits can take one", "Free, no work"], "its own place is held");
});

test("a time from before the clocks changed is shown as the clock stood then", () => {
  const change = 1793512800;                               // 2026-11-01 06:00 UTC: -04:00 to -05:00
  const d = { now: change + 12 * 3600, now_iso: "2026-11-01T13:00:00-05:00", offsets: [[change - 86400 * 200, -14400], [change, -18000]] };
  assert.equal(P.clock(d, change - 10 * 3600), "10-31 16:00");
  assert.equal(P.clock(d, change + 3600), "02:00");
  assert.equal(P.clock(Object.assign({}, d, { offsets: undefined }), change + 3600), "02:00", "a collector without them");
});

test("a report the record does not follow is never said to be unbegun", () => {
  const d = doc(), slot = { order: "wo9", agent: "vault", repo: null, reported: d.now - 2400, ruling: null, untracked: true };
  const i = Object.assign({}, d.inspector, { slots: [slot], limit: 1 });
  assert.equal(P.slots(Object.assign(d, { inspector: i }))[0].detail, "from vault · reported 40 min ago · ruling: not measured");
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
  const behind = P.status(Object.assign(doc(), { behind: doc().now - 3600 }));
  assert.equal(behind.bad, true);
  assert.match(behind.text, /^The watcher turns, but its record of the places has failed since \d\d:\d\d: /);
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

test("the lent place's row and the inspector's slot carry the same mark", async () => {
  const { body } = await page(ok(doc()));
  const marks = body.all("pl-mark");
  assert.deepEqual(marks.map((m) => [m.textContent, m.attrs["aria-label"]]), [["1", "lent place 1"], ["1", "lent place 1"]]);
  assert.equal(body.all("pl-row")[1].all("pl-mark").length, 1);
  assert.equal(body.all("pl-slot")[0].all("pl-mark").length, 1);
});

test("the page draws every part, and every square and column says its state in words", async () => {
  const { body } = await page(ok(doc()));
  assert.equal(body.all("pl-tile").length, 10);
  const squares = body.all("pl-sq");
  assert.equal(squares.length, 14);
  assert.deepEqual(squares.slice(0, 2).map((s) => s.attrs["aria-label"]), ["Lent to inspector: wo42, weavers", "Could be filled: wo43, weavers"]);
  assert.equal(body.all("pl-row").length, 7);
  assert.equal(body.all("pl-slot").length, 4);
  assert.match(body.all("pl-fold")[0].textContent, /carders · dyers · finishers · fullers · spinners/);
  assert.ok(body.all("pl-stack").every((s) => /working|not measured/.test(s.attrs["aria-label"])));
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
  assert.equal(p.body.all("pl-row").length, 7, "the last places stay");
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
