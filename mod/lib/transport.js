// Best-effort, non-blocking delivery over HTTP-on-a-Unix-socket ($.http.fetch with socketPath is the
// only route a mod has to a socket). Each request POSTs NDJSON lines (<= 64 KB, <= 200 lines).
// Responses: 2xx (204) accepted; 409 = collector does not know this session -> re-send hello + the
// current state/task/context first; any other 4xx = drop that batch; 5xx / network failure = keep the
// bounded queue and back off (1,2,4,8,16,30 s). Silent throughout.
import { BoundedQueue } from './queue.js';
import { backoffMs } from './backoff.js';

export const ENDPOINT = 'http://eliot-monitor/v1/events';
export const MAX_BODY_BYTES = 64 * 1024;
export const MAX_LINES = 200;
const SUPERSEDED_BY_SNAPSHOT = ['hello', 'state', 'task', 'context', 'subagent_start']; // the snapshot lists the live subagents (a stop is kept: it is harmless if unknown)
const evOf = (line) => { try { return JSON.parse(line).event; } catch { return ''; } };
const keep = (lines) => lines.filter((l) => !SUPERSEDED_BY_SNAPSHOT.includes(evOf(l)));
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
   * fetch(url, init) -> Promise<{status, ok}>; after(ms, fn) -> timer handle;
   * snapshot() -> string[] lines (hello, state, task?, context?); socketPath string.
   */
  constructor({ fetch, after, snapshot, socketPath, maxQueue = 256, flushDelayMs = 50 }) {
    this.fetch = fetch; this.after = after; this.snapshot = snapshot; this.socketPath = socketPath;
    this.queue = new BoundedQueue(maxQueue);
    this.flushDelayMs = flushDelayMs;
    this.needSnapshot = true;
    this.failures = 0;
    this.timer = null;
    this.inFlight = false;
    this.closed = false;
  }

  /** Queue one encoded line (already validated) and schedule a flush. Never throws. */
  send(line) {
    try {
      if (this.closed || !line) return;
      this.queue.push(line);
      this._schedule(this._delay());
    } catch { /* never affect the session */ }
  }

  _delay() { return this.failures === 0 ? this.flushDelayMs : backoffMs(this.failures - 1); }

  _schedule(ms) {
    if (this.timer !== null || this.inFlight) return;
    this.timer = this.after(ms, () => { this.timer = null; return this.flush(); });
    if (this.timer === null || this.timer === undefined) this.timer = true;
  }

  /** One delivery pass. Resolves (never rejects). */
  async flush() {
    if (this.inFlight || this.closed) return;
    this.inFlight = true;
    try {
      const pending = this.queue.drain();
      if (pending.length === 0 && !this.needSnapshot) return;
      const withSnap = this.needSnapshot;
      const lines = withSnap ? this.snapshot().concat(keep(pending)) : pending;
      const chunks = chunkLines(lines);
      for (let i = 0; i < chunks.length; i++) {
        let res;
        try {
          res = await this.fetch(ENDPOINT, {
            method: 'POST', headers: { 'content-type': 'application/x-ndjson' },
            body: chunks[i].join(''), socketPath: this.socketPath,
          });
        } catch { res = null; }
        if (res && res.ok) { this.failures = 0; if (i === 0 && withSnap) this.needSnapshot = false; continue; }
        const st = res ? res.status : 0;
        const rest = keep(chunks.slice(i).flat());
        if (st === 409) {
          this.needSnapshot = true; this.queue.unshiftAll(rest);
          if (i === 0 && withSnap) this.failures++; // hello itself was refused: back off, do not spin
          break;
        }
        if (st >= 400 && st < 500) { // collector rejected this batch: never resend it
          if (this.needSnapshot) this.failures++;
          continue;
        }
        this.failures++; this.needSnapshot = true; this.queue.unshiftAll(rest); break; // 5xx / network
      }
    } catch { this.failures++; this.needSnapshot = true; }
    finally {
      this.inFlight = false;
      if (!this.closed && (this.queue.length > 0 || this.needSnapshot)) this._schedule(this._delay());
    }
  }
}
