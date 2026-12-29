// v18.5 (K2): the record of defaults against rulings, a row per goal and kind
const test = require("node:test");
const assert = require("node:assert/strict");
const D = require("../static/design-logic.js");

test("a row per goal and kind, the median in hours", () => {
  const rows = D.defaultsRows({ defaults: { "p1-clock2": { silent: { made: 3, confirmed: 2, overturned: 1, median_hours: 6 },
    interface: { made: 1, confirmed: 0, overturned: 0, median_hours: null } } } });
  assert.deepEqual(rows, [
    { goal: "p1-clock2", kind: "interface", made: 1, confirmed: 0, overturned: 0, median: "-" },
    { goal: "p1-clock2", kind: "silent", made: 3, confirmed: 2, overturned: 1, median: "6 h" }]);
  assert.deepEqual(D.defaultsRows({}), []);
});
