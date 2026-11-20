// v17.8 (K1, item 2): a line the plugin cannot send is counted, never silent. The count (the session's lines refused by
// the whitelist, cumulative) rides the next line it can send as `dropped`, and every context line after it.
import test from 'node:test';
import assert from 'node:assert/strict';
import { makeHost, EVENTS, CANARY } from './_host.js';
import { validate } from '../lib/messages.js';

const settle = async (n = 12) => { for (let i = 0; i < n; i++) await new Promise((r) => setImmediate(r)); };
const usage = (i, o, cr = 0, cw = 0) => ({ input_tokens: i, output_tokens: o, cache_read_input_tokens: cr, cache_creation_input_tokens: cw, model: 'm' });
const step = async (h, name, e, fn) => { await h.fire(name, e, fn); await settle(); };
const main = { turnId: 't1', index: 0, model: 'm', messageCount: 1 };

test('v17.8: a context line the whitelist refuses is counted, and the next line sent carries the count', async () => {
  const h = makeHost();
  await step(h, 'session.start', EVENTS['session.start']);
  await step(h, 'turn.start', EVENTS['turn.start']);
  await step(h, 'turn.step', main, async () => ({ usage: usage(10, 2, 1000, 50), answer: CANARY }));
  assert.equal(h.msgs().filter((m) => m.dropped !== undefined).length, 0, 'nothing dropped yet: no count on any line');
  const before = h.msgs().filter((m) => m.event === 'context').length;
  // past the collector's own bound (10^12): the whole context line is refused
  await step(h, 'turn.step', { ...main, index: 1 }, async () => ({ usage: usage(5, 5, 2e12, 0), answer: CANARY }));
  assert.equal(h.msgs().filter((m) => m.event === 'context').length, before, 'the refused line was not sent');
  await step(h, 'tool.call', EVENTS['tool.call:Bash']);
  const tool = h.msgs().filter((m) => m.event === 'tool').at(-1);
  assert.equal(tool.dropped, 1, 'the next line sent carries the count');
  await step(h, 'turn.step', { ...main, index: 2 }, async () => ({ usage: usage(1, 1, 1, 0), answer: CANARY }));
  await step(h, 'tool.call', EVENTS['tool.call:Bash']);
  const later = h.msgs().filter((m) => m.dropped !== undefined).map((m) => m.dropped);
  // the totals stay past 10^12, so the next context line is refused too: the count goes on from 1, never back to 1
  assert.deepEqual(later, [1, 2], 'the count is cumulative');
});

test('v17.8: `dropped` is a positive count on any event; a bad one is removed and the line kept', () => {
  const base = { v: 1, session: 's1' };
  assert.equal(validate({ ...base, event: 'ping', dropped: 3 }).dropped, 3);
  assert.equal(validate({ ...base, event: 'tool', tool: 'Bash', dropped: 1 }).dropped, 1);
  for (const bad of [0, -1, 1.5, '2', 2147483648]) {
    const v = validate({ ...base, event: 'ping', dropped: bad });
    assert.ok(v, String(bad));
    assert.equal(v.dropped, undefined, String(bad));
  }
});
