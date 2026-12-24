// v22.2 (K5): Efficiency shows the inspections by day, light beside strict: how many were denied, the wait to start and
// the ruling's time (the middle one's), its tokens, and the faults found later in work that was confirmed.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const E = require('../static/efficiency-logic.js');

const side = (o) => Object.assign({ n: 0, denied: 0, first: 0, first_denied: 0, waited: null, took: null, tokens: null,
  filed: 0, later: 0 }, o);
const day = { all: side({ n: 5, denied: 2, first: 4, first_denied: 1, waited: 2.4, filed: 1, later: 1 }),
  light: side({ n: 4, denied: 1, took: 4.6, tokens: 21000, later: 1 }), strict: side({ n: 1, denied: 1, took: 20 }) };
const doc = { inspections: { days: [Object.assign({ day: '2026-12-24' }, day)], total: day,
  questions: [['exercises', 2], ['can pass', 1]] } };

test('a day: each side has its own columns, and what was not measured is a dash', () => {
  const t = E.inspections(doc);
  assert.equal(t.head.length, t.rows[0].length);
  assert.deepEqual(t.rows[1], ['12-24', '2 of 5 (40%)', '1 of 4 (25%)', '2 min', '1 of 4 (25%)', '5 min', '21k',
    '1 of 1 (100%)', '20 min', '—', '1', '1 (light 1, strict 0)']);
  assert.equal(t.rows[0][0], 'All shown');
  assert.equal(t.questions, 'What the denials named: exercises 2 · can pass 1');
});

test('no ruling, no rows', () => {
  assert.deepEqual(E.inspections({}).rows, []);
  assert.equal(E.inspections({}).questions, null);
});
