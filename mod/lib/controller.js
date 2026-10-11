// Turns content-free event summaries into protocol messages. One controller per module load.
import { resolveAgent, resolveSocketPath, rootFromPluginRoot, modelLabel } from './names.js';
import * as M from './messages.js';
import { StateMachine } from './state.js';
import { TaskTracker } from './tasks.js';
import { Transport } from './transport.js';

export const PING_MS = 60000;
const WAITING_NOTES = ['permission_prompt', 'elicitation_dialog'];

export function newSessionId(cryptoLike = globalThis.crypto) {
  const b = new Uint8Array(12);
  if (cryptoLike && cryptoLike.getRandomValues) cryptoLike.getRandomValues(b);
  else for (let i = 0; i < b.length; i++) b[i] = Math.floor(Math.random() * 256);
  return Array.from(b, (x) => x.toString(16).padStart(2, '0')).join('');
}

export class Controller {
  constructor({ sessionId = newSessionId() } = {}) {
    this.sessionId = sessionId;
    this.sm = new StateMachine();
    this.tasks = new TaskTracker();
    this.tokens = { input: 0, output: 0 };
    this.pct = undefined;
    this.model = null;
    this.agent = null;
    this.silent = false;
    this.ready = null;
    this.transport = null;
    this.io = null;
    this.chain = Promise.resolve();
    this.lastTask = null;
  }

  /** Fire-and-forget: serialises work, never throws, never returns anything the caller waits on. */
  dispatch(io, kind, data) {
    try {
      this.io = io; // thunks built in hooks/register.js; lib never touches `$`
      this.chain = this.chain.then(() => this._handle(kind, data)).catch(() => {});
    } catch { /* ignore */ }
  }

  async _init() {
    if (!this.ready) this.ready = (async () => {
      const io = this.io;
      const envAgent = await io.agentEnv();
      const cwd = await io.cwd();
      const root = rootFromPluginRoot(io.pluginRoot());
      this.agent = resolveAgent({ envAgent, cwd, root });
      if (!this.agent) { this.silent = true; return; }
      const socketPath = resolveSocketPath({
        envSocket: await io.socketEnv(),
        xdgRuntimeDir: await io.xdgRuntimeDir(),
        home: await io.home(),
      });
      if (!socketPath) { this.silent = true; return; }
      try { this.model = modelLabel(await io.model()); } catch { this.model = null; }
      this.transport = new Transport({
        fetch: (u, i) => this.io.fetch(u, i),
        after: (ms, fn) => this.io.after(ms, fn),
        snapshot: () => this.snapshotLines(),
        socketPath,
      });
      try { this.lastPing = await io.now(); } catch { this.lastPing = undefined; }
      try { this._armPing(); } catch { /* silent */ }
    })();
    await this.ready;
    return !this.silent;
  }

  snapshotLines() {
    const e = (m) => M.encodeLine({ ...m, session: this.sessionId });
    const out = [e(M.hello(this.agent, this.model)), e(M.state(this.sm.state))];
    const t = this.tasks.snapshot();
    if (t) out.push(e(M.task(t.title, t.done, t.total)));
    if (this.pct !== undefined) out.push(e(M.context(this.pct, this.tokens.input, this.tokens.output)));
    return out.filter(Boolean);
  }

  _emit(msg) { const l = M.encodeLine({ ...msg, session: this.sessionId }); if (l) this.transport.send(l); }

  // Keepalive: a ping about every PING_MS. Primary path is a $.clock.after timer; fallback is a ping
  // at the next hook event when PING_MS has passed since the last one (see _maybePing).
  async _ping() {
    if (this.over) return;
    this.lastPing = await this.io.now();
    this._emit(M.ping());
  }
  async _maybePing() {
    const now = await this.io.now();
    if (typeof now === 'number' && typeof this.lastPing === 'number' && now - this.lastPing >= PING_MS) await this._ping();
  }
  _armPing() {
    if (this.over) return;
    this.io.after(PING_MS, async () => {
      try { if (!this.over) { await this._ping(); this._armPing(); } } catch { /* silent */ }
    });
  }
  _setState(s) { if (this.sm.set(s)) this._emit(M.state(s)); }
  _emitTask() {
    const t = this.tasks.snapshot();
    const key = t && `${t.title}|${t.done}|${t.total}`;
    if (t && key !== this.lastTask) { this.lastTask = key; this._emit(M.task(t.title, t.done, t.total)); }
  }
  _emitContext() { if (this.pct !== undefined) this._emit(M.context(this.pct, this.tokens.input, this.tokens.output)); }

  async _handle(kind, d) {
    if (!(await this._init())) return;
    if (this.over) return;
    try { await this._maybePing(); } catch { /* silent */ }
    switch (kind) {
      case 'session.start': break; // transport sends hello + state on first flush
      case 'session.end':
        if (d.reason === 'clear') { this.tasks.reset(); this.lastTask = null; this._setState('idle'); break; }
        this._emit(M.bye()); this.over = true; break;
      case 'turn.start': this._setState('working'); break;
      case 'turn.complete':
        this.tokens.input += d.input; this.tokens.output += d.output;
        if (!d.agentId) this._setState('idle');
        this._emitContext();
        break;
      case 'session.measure': if (d.percent !== undefined) { this.pct = d.percent; this._emitContext(); } break;
      case 'tool.call': {
        if (d.agentId) break; // the protocol's tool event has no subagent field
        if (!d.tool) break;
        this._setState('working');
        this._emit(M.tool(d.tool));
        if (d.todos) { this.tasks.setTodos(d.todos); this._emitTask(); }
        else if (d.tool === 'TaskUpdate') { this.tasks.update(d.taskId, { subject: d.subject, status: d.status }); this._emitTask(); }
        break;
      }
      case 'task.created': if (d) { this.tasks.create(d.id, d.subject); this._emitTask(); } break;
      case 'permission': this._setState('waiting'); break;
      case 'permission.done': if (this.sm.state === 'waiting') this._setState('working'); break;
      case 'notification':
        if (WAITING_NOTES.includes(d.type)) this._setState('waiting');
        else if (d.type === 'idle_prompt') this._setState('idle');
        break;
      case 'subagent.start': if (d.id) this._emit(M.subagentStart(d.id, d.type || 'agent')); break;
      case 'subagent.stop': if (d.id) this._emit(M.subagentStop(d.id)); break;
      default: break;
    }
  }
}
