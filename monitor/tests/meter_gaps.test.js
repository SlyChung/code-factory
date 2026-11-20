// v17.8 (K1, items 2 to 4): the meter says when it cannot count. Health: each agent's lines the plugin could not send,
// and each session whose usage stopped arriving (with when it last arrived). Efficiency: the agent's row and the
// "By release" row marked "undercounted", with the share of calls that had no tokens.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const H = require('../static/health-logic.js');
const E = require('../static/efficiency-logic.js');

test('Health: a session not counted is red, with when its usage last arrived; dropped lines are amber', () => {
  const doc = { now: '2026-11-19T06:00:00+00:00',
    not_counted: [{ agent: 'keeper', sub: '', calls: 41, last_usage: '2026-11-19T04:40' },
      { agent: 'inspector', sub: '', calls: 12, last_usage: '2026-11-18T22:05' },
      { agent: 'builders', sub: 'scout', calls: 3, last_usage: null }],
    meter_dropped: [{ agent: 'keeper', n: 7 }] };
  const sig = H.prepare(doc).signals.filter((s) => s.kind === 'meter');
  assert.deepEqual(sig, [
    { kind: 'meter', tone: 'red', text: 'keeper: not counted: 41 tool calls in the last hour, no tokens · last usage 04:40' },
    { kind: 'meter', tone: 'red', text: 'inspector: not counted: 12 tool calls in the last hour, no tokens · last usage 2026-11-18 22:05' },
    { kind: 'meter', tone: 'red', text: "builders's scout: not counted: 3 tool calls in the last hour, no tokens · no usage recorded" },
    { kind: 'meter', tone: 'amber', text: 'keeper: 7 lines the meter could not send this session' }]);
  assert.deepEqual(H.prepare({}).signals.filter((s) => s.kind === 'meter'), [], 'an older collector');
});

test('Efficiency: the agent row says undercounted with the share; a counted row says nothing', () => {
  const doc = { agents: [
    { agent: 'keeper', model: 'Opus', tasks: 1, proven: 2, weighted: 900, per_req: 450, undercounted: 0.75, subs: [], weeks: [] },
    { agent: 'builders', model: 'Sonnet', tasks: 1, proven: 2, weighted: 500, per_req: 250, undercounted: null, subs: [], weeks: [] }] };
  const rows = E.rows(doc, E.initial());
  const by = Object.fromEntries(rows.map((r) => [r.name, r.undercounted]));
  assert.equal(by.keeper, 'undercounted: 75% of calls had no tokens');
  assert.equal(by.builders, '');
});

test('Efficiency: the By release row says it too, and its agents under it', () => {
  const doc = { releases: [{ release: 'v17.7', t0: 0, days: 2, weighted: 10, per_req: 1, by_activity: {}, carried: [],
    undercounted: 0.375, by_agent: [{ agent: 'keeper', weighted: 6, undercounted: 0.75 }, { agent: 'builders', weighted: 4, undercounted: null }] }] };
  const t = E.releaseTable(doc, Object.assign(E.releaseInitial(), { open: { 'v17.7': true } }), 0);
  assert.equal(t.rows[0].undercounted, 'undercounted: 37.5% of calls had no tokens');
  assert.deepEqual(t.rows[0].agents.map((a) => [a.agent, a.undercounted]), [['keeper', 'undercounted: 75% of calls had no tokens'], ['builders', '']]);
});
