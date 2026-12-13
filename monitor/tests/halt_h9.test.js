// V20 halt review, H-9: a record that cannot be read is a halt whose start is the record file's own time, as the kit
// takes it (bin/halt.read); the collector serves that time as `since` with `unknown: true`, and the line says whose
// time it is. With no time at all, the line says the record does not say.
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const HL = require("../static/halt-logic.js");

test("H-9: an unreadable record's start is its file's own time, said so", () => {
  const h = { halted: true, since: "2026-12-10T07:00:00-05:00", why: null, now: false, unknown: true, spans: [], days: {}, interrupted: null };
  assert.equal(HL.line(h), "Halted by the owner since Thu 10 Dec 07:00 (its record file's own time): the halt record cannot be read");
});

test("H-9: with no time at all, the record does not say", () => {
  const h = { halted: true, since: null, why: null, now: false, unknown: true, spans: [], days: {}, interrupted: null };
  assert.equal(HL.line(h), "Halted by the owner, since a time its record does not say: the halt record cannot be read");
});
