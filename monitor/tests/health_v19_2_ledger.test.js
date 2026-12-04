// v19.2 addendum (A6): the readings the ledger did not add are on Health, beside the meter's other "cannot count" lines:
// a counter that went back within one session, and a minute past monitor.ledger_minute_bound. Amber: the spend shown
// is right, a reading was refused. Nothing else reads them and nobody is woken by them.
const test = require("node:test");
const assert = require("node:assert/strict");
const H = require("../static/health-logic.js");
const S = require("./_samples.js");
H.configure(S.factory());

test("each agent's anomalies of a day, by kind, amber, under the meter", () => {
  const doc = { now: "2026-11-22T10:00:00-05:00", days: [],
    ledger_anomalies: [{ day: "2026-11-22", agent: "vault", kind: "dip", n: 2, tokens: 0 },
      { day: "2026-11-22", agent: "pipeworks", kind: "bound", n: 1, tokens: 18500000000 }] };
  const got = H.prepare(doc).signals.filter((s) => s.kind === "meter");
  assert.deepEqual(got.map((s) => s.tone), ["amber", "amber"]);
  assert.match(got[0].text, /vault: 2 readings not added to the ledger: a counter went back within one session/);
  assert.match(got[1].text, /pipeworks: 1 reading not added to the ledger: 18\.5 G tokens in a minute, past the bound/);
  assert.ok(got.every((s) => s.text.indexOf("2026-11-22") >= 0));
});

test("none, no line", () => {
  assert.equal(H.prepare({ now: "2026-11-22T10:00:00-05:00", days: [], ledger_anomalies: [] }).signals
    .filter((s) => s.kind === "meter").length, 0);
});
