// V20 halt review, H-11: a refused Poke says why beside the button, not only in its tooltip. PresenceLogic.pokeNote
// gives the words to show: the refusal (a 409's error, or the kit's own "not poked: ..." line, the halt's included);
// v20.4 (K3): a poke done says what happened too.
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const P = require("../static/presence-logic.js");

const HALTED = "not poked: the factory is halted since 2026-10-09 08:30 -04:00 (the update is built); nothing is typed until the owner runs factory resume";

test("H-11: the refusal's words, to show beside the button", () => {
  assert.equal(P.pokeNote(P.pokeResult(200, { poke: HALTED })), HALTED);
  assert.equal(P.pokeNote(P.pokeResult(409, { error: "builders was poked 12 s ago: once a minute" })), "builders was poked 12 s ago: once a minute");
  assert.equal(P.pokeNote(P.pokeResult(500, null)), "not poked (500)");
  assert.equal(P.pokeNote({ error: "not poked" }), "not poked");
});

test("H-11, v20.4 (K3): a poke done says what happened beside the button", () => {
  // v20.4 (K3): a poke done says what happened, sent or not and why
  assert.equal(P.pokeNote(P.pokeResult(200, { poke: "builders: sent: it went in" })), "builders: sent: it went in");
  assert.equal(P.pokeNote(null), null);
});

// Package 19 (M-8): a refused Poke's note clears when the page next reads the halt as lifted: the page's last reading
// halted, this one not (a halt event or a snapshot without it). A reading still halted, or never halted, clears nothing.
test("M-8: the halt read as lifted, from the page's last reading to this one", () => {
  const on = { halted: true, since: "2026-10-09T08:30:00-04:00" }, off = { halted: false, spans: [] };
  assert.equal(P.haltLifted(on, off), true);
  assert.equal(P.haltLifted(on, null), true, "a snapshot with no halt block");
  assert.equal(P.haltLifted({ halted: true, unknown: true }, off), true, "a record that could not be read, then none");
  assert.equal(P.haltLifted(on, on), false, "still halted");
  assert.equal(P.haltLifted(on, { halted: true, unknown: true }), false, "halted, its record unreadable now");
  assert.equal(P.haltLifted(off, on), false, "a halt begins");
  assert.equal(P.haltLifted(off, off), false);
  assert.equal(P.haltLifted(null, off), false, "never halted: nothing lifted");
  assert.equal(P.haltLifted(undefined, null), false);
});
