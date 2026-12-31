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
  assert.deepEqual([box("p1-t1501-builders").kicker, box("p1-t1501-builders").tone], ["NOTHING HOLDS IT", "moving"]);
  assert.deepEqual([box("p1-t1502-builders").kicker, box("p1-t1502-builders").tone, box("p1-t1502-builders").text],
    ["HELD ON YOU · 5h", "you", "Which clock does the store read: the tick clock or the wall clock?"]);
  assert.equal(box("p1-t1502-builders").sub, "q1 · put to you");
  assert.deepEqual([box("p1-t1503-builders").kicker, box("p1-t1503-builders").tone, box("p1-t1503-builders").sub],
    ["RUN REQUEST ON YOU · 1d 6h", "you", 'factory run run4, or factory deny run4 "<reason>"']);
  assert.deepEqual([box("p1-t1504-builders").kicker, box("p1-t1504-builders").tone], ["HELD ON THE VAULT · 2h", "other"]);
  assert.deepEqual([box("p1-t1301-builders").kicker, box("p1-t1301-builders").text], ["HELD ON p1-t1501-wo4-store-the-piece · 6h", "p1-t1501-wo4-store-the-piece (builders) is picked"]);
  assert.deepEqual([box("p1-t1302-builders").kicker, box("p1-t1302-builders").tone], ["STUCK, SHOWN TO YOU · 4h", "stuck"]);
  // the review of #47 (screens 3): the command names the order, as `factory board free <wo>` needs
  assert.equal(box("p1-t1302-builders").sub, "yours: factory board free p1-t1302-wo12-store-the-piece");
  assert.equal(W.holdBox({ kind: "stuck", by: "denials", order: "p1-t1302-wo12-store-the-piece", age: 60 }).sub,
    "stuck by denials: the planner writes its replacement");
  assert.match(W.holdBox({ kind: "stuck", by: "version", order: "wo13-clock", age: 60 }).sub, /^a change of version: the planner/);
  assert.deepEqual([box("p1-t1305-builders").kicker, box("p1-t1305-builders").tone], ["HELD ON BUILDERS · 2d 2h", "other"]);
  assert.equal(W.holdBox({ kind: "unnamed", age: 3600 }).text, "held on nothing it can name");
});

// the review of #47 (screens 4): a task with no orders that a gap holds says so, not "nothing holds it"
test("a task held by a gap: HELD ON the gap, grey; amber when the gap is with the owner", () => {
  const v = W.goalView(doc());
  const h = task(v, "p1-t1303-builders").hold;
  assert.deepEqual([h.kicker, h.tone, h.kind], ["HELD ON gap3 · 6h", "other", "gap"]);
  assert.equal(h.text, "t1303-r1 cannot be tested as written: an hour of readings in a test");
  assert.equal(h.sub, "gap3 · with the planner");
  const d = doc();
  const g = d.unplanned.planner.gaps.pop();
  d.unplanned.with_you.push(Object.assign(g, { who: "owner" }));
  const y = task(W.goalView(d), "p1-t1303-builders").hold;
  assert.deepEqual([y.kicker, y.tone, y.sub], ["HELD ON gap3 · 6h", "you", "gap3 · with you"]);
  d.unplanned.with_you.pop();
  const n = task(W.goalView(d), "p1-t1303-builders").hold;          // the gap not in the record's tables: its name, grey
  assert.deepEqual([n.kicker, n.tone], ["HELD ON gap3", "other"]);
  assert.equal(task(v, "p1-t1304-builders").hold.kicker, "NOTHING HOLDS IT", "the planner writes its orders now");
});

test("a goal's bar adds up to its orders, and says each status in words", () => {
  const v = W.goalView(doc());
  for (const id of ["p1-store2", "p1-gauge3"]) {
    const g = goal(v, id);
    const n = g.segments.reduce((a, s) => a + s.n, 0);
    assert.equal(n, Number(g.counts.split(" · ")[1].split(" ")[0]), id);
    assert.ok(Math.abs(g.segments.reduce((a, s) => a + s.frac, 0) - 1) < 1e-9, id);
  }
  // the review of #47 (screens 5): held on the owner is its own segment, amber; the rest held is grey
  assert.deepEqual(goal(v, "p1-store2").segments.map((s) => [s.label, s.cls]), [["1 done", "seg-done"], ["1 picked", "seg-prog"],
    ["1 open", "seg-todo"], ["2 held on you", "seg-held tone-you"], ["1 held on others", "seg-held tone-other"]]);
  assert.deepEqual(goal(v, "p1-gauge3").segments.map((s) => s.label), ["3 held on others", "1 stuck"]);
  assert.equal(goal(v, "p1-gauge3").proven, "1 of 6 requirements proven");
});

test("a goal's edge says its state: held on you first, then stuck, then moving, then held on others", () => {
  const v = W.goalView(doc());
  assert.deepEqual(v.goals.map((g) => [g.id, g.tone]), [["p1-gauge3", "stuck"], ["p1-store2", "you"]]);
  const tone = (bar, counts) => W.goalTone({ bar, counts: Object.assign({ held_on_you: 0, held_on_others: 0, stuck: 0 }, counts) });
  assert.equal(tone({ held: 1, stuck: 1 }, { held_on_you: 1, stuck: 1 }), "you");
  assert.equal(tone({ picked: 1, held: 1 }, { held_on_others: 1 }), "moving");
  assert.equal(tone({ held: 2 }, { held_on_others: 2 }), "other");
  assert.equal(tone({ done: 2 }, {}), "moving");
  assert.equal(tone({}, {}), "other");
});

test("a task's orders in order, a linked one joined to the one before, a free one marked", () => {
  const v = W.goalView(doc());
  assert.deepEqual(task(v, "p1-t1501-builders").orders.map((o) => [o.text, o.joined, o.free]),
    [["p1-t1501-wo3-store-the-piece-tests · builders · done", false, false], ["p1-t1501-wo4-store-the-piece · builders · picked", true, false]]);
  assert.deepEqual(task(v, "p1-t1503-builders").orders.map((o) => o.free), [true, true]);
});

test("a task with no orders says so, and when the planner will write them", () => {
  const v = W.goalView(doc());
  assert.equal(task(v, "p1-t1304-builders").noOrders, "No work orders yet: the planner writes them now (on the planner's list)");
  assert.equal(task(v, "p1-t1303-builders").noOrders, "No work orders yet: gap3 holds it");
  assert.equal(task(v, "p1-t1501-builders").noOrders, null);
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
    ["p1-t1503-wo6-store-the-piece", "#/board/p1-t1503-builders", "you", "run request run4", "1d 6h", 'factory run run4, or factory deny run4 "<reason>"'],
    ["p1-t1502-wo5-store-the-piece", "#/board/p1-t1502-builders", "you", "your answer to q1: Which clock does the store read: the tick clock or the wall clock?",
      "5h", 'factory board answer q1 "<answer>"'],
    ["p1-t1302-wo12-store-the-piece", "#/board/p1-t1302-builders", "stuck", "stuck: the stale clock cannot be faked in a test", "4h", "factory board free p1-t1302-wo12-store-the-piece"]]);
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
    ["gap1", "#/board/:unplanned", "you", "gap: p1-t1501-builders and p1-t1504-builders both name the reading's key", "2d",
      'factory board gap answer gap1 "<your answer>"'],
    ["gap7", "#/board/:unplanned", "you", "gap: forward within a second, or within a tick?", "20h",
      'factory board gap answer gap7 "<your answer>"']]);
  const d = doc();
  d.orders.forEach((o) => { o.hold = null; o.status = o.status === "stuck" ? "picked" : o.status; });
  const none = W.ownerView(d);
  assert.equal(none.title, "Needs you · 2");
  assert.equal(none.empty, null);
  assert.deepEqual(none.items.map((i) => i.order), ["gap1", "gap7"]);
  d.unplanned.with_you = [];
  assert.deepEqual([W.ownerView(d).items, W.ownerView(d).empty], [[], "Nothing on the board waits on you."]);
});

test("By agent: each agent's jobs in the kit's rank, its model and state above, the week below", () => {
  const v = W.agentView(doc());
  const b = v.agents.find((a) => a.name === "builders");
  assert.equal(b.head, "Sonnet · working");
  assert.deepEqual(b.jobs.map((j) => j.order), doc().agents.find((a) => a.name === "builders").jobs.map((j) => j.order));
  assert.equal(b.jobs.find((j) => j.order === "p1-t1502-wo5-store-the-piece").waits, "held on you · 5h");
  assert.equal(b.jobs.find((j) => j.order === "p1-t1305-wo13-store-the-piece").waits, "held on nothing it can name · 1h");
  const p = v.agents.find((a) => a.name === "planner");      // the review of #47 (data 5): its jobs, not orders
  assert.deepEqual([p.empty, p.jobs.map((j) => [j.order, j.waits])], [null, [["p1-t1304-builders", "write its orders"]]]);
  assert.equal(v.week, "Last 7 days: 1 run request · 1 question answered · 1 verdict confirmed · 2 denied");
});

test("By agent, the second review of #47: the planner's phase job, and a task not named twice", () => {
  // data 3: its phase jobs were left out and the list said "No jobs."; screens 5: "p1-t1304-builders orders · p1-t1304-builders · ..."
  const d = doc();
  const planner = d.agents.find((a) => a.name === "planner");
  planner.jobs = [{ order: "phase 4", job_id: "phase@4", status: "phase", task: "p1-panel9", job: true, hold: null },
    { order: "p1-t1304-builders", job_id: "orders@p1-t1304-builders", status: "orders", task: "p1-t1304-builders", job: true, hold: null },
    { order: "q3", job_id: "question@q3", status: "question", task: "p1-t1503-wo7-store-the-piece", job: true, hold: null }];      // v21.11 (K3)
  const p = W.agentView(d).agents.find((a) => a.name === "planner");
  assert.deepEqual(p.jobs.map((j) => [j.order, j.task, j.waits]), [
    ["phase 4", "p1-panel9", "plan its goals: write their tasks"], ["p1-t1304-builders", "", "write its orders"],
    ["q3", "p1-t1503-wo7-store-the-piece", "a question put to it: answer it"]]);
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
    ["gap1", "task", "The Store", "contradiction", "p1-t1504-builders", "2d",
      "two tasks cannot both own the key, and the format has no way back"]);   // #47 (17): readable
  assert.deepEqual(v.tables[2].tasks.map((t) => t.task), ["p1-t1303-builders", "p1-t1304-builders", "p1-t1601-builders", "p1-t1901-builders"]);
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
    ["gap1", "two tasks cannot both own the key, and the format has no way back"], ["gap7", "not recorded"]]);
});


// the second review of #47, the owner's ruling: kit-made orders count on Health only; each screen says what it counts
test("each screen says what it counts", () => {
  assert.equal(W.goalView(doc()).counts,
    "Counts the phase's work orders only; the kit's own orders (merge, mail, answer, gap) are counted on Health.");
  assert.equal(W.ownerView(doc()).counts, "Counts every order held on you or stuck, the kit's own too, and each gap with you.");
  assert.equal(W.healthView(doc()).top.counts, "Counts every order, the kit's own (merge, mail, answer, gap) too.");
});

// v2.0.0 (part 5, K3): the questions the owner answers on the board
test("a gap with no card to answer it on is not said to be answered here", () => {
  const off = W.ownerView(doc(), { enabled: false, items: [{ kind: "gap", id: "gap7" }, { kind: "vault", id: "Which clock" }] });
  assert.equal(off.items.find((i) => i.order === "gap7").action, 'factory board gap answer gap7 "<your answer>"');
  assert.match(W.answersView({ enabled: false, items: [{ kind: "vault", id: "Which clock" }] }).items[0].hand, /^No command answers a note.*monitor\.handled/);
  const said = (asked) => W.ownerView(doc(), asked).items.find((i) => i.order === "gap1").action;
  const command = 'factory board gap answer gap1 "<your answer>"';
  const raised = doc().unplanned.with_you.find((r) => r.gap === "gap1").since;
  assert.equal(said({ enabled: true, now: raised - 5, items: [] }), command, "raised after that read");
  assert.match(said({ enabled: true, now: raised + 5, items: [] }), /^with the vault/);
  assert.equal(said({ enabled: true }), command, "the last read failed");
  assert.equal(said(null), command, "no list was ever read: no card on the page answers it");
  const gaps = W.ownerView(doc(), { enabled: true, items: [{ kind: "gap", id: "gap7" }] }).items.filter((i) => i.kind === "gap");
  assert.deepEqual(gaps.map((g) => [g.order, g.action]), [["gap1", "with the vault: your answer or change order waits for it"], ["gap7", "answer it here"]]);
});

test("a question he answered is needed no more, though the record's document was built before", () => {
  const w = doc(), hold = w.orders.find((o) => o.hold && o.hold.kind === "you").hold;
  const asks = (asked) => W.ownerView(w, asked).items.some((i) => i.kind === "you");
  const read = (now, ...ids) => ({ enabled: true, now, items: ids.map((id) => ({ kind: "question", id })) });
  assert.equal(asks(read(hold.since + 5)), false);
  assert.equal(asks(read(hold.since + 5, hold.question)), true);
  assert.equal(asks(read(hold.since - 5)), true, "asked after that read");
  assert.equal(asks(null), true);
  hold.letter = "owner/2026-12-29-vault-q.md";
  assert.equal(asks(read(hold.since + 5)), true, "sent as a letter: answered in Mail");
});

test("an answer's request and what each status says: his words are dropped only once one stands", () => {
  const it = W.answersView({ now: 10, enabled: true, items: [{ kind: "vault", id: "Which clock rings", text: "?", holds: ["p1-clock1"] }] }).items[0];
  assert.deepEqual([it.key, it.head, it.holds, it.choices, it.age], ["vault:Which clock rings", "Open question in the vault", "Holds up p1-clock1", [], ""]);
  assert.deepEqual(W.answerRequest(it, "Yes."), { url: "/api/answers", method: "POST",
    body: '{"kind":"vault","id":"Which clock rings","answer":"Yes.","since":null}' }, "a note has no time it was raised");
  assert.equal(JSON.parse(W.answerRequest({ kind: "gap", id: "gap7", since: 12.5 }, "x").body).since, 12.5);
  assert.deepEqual(W.answerResult(200, { answered: "Yes.", file: "keeper/x.md" }), { settled: true, bad: false, text: "Answered: Yes. · sent to the vault" });
  for (const [st, j, re] of [[401, null, /signed out/], [409, { error: "settled already" }, /Not written: settled already/], [500, null, /No answer came back/]]) {
    const r = W.answerResult(st, j);
    assert.equal(r.settled, false);
    assert.match(r.text, re);
  }
  assert.deepEqual(W.answersView(null).items, []);
  // K4: a document from someone else: let in or not, in no words of his
  const d = W.answersView({ now: 10, enabled: true, items: [{ kind: "delivery", id: "d1", text: "?", holds: [], choices: ["Yes", "No"] }] }).items[0];
  assert.deepEqual([d.head, d.holds, d.picks], ["Document for the vault", "The vault does not have it", true]);
  assert.equal(it.picks, false);
  assert.equal(W.answersView({ enabled: false, items: [{ kind: "delivery", id: "d1", mark: "ab12" }] }).items[0].hand, "factory desk accept d1 ab12 (or decline)");
});

test("a send's note after each read: its words are in it once the card holds them no more, and it is told once", () => {
  const sent = (st, j) => Object.assign(W.answerResult(st, j), { since: 5, words: "Yes.", fresh: true });
  const refused = sent(409, { error: "q1 is settled already" }), lost = sent(0, null), out = sent(401, null), done = sent(200, { answered: "Yes." });
  const reads = (n, ...since) => since.reduce((m, s) => m && W.answerNote(m, s), n);
  for (const n of [refused, lost, out, done]) assert.equal(reads(n, 5).fresh, false);
  assert.match(reads(lost, 5).text, /^Not written: no answer came back\. Your words are kept/);
  assert.equal(reads(refused, 5).text, refused.text);
  for (const later of [[undefined], [5, undefined], [5, 5, undefined, undefined]]) {
    assert.equal(reads(refused, ...later).text, "Not written: q1 is settled already. You wrote: Yes.");
    assert.match(reads(lost, ...later).text, /^No longer waiting as you read it: .* You wrote: Yes\.$/);
    assert.equal(reads(out, ...later).text, "Not written: you were signed out. You wrote: Yes.");
    assert.equal(reads(done, ...later).text, "Answered: Yes.");
  }
  for (const n of [refused, lost, out]) {
    assert.match(reads(n, 9).text, /You wrote: Yes\.$/);
    assert.equal(reads(n, 9, 9).text, reads(n, 9).text, "it stays on the card of the second raising");
    assert.equal(reads(n, 9, 12), null);
    assert.equal(reads(n, undefined, 9), null, "not on the card of one that came back");
  }
  assert.equal(reads(done, 9), null);
});
