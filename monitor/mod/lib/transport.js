// Best-effort, non-blocking delivery over HTTP-on-a-Unix-socket ($.http.fetch with socketPath is the
// only route a mod has to a socket). Each request POSTs NDJSON lines (<= 64 KB, <= 200 lines).
// Responses: 2xx (204) accepted; 409 = collector does not know this session -> re-send hello + the
// current state/task/context first; any other 4xx = drop that batch; 5xx / network failure = keep the
// bounded queue and back off (1,2,4,8,16,30 s). Silent throughout.
//
// Delivery does not depend on $.clock.after (WO stage 1): the controller calls pump() at the end of every hook event,
// so the queue (and, after any refused send, hello + the current state) goes out on the next event. A pump while a
// request is in flight is remembered and served right after it. While sends keep failing, an event-driven retry is
// made at most once per RETRY_FLOOR_MS. The backoff timer is still armed, as a best-effort extra path only.
import { BoundedQueue } from './queue.js';
import { backoffMs } from './backoff.js';

export const ENDPOINT = 'http://factory-monitor/v1/events';
export const MAX_BODY_BYTES = 64 * 1024;
export const MAX_LINES = 200;
export const RETRY_FLOOR_MS = 1000;   // while failing: at most one event-driven retry per this long
const MAX_PASSES = 8;                 // passes per flush (lines that keep arriving go with the next pump)
const SUPERSEDED_BY_SNAPSHOT = ['hello', 'state', 'task', 'context', 'subagent_start', 'rate_limit']; // the snapshot lists the live subagents (a stop is kept: it is harmless if unknown)
const evOf = (line) => { try { return JSON.parse(line).event; } catch { return ''; } };
const keep = (lines) => lines.filter((l) => !SUPERSEDED_BY_SNAPSHOT.includes(evOf(l)));
const parse = (line) => { try { return JSON.parse(line); } catch { return {}; } };
// A running call re-sent with the snapshot (`resume`) is left out when its own start line is still queued.
function withoutQueuedResumes(snap, pending) {
  const queued = new Set(pending.map(parse).filter((o) => o.event === 'tool' && !o.resume && o.call).map((o) => o.call));
  return queued.size ? snap.filter((l) => { const o = parse(l); return !(o.event === 'tool' && o.resume && queued.has(o.call)); }) : snap;
}
const enc = new TextEncoder();

/** Split lines into batches of <= maxLines lines and <= maxBytes bytes. */
export function chunkLines(lines, maxLines = MAX_LINES, maxBytes = MAX_BODY_BYTES) {
  const out = []; let cur = []; let bytes = 0;
  for (const l of lines) {
    const n = enc.encode(l).length;
    if (cur.length && (cur.length >= maxLines || bytes + n > maxBytes)) { out.push(cur); cur = []; bytes = 0; }
    cur.push(l); bytes += n;
  }
  if (cur.length) out.push(cur);
  return out;
}

export class Transport {
  /**
   * fetch(url, init) -> Promise<{status, ok}>; after(ms, fn) -> timer handle (best effort: it may never fire);
   * now() -> ms (or a promise of it); snapshot() -> string[] lines (hello, state, task?, context?, ...); socketPath string.
   */
  constructor({ fetch, after, now, snapshot, socketPath, maxQueue = 256, onSnapshot }) {
    this.fetch = fetch; this.after = after; this.snapshot = snapshot; this.socketPath = socketPath;
    this.onSnapshot = onSnapshot || (() => {});   // the snapshot (hello first) was accepted
    this.now = now || (() => undefined);
    this.queue = new BoundedQueue(maxQueue);
    this.needSnapshot = true;
    this.failures = 0;
    this.lastFail = undefined;   // now() of the last refused or failed request
    this.timer = null;
    this.inFlight = false;
    this.closed = false;
  }

  /** Queue one encoded line (already validated). Sent by the next pump(). Never throws. */
  send(line) {
    try {
      if (this.closed || !line) return;
      this.queue.push(line);
    } catch { /* never affect the session */ }
  }

  get pending() { return this.queue.length > 0 || this.needSnapshot; }

  /** Deliver what is waiting, now, from the event path. Resolves (never rejects). */
  async pump() {
    try {
      if (this.closed || !this.pending) return;
      if (this.inFlight) return;   // the request in flight is followed by another pass while anything is pending
      if (this.failures > 0) {
        let t; try { t = await this.now(); } catch { t = undefined; }
        if (typeof t === 'number' && typeof this.lastFail === 'number' && t - this.lastFail < RETRY_FLOOR_MS) return;
      }
      await this.flush();
    } catch { /* silent */ }
  }

  _schedule() {
    if (this.timer !== null || this.closed) return;
    try {
      this.timer = this.after(backoffMs(this.failures - 1), () => { this.timer = null; return this.flush(); });
      if (this.timer === null || this.timer === undefined) this.timer = true;
    } catch { this.timer = null; }
  }

  async _failed() {
    this.failures++;
    try { this.lastFail = await this.now(); } catch { this.lastFail = undefined; }
  }

  /** Delivery passes until the queue is empty or a request fails. Resolves (never rejects). */
  async flush() {
    if (this.inFlight || this.closed) return;
    this.inFlight = true;
    let ok = true;
    try {
      let passes = 0;
      do ok = await this._pass();
      while (ok && !this.closed && this.pending && ++passes < MAX_PASSES);
    } catch { ok = false; await this._failed(); this.needSnapshot = true; }
    finally {
      this.inFlight = false;
      if (!ok && !this.closed && this.pending) this._schedule();
    }
  }

  /** One pass over the queue (several requests when it is large). -> true when nothing was refused. */
  async _pass() {
    const pending = this.queue.drain();
    if (pending.length === 0 && !this.needSnapshot) return true;
    const withSnap = this.needSnapshot;
    const queued = withSnap ? keep(pending) : pending;
    const lines = withSnap ? withoutQueuedResumes(this.snapshot(), queued).concat(queued) : pending;
    const chunks = chunkLines(lines);
    for (let i = 0; i < chunks.length; i++) {
      let res;
      try {
        res = await this.fetch(ENDPOINT, {
          method: 'POST', headers: { 'content-type': 'application/x-ndjson' },
          body: chunks[i].join(''), socketPath: this.socketPath,
        });
      } catch { res = null; }
      if (res && res.ok) {
        this.failures = 0; this.lastFail = undefined;
        if (i === 0 && withSnap) { this.needSnapshot = false; try { this.onSnapshot(); } catch { /* silent */ } }
        continue;
      }
      const st = res ? res.status : 0;
      const rest = keep(chunks.slice(i).flat());
      if (st === 409) {
        this.needSnapshot = true; this.queue.unshiftAll(rest);
        if (i === 0 && withSnap) { await this._failed(); return false; } // hello itself was refused: back off, do not spin
        return true;                                                      // resend at once, hello first
      }
      if (st >= 400 && st < 500) { // collector rejected this batch: never resend it
        if (this.needSnapshot) { await this._failed(); return false; }
        continue;
      }
      await this._failed(); this.needSnapshot = true; this.queue.unshiftAll(rest); return false; // 5xx / network
    }
    return true;
  }
}
