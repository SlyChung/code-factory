import test from 'node:test';
import assert from 'node:assert/strict';
import { resolveAgent, resolveSocketPath, rootFromPluginRoot, modelLabel, STEM } from '../lib/names.js';
import { clean, cleanTitle } from '../lib/sanitize.js';
import * as M from '../lib/messages.js';
import { BoundedQueue } from '../lib/queue.js';
import { backoffMs } from '../lib/backoff.js';
import { StateMachine } from '../lib/state.js';
import { TaskTracker } from '../lib/tasks.js';

const R = '/h/Toyworks';
test('agent name: env wins when a stem, ignored when not', () => {
  assert.equal(resolveAgent({ envAgent: 'sandpit', cwd: `${R}/vault`, root: R }), 'sandpit');
  for (const bad of ['Bogus', '9lives', 'a-b', 'a.b', '../vault', '', 'x'.repeat(65), 42, null]) {
    assert.equal(resolveAgent({ envAgent: bad, cwd: `${R}/vault/x`, root: R }), 'vault', String(bad));
  }
  assert.equal(resolveAgent({ envAgent: 'x'.repeat(64), cwd: `${R}/vault`, root: R }), 'x'.repeat(64));
});
test('agent name: first component, daemons/<x>; the kit, non-stems and outside are null', () => {
  assert.equal(resolveAgent({ cwd: `${R}/pipeworks/status`, root: R }), 'pipeworks');
  assert.equal(resolveAgent({ cwd: `${R}/daemons/trove/src`, root: R }), 'trove');
  // a stem off the roster is sent; the collector drops it (tests/test_collector_ingest.py)
  assert.equal(resolveAgent({ cwd: `${R}/daemons/nope`, root: R }), 'nope');
  assert.equal(resolveAgent({ cwd: `${R}/daemons`, root: R }), null);
  assert.equal(resolveAgent({ cwd: `${R}/Docs/x`, root: R }), null);
  assert.equal(resolveAgent({ cwd: `${R}/monitor/mod`, root: R }), null);
  assert.equal(resolveAgent({ cwd: R, root: R }), null);
  assert.equal(resolveAgent({ cwd: '/elsewhere/vault', root: R }), null);
  assert.equal(resolveAgent({ cwd: `${R}x/vault`, root: R }), null);
  for (const a of ['vault', 'orchestrator', 'inspector', 'pipeworks', 'parcels', 'graph']) {
    assert.ok(STEM.test(a));
    assert.equal(resolveAgent({ cwd: `${R}/${a}`, root: R }), a);
  }
});
test('root from plugin dir; socket path precedence and length cap; model label', () => {
  assert.equal(rootFromPluginRoot('/a/Toyworks/monitor/mod'), '/a/Toyworks');
  assert.equal(rootFromPluginRoot('/elsewhere/mod'), null);
  assert.equal(resolveSocketPath({ envSocket: '/s.sock', xdgRuntimeDir: '/run/u', home: '/h' }), '/s.sock');
  assert.equal(resolveSocketPath({ xdgRuntimeDir: '/run/u', home: '/h' }), '/run/u/factory-monitor/mod.sock');
  assert.equal(resolveSocketPath({ home: '/h' }), '/h/.local/state/factory-monitor/mod.sock');
  assert.equal(resolveSocketPath({}), null);
  assert.equal(resolveSocketPath({ envSocket: '/' + 'a'.repeat(120) }), null);
  assert.equal(modelLabel('claude-opus-4-1'), 'Opus');
  assert.equal(modelLabel('weird'), null);
});
test('sanitise: control chars stripped, 80 code points', () => {
  assert.equal(clean('a\u0000b\nc\u009fd e', 80), 'a b c d e');
  assert.equal(Array.from(cleanTitle('😀'.repeat(200))).length, 80);
});
test('messages: only allowed keys survive validation; bad values rejected', () => {
  const v = M.validate({ v: 1, event: 'tool', session: 's-1', tool: 'Bash', command: 'x', extra: 1 });
  assert.deepEqual(v, { v: 1, event: 'tool', session: 's-1', tool: 'Bash' });
  assert.equal(M.validate({ v: 1, event: 'state', state: 'sleeping' }), null);
  assert.equal(M.validate({ v: 2, event: 'bye' }), null);
  assert.equal(M.validate({ v: 1, event: 'nope' }), null);
  assert.equal(M.validate({ ...M.context(150, 1, 2), session: 's' }).context_pct, 100);
  assert.equal(M.validate({ ...M.tool('x'.repeat(200)), session: 's' }).tool.length, 64);
});
test('messages: lines never exceed 4096 bytes; oversize title is truncated', () => {
  const line = M.encodeLine({ ...M.task('😀'.repeat(5000), 1, 2), session: 's' });
  assert.ok(line.endsWith('\n'));
  assert.ok(new TextEncoder().encode(line).length <= M.MAX_LINE_BYTES);
  assert.equal(Array.from(JSON.parse(line).title).length, 80);
  // a hand-built oversize message is refused, not sent
  assert.equal(M.encodeLine({ v: 1, event: 'hello', agent: 'a'.repeat(5000), session: 's' }), null);
});
test('bounded queue drops oldest', () => {
  const q = new BoundedQueue(3);
  [1, 2, 3, 4, 5].forEach((x) => q.push(x));
  assert.deepEqual(q.drain(), [3, 4, 5]);
  assert.equal(q.dropped, 2);
});
test('backoff schedule doubles and caps at 30 s', () => {
  assert.deepEqual([0, 1, 2, 3, 4, 5, 6, 40].map(backoffMs), [1000, 2000, 4000, 8000, 16000, 30000, 30000, 30000]);
});
test('state machine reports changes only', () => {
  const s = new StateMachine();
  assert.equal(s.set('idle'), null);
  assert.equal(s.set('working'), 'working');
  assert.equal(s.set('working'), null);
  assert.equal(s.set('bogus'), null);
});
test('task tracker: in_progress title, counts, none when empty', () => {
  const t = new TaskTracker();
  assert.equal(t.snapshot(), null);
  t.setTodos([{ content: 'a', status: 'completed' }, { content: 'b', status: 'in_progress' }, { content: 'c', status: 'pending' }]);
  assert.deepEqual(t.snapshot(), { title: 'b', done: 1, total: 3 });
  t.create('9', 'new'); t.update('9', { status: 'deleted' });
  assert.equal(t.snapshot().total, 3);
});

test('session id is mandatory on every event and must match [A-Za-z0-9_-]{1,64}', () => {
  for (const m of [M.hello('vault', 'Opus'), M.ping(), M.state('idle'), M.tool('Bash'), M.task('t', 1, 2), M.context(5, 1, 2), M.subagentStart('a', 'n'), M.subagentStop('a'), M.bye()]) {
    assert.equal(M.validate(m), null, `${m.event} without session`);
    assert.equal(M.validate({ ...m, session: 'a b' }), null);
    assert.equal(M.validate({ ...m, session: 'x'.repeat(65) }), null);
    assert.equal(M.validate({ ...m, session: 'ok_-9' }).session, 'ok_-9');
  }
  assert.deepEqual(M.validate({ ...M.ping(), session: 's', state: 'idle' }), { v: 1, event: 'ping', session: 's' });
});
