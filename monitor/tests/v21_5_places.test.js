// v21.5 (K3, K4): Lanes' places line says the places a trade could fill and for how long, and what the next one waits for.
'use strict';
const test = require('node:test');
const assert = require('node:assert');
const W = require('../static/work-logic.js');

const P = { max: 8, places: 4, used: 1, landing: { landing: 20, ceiling: 87 } };
const HEAD = 'Extra places 4 of 8 · 1 in use · the week lands at 20 of 87';

test('the places a trade could fill, and for how long', () => {
  const line = (x) => W.placesLine({ places: Object.assign({}, P, x) });
  assert.equal(line({ fillable: 3, fillable_minutes: 40 }), HEAD + ' · 3 places a trade could fill, 40 minutes');
  assert.equal(line({ fillable: 1, fillable_minutes: 1 }), HEAD + ' · 1 place a trade could fill, 1 minute');
  assert.equal(line({ fillable: 0, fillable_minutes: 0 }), HEAD);
  assert.equal(line({}), HEAD, 'a document from before v21.5');
});

test('what the next place waits for', () => {
  assert.equal(W.placesLine({ places: Object.assign({}, P, { next: '4 more to come, one a pass' }) }),
    HEAD + ' · 4 more to come, one a pass');
});
