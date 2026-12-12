// V20 halt review, H-8: who is still working past the halt's grace, as the watcher named them (the halt block's
// `working`: {agents, at}, from its "halt working" entries); nothing while no one is.
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const HL = require("../static/halt-logic.js");

const HALTED = { halted: true, since: "2026-12-10T07:00:00-05:00", why: null, now: false, unknown: false, spans: [], days: {},
  interrupted: null, working: { agents: ["builders", "gauges"], at: "2026-12-10T07:10:00-05:00" } };

test("H-8: the sessions still working past the grace, named once, with the watcher's time", () => {
  assert.deepEqual(HL.workingLines(HALTED), [
    "Still working past the halt's grace, named by the watcher at 07:10: builders, gauges. Each turn runs to its end; nothing interrupts it."]);
});

test("H-8: no one working, not halted, or no entry: nothing", () => {
  assert.deepEqual(HL.workingLines(Object.assign({}, HALTED, { working: null })), []);
  assert.deepEqual(HL.workingLines(Object.assign({}, HALTED, { working: { agents: [], at: null } })), []);
  assert.deepEqual(HL.workingLines(Object.assign({}, HALTED, { halted: false })), []);
  assert.deepEqual(HL.workingLines(null), []);
});
