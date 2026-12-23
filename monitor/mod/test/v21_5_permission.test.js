// v21.5: a subagent's permission prompt draws the session as waiting; `loop` says what the main loop itself is, which a
// trade is told of its places by. The main loop's own prompt carries none.
import test from 'node:test';
import assert from 'node:assert/strict';
import { makeHost, EVENTS } from './_host.js';
import * as M from '../lib/messages.js';

const sa = (id) => ({ hook_event_name: 'SubagentStart', agent_id: id, agent_type: 'Explore' });
const ask = (id) => ({ ...EVENTS['classic.PermissionRequest'], ...(id ? { agent_id: id } : {}) });
const states = (h) => h.msgs().filter((m) => m.event === 'state').map((m) => (m.loop ? `${m.state}/${m.loop}` : m.state));
async function step(h, name, e, next) { await h.fire(name, e, next); await h.pump(); }
async function working() {
  const h = makeHost();
  await step(h, 'session.start', EVENTS['session.start']);
  await step(h, 'turn.start', EVENTS['turn.start']);
  await step(h, 'classic.SubagentStart', sa('a1'));
  return h;
}
async function atItsPrompt() { const h = await working(); await step(h, 'turn.complete', EVENTS['turn.complete']); return h; }

for (const id of ['a1', undefined]) {
  test(`its turn over, a subagent asks (${id ? 'named' : 'not named'}): waiting, its own loop idle`, async () => {
    const h = await atItsPrompt();
    await step(h, 'classic.PermissionRequest', ask(id));
    await step(h, 'classic.Notification', { ...EVENTS['classic.Notification'], notification_type: 'permission_prompt' });
    assert.deepEqual(states(h).slice(-2), ['idle', 'waiting/idle']);
  });
}

test('denied: idle again, not working', async () => {
  const h = await atItsPrompt();
  await step(h, 'classic.PermissionRequest', ask('a1'));
  await step(h, 'classic.PermissionDenied', { agent_id: 'a1' });
  assert.deepEqual(states(h).slice(-2), ['waiting/idle', 'idle']);
});

test('asked while the main loop works, its turn then ends: idle, whether or not the call it approved still runs', async () => {
  const h = await working();
  await step(h, 'classic.PermissionRequest', ask('a1'));
  await step(h, 'turn.complete', EVENTS['turn.complete']);
  assert.deepEqual(states(h).slice(-2), ['waiting/working', 'idle']);
});

test("the main loop's own prompt says nothing of its own loop", async () => {
  const h = await working();
  await step(h, 'classic.PermissionRequest', ask());
  await step(h, 'classic.PermissionDenied', {});
  assert.deepEqual(states(h).slice(-2), ['waiting', 'working']);
  await step(h, 'classic.PermissionRequest', ask('a1'));
  await step(h, 'classic.PermissionRequest', ask());
  assert.deepEqual(states(h).slice(-2), ['waiting/working', 'waiting']);
});

test('a loop that is no state, or with no wait, never goes on the wire', () => {
  assert.deepEqual(M.state('idle', 'working'), { v: 1, event: 'state', state: 'idle' });
  assert.deepEqual(M.state('waiting', 'secret'), { v: 1, event: 'state', state: 'waiting' });
});

test("a subagent's turn that starts, its own loop idle, does not make that loop work", async () => {
  const h = await atItsPrompt();
  await step(h, 'turn.start', { ...EVENTS['turn.start'], agentId: 'a1' });
  assert.equal(states(h).at(-1), 'idle');
  await step(h, 'turn.start', EVENTS['turn.start']);
  assert.equal(states(h).at(-1), 'working');
});
