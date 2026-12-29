// v22.3 (K8): goal work and the punch list on the Board, the Roadmap and Efficiency, from the one work document
// (samples/fleet-monitor-work/sample-work-lists.json, made by tools/work_sample.py --write).
const test = require("node:test");
const assert = require("node:assert/strict");
const S = require("./_samples.js");
const W = require("../static/work-logic.js");

const doc = () => S.load("fleet-monitor-work", "sample-work-lists.json");
const plain = () => S.load("fleet-monitor-work", "sample-work.json");
const goal = (v, id) => v.goals.find((g) => g.id === id);
const phase2 = (d) => W.phaseSpine(d).find((i) => i.type === "phase" && i.number === "2");

test("a goal's bar in its parts: goal work, then what was not recorded, then the punch list, lower", () => {
  const d = doc(), g = goal(W.goalView(d), "p1-store2");
  assert.deepEqual(g.segments.map((s) => s.label), ["goal work: 1 picked", "goal work: 1 open", "goal work: 2 held on you",
    "goal work: 1 held on others", "list not recorded: 1 done", "punch list: 1 done"]);
  assert.equal(g.segments.reduce((n, s) => n + s.n, 0), d.goals.find((x) => x.id === "p1-store2").counts.orders);
  assert.equal(W.segmentsText(g.segments), "goal work: 1 picked, 1 open, 2 held on you, 1 held on others; " +
    "list not recorded: 1 done; punch list: 1 done");
  assert.equal(W.segmentsText(goal(W.goalView(plain()), "p1-store2").segments), "1 done, 1 picked, 1 open, 2 held on you, 1 held on others");
  assert.ok(Math.abs(g.segments.reduce((n, s) => n + s.frac, 0) - 1) < 1e-9);
  assert.deepEqual(g.segments.map((s) => /seg-part/.test(s.cls)), [true, false, false, false, true, true]);
  assert.deepEqual(g.segments.map((s) => /seg-punch/.test(s.cls)), [false, false, false, false, false, true]);
});

test("the line under a goal, and the phase's with its limit", () => {
  const v = W.goalView(doc());
  assert.equal(goal(v, "p1-gauge3").lists, "Goal orders 0 of 2 · Punch list 0 done, 4 left");
  assert.equal(v.lists, "Goal orders 0 of 7 · Punch list 1 done, 1 merged, 4 left, limit 3 · 1 order picked before the lists: not recorded");
  assert.deepEqual(v.listsNow, []);
});

test("held by its list alone, and the check, in words", () => {
  const d = doc(), l = d.phases.find((p) => p.number === "2").lists;
  l.held_since = 1; l.held_seconds = 2 * 86400;
  l.check = { state: "open", order: "wo20", blocks: 1, left_out: 0 };
  assert.deepEqual(W.goalView(d).listsNow.map((x) => x.text), ["Held by its punch list alone · 2d",
    "Phase check wo20: under way, 1 finding blocked the phase"]);
  l.held_since = null; l.check = { state: "ended", order: "wo20", blocks: 0, left_out: 2 };
  assert.deepEqual(phase2(d).listsNow.map((x) => x.text), ["Was held by its punch list alone for 2d",
    "Phase check wo20: ended, 2 parts not covered"]);
  l.check = { state: "settling", order: null, blocks: 0, left_out: 0 };
  assert.equal(phase2(d).listsNow[1].text, "Phase check: waits for the orders under way");
  l.check = { state: "waits", why: "it starts after the reset" };
  assert.equal(phase2(d).listsNow[1].text, "Phase check waits: it starts after the reset");
});

test("a task on the punch list says so on its row", () => {
  const v = W.goalView(doc()), t = (id) => v.goals.flatMap((g) => g.tasks).find((x) => x.id === id);
  assert.equal(t("p1-t1305-builders").onList, "punch list");
  assert.equal(t("p1-t1501-builders").onList, null);
  assert.equal(t("p1-t1506-builders").state, "merged");
});

test("the Roadmap: the same bar and line, what each list cost, and a percentage of must-finish requirements only", () => {
  const d = doc(), p = phase2(d), g = p.goals.find((x) => x.id === "p1-store2");
  assert.deepEqual(g.segments, goal(W.goalView(d), "p1-store2").segments);
  assert.equal(p.lists, W.goalView(d).lists);
  assert.equal(p.listsCosts[0], "Goal work: 0 orders done · 684.15k weighted tokens · 18h building · 2 denials");
  assert.equal(p.listsCosts.length, 3);
  assert.equal(p.goals.find((x) => x.id === "p1-gauge3").text, "0 of 5 orders done · 0 of 2 requirements proven");
  assert.equal(W.barKeys(d).length, W.BAR_KEY.length + 1);
});

test("Efficiency: each list's share of the week's tokens", () => {
  const l = W.spendView(doc()).lists;
  assert.equal(l.empty, null);
  assert.deepEqual(l.rows.map((r) => [r.week, r.parts.map((p) => p.text)]), [["2026-11-16", ["49%", "27%", "24%"]]]);
});

test("the planner's work on the lists, in its own words", () => {
  const d = doc();
  d.agents.find((a) => a.type === "planner").jobs = [{ order: "phase 2", job_id: "punch@2", status: "list", job: true, what: "bring the list down" }];
  assert.equal(W.agentView(d).agents.find((a) => a.name === "planner").jobs[0].waits, "bring the list down");
});

test("a phase with no lists reads as before", () => {
  const d = plain(), v = W.goalView(d);
  assert.deepEqual([v.lists, v.listsNow, v.goals[0].lists], [null, [], null]);
  assert.ok(v.goals.every((g) => g.segments.every((s) => !/seg-p(art|unch)/.test(s.cls))));
  assert.deepEqual(W.barKeys(d), W.BAR_KEY);
  assert.match(W.spendView(d).lists.empty, /the share counts from the first phase with two lists/);
});
