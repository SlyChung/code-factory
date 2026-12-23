// Fleet-monitor mod. Hooks: tool.call, turn.start, turn.complete, session.start, session.end,
// session.measure, turn.step (a passthrough that reads usage counts of a subagent's loop only), classic.PermissionRequest, classic.PermissionDenied, classic.Notification,
// classic.SubagentStart, classic.SubagentStop. It never hooks tool.check, never answers, rewrites,
// delays or throws: every hook hands a content-free summary to the controller and returns next(e).
// Constraints from `claude plugin validate`: each hook is a literal function; `$` is only passed to
// top-level functions of this file; env names are string literals. So every use of `$` lives here,
// in io(), and lib/ never sees `$`.
import { Controller } from '../lib/controller.js';
import * as X from '../lib/extract.js';
import { parseMap } from '../lib/activity.js';

let ctl = null;
let calls = 0;   // tool calls started in this module load
let map;         // v15 (K2): FACTORY_ACTIVITY_PATHS, parsed once (null when absent or unusable)

function io($) {
  return {
    agentEnv: () => $.env.get('FACTORY_AGENT'),
    socketEnv: () => $.env.get('FACTORY_MONITOR_SOCKET'),
    xdgRuntimeDir: () => $.env.get('XDG_RUNTIME_DIR'),
    home: () => $.env.get('HOME'),
    cwd: () => $.session.cwd(),
    agentList: () => $.agent.list(),
    model: () => $.session.model(),
    usage: (args) => $.session.usage(args),
    pluginRoot: () => $.plugin.root,
    fetch: (url, init) => $.http.fetch(url, init),
    after: (ms, fn) => $.clock.after(ms, fn),
    now: () => $.clock.now(),
  };
}

// Copy only fixed fields (lib/extract.js, via `pick`) and hand them over; never throws.
function note($, kind, pick) {
  try { ctl.dispatch(io($), kind, pick()); } catch { /* never affect the session */ }
}

export const register = (on) => {
  ctl = new Controller();
  calls = 0;
  map = undefined;

  // A tool call is in flight from here until next(e) settles (v1.3 `tool` with `call`, then `tool_done`). The call number
  // is this module's own counter; the engine's tool_use_id is never read. next(e)'s result, or its rejection, is
  // handed back unchanged.
  on('tool.call', async ($, e, next) => {
    const call = ++calls;
    if (map === undefined) {
      try { map = parseMap(await $.env.get('FACTORY_ACTIVITY_PATHS')); } catch { map = null; }
    }
    note($, 'tool.call', () => X.fromToolCall(e, call, map));
    try {
      const r = await next(e);
      if (e && e.tool === 'TaskCreate') note($, 'task.created', () => X.fromTaskCreateResult(r, e));
      return r;
    } finally {
      note($, 'tool.done', () => ({ call }));
    }
  });
  on('session.start', ($, e, next) => { note($, 'session.start', () => ({})); return next(e); });
  on('session.end', ($, e, next) => { note($, 'session.end', () => X.fromSessionEnd(e)); return next(e); });
  on('turn.start', ($, e, next) => { note($, 'turn.start', () => X.fromTurnStart(e)); return next(e); });
  on('turn.complete', ($, e, next) => { note($, 'turn.complete', () => X.fromTurnComplete(e)); return next(e); });
  // The one streaming hook: it forwards every chunk and the result untouched and reads only the step's usage counts
  // (v1.4: the main loop's steps too, so its tokens arrive per request).
  on('turn.step', async function* ($, e, next) {
    const r = yield* next(e);
    note($, 'turn.step', () => X.fromStep(e, r));
    return r;
  });
  on('session.measure', ($, e, next) => { note($, 'session.measure', () => X.fromMeasure(e)); return next(e); });
  on('classic.PermissionRequest', ($, e, next) => { note($, 'permission', () => X.fromPermission(e)); return next(e); });
  on('classic.PermissionDenied', ($, e, next) => { note($, 'permission.done', () => X.fromPermission(e)); return next(e); });
  on('classic.Notification', ($, e, next) => { note($, 'notification', () => X.fromNotification(e)); return next(e); });
  on('classic.SubagentStart', ($, e, next) => { note($, 'subagent.start', () => X.fromSubagent(e)); return next(e); });
  on('classic.SubagentStop', ($, e, next) => { note($, 'subagent.stop', () => X.fromSubagent(e)); return next(e); });
};
