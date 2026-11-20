// v15 K1: protocol v1.4 sends cache reads and cache writes apart from input, and the main loop's tokens per request.
import test from 'node:test';
import assert from 'node:assert/strict';
import { makeHost, EVENTS, CANARY } from './_host.js';
import { validate, context, encodeLine } from '../lib/messages.js';

const settle = async (n = 12) => { for (let i = 0; i < n; i++) await new Promise((r) => setImmediate(r)); };
const usage = (i, o, cr = 0, cw = 0) => ({ input_tokens: i, output_tokens: o, cache_read_input_tokens: cr, cache_creation_input_tokens: cw, model: 'm' });
const step = async (h, name, e, fn) => { await h.fire(name, e, fn); await settle(); };
const mainCtx = (h) => h.msgs().filter((m) => m.event === 'context' && !m.subagent);
const A = { id: 'a1', description: 'Scan the inbox', type: 'Explore', status: 'running', parentId: undefined };

test('v1.4: a turn\'s tokens carry cache reads and writes apart; input is the uncached input only', async () => {
  const h = makeHost();
  await step(h, 'session.start', EVENTS['session.start']);   // the limit is known: context lines go out
  await step(h, 'turn.start', EVENTS['turn.start']);
  await step(h, 'turn.complete', EVENTS['turn.complete']);      // 100 in, 20 out, 30 cache read, 5 cache write
  assert.deepEqual(mainCtx(h).at(-1).tokens, { input: 100, output: 20, cache_read: 30, cache_write: 5 });
});

test('v1.4: the main loop sends its tokens after each request (turn.step), and turn.complete adds nothing again', async () => {
  const h = makeHost();
  await step(h, 'session.start', EVENTS['session.start']);   // the limit is known: context lines go out
  await step(h, 'turn.start', EVENTS['turn.start']);
  const main = { turnId: 't1', index: 0, model: 'm', messageCount: 1 };
  await step(h, 'turn.step', main, async () => ({ usage: usage(10, 2, 1000, 50), answer: CANARY }));
  assert.deepEqual(mainCtx(h).at(-1).tokens, { input: 10, output: 2, cache_read: 1000, cache_write: 50 }, 'after the first request');
  await step(h, 'tool.call', EVENTS['tool.call:Bash']);
  await step(h, 'turn.step', { ...main, index: 1 }, async () => ({ usage: usage(5, 7, 1100, 0), answer: CANARY }));
  assert.deepEqual(mainCtx(h).at(-1).tokens, { input: 15, output: 9, cache_read: 2100, cache_write: 50 }, 'after the second');
  await step(h, 'turn.complete', { ...EVENTS['turn.complete'], usage: usage(15, 9, 2100, 50) });
  assert.deepEqual(mainCtx(h).at(-1).tokens, { input: 15, output: 9, cache_read: 2100, cache_write: 50 }, 'the turn not counted twice');
  await step(h, 'turn.start', EVENTS['turn.start']);
  await step(h, 'turn.complete', { ...EVENTS['turn.complete'], usage: usage(1, 1, 1, 1) });
  assert.deepEqual(mainCtx(h).at(-1).tokens, { input: 16, output: 10, cache_read: 2101, cache_write: 51 }, 'a turn with no step seen: from turn.complete');
});

test('v1.4: the main-loop step hook still returns the result and its chunks untouched', async () => {
  const h = makeHost();
  const result = { usage: usage(5, 5), answer: CANARY };
  const [r] = await h.fire('turn.step', { turnId: 't1', index: 0, model: 'm', messageCount: 1 }, async () => result);
  assert.equal(r, result);
});

test('v1.4: a subagent\'s tokens carry the cache kinds too, and never enter the parent\'s', async () => {
  const h = makeHost({ agents: [A] });
  await step(h, 'classic.SubagentStart', EVENTS['classic.SubagentStart']);
  await step(h, 'turn.step', EVENTS['turn.step:sub'], async () => ({ usage: usage(1000, 50, 3000, 10), answer: CANARY }));
  const sub = h.msgs().filter((m) => m.event === 'context' && m.subagent === 'a1').at(-1);
  assert.deepEqual(sub.tokens, { input: 1000, output: 50, cache_read: 3000, cache_write: 10 });
  assert.equal(mainCtx(h).filter((m) => m.tokens.cache_read > 0).length, 0);
});

test('v1.4: the whitelist takes the two cache kinds as counts and nothing else in tokens', () => {
  const base = { v: 1, event: 'context', session: 's1', context_pct: 5 };
  assert.deepEqual(validate({ ...base, tokens: { input: 1, output: 2, cache_read: 3, cache_write: 4 } }).tokens,
    { input: 1, output: 2, cache_read: 3, cache_write: 4 });
  assert.deepEqual(validate({ ...base, tokens: { input: 1, output: 2 } }).tokens, { input: 1, output: 2 }, 'v1.3 lines still valid');
  assert.deepEqual(validate({ ...base, tokens: { input: 1, output: 2, cache_read: 3, cache_write: 4, path: CANARY } }).tokens,
    { input: 1, output: 2, cache_read: 3, cache_write: 4 }, 'an unknown key in tokens is dropped');
  for (const bad of [-1, 1.5, '3', 1e12 + 1]) assert.equal(validate({ ...base, tokens: { input: 1, output: 2, cache_read: bad } }), null, String(bad));
  assert.ok(!encodeLine({ ...context(5, 1, 2, undefined, {}, { cacheRead: 3, cacheWrite: 4 }), session: 's1' }).includes(CANARY));
});

// v16.7 (K2): on 11-08 the vault's and the inspector's rows carried calls but no tokens. Reproduced here: a main-loop
// request whose result carries no usage set "a step was seen", so the turn's own usage at turn.complete was skipped and
// every request of the turn reached the ledger as a call with zero tokens.
test('v16.7: a request that reports no usage never hides the turn\'s usage, and is counted apart', async () => {
  const h = makeHost();
  await step(h, 'session.start', EVENTS['session.start']);
  await step(h, 'turn.start', EVENTS['turn.start']);
  const main = { turnId: 't1', index: 0, model: 'm', messageCount: 1 };
  await step(h, 'turn.step', main, async () => ({ answer: CANARY }));          // no usage on the result
  await step(h, 'turn.step', { ...main, index: 1 }, async () => ({ answer: CANARY }));
  await step(h, 'turn.complete', { ...EVENTS['turn.complete'], usage: usage(15, 9, 2100, 50) });
  assert.deepEqual(mainCtx(h).at(-1).tokens, { input: 15, output: 9, cache_read: 2100, cache_write: 50 },
    'the turn\'s usage counts when no request of it reported one');
  assert.equal(mainCtx(h).at(-1).no_usage, 2, 'two requests without usage, counted as such, never as zero tokens');
});

test('v16.7: a request with usage beside one without: the counted one is kept, the other counted apart', async () => {
  const h = makeHost();
  await step(h, 'session.start', EVENTS['session.start']);
  await step(h, 'turn.start', EVENTS['turn.start']);
  const main = { turnId: 't1', index: 0, model: 'm', messageCount: 1 };
  await step(h, 'turn.step', main, async () => ({ usage: usage(10, 2, 1000, 50), answer: CANARY }));
  await step(h, 'turn.step', { ...main, index: 1 }, async () => ({ answer: CANARY }));
  await step(h, 'turn.complete', { ...EVENTS['turn.complete'], usage: usage(15, 9, 2100, 50) });
  assert.deepEqual(mainCtx(h).at(-1).tokens, { input: 10, output: 2, cache_read: 1000, cache_write: 50 }, 'steps counted: not twice');
  assert.equal(mainCtx(h).at(-1).no_usage, 1);
});

test('v16.7: the whitelist takes no_usage as a count', () => {
  const base = { v: 1, event: 'context', session: 's1', context_pct: 5, tokens: { input: 1, output: 2 } };
  assert.equal(validate({ ...base, no_usage: 3 }).no_usage, 3);
  for (const bad of [-1, 1.5, '3']) assert.equal(validate({ ...base, no_usage: bad }), null, String(bad));
});

// v17.8 (K1, item 1), carried in v17.7: a session's running totals are never a reason to drop its usage. The plugin
// accepts what the collector accepts (10^12) for input, output, cache_read and cache_write; MAX_TOKENS stays for the
// live window's context_tokens and context_limit, which it was written for.
test('a context line past 100,000,000 cache reads is sent, not dropped', () => {
  const base = { v: 1, event: 'context', session: 's1', context_pct: 40 };
  const big = { input: 2, output: 3, cache_read: 100000001, cache_write: 250000000 };
  assert.deepEqual(validate({ ...base, tokens: big }).tokens, big);
  assert.deepEqual(validate({ ...base, tokens: { input: 999999999999, output: 1 } }).tokens, { input: 999999999999, output: 1 });
  assert.equal(validate({ ...base, tokens: { input: 1, output: 1, cache_read: 1000000000001 } }), null, 'past 10^12 is no count');
  assert.equal(validate({ ...base, tokens: { input: -1, output: 1 } }), null, 'nor a negative one');
  assert.deepEqual(validate({ ...context(40, 2, 3, undefined, undefined, { cacheRead: 100000001, cacheWrite: 7 }), session: 's1' }).tokens,
    { input: 2, output: 3, cache_read: 100000001, cache_write: 7 }, 'what the plugin builds, it sends');
  assert.equal(validate({ ...base, context_tokens: 100000001, tokens: { input: 1, output: 1 } }), null,
    'the live window keeps its cap');
});
