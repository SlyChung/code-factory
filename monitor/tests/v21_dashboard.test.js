// v21 (K8): a screen whose data is late says how old it is; the Roadmap draws every install on its day with what it
// carried, a day's installs in release order.
"use strict";
const test = require("node:test");
const assert = require("node:assert");
const L = require("../static/logic.js");
const W = require("../static/work-logic.js");
const S = require("./_samples.js");

test("a kept document says when it was read and how long ago", () => {
  const at = Date.parse("2026-12-19T14:02:00Z");
  const doc = { kept: { as_of: "2026-12-19T14:02:00+00:00", age_seconds: 180, reading_since: "2026-12-19T14:05:00+00:00" } };
  const got = L.keptNote(doc, at + 180000);
  assert.match(got, /^Shown as read at \d\d:\d\d, 3 minutes ago; the collector is reading it again\.$/);
  assert.match(L.keptNote({ kept: { as_of: "2026-12-19T14:02:00+00:00" } }, at + 40000), /, 40 seconds ago\.$/);
  assert.strictEqual(L.keptNote({}, at), "", "a young document says nothing");
});

test("the Roadmap draws every install on its day, with what it carried, a day's in release order", () => {
  const w = Object.assign(S.load("fleet-monitor-work", "sample-work.json"), {
    upgrades: [{ version: "v20", day: "2026-12-10", carried: [] },
      { version: "v20.2", day: "2026-12-14", carried: ["v20.1"] },
      { version: "v20.3", day: "2026-12-14", carried: [] },
      { version: "v20.4", day: "2026-12-15", carried: [] }] });
  const ups = W.phaseSpine(w).filter((i) => i.type === "upgrade");
  assert.deepStrictEqual(ups.map((i) => i.text), ["kit v20", "kit v20.2 (carried v20.1)", "kit v20.3", "kit v20.4"]);
  assert.deepStrictEqual(ups.map((i) => i.kicker.replace("FACTORY UPGRADE · ", "")),
    ["2026-12-10", "2026-12-14", "2026-12-14", "2026-12-15"]);
  assert.ok(!ups.some((i) => /undefined|not recorded/.test(i.text + i.kicker)));
});
