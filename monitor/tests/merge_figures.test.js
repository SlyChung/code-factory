// v2.0.0 (part 3, K4): Efficiency shows the kit's merges by space
const test = require('node:test');
const assert = require('node:assert/strict');
const E = require('../static/efficiency-logic.js');

test('a row a space, and a dash where nothing was measured', () => {
  const t = E.merges({ merges: { spaces: [
    { space: 'store', merged: 4, conflicts: 1, red: 0, other: 2, stuck: 0, took: 12.4, full: 3.5, share: 0.25 },
    { space: 'parts', merged: 0, conflicts: 0, red: 0, stuck: 0, took: null, full: 0, share: 0 }] } });
  assert.equal(t.head.length, 8);
  assert.deepEqual(t.rows, [['store', '4', '1', '0', '2', '0', '12 min', '3.5 h (25%)'], ['parts', '0', '0', '0', '0', '0', '\u2014', '0 h (0%)']]);
  assert.deepEqual(E.merges({}).rows, []);
});
