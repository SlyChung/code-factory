// Stage 1 (reliability): hello + state at session.start, re-send on the next hook event after a refused send without
// $.clock.after, and tool calls in flight (protocol v1.3 `tool.call` + `tool_done`).
import test from 'node:test';
import assert from 'node:assert/strict';
import { makeHost, EVENTS, CANARY } from './_host.js';

// Let promise continuations run without ever firing a $.clock.after timer.
const settle = async (n = 12) => { for (let i = 0; i < n; i++) await new Promise((r) => setImmediate(r)); };
const deadClock = (h) => { h.$.clock.after = () => ({ cancel() {} }); };   // a timer that never fires
const events = (h) => h.msgs().map((m) => m.event);
const deferred = () => { let resolve, reject; const p = new Promise((a, b) => { resolve = a; reject = b; }); return { p, resolve, reject }; };

test('session.start alone sends hello + idle at once, with no timer ever firing', async () => {
  const h = makeHost();
  deadClock(h);
  await h.fire('session.start', EVENTS['session.start']);
  await settle();
  assert.deepEqual(h.msgs().map((m) => [m.event, m.state]), [['hello', undefined], ['state', 'idle'], ['context', undefined], ['rate_limit', undefined]]);
  assert.equal(h.msgs()[0].agent, 'pipeworks');
  // stage 2: the limit is known before any token is (the page shows "— / 160k")
  const c = h.msgs()[2];
  assert.deepEqual([c.context_pct, c.context_tokens, c.context_limit, c.context_limit_kind], [undefined, undefined, 160000, 'compaction']);
});

test('session.start with a throwing clock still sends hello + idle', async () => {
  const h = makeHost();
  h.$.clock.after = () => { throw new Error('no timers here'); };
  await h.fire('session.start', EVENTS['session.start']);
  await settle();
  assert.deepEqual(events(h), ['hello', 'state', 'context', 'rate_limit']);
});

for (const [label, fail] of [
  ['5xx', async () => ({ ok: false, status: 503 })],
  ['socket absent', async () => { throw new Error('ENOENT'); }],
  ['409 on hello', async () => ({ ok: false, status: 409 })],
]) {
  test(`refused send (${label}): the next hook event re-sends hello + state + the queue, no timer needed`, async () => {
    let up = false; const bodies = [];
    const h = makeHost({ fetch: async (u, i) => { bodies.push(i.body); return up ? { ok: true, status: 204 } : fail(); } });
    deadClock(h);
    await h.fire('session.start', EVENTS['session.start']); await settle();
    await h.fire('turn.start', EVENTS['turn.start']); await settle();
    const tries = bodies.length;
    assert.ok(tries >= 1);
    h.advance(200);    // inside the 1 s floor: an event does not retry yet
    await h.fire('tool.call', EVENTS['tool.call:Bash']); await settle();
    assert.equal(bodies.length, tries, 'no retry storm');
    up = true;
    h.advance(1000);
    bodies.length = 0;
    await h.fire('tool.call', EVENTS['tool.call:Read']); await settle();
    const sent = bodies.join('').split('\n').filter(Boolean).map((l) => JSON.parse(l));
    assert.equal(sent[0].event, 'hello');
    assert.deepEqual([sent[1].event, sent[1].state], ['state', 'working']);
    assert.deepEqual(sent.filter((m) => m.event === 'tool' && !m.resume).map((m) => m.tool), ['Bash', 'Read'], 'queued lines kept, in order');
    assert.equal(sent.filter((m) => m.event === 'hello').length, 1);
  });
}

test('a 409 after the session was known: answered in the same pump, hello first, nothing lost', async () => {
  let known = true; const seen = [];
  const h = makeHost({ fetch: async (u, i) => {
    const ev = i.body.split('\n').filter(Boolean).map((l) => JSON.parse(l).event);
    seen.push(ev);
    if (ev[0] === 'hello') known = true;
    return known ? { ok: true, status: 204 } : { ok: false, status: 409 };
  } });
  deadClock(h);
  await h.fire('session.start', EVENTS['session.start']); await settle();
  known = false;   // the collector restarted
  await h.fire('turn.start', EVENTS['turn.start']); await settle();
  assert.deepEqual(seen, [['hello', 'state', 'context', 'rate_limit'], ['state'], ['hello', 'state', 'context', 'rate_limit']]);
});

test('a tool call is in flight until next(e) settles: tool with call, then tool_done with the same call', async () => {
  const h = makeHost();
  deadClock(h);
  await h.fire('session.start', EVENTS['session.start']); await settle();
  const d = deferred();
  const firing = h.fire('tool.call', EVENTS['tool.call:Bash'], () => d.p);
  await settle();
  let tools = h.msgs().filter((m) => m.event === 'tool' || m.event === 'tool_done');
  assert.deepEqual(tools.map((m) => [m.event, m.tool, m.call]), [['tool', 'Bash', 1]], 'started, not finished');
  const result = { ok: 'the result' };
  d.resolve(result);
  const [r] = await firing;
  assert.equal(r, result, 'next(e) result handed back unchanged');
  await settle();
  tools = h.msgs().filter((m) => m.event === 'tool' || m.event === 'tool_done');
  assert.deepEqual(tools.map((m) => [m.event, m.call]), [['tool', 1], ['tool_done', 1]]);
  assert.deepEqual(Object.keys(tools[1]).sort(), ['call', 'event', 'session', 'v']);
});

test('a tool call whose next(e) rejects still finishes, and the rejection is unchanged', async () => {
  const h = makeHost();
  deadClock(h);
  const err = new Error('tool failed');
  await assert.rejects(h.fire('tool.call', EVENTS['tool.call:Bash'], async () => { throw err; }), (e) => e === err);
  await settle();
  assert.deepEqual(h.msgs().filter((m) => m.event.startsWith('tool')).map((m) => m.event), ['tool', 'tool_done']);
});

test('parallel calls get distinct numbers and finish independently', async () => {
  const h = makeHost();
  deadClock(h);
  const a = deferred(), b = deferred();
  const fa = h.fire('tool.call', EVENTS['tool.call:Bash'], () => a.p);
  const fb = h.fire('tool.call', EVENTS['tool.call:Read'], () => b.p);
  await settle();
  b.resolve({}); await fb; await settle();
  a.resolve({}); await fa; await settle();
  const t = h.msgs().filter((m) => m.event.startsWith('tool')).map((m) => m.event + ':' + m.call + (m.tool ? ':' + m.tool : ''));
  assert.deepEqual(t, ['tool:1:Bash', 'tool:2:Read', 'tool_done:2', 'tool_done:1']);
});

test('a resend while a call runs re-registers it as resume (not a new call); after it finishes it is not resent', async () => {
  let known = true; const reqs = [];
  const h = makeHost({ fetch: async (u, i) => {
    const objs = i.body.split('\n').filter(Boolean).map((l) => JSON.parse(l));
    reqs.push(objs);
    if (objs[0].event === 'hello') known = true;
    return known ? { ok: true, status: 204 } : { ok: false, status: 409 };
  } });
  deadClock(h);
  await h.fire('turn.start', EVENTS['turn.start']); await settle();
  const d = deferred();
  const firing = h.fire('tool.call', EVENTS['tool.call:Bash'], () => d.p);
  await settle();
  known = false; reqs.length = 0;
  h.advance(5000);
  await h.fire('session.measure', EVENTS['session.measure']); await settle();
  const resent = reqs.flat();
  const resumed = resent.find((m) => m.event === 'tool' && m.resume === true);
  assert.ok(resumed, 'running call re-sent');
  assert.deepEqual([resumed.tool, resumed.call], ['Bash', 1]);
  d.resolve({}); await firing; await settle();
  known = false; reqs.length = 0;
  await h.fire('session.measure', EVENTS['session.measure']); await settle();
  assert.ok(!reqs.flat().some((m) => m.resume), 'finished calls are not resent');
});

test('a subagent call carries subagent + call on tool and on tool_done; it ends with the row', async () => {
  const h = makeHost({ agents: [{ id: 'a1', type: 'Explore', description: 'Scan', status: 'running' }] });
  deadClock(h);
  await h.fire('classic.SubagentStart', EVENTS['classic.SubagentStart']); await settle();
  const d = deferred();
  const firing = h.fire('tool.call', EVENTS['tool.call:sub'], () => d.p);
  await settle();
  d.resolve({}); await firing; await settle();
  const t = h.msgs().filter((m) => m.event.startsWith('tool'));
  assert.deepEqual(t.map((m) => [m.event, m.subagent, m.call]), [['tool', 'a1', 1], ['tool_done', 'a1', 1]]);
  // a call whose subagent row ended meanwhile sends no tool_done (the collector already dropped the row)
  const d2 = deferred();
  const f2 = h.fire('tool.call', EVENTS['tool.call:sub'], () => d2.p);
  await settle();
  await h.fire('classic.SubagentStop', EVENTS['classic.SubagentStop']); await settle();
  d2.resolve({}); await f2; await settle();
  assert.equal(h.msgs().filter((m) => m.event === 'tool_done').length, 1);
});

test('the main loop going idle forgets its calls; v1.3 tool lines carry no content (v1.4 adds only the category)', async () => {
  let known = true; const reqs = [];
  const h = makeHost({ fetch: async (u, i) => {
    const objs = i.body.split('\n').filter(Boolean).map((l) => JSON.parse(l));
    reqs.push(objs);
    if (objs[0].event === 'hello') known = true;
    return known ? { ok: true, status: 204 } : { ok: false, status: 409 };
  } });
  deadClock(h);
  const d = deferred();
  h.fire('tool.call', EVENTS['tool.call:Bash'], () => d.p);
  await settle();
  await h.fire('turn.complete', EVENTS['turn.complete']); await settle();
  known = false; reqs.length = 0;
  await h.fire('turn.start', EVENTS['turn.start']); await settle();
  assert.ok(!reqs.flat().some((m) => m.resume), 'no call is resumed after the turn ended');
  d.resolve({}); await settle();
  for (const m of h.msgs().filter((x) => x.event.startsWith('tool'))) {
    for (const k of Object.keys(m)) assert.ok(['v', 'event', 'session', 'tool', 'subagent', 'call', 'resume', 'activity'].includes(k), k);
  }
  assert.ok(!h.rawBodies().join('').includes(CANARY));
  assert.ok(!h.rawBodies().join('').includes('tool_use_id'));
  assert.ok(!h.rawBodies().join('').includes('"u1"'), 'the engine call id is never sent');
});
