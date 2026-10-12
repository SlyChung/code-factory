// Stage 4: the account's weekly usage from the engine's rate limits (protocol v1.3 `rate_limit`, seven_day only).
import test from 'node:test';
import assert from 'node:assert/strict';
import { makeHost, EVENTS, CANARY } from './_host.js';
import * as M from '../lib/messages.js';

const settle = async (n = 12) => { for (let i = 0; i < n; i++) await new Promise((r) => setImmediate(r)); };
const rates = (h) => h.msgs().filter((m) => m.event === 'rate_limit');
const measure = (rateLimits) => ({ context: { window: 200000, tokens: 1000, percent: 1 }, rateLimits, changed: ['rateLimits'] });
const noUsage = () => ({ startedAt: 1, rateLimits: [], context: { window: 200000 } });

test('seven_day only: its percentUsed and resetsAt; five_hour and spend limits are not sent', async () => {
  const h = makeHost({ usage: noUsage });
  await h.fire('session.measure', measure([
    { kind: 'five_hour', percentUsed: 61, resetsAt: '2026-10-11T22:00:00Z' },
    { kind: 'seven_day', percentUsed: 47.9, resetsAt: '2026-10-15T09:00:00Z' },
    { kind: 'spend_limit', percentUsed: 120 }])); await settle();
  const r = rates(h);
  assert.equal(r.length, 1);
  assert.deepEqual(Object.keys(r[0]).sort(), ['event', 'pct', 'resets_at', 'session', 'v', 'window']);
  assert.deepEqual([r[0].window, r[0].pct, r[0].resets_at], ['seven_day', 47.9, '2026-10-15T09:00:00Z']);
});

test('sent again only when the figure or the reset time changes', async () => {
  const h = makeHost({ usage: noUsage });
  for (const p of [47.9, 47.9, 48, 48]) { await h.fire('session.measure', measure([{ kind: 'seven_day', percentUsed: p, resetsAt: '2026-10-15T09:00:00Z' }])); await settle(); }
  await h.fire('session.measure', measure([{ kind: 'seven_day', percentUsed: 0, resetsAt: '2026-10-22T09:00:00Z' }])); await settle();
  assert.deepEqual(rates(h).map((m) => [m.pct, m.resets_at]), [[47.9, '2026-10-15T09:00:00Z'], [48, '2026-10-15T09:00:00Z'], [0, '2026-10-22T09:00:00Z']]);
});

test('no seven_day entry, or an unusable one, sends nothing; a bad reset time is left out', async () => {
  const h = makeHost({ usage: noUsage });
  for (const list of [[], undefined, [{ kind: 'seven_day' }], [{ kind: 'seven_day', percentUsed: 'x' }], [{ kind: 'seven_day', percentUsed: NaN }]]) {
    await h.fire('session.measure', measure(list)); await settle();
  }
  assert.equal(rates(h).length, 0);
  await h.fire('session.measure', measure([{ kind: 'seven_day', percentUsed: 12.3, resetsAt: CANARY }])); await settle();
  assert.deepEqual(Object.keys(rates(h)[0]).sort(), ['event', 'pct', 'session', 'v', 'window']);
  assert.ok(!h.rawBodies().join('').includes(CANARY));
});

test('the session-start reading is sent with hello when the engine already has one', async () => {
  const h = makeHost();   // the stub's $.session.usage() reports seven_day 9 %
  await h.fire('session.start', EVENTS['session.start']); await settle();
  assert.deepEqual(rates(h).map((m) => m.pct), [9]);
});

test('the validator: window must be seven_day, pct 0..100, resets_at an ISO time', () => {
  const v = (o) => M.validate({ v: 1, event: 'rate_limit', session: 's', ...o });
  assert.deepEqual(v({ window: 'seven_day', pct: 47.9, resets_at: '2026-10-15T05:00:00-04:00' }),
    { v: 1, event: 'rate_limit', session: 's', window: 'seven_day', pct: 47.9, resets_at: '2026-10-15T05:00:00-04:00' });
  assert.equal(v({ window: 'five_hour', pct: 1 }), null);
  assert.equal(v({ window: 'seven_day', pct: 101 }), null);
  assert.equal(v({ window: 'seven_day', pct: '47' }), null);
  assert.equal(v({ window: 'seven_day', pct: 1, resets_at: 'tomorrow' }), null);
  assert.deepEqual(M.rateLimit(47.94, undefined), { v: 1, event: 'rate_limit', window: 'seven_day', pct: 47.9 });
  assert.equal(M.rateLimit(130).pct, 100);
});
