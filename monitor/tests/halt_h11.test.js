// V20 halt review, H-11: a refused Poke says why beside the button, not only in its tooltip. PresenceLogic.pokeNote
// gives the words to show: the refusal (a 409's error, or the kit's own "not poked: ..." line, the halt's included);
// nothing for a poke done.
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

test("H-11: a poke done shows nothing beside the button", () => {
  assert.equal(P.pokeNote(P.pokeResult(200, { poke: "poked toyworks-builders" })), null);
  assert.equal(P.pokeNote(null), null);
});
