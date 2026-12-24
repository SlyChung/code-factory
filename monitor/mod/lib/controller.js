// Turns content-free event summaries into protocol messages. One controller per module load.
import { resolveAgent, resolveSocketPath, rootFromPluginRoot, modelLabel } from './names.js';
import * as M from './messages.js';
import * as X from './extract.js';
import { StateMachine } from './state.js';
import { TaskTracker } from './tasks.js';
import { Transport } from './transport.js';

export const PING_MS = 60000;
const WAITING_NOTES = ['permission_prompt', 'elicitation_dialog'];
const ENDED = ['completed', 'failed', 'killed'];   // $.agent.list() statuses that end a subagent row
export const STATUS_EVERY_MS = 1000;               // at most one $.agent.list() status pass per burst of hook events
export const RECHECK_MS = 2000;                    // one follow-up status pass after a subagent's turn ends
export const MAX_SUBS = 64;                        // the collector's per-agent cap (agent_ingest.MAX_SUBAGENTS)
const MAX_MEMO = 256;
const DEFAULT_WINDOW = 200000;                     // context window assumed until session.measure names one
export const MAX_RUNNING = 64;                     // tool calls remembered as in flight (oldest forgotten first)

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
    this.tokens = { input: 0, output: 0, cacheRead: 0, cacheWrite: 0 };
    this.noUsage = 0;            // v16.7 (K2): the main loop's requests that reported no usage, this session
    this.stepSeen = false;       // v1.4: a main-loop request was counted from turn.step this turn
    this.startup = true;         // v15 (K2): until the first call that is not a read of the agent's own rules
    this.pct = undefined;
    this.model = null;
    this.agent = null;
    this.silent = false;
    this.startOwed = false;   // v1.4: session.start seen, and no hello marked `start` accepted yet
    this.sentStart = false;
    this.ready = null;
    this.transport = null;
    this.io = null;
    this.chain = Promise.resolve();
    this.lastTask = null;
    this.window = undefined;     // context window (tokens) of the main loop, from session.measure
    this.ctxTokens = undefined;  // v1.3: input tokens of the live window's last response (session.measure)
    this.limit = null;           // v1.3: {value, kind}: the compaction window if the engine names one, else the window
    this.limitFor = undefined;   // the model window the limit was read for (a model switch reads it again)
    this.subs = new Map();       // subagent id -> live row state; ids the collector has been told about
    this.refused = new Set();    // ids $.agent.list() does not name (engine forks, compaction): never sent
    this.ended = new Set();      // ids whose row was removed; late events from them are not a new row
    this.lastStatus = undefined;
    this.recheck = false;
    this.dropped = 0;            // v17.8 (K1): lines the whitelist refused this session
    this.droppedOwed = false;    // a count not yet carried by a line that was sent
    this.running = new Map();    // call number -> {tool, sub}: tool calls started and not finished (v1.3)
    this.rate = null;            // v1.3: {pct, resetsAt} of the seven_day rate limit last reported by the engine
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
        now: () => this.io.now(),
        snapshot: () => this.snapshotLines(),
        onSnapshot: () => { if (this.sentStart) this.startOwed = false; },   // the start hello was taken
        socketPath,
      });
      try { this.lastPing = await io.now(); } catch { this.lastPing = undefined; }
      try { this._armPing(); } catch { /* silent */ }
    })();
    await this.ready;
    return !this.silent;
  }

  // v17.8 (K1): a line the whitelist refuses is counted, never silent: `dropped` (the session's count so far) rides
  // the next line that can be sent, and every context line after it. A line too long with the count goes without it.
  _line(msg) {
    const plain = { ...msg, session: this.sessionId };
    const owed = this.dropped > 0 && (this.droppedOwed || msg.event === 'context');
    const counted = owed ? M.encodeLine({ ...plain, dropped: this.dropped }) : null;
    const l = counted || M.encodeLine(plain);
    if (!l) { this.dropped += 1; this.droppedOwed = true; return null; }
    if (counted) this.droppedOwed = false;
    return l;
  }

  snapshotLines() {
    const e = (m) => this._line(m);
    this.sentStart = this.startOwed;
    const out = [e(M.hello(this.agent, this.model, this.startOwed)), e(this._stateMsg())];
    const t = this.tasks.snapshot();
    if (t) out.push(e(M.task(t.title, t.done, t.total)));
    if (this.pct !== undefined || this.limit) out.push(e(this._contextMsg()));
    if (this.rate) out.push(e(M.rateLimit(this.rate.pct, this.rate.resetsAt)));
    const resume = (sub) => {   // calls still in flight, so a long tool is not read as silence (not counted again)
      for (const [call, r] of this.running) if (r.sub === sub) out.push(e(M.tool(r.tool, sub, call, true)));
    };
    resume(undefined);
    for (const sub of this.subs.values()) {   // a collector that restarted learns the live rows again
      out.push(e(M.subagentStart(sub.id, sub.name, sub.desc)));
      const st = sub.tasks.snapshot();
      if (st) out.push(e(M.task(st.title, st.done, st.total, sub.id)));
      if (sub.pct !== undefined) out.push(e(this._subContextMsg(sub)));
      resume(sub.id);
    }
    return out.filter(Boolean);
  }

  _emit(msg) { const l = this._line(msg); if (l) this.transport.send(l); }
  _pump() { try { this.transport.pump().catch(() => {}); } catch { /* silent */ } }

  // v1.3: a tool call is in flight from its tool.call hook until that hook's next(e) settles.
  _started(call, tool, sub) {
    if (!Number.isInteger(call)) return;
    this.running.set(call, { tool, sub });
    while (this.running.size > MAX_RUNNING) this.running.delete(this.running.keys().next().value);
  }
  _finished(call) {
    const r = this.running.get(call);
    if (!r) return;
    this.running.delete(call);
    if (r.sub !== undefined && !this.subs.has(r.sub)) return;   // its row is gone; the collector dropped its calls
    this._emit(M.toolDone(call, r.sub));
  }
  // v19.2 addendum (A6, A5): a /clear starts a new session. The old one says bye; the new one takes its own id, its
  // totals start from nothing and it owes a start hello (the next line's 409 sends it), so the collector counts its
  // tokens as its own and the loop sees the clear take.
  _newSession() {
    if (this.transport) this._emit(M.bye());
    this.sessionId = newSessionId();
    this.tokens = { input: 0, output: 0, cacheRead: 0, cacheWrite: 0 };
    this.noUsage = 0; this.stepSeen = false; this.startup = true;
    this.pct = undefined; this.ctxTokens = undefined;
    this.dropped = 0; this.droppedOwed = false;
    this.subs = new Map(); this.running = new Map();
    this.tasks.reset(); this.lastTask = null;
    this.startOwed = true; this.sentStart = false;
    this._setState('idle');
  }
  _forgetMain() { for (const [call, r] of this.running) if (r.sub === undefined) this.running.delete(call); }

  // Keepalive: a ping about every PING_MS. Primary path is a $.clock.after timer; fallback is a ping
  // at the next hook event when PING_MS has passed since the last one (see _maybePing).
  async _ping() {
    if (this.over) return;
    this.lastPing = await this.io.now();
    this._emit(M.ping());
    await this._checkSubs();
    this._pump();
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
  _setState(s) { this.loop = undefined; if (this.sm.set(s)) this._emit(this._stateMsg()); }
  // v21.5: a subagent's permission prompt draws the session as waiting, as before; `loop` says what the main loop itself
  // is meanwhile (idle at its prompt, or working), which the kit tells a trade of its places by. No event says that a
  // prompt was approved, so the drawn state stays until the main loop's next. With the main loop idle a prompt is a
  // subagent's, named or not.
  _stateMsg() { return M.state(this.sm.state, this.loop); }
  _waits(agentId) {
    const own = this.sm.state === 'waiting' ? this.loop : this.sm.state;
    const loop = own && (agentId || own === 'idle') ? own : undefined;
    const changed = this.sm.set('waiting') || loop !== this.loop;
    this.loop = loop;
    if (changed) this._emit(this._stateMsg());
  }
  _emitTask() {
    const t = this.tasks.snapshot();
    const key = t && `${t.title}|${t.done}|${t.total}`;
    if (t && key !== this.lastTask) { this.lastTask = key; this._emit(M.task(t.title, t.done, t.total)); }
  }
  // ---- context against its limit (v1.3) ------------------------------------------------------
  // The limit is the compaction window when the engine names one ($.session.usage's summary breakdown: rawMaxTokens,
  // with autocompactSource other than 'auto'); else the model's context window. context_pct is tokens / limit when both
  // are known, else session.measure's own percent (tokens / window).
  _win() { return this.limit ? { tokens: this.ctxTokens, limit: this.limit.value, kind: this.limit.kind } : { tokens: this.ctxTokens }; }
  _contextMsg() { return M.context(this.pct, this.tokens.input, this.tokens.output, undefined, this._win(), this.tokens, this.noUsage); }
  // v1.4: a request's or a turn's usage, added to a token total
  static _add(t, d) { t.input += d.input; t.output += d.output; t.cacheRead += d.cacheRead || 0; t.cacheWrite += d.cacheWrite || 0; }
  _emitContext() { if (this.pct !== undefined || this.limit) this._emit(this._contextMsg()); }
  // v1.3: the weekly rate limit, sent when its percentage or reset time changed
  _rate(r) {
    if (!r) return;
    const msg = M.rateLimit(r.pct, r.resetsAt);
    if (this.rate && this.rate.pct === msg.pct && this.rate.resetsAt === msg.resets_at) return;
    this.rate = { pct: msg.pct, resetsAt: msg.resets_at };
    if (this.transport) this._emit(msg);
  }
  _recomputePct(percent) {
    if (this.ctxTokens !== undefined && this.limit) this.pct = Math.min(100, (this.ctxTokens / this.limit.value) * 100);
    else this.pct = percent;
  }
  async _readLimit() {
    let u;
    try { u = X.fromUsage(await this.io.usage({ breakdown: 'summary' })); } catch { u = {}; }
    if (!(this.window > 0) && u.window > 0) this.window = u.window;   // session.measure's own figure wins
    this.limitFor = this.window;
    this._rate(u.sevenDay);
    if (u.raw > 0) this.limit = { value: u.raw, kind: u.source === 'auto' || u.source === undefined ? 'window' : 'compaction' };
    else if (this.window > 0) this.limit = { value: this.window, kind: 'window' };
  }

  // ---- subagent rows -------------------------------------------------------------------------
  // The only text a subagent row carries is the description $.agent.list() holds for it (cleaned, <= 80
  // characters), sent once on subagent_start. The Agent call's prompt and every argument stay unread.
  async _agentList() {
    try {
      const l = await this.io.agentList();
      return Array.isArray(l) ? l : null;
    } catch { return null; }
  }

  _startSub(id, type, desc) {
    this.ended.delete(id);
    if (this.subs.has(id)) return this.subs.get(id);
    if (this.subs.size >= MAX_SUBS) return null;
    const sub = {
      id, name: type || 'agent', desc, tasks: new TaskTracker(), lastTask: null,
      tokens: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0 }, pct: undefined, stepSeen: false, inList: false,
    };
    this.subs.set(id, sub);
    this._emit(M.subagentStart(id, sub.name, desc));
    return sub;
  }

  /** The live row for a tagged event's agent id, started from $.agent.list() when SubagentStart was missed. */
  async _sub(id) {
    if (typeof id !== 'string' || !id) return null;
    if (this.subs.has(id)) return this.subs.get(id);
    if (this.ended.has(id) || this.refused.has(id)) return null;
    const info = ((await this._agentList()) || []).find((a) => a && a.id === id);
    if (!info) {
      if (this.refused.size >= MAX_MEMO) this.refused.clear();
      this.refused.add(id);
      return null;
    }
    const sub = this._startSub(id, info.type, info.description);
    if (sub) sub.inList = true;
    return sub;
  }

  _stopSub(id) {
    for (const [call, r] of this.running) if (r.sub === id) this.running.delete(call);
    if (this.subs.delete(id)) this._emit(M.subagentStop(id));
    if (this.ended.size >= MAX_MEMO) this.ended.clear();
    this.ended.add(id);
  }

  /** Remove the rows whose status is completed, failed or killed (or that the list names no more). */
  async _checkSubs(force = false) {
    if (this.subs.size === 0) return;
    const now = await this.io.now();
    if (!force && typeof now === 'number' && typeof this.lastStatus === 'number' && now - this.lastStatus < STATUS_EVERY_MS) return;
    this.lastStatus = now;
    const list = await this._agentList();
    if (!list) return;
    for (const sub of [...this.subs.values()]) {
      const info = list.find((a) => a && a.id === sub.id);
      if (info) { sub.inList = true; if (ENDED.includes(info.status)) this._stopSub(sub.id); }
      else if (sub.inList) this._stopSub(sub.id);
    }
  }

  _armRecheck() {
    if (this.recheck || this.over) return;
    this.recheck = true;
    try {
      this.io.after(RECHECK_MS, async () => {
        this.recheck = false;
        try { if (!this.over) { await this._checkSubs(true); this._pump(); } } catch { /* silent */ }
      });
    } catch { this.recheck = false; }
  }

  _emitSubTask(sub) {
    const t = sub.tasks.snapshot();
    const key = t && `${t.title}|${t.done}|${t.total}`;
    if (t && key !== sub.lastTask) { sub.lastTask = key; this._emit(M.task(t.title, t.done, t.total, sub.id)); }
  }
  // A subagent's tokens (its latest request's input) are measured against the main loop's limit: the compaction window
  // comes from the environment or settings, so it is the process's; a subagent definition's own lower
  // autoCompactWindow is not visible to the mod. Before any limit is known, the model window (or 200 000) is assumed
  // for the percentage and no limit is sent.
  _subContextMsg(sub) {
    const win = this.limit ? { tokens: sub.ctxTokens, limit: this.limit.value, kind: this.limit.kind } : { tokens: sub.ctxTokens };
    return M.context(sub.pct, sub.tokens.input, sub.tokens.output, sub.id, win, sub.tokens);
  }
  _emitSubContext(sub) { if (sub.pct !== undefined) this._emit(this._subContextMsg(sub)); }
  _pctOf(tokens) { return (tokens / ((this.limit && this.limit.value) || this.window || DEFAULT_WINDOW)) * 100; }

  // v15 (K2): the call's category. startup: the session's calls until the first that is not a read of its own rules.
  // review: the inspector's work and a trade's `review` subagent's, mail staying mail.
  _activity(d, sub) {
    if (!sub && this.startup) {
      if (d.rules) return 'startup';
      this.startup = false;
    }
    if (d.activity !== 'mail' && (d.agentType === 'inspector' || (sub && sub.name === 'review'))) return 'review';
    return d.activity;
  }

  async _subTool(d) {
    const sub = await this._sub(d.agentId);
    if (!sub) return;
    this._started(d.call, d.tool, sub.id);
    this._emit(M.tool(d.tool, sub.id, d.call, false, this._activity(d, sub), d.did));
    if (d.todos) { sub.tasks.setTodos(d.todos); this._emitSubTask(sub); }
    else if (d.tool === 'TaskUpdate') { sub.tasks.update(d.taskId, { subject: d.subject, status: d.status }); this._emitSubTask(sub); }
  }

  // A subagent's tokens are its own: summed per step (turn.step), never added to the parent's count.
  // turn.complete adds a turn's usage only when none of that turn's steps was seen.
  async _subUsage(id, d, fromStep) {
    const sub = await this._sub(id);
    if (!sub) return;
    if (fromStep) sub.stepSeen = true;
    else if (sub.stepSeen) { sub.stepSeen = false; return; }
    Controller._add(sub.tokens, d);
    const window = d.input + (d.cacheRead || 0) + (d.cacheWrite || 0);   // the request's whole input: its context
    if (fromStep || sub.pct === undefined) { sub.pct = Math.max(0, Math.min(100, this._pctOf(window))); sub.ctxTokens = window; }
    this._emitSubContext(sub);
  }

  async _handle(kind, d) {
    if (!(await this._init())) return;
    if (this.over) return;
    try {
      await this._event(kind, d);
    } finally {
      this._pump();   // every hook event delivers what is queued (and hello + state after any refused send)
    }
  }

  async _event(kind, d) {
    try { await this._maybePing(); } catch { /* silent */ }
    try { await this._checkSubs(); } catch { /* silent */ }
    switch (kind) {
      case 'session.start':   // the pump after this event sends hello + state (+ the limit): a fresh agent shows at once
        this.startOwed = true;
        await this._readLimit();
        break;
      case 'session.end':
        if (d.reason === 'clear') { this._newSession(); break; }
        this._emit(M.bye()); this.over = true; break;
      case 'turn.start':
        if (d.agentId) break;   // v21.5: a subagent's, if the engine says one: the session's own loop is as it was
        this.stepSeen = false; this._setState('working'); break;
      case 'turn.complete':
        if (d.agentId) {
          await this._subUsage(d.agentId, d, false);
          await this._checkSubs(true);
          this._armRecheck();
          break;
        }
        // v1.4: the turn's usage only when none of its requests was counted from turn.step
        if (!this.stepSeen) Controller._add(this.tokens, d);
        this.stepSeen = false;
        this._forgetMain();   // the main loop's turn is over: none of its calls is still running
        this._setState('idle');
        this._emitContext();
        break;
      case 'turn.step':
        if (d.agentId) { await this._subUsage(d.agentId, d, true); break; }
        // v1.4: the main loop's tokens after each request, so the collector can give them to the call before
        if (d.hasUsage === false) {
          // v16.7 (K2): no usage on this request: counted apart, and it never hides the turn's own usage at turn.complete
          this.noUsage += 1;
          this._emitContext();
          break;
        }
        this.stepSeen = true;
        Controller._add(this.tokens, d);
        this._emitContext();
        break;
      case 'session.measure':
        if (d.window > 0) this.window = d.window;
        if (!this.limit || this.window !== this.limitFor) await this._readLimit();   // first reading, or a model switch
        this.ctxTokens = d.tokens;   // absent on a fresh or just-compacted window: shown as unknown, not as stale
        this._rate(d.sevenDay);
        this._recomputePct(d.percent);
        this._emitContext();
        break;
      case 'tool.call': {
        if (!d.tool) break;
        if (d.agentId) { await this._subTool(d); break; }   // protocol v1.2: tagged `subagent`, never the parent's
        this._setState('working');
        this._started(d.call, d.tool, undefined);
        this._emit(M.tool(d.tool, undefined, d.call, false, this._activity(d, undefined), d.did));
        if (d.todos) { this.tasks.setTodos(d.todos); this._emitTask(); }
        else if (d.tool === 'TaskUpdate') { this.tasks.update(d.taskId, { subject: d.subject, status: d.status }); this._emitTask(); }
        break;
      }
      case 'task.created':
        if (!d) break;
        if (d.agentId) {
          const sub = await this._sub(d.agentId);
          if (sub) { sub.tasks.create(d.id, d.subject); this._emitSubTask(sub); }
        } else { this.tasks.create(d.id, d.subject); this._emitTask(); }
        break;
      case 'tool.done': this._finished(d.call); break;
      case 'permission': this._waits(d.agentId); break;
      case 'permission.done': if (this.sm.state === 'waiting') this._setState(this.loop || 'working'); break;
      case 'notification':
        if (WAITING_NOTES.includes(d.type)) this._waits(this.loop && 'a subagent');
        else if (d.type === 'idle_prompt') this._setState('idle');
        break;
      case 'subagent.start': {
        if (!d.id || this.subs.has(d.id)) break;
        const info = ((await this._agentList()) || []).find((a) => a && a.id === d.id);
        const sub = this._startSub(d.id, d.type || (info && info.type), info && info.description);
        if (sub && info) sub.inList = true;
        break;
      }
      case 'subagent.stop': if (d.id) { this._stopSub(d.id); await this._checkSubs(true); } break;
      default: break;
    }
  }
}
