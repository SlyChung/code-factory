// Stub host: a fake `$`, a fake `on`, and a manual clock. Not a test file.
import { register } from '../hooks/register.js';

export const ROOT = '/home/u/ELIOT';
export const CANARY = 'CANARY_SECRET';

export function makeHost({
  cwd = `${ROOT}/pipelines/status`, env = {}, model = 'claude-opus-4-1', fetch, realTimers = false,
  pluginRoot = `${ROOT}/monitor/mod`,
} = {}) {
  const calls = [];
  let nowMs = 1000000;
  const timers = [];
  const e0 = { HOME: '/home/u', XDG_RUNTIME_DIR: '/run/user/1000', ...env };
  const defaultFetch = async () => { return { ok: true, status: 200, headers: {}, text: '' }; };
  const doFetch = fetch || defaultFetch;
  const $ = {
    plugin: { name: 'eliot-fleet-monitor', root: pluginRoot },
    env: { get: async (n) => e0[n] },
    session: { cwd: async () => cwd, model: async () => model },
    http: { fetch: async (u, i) => { calls.push({ url: u, ...i }); return doFetch(u, i); } },
    clock: {
      now: async () => nowMs,
      after: (ms, fn) => {
        if (realTimers) { const t = setTimeout(fn, ms); if (ms >= 60000 && t.unref) t.unref(); return t; }
        const t = { ms, fn, ping: ms === 60000, cancel() { this.dead = true; } }; timers.push(t); return t;
      },
    },
  };
  const hooks = [];
  const on = (name, a, b) => { hooks.push({ name, matcher: b ? a : undefined, fn: b || a }); return { catch() { return this; } }; };
  register(on);
  const fire = (name, e, next = async (x) => ({ echoed: x })) => {
    const h = hooks.filter((x) => x.name === name);
    return Promise.all(h.map((x) => x.fn($, e, next)));
  };
  const tick = () => new Promise((r) => setImmediate(r));
  async function pump(rounds = 12) {
    for (let i = 0; i < rounds; i++) {
      await tick();
      const all = timers.splice(0).filter((t) => !t.dead);
      timers.push(...all.filter((t) => t.ping)); // keepalive timers wait for firePings()
      for (const t of all.filter((x) => !x.ping)) await t.fn();
    }
  }
  /** Virtual clock: move time forward (does not fire timers). */
  const advance = (ms) => { nowMs += ms; };
  /** Fire the pending 60 s keepalive timers, then let the flush happen. */
  async function firePings() {
    const p = timers.filter((t) => t.ping && !t.dead);
    for (const t of p) timers.splice(timers.indexOf(t), 1);
    for (const t of p) await t.fn();
    await pump(4);
  }
  const lines = () => calls.flatMap((c) => (c.body || '').split('\n').filter(Boolean));
  const msgs = () => lines().map((l) => JSON.parse(l));
  return { $, hooks, on, fire, pump, advance, firePings, calls, timers, lines, msgs, rawBodies: () => calls.map((c) => c.body || '') };
}

/** Events shaped per the type files, with CANARY in every content field. */
export const EVENTS = {
  'session.start': { cwd: `${ROOT}/pipelines`, surface: 'terminal', isInteractive: true },
  'turn.start': { text: CANARY, turnId: 't1' },
  'tool.call:Bash': { tool: 'Bash', tool_use_id: 'u1', command: CANARY, description: CANARY },
  'tool.call:Read': { tool: 'Read', tool_use_id: 'u2', file_path: `/x/${CANARY}` },
  'tool.call:sub': { tool: 'Grep', tool_use_id: 'u3', pattern: CANARY, agentId: 'a1' },
  'tool.call:TodoWrite': { tool: 'TodoWrite', tool_use_id: 'u4', todos: [
    { content: 'Write parser', status: 'in_progress', activeForm: CANARY },
    { content: 'Add tests', status: 'pending', activeForm: CANARY },
    { content: 'Ship', status: 'completed', activeForm: CANARY }] },
  'turn.complete': { text: CANARY, turnId: 't1', reason: 'answer', isAborted: false,
    usage: { input_tokens: 100, output_tokens: 20, cache_read_input_tokens: 30, cache_creation_input_tokens: 5, model: 'm' } },
  'session.measure': { context: { window: 200000, tokens: 50000, percent: 25 }, rateLimits: [{ kind: 'seven_day', percentUsed: 9 }], cost: { usd: 1 }, changed: ['context'] },
  'classic.PermissionRequest': { hook_event_name: 'PermissionRequest', tool_name: 'Bash', tool_input: { command: CANARY }, cwd: `/x/${CANARY}`, transcript_path: CANARY },
  'classic.Notification': { hook_event_name: 'Notification', message: CANARY, title: CANARY, notification_type: 'permission_prompt', cwd: CANARY },
  'classic.SubagentStart': { hook_event_name: 'SubagentStart', agent_id: 'a1', agent_type: 'Explore', cwd: CANARY },
  'classic.SubagentStop': { hook_event_name: 'SubagentStop', agent_id: 'a1', agent_type: 'Explore', last_assistant_message: CANARY, agent_transcript_path: CANARY, stop_hook_active: false },
  'session.end': { reason: 'prompt_input_exit', sessionId: 's', resume: CANARY },
};
export const hookNameOf = (k) => k.split(':')[0];
