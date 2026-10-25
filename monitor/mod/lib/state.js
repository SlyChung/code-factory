// working | idle | waiting. set() returns the new state only when it changed.
const VALID = ['working', 'idle', 'waiting'];
export class StateMachine {
  constructor() { this.state = 'idle'; }
  set(next) { if (!VALID.includes(next) || next === this.state) return null; this.state = next; return next; }
}
