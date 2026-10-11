// The ONLY place an event object is read. Each function copies a fixed set of non-content fields
// into a small plain object; the controller never sees `e`. Arguments, paths, commands, prompt
// text, responses and tool results are not copied (the single exception is the todo/task item
// text, which is the title the harness itself shows).
const str = (x) => (typeof x === 'string' ? x : undefined);
const num = (x) => (typeof x === 'number' && Number.isFinite(x) ? x : 0);

export function fromToolCall(e) {
  const out = { tool: str(e && e.tool), agentId: str(e && e.agentId) };
  if (out.tool === 'TodoWrite' && Array.isArray(e.todos)) {
    out.todos = e.todos.map((t) => ({ content: str(t && t.content), status: str(t && t.status) }));
  } else if (out.tool === 'TaskCreate') {
    out.subject = str(e.subject);
  } else if (out.tool === 'TaskUpdate') {
    out.taskId = str(e.taskId); out.subject = str(e.subject); out.status = str(e.status);
  }
  return out;
}
export const fromTaskCreateResult = (r) => {
  const t = r && r.result && r.result.task;
  return t ? { id: str(t.id), subject: str(t.subject) } : null;
};
export const fromTurnComplete = (e) => {
  const u = e && e.usage;
  return {
    agentId: str(e && e.agentId),
    input: u ? num(u.input_tokens) + num(u.cache_read_input_tokens) + num(u.cache_creation_input_tokens) : 0,
    output: u ? num(u.output_tokens) : 0,
  };
};
export const fromMeasure = (e) => ({
  percent: e && e.context && typeof e.context.percent === 'number' ? e.context.percent : undefined,
});
export const fromNotification = (e) => ({ type: str(e && e.notification_type) });
export const fromSubagent = (e) => ({ id: str(e && e.agent_id), type: str(e && e.agent_type) });
export const fromSessionEnd = (e) => ({ reason: str(e && e.reason) });
