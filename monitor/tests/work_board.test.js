// v19.5 (K2): the Board's three views (By goal, By agent, Unplanned), each from the one work document
// (GET /api/work, samples/fleet-monitor-work/sample-work.json, made by tools/work_sample.py --write).
const test = require("node:test");
const assert = require("node:assert/strict");
const S = require("./_samples.js");
const W = require("../static/work-logic.js");

const doc = () => S.load("fleet-monitor-work", "sample-work.json");
const goal = (v, id) => v.goals.find((g) => g.id === id);
const task = (v, id) => v.goals.flatMap((g) => g.tasks).find((t) => t.id === id);

test("the three views, By goal first", () => {
  assert.deepEqual(W.VIEWS.map((v) => v.label), ["By goal", "By agent", "Unplanned"]);
  assert.equal(W.viewKey("agent"), "agent");
  assert.equal(W.viewKey("nonsense"), "goal");
});

test("By goal: the phase's line, with every count", () => {
  const v = W.goalView(doc());
  assert.deepEqual(v.line.map((p) => p.text), ["phase 2", "2 goals", "9 tasks", "10 work orders", "2 held on you",
    "4 held on others", "1 stuck"]);
  assert.deepEqual(v.line.slice(4).map((p) => p.tone), ["you", "other", "stuck"]);
});

test("each what-holds-it case, in words and in its tone", () => {
  const v = W.goalView(doc(), (id) => (id === "m-1" ? "a subject" : null));
  const box = (id) => task(v, id).hold;
  assert.deepEqual([box("store-t1").kicker, box("store-t1").tone], ["NOTHING HOLDS IT", "moving"]);
  assert.deepEqual([box("store-t2").kicker, box("store-t2").tone, box("store-t2").text],
    ["HELD ON YOU · 5h", "you", "Which clock does the store read: the tick clock or the wall clock?"]);
  assert.equal(box("store-t2").sub, "q-1 · put to you");
  assert.deepEqual([box("store-t3").kicker, box("store-t3").tone, box("store-t3").sub],
    ["RUN REQUEST ON YOU · 1d 6h", "you", 'factory run R-4, or factory deny R-4 "<reason>"']);
  assert.deepEqual([box("store-t4").kicker, box("store-t4").tone], ["HELD ON THE VAULT · 2h", "other"]);
  assert.deepEqual([box("gauge-t1").kicker, box("gauge-t1").text], ["HELD ON job-4 · 6h", "job-4 (builders) is picked"]);
  assert.deepEqual([box("gauge-t2").kicker, box("gauge-t2").tone], ["STUCK, SHOWN TO YOU · 4h", "stuck"]);
  // the review of #47 (screens 3): the command names the order, as `factory board free <wo>` needs
  assert.equal(box("gauge-t2").sub, "yours: factory board free job-12");
  assert.equal(W.holdBox({ kind: "stuck", by: "denials", order: "job-12", age: 60 }).sub,
    "stuck by denials: the planner writes its replacement");
  assert.deepEqual([box("gauge-t5").kicker, box("gauge-t5").tone], ["HELD ON BUILDERS · 2d 2h", "other"]);
  assert.equal(W.holdBox({ kind: "unnamed", age: 3600 }).text, "held on nothing it can name");
});

// the review of #47 (screens 4): a task with no orders that a gap holds says so, not "nothing holds it"
test("a task held by a gap: HELD ON the gap, grey; amber when the gap is with the owner", () => {
  const v = W.goalView(doc());
  const h = task(v, "gauge-t3").hold;
  assert.deepEqual([h.kicker, h.tone, h.kind], ["HELD ON gap-3 · 6h", "other", "gap"]);
  assert.equal(h.text, "gauge-t3-r1 cannot be tested as written: an hour of readings in a test");
  assert.equal(h.sub, "gap-3 · with the planner");
  const d = doc();
  const g = d.unplanned.planner.gaps.pop();
  d.unplanned.with_you.push(Object.assign(g, { who: "owner" }));
  const y = task(W.goalView(d), "gauge-t3").hold;
  assert.deepEqual([y.kicker, y.tone, y.sub], ["HELD ON gap-3 · 6h", "you", "gap-3 · with you"]);
  d.unplanned.with_you.pop();
  const n = task(W.goalView(d), "gauge-t3").hold;          // the gap not in the record's tables: its name, grey
  assert.deepEqual([n.kicker, n.tone], ["HELD ON gap-3", "other"]);
  assert.equal(task(v, "gauge-t4").hold.kicker, "NOTHING HOLDS IT", "the planner writes its orders now");
});

test("a goal's bar adds up to its orders, and says each status in words", () => {
  const v = W.goalView(doc());
  for (const id of ["store-g2", "gauge-g3"]) {
    const g = goal(v, id);
    const n = g.segments.reduce((a, s) => a + s.n, 0);
    assert.equal(n, Number(g.counts.split(" · ")[1].split(" ")[0]), id);
    assert.ok(Math.abs(g.segments.reduce((a, s) => a + s.frac, 0) - 1) < 1e-9, id);
  }
  // the review of #47 (screens 5): held on the owner is its own segment, amber; the rest held is grey
  assert.deepEqual(goal(v, "store-g2").segments.map((s) => [s.label, s.cls]), [["1 done", "seg-done"], ["1 picked", "seg-prog"],
    ["1 open", "seg-todo"], ["2 held on you", "seg-held tone-you"], ["1 held on others", "seg-held tone-other"]]);
  assert.deepEqual(goal(v, "gauge-g3").segments.map((s) => s.label), ["3 held on others", "1 stuck"]);
  assert.equal(goal(v, "gauge-g3").proven, "1 of 6 requirements proven");
});

test("a goal's edge says its state: held on you first, then stuck, then moving, then held on others", () => {
  const v = W.goalView(doc());
  assert.deepEqual(v.goals.map((g) => [g.id, g.tone]), [["gauge-g3", "stuck"], ["store-g2", "you"]]);
  const tone = (bar, counts) => W.goalTone({ bar, counts: Object.assign({ held_on_you: 0, held_on_others: 0, stuck: 0 }, counts) });
  assert.equal(tone({ held: 1, stuck: 1 }, { held_on_you: 1, stuck: 1 }), "you");
  assert.equal(tone({ picked: 1, held: 1 }, { held_on_others: 1 }), "moving");
  assert.equal(tone({ held: 2 }, { held_on_others: 2 }), "other");
  assert.equal(tone({ done: 2 }, {}), "moving");
  assert.equal(tone({}, {}), "other");
});

test("a task's orders in order, a linked one joined to the one before, a free one marked", () => {
  const v = W.goalView(doc());
  assert.deepEqual(task(v, "store-t1").orders.map((o) => [o.text, o.joined, o.free]),
    [["job-3 · builders · done", false, false], ["job-4 · builders · picked", true, false]]);
  assert.deepEqual(task(v, "store-t3").orders.map((o) => o.free), [true, true]);
});

test("a task with no orders says so, and when the planner will write them", () => {
  const v = W.goalView(doc());
  assert.equal(task(v, "gauge-t4").noOrders, "No work orders yet: the planner writes them now (on the planner's list)");
  assert.equal(task(v, "gauge-t3").noOrders, "No work orders yet: gap-3 holds it");
  assert.equal(task(v, "store-t1").noOrders, null);
});

test("an empty phase says so in words", () => {
  const d = doc();
  d.open_phase = null;
  assert.match(W.goalView(d).empty, /^No phase is open/);
  assert.deepEqual(W.goalView(d).goals, []);
});

// the review of #47 (screens 6): what needs the owner first: run requests, questions held on him, stuck orders
test("what needs you: each run request, question and stuck order, with its age and action, oldest first in each", () => {
  const v = W.ownerView(doc());
  assert.equal(v.title, "Needs you · 5");
  assert.deepEqual(v.items.filter((i) => i.kind !== "gap").map((i) => [i.order, i.href, i.tone, i.what, i.age, i.action]), [
    ["job-6", "#/board/store-t3", "you", "run request R-4", "1d 6h", 'factory run R-4, or factory deny R-4 "<reason>"'],
    ["job-5", "#/board/store-t2", "you", "your answer to q-1: Which clock does the store read: the tick clock or the wall clock?",
      "5h", 'factory board answer q-1 "<answer>"'],
    ["job-12", "#/board/gauge-t2", "stuck", "stuck: the stale clock cannot be faked in a test", "4h", "factory board free job-12"]]);
  const d = doc();
  d.orders.forEach((o) => { o.hold = null; });
  d.unplanned.with_you = [];
  assert.deepEqual([W.ownerView(d).items, W.ownerView(d).empty], [[], "Nothing on the board waits on you."]);
});

// the second review of #47 (screens 1): the gaps escalated to the owner wait on him too
test("what needs you counts the gaps with you, each with what is missing, its age and the action", () => {
  const v = W.ownerView(doc());
  assert.equal(v.title, "Needs you · 5");
  const gaps = v.items.filter((i) => i.kind === "gap");
  assert.deepEqual(gaps.map((i) => [i.order, i.href, i.tone, i.what, i.age, i.action]), [
    ["gap-1", "#/board/:unplanned", "you", "gap: store-t1 and store-t4 both name the reading's key", "2d",
      "rule it in a design session"],
    ["gap-7", "#/board/:unplanned", "you", "gap: forward within a second, or within a tick?", "20h",
      "rule it in a design session"]]);
  const d = doc();
  d.orders.forEach((o) => { o.hold = null; o.status = o.status === "stuck" ? "picked" : o.status; });
  const none = W.ownerView(d);
  assert.equal(none.title, "Needs you · 2");
  assert.equal(none.empty, null);
  assert.deepEqual(none.items.map((i) => i.order), ["gap-1", "gap-7"]);
  d.unplanned.with_you = [];
  assert.deepEqual([W.ownerView(d).items, W.ownerView(d).empty], [[], "Nothing on the board waits on you."]);
});

test("By agent: each agent's jobs in the kit's rank, its model and state above, the week below", () => {
  const v = W.agentView(doc());
  const b = v.agents.find((a) => a.name === "builders");
  assert.equal(b.head, "Sonnet · working");
  assert.deepEqual(b.jobs.map((j) => j.order), doc().agents.find((a) => a.name === "builders").jobs.map((j) => j.order));
  assert.equal(b.jobs.find((j) => j.order === "job-5").waits, "held on you · 5h");
  assert.equal(b.jobs.find((j) => j.order === "job-13").waits, "held on nothing it can name · 1h");
  const p = v.agents.find((a) => a.name === "planner");      // the review of #47 (data 5): its jobs, not orders
  assert.deepEqual([p.empty, p.jobs.map((j) => [j.order, j.waits])], [null, [["gauge-t4", "write its orders"]]]);
  assert.equal(v.week, "Last 7 days: 1 run request · 1 question answered · 1 verdict confirmed · 2 denied");
});

test("By agent, the second review of #47: the planner's phase job, and a task not named twice", () => {
  // data 3: its phase jobs were left out and the list said "No jobs."; screens 5: "gauge-t4 orders · gauge-t4 · ..."
  const d = doc();
  const planner = d.agents.find((a) => a.name === "planner");
  planner.jobs = [{ order: "phase 4", job_id: "phase@4", status: "phase", task: "panel-g9", job: true, hold: null },
    { order: "gauge-t4", job_id: "orders@gauge-t4", status: "orders", task: "gauge-t4", job: true, hold: null },
    { order: "q-3", job_id: "question@q-3", status: "question", task: "job-7", job: true, hold: null }];      // v21.11 (K3)
  const p = W.agentView(d).agents.find((a) => a.name === "planner");
  assert.deepEqual(p.jobs.map((j) => [j.order, j.task, j.waits]), [
    ["phase 4", "panel-g9", "plan its goals: write their tasks"], ["gauge-t4", "", "write its orders"],
    ["q-3", "job-7", "a question put to it: answer it"]]);
  planner.jobs = [];
  assert.equal(W.agentView(d).agents.find((a) => a.name === "planner").empty,
    "No jobs on the record: no phase to plan, no question, no stuck order, no task to order.");
});

test("Unplanned: counts, the three tables in order, and what else the planner found", () => {
  const v = W.unplannedView(doc());
  assert.deepEqual(v.counts, ["2 gaps with you", "3 gaps with the vault", "1 gap with the planner", "4 tasks without orders"]);
  assert.deepEqual(v.tables.map((t) => t.title), ["With you", "With the vault", "The planner fills, from the code"]);
  const r = v.tables[0].rows[0];
  assert.deepEqual([r.gap, r.level, r.where, r.kind, r.holds, r.age, r.why],
    ["gap-1", "task", "The Store", "contradiction", "store-t4", "2d",
      "two tasks cannot both own the key, and the format has no way back"]);   // #47 (17): readable
  assert.deepEqual(v.tables[2].tasks.map((t) => t.task), ["gauge-t3", "gauge-t4", "relay-t1", "panel-t1"]);
  assert.equal(v.tables[2].tasks[1].found, "0 gaps filed · 1 already true");
  // the review of #47 (screens 9): what the planner found, as four tiles
  assert.equal(v.found.title, "Also found this phase (phase 2)");
  assert.deepEqual(v.found.tiles.map((t) => [t.n, t.text]), [[1, "requirement already true in the code"],
    [1, "requirement that could not be tested as written"], [1, "task split across trades"], [1, "order replaced after denials"]]);
  const d = doc();
  Object.assign(d.unplanned.found, { already_true: 3, split: 0 });
  assert.deepEqual(W.unplannedView(d).found.tiles.slice(0, 3).map((t) => [t.n, t.text]), [[3, "requirements already true in the code"],
    [1, "requirement that could not be tested as written"], [0, "tasks split across trades"]]);
});

test("an empty unplanned board says so in words", () => {
  const v = W.unplannedView({ unplanned: { counts: { with_you: 0, with_vault: 0, planner_gaps: 0, tasks_without_orders: 0 } } });
  assert.equal(v.empty, "Nothing is unplanned: no gap is open, and every task has its work orders.");
});

test("the three views read one payload: no view needs another document", () => {
  const d = doc();
  const frozen = JSON.stringify(d);
  W.goalView(d); W.agentView(d); W.unplannedView(d);
  assert.equal(JSON.stringify(d), frozen, "nothing written into the payload");
});

// the second review of #47, the owner's ruling: the escalation's reason is "why it came"; one escalated before it says so
test("why a gap came to the owner: its escalation's reason, or not recorded", () => {
  const rows = W.unplannedView(doc()).tables.find((t) => t.key === "you").rows;
  assert.deepEqual(rows.map((r) => [r.gap, r.why]), [
    ["gap-1", "two tasks cannot both own the key, and the format has no way back"], ["gap-7", "not recorded"]]);
});


// the second review of #47, the owner's ruling: kit-made orders count on Health only; each screen says what it counts
test("each screen says what it counts", () => {
  assert.equal(W.goalView(doc()).counts,
    "Counts the phase's work orders only; the kit's own orders (merge, mail, answer, gap) are counted on Health.");
  assert.equal(W.ownerView(doc()).counts, "Counts every order held on you or stuck, the kit's own too, and each gap with you.");
  assert.equal(W.healthView(doc()).top.counts, "Counts every order, the kit's own (merge, mail, answer, gap) too.");
});
