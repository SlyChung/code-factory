// v18 (K2): Health's signals in one order, most urgent first, not appended a release at a time: a part that keeps
// failing, the watcher (the alarm, the watcher or a session down), the meter (sessions not counted), stuck letters,
// issues, the mailboxes, calls without tokens and verdict lines; then what only informs: the compactions, the vault's
// notes, the idle-compaction settings.
const test = require("node:test");
const assert = require("node:assert/strict");
const H = require("../static/health-logic.js");
const S = require("./_samples.js");
H.configure(S.factory());

const NOW = "2026-11-22T10:00:00-05:00";
const doc = {
  now: NOW,
  failing: [{ source: "efficiency", since: "2026-11-22T09:00:00-05:00", error: "TypeError" }],
  stuck: [{ agent: "pipeworks", letter: "a.md", pokes: 3, since: "2026-11-21T09:00:00-05:00" }],
  not_counted: [{ agent: "vault", sub: "", calls: 12, last_usage: "2026-11-22T08:00" }],
  compactions: [{ day: "2026-11-22", agent: "vault", idle: 1, between: 0, mid: 0, fresh: 0, mid_at: [] }],
  idle_compaction: [{ agent: "vault", enabled: true, min_tokens: 150000 }],
  watch: { alarm: { line: "4 of 6 agents silent" } },
  issues: { count: 5, oldest_days: 7 },
  mailboxes: [{ mailbox: "pipeworks", count: 41, finished: 2 }],
  calls_without_tokens: [{ day: "2026-11-22", agent: "vault", n: 3 }],
  verdictLetters: [{ d: "2026-11-22", sender: "inspector", to: "pipeworks" }],
  decisions: { notes: 4, defaulted: 0, no_by: 0 },
};

test("the kinds come most urgent first, the ones that only inform last", () => {
  const kinds = [];
  H.prepare(Object.assign({ days: [] }, doc)).signals.forEach((s) => { if (kinds[kinds.length - 1] !== s.kind) kinds.push(s.kind); });
  assert.deepEqual(kinds, ["failing", "watch", "meter", "stuck", "issues", "mailbox", "noTokens", "verdict",
    "compaction", "vault", "idle"]);
});
