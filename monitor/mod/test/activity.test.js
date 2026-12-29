// v15 K2: inside the session, each tool call maps to one fixed category (tool.activity), from the tool and where it
// lands; the folders come from FACTORY_ACTIVITY_PATHS (factory-up, from factory.toml). Only the category leaves.
import test from 'node:test';
import assert from 'node:assert/strict';
import { makeHost, EVENTS, CANARY, ROOT } from './_host.js';
import { validate, ACTIVITIES } from '../lib/messages.js';
import { classify, parseMap } from '../lib/activity.js';

const settle = async (n = 12) => { for (let i = 0; i < n; i++) await new Promise((r) => setImmediate(r)); };
const KIT = '/srv/kit';
const MAP = { type: 'trade', dir: `${ROOT}/pipeworks`, kit: KIT, mail: `${ROOT}/mail`, runs: `${ROOT}/mail/runs`,
  vault: `${ROOT}/vault`, repos: [`${ROOT}/pipeworks/store`], rules: [`${ROOT}/pipeworks/CLAUDE.md`, `${ROOT}/vault/_roots/pipeworks.md`] };
const env = (map = MAP) => ({ FACTORY_AGENT: 'pipeworks', FACTORY_ACTIVITY_PATHS: JSON.stringify(map) });
const call = async (h, e) => { await h.fire('tool.call', e); await settle(); };
const acts = (h, sub) => h.msgs().filter((m) => m.event === 'tool' && (sub ? m.subagent === sub : !m.subagent)).map((m) => m.activity);
const R = (p) => ({ tool: 'Read', file_path: p });
const W = (p, tool = 'Edit') => ({ tool, file_path: p, old_string: CANARY, new_string: CANARY });
const B = (command) => ({ tool: 'Bash', command, description: CANARY });

test('each category, from the tool and where it lands', () => {
  const m = parseMap(JSON.stringify(MAP));
  const k = (x) => classify({ tool: x.tool, path: x.file_path || x.path, command: x.command }, m);   // as extract.js hands it
  const c = (x) => k(x).activity;
  const cases = [
    [R(`${ROOT}/mail/pipeworks/2026-11-04-vault-x.md`), 'mail'], [W(`${ROOT}/mail/vault/2026-11-04-pipeworks-x.md`, 'Write'), 'mail'],
    [{ tool: 'SendMessage', to: CANARY, message: CANARY }, 'mail'], [B(`mv ${ROOT}/mail/pipeworks/a.md ${ROOT}/mail/pipeworks/handled/`), 'mail'],
    [R(`${ROOT}/vault/Specs/The Tick Clock.md`), 'spec'], [W(`${ROOT}/vault/Board/Tasks/p1-t2-builders.md`), 'spec'],
    [{ tool: 'Grep', pattern: CANARY, path: `${ROOT}/vault/Specs` }, 'spec'],
    [W(`${ROOT}/pipeworks/store/src/store.py`), 'code'], [W(`${ROOT}/pipeworks/store/lib/x.js`, 'MultiEdit'), 'code'],
    [W(`${ROOT}/pipeworks/store/tests/test_store.py`), 'tests'], [W(`${ROOT}/pipeworks/store/src/store_test.py`, 'Write'), 'tests'],
    [W(`${ROOT}/pipeworks/store/web/app.test.js`), 'tests'],
    [B('python3 -m pytest -q tests/test_store.py'), 'tests'], [B('cd store && pytest -x'), 'tests'], [B('node --test test/*.js'), 'tests'],
    [B('python3 -m unittest discover -s tests'), 'tests'],
    [W(`${ROOT}/mail/runs/2026-11-04-pipeworks-p1-clock2-open.md`, 'Write'), 'setup'], [B('conda env create -f environment.yml'), 'setup'],
    [B('pip install -e .'), 'setup'],
    [R(`${ROOT}/pipeworks/store/src/store.py`), 'orientation'], [{ tool: 'Glob', pattern: '**/*.py' }, 'orientation'],
    [R('/etc/hosts'), 'other'], [B('ls -la'), 'other'], [{ tool: 'TodoWrite', todos: [] }, 'other'], [{ tool: 'Agent', prompt: CANARY }, 'other'],
    [R('relative/path.md'), 'other'],
  ];
  for (const [x, want] of cases) assert.equal(c(x), want, JSON.stringify(x));
  assert.ok(k(R(`${ROOT}/pipeworks/CLAUDE.md`)).rules);
  assert.ok(k(R(`${ROOT}/vault/_roots/pipeworks.md`)).rules);
  assert.ok(k(R(`${KIT}/agents/trade/charter.md`)).rules);
  assert.ok(k(R(`${KIT}/method/foundations.md`)).rules);
  assert.ok(!k(R(`${ROOT}/vault/_roots/parcels.md`)).rules, "another agent's overlay is not this agent's rules");
  assert.ok(!k(W(`${ROOT}/pipeworks/CLAUDE.md`)).rules, 'an edit is never a read of the rules');
  assert.ok(!k(R(`${ROOT}/pipeworks/store2/x.py`)).rules && k(R(`${ROOT}/pipeworks/store2/x.py`)).activity === 'other',
    'a prefix match is a whole folder, not a name that starts the same');
});

test('startup lasts until the first call that is not a read of the agent\'s own rules, once a session', async () => {
  const h = makeHost({ env: env() });
  await h.fire('session.start', EVENTS['session.start']); await settle();
  await call(h, R(`${ROOT}/pipeworks/CLAUDE.md`));
  await call(h, R(`${KIT}/agents/trade/charter.md`));
  await call(h, R(`${ROOT}/vault/_roots/pipeworks.md`));
  await call(h, R(`${ROOT}/mail/pipeworks/2026-11-04-vault-x.md`));      // the first call that is not: startup ends
  await call(h, R(`${ROOT}/pipeworks/CLAUDE.md`));                         // later, the same read is other
  assert.deepEqual(acts(h), ['startup', 'startup', 'startup', 'mail', 'other']);
});

test('the inspector\'s work is review, and a trade\'s review subagent\'s; mail stays mail', async () => {
  const h = makeHost({ env: { ...env({ ...MAP, type: 'inspector' }), FACTORY_AGENT: 'pipeworks' } });
  await call(h, B('ls'));                                                  // ends startup
  await call(h, R(`${ROOT}/pipeworks/store/src/store.py`));
  await call(h, B('python3 -m pytest -q'));
  await call(h, R(`${ROOT}/mail/inspector/x.md`));
  assert.deepEqual(acts(h), ['review', 'review', 'review', 'mail']);
  const A = { id: 'a1', description: 'Check the claim', type: 'review', status: 'running', parentId: undefined };
  const t = makeHost({ env: env(), agents: [A] });
  await call(t, B('ls'));
  await t.fire('classic.SubagentStart', { ...EVENTS['classic.SubagentStart'], agent_type: 'review' }); await settle();
  await call(t, { tool: 'Grep', pattern: CANARY, path: `${ROOT}/pipeworks/store`, agentId: 'a1' });
  await call(t, { tool: 'Read', file_path: `${ROOT}/pipeworks/store/x.py` });
  assert.deepEqual(acts(t, 'a1'), ['review']);
  assert.deepEqual(acts(t), ['other', 'orientation'], "the trade's own reads stay its own");
});

test('no map (or a bad one): every call is still sent, its activity worked out from the tool alone', async () => {
  for (const e of [{ FACTORY_AGENT: 'pipeworks' }, { FACTORY_AGENT: 'pipeworks', FACTORY_ACTIVITY_PATHS: '{not json' },
    { FACTORY_AGENT: 'pipeworks', FACTORY_ACTIVITY_PATHS: JSON.stringify({ mail: 'relative' }) }]) {
    const h = makeHost({ env: e });
    await call(h, B('python3 -m pytest'));
    await call(h, R(`${ROOT}/mail/x.md`));
    assert.deepEqual(acts(h), ['tests', 'other'], JSON.stringify(e));
  }
});

test('only the category leaves: no path, command or argument text on the wire, and the whitelist names the nine', async () => {
  const h = makeHost({ env: env({ ...MAP, repos: [`${ROOT}/pipeworks/${CANARY}`] }) });
  await call(h, W(`${ROOT}/pipeworks/${CANARY}/src/a.py`));
  await call(h, B(`pytest ${CANARY}`));
  assert.ok(!JSON.stringify(h.msgs()).includes(CANARY));
  assert.deepEqual(ACTIVITIES, ['mail', 'spec', 'code', 'tests', 'review', 'setup', 'orientation', 'startup', 'other']);
  const base = { v: 1, event: 'tool', session: 's1', tool: 'Read' };
  assert.equal(validate({ ...base, activity: 'code' }).activity, 'code');
  assert.equal(validate({ ...base, activity: 'rework' }), null, 'rework is the collector\'s, never sent');
  assert.equal(validate({ ...base, activity: CANARY }), null);
  assert.equal(validate(base).activity, undefined, 'v1.3 lines still valid');
});
