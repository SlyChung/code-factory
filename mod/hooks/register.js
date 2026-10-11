// Fleet-monitor mod. Hooks: tool.call, turn.start, turn.complete, session.start, session.end,
// session.measure, classic.PermissionRequest, classic.PermissionDenied, classic.Notification,
// classic.SubagentStart, classic.SubagentStop. It never hooks tool.check, never answers, rewrites,
// delays or throws: every hook hands a content-free summary to the controller and returns next(e).
// Constraints from `claude plugin validate`: each hook is a literal function; `$` is only passed to
// top-level functions of this file; env names are string literals. So every use of `$` lives here,
// in io(), and lib/ never sees `$`.
import { Controller } from '../lib/controller.js';
import * as X from '../lib/extract.js';

let ctl = null;

function io($) {
  return {
    agentEnv: () => $.env.get('ELIOT_AGENT'),
    socketEnv: () => $.env.get('ELIOT_MONITOR_SOCKET'),
    xdgRuntimeDir: () => $.env.get('XDG_RUNTIME_DIR'),
    home: () => $.env.get('HOME'),
    cwd: () => $.session.cwd(),
    model: () => $.session.model(),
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

  on('tool.call', async ($, e, next) => {
    note($, 'tool.call', () => X.fromToolCall(e));
    if (e && e.tool === 'TaskCreate') {
      const r = await next(e);
      note($, 'task.created', () => X.fromTaskCreateResult(r));
      return r;
    }
    return next(e);
  });
  on('session.start', ($, e, next) => { note($, 'session.start', () => ({})); return next(e); });
  on('session.end', ($, e, next) => { note($, 'session.end', () => X.fromSessionEnd(e)); return next(e); });
  on('turn.start', ($, e, next) => { note($, 'turn.start', () => ({})); return next(e); });
  on('turn.complete', ($, e, next) => { note($, 'turn.complete', () => X.fromTurnComplete(e)); return next(e); });
  on('session.measure', ($, e, next) => { note($, 'session.measure', () => X.fromMeasure(e)); return next(e); });
  on('classic.PermissionRequest', ($, e, next) => { note($, 'permission', () => ({})); return next(e); });
  on('classic.PermissionDenied', ($, e, next) => { note($, 'permission.done', () => ({})); return next(e); });
  on('classic.Notification', ($, e, next) => { note($, 'notification', () => X.fromNotification(e)); return next(e); });
  on('classic.SubagentStart', ($, e, next) => { note($, 'subagent.start', () => X.fromSubagent(e)); return next(e); });
  on('classic.SubagentStop', ($, e, next) => { note($, 'subagent.stop', () => X.fromSubagent(e)); return next(e); });
};
