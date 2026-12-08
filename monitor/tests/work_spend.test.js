// v19.5 (K5): the Efficiency screen's order panels, what the work costs, from the one work document's `spend`
// (GET /api/work, samples/fleet-monitor-work/sample-work.json).
const test = require("node:test");
const assert = require("node:assert/strict");
const S = require("./_samples.js");
const W = require("../static/work-logic.js");

const doc = () => S.load("fleet-monitor-work", "sample-work.json");

test("since when the order costs count", () => {
  // the sample's v19.4 upgrade is inside the marks' 28 days (the second review of #47, data 5c)
  assert.equal(W.spendView(doc()).since, "Order costs counted since 2026-10-29. Subagent runs count from 2026-11-15 (v19.4): " +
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
    "Order costs counted since 2026-10-29. Subagent runs count from v19.4: none recorded yet, so each cost is its own session's.");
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
  assert.equal(W.spendView(d).since, "Order costs counted since 2026-10-28. Subagent runs count from 2026-11-15 (v19.4): " +
    "the marks before it are each its own session's cost.");
  d.spend.subagents_from_t = first - 1;
  assert.equal(W.spendView(d).since, "Order costs counted since 2026-10-28.");
});

test("each order confirmed is one mark by its tokens, on one scale, with the middle and the 85th of 100", () => {
  const c = W.spendView(doc()).confirmed;
  assert.equal(c.axis, "weighted tokens per order");
  assert.deepEqual(c.marks.map((m) => [m.order, m.x]), [["job-1", 373500 / 676500], ["job-2", 1], ["job-3", 289500 / 676500]]);
  assert.equal(c.marks[0].label, "job-1 · builders · 373.5k weighted · 1 part");
  assert.deepEqual([c.median.text, c.median.x, c.p85.text], ["middle order 373.5k", 373500 / 676500, "85 of 100 under 676.5k"]);
  assert.deepEqual(c.byType, [{ type: "trade", orders: "3 orders", median: "373.5k", p85: "676.5k" }]);
});

test("agents this week, largest first, own session beside subagents, with tokens per requirement and rework", () => {
  const eff = { agents: [{ agent: "builders", rework_share: 0.12 }] };
  const a = W.spendView(doc(), eff).agents.rows;
  assert.deepEqual(a.map((r) => [r.agent, r.own, r.subagents, r.perReq, r.rework]), [
    ["builders", "513.75k", "125.55k in 3 runs", "319.65k", "12%"], ["inspector", "65.75k", "none", "—", "—"]]);
  assert.deepEqual(a.map((r) => r.ownFrac + r.subFrac), [1, 65750 / 639300]);
});

test("the four figures the series was built to move", () => {
  const f = W.spendView(doc()).figures;
  assert.deepEqual(f.map((x) => x.label), ["Tokens for each order, by agent type", "Opus's share of the week's tokens",
    "Verdicts denied this week", "Start sizes"]);
  assert.equal(f[0].text, "trade 373.5k");
  assert.equal(f[1].text, "9% (Sonnet 84%, Haiku 7%)");
  assert.equal(f[2].text, "2 of 3 (67%)");
  assert.equal(f[3].text, "inspector 25k own · trade 40k own; subagents review 30k, scout 20k");
});

test("an order with three subagents shows four parts", () => {
  const p = W.orderParts(doc().orders.find((o) => o.id === "job-4"));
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
  assert.deepEqual(merged.marks, [{ kind: "kitup", t: "2026-11-15T00:00:00Z", label: "kit v19.4" }]);
  assert.deepEqual(tl.marks, [], "the ledger's timeline is not written into");
  const T = Date.UTC(2026, 10, 7);
  const g = E.timeline(merged, T, T + 14 * 86400000, T + 14 * 86400000, 0);
  assert.deepEqual(g.ticks.map((t) => [t.kind, t.label]), [["release", "v19.3"], ["kitup", "kit v19.4"]]);
  const same = W.kitTimeline({ releases: [{ d: "2026-11-15", short: "v19.4" }], marks: [] }, doc());
  assert.deepEqual(same.marks, []);
  assert.deepEqual(W.kitTimeline(null, doc()).marks.map((m) => m.label), ["kit v19.4"]);
  assert.equal(W.kitTimeline(tl, null), tl);
  const src = fs.readFileSync(path.join(__dirname, "..", "static", "efficiency.js"), "utf8");
  const lines = src.slice(src.indexOf("function linesNode"), src.indexOf("function drillNode"));
  assert.match(lines, /timelineNode\(/, "the lines mode draws the timeline too");
  assert.match(src, /W\.kitTimeline\(/);
  const css = fs.readFileSync(path.join(__dirname, "..", "static", "app.css"), "utf8");
  assert.match(css, /#view-efficiency \.ef-tick\.kitup/);
});
