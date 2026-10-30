// static/board-logic.js: the Board screen's pure functions (v11), over the board sample as the collector builds it.
const test = require("node:test");
const assert = require("node:assert/strict");
const S = require("./_samples.js");
const B = require("../static/board-logic.js");

const doc = () => S.load("fleet-monitor-board", "sample-board.json");
const task = (d, id) => d.tasks.find((t) => t.id === id);

test("today is the collector's date, never the browser's; ages are whole days", () => {
  const d = doc();
  assert.equal(B.today(d), "2026-10-30");
  assert.equal(B.age("2026-10-27", "2026-10-30"), "3 d");
  assert.equal(B.age("2026-10-30", "2026-10-30"), "today");
  assert.equal(B.age(null, "2026-10-30"), "");
});

test("a target reads as a month, a day or later", () => {
  assert.equal(B.target("2026-11"), "Nov 2026");
  assert.equal(B.target("2026-11-20"), "20 Nov 2026");
  assert.equal(B.target("later"), "later");
  assert.equal(B.target(null), "no target");
});

test("the week's change: purple when up, muted when flat, down or unknown", () => {
  assert.deepEqual(B.week(0.11), { text: "+11% this week", tone: "good" });
  assert.deepEqual(B.week(0), { text: "no change this week", tone: "muted" });
  assert.deepEqual(B.week(-0.05), { text: "−5% this week", tone: "muted" });
  assert.deepEqual(B.week(null), { text: "no figure for this week", tone: "muted" });
});

test("every hold source becomes its box: kicker, text, mono sub-line and link", () => {
  const d = doc(), day = B.today(d);
  const subjects = { "2026-10-27-pipeworks-clock-t10-which-size-unit": "Which unit for the store's size" };
  const sub = (id) => subjects[id] || null;
  const you = B.holdBox(task(d, "clock-t10").holds[0], day, sub);
  assert.deepEqual(you, { tone: "you", kicker: "WAITING ON YOU", text: "Which unit for the store's size", sub: "pipeworks · 3 d",
    href: "#/mail/2026-10-27-pipeworks-clock-t10-which-size-unit" });
  assert.equal(B.holdBox(task(d, "clock-t10").holds[0], day, () => null).text, "A letter waiting for your reply",
    "no subject: a fixed text, never the letter's name");
  const run = B.holdBox(task(d, "clock-t5").holds[0], day, sub);
  assert.deepEqual([run.kicker, run.text, run.sub, run.href], ["WAITING ON YOU", "run the ledger's load test, which needs root", "run request · 2 d", null]);
  const agent = B.holdBox(task(d, "clock-t9").holds[0], day, sub);
  assert.deepEqual([agent.tone, agent.kicker, agent.sub], ["other", "WAITING ON", "parcels · 2 d"]);
  const design = B.holdBox(task(d, "clock-t7").holds[0], day, sub);
  assert.deepEqual([design.text, design.sub], ["A letter waiting on a design session", "design session design_bench · 4 d"]);
  const blocked = B.holdBox(task(d, "clock-t8").holds[0], day, sub);
  assert.deepEqual([blocked.kicker, blocked.href], ["BLOCKED BY A TASK", "#/board/clock-t7"]);
  const loop = B.holdBox({ kind: "loop", agents: ["parcels", "pipeworks"] }, day, sub);
  assert.deepEqual([loop.tone, loop.kicker, loop.href], ["stuck", "LOOP", "#/mail"]);
  const stale = B.holdBox({ kind: "stale", agent: "parcels" }, day, sub);
  assert.deepEqual([stale.tone, stale.kicker], ["stuck", "STALE AGENT"]);
  const sign = B.holdBox({ kind: "you", source: "signoff", mail_id: "2026-10-29-vault-clock-g2-ready" }, day, sub);
  assert.deepEqual([sign.kicker, sign.href], ["READY FOR YOUR SIGN-OFF", "#/mail/2026-10-29-vault-clock-g2-ready"]);
});

test("a row's edge: broken red, first hold's tone, purple while moving, plain otherwise", () => {
  const d = doc();
  assert.equal(B.rowTone(task(d, "clock-t2")), "stuck");
  assert.equal(B.rowTone(task(d, "clock-t3")), "plain");
  assert.equal(B.rowTone(task(d, "clock-t4")), "moving");
  assert.equal(B.rowTone(task(d, "clock-t5")), "you");
  assert.equal(B.rowTone(task(d, "clock-t9")), "other");
  assert.equal(B.rowTone(task(d, "clock-t7")), "other");
});

test("the bar: four segments in order, the held one in the goal's first hold's tone, and its line", () => {
  const g = doc().goal;
  const segs = B.segments(g.progress, g.first_hold);
  assert.deepEqual(segs.map((s) => [s.key, s.n]), [["done", 2], ["in_progress", 3], ["held", 2], ["to_do", 2]]);
  assert.equal(segs[2].cls, "seg-held tone-you");
  assert.ok(Math.abs(segs.reduce((a, s) => a + s.frac, 0) - 1) < 1e-9);
  assert.equal(B.barLine(g.progress), "2 of 9 tasks done · 3 in progress · 2 held · 2 to do");
  assert.equal(B.pct(g.progress.pct), "22%");
  assert.equal(B.barLine({ total: 0 }), "no tasks yet");
});

test("the summary line and its colours", () => {
  const parts = B.summary(doc());
  assert.equal(parts.map((p) => p.text).join(" · "), "phase 2 of 4 · 9 tasks · 2 waiting on you · 0 stuck · 3 waiting on others · 2 moving · 1 broken");
  assert.deepEqual(parts.map((p) => p.tone), ["plain", "plain", "you", "muted", "plain", "moving", "stuck"]);
  const none = B.summary({ phase: { index: null, of: 4 }, summary: { tasks: 0 } });
  assert.equal(none[0].text, "no phase under way");
});

test("a requirement's result reads as words, with its tone", () => {
  const d = doc();
  const reqs = (id) => task(d, id).requirements;
  assert.deepEqual(reqs("clock-t2").map((r) => B.resultLabel(r)), ["failing", "replaced by clock-t3-r1"]);
  assert.deepEqual(reqs("clock-t4").map((r) => B.resultLabel(r)), ["pending", "waiting on your run"]);
  assert.equal(B.resultLabel(reqs("clock-t7")[0]), "no record yet");
  assert.deepEqual(reqs("clock-t4").map((r) => B.resultTone(r)), ["muted", "you"]);
  assert.equal(B.resultTone(reqs("clock-t2")[0]), "stuck");
});

test("the sender of a letter comes from its Mail id", () => {
  assert.equal(B.senderOf("2026-10-27-pipeworks-clock-t10-which-size-unit"), "pipeworks");
  assert.equal(B.senderOf("not-a-letter"), null);
});
