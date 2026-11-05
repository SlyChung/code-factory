// v15 review: hello.start (protocol v1.4). The hello the plugin owes for a session's real start carries `start: true`
// until the collector accepts one; a hello re-sent after a 409 or a refused send (the collector restarted, or forgot the
// session) carries none, so a collector restart is never counted as a session start.
import test from 'node:test';
import assert from 'node:assert/strict';
import { makeHost, EVENTS } from './_host.js';
import * as M from '../lib/messages.js';

const settle = async (n = 12) => { for (let i = 0; i < n; i++) await new Promise((r) => setImmediate(r)); };
const hellos = (bodies) => bodies.join('').split('\n').filter(Boolean).map((l) => JSON.parse(l)).filter((m) => m.event === 'hello');

test('the session-start hello says start; the hello re-sent after a 409 does not', async () => {
  let known = false; const bodies = [];
  const h = makeHost({ fetch: async (u, i) => {
    bodies.push(i.body);
    if (i.body.startsWith('{"v":1,"event":"hello"') || i.body.includes('"event":"hello"')) known = true;
    return known ? { ok: true, status: 204 } : { ok: false, status: 409 };
  } });
  h.$.clock.after = () => ({ cancel() {} });
  await h.fire('session.start', EVENTS['session.start']); await settle();
  assert.deepEqual(hellos(bodies).map((m) => m.start), [true]);
  known = false; bodies.length = 0;                       // the collector restarts: it no longer knows the session
  h.advance(2000);
  await h.fire('tool.call', EVENTS['tool.call:Read']); await settle();
  const again = hellos(bodies);
  assert.ok(again.length >= 1, 'hello re-sent after the 409');
  assert.ok(again.every((m) => m.start === undefined), 'a re-learned session is no start');
});

test('a start hello the collector never took is still owed: the first one accepted says start', async () => {
  let up = false; const bodies = [];
  const h = makeHost({ fetch: async (u, i) => { if (up) bodies.push(i.body); return up ? { ok: true, status: 204 } : { ok: false, status: 503 }; } });
  h.$.clock.after = () => ({ cancel() {} });
  await h.fire('session.start', EVENTS['session.start']); await settle();
  up = true; h.advance(2000);
  await h.fire('turn.start', EVENTS['turn.start']); await settle();
  assert.deepEqual(hellos(bodies).map((m) => m.start), [true]);
});

test('a plugin that never saw the session start sends no start', async () => {
  const bodies = [];
  const h = makeHost({ fetch: async (u, i) => { bodies.push(i.body); return { ok: true, status: 204 }; } });
  await h.fire('turn.start', EVENTS['turn.start']); await settle();
  assert.ok(hellos(bodies).length === 1 && hellos(bodies)[0].start === undefined);
});

test('the whitelist: start is true or absent', () => {
  assert.deepEqual(M.hello('vault', 'Opus', true), { v: 1, event: 'hello', agent: 'vault', model: 'Opus', start: true });
  assert.deepEqual(M.hello('vault', 'Opus', false), { v: 1, event: 'hello', agent: 'vault', model: 'Opus' });
  const line = (o) => JSON.parse(M.encodeLine({ ...o, session: 's1' }));
  assert.equal(line({ v: 1, event: 'hello', agent: 'vault', start: 'yes' }).start, undefined);
  assert.equal(line({ v: 1, event: 'hello', agent: 'vault', start: true }).start, true);
});
