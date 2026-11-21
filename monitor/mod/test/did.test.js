// v17.9 (K3): the smallest count that tells a wake-up that did something from one that did nothing. A tool call is
// marked `did: true` when it writes a file outside handled/, sends a letter, or commits; a read, and filing a letter to
// handled/, are nothing. Only the flag is sent: never the path, the command or any argument.
import test from 'node:test';
import assert from 'node:assert/strict';
import { makeHost, CANARY } from './_host.js';
import { didSomething } from '../lib/activity.js';
import { validate } from '../lib/messages.js';

const settle = async (n = 12) => { for (let i = 0; i < n; i++) await new Promise((r) => setImmediate(r)); };

test('which calls did something', () => {
  const cases = [
    [{ tool: 'Write', path: '/mail/keeper/2026-11-21-builders-reply.md' }, true, 'a reply sent as a file'],
    [{ tool: 'SendMessage' }, true, 'a message sent'],
    [{ tool: 'mcp__mailroom__send_letter' }, true, 'a letter sent through the mailroom'],
    [{ tool: 'Edit', path: '/repo/src/app.py' }, true, 'a file written'],
    [{ tool: 'Bash', command: 'git commit -qm "x"' }, true, 'a commit'],
    [{ tool: 'Bash', command: 'cd /repo && git -C /repo commit -m y' }, true, 'a commit after cd'],
    [{ tool: 'Read', path: '/mail/builders/a.md' }, false, 'a read'],
    [{ tool: 'Grep' }, false, 'a search'],
    [{ tool: 'Bash', command: 'mv /mail/builders/a.md /mail/builders/handled/' }, false, 'a letter filed'],
    [{ tool: 'mcp__mailroom__handled' }, false, 'a letter filed through the mailroom'],
    [{ tool: 'Write', path: '/mail/builders/handled/a.md' }, false, 'a write into handled/'],
    [{ tool: 'Bash', command: 'git status && git log -1' }, false, 'git that changes nothing'],
  ];
  for (const [x, want, why] of cases) assert.equal(didSomething(x), want, why);
});

test('the wire carries `did: true` and nothing else of the call', async () => {
  const h = makeHost();
  await h.fire('session.start', { cwd: '/x', surface: 'terminal', isInteractive: true }); await settle();
  await h.fire('tool.call', { tool: 'Edit', tool_use_id: 'u9', file_path: `/x/${CANARY}.py`, old_string: CANARY }); await settle();
  await h.fire('tool.call', { tool: 'Read', tool_use_id: 'u8', file_path: `/x/${CANARY}.py` }); await settle();
  const tools = h.msgs().filter((m) => m.event === 'tool');
  assert.deepEqual(tools.map((m) => m.did), [true, undefined]);
  assert.ok(!JSON.stringify(h.msgs()).includes(CANARY), 'no path, no argument');
});

test('the whitelist takes did: true only', () => {
  const base = { v: 1, event: 'tool', session: 's1', tool: 'Edit' };
  assert.equal(validate({ ...base, did: true }).did, true);
  assert.equal(validate({ ...base, did: false }), null);
  assert.equal(validate({ ...base, did: 'yes' }), null);
});
