import test from 'node:test';
import assert from 'node:assert/strict';
import { makeHost, EVENTS, hookNameOf, CANARY } from './_host.js';

// The wire-content table (protocol v1.3). Every key a line may carry; anything else fails the test.
const ALLOWED_KEYS = {
  hello: ['agent', 'model', 'start'], ping: [], state: ['state', 'loop'], tool: ['tool', 'subagent', 'call', 'resume', 'activity'], task: ['title', 'done', 'total', 'subagent'],
  context: ['context_pct', 'tokens', 'subagent', 'context_tokens', 'context_limit', 'context_limit_kind'], subagent_start: ['subagent', 'name', 'task'], subagent_stop: ['subagent'], bye: [],
  tool_done: ['call', 'subagent'], rate_limit: ['window', 'pct', 'resets_at'],
};
const fireAll = async (h) => { for (const [k, e] of Object.entries(EVENTS)) await h.fire(hookNameOf(k), e); await h.pump(); };

test('(a) every handler returns next(e) result with e unchanged (identity and deep-equal)', async () => {
  const h = makeHost();
  for (const [k, e] of Object.entries(EVENTS)) {
    const snapshot = JSON.parse(JSON.stringify(e));
    const sentinel = { sentinel: k };
    let seen = null;
    const [r] = await h.fire(hookNameOf(k), e, async (x) => { seen = x; return sentinel; });
    assert.equal(r, sentinel, `${k}: result is next(e)'s`);
    assert.equal(seen, e, `${k}: next received the same e`);
    assert.deepEqual(e, snapshot, `${k}: e unmodified`);
  }
  const e = { tool: 'TaskCreate', subject: 's', description: CANARY };
  const sentinel = { result: { task: { id: '1', subject: 's' } } };
  const [r] = await h.fire('tool.call', e, async () => sentinel);
  assert.equal(r, sentinel);
});

test('(b) no key outside the table, and the canary never reaches the wire', async () => {
  const h = makeHost();
  await fireAll(h);
  const msgs = h.msgs();
  assert.ok(msgs.length > 5);
  for (const m of msgs) {
    assert.equal(m.v, 1);
    assert.match(m.session, /^[A-Za-z0-9_-]{1,64}$/, 'session on every line');
    assert.ok(ALLOWED_KEYS[m.event], `known event ${m.event}`);
    for (const k of Object.keys(m)) assert.ok(['v', 'event', 'session', ...ALLOWED_KEYS[m.event]].includes(k), `${m.event}.${k}`);
  }
  for (const c of h.calls) {
    assert.ok(!JSON.stringify(c).includes(CANARY));
    assert.ok(!JSON.stringify(c).includes('/x/'));
    assert.ok(!JSON.stringify(c).includes(h.$.plugin.root));
  }
  assert.ok(!h.rawBodies().join('').includes('pipeworks/status')); // cwd never sent
});

test('(c) tool.check is never hooked; only the listed events are', () => {
  const h = makeHost();
  const names = new Set(h.hooks.map((x) => x.name));
  assert.ok(!names.has('tool.check'));
  assert.ok(![...names].some((n) => n.includes('check')));
  assert.deepEqual([...names].sort(), ['classic.Notification', 'classic.PermissionDenied', 'classic.PermissionRequest', 'classic.SubagentStart',
    'classic.SubagentStop', 'session.end', 'session.measure', 'session.start', 'tool.call', 'turn.complete', 'turn.start', 'turn.step'].sort());
});

test('(c) failing socket and hostile $ never throw into the chain', async () => {
  const bad = makeHost({ fetch: async () => { throw new Error('ECONNREFUSED'); } });
  await fireAll(bad);
  const [r] = await bad.fire('turn.start', EVENTS['turn.start'], async (x) => x);
  assert.equal(r, EVENTS['turn.start']);
  const broken = makeHost();
  broken.$.env.get = () => { throw new Error('boom'); };
  broken.$.session.cwd = async () => { throw new Error('boom'); };
  for (const [k, e] of Object.entries(EVENTS)) {
    const [res] = await broken.fire(hookNameOf(k), e, async (x) => x);
    assert.equal(res, e);
  }
  await broken.pump();
  assert.equal(broken.calls.length, 0);
  // non-2xx and a throwing clock are also contained
  const five = makeHost({ fetch: async () => ({ ok: false, status: 503 }) });
  await fireAll(five);
  const clk = makeHost(); clk.$.clock.after = () => { throw new Error('clock'); };
  const [x] = await clk.fire('turn.start', EVENTS['turn.start'], async (v) => v);
  assert.equal(x, EVENTS['turn.start']);
  await clk.pump();
});

test('(d) silent when the agent name is unresolvable: no fetch, no socket', async () => {
  for (const cwd of ['/tmp/elsewhere', '/srv/u/Toyworks', '/srv/u/Toyworks/monitor/mod', '/srv/u/Toyworks/daemons/Not-A-Stem', '/srv/u/Toyworks/daemons']) {
    const h = makeHost({ cwd });
    await fireAll(h);
    assert.equal(h.calls.length, 0, cwd);
  }
  const noSock = makeHost({ env: { XDG_RUNTIME_DIR: undefined, HOME: undefined } });
  await fireAll(noSock);
  assert.equal(noSock.calls.length, 0);
  const wrongPlugin = makeHost({ pluginRoot: '/elsewhere/mod' });
  await fireAll(wrongPlugin);
  assert.equal(wrongPlugin.calls.length, 0);
});

test('(d) FACTORY_AGENT override and FACTORY_MONITOR_SOCKET are honoured', async () => {
  const h = makeHost({ cwd: '/tmp/elsewhere', env: { FACTORY_AGENT: 'graph', FACTORY_MONITOR_SOCKET: '/tmp/x.sock' } });
  await h.fire('turn.start', EVENTS['turn.start']); await h.pump();
  assert.equal(h.calls[0].socketPath, '/tmp/x.sock');
  assert.equal(h.msgs()[0].agent, 'graph');
});

test('(e) failures back off, queue stays bounded, hello+state resent after reconnect', async () => {
  let up = false;
  const h = makeHost({ fetch: async () => ({ ok: up, status: up ? 200 : 503 }) });
  await h.fire('turn.start', EVENTS['turn.start']);
  await h.pump(4);
  const delays = [];
  for (let i = 0; i < 6; i++) { delays.push(h.timers.map((t) => t.ms)[0]); await h.pump(3); }
  assert.ok(h.calls.length >= 3);
  // flood while down: queue never exceeds its bound
  for (let i = 0; i < 500; i++) await h.fire('tool.call', { tool: `T${i}`, tool_use_id: 'x' });
  await h.pump(2);
  up = true;
  h.calls.length = 0;
  for (let i = 0; i < 40 && h.calls.length === 0; i++) { await h.pump(2); }
  const msgs = h.msgs();
  assert.equal(msgs[0].event, 'hello');
  assert.equal(msgs[1].event, 'state');
  assert.ok(msgs.length <= 256 + 4, `bounded, got ${msgs.length}`);
  assert.equal(msgs.filter((m) => m.event === 'hello').length, 1);
});

test('state transitions and message content for a normal turn', async () => {
  const h = makeHost();
  const step = async (n, e) => { await h.fire(n, e); await h.pump(); };
  await step('session.start', EVENTS['session.start']);
  await step('turn.start', EVENTS['turn.start']);
  await step('tool.call', EVENTS['tool.call:Bash']);
  await step('tool.call', EVENTS['tool.call:sub']); // subagent call (unknown id): not attributed to main
  await step('tool.call', EVENTS['tool.call:TodoWrite']);
  await step('classic.PermissionRequest', EVENTS['classic.PermissionRequest']);
  await step('session.measure', EVENTS['session.measure']);
  await step('turn.complete', EVENTS['turn.complete']);
  const m = h.msgs();
  assert.equal(m[0].event, 'hello'); assert.equal(m[0].agent, 'pipeworks'); assert.equal(m[0].model, 'Opus');
  assert.equal(m[1].event, 'state');
  // session.start sends hello + idle at once; then the turn
  assert.deepEqual(m.filter((x) => x.event === 'state').map((x) => x.state), ['idle', 'working', 'waiting', 'idle']);
  assert.deepEqual(m.filter((x) => x.event === 'tool').map((x) => x.tool), ['Bash', 'TodoWrite']);
  assert.deepEqual(m.find((x) => x.event === 'task'), { v: 1, event: 'task', session: m[0].session, title: 'Write parser', done: 1, total: 3 });
  assert.deepEqual(m.filter((x) => x.event === 'context').pop().tokens, { input: 100, output: 20, cache_read: 30, cache_write: 5 });   // v1.4: cache apart
  const ctx = m.filter((x) => x.event === 'context').pop();
  // v1.3: 50 000 tokens over the 160 000 compaction window (not session.measure's 25 % of the 200 000 model window)
  assert.deepEqual([ctx.context_pct, ctx.context_tokens, ctx.context_limit, ctx.context_limit_kind], [31, 50000, 160000, 'compaction']);
});

test('ping cadence: one ping per 60 s timer firing, session on it, nothing else on it', async () => {
  const h = makeHost();
  await h.fire('turn.start', EVENTS['turn.start']); await h.pump();
  assert.equal(h.msgs().filter((m) => m.event === 'ping').length, 0);
  assert.equal(h.timers.filter((t) => t.ping && t.ms === 60000).length, 1, 'keepalive timer armed after init');
  for (let i = 1; i <= 3; i++) {
    h.advance(60000); await h.firePings();
    const pings = h.msgs().filter((m) => m.event === 'ping');
    assert.equal(pings.length, i);
    assert.deepEqual(Object.keys(pings[i - 1]).sort(), ['event', 'session', 'v']);
    assert.equal(h.timers.filter((t) => t.ping).length, 1, 're-armed');
  }
  await h.fire('session.end', EVENTS['session.end']); await h.pump();
  h.advance(60000); await h.firePings();
  assert.equal(h.msgs().filter((m) => m.event === 'ping').length, 3, 'no ping after bye');
});

test('ping fallback at the next hook event when the timer never fires (>60 s since last ping)', async () => {
  const h = makeHost();
  await h.fire('turn.start', EVENTS['turn.start']); await h.pump();
  h.advance(30000);
  await h.fire('tool.call', EVENTS['tool.call:Bash']); await h.pump();
  assert.equal(h.msgs().filter((m) => m.event === 'ping').length, 0, 'under 60 s: none');
  h.advance(31000);
  await h.fire('tool.call', EVENTS['tool.call:Read']); await h.pump();
  assert.equal(h.msgs().filter((m) => m.event === 'ping').length, 1, 'over 60 s: one');
  await h.fire('tool.call', EVENTS['tool.call:Bash']); await h.pump();
  assert.equal(h.msgs().filter((m) => m.event === 'ping').length, 1, 'not repeated within 60 s');
});

test('409 path with the stub fetch: hello+state resent first, queued tool kept', async () => {
  let known = false; const seen = [];
  const h = makeHost({ fetch: async (u, i) => {
    const ev = i.body.split('\n').filter(Boolean).map((l) => JSON.parse(l)).map((o) => o.event + (o.resume ? '(resume)' : ''));
    seen.push(ev);
    if (ev[0] === 'hello') known = true;
    return known ? { ok: true, status: 204 } : { ok: false, status: 409 };
  } });
  await h.fire('turn.start', EVENTS['turn.start']); await h.pump();
  known = false;
  await h.fire('tool.call', EVENTS['tool.call:Bash']); await h.pump(6);
  assert.deepEqual(seen.slice(0, 2), [['hello', 'state'], ['tool']]);
  // The 409 is answered at once, hello first. The Bash call was still in flight, but its own start line is still queued,
  // so it is not also listed as `resume`.
  assert.deepEqual(seen.slice(2).flat(), ['hello', 'state', 'tool', 'tool_done']);
});
