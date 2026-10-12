// Wire protocol v1.3 builders and the whitelist validator. Anything not in SCHEMA is never sent.
// Every line carries `session`; the controller stamps it (builders below omit it).
import { cleanTitle, cleanToolName, cleanLabel } from './sanitize.js';

export const MAX_LINE_BYTES = 4096;
export const SESSION_RE = /^[A-Za-z0-9_-]{1,64}$/;
const STATES = ['working', 'idle', 'waiting'];
const int = (n) => (Number.isFinite(n) && n >= 0 ? Math.floor(n) : 0);

// event -> allowed keys (besides v, event, session)
export const SCHEMA = Object.freeze({
  hello: ['agent', 'model'],
  ping: [],
  state: ['state'],
  tool: ['tool', 'subagent', 'call', 'resume'],
  tool_done: ['call', 'subagent'],
  task: ['title', 'done', 'total', 'subagent'],
  context: ['context_pct', 'tokens', 'subagent'],
  subagent_start: ['subagent', 'name', 'task'],
  subagent_stop: ['subagent'],
  bye: [],
});

export const hello = (agent, model) => ({ v: 1, event: 'hello', agent, ...(model ? { model } : {}) });
export const ping = () => ({ v: 1, event: 'ping' });
export const state = (s) => ({ v: 1, event: 'state', state: s });
// `subagent` (protocol v1.2) is optional on tool, task and context: it routes the event to that subagent's row.
const tag = (id) => (id === undefined ? {} : { subagent: cleanLabel(String(id)) });
// v1.3: `call` is this process's own sequence number for one tool call (never the engine's id), so the collector can
// pair the start with its `tool_done`. `resume: true` marks a call still in flight re-sent after a 409 or a refused send:
// the collector registers it as running and does not count it as a new call.
export const MAX_CALL = 2147483647;
const callOf = (call) => (Number.isInteger(call) && call >= 1 && call <= MAX_CALL ? { call } : {});
export const tool = (name, subagent, call, resume) => ({
  v: 1, event: 'tool', tool: cleanToolName(name), ...tag(subagent), ...callOf(call), ...(resume && callOf(call).call ? { resume: true } : {}),
});
export const toolDone = (call, subagent) => ({ v: 1, event: 'tool_done', ...callOf(call), ...tag(subagent) });
export const task = (title, done, total, subagent) => ({
  v: 1, event: 'task', title: cleanTitle(title), done: int(done), total: int(total), ...tag(subagent),
});
export const context = (pct, input, output, subagent) => ({
  v: 1, event: 'context', context_pct: Math.max(0, Math.min(100, Math.round(pct))),
  tokens: { input: int(input), output: int(output) }, ...tag(subagent),
});
export const subagentStart = (id, name, taskText) => ({
  v: 1, event: 'subagent_start', subagent: cleanLabel(String(id)), name: cleanLabel(name),
  ...(taskText ? { task: cleanTitle(taskText) } : {}),
});
export const subagentStop = (id) => ({ v: 1, event: 'subagent_stop', subagent: cleanLabel(String(id)) });
export const bye = () => ({ v: 1, event: 'bye' });

/** Returns a clean copy containing only allowed keys with valid values, or null. */
export function validate(m) {
  if (!m || typeof m !== 'object' || m.v !== 1) return null;
  const keys = SCHEMA[m.event];
  if (!keys) return null;
  if (typeof m.session !== 'string' || !SESSION_RE.test(m.session)) return null;
  const out = { v: 1, event: m.event, session: m.session };
  for (const k of keys) if (m[k] !== undefined) out[k] = m[k];
  const s = (x, max) => typeof x === 'string' && x.length > 0 && Array.from(x).length <= max;
  // A tag that is present but unusable must not turn a subagent's event into the parent's.
  if (['tool', 'task', 'context', 'tool_done'].includes(m.event) && out.subagent !== undefined && !s(out.subagent, 64)) return null;
  const isCall = (c) => Number.isInteger(c) && c >= 1 && c <= MAX_CALL;
  switch (m.event) {
    case 'hello': if (!s(out.agent, 32)) return null; if (out.model !== undefined && !s(out.model, 32)) delete out.model; break;
    case 'state': if (!STATES.includes(out.state)) return null; break;
    case 'tool':
      if (!s(out.tool, 64)) return null;
      if (out.call !== undefined && !isCall(out.call)) return null;
      if (out.resume !== undefined && (out.resume !== true || out.call === undefined)) return null;
      break;
    case 'tool_done': if (!isCall(out.call)) return null; break;
    case 'task': if (!s(out.title, 80) || !Number.isInteger(out.done) || !Number.isInteger(out.total)) return null; break;
    case 'context': {
      const t = out.tokens;
      if (!Number.isInteger(out.context_pct) || out.context_pct < 0 || out.context_pct > 100) return null;
      if (!t || !Number.isInteger(t.input) || !Number.isInteger(t.output)) return null;
      out.tokens = { input: t.input, output: t.output };
      break;
    }
    case 'subagent_start': if (!s(out.subagent, 64) || !s(out.name, 64)) return null; if (out.task !== undefined && !s(out.task, 80)) delete out.task; break;
    case 'subagent_stop': if (!s(out.subagent, 64)) return null; break;
    default: break;
  }
  return out;
}

/** One NDJSON line (with trailing newline), or null when invalid or over MAX_LINE_BYTES. */
export function encodeLine(m) {
  const v = validate(m);
  if (!v) return null;
  const line = JSON.stringify(v) + '\n';
  return new TextEncoder().encode(line).length > MAX_LINE_BYTES ? null : line;
}
