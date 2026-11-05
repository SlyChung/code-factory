import test from 'node:test';
import assert from 'node:assert/strict';
import { makeHost, EVENTS } from './_host.js';
import { startServer, nodeFetch, sleep, until } from './_server.js';
import { Transport, chunkLines, MAX_LINES } from '../lib/transport.js';
import * as M from '../lib/messages.js';

const mk = (srv, extra = {}) => makeHost({ realTimers: true, env: { FACTORY_MONITOR_SOCKET: srv.sock }, fetch: nodeFetch, ...extra });

test('(f) a real Unix socket server receives the exact expected lines in order (session on every line)', async () => {
  const srv = await startServer();
  try {
    const h = mk(srv);
    const step = async (n, e, want) => { await h.fire(n, e); await until(() => srv.got.length >= want); };
    await step('session.start', EVENTS['session.start'], 4);   // hello + idle + the limit + the weekly rate limit, nothing else needed
    await step('turn.start', EVENTS['turn.start'], 5);
    await step('tool.call', EVENTS['tool.call:Bash'], 7);
    await step('tool.call', EVENTS['tool.call:TodoWrite'], 10);
    await step('classic.SubagentStart', EVENTS['classic.SubagentStart'], 11);
    await step('classic.SubagentStop', EVENTS['classic.SubagentStop'], 12);
    await step('session.end', EVENTS['session.end'], 13);
    const m = srv.got.map((l) => JSON.parse(l));
    const s = m[0].session;
    assert.match(s, /^[0-9a-f]{24}$/);
    assert.deepEqual(m, [
      { v: 1, event: 'hello', session: s, agent: 'pipeworks', model: 'Opus', start: true },   // v1.4: a real start
      { v: 1, event: 'state', session: s, state: 'idle' },
      { v: 1, event: 'context', session: s, tokens: { input: 0, output: 0, cache_read: 0, cache_write: 0 }, context_limit: 160000, context_limit_kind: 'compaction' },
      { v: 1, event: 'rate_limit', session: s, window: 'seven_day', pct: 9 },
      { v: 1, event: 'state', session: s, state: 'working' },
      { v: 1, event: 'tool', session: s, tool: 'Bash', call: 1, activity: 'other' },   // v1.4: its category
      { v: 1, event: 'tool_done', session: s, call: 1 },
      { v: 1, event: 'tool', session: s, tool: 'TodoWrite', call: 2, activity: 'other' },
      { v: 1, event: 'task', session: s, title: 'Write parser', done: 1, total: 3 },
      { v: 1, event: 'tool_done', session: s, call: 2 },
      { v: 1, event: 'subagent_start', session: s, subagent: 'a1', name: 'Explore' },
      { v: 1, event: 'subagent_stop', session: s, subagent: 'a1' },
      { v: 1, event: 'bye', session: s },
    ]);
    assert.ok(srv.statuses.every((c) => c === 204));
    assert.ok(!srv.got.join('').includes('CANARY_SECRET'));
  } finally { srv.close(); }
});

test('(f) collector absent is silent; appearing later it gets hello first', async () => {
  const srv = await startServer(); const sock = srv.sock; srv.close();
  const h = makeHost({ realTimers: true, env: { FACTORY_MONITOR_SOCKET: sock }, fetch: nodeFetch });
  const [r] = await h.fire('turn.start', EVENTS['turn.start'], async (x) => x);
  assert.equal(r, EVENTS['turn.start']);
  await sleep(200);
  const srv2 = await startServer();
  // reuse the path the mod already has: restart a server on the same socket path
  srv2.close();
  const http = await import('node:http'); const fs = await import('node:fs'); const path = await import('node:path');
  fs.mkdirSync(path.dirname(sock), { recursive: true });
  const got = [];
  const server = http.createServer((req, res) => { let b = ''; req.on('data', (d) => { b += d; }); req.on('end', () => { got.push(...b.split('\n').filter(Boolean)); res.writeHead(204); res.end(); }); });
  await new Promise((rr) => server.listen(sock, rr));
  try {
    await until(() => got.length >= 2, 4000);
    assert.equal(JSON.parse(got[0]).event, 'hello');
    assert.equal(JSON.parse(got[1]).state, 'working');
  } finally { server.close(); fs.rmSync(path.dirname(sock), { recursive: true, force: true }); }
});

test('409 need hello (collector restarted): hello + current state/task/context lead the next request', async () => {
  const srv = await startServer();
  try {
    const h = mk(srv);
    const step = async (n, e) => { await h.fire(n, e); await sleep(150); };
    await step('turn.start', EVENTS['turn.start']);
    await step('tool.call', EVENTS['tool.call:TodoWrite']);
    await step('session.measure', EVENTS['session.measure']);
    srv.got.length = 0; srv.statuses.length = 0;
    srv.forget(); // collector restart: it no longer knows the session
    await step('tool.call', EVENTS['tool.call:Bash']);
    await until(() => srv.got.length >= 7);
    const m = srv.got.map((l) => JSON.parse(l)).filter((x) => !x.resume);
    assert.deepEqual(srv.statuses.slice(0, 2), [409, 204]);
    assert.deepEqual(m.map((x) => x.event), ['hello', 'state', 'task', 'context', 'rate_limit', 'tool', 'tool_done']);
    assert.deepEqual([m[4].window, m[4].pct], ['seven_day', 9], 'the weekly rate limit is re-sent too');
    assert.equal(m[1].state, 'working');
    assert.equal(m[2].title, 'Write parser');
    assert.equal(m[3].context_pct, 31);   // 50 000 / the 160 000 compaction window
    assert.equal(m[5].tool, 'Bash'); // the line that provoked the 409 is not lost
  } finally { srv.close(); }
});

test('other 4xx drops the batch (no resend, no spin); 5xx keeps the queue and backs off', async () => {
  const srv = await startServer();
  try {
    const h = mk(srv);
    await h.fire('turn.start', EVENTS['turn.start']); await until(() => srv.got.length >= 2);
    srv.forceStatus = 400; srv.statuses.length = 0;
    await h.fire('tool.call', EVENTS['tool.call:Bash']); await sleep(300);
    const tried = srv.statuses.length;   // tool + tool_done: one or two requests, each refused once
    assert.ok(tried >= 1 && tried <= 2 && srv.statuses.every((c) => c === 400), String(srv.statuses));
    await sleep(1200);
    assert.equal(srv.statuses.length, tried); // not resent
    srv.forceStatus = 503; srv.statuses.length = 0;
    await h.fire('tool.call', EVENTS['tool.call:Read']); await sleep(300);
    assert.equal(srv.statuses.length, 1); // backing off (1 s), not hammering
    srv.forceStatus = null; srv.got.length = 0;
    await until(() => srv.got.length >= 3, 4000);
    const ev = srv.got.map((l) => JSON.parse(l).event);
    assert.deepEqual(ev.slice(0, 2), ['hello', 'state']); // re-hello after the failure
    assert.ok(ev.includes('tool'));
  } finally { srv.close(); }
});

test('batches split at 200 lines and 64 KB; the reference server accepts every part', async () => {
  const srv = await startServer();
  try {
    const lines = Array.from({ length: 450 }, (_, i) => M.encodeLine({ ...M.tool(`T${i}`), session: 's1' }));
    assert.deepEqual(chunkLines(lines).map((c) => c.length), [MAX_LINES, MAX_LINES, 50]);
    const big = Array.from({ length: 100 }, () => M.encodeLine({ ...M.task('x'.repeat(80), 1, 2), session: 's1' }));
    const bytes = chunkLines(big.concat(big, big, big, big, big, big, big, big, big, big, big), 10000, 1000).map((c) => c.join('').length);
    assert.ok(bytes.every((n) => n <= 1000));
    const timers = [];
    const t = new Transport({
      fetch: nodeFetch, after: (ms, fn) => setTimeout(fn, ms), maxQueue: 1000, socketPath: srv.sock,
      snapshot: () => [M.encodeLine({ ...M.hello('vault', 'Opus'), session: 's1' }), M.encodeLine({ ...M.state('idle'), session: 's1' })],
    });
    lines.forEach((l) => t.queue.push(l));
    await t.flush();
    assert.equal(srv.requests.length, 3);
    assert.deepEqual(srv.requests.map((r) => r.length), [200, 200, 52]); // snapshot (2) leads the first part
    assert.equal(srv.got.length, 452);
    assert.deepEqual(srv.statuses, [204, 204, 204]);
    void timers;
  } finally { srv.close(); }
});

test('reference server enforces its limits (413 oversize/too many lines, 400 junk, 409 unknown session)', async () => {
  const srv = await startServer();
  try {
    const post = (body, headers = { 'content-type': 'application/x-ndjson' }) => nodeFetch('http://factory-monitor/v1/events', { method: 'POST', headers, body, socketPath: srv.sock });
    const l = (o) => JSON.stringify({ v: 1, session: 's', ...o }) + '\n';
    assert.equal((await post(l({ event: 'ping' }))).status, 409);
    assert.equal((await post(l({ event: 'hello', agent: 'vault' }) + l({ event: 'ping' }))).status, 204);
    assert.equal((await post(l({ event: 'ping' }))).status, 204);
    assert.equal((await post(l({ event: 'ping' }).repeat(201))).status, 413);
    assert.equal((await post('x'.repeat(70000))).status, 413);
    assert.equal((await post('not json\n')).status, 400);
    assert.equal((await post(l({ event: 'tool', tool: 'x'.repeat(5000) }))).status, 400);
    assert.equal((await post(l({ event: 'ping', command: 'rm' }))).status, 400);
  } finally { srv.close(); }
});

test('(g) an oversize task title is truncated on the wire; no line exceeds 4096 bytes', async () => {
  const srv = await startServer();
  try {
    const h = mk(srv);
    const big = { tool: 'TodoWrite', tool_use_id: 'u', todos: [{ content: 'x\u0000\n'.repeat(5000), status: 'in_progress', activeForm: 'a' }] };
    await h.fire('tool.call', big);
    await until(() => srv.got.some((l) => l.includes('"task"')));
    const task = srv.got.map((l) => JSON.parse(l)).find((m) => m.event === 'task');
    assert.ok(Array.from(task.title).length <= 80);
    assert.ok(!/[\u0000-\u001f]/.test(task.title));
    for (const l of srv.got) assert.ok(Buffer.byteLength(l + '\n') <= 4096);
  } finally { srv.close(); }
});
