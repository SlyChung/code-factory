// v18.4 (K1, A2): standing approvals on Health: a suspended template, one past runs.standing_watch today.
const test = require("node:test");
const assert = require("node:assert/strict");
const H = require("../static/health-logic.js");

test("the standing lines are signals of their own kind", () => {
  const got = H.signals({ standing: ["standing approval look suspended: r1 exited 2"] });
  const mine = got.filter((s) => s.kind === "standing");
  assert.equal(mine.length, 1);
  assert.equal(mine[0].tone, "amber");
  assert.match(mine[0].text, /look suspended/);
});
