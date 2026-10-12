// Stage 2: context as "tokens / limit" (protocol v1.3 context_tokens, context_limit, context_limit_kind).
import test from 'node:test';
import assert from 'node:assert/strict';
import { makeHost, EVENTS, CANARY, USAGE } from './_host.js';

const settle = async (n = 12) => { for (let i = 0; i < n; i++) await new Promise((r) => setImmediate(r)); };
const ctxs = (h, sub) => h.msgs().filter((m) => m.event === 'context' && (sub ? m.subagent === sub : !m.subagent));
const last = (h, sub) => ctxs(h, sub).at(-1);
const view = (c) => [c.context_pct, c.context_tokens, c.context_limit, c.context_limit_kind];
const measure = (window, tokens, percent) => ({ context: { window, ...(tokens === undefined ? {} : { tokens }), ...(percent === undefined ? {} : { percent }) },
  rateLimits: [], changed: ['context'] });
const usageWith = (window, raw, source) => () => ({ startedAt: 1, rateLimits: [], context: { window,
  ...(raw === undefined ? {} : { breakdown: { rawMaxTokens: raw, autocompactSource: source, categories: [], gridRows: [] } }) } });

test('a compaction window smaller than the model window is the limit; pct is tokens over it', async () => {
  const h = makeHost({ usage: usageWith(1000000, 400000, 'env') });
  await h.fire('session.start', EVENTS['session.start']); await settle();
  assert.deepEqual(view(last(h)), [undefined, undefined, 400000, 'compaction'], 'known before any token');
  await h.fire('session.measure', measure(1000000, 256000, 26)); await settle();
  assert.deepEqual(view(last(h)), [64, 256000, 400000, 'compaction']);
});

test("autocompactSource 'auto' means the model's own limit: labelled window", async () => {
  const h = makeHost({ usage: usageWith(200000, 200000, 'auto') });
  await h.fire('session.measure', measure(200000, 50000, 25)); await settle();
  assert.deepEqual(view(last(h)), [25, 50000, 200000, 'window']);
});

test('no breakdown, or $.session.usage failing: the window from session.measure, labelled window', async () => {
  for (const usage of [usageWith(200000, undefined), () => { throw new Error('no session bound'); }, () => null]) {
    const h = makeHost({ usage });
    await h.fire('session.measure', measure(200000, 30000, 15)); await settle();
    assert.deepEqual(view(last(h)), [15, 30000, 200000, 'window']);
  }
});

test('nothing known at all (no usage, no window yet): no context line at session start', async () => {
  const h = makeHost({ usage: () => { throw new Error('x'); } });
  await h.fire('session.start', EVENTS['session.start']); await settle();
  assert.deepEqual(h.msgs().map((m) => m.event), ['hello', 'state']);
});

test('a fresh or just-compacted window (no tokens) shows the limit with tokens unknown', async () => {
  const h = makeHost({ usage: usageWith(1000000, 500000, 'settings') });
  await h.fire('session.measure', measure(1000000, 420000, 42)); await settle();
  assert.deepEqual(view(last(h)), [84, 420000, 500000, 'compaction']);
  await h.fire('session.measure', measure(1000000)); await settle();
  assert.deepEqual(view(last(h)), [undefined, undefined, 500000, 'compaction'], 'not the stale pre-compaction figure');
});

test('tokens past the limit: the token count is sent as is, the percentage is capped at 100', async () => {
  const h = makeHost({ usage: usageWith(1000000, 400000, 'env') });
  await h.fire('session.measure', measure(1000000, 452000, 45)); await settle();
  assert.deepEqual(view(last(h)), [100, 452000, 400000, 'compaction']);
});

test("the limit is read with the free 'summary' breakdown, once, and again only when the model window changes", async () => {
  const h = makeHost({ usage: usageWith(1000000, 400000, 'env') });
  await h.fire('session.start', EVENTS['session.start']); await settle();
  for (let i = 0; i < 4; i++) { await h.fire('session.measure', measure(1000000, 1000 * i, 0)); await settle(); }
  assert.deepEqual(h.usageCalls, [{ breakdown: 'summary' }], 'never "full" (that one sends token-count requests)');
  await h.fire('session.measure', measure(200000, 1000, 0)); await settle();   // /model switch
  assert.equal(h.usageCalls.length, 2);
});

test('a resend after a 409 carries the limit and the current tokens', async () => {
  let known = true; const reqs = [];
  const h = makeHost({ usage: usageWith(1000000, 400000, 'env'), fetch: async (u, i) => {
    const objs = i.body.split('\n').filter(Boolean).map((l) => JSON.parse(l));
    reqs.push(objs);
    if (objs[0].event === 'hello') known = true;
    return known ? { ok: true, status: 204 } : { ok: false, status: 409 };
  } });
  await h.fire('session.measure', measure(1000000, 256000, 26)); await settle();
  known = false; reqs.length = 0;
  await h.fire('turn.start', EVENTS['turn.start']); await settle();
  const c = reqs.flat().find((m) => m.event === 'context');
  assert.deepEqual(view(c), [64, 256000, 400000, 'compaction']);
});

test("a subagent's context: its last request's tokens over the main loop's limit, with its kind", async () => {
  const A = { id: 'a1', description: 'Scan', type: 'Explore', status: 'running' };
  const h = makeHost({ agents: [A], usage: usageWith(1000000, 400000, 'env') });
  await h.fire('classic.SubagentStart', EVENTS['classic.SubagentStart']); await settle();
  await h.fire('session.measure', measure(1000000, 1000, 0)); await settle();
  const u = { input_tokens: 1000, output_tokens: 50, cache_read_input_tokens: 19000, cache_creation_input_tokens: 0 };
  await h.fire('turn.step', EVENTS['turn.step:sub'], async () => ({ usage: u })); await settle();
  assert.deepEqual(view(last(h, 'a1')), [5, 20000, 400000, 'compaction']);
});

test('DATA RULE: nothing of the breakdown but rawMaxTokens and autocompactSource reaches the wire', async () => {
  const h = makeHost({ usage: USAGE });
  await h.fire('session.start', EVENTS['session.start']);
  await h.fire('session.measure', EVENTS['session.measure']); await settle();
  const body = h.rawBodies().join('');
  assert.ok(!body.includes(CANARY), 'category names, memory file paths, model, MCP tools, agents never sent');
  assert.ok(!body.includes('autocompactSource') && !body.includes('"env"'), 'the source is reduced to compaction | window');
  for (const m of h.msgs().filter((x) => x.event === 'context')) {
    for (const k of Object.keys(m)) {
      assert.ok(['v', 'event', 'session', 'context_pct', 'tokens', 'subagent', 'context_tokens', 'context_limit', 'context_limit_kind'].includes(k), k);
    }
    assert.ok(['compaction', 'window', undefined].includes(m.context_limit_kind));
  }
});
