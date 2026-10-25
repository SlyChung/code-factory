// Task title + done/total from the harness's own todo/task list (TodoWrite; TaskCreate/TaskUpdate).
// Only item text the harness already shows as a title is kept. Nothing else from the arguments.
import { cleanTitle } from './sanitize.js';

export class TaskTracker {
  constructor() { this.items = new Map(); this.order = []; }
  reset() { this.items.clear(); this.order = []; }
  /** todos: [{content, status}] (TodoWrite replaces the whole list). */
  setTodos(todos) {
    this.reset();
    if (!Array.isArray(todos)) return;
    todos.forEach((t, i) => {
      if (t && typeof t.content === 'string') this._put(`t${i}`, t.content, t.status);
    });
  }
  create(id, subject) { if (typeof id === 'string' && typeof subject === 'string') this._put(id, subject, 'pending'); }
  update(id, { subject, status } = {}) {
    const it = this.items.get(id);
    if (!it) return;
    if (status === 'deleted') { this.items.delete(id); this.order = this.order.filter((k) => k !== id); return; }
    if (typeof subject === 'string') it.title = subject;
    if (typeof status === 'string') it.status = status;
  }
  _put(id, title, status) { if (!this.items.has(id)) this.order.push(id); this.items.set(id, { title, status }); }
  /** {title, done, total} or null when the harness exposes no list / nothing to show. */
  snapshot() {
    const list = this.order.map((k) => this.items.get(k));
    if (list.length === 0) return null;
    const done = list.filter((x) => x.status === 'completed').length;
    const cur = list.find((x) => x.status === 'in_progress') || list.find((x) => x.status !== 'completed') || list[list.length - 1];
    const title = cleanTitle(cur.title);
    return title ? { title, done, total: list.length } : null;
  }
}
