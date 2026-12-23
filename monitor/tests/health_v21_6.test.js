// v21.6 (K2): a usage check nobody answered is one red line on Health; the pace says when its reading was taken.
const test = require("node:test");
const assert = require("node:assert/strict");
const H = require("../static/health-logic.js");
const W = require("../static/work-logic.js");
const HL = require("../static/halt-logic.js");

test("an unanswered check is one red signal of its own kind, and none without one", () => {
  const got = H.signals({ usage_check: { since: "2026-12-22T12:00:00+00:00", text: "the usage check got no answer" } })
    .filter((s) => s.kind === "check");
  assert.deepEqual(got, [{ kind: "check", tone: "red", text: "the usage check got no answer" }]);
  assert.deepEqual(H.signals({ usage_check: null }).filter((s) => s.kind === "check"), []);
  assert.equal(H.KIND_LABEL.check, "the usage check");
});

test("the pace's line says when its reading was taken and by what, where the collector says", () => {
  const doc = (pace) => W.healthView({ health: { pace }, orders: [] }).pace;
  assert.equal(doc({ words: "running", holding: false, read: "read 14:02 (3 min ago) by a check" }).text,
    "Pace: running \u00b7 read 14:02 (3 min ago) by a check");
  assert.equal(doc({ words: "running", holding: false }).text, "Pace: running");
  const held = (pace) => HL.reason(null, null, pace).main.text;
  assert.equal(held({ words: "holding", holding: true, read: "read 14:02 (3 min ago) by a check" }),
    "Pace: holding \u00b7 read 14:02 (3 min ago) by a check");
  assert.equal(held({ words: "holding", holding: true }), "Pace: holding");
});
