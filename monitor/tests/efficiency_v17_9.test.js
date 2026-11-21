// v17.9 (K3, K4): Efficiency shows the wake-ups that did nothing, per agent and for the fleet, and the "By release"
// table their share; and weighted tokens per task done as a daily line with a mark at each release.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const E = require('../static/efficiency-logic.js');

test('K3: the agent row and the fleet line', () => {
  const doc = { agents: [
    { agent: 'keeper', model: 'Opus', tasks: 1, proven: 1, weighted: 9, per_req: 9, subs: [], weeks: [],
      wakeups: { wakeups: 12, nothing: 7, cost: 4100, share: 0.08 } },
    { agent: 'builders', model: 'Sonnet', tasks: 1, proven: 1, weighted: 5, per_req: 5, subs: [], weeks: [],
      wakeups: { wakeups: 3, nothing: 1, cost: null, share: null } },
    { agent: 'readers', model: 'Sonnet', tasks: 1, proven: 1, weighted: 5, per_req: 5, subs: [], weeks: [], wakeups: null }],
    wakeups: { fleet: { wakeups: 15, nothing: 8, cost: null, share: null } } };
  const by = Object.fromEntries(E.rows(doc, E.initial()).map((r) => [r.name, r.wakeups]));
  assert.equal(by.keeper, '12 wake-ups · 7 did nothing · 4.1k, 8% of its tokens');
  assert.equal(by.builders, '3 wake-ups · 1 did nothing · cost not counted (undercounted)');
  assert.equal(by.readers, '');
  assert.equal(E.fleetWakeups(doc), 'Fleet: 15 wake-ups · 8 did nothing · cost not counted (undercounted)');
  assert.equal(E.fleetWakeups({ wakeups: { fleet: { wakeups: 4, nothing: 2, cost: 2500, share: 0.05 } } }),
    'Fleet: 4 wake-ups · 2 did nothing · 2.5k, 5% of the tokens');
  assert.equal(E.fleetWakeups({}), '');
});

test('K3: the By release table gains the share, and the CSV the column', () => {
  const doc = { releases: [{ release: 'v17.9', t0: 0, days: 2, weighted: 10, per_req: 1, by_activity: {}, carried: [],
    nothing_share: 0.125, by_agent: [] }] };
  const t = E.releaseTable(doc, E.releaseInitial(), 0);
  assert.ok(t.columns.some((c) => c.key === 'nothing'));
  assert.equal(t.rows[0].cells.nothing, '12.5%');
  const csv = E.releaseCsv(doc, E.releaseInitial(), 0).split('\n');
  assert.ok(csv[0].split(',').includes('did_nothing_share'), csv[0]);
});

test('K4: the daily line: a point a day, none on a day with no task, hollow when undercounted, a mark a release', () => {
  const doc = { task_line: { days: [
    { day: '2026-11-18', weighted: 100, tasks: 2, per_task: 50, undercounted: false },
    { day: '2026-11-19', weighted: 80, tasks: 0, per_task: null, undercounted: false },
    { day: '2026-11-20', weighted: 90, tasks: 3, per_task: 30, undercounted: true }],
    releases: [{ release: 'v17.8', day: '2026-11-19' }] } };
  const line = E.taskLine(doc);
  assert.deepEqual(line.points.map((p) => [p.day, p.value, p.hollow]),
    [['2026-11-18', 50, false], ['2026-11-20', 30, true]]);
  assert.deepEqual(line.marks, [{ release: 'v17.8', day: '2026-11-19', x: 0.5 }]);
  assert.equal(line.points[0].x, 0);
  assert.equal(line.points[1].x, 1);
  assert.deepEqual(E.taskLine({}), { points: [], marks: [], days: [] });
});

test('the view draws them (smoke: the view calls the logic)', () => {
  const src = fs.readFileSync(path.join(__dirname, '..', 'static', 'efficiency.js'), 'utf8');
  for (const needle of ['E.taskLine(', 'E.fleetWakeups(', 'r.wakeups', 'ef-taskline']) assert.ok(src.includes(needle), needle);
});
