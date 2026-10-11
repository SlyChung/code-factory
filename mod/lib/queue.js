// Bounded FIFO; when full the OLDEST entry is dropped.
export class BoundedQueue {
  constructor(max = 64) { this.max = Math.max(1, max); this.items = []; this.dropped = 0; }
  push(x) { this.items.push(x); while (this.items.length > this.max) { this.items.shift(); this.dropped++; } }
  drain() { const a = this.items; this.items = []; return a; }
  unshiftAll(a) { this.items = a.concat(this.items).slice(-this.max); }
  get length() { return this.items.length; }
}
