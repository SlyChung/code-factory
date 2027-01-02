// v19.5 (K5): the Efficiency screen's order panels, what the work costs, from the one work document's `spend`
// (GET /api/work, samples/fleet-monitor-work/sample-work.json).
const test = require("node:test");
const assert = require("node:assert/strict");
const S = require("./_samples.js");
const W = require("../static/work-logic.js");

const doc = () => S.load("fleet-monitor-work", "sample-work.json");

test("since when the order costs count", () => {
  // the sample's v19.4 upgrade is inside the marks' 28 days (the second review of #47, data 5c)
  assert.equal(W.spendView(doc()).since, "Order costs counted since 2026-10-29. Subagent runs count from 2026-11-15: " +
    "the marks before it are each its own session's cost.");
  const d = doc();
  d.spend = { counted: false, since: 1795089600, confirmed: { days: 28, marks: [], median: null, p85: null, by_type: {} },
    agents: [], figures: { by_model: {}, opus_share: null, denied: { denied: 0, of: 0, share: null }, start_sizes: {} } };
  const v = W.spendView(d);
  assert.equal(v.since, "No order cost yet: the monitor counts them from 2026-11-19, as each order ends.");
  assert.equal(v.confirmed.empty, "No order confirmed in the last 28 days. Order costs count from 2026-11-19.");
  assert.equal(v.agents.empty, "No order worked this week. Order costs count from 2026-11-19.");
  d.spend.since = null;
  assert.equal(W.spendView(d).since, "No order cost yet: the monitor counts them from the upgrade that records them.");
});

test("where the store holds no subagent run, the line says they count from v19.4 (the review of #47, data 4)", () => {
  const d = doc();
  d.spend.subagents = false;
  assert.equal(W.spendView(d).since,
    "Order costs counted since 2026-10-29. No subagent run is recorded yet, so each cost is its own session's.");
});

test("the second review of #47 (data 5): the factory's days, and the marks from before subagents were counted", () => {
  const d = doc();
  d.spend.since_day = "2026-10-28";                 // the collector's day, in the factory's zone
  d.spend.subagents_from = null;
  d.spend.subagents_from_t = null;
  assert.equal(W.spendView(d).since, "Order costs counted since 2026-10-28.");
  const first = d.spend.confirmed.marks.map((m) => m.ended).sort()[0];
  d.spend.subagents_from = "2026-11-15";
  d.spend.subagents_from_t = first + 1;
  assert.equal(W.spendView(d).since, "Order costs counted since 2026-10-28. Subagent runs count from 2026-11-15: " +
    "the marks before it are each its own session's cost.");
  d.spend.subagents_from_t = first - 1;
  assert.equal(W.spendView(d).since, "Order costs counted since 2026-10-28.");
});

test("each order confirmed is one mark by its tokens, on one scale, with the middle and the 85th of 100", () => {
  const c = W.spendView(doc()).confirmed;
  assert.equal(c.axis, "weighted tokens per order");
  assert.deepEqual(c.marks.map((m) => [m.order, m.x]), [["p1-t1-wo1-store-the-piece", 441000 / 789000], ["p1-t1-wo2-store-the-piece", 1], ["p1-t1501-wo3-store-the-piece-tests", 334500 / 789000]]);
  assert.equal(c.marks[0].label, "p1-t1-wo1-store-the-piece · builders · 441k weighted · 1 part");
  assert.deepEqual([c.median.text, c.median.x, c.p85.text], ["middle order 441k", 441000 / 789000, "85 of 100 under 789k"]);
  assert.deepEqual(c.byType, [{ type: "room", orders: "3 orders", median: "441k", p85: "789k" }]);
});

test("agents this week, largest first, own session beside subagents, with tokens per requirement and rework", () => {
  const eff = { agents: [{ agent: "builders", rework_share: 0.12 }] };
  const a = W.spendView(doc(), eff).agents.rows;
  assert.deepEqual(a.map((r) => [r.agent, r.own, r.subagents, r.perReq, r.rework]), [
    ["builders", "592.5k", "125.55k in 3 runs", "359.02k", "12%"], ["gauges", "300.6k", "none", "—", "—"],
    ["inspector", "77k", "none", "—", "—"]]);      // #49 first (10c): the sample's denied order, withdrawn this week
  assert.deepEqual(a.map((r) => r.ownFrac + r.subFrac), [1, 300600 / 718050, 77000 / 718050]);
});

test("the figures the series was built to move", () => {
  // v19.6 (K4): the share of Opus and of each seat are of all the week's weighted tokens (the sample's fixture week);
  // tests and code orders apart, a denied order's two passes and the incomplete days join them (work_opus.test.js)
  const f = W.spendView(doc()).figures;
  assert.deepEqual(f.map((x) => x.label), ["Tokens for each order, by agent type",
    "Opus's share of all the week's weighted tokens", "Each Opus seat's share of all the week's weighted tokens",
    "Tests orders and code orders this week, in weighted tokens",
    "Denied orders this week, first pass and second, in weighted tokens", "Verdicts denied this week",
    "Days for each requirement done, from the first pick to the last confirm", "Subagents for each order",
    "Rooms near their context's cap this week, taking no new order", "Start sizes",
    "Days the ledger holds incomplete"]);
  assert.equal(f[0].text, "room 441k");
  assert.equal(f[1].text, "70% of 1.62M (Sonnet 27%, Haiku 3%)");
  assert.equal(f[2].text, "the vault's own session 16% (255k) · the planner's spec and phase jobs 29% (470k) · " +
    "the test-inspector subagent 9% (150k) · the rest of the week 46% (742.5k)");
  assert.equal(f[4].text, "p1-t1302-wo10-store-the-piece (gauges) 170.1k, then 130.5k");      // #49 first (10c): not "no order denied"
  assert.equal(f[5].text, "2 of 3 (67%)");
  assert.equal(f[9].text, "inspector 25k own · room 40k own; subagents review 30k, scout 20k");
  assert.match(f[10].text, /^2026-11-16: /);
});

test("what short orders change: days, subagents and time near the cap, each beside its usual (v2.0.0, part 4)", () => {
  const d = doc(), text = (i) => W.spendView(d).figures[i].text;
  Object.assign(d.spend.figures, { requirement_days: { count: 3, median: 0.25, most: 2.04, of: 9, usual: 1.5 },
    subagents_each: { count: 0, median: null, most: null, of: 4, usual: 3 }, near_cap: { gauges: 600, builders: 11160 } });
  assert.equal(text(6), "6 hours, the most 2 days (3 requirements); the last four weeks 1.5 days");
  assert.equal(text(7), "no order done this week; the last four weeks 3");
  assert.equal(text(8), "builders 3 of 168 hours · gauges under 1 of 168 hours");
  Object.assign(d.spend.figures, { requirement_days: { count: 0, of: 0 }, near_cap: {} });
  assert.deepEqual([text(6), text(8)], ["no requirement done yet", "none this week"]);
  d.spend.figures.near_cap = null;
  assert.equal(text(8), "not recorded");
});

test("an order with three subagents shows four parts", () => {
  const p = W.orderParts(doc().orders.find((o) => o.id === "p1-t1501-wo4-store-the-piece"));
  assert.deepEqual(p.map((x) => x.name), ["builders", "scout", "scout", "review"]);
  assert.deepEqual(p.map((x) => x.own), [true, false, false, false]);
  assert.equal(p[1].text, "scout · Haiku · 26.5k weighted · started at 21k");
});

// the review of #47 (screens 10): the kit's upgrades from the work document on Efficiency's time axes, as History draws
// them; one the ledger's timeline already has as a release on that day is not drawn twice
test("Efficiency's timeline gains each kit upgrade from the work document, as a kitup mark", () => {
  const fs = require("node:fs");
  const path = require("node:path");
  const E = require("../static/efficiency-logic.js");
  const tl = { goals: [], releases: [{ d: "2026-11-10", short: "v19.3", name: "", carried: [] }], marks: [] };
  const merged = W.kitTimeline(tl, doc());
  assert.deepEqual(merged.marks, [{ kind: "kitup", t: "2026-11-15T00:00:00Z", label: "kit v2.0.0" }]);
  assert.deepEqual(tl.marks, [], "the ledger's timeline is not written into");
  const T = Date.UTC(2026, 10, 7);
  const g = E.timeline(merged, T, T + 14 * 86400000, T + 14 * 86400000, 0);
  assert.deepEqual(g.ticks.map((t) => [t.kind, t.label]), [["release", "v19.3"], ["kitup", "kit v2.0.0"]]);
  const same = W.kitTimeline({ releases: [{ d: "2026-11-15", short: "v2.0.0" }], marks: [] }, doc());
  assert.deepEqual(same.marks, []);
  assert.deepEqual(W.kitTimeline(null, doc()).marks.map((m) => m.label), ["kit v2.0.0"]);
  assert.equal(W.kitTimeline(tl, null), tl);
  const src = fs.readFileSync(path.join(__dirname, "..", "static", "efficiency.js"), "utf8");
  const lines = src.slice(src.indexOf("function linesNode"), src.indexOf("function drillNode"));
  assert.match(lines, /timelineNode\(/, "the lines mode draws the timeline too");
  assert.match(src, /W\.kitTimeline\(/);
  const css = fs.readFileSync(path.join(__dirname, "..", "static", "app.css"), "utf8");
  assert.match(css, /#view-efficiency \.ef-tick\.kitup/);
});

// v19.6 (K2): per subagent type per day, the last seven days in the factory's zone: tokens and runs a day, and over the
// fourteen the tokens, the runs and the share that served an order; a probe is never a run
test("subagents by day: one row a type, the last seven days, and the share that served an order", () => {
  const d = doc();
  d.spend.subagent_days = [
    { day: "2026-11-19", name: "scout", runs: 2, tokens: 30000, served: 30000 },
    { day: "2026-11-20", name: "scout", runs: 1, tokens: 10000, served: 0 },
    { day: "2026-11-20", name: "review", runs: 1, tokens: 5000, served: 5000 }];
  const s = W.spendView(d).subagents;
  assert.equal(s.days.length, 7);
  assert.equal(s.days[6], "2026-11-20");
  assert.deepEqual(s.rows.map((r) => r.name), ["scout", "review"]);
  const scout = s.rows[0];
  assert.deepEqual([scout.cells[5], scout.cells[6]], ["30k · 2", "10k · 1"]);
  assert.equal(scout.cells[0], "—");
  assert.equal(scout.total, "40k in 3 runs");
  assert.equal(scout.served, "75%");
  // the first review of #49 (figures 4): the column says what it counts, the share of the type's own tokens on an order
  assert.equal(s.servedHead, "Its tokens on an order");
  d.spend.subagent_days = [];
  assert.equal(W.spendView(d).subagents.empty, "No subagent run recorded in the last 14 days.");
});
