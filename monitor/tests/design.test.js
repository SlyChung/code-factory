// v17.2 (K3): the Design screen's logic (static/design-logic.js), over sample-design.json, which the collector builds
// from the board sample with invented gap notes (tools/board_sample.py --write). No DOM.
const test = require("node:test");
const assert = require("node:assert/strict");
const S = require("./_samples.js");
const D = require("../static/design-logic.js");
const B = require("../static/board-logic.js");
const L = require("../static/logic.js");

const doc = () => S.load("fleet-monitor-board", "sample-design.json");

test("the headline: the current goal so far against the last finished one, and the change", () => {
  const h = D.headline(doc());
  assert.equal(h.text, "p1-clock2: 0.17 gaps found in build per requirement so far · p1-clock1 ended at 2.00");
  assert.equal(h.change, "▼ 92% against p1-clock1");
  assert.equal(h.tone, "good");
  assert.equal(D.headline({ headline: { current: null, last: null, change: null, text: "" } }).text, "No phase under way yet.");
});

test("a row per goal in phase order: requirements, review and build gaps, per requirement, the catch rate", () => {
  const rows = D.phaseRows(doc());
  assert.deepEqual(rows.map((r) => r.goal), ["p1-clock1", "p1-clock2", "p1-clock3", "p1-ledger1"]);
  const g1 = rows[0];
  assert.deepEqual([g1.build, g1.review, g1.perReq, g1.catchRate, g1.state, g1.hunt],
    ["4", "1", "2.00", "20%", "final", "—"], "frozen at accomplished: final; no review: no hunt to show");
  assert.deepEqual([rows[1].catchRate, rows[1].state, rows[1].hunt], ["50%", "so far", "yes"]);
  assert.equal(rows[3].catchRate, "—", "no gap either way");
  const d = doc();
  d.phases[0].backfilled = 2;
  assert.equal(D.phaseRows(d)[0].backfilledText, "2 backfilled");
});

test("by kind: a line per kind over the phases, and the selected phase's counts with the flag", () => {
  const d = doc();
  const c = D.kindChart(d);
  assert.deepEqual(c.series.map((s) => s.kind), ["silent", "contradiction", "interface", "untestable", "prerequisite", "ruling", "other"]);
  assert.deepEqual(c.phases, ["p1-clock1", "p1-clock2"]);
  const t = D.kindTable(d, "p1-clock1");
  assert.deepEqual(t.find((r) => r.kind === "silent"), { kind: "silent", review: 1, build: 2, through: false });
  d.kinds.through = ["silent"];
  assert.equal(D.kindTable(d, "p1-clock1").find((r) => r.kind === "silent").through, true);
  assert.equal(D.throughText(d), "keeps getting through: silent — a step for method/gap-hunt.md (step 9)");
  assert.equal(D.throughText(doc()), "");
});

test("the open questions: kind, found, age, the task each parks, and its path; never a body", () => {
  const rows = D.openRows(doc());
  assert.deepEqual(rows.map((r) => [r.title, r.kind, r.found, r.age]), [
    ["A commit that fails halfway", "silent", "found in build", "10 d"], ["The ledger key", "prerequisite", "found in build", "3 d"]]);
  assert.deepEqual(rows[0].tasks, [{ id: "p1-t5-builders", href: "#/board/p1-t5-builders" }]);
  assert.equal(rows[0].path, "Questions/p1-clock2/A commit that fails halfway.md");
});

test("the next goal: its review, the hunt, its gaps by kind, its owner items", () => {
  const n = D.nextView(doc());
  assert.equal(n.title, "Next: p1-clock3 · The ledger balances nightly");
  assert.deepEqual(n.lines, ["readiness review: written, 1 open item, not signed off", "gap hunt: not run",
    "gaps found so far: silent 1", "owner items: none named"]);
  assert.equal(n.tone, "bad", "not ready to open");
  assert.equal(D.nextView({ next: null }), null);
});

test("the tab's route, and the Roadmap's goal card links to this screen at that goal", () => {
  assert.ok(L.VIEWS.indexOf("design") > -1);
  assert.equal(L.BAR[L.BAR.indexOf("roadmap") + 1], "design", "the tab after Roadmap");
  assert.deepEqual(L.parseRoute("#/design?goal=p1-clock1"), { view: "design", id: null, query: { goal: "p1-clock1" } });
  assert.equal(D.goalOf(L.parseRoute("#/design?goal=p1-clock1")), "p1-clock1");
  const g = { id: "p1-clock1", place: "accomplished", design: { build: 3, review: 0, per_req: 0.27, kinds: [], review_kinds: [],
    by_hand: 0, backfilled: 0, late: 0, frozen: true } };
  assert.equal(B.designText(g).href, "#/design?goal=p1-clock1");
});
