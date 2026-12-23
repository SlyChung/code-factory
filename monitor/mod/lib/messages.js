// Wire protocol v1.4 builders and the whitelist validator. Anything not in SCHEMA is never sent.
// Every line carries `session`; the controller stamps it (builders below omit it).
import { cleanTitle, cleanToolName, cleanLabel } from './sanitize.js';

export const MAX_LINE_BYTES = 4096;
export const SESSION_RE = /^[A-Za-z0-9_-]{1,64}$/;
const STATES = ['working', 'idle', 'waiting'];
const int = (n) => (Number.isFinite(n) && n >= 0 ? Math.floor(n) : 0);

// event -> allowed keys (besides v, event, session)
export const SCHEMA = Object.freeze({
  hello: ['agent', 'model', 'start'],
  ping: [],
  state: ['state', 'loop'],
  tool: ['tool', 'subagent', 'call', 'resume', 'activity', 'did'],
  tool_done: ['call', 'subagent'],
  task: ['title', 'done', 'total', 'subagent'],
  context: ['context_pct', 'tokens', 'subagent', 'context_tokens', 'context_limit', 'context_limit_kind', 'no_usage'],
  subagent_start: ['subagent', 'name', 'task'],
  subagent_stop: ['subagent'],
  rate_limit: ['window', 'pct', 'resets_at'],
  bye: [],
});

// v1.4 (v15 review): `start: true` marks the hello owed for a session's real start (sent until the collector accepts
// one); a hello re-sent after a 409 or a refused send has none, so a collector restart is never a session start.
export const hello = (agent, model, start) => ({ v: 1, event: 'hello', agent, ...(model ? { model } : {}), ...(start === true ? { start: true } : {}) });
export const ping = () => ({ v: 1, event: 'ping' });
// v21.5: `loop`, only with `waiting`, when the prompt is a subagent's: what the main loop itself is, idle or working
export const state = (s, loop) => ({ v: 1, event: 'state', state: s, ...(s === 'waiting' && ['idle', 'working'].includes(loop) ? { loop } : {}) });
// `subagent` (protocol v1.2) is optional on tool, task and context: it routes the event to that subagent's row.
const tag = (id) => (id === undefined ? {} : { subagent: cleanLabel(String(id)) });
// v1.3: `call` is this process's own sequence number for one tool call (never the engine's id), so the collector can
// pair the start with its `tool_done`. `resume: true` marks a call still in flight re-sent after a 409 or a refused send:
// the collector registers it as running and does not count it as a new call.
export const MAX_CALL = 2147483647;
// v1.4 (v15 K2): what a call was spent on, one of these; worked out in the session (lib/activity.js and the
// controller). `rework` is the collector's own and never sent.
export const ACTIVITIES = Object.freeze(['mail', 'spec', 'code', 'tests', 'review', 'setup', 'orientation', 'startup', 'other']);
const callOf = (call) => (Number.isInteger(call) && call >= 1 && call <= MAX_CALL ? { call } : {});
// v17.9 (K3): `did: true` when the call wrote a file outside handled/, sent a letter or committed (lib/activity.js)
export const tool = (name, subagent, call, resume, activity, did) => ({
  v: 1, event: 'tool', tool: cleanToolName(name), ...tag(subagent), ...callOf(call), ...(resume && callOf(call).call ? { resume: true } : {}),
  ...(ACTIVITIES.includes(activity) ? { activity } : {}), ...(did === true ? { did: true } : {}),
});
export const toolDone = (call, subagent) => ({ v: 1, event: 'tool_done', ...callOf(call), ...tag(subagent) });
export const task = (title, done, total, subagent) => ({
  v: 1, event: 'task', title: cleanTitle(title), done: int(done), total: int(total), ...tag(subagent),
});
// v1.3: `win` = {tokens, limit, kind}: the live window's input tokens and the limit they are measured against, with
// `kind` 'compaction' (the session's compaction window) or 'window' (the model's context window). context_pct may then
// be absent (tokens not known yet: the page shows "— / 400k").
export const LIMIT_KINDS = ['compaction', 'window'];
export const MAX_TOKENS = 100000000;
// v17.8 (K1): a session's running totals (input, output, cache_read, cache_write) are bounded as the collector bounds
// them, 10^12; MAX_TOKENS stays the live window's bound (context_tokens, context_limit). The vault, the orchestrator and
// the inspector passed 10^8 cache reads in a day, and their whole context line was dropped.
export const MAX_TOTAL = 1000000000000;
const tok = (n) => (Number.isFinite(n) && n >= 0 ? Math.min(MAX_TOKENS, Math.floor(n)) : undefined);
// v1.4: `cache` = {cacheRead, cacheWrite}: the session's cache reads and writes, sent apart from `input` (which v1.3
// folded them into) as tokens.cache_read and tokens.cache_write.
// v16.7 (K2): `noUsage`, the session's requests that reported no usage, sent as no_usage when there are any.
export const context = (pct, input, output, subagent, win, cache, noUsage) => {
  const w = win || {};
  const c = cache ? { cache_read: int(cache.cacheRead), cache_write: int(cache.cacheWrite) } : {};
  const limit = tok(w.limit) || undefined;
  const tokens = tok(w.tokens);
  return {
    v: 1, event: 'context',
    ...(Number.isFinite(pct) ? { context_pct: Math.max(0, Math.min(100, Math.round(pct))) } : {}),
    tokens: { input: int(input), output: int(output), ...c }, ...tag(subagent),
    ...(tokens !== undefined ? { context_tokens: tokens } : {}),
    ...(limit && LIMIT_KINDS.includes(w.kind) ? { context_limit: limit, context_limit_kind: w.kind } : {}),
    ...(noUsage > 0 ? { no_usage: int(noUsage) } : {}),
  };
};
export const subagentStart = (id, name, taskText) => ({
  v: 1, event: 'subagent_start', subagent: cleanLabel(String(id)), name: cleanLabel(name),
  ...(taskText ? { task: cleanTitle(taskText) } : {}),
});
export const subagentStop = (id) => ({ v: 1, event: 'subagent_stop', subagent: cleanLabel(String(id)) });
export const bye = () => ({ v: 1, event: 'bye' });
// v1.3: the account's weekly usage as the engine reports it (rateLimits seven_day): percent used (one decimal) and the
// reset time. Nothing else of the rate limits is sent.
export const ISO_RE = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d{1,9})?)?(Z|[+-]\d{2}:?\d{2})$/;
export const rateLimit = (pct, resetsAt) => ({
  v: 1, event: 'rate_limit', window: 'seven_day', pct: Math.round(Math.max(0, Math.min(100, pct)) * 10) / 10,
  ...(typeof resetsAt === 'string' && ISO_RE.test(resetsAt) && resetsAt.length <= 40 ? { resets_at: resetsAt } : {}),
});

/** Returns a clean copy containing only allowed keys with valid values, or null. */
export function validate(m) {
  if (!m || typeof m !== 'object' || m.v !== 1) return null;
  const keys = SCHEMA[m.event];
  if (!keys) return null;
  if (typeof m.session !== 'string' || !SESSION_RE.test(m.session)) return null;
  const out = { v: 1, event: m.event, session: m.session };
  for (const k of keys) if (m[k] !== undefined) out[k] = m[k];
  // v17.8 (K1): the session's lines this whitelist refused so far, on any event; a bad count is dropped, never the line
  if (Number.isInteger(m.dropped) && m.dropped >= 1 && m.dropped <= MAX_CALL) out.dropped = m.dropped;
  const s = (x, max) => typeof x === 'string' && x.length > 0 && Array.from(x).length <= max;
  // A tag that is present but unusable must not turn a subagent's event into the parent's.
  if (['tool', 'task', 'context', 'tool_done'].includes(m.event) && out.subagent !== undefined && !s(out.subagent, 64)) return null;
  const isCall = (c) => Number.isInteger(c) && c >= 1 && c <= MAX_CALL;
  switch (m.event) {
    case 'hello':
      if (!s(out.agent, 32)) return null;
      if (out.model !== undefined && !s(out.model, 32)) delete out.model;
      if (out.start !== undefined && out.start !== true) delete out.start;
      break;
    case 'state':
      if (!STATES.includes(out.state)) return null;
      if (out.loop !== undefined && !(out.state === 'waiting' && ['idle', 'working'].includes(out.loop))) delete out.loop;
      break;
    case 'tool':
      if (!s(out.tool, 64)) return null;
      if (out.call !== undefined && !isCall(out.call)) return null;
      if (out.resume !== undefined && (out.resume !== true || out.call === undefined)) return null;
      if (out.activity !== undefined && !ACTIVITIES.includes(out.activity)) return null;
      if (out.did !== undefined && out.did !== true) return null;
      break;
    case 'tool_done': if (!isCall(out.call)) return null; break;
    case 'task': if (!s(out.title, 80) || !Number.isInteger(out.done) || !Number.isInteger(out.total)) return null; break;
    case 'context': {
      const t = out.tokens;
      const n = (x, lo) => Number.isInteger(x) && x >= lo && x <= MAX_TOKENS;
      if (out.context_tokens !== undefined && !n(out.context_tokens, 0)) return null;
      if (out.context_limit !== undefined && (!n(out.context_limit, 1) || !LIMIT_KINDS.includes(out.context_limit_kind))) return null;
      if (out.context_limit_kind !== undefined && out.context_limit === undefined) return null;
      if (out.context_pct === undefined && out.context_limit === undefined) return null;   // nothing to say
      if (out.context_pct !== undefined && (!Number.isInteger(out.context_pct) || out.context_pct < 0 || out.context_pct > 100)) return null;
      const total = (x) => Number.isInteger(x) && x >= 0 && x <= MAX_TOTAL;
      if (!t || !total(t.input) || !total(t.output)) return null;
      // v1.4: cache_read and cache_write, optional counts; any other key in tokens is dropped
      for (const k of ['cache_read', 'cache_write']) if (t[k] !== undefined && !total(t[k])) return null;
      if (out.no_usage !== undefined && !n(out.no_usage, 0)) return null;   // v16.7 (K2)
      out.tokens = { input: t.input, output: t.output,
        ...(t.cache_read !== undefined ? { cache_read: t.cache_read } : {}), ...(t.cache_write !== undefined ? { cache_write: t.cache_write } : {}) };
      break;
    }
    case 'subagent_start': if (!s(out.subagent, 64) || !s(out.name, 64)) return null; if (out.task !== undefined && !s(out.task, 80)) delete out.task; break;
    case 'subagent_stop': if (!s(out.subagent, 64)) return null; break;
    case 'rate_limit':
      if (out.window !== 'seven_day' || typeof out.pct !== 'number' || !Number.isFinite(out.pct) || out.pct < 0 || out.pct > 100) return null;
      if (out.resets_at !== undefined && !(typeof out.resets_at === 'string' && out.resets_at.length <= 40 && ISO_RE.test(out.resets_at))) return null;
      break;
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
