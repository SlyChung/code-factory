// v17.4 (K4): Health's "Rules edits": the millwright's last ten commits in the crews' repositories, repository, short
// SHA, date and subject, newest first; none when the list is empty.
const test = require("node:test");
const assert = require("node:assert/strict");
const H = require("../static/health-logic.js");

function prep(edits) {
  return H.prepare({ now: "2026-10-12T12:00:00Z", agents: [], rules_edits: edits });
}

test("a line per edit: repository, short SHA, date, subject", () => {
  const P = prep([{ repo: "clock", sha: "1a2b3c4", date: "2026-10-11", subject: "rules: drop an obsolete ID" },
    { repo: "store", sha: "5d6e7f8", date: "2026-10-10", subject: "rules: re-point a citation" }]);
  assert.deepEqual(P.rulesEdits, ["clock 1a2b3c4 2026-10-11 rules: drop an obsolete ID",
    "store 5d6e7f8 2026-10-10 rules: re-point a citation"]);
});

test("none: no list", () => {
  assert.deepEqual(prep([]).rulesEdits, []);
  assert.deepEqual(prep(undefined).rulesEdits, []);
});
