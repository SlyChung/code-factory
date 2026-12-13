// V20 (H5): the halt on the dashboard, its pure logic (static/halt-logic.js). The halt block is what the collector
// serves (collector/halt_source.py block(): {halted, since, why, now, unknown, spans, days, interrupted}, times in the
// factory's zone). Ruling 9: Health gives ONE reason nothing moves, halted, then the gate shut, then the pace hold; the
// other two are still shown below it, smaller.
const test = require("node:test");
const assert = require("node:assert/strict");
const HL = require("../static/halt-logic.js");

const HALTED = {
  halted: true, since: "2026-12-10T07:00:00-05:00", why: "the update is built", now: false, unknown: false,
  spans: [{ from: "2026-12-09T05:00:00-05:00", to: "2026-12-09T06:30:00-05:00", why: null, now: false },
    { from: "2026-12-10T07:00:00-05:00", to: null, why: "the update is built", now: false }],
  days: { "2026-12-09": 90, "2026-12-10": 180 }, interrupted: null };
const NEVER = { halted: false, since: null, why: null, now: false, unknown: false, spans: [], days: {}, interrupted: null };
const NOW = Date.parse("2026-12-10T10:00:00-05:00");
const GATE_SHUT = { shut: true, state: "gated", used: 91.2, threshold: 87, limit: "seven_day" };
const PACE_HOLD = { holding: true, words: "holding to the pace: 60 points of the week used, the line at 21, the ceiling 87; picking resumes at 18:00" };

test("the halt line: halted by the owner since its time in the factory's zone, with the reason when one was given", () => {
  assert.equal(HL.line(HALTED), "Halted by the owner since Thu 10 Dec 07:00: the update is built");
  assert.equal(HL.line(Object.assign({}, HALTED, { why: null })), "Halted by the owner since Thu 10 Dec 07:00");
  assert.equal(HL.line(Object.assign({}, HALTED, { now: true, why: null })), "Halted by the owner since Thu 10 Dec 07:00, at once (--now)");
  assert.equal(HL.line(NEVER), null);
  assert.equal(HL.line(null), null);
  assert.equal(HL.line(undefined), null);
});

test("fail closed: a record that cannot be read is a halt whose start is unknown, shown that way", () => {
  const h = { halted: true, since: null, why: null, now: false, unknown: true, spans: [], days: {}, interrupted: null };
  assert.equal(HL.line(h), "Halted by the owner, since a time its record does not say: the halt record cannot be read");
});

test("ruling 9: one reason nothing moves, halted first; the gate and the pace still shown below it", () => {
  const r = HL.reason(HALTED, GATE_SHUT, PACE_HOLD);
  assert.deepEqual([r.main.kind, r.main.text], ["halt", "Halted by the owner since Thu 10 Dec 07:00: the update is built"]);
  assert.deepEqual(r.also.map((x) => x.kind), ["gate", "pace"]);
  assert.equal(r.also[0].text, "The usage gate is shut: the seven_day limit at 91.2% used, the threshold 87%");
  assert.equal(r.also[1].text, "Pace: " + PACE_HOLD.words);
  assert.match(r.note, /a resume under them moves nothing/);
});

test("ruling 9: without a halt the gate shut is the reason, then the pace hold", () => {
  let r = HL.reason(NEVER, GATE_SHUT, PACE_HOLD);
  assert.deepEqual([r.main.kind].concat(r.also.map((x) => x.kind)), ["gate", "pace"]);
  r = HL.reason(NEVER, { shut: false, state: "ok" }, PACE_HOLD);
  assert.deepEqual([r.main.kind, r.also.length], ["pace", 0]);
  assert.equal(r.note, null);
  r = HL.reason(HALTED, { shut: false, state: "ok" }, { holding: false, words: "running under the pace: 5 points" });
  assert.deepEqual([r.main.kind, r.also.length, r.note], ["halt", 0, null]);
  assert.equal(HL.reason(NEVER, { shut: false }, { holding: false, words: "running under" }), null);
  assert.equal(HL.reason(null, null, null), null);
});

test("a gate whose meter cannot be read is shut, and says so", () => {
  assert.equal(HL.gateText({ shut: true, state: "missing" }), "The usage gate is shut: its meter cannot be read");
  assert.equal(HL.gateText({ shut: true, state: "malformed" }), "The usage gate is shut: its meter cannot be read");
  assert.equal(HL.gateText({ shut: false, state: "ok" }), null);
});

test("ruling 6: each interrupted session, its order and whether its repository has uncommitted changes, names and counts only", () => {
  const h = Object.assign({}, HALTED, { interrupted: { sessions: [
    { agent: "builders", order: "job-7", uncommitted: 3, at: "2026-12-10T07:10:00-05:00" },
    { agent: "keeper", order: null, uncommitted: 0, at: "2026-12-10T07:10:00-05:00" },
    { agent: "gauges", order: "job-2", uncommitted: 1, at: "2026-12-10T07:10:00-05:00" }], skipped: 1 } });
  assert.deepEqual(HL.interruptedLines(h), [
    "Interrupted by the halt at 07:10: builders on job-7, 3 uncommitted changes in its repository",
    "Interrupted by the halt at 07:10: keeper, no order picked, nothing uncommitted",
    "Interrupted by the halt at 07:10: gauges on job-2, 1 uncommitted change in its repository",
    "1 more interrupted session could not be read"]);
  assert.deepEqual(HL.interruptedLines(Object.assign({}, HALTED, { interrupted: { sessions: [], skipped: 0, unreadable: true } })),
    ["The record of interrupted sessions cannot be read"]);
  assert.deepEqual(HL.interruptedLines(HALTED), []);
});

test("the spans in epoch ms, the open one to now; the overlap with a window and the time waited outside them", () => {
  const s = HL.spans(HALTED, NOW);
  assert.deepEqual(s.map((x) => [x.from, x.to, x.open]), [
    [Date.parse("2026-12-09T10:00:00Z"), Date.parse("2026-12-09T11:30:00Z"), false],
    [Date.parse("2026-12-10T12:00:00Z"), NOW, true]]);
  assert.equal(HL.overlap(HALTED, Date.parse("2026-12-09T11:00:00Z"), NOW, NOW), 30 * 60000 + 3 * 3600000);
  assert.equal(HL.waited(HALTED, Date.parse("2026-12-09T11:00:00Z"), NOW, NOW),
    NOW - Date.parse("2026-12-09T11:00:00Z") - (30 * 60000 + 3 * 3600000));
  assert.equal(HL.waited(NEVER, 0, 1000, 1000), 1000);
  assert.equal(HL.waited(null, 0, 1000, 1000), 1000);
});

test("held: an alarm is held while halted, or when it started inside a halted span", () => {
  assert.equal(HL.held(HALTED, Date.parse("2026-12-01T00:00:00Z"), NOW), true, "halted now");
  const after = Object.assign({}, HALTED, { halted: false, since: null, spans: [HALTED.spans[0]] });
  assert.equal(HL.held(after, Date.parse("2026-12-09T10:30:00Z"), NOW), true, "started inside a span");
  assert.equal(HL.held(after, Date.parse("2026-12-09T12:30:00Z"), NOW), false);
  assert.equal(HL.held(NEVER, 0, NOW), false);
});

test("a halted day's minutes, worded", () => {
  assert.equal(HL.dayMinutes(HALTED, "2026-12-10"), 180);
  assert.equal(HL.dayMinutes(HALTED, "2026-12-08"), 0);
  assert.equal(HL.minutesText(180), "halted 3 h");
  assert.equal(HL.minutesText(200), "halted 3 h 20 min");
  assert.equal(HL.minutesText(45), "halted 45 min");
  assert.equal(HL.minutesText(0), null);
});
