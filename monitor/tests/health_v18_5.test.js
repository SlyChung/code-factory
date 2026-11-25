// v18.5 (K4): a refused or waiting session on Health: a session waiting at a permission prompt is stopped, so its line
// is red and urgent (shown in full on top); refusals alone are amber.
const test = require("node:test");
const assert = require("node:assert/strict");
const H = require("../static/health-logic.js");

const DOC = { permissions: [
  { agent: "builders", tone: "red", text: "builders: waiting at a permission prompt since 14:05" },
  { agent: "keeper", tone: "amber", text: "keeper: 1 permission refusal today, the last at 10:00" },
] };

test("the permission lines are signals of their own kind, with their tone", () => {
  const mine = H.signals(DOC).filter((s) => s.kind === "permission");
  assert.deepEqual(mine.map((s) => s.tone), ["red", "amber"]);
  assert.match(mine[0].text, /waiting at a permission prompt since 14:05/);
});

test("a session waiting at a prompt is urgent: its line is on top in full", () => {
  const top = H.layoutSignals(DOC).top;
  assert.ok(top.some((s) => /waiting at a permission prompt since 14:05/.test(s.text)), JSON.stringify(top));
});

test("nothing without them", () => {
  assert.deepEqual(H.signals({}).filter((s) => s.kind === "permission"), []);
});
