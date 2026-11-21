// v17.8 (K2, item 7): three cancelled fresh restarts for one agent in a day: one line on Health.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const H = require('../static/health-logic.js');

test('three cancelled restarts in a day is one amber line', () => {
  const lines = H.watchLines({ fresh_cancelled: [{ agent: 'keeper', count: 3 }] });
  assert.deepEqual(lines, [{ tone: 'amber', text: 'keeper: 3 fresh restarts cancelled today (no handoff note, or mail arrived)' }]);
  assert.deepEqual(H.watchLines({ fresh_cancelled: [] }), []);
  assert.deepEqual(H.watchLines({}), [], 'an older collector');
});
