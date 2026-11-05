// Subagents as live rows (protocol v1.2): tagged tool/task/context, own tokens, removal rules, and the data rule.
import test from 'node:test';
import assert from 'node:assert/strict';
import { makeHost, EVENTS, CANARY } from './_host.js';
import { STATUS_EVERY_MS } from '../lib/controller.js';

const A = { id: 'a1', description: 'Scan the inbox for receipts', type: 'Explore', status: 'running', parentId: undefined };
const B = { id: 'b2', description: 'Relabel   skipped\nthreads', type: 'general-purpose', status: 'running' };
const usage = (i, o, cr = 0, cc = 0) => ({ input_tokens: i, output_tokens: o, cache_read_input_tokens: cr, cache_creation_input_tokens: cc, model: 'm' });
const sa = (id) => ({ hook_event_name: 'SubagentStart', agent_id: id, agent_type: 'Explore', cwd: CANARY });
const so = (id) => ({ hook_event_name: 'SubagentStop', agent_id: id, agent_type: 'Explore', last_assistant_message: CANARY, agent_transcript_path: CANARY });

async function step(h, name, e, next) { await h.fire(name, e, next); await h.pump(); }
const ofSub = (h, id) => h.msgs().filter((m) => m.subagent === id);

test('subagent_start carries the description from $.agent.list(), cleaned and at most 80 characters', async () => {
  const long = { ...B, description: 'x'.repeat(200) };
  const h = makeHost({ agents: [A, long] });
  await step(h, 'turn.start', EVENTS['turn.start']);
  await step(h, 'classic.SubagentStart', sa('a1'));
  await step(h, 'classic.SubagentStart', sa('b2'));
  const starts = h.msgs().filter((m) => m.event === 'subagent_start');
  assert.equal(starts.length, 2);
  assert.deepEqual(starts[0], { v: 1, event: 'subagent_start', session: starts[0].session, subagent: 'a1', name: 'Explore', task: 'Scan the inbox for receipts' });
  assert.equal(Array.from(starts[1].task).length, 80);
  const h2 = makeHost({ agents: [B] });
  await step(h2, 'classic.SubagentStart', sa('b2'));
  assert.equal(h2.msgs().find((m) => m.event === 'subagent_start').task, 'Relabel skipped threads', 'whitespace collapsed');
});

test('a subagent whose description cannot be read still gets a row, without task', async () => {
  const h = makeHost();   // empty agent list
  await step(h, 'classic.SubagentStart', sa('zz'));
  const s = h.msgs().find((m) => m.event === 'subagent_start');
  assert.equal(s.subagent, 'zz');
  assert.equal('task' in s, false);
  const broken = makeHost(); broken.$.agent.list = async () => { throw new Error('boom'); };
  await step(broken, 'classic.SubagentStart', sa('zz'));
  assert.equal(broken.msgs().filter((m) => m.event === 'subagent_start').length, 1);
});

test('tool, task and context from a subagent are tagged and never reach the parent', async () => {
  const h = makeHost({ agents: [A] });
  await step(h, 'turn.start', EVENTS['turn.start']);
  await step(h, 'classic.SubagentStart', sa('a1'));
  await step(h, 'session.measure', EVENTS['session.measure']);   // window 200000
  await step(h, 'tool.call', { tool: 'Grep', tool_use_id: 'u', pattern: CANARY, agentId: 'a1' });
  await step(h, 'tool.call', { tool: 'TodoWrite', tool_use_id: 'u', agentId: 'a1',
    todos: [{ content: 'Read inbox', status: 'in_progress' }, { content: 'Write summary', status: 'pending' }] });
  await step(h, 'turn.step', EVENTS['turn.step:sub'], async () => ({ usage: usage(1000, 50, 3000, 0), answer: CANARY, toolUses: [{ input: CANARY }] }));
  await step(h, 'turn.complete', { turnId: 't2', agentId: 'a1', usage: usage(1000, 50, 3000, 0), answer: CANARY });
  await step(h, 'tool.call', EVENTS['tool.call:Bash']);          // the parent's own
  await step(h, 'turn.complete', EVENTS['turn.complete']);       // the parent's own: 100 in, 20 out, 30 + 5 cache

  const m = h.msgs();
  assert.deepEqual(m.filter((x) => x.event === 'tool' && !x.subagent).map((x) => x.tool), ['Bash']);
  assert.deepEqual(m.filter((x) => x.event === 'tool' && x.subagent === 'a1').map((x) => x.tool), ['Grep', 'TodoWrite']);
  const t = m.find((x) => x.event === 'task' && x.subagent === 'a1');
  assert.deepEqual([t.title, t.done, t.total], ['Read inbox', 0, 2]);
  assert.equal(m.filter((x) => x.event === 'task' && !x.subagent).length, 0, 'no task on the parent');
  const subCtx = m.filter((x) => x.event === 'context' && x.subagent === 'a1');
  assert.deepEqual(subCtx.at(-1).tokens, { input: 1000, output: 50, cache_read: 3000, cache_write: 0 }, 'summed once: the step counted, turn.complete not added again');
  assert.equal(subCtx.at(-1).context_pct, 3);            // 4000 / the 160 000 compaction window (2.5, rounded)
  assert.deepEqual([subCtx.at(-1).context_tokens, subCtx.at(-1).context_limit, subCtx.at(-1).context_limit_kind], [4000, 160000, 'compaction']);
  const parentCtx = m.filter((x) => x.event === 'context' && !x.subagent).at(-1);
  assert.deepEqual(parentCtx.tokens, { input: 100, output: 20, cache_read: 30, cache_write: 5 }, "the parent's tokens exclude its subagent's");
});

test('turn.complete alone (no step seen) counts the subagent turn once', async () => {
  const h = makeHost({ agents: [A] });
  await step(h, 'classic.SubagentStart', sa('a1'));
  await step(h, 'turn.complete', { turnId: 't2', agentId: 'a1', usage: usage(100, 10) });
  await step(h, 'turn.complete', { turnId: 't3', agentId: 'a1', usage: usage(100, 10) });
  assert.deepEqual(ofSub(h, 'a1').filter((x) => x.event === 'context').at(-1).tokens, { input: 200, output: 20, cache_read: 0, cache_write: 0 });
  assert.equal(h.msgs().filter((x) => x.event === 'context' && !x.subagent).length, 0);
});

// v1.4: a main-loop step is no longer ignored (its usage is counted per request, test/usage.test.js); the hook still
// returns the result and its chunks untouched, and nothing of the answer leaves.
test('turn.step: a main-loop step returns the result and chunks untouched and sends nothing of the answer', async () => {
  const h = makeHost({ agents: [A] });
  const result = { usage: usage(5, 5), answer: CANARY };
  const [r] = await h.fire('turn.step', { turnId: 't1', index: 0, model: 'm', messageCount: 1 }, async () => result);
  assert.equal(r, result);
  await h.pump();
  assert.ok(!JSON.stringify(h.msgs()).includes(CANARY));
});

test('an agent id that $.agent.list() does not name (engine fork) is never sent', async () => {
  const h = makeHost({ agents: [A] });
  await step(h, 'turn.start', EVENTS['turn.start']);
  await step(h, 'tool.call', { tool: 'Read', tool_use_id: 'u', file_path: `/x/${CANARY}`, agentId: 'fork-1' });
  await step(h, 'turn.complete', { turnId: 't', agentId: 'fork-1', usage: usage(9, 9) });
  assert.equal(h.msgs().filter((x) => x.subagent || x.event.startsWith('subagent')).length, 0);
  assert.equal(h.msgs().filter((x) => x.event === 'tool').length, 0, 'and not the parent either');
});

test('a tagged event for an unseen id that the list names starts the row first', async () => {
  const h = makeHost({ agents: [A] });
  await step(h, 'tool.call', { tool: 'Grep', tool_use_id: 'u', agentId: 'a1' });
  const m = h.msgs();
  const i = m.findIndex((x) => x.event === 'subagent_start' && x.subagent === 'a1');
  const j = m.findIndex((x) => x.event === 'tool' && x.subagent === 'a1');
  assert.ok(i >= 0 && j > i);
  await step(h, 'classic.SubagentStart', sa('a1'));
  assert.equal(h.msgs().filter((x) => x.event === 'subagent_start').length, 1, 'SubagentStart afterwards is not a second row');
});

test('a subagent nested under another subagent is sent flat: its own id, no parent field', async () => {
  const child = { id: 'c3', description: 'Grandchild', type: 'Explore', status: 'running', parentId: 'a1' };
  const h = makeHost({ agents: [A, child] });
  await step(h, 'classic.SubagentStart', sa('a1'));
  await step(h, 'classic.SubagentStart', sa('c3'));
  await step(h, 'tool.call', { tool: 'Read', tool_use_id: 'u', agentId: 'c3' });
  for (const m of h.msgs().filter((x) => x.event.startsWith('subagent') || x.subagent)) {
    assert.ok(!('parent' in m) && !('parentId' in m));
  }
  assert.equal(ofSub(h, 'c3').filter((x) => x.event === 'tool').length, 1);
});

test('removal: SubagentStop, and a completed / failed / killed status', async () => {
  const h = makeHost({ agents: [A, B, { id: 'c3', description: 'C', type: 'Explore', status: 'running' }, { id: 'd4', description: 'D', type: 'Explore', status: 'running' }] });
  for (const id of ['a1', 'b2', 'c3', 'd4']) await step(h, 'classic.SubagentStart', sa(id));
  assert.equal(h.msgs().filter((x) => x.event === 'subagent_stop').length, 0);
  await step(h, 'classic.SubagentStop', so('a1'));
  h.setAgents([{ ...A, status: 'completed' }, { ...B, status: 'failed' }, { id: 'c3', description: 'C', type: 'Explore', status: 'killed' }, { id: 'd4', description: 'D', type: 'Explore', status: 'running' }]);
  h.advance(STATUS_EVERY_MS + 1);
  await step(h, 'tool.call', EVENTS['tool.call:Bash']);   // any event runs the status pass
  const stops = h.msgs().filter((x) => x.event === 'subagent_stop').map((x) => x.subagent).sort();
  assert.deepEqual(stops, ['a1', 'b2', 'c3'], 'each stopped once; d4 (running) stays');
  h.advance(STATUS_EVERY_MS + 1);
  await step(h, 'tool.call', EVENTS['tool.call:Read']);
  assert.equal(h.msgs().filter((x) => x.event === 'subagent_stop').length, 3, 'never twice');
});

test('an interrupted subagent (killed) is removed right after its turn ends, without waiting for another event', async () => {
  const h = makeHost({ agents: [A, B] });
  await step(h, 'classic.SubagentStart', sa('a1'));
  await step(h, 'classic.SubagentStart', sa('b2'));
  h.setAgents([{ ...A, status: 'killed' }, B]);
  await step(h, 'turn.complete', { turnId: 't', agentId: 'a1', isAborted: true, reason: 'aborted' });
  assert.deepEqual(h.msgs().filter((x) => x.event === 'subagent_stop').map((x) => x.subagent), ['a1']);
  assert.equal(h.msgs().filter((x) => x.event === 'subagent_stop' && x.subagent === 'b2').length, 0);
});

test('late events from a removed subagent do not bring the row back', async () => {
  const h = makeHost({ agents: [A] });
  await step(h, 'classic.SubagentStart', sa('a1'));
  await step(h, 'classic.SubagentStop', so('a1'));
  await step(h, 'tool.call', { tool: 'Read', tool_use_id: 'u', agentId: 'a1' });
  assert.equal(h.msgs().filter((x) => x.event === 'subagent_start').length, 1);
  assert.equal(ofSub(h, 'a1').filter((x) => x.event === 'tool').length, 0);
});

test('a 409 re-announces the live subagents with their task and usage; stopped ones are not', async () => {
  let known = true;
  const seen = [];
  const h = makeHost({ agents: [A, B], fetch: async (u, i) => {
    seen.push(i.body.split('\n').filter(Boolean).map((l) => JSON.parse(l)));
    return known ? { ok: true, status: 204 } : { ok: false, status: 409 };
  } });
  await step(h, 'turn.start', EVENTS['turn.start']);
  await step(h, 'classic.SubagentStart', sa('a1'));
  await step(h, 'classic.SubagentStart', sa('b2'));
  await step(h, 'turn.complete', { turnId: 't', agentId: 'a1', usage: usage(10, 2) });
  await step(h, 'classic.SubagentStop', so('b2'));
  known = false;
  await step(h, 'tool.call', EVENTS['tool.call:Bash']);
  known = true;
  await h.pump(6);
  const resend = seen.find((b) => b[0].event === 'hello' && seen.indexOf(b) > 0);
  assert.ok(resend, 'hello was resent');
  const kinds = resend.map((x) => `${x.event}:${x.subagent || ''}`);
  assert.ok(kinds.includes('subagent_start:a1'));
  assert.ok(kinds.includes('context:a1'));
  assert.ok(!kinds.includes('subagent_start:b2'));
});

test('DATA RULE: no wire line carries prompt, a description outside subagent_start.task, or any tool argument', async () => {
  const P = 'PROMPT_CANARY', D = 'ARG_DESCRIPTION_CANARY', X = 'ARGUMENT_CANARY', R = 'RESULT_CANARY';
  const h = makeHost({ agents: [A] });
  await step(h, 'turn.start', { text: P, turnId: 't1' });
  // the parent's Agent call: prompt, description, subagent_type, run_in_background are arguments
  await step(h, 'tool.call', { tool: 'Agent', tool_use_id: 'u0', prompt: P, description: D, subagent_type: X, run_in_background: true });
  await step(h, 'classic.SubagentStart', sa('a1'));
  await step(h, 'tool.call', { tool: 'Bash', tool_use_id: 'u1', command: X, description: D, agentId: 'a1' });
  await step(h, 'tool.call', { tool: 'Edit', tool_use_id: 'u2', file_path: `/x/${X}`, old_string: X, new_string: X, agentId: 'a1' });
  await step(h, 'tool.call', { tool: 'Grep', tool_use_id: 'u3', pattern: X, path: `/x/${X}`, agentId: 'a1' });
  await step(h, 'tool.call', { tool: 'TaskCreate', tool_use_id: 'u4', subject: 'Count receipts', description: D, activeForm: X, agentId: 'a1' },
    async () => ({ result: { task: { id: '7', subject: 'Count receipts', description: R } }, output: R }));
  await step(h, 'turn.step', EVENTS['turn.step:sub'], async () => ({ usage: usage(10, 1), answer: R, toolUses: [{ id: 'q', name: 'Bash', input: { command: X } }], stopReason: 'tool_use' }));
  await step(h, 'turn.complete', { turnId: 't2', agentId: 'a1', answer: R, text: R, usage: usage(10, 1) });
  await step(h, 'classic.SubagentStop', so('a1'));
  const lines = h.msgs();
  assert.ok(lines.some((m) => m.event === 'subagent_start' && m.task === A.description), 'the list description is the one allowed');
  for (const m of lines) {
    assert.ok(!('prompt' in m), `${m.event} has no prompt`);
    assert.ok(!('description' in m), `${m.event} has no description key`);
    if (m.event !== 'subagent_start') assert.ok(!('task' in m), `${m.event} has no task key`);
    const text = JSON.stringify(m);
    for (const secret of [P, D, X, R, CANARY]) assert.ok(!text.includes(secret), `${m.event} leaks ${secret}`);
  }
  // the only place the list description appears on the wire is subagent_start.task
  const withDesc = lines.filter((m) => JSON.stringify(m).includes(A.description));
  assert.ok(withDesc.length > 0 && withDesc.every((m) => m.event === 'subagent_start'));
  // the only free text besides it is a todo/task title the harness itself shows
  assert.ok(lines.filter((m) => m.event === 'task').every((m) => m.title === 'Count receipts'));
});
