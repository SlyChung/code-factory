// v17.9 (K1, K2): compactions per agent per day on Health, split three ways, with the fresh starts beside them; an
// agent with a mid-job compaction named; each agent's idle compaction as rendered. Efficiency: the count by the row.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const H = require('../static/health-logic.js');
const E = require('../static/efficiency-logic.js');

test('Health: one line per agent per day, and a mid-job compaction named in amber', () => {
  const doc = { compactions: [
    { day: '2026-11-21', agent: 'keeper', idle: 1, between: 1, mid: 1, fresh: 2,
      mid_at: [{ at: '14:32', before: 245000, after: 40000 }] },
    { day: '2026-11-20', agent: 'builders', idle: 0, between: 2, mid: 0, fresh: 0, mid_at: [] },
    { day: '2026-11-20', agent: 'inspector', idle: 0, between: 0, mid: 0, fresh: 1, mid_at: [] }] };
  const sig = H.prepare(doc).signals.filter((s) => s.kind === 'compaction');
  assert.deepEqual(sig, [
    { kind: 'compaction', tone: 'amber', text: '2026-11-21 · keeper: compacted mid-job at 14:32 (245k → 40k)' },
    { kind: 'compaction', tone: '', text: '2026-11-21 · keeper: 3 compactions (1 idle, 1 between jobs, 1 mid-job) · 2 fresh starts' },
    { kind: 'compaction', tone: '', text: '2026-11-20 · builders: 2 compactions (2 between jobs) · no fresh start' },
    { kind: 'compaction', tone: '', text: '2026-11-20 · inspector: no compaction · 1 fresh start' }]);
  assert.deepEqual(H.prepare({}).signals.filter((s) => s.kind === 'compaction'), [], 'an older collector');
});

test('Health: a mid-job compaction with no reading says so', () => {
  const doc = { compactions: [{ day: '2026-11-21', agent: 'keeper', idle: 0, between: 0, mid: 1, fresh: 0,
    mid_at: [{ at: '09:05', before: null, after: null }] }] };
  const amber = H.prepare(doc).signals.filter((s) => s.tone === 'amber' && s.kind === 'compaction');
  assert.deepEqual(amber.map((s) => s.text), ['2026-11-21 · keeper: compacted mid-job at 09:05']);
});

test('Health: idle compaction as each agent\'s settings render it', () => {
  const doc = { idle_compaction: [
    { agent: 'builders', enabled: null, min_tokens: 150000 },
    { agent: 'inspector', enabled: null, min_tokens: null, unreadable: true },
    { agent: 'keeper', enabled: false, min_tokens: null },
    { agent: 'orchestrator', enabled: null, min_tokens: null }] };
  const sig = H.prepare(doc).signals.filter((s) => s.kind === 'idle');
  assert.deepEqual(sig, [{ kind: 'idle', tone: '', text: 'idle compaction, as rendered: builders on at 150,000 · keeper off · ' +
    "orchestrator Claude Code's default · inspector settings unreadable" }]);
});

test('Efficiency: the compactions and fresh starts beside the agent', () => {
  const doc = { agents: [
    { agent: 'keeper', model: 'Opus', tasks: 1, proven: 1, weighted: 9, per_req: 9, subs: [], weeks: [], compactions: 3, fresh: 2 },
    { agent: 'builders', model: 'Sonnet', tasks: 1, proven: 1, weighted: 5, per_req: 5, subs: [], weeks: [], compactions: 0, fresh: 0 }] };
  const by = Object.fromEntries(E.rows(doc, E.initial()).map((r) => [r.name, r.compactions]));
  assert.equal(by.keeper, '3 compactions · 2 fresh starts');
  assert.equal(by.builders, '');
});
