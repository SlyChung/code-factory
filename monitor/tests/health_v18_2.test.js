// v18.2 (K4): Health shows the floor: an order two windows at one stage (red), what the pass could not decide while
// its cause stands (amber), and the day's counts: letters the pass acted on, letters left for the orchestrator, orders stalled.
const test = require("node:test");
const assert = require("node:assert/strict");
const H = require("../static/health-logic.js");
const S = require("./_samples.js");
H.configure(S.factory());

const NOW = "2026-11-23T10:00:00-05:00";
const floor = {
  stuck: [{ order: "job-4", task: "clock-t2", stage: "tests out", waits_on: "pipeworks", since: "2026-11-21T08:00:00-05:00" }],
  findings: [{ letter: "2026-11-23-inspector-clock-t9-tests-accepted.md", what: "names no order", since: "2026-11-23T09:00:00-05:00" },
    { letter: "2026-11-20-pipeworks-clock-t2-done.md", what: "old", since: "2026-11-20T09:00:00-05:00" }],
  days: [{ d: "2026-11-22", acted: 9, left: 1, stalled: 0 }, { d: "2026-11-23", acted: 4, left: 2, stalled: 1 }],
};

test("the floor's lines: stuck orders red, the standing findings amber, today's counts", () => {
  const lines = H.floorLines(floor, NOW);
  assert.deepEqual(lines.map((l) => l.tone), ["red", "amber", "amber", ""]);
  assert.equal(lines[0].text, "stalled: job-4 (clock-t2) at tests out since 11-21, waits on pipeworks");
  assert.equal(lines[1].text, "the floor left 2026-11-23-inspector-clock-t9-tests-accepted.md: names no order");
  assert.equal(lines[3].text, "the floor today: 4 letters acted on · 2 left for the orchestrator · 1 order stalled");
});

// the review of #35 (item 10): a finding stays until its cause is gone (the kit clears it), not a day; one not about a
// letter reads as what it is
test("a finding stays however old, and one not about a letter is said as itself", () => {
  const lines = H.floorLines({ stuck: [], days: [], findings: [
    { letter: "2026-11-20-pipeworks-clock-t2-done.md", what: "old", since: "2026-11-20T09:00:00-05:00" },
    { letter: "job-9", what: "job-9, issued for clock-t5 30 h ago, has no work order filed", since: "2026-11-22T04:00:00-05:00" }] }, NOW);
  assert.deepEqual(lines.map((l) => [l.tone, l.text]), [
    ["amber", "the floor left 2026-11-20-pipeworks-clock-t2-done.md: old"],
    ["amber", "the floor: job-9, issued for clock-t5 30 h ago, has no work order filed"]]);
});

test("nothing on the floor, nothing said", () => {
  assert.deepEqual(H.floorLines(undefined, NOW), []);
  assert.deepEqual(H.floorLines({ stuck: [], findings: [], days: [] }, NOW), []);
});

test("the floor's lines come after the stuck letters", () => {
  const kinds = [];
  H.prepare({ days: [], now: NOW, stuck: [{ agent: "vault", letter: "a.md", pokes: 3, since: NOW }], floor: floor })
    .signals.forEach((s) => { if (kinds[kinds.length - 1] !== s.kind) kinds.push(s.kind); });
  assert.deepEqual(kinds.slice(0, 2), ["stuck", "floor"]);
});
