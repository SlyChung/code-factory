// v16.6 (K2): the line under each lane's name (static/logic.js laneLine), from the collector's `on`
// (collector/lane_line.py). Most specific first: the task, its work order and stage; else the oldest letter waiting;
// else the newest run request waiting; else idle since. Then the activity now, with how long it has run.
const test = require("node:test");
const assert = require("node:assert/strict");
const { laneLine } = require("../static/logic.js");

const NOW = Date.UTC(2026, 10, 9, 21, 46);
const base = () => ({ task: null, wo: null, stage: null, activity: null, activity_since: null, activity_last: null,
  letter: null, run: null, idle_since: null });
const SLUG = "wo7-tests-ready";   // built, never written out: the kit's deny list refuses a work order
const words = (l) => l.parts.map((p) => p.text).join("");

test("a task with its work order and stage, the task linked to its Board row, then the activity and how long", () => {
  const on = Object.assign(base(), { task: "p1-t4-builders", wo: "wo12", stage: "tests", activity: "writing tests",
    activity_since: "2026-11-09T21:37:00+00:00", activity_last: "2026-11-09T21:42:00+00:00" });
  const l = laneLine(on, NOW, 0);
  assert.equal(words(l), "p1-t4-builders · wo12 · tests · writing tests for 6 min");
  assert.equal(l.parts[0].href, "#/board/p1-t4-builders");
  assert.equal(l.text, "p1-t4-builders · wo12 · tests · writing tests for 6 min", "the same words for a screen reader");
});

test("a task with no order or stage yet reads as the task alone", () => {
  assert.equal(words(laneLine(Object.assign(base(), { task: "p1-t7-builders" }), NOW, 0)), "p1-t7-builders");
});

test("no task: the oldest letter waiting, by its slug and sender", () => {
  const l = laneLine(Object.assign(base(), { letter: { slug: SLUG, sender: "orchestrator" } }), NOW, 0);
  assert.equal(words(l), "answering " + SLUG + " from orchestrator");
  assert.equal(l.parts.find((p) => p.text === SLUG).cls, "mono");
});

test("no task and no letter: its newest run request waiting, by number once it has one", () => {
  assert.equal(words(laneLine(Object.assign(base(), { run: { number: 57, name: "p1-t4-run57" } }), NOW, 0)), "waiting on p1-t4-run57");
  assert.equal(words(laneLine(Object.assign(base(), { run: { number: null, name: null } }), NOW, 0)), "waiting on a run request");
});

test("none of these: idle since, in the factory's time; a day ago or more names the day", () => {
  assert.equal(words(laneLine(Object.assign(base(), { idle_since: "2026-11-09T21:40:00+00:00" }), NOW, 0)), "idle since 21:40");
  assert.equal(words(laneLine(Object.assign(base(), { idle_since: "2026-11-09T21:40:00+00:00" }), NOW, -300)), "idle since 16:40");
  assert.equal(words(laneLine(Object.assign(base(), { idle_since: "2026-11-07T08:05:00+00:00" }), NOW, 0)), "idle since Sat 07 Nov 08:05");
});

test("an hour or more of one activity reads in hours", () => {
  const on = Object.assign(base(), { task: "p1-t4-builders", activity: "reading spec", activity_since: "2026-11-09T20:00:00+00:00",
    activity_last: "2026-11-09T21:14:00+00:00" });
  assert.equal(words(laneLine(on, NOW, 0)), "p1-t4-builders · reading spec for 1h 15m");
});

test("no line from the collector: nothing (an older collector, or the board off)", () => {
  assert.equal(laneLine(undefined, NOW, 0), null);
  assert.equal(laneLine(null, NOW, 0), null);
});

test("v16.7 (K3): a lane restarted fresh in the last hour says so, after the rest of its line", () => {
  const on = Object.assign(base(), { task: "p1-t4-builders", fresh: { at: "2026-11-09T21:40:00+00:00", from: 184000 } });
  assert.equal(words(laneLine(on, NOW, 0)), "p1-t4-builders · fresh 21:40, from 184k");
  const idle = Object.assign(base(), { idle_since: "2026-11-09T21:41:00+00:00", fresh: { at: "2026-11-09T21:40:00+00:00", from: 90000 } });
  assert.equal(words(laneLine(idle, NOW, 0)), "idle since 21:41 · fresh 21:40, from 90k");
});
