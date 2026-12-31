// v19.5 (K3): the Roadmap by phase, oldest first, with where the factory is now, from the one work document
// (GET /api/work, samples/fleet-monitor-work/sample-work.json).
const test = require("node:test");
const assert = require("node:assert/strict");
const S = require("./_samples.js");
const W = require("../static/work-logic.js");

const doc = () => S.load("fleet-monitor-work", "sample-work.json");
const items = (d) => W.phaseSpine(d || doc());
const phase = (n, d) => items(d).find((i) => i.type === "phase" && i.number === n);
const step = (p, label) => p.steps.find((s) => s.label === label);

test("oldest first: the finished phase and the upgrade by their days, Now, the open phase, then the phases to come", () => {
  assert.deepEqual(items().map((i) => (i.type === "phase" ? i.type + " " + i.number : i.type)),
    ["phase 1", "upgrade", "now", "phase 2", "phase 3", "phase 4", "phase 5"]);
  const up = items().find((i) => i.type === "upgrade");
  assert.deepEqual([up.kicker, up.text], ["FACTORY UPGRADE · 2026-11-15", "kit v2.0.0"]);
});

test("a finished phase with no day of closing goes by the day its last goal was accomplished", () => {
  const d = doc();
  const p = d.phases.find((x) => x.state === "finished");
  p.closed = null;
  p.accomplished = "2026-11-20";                                     // v21.11: the upgrade's day is 2026-11-15
  assert.deepEqual(items(d).slice(0, 2).map((i) => i.type), ["upgrade", "phase"]);
});

test("each kind of phase says its kind in words", () => {
  assert.deepEqual(["1", "2", "3", "4", "5"].map((n) => [phase(n).kicker, phase(n).tone]), [
    ["FINISHED · CLOSED 2026-11-02 · VERSION 0.1.0", "done"], ["OPEN SINCE 2026-11-09", "moving"], ["BEING PLANNED", "other"],
    ["PLANNED", "other"], ["BEING PLANNED", "other"]]);
});

test("a finished phase: its goals, tasks and orders, gaps found in build and per requirement, the share denied", () => {
  const p = phase("1");
  assert.deepEqual(p.lines, ["1 goal · 1 task · 2 work orders", "3 of 3 requirements proven",
    "Gaps: 1 found in build (0.33 per requirement) · 1 found while planning · 2 settled by the vault, 0 put to you",
    "Verdicts: 1 of 3 denied (33%)"]);
  assert.equal(p.steps, null, "a finished phase shows no planning steps");
});

test("the open phase: each goal's orders done and requirements proven, the orders held on you with the oldest's age", () => {
  const p = phase("2");
  assert.deepEqual(p.goals.map((g) => [g.id, g.text]), [
    ["p1-gauge3", "0 of 4 orders done · 1 of 6 requirements proven"],
    ["p1-store2", "1 of 6 orders done · 0 of 7 requirements proven"]]);
  assert.deepEqual(p.you, { text: "2 orders held on you · the oldest 1d 6h", tone: "you" });
  assert.equal(step(p, "Tasks with orders").text, "7 of 9");
  assert.equal(p.fill, 1 / 13, "the marker fills by the share of requirements proven");
});

test("the four planning steps, as counts, from the sample record", () => {
  const p = phase("3");
  assert.deepEqual(p.steps.map((s) => [s.label, s.text, s.done]), [
    ["Scope defined", "yes", true], ["Goals written", "1", true], ["Tasks written", "1 of 1 goals", true],
    ["Tasks with orders", "0 of 1", false]]);
  assert.equal(p.gaps, "Open gaps: 1 with you · 1 with the vault · 0 with the planner");
  assert.deepEqual(phase("4").steps.map((s) => s.done), [true, true, true, false]);
});

test("a phase with no scope says scope is not defined, and who has it", () => {
  const p = phase("5");
  assert.deepEqual([step(p, "Scope defined").text, step(p, "Scope defined").done], ["no: the vault has it", false]);
  assert.equal(step(p, "Goals written").text, "0");
  assert.equal(p.gaps, "Open gaps: 0 with you · 1 with the vault · 0 with the planner");
  const d = doc();
  d.phases.find((x) => x.number === "5").steps.scope.who = "owner";
  assert.equal(step(phase("5", d), "Scope defined").text, "no: you have it");
});

test("with no phase open, Now follows the last finished phase", () => {
  const d = doc();
  d.open_phase = null;
  d.phases = d.phases.filter((p) => p.state !== "open");
  assert.deepEqual(items(d).map((i) => (i.type === "phase" ? i.number : i.type)), ["1", "upgrade", "now", "3", "4", "5"]);
});

test("no phases says so in words", () => {
  assert.deepEqual(W.phaseSpine({ phases: [], upgrades: [] }).map((i) => [i.type, i.text]),
    [["empty", "No phases in the board's record yet: the owner writes the first phase's scope."]]);
});

// the second review of #47, the owner's ruling (screens 16): the Roadmap's goal bars, percentage, toggles, key and expand
test("each goal's bar, split as the Board's, and its percentage of requirements proven", () => {
  const seg = (g) => g.segments.map((s) => s.key + "/" + s.n);
  assert.deepEqual(phase("2").goals.map((g) => [g.id, g.pct, seg(g)]), [
    ["p1-gauge3", "17%", ["held/3", "stuck/1"]],
    ["p1-store2", "0%", ["done/1", "picked/1", "open/1", "held-you/2", "held/1"]]]);
  assert.deepEqual(phase("1").goals.map((g) => [g.id, g.pct, seg(g)]), [["p1-clock1", "100%", ["done/2"]]]);
  assert.deepEqual(phase("4").goals.map((g) => [g.id, g.pct, seg(g)]), [["p1-panel5", "–", []]]);
});

test("the toggles: finished, open and to come, each with its count; Now is always shown", () => {
  assert.deepEqual(W.phaseCounts(doc()), { accomplished: 1, current: 1, planned: 3 });
  const kinds = (show) => W.phaseSpine(doc(), show).map((i) => (i.type === "phase" ? "phase " + i.number : i.type));
  assert.deepEqual(kinds({ accomplished: false, current: true, planned: true }), ["now", "phase 2", "phase 3", "phase 4", "phase 5"]);
  assert.deepEqual(kinds({ accomplished: true, current: false, planned: false }), ["phase 1", "upgrade", "now"]);
  assert.deepEqual(kinds({ accomplished: false, current: false, planned: false }), ["now"]);
});

test("the key says what each segment of a goal's bar counts", () => {
  assert.deepEqual(W.BAR_KEY.map((k) => [k.cls, k.text]), [
    ["seg-done", "done"], ["seg-prog", "in progress: picked, reported or being merged"], ["seg-todo", "to do: open or new"],
    ["seg-held tone-you", "held on you"], ["seg-held tone-other", "held on others"], ["seg-stuck", "stuck"]]);
});

test("v2.0.0 (K7): the version now, the one a phase made and the one each phase will make", () => {
  assert.equal(items().find((i) => i.type === "now").text, "Now · version 0.1.0");
  assert.equal(phase("1").kicker, "FINISHED · CLOSED 2026-11-02 · VERSION 0.1.0");
  assert.deepEqual(["2", "3", "4", "5"].map((n) => phase(n).lines), [["Its close makes version 0.2.0"], ["Its close makes version 0.3.0"],
    ["Its close makes version 0.4.0"], ["Its close makes version 0.5.0"]]);
  const d = doc();                                       // a document from before it says nothing of one
  delete d.version;
  d.phases.forEach((p) => { delete p.version; delete p.will_make; });
  assert.equal(items(d).find((i) => i.type === "now").text, "Now");
  assert.deepEqual([phase("1", d).kicker, phase("2", d).lines], ["FINISHED · CLOSED 2026-11-02", []]);
});
