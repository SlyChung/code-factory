// V20 halt review, H-12: anything waiting on the owner shows its wall-clock age, halt or not (the owner was not
// halted). On the mail graph a link into the owner's mailbox goes red on the letter's own age; a link between agents
// still leaves halted time out (H5).
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const G = require("../static/mailgraph-logic.js");

const AT = (h) => new Date(Date.parse("2026-10-12T16:00:00Z") - h * 3600000).toISOString();
const NOW = Date.parse("2026-10-12T16:00:00Z");

function snap(to) {
  return { factory: { owner: { mailbox: "owner" }, roster: [{ name: "builders" }, { name: "gauges" }], mail_old_hours: 24 },
    mail_edges: [{ from: "builders", to: to, count: 1, unread: 1, read: 0, owed: 1, oldest: AT(30), oldest_unread: AT(30),
      letters: [{ t: AT(30), unread: true, owed: true }] }],
    halt: { halted: true, spans: [{ from: AT(30), to: null }] } };
}

test("H-12: a letter 30 h in the owner's mailbox is red through a 30 h halt", () => {
  const l = G.graph(snap("owner"), NOW).links[0];
  assert.equal(l.red, true);
  assert.equal(Math.round(l.ageSec / 3600), 30);
});

test("H-12: between agents the halt is still left out", () => {
  assert.equal(G.graph(snap("gauges"), NOW).links[0].red, false);
});
