// v17.6 (K4): the goal card's "waiting on you: N", each owner step on hover, and the requirements waiting on the
// owner's run, counted apart (never as passing).
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const B = require("../static/board-logic.js");

test("waiting on you: N, each step on hover", () => {
  const t = B.ownerText({ owner_steps: [{ id: "ledger-copy", what: "a copy of last year's ledger in the store" },
                                        { id: "bank-account", what: "an account at the bank" }], waiting: [] });
  assert.equal(t.text, "waiting on you: 2");
  assert.equal(t.title, "a copy of last year's ledger in the store (ledger-copy)\nan account at the bank (bank-account)");
});

test("the requirements waiting on the owner's run, counted apart", () => {
  const t = B.ownerText({ owner_steps: [], waiting: ["clock-t4-r2"] });
  assert.equal(t.text, "1 requirement waiting on your run");
  assert.equal(t.title, "waiting on your run: clock-t4-r2");
  const both = B.ownerText({ owner_steps: [{ id: "a", what: "x" }], waiting: ["r1", "r2"] });
  assert.equal(both.text, "waiting on you: 1 · 2 requirements waiting on your run");
  assert.equal(both.title, "x (a)\nwaiting on your run: r1, r2");
});

test("nothing when nothing waits, or on an older collector", () => {
  assert.equal(B.ownerText({ owner_steps: [], waiting: [] }), null);
  assert.equal(B.ownerText({}), null);
});

test("the Roadmap draws it on the card", () => {
  const src = require("fs").readFileSync(require("path").join(__dirname, "..", "static", "roadmap.js"), "utf8");
  assert.match(src, /B\.ownerText\(g\)/);
});
