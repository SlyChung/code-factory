// v21.2 (K1, K3): Lanes shows the places lent and the reports queued beside the places, and each idle agent's reason;
// Efficiency draws the hours in each idle class, an hour before v21.2 not measured; Health makes a report waiting past
// the verdict wait a red item; the Board shows each ready order's score.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const W = require('../static/work-logic.js');
const E = require('../static/efficiency-logic.js');
const O1 = 'wo-' + 1, O2 = 'wo-' + 2;     // built: no concrete order number in a fixture

test('Lanes: the places lent and the reports queued, beside the places', () => {
  const p = { max: 3, places: 2, used: 1, inspector: 0, lent: 2, queued: 1, landing: { landing: 54.2, ceiling: 87 } };
  assert.equal(W.placesLine({ places: p }),
    'Extra places 2 of 3 · 1 in use · 2 lent to the inspector · 1 report queued · the week lands at 54.2 of 87');
  assert.equal(W.placesLine({ places: Object.assign({}, p, { queued: 0, lent: 0 }) }),
    'Extra places 2 of 3 · 1 in use · 0 lent to the inspector · the week lands at 54.2 of 87');
});

test("Lanes: an idle trade's reason in words", () => {
  const w = { places: { max: 3, idle: { readers: "idle, held behind another agent's order" } } };
  assert.equal(W.idleReason(w, 'readers'), "Idle, held behind another agent's order");
  assert.equal(W.idleReason(w, 'builders'), null);
  assert.equal(W.idleReason({}, 'readers'), null);
});

test('Efficiency: trade-hours in each idle class, an hour of v21 lines not measured', () => {
  const h = 3600, t0 = Date.parse('2026-12-20T00:00:00Z') / 1000;
  const hours = [{ t: t0, allowed: 3, in_use: 0, classes: null },
    { t: t0 + h, allowed: 3, in_use: 1, classes: { 'can pick': 0, behind: 2, question: 1, 'no work': 0.5 } },
    { t: t0 + 2 * h, allowed: 3, in_use: 1, classes: { 'can pick': 1, behind: 1, question: 0, 'no work': 0 } }];
  const c = E.capacity({ capacity: { hours: hours }, upgrades: [{ version: 'v21.2', day: '2026-12-20' }] });
  assert.equal(c.idle.points.length, 2, 'the unmeasured hour is not drawn');
  assert.equal(c.idle.unmeasured, 1);
  assert.equal(c.idle.top, 2);
  assert.equal(c.idle.text, "Idle trade-hours: could pick an order 1, held behind another agent's order 3, held on a " +
    'question or a run request 1, no work 0.5. 1 hour before v21.2: not measured.');
  const none = E.capacity({ capacity: { hours: [hours[0]] } });
  assert.equal(none.idle.points.length, 0);
  assert.match(none.idle.text, /not measured yet/);
});

test('Health: a report waiting past the verdict wait is a red item', () => {
  const w = { orders: [{ id: O1, status: 'reported', agent: 'readers', task: 't' }], health: {},
    summary: { late_verdicts: [O1], verdict_wait: 1800, stuck: [], past_limit: {} } };
  const v = W.healthView(w);
  const part = v.top.parts[v.top.parts.length - 1];
  assert.equal(part.tone, 'stuck');
  assert.match(part.text, /^1 report waiting past the verdict wait of 30/);
  assert.equal(v.top.items.length, 1);
  const quiet = W.healthView({ orders: [], health: {}, summary: { stuck: [], past_limit: {} } });
  assert.equal(quiet.top.parts.length, 3, 'none late: the line as before');
});

test("Board: a ready order's score on its chip", () => {
  const chips = W.orderChips({ orders: [O1, O2] }, {
    [O1]: { id: O1, agent: 'builders', status: 'open', linked: false, score: 'score 26: idle agent 20, frees 6' },
    [O2]: { id: O2, agent: 'builders', status: 'held', linked: true, after: [O1] } });
  assert.equal(chips[0].text, O1 + ' · builders · open · score 26: idle agent 20, frees 6');
  assert.equal(chips[0].free, false);
  assert.equal(chips[1].text, O2 + ' · builders · held');
});
