// The ONLY place an event object is read. Each function copies a fixed set of non-content fields
// into a small plain object; the controller never sees `e`. Arguments, paths, commands, prompt
// text, responses and tool results are not copied (the single exception is the todo/task item
// text, which is the title the harness itself shows).
import { classify, didSomething } from './activity.js';

const str = (x) => (typeof x === 'string' ? x : undefined);
const num = (x) => (typeof x === 'number' && Number.isFinite(x) ? x : 0);

// v15 (K2): `map` is the parsed FACTORY_ACTIVITY_PATHS (lib/activity.js), or null. The call's path and command are
// compared here and dropped: only the category (`activity`), whether it read the agent's own rules (`rules`) and the
// agent's type leave this function.
export function fromToolCall(e, call, map) {
  const out = { tool: str(e && e.tool), agentId: str(e && e.agentId), call: Number.isInteger(call) ? call : undefined };
  const path = str(e && e.file_path) || str(e && e.path) || str(e && e.notebook_path);
  const c = classify({ tool: out.tool, path, command: str(e && e.command) }, map);
  out.activity = c.activity; out.rules = c.rules; out.agentType = map ? map.type : undefined;
  out.did = didSomething({ tool: out.tool, path, command: str(e && e.command) });    // v17.9 (K3): the flag only
  if (out.tool === 'TodoWrite' && Array.isArray(e.todos)) {
    out.todos = e.todos.map((t) => ({ content: str(t && t.content), status: str(t && t.status) }));
  } else if (out.tool === 'TaskCreate') {
    out.subject = str(e.subject);
  } else if (out.tool === 'TaskUpdate') {
    out.taskId = str(e.taskId); out.subject = str(e.subject); out.status = str(e.status);
  }
  return out;
}
export const fromTaskCreateResult = (r, e) => {
  const t = r && r.result && r.result.task;
  return t ? { id: str(t.id), subject: str(t.subject), agentId: str(e && e.agentId) } : null;
};
// v1.4: the uncached input, the output, and the cache reads and writes apart (v1.3 folded the cache into input).
const usageOf = (u) => ({
  input: u ? num(u.input_tokens) : 0,
  output: u ? num(u.output_tokens) : 0,
  cacheRead: u ? num(u.cache_read_input_tokens) : 0,
  cacheWrite: u ? num(u.cache_creation_input_tokens) : 0,
});
export const fromTurnStart = (e) => ({ agentId: str(e && e.agentId) });   // v21.5: whose turn
export const fromTurnComplete = (e) => ({ agentId: str(e && e.agentId), ...usageOf(e && e.usage) });
const pos = (x) => (typeof x === 'number' && Number.isFinite(x) && x >= 0 ? x : undefined);
export const fromMeasure = (e) => ({
  percent: e && e.context && typeof e.context.percent === 'number' ? e.context.percent : undefined,
  window: e && e.context && typeof e.context.window === 'number' ? e.context.window : undefined,
  // v1.3: the input tokens of the live window's last response (absent on a fresh or just-compacted window)
  tokens: e && e.context ? pos(e.context.tokens) : undefined,
  sevenDay: sevenDayOf(e && e.rateLimits),
});
// v1.3: the account's weekly rate-limit window, from session.measure / $.session.usage() `rateLimits`. Only the entry
// whose kind is 'seven_day' is read, and only its percentUsed and resetsAt (five_hour and spend limits are not sent).
const ISO_RE = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d{1,9})?)?(Z|[+-]\d{2}:?\d{2})$/;
export function sevenDayOf(list) {
  if (!Array.isArray(list)) return undefined;
  const r = list.find((x) => x && x.kind === 'seven_day');
  if (!r || typeof r.percentUsed !== 'number' || !Number.isFinite(r.percentUsed)) return undefined;
  const resetsAt = typeof r.resetsAt === 'string' && r.resetsAt.length <= 40 && ISO_RE.test(r.resetsAt) ? r.resetsAt : undefined;
  return { pct: r.percentUsed, resetsAt };
}
// v1.3: $.session.usage({ breakdown: 'summary' }) -> the compaction window. Only two fields of the breakdown are read:
// `rawMaxTokens` (the window measured against: the model's limit, or a smaller compaction window) and
// `autocompactSource` (`auto` = the model's own limit; anything else names a compaction window). Its categories,
// memory files, tools, agents, skills and grid are never read.
const SOURCES = ['env', 'settings', 'clientdata', 'experiment', 'model-default', 'unknown-model', 'auto'];
export const fromUsage = (u) => {
  const c = u && u.context;
  const b = c && c.breakdown;
  return {
    window: c ? pos(c.window) : undefined,
    raw: b ? pos(b.rawMaxTokens) : undefined,
    source: b && SOURCES.includes(b.autocompactSource) ? b.autocompactSource : undefined,
    sevenDay: sevenDayOf(u && u.rateLimits),
  };
};
// turn.step: the step INPUT's agentId and the RESULT's usage counts only. The result's `answer`, `toolUses`
// and `serverToolUses` (text and arguments) are never read.
// v16.7 (K2): hasUsage, so a request that reported none is counted as such, never as a request of zero tokens
export const fromStep = (e, r) => ({ agentId: str(e && e.agentId), hasUsage: !!(r && r.usage), ...usageOf(r && r.usage) });
export const fromNotification = (e) => ({ type: str(e && e.notification_type) });
export const fromSubagent = (e) => ({ id: str(e && e.agent_id), type: str(e && e.agent_type) });
export const fromPermission = (e) => ({ agentId: str(e && e.agent_id) });   // v21.5: whose prompt; no word of what for
export const fromSessionEnd = (e) => ({ reason: str(e && e.reason) });
