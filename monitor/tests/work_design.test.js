// v19.5 (K4): the Design screen, how well the spec is holding, from the one work document (GET /api/work,
// samples/fleet-monitor-work/sample-work.json).
const test = require("node:test");
const assert = require("node:assert/strict");
const S = require("./_samples.js");
const W = require("../static/work-logic.js");

const doc = () => S.load("fleet-monitor-work", "sample-work.json");

test("the headline: gaps found in build per requirement, this phase against the last", () => {
  const h = W.designView(doc()).headline;
  assert.equal(h.text, "0.23 gaps found in build per requirement in phase 2, against 0.33 in phase 1: fewer");
  assert.equal(h.tone, "moving");
  const d = doc();
  d.phases.find((p) => p.number === "2").gaps.build_per_requirement = 0.5;
  // the review of #47 (screens 13): "more" is worse, red; amber is only for what needs the owner
  assert.deepEqual([W.designView(d).headline.text.endsWith(": more"), W.designView(d).headline.tone], [true, "bad"]);
  d.phases = d.phases.filter((p) => p.number !== "1");
  assert.equal(W.designView(d).headline.text, "0.50 gaps found in build per requirement in phase 2; no finished phase to set it against");
});

test("the phases as a table, the finished and the open, with every column", () => {
  const t = W.designView(doc()).phases;
  assert.deepEqual(t.head, ["Phase", "Requirements", "Gaps the planner found", "Gaps found in build",
    "In build per requirement", "Settled by the vault", "Came to you"]);     // the review of #47 (17): settled
  assert.deepEqual(t.rows.map((r) => r.cells), [["1", "3", "1", "1", "0.33", "2", "0"], ["2", "13", "0", "3", "0.23", "0", "1"]]);
});

test("the unplanned board in small: open gaps by level and by who has them", () => {
  const u = W.designView(doc()).unplanned;
  assert.deepEqual(u.rows.map((r) => [r.level, r.owner, r.vault, r.planner]),
    [["scope", 0, 1, 0], ["goal", 0, 2, 0], ["task", 2, 0, 0], ["order", 0, 0, 1]]);
  assert.deepEqual(u.totals, { owner: 2, vault: 3, planner: 1 });
});

test("open gaps over fourteen days, one scale from zero, a mark at each change to the spec", () => {
  const s = W.designView(doc()).series;
  assert.equal(s.days.length, 14);
  assert.deepEqual([s.max, s.axis, s.unit], [6, "open gaps", "gaps"]);
  // the second review of #47 (screens 2): the days are the factory's since data 8, so the label no longer says UTC
  assert.equal(s.under, "Day of the month, 2026-11-07 to 2026-11-20, in the factory's time zone; each bar is the gaps open " +
    "at the day's end, today's now.");
  assert.deepEqual(s.days.slice(-2).map((d) => [d.day, d.open, d.frac]), [["2026-11-19", 5, 5 / 6], ["2026-11-20", 6, 1]]);
  assert.deepEqual(s.marks.map((m) => [m.day, m.text]), [["2026-11-16", "co-2.md: closed 0 gaps, opened 6"]]);
  const d = doc();
  d.design.open_series.forEach((r) => { r.open = 0; });
  assert.equal(W.designView(d).series.empty, "No gap was open in the last fourteen days.");
});

test("by kind, for the open phase: found while planning beside found in build", () => {
  const k = W.designView(doc()).kinds;
  assert.equal(k.phase, "2");
  assert.deepEqual(k.rows.filter((r) => r.planning + r.build).map((r) => [r.kind, r.planning, r.build]),
    [["contradiction", 0, 1], ["silent", 0, 1], ["untestable", 0, 1]]);
});

test("the resolution doc: what the vault settled, waiting for a design session; empty says nothing to review", () => {
  assert.deepEqual(W.designView(doc()).resolution.lines,
    ["gap4 · settled by keeper · change order co-1.md · 2026-10-29 · The tick's format · provisional"]);
  const d = doc();
  d.resolution = { open: [], closed: 0, read: true };
  assert.equal(W.designView(d).resolution.empty, "Nothing to review: the vault has settled nothing that waits for a design session.");
  d.resolution.read = false;
  assert.equal(W.designView(d).resolution.empty, "The resolution doc was not read: no vault is named, or it is not there yet.");
});

test("open questions, the oldest first, each with the orders it holds and who has it", () => {
  const q = W.designView(doc()).questions;
  assert.deepEqual(q.map((r) => [r.id, r.who, r.holds, r.age]), [
    ["q3", "builders", "p1-t1305-wo11-store-the-piece", "2d 2h"], ["q1", "you", "p1-t1502-wo5-store-the-piece", "5h"], ["q2", "the vault (keeper)", "p1-t1504-wo8-store-the-piece", "2h"]]);
  assert.deepEqual(q.map((r) => r.tone), ["other", "you", "other"]);
});

test("a change order that closed three gaps and opened one says so", () => {
  const d = doc();
  d.change_orders = [{ name: "Board/Changes/co-9.md", t: 1795000000, from: "design", closed: 3, opened: 1, commit: "c0ffee" }];
  assert.deepEqual(W.designView(d).changeOrders.map((c) => c.text), ["co-9.md · from design · 2026-11-18 · closed 3 gaps · opened 1"]);
  d.change_orders[0].day = "2026-11-17";          // the second review of #47 (data 5a): the collector's day, the zone's
  assert.deepEqual(W.designView(d).changeOrders.map((c) => c.text), ["co-9.md · from design · 2026-11-17 · closed 3 gaps · opened 1"]);
  d.change_orders = [];
  assert.equal(W.designView(d).changeOrdersEmpty, "No change order applied yet.");
});

test("the second review of #47 (screens 5): a command on Needs you and on Health's list does not break inside", () => {
  const css = require("node:fs").readFileSync(require("node:path").join(__dirname, "..", "static", "app.css"), "utf8");
  assert.match(css, /\.wk-act[^{]*\{[^}]*white-space:\s*nowrap/);
  assert.match(css, /\.hw-it-a[^{]*\{[^}]*white-space:\s*nowrap/);
});

test("no amber where nothing needs the owner: the waits chart's limit line and the Design headline's \"more\"", () => {
  const css = require("node:fs").readFileSync(require("node:path").join(__dirname, "..", "static", "app.css"), "utf8");
  const rule = (sel) => (css.match(new RegExp(sel.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + " \\{[^}]*\\}")) || [""])[0];
  assert.ok(rule("#view-health .hw-q.limit"), "the limit line has its rule");
  assert.doesNotMatch(rule("#view-health .hw-q.limit"), /--wait/);
  assert.match(rule("#view-design .dz-big.tone-bad"), /var\(--bad\)/);
  assert.equal(rule("#view-design .dz-big.tone-you"), "", "no amber headline");
});

// the review of #47 (screens 17): a spec anchor is shown as its page (and heading), not raw
test("spec links read as words: a block anchor drops, a heading reads after its page, an alias wins", () => {
  assert.equal(W.readable("The Store#^p1-t1504-builders-section"), "The Store");
  assert.equal(W.readable("[[The tick's format]]"), "The tick's format");
  assert.equal(W.readable("[[The Store#Readings]]"), "The Store › Readings");
  assert.equal(W.readable("[[The Store#^b1|the store's key]]"), "the store's key");
  assert.equal(W.readable("plain words"), "plain words");
  const r = W.designView(doc()).resolution.lines;
  assert.ok(r.length && r.every((l) => !/\[\[|\]\]/.test(l)), r.join("\n"));
  assert.match(r[0], /· The tick's format ·/);
});
