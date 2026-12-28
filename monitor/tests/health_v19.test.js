// v19 (K2): Health's signals in one order, most urgent first, after six point releases each added a line: a part of the
// collector failing, the watcher, the meter, a session stopped at a permission prompt, stuck letters, the floor (an
// order stalled, a trade idle with a free order, what the floor left, a held order, then what only informs), the
// factory's MCP server, provisional decisions, standing approvals, issues, the mailboxes, and what only informs.
const test = require("node:test");
const assert = require("node:assert/strict");
const H = require("../static/health-logic.js");

const NOW = "2026-11-29T12:00:00+01:00";
const DOC = {
  now: NOW,
  failing: [{ part: "letters", since: "2026-11-29T11:00:00+01:00", error: "OSError" }],
  permissions: [{ tone: "red", text: "keeper: waiting at a permission prompt since 11:40" }],
  mcp: { tone: "amber", text: "the MCP server: down since 11:50" },
  stuck: [{ agent: "builders", letter: "2026-11-20-keeper-a-note.md", since: "2026-11-20T09:00:00+01:00", pokes: 3 }],
  floor: {
    stuck: [{ order: "wo-" + 2, task: "clock-t2", stage: "tests out", since: "2026-11-27T09:00:00+01:00", waits_on: "builders" }],
    held: [{ order: "wo-" + 3, task: "clock-t3", stage: "tests out", since: "2026-11-28T09:00:00+01:00", who: "owner" }],
    idle_free: [{ trade: "readers", free: "wo-" + 4, hours: 26 }],
    trades_today: { readers: { idle_free_hours: 2, holds_first_hour: 0, holds_later: 1 } },
    findings: [{ letter: "open tasks", what: "2 tasks of goals that are not working: the kit starts none of them" }],
    days: [],
  },
  provisional: "2 provisional decisions wait on a design session",
  standing: ["a template suspended: its run failed"],
};

test("the kinds, most urgent first", () => {
  const kinds = [];
  H.signals(DOC).forEach((s) => { if (!kinds.includes(s.kind)) kinds.push(s.kind); });
  assert.ok(kinds.indexOf("stuck") < kinds.indexOf("mcp"), "a stuck letter before the server's line");
  assert.ok(kinds.indexOf("floor") < kinds.indexOf("mcp"), "a stalled order before the server's line");
  assert.ok(kinds.indexOf("permission") < kinds.indexOf("stuck"));
});

test("the floor's own lines, most urgent first", () => {
  const lines = H.floorLines(DOC.floor, NOW).map((l) => l.text.split(":")[0].replace(/^readers today$/, "today"));
  assert.deepEqual(lines, ["stalled", "readers", "the floor", "held", "today"],
                   "stalled, idle with a free order, what the floor left, held, then what only informs");
});

test("the owner's chores, his, after the floor's lines and before the server's", () => {
  const doc = Object.assign({}, DOC, { owner_chores: [{ task: "clock-t30", state: "open" }, { task: "clock-t31", state: "held" },
                                                    { task: "clock-t33", state: "open", run: "run" },
                                                    { task: "clock-t34", state: "open", run: "rest" }] });
  const got = H.signals(doc).filter((s) => s.kind === "owner");
  assert.deepEqual(got.map((s) => s.text), ["your chores: clock-t30 (open), clock-t31 (held), clock-t33 (open, what to run comes as an agent's run request), " +
    "clock-t34 (open, its run request comes once your own steps are recorded met)"]);
  const kinds = H.signals(doc).map((s) => s.kind);
  assert.ok(kinds.lastIndexOf("floor") < kinds.indexOf("owner") && kinds.indexOf("owner") < kinds.indexOf("mcp"));
  assert.deepEqual(H.signals(DOC).filter((s) => s.kind === "owner"), [], "none, no line");
});

test("an open task the kit does not hand out for a wait is on Health, with what it waits on (the review of #41)", () => {
  const f = { waiting: [{ task: "clock-t32", on: ["setup:fence-key"] }] };
  assert.deepEqual(H.floorLines(f, NOW).map((l) => l.text), ["open, not handed out: clock-t32 waits on setup:fence-key"]);
});
