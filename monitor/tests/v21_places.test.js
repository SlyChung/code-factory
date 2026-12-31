// v21 (K5): Lanes shows each agent's orders in work and the places with the landing that set them; Efficiency
// draws places allowed against places used, each release marked, and says what held the factory back.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const W = require('../static/work-logic.js');
const O1 = 'wo-' + 1, O2 = 'wo-' + 2;     // built: no concrete order number in a fixture
const E = require('../static/efficiency-logic.js');

const doc = { places: { max: 3, places: 2, used: 1, borrowed: 1, in_line: 2, landing: { landing: 54.2, ceiling: 87 },
  agents: { builders: [{ order: O1, status: 'picked', repo: 'store' }, { order: O2, status: 'reported', repo: 'gauge' }] } },
  agents: [{ name: 'builders', jobs: [{ order: O1, status: 'picked' }] }] };

test('Lanes: every order in work, with its repository', () => {
  const o = W.laneOrder(doc, 'builders');
  assert.equal(o.text, O1 + ' · picked · store, ' + O2 + ' · reported · gauge');
  assert.equal(o.order, O1);
  assert.deepEqual(W.laneOrder({ agents: doc.agents }, 'builders'), { order: O1, status: 'picked', text: O1 + ' · picked', chips: [O1 + ' · picked'] },
    'with no ceiling, as before');
});

test('Lanes: each order is a chip of its own, with the subagents that run on it (v2.0.0, part 4)', () => {
  const of = (a, b) => W.laneOrder({ places: { max: 3, agents: { builders: [
    { order: O1, status: 'picked', repo: 'store', subagents: a }, { order: O2, status: 'reported', repo: null, subagents: b }] } } }, 'builders').chips;
  assert.deepEqual(of(['builder', 'scout', 'builder'], []), [O1 + ' · picked · store · builder ×2, scout', O2 + ' · reported']);
  assert.deepEqual(W.laneOrder({ agents: doc.agents }, 'builders').chips, [O1 + ' · picked']);
});

test("Lanes: a subagent's model is of the order it names", () => {
  const two = { places: { max: 3, agents: { builders: [{ order: 'wo' + 1, status: 'picked' }, { order: 'wo' + 2, status: 'picked' }] } },
    orders: [{ id: 'wo' + 1, cost: { parts: [{ own: true }, { name: 'scout', model: 'Haiku' }] } },
      { id: 'wo' + 2, cost: { parts: [{ own: true }, { name: 'scout', model: 'Sonnet' }] } }] };
  const label = (title) => W.subagentLabel({ kind: 'subagent', name: 'scout', parent: 'builders', task: { title: title } }, two);
  assert.equal(label('wo' + 2 + ' where the clock is read'), 'subagent of builders · Sonnet');
  assert.equal(label('where the clock is read'), 'subagent of builders · Haiku');
});

test('Lanes: the places line', () => {
  assert.equal(W.placesLine(doc), 'Places 2, 3 at most · 1 in use · 1 borrowed · 2 in line · the week lands at 54.2 of 87');
  assert.equal(W.placesLine({ places: { max: 2, places: 0, used: 0, landing: { why: 'no weekly reading' } } }),
    'Places 0, 2 at most · 0 in use · no weekly reading');
  assert.equal(W.placesLine({ places: { max: 8, places: 6, used: null, landing: {} } }),
    'Places 6, 8 at most · what runs cannot be counted · no landing yet');
  assert.equal(W.placesLine({ places: { max: 0 } }), null);
  assert.equal(W.placesLine({}), null);
});

test('Efficiency: allowed against used, a release marked, and a day of places with no work said as that', () => {
  const h = 3600, t0 = Date.parse('2026-12-20T00:00:00Z') / 1000;
  const hours = [];
  for (let i = 0; i < 24; i++) hours.push({ t: t0 + i * h, allowed: 3, in_use: 0, working: 0, idle_with_work: 0 });
  hours.push({ t: t0 + 24 * h, allowed: 3, in_use: 3, working: 2, idle_with_work: 1 });
  const c = E.capacity({ capacity: { hours: hours }, upgrades: [{ version: 'v21', day: '2026-12-21' }, { version: 'v20', day: '2026-11-01' }] });
  assert.equal(c.points.length, 25);
  assert.deepEqual(c.marks.map((m) => m.release), ['v21']);
  assert.equal(c.top, 3);
  assert.equal(c.text, 'Places allowed in 25 hours of 25 hours. The limit held work back in 1 hour; a lack of work left places unused in 24 hours.');
  assert.deepEqual(E.capacity({}).points, []);
  // v2.0.0 (part 4): an hour whose subagents could not be counted is neither hour, and breaks the line
  hours[5].in_use = null;
  const broken = E.capacity({ capacity: { hours: hours } });
  assert.deepEqual(broken.used.map((s) => s.length), [5, 19]);
  assert.match(broken.text, /places unused in 23 hours\. In 1 hour what ran could not be counted\.$/);
  // an hour of an older kit's lines counted orders, past the baselines: no point of this line
  hours[0].allowed = hours[0].in_use = null;
  const old = E.capacity({ capacity: { hours: hours } });
  assert.equal(old.points.length, 24);
  assert.match(old.text, /^Places allowed in 24 hours of 24 hours\..* 1 hour from before v2\.0\.0 counted orders, and is not measured\.$/);
  assert.equal(E.capacity({ capacity: { hours: hours.slice(0, 1) } }).text, '1 hour from before v2.0.0 counted orders, and is not measured.');
});
