// v19.5 (K6): the top of the Health screen, what needs the owner, from the one work document's `health`
// (GET /api/work, samples/fleet-monitor-work/sample-work.json), and the mail panel from the Health document
// (GET /api/health, samples/fleet-monitor-mail-health/sample-mail-health.json).
const test = require("node:test");
const assert = require("node:assert/strict");
const S = require("./_samples.js");
const W = require("../static/work-logic.js");

const doc = () => S.load("fleet-monitor-work", "sample-work.json");
const H = 3600;
function mail() {
  const d = S.load("fleet-monitor-mail-health", "sample-mail-health.json");
  d.days.forEach((r) => { r.d = "2026-" + r.d; });
  return d;
}

test("the top line from the sample record: stuck, held on you past the limit, held on others past it", () => {
  const t = W.healthView(doc()).top;
  assert.equal(t.parts.map((p) => p.text).join(" · "), "1 stuck · 1 held on you past 24h · 1 held on others past 24h");
  assert.deepEqual(t.parts.map((p) => p.tone), ["stuck", "you", "other"]);
  const d = doc();
  d.health.summary = { stuck: 0, you: 2, others: 0 };
  assert.deepEqual(W.healthView(d).top.parts.map((p) => [p.text, p.tone]),
    [["none stuck", "muted"], ["2 held on you past 24h", "you"], ["none held on others past 24h", "muted"]]);
});

// the review of #47 (screens 2): the top line names each order it counts, with what to do, and links it to its task
test("the top line names each stuck order and each held past the limit, with its action and a link to its task", () => {
  const t = W.healthView(doc()).top;
  assert.deepEqual(t.items.map((i) => [i.order, i.task, i.href, i.tone, i.what, i.age, i.action]), [
    ["p1-t1302-wo12-store-the-piece", "p1-t1302-builders", "#/board/p1-t1302-builders", "stuck", "stuck: the stale clock cannot be faked in a test", "4h",
      "factory board free p1-t1302-wo12-store-the-piece"],
    ["p1-t1503-wo6-store-the-piece", "p1-t1503-builders", "#/board/p1-t1503-builders", "you", "run request run4", "1d 6h", 'factory run run4, or factory deny run4 "<reason>"'],
    ["p1-t1305-wo11-store-the-piece", "p1-t1305-builders", "#/board/p1-t1305-builders", "other", "q3 to builders: Which limit does a gauge read?", "2d 2h",
      "builders answers q3"]]);
  assert.equal(t.more, "#/board");
  const d = doc();
  d.summary = { past_limit: { you: ["p1-t1502-wo5-store-the-piece"], others: [] }, stuck: [] };
  assert.deepEqual(W.healthView(d).top.items.map((i) => [i.order, i.what, i.action]),
    [["p1-t1502-wo5-store-the-piece", "your answer to q1: Which clock does the store read: the tick clock or the wall clock?",
      'factory board answer q1 "<answer>"']]);
  d.summary = { past_limit: { you: [], others: [] }, stuck: [] };
  assert.deepEqual(W.healthView(d).top.items, []);
});

test("waiting now, by age, in rows by what each waits on, with the usual wait and the limit drawn; amber is the owner's", () => {
  const v = W.healthView(doc()).waiting;
  assert.equal(v.axis, "waiting, 0 to 48h");
  assert.deepEqual(v.rows.map((r) => [r.label, r.tone, r.marks.map((m) => m.order)]), [
    ["On you", "you", ["p1-t1502-wo5-store-the-piece"]], ["A run request, on you", "you", ["p1-t1503-wo6-store-the-piece"]], ["On the vault", "other", ["p1-t1504-wo8-store-the-piece"]],
    ["On another agent", "other", ["p1-t1305-wo11-store-the-piece"]], ["On another order", "other", ["p1-t1301-wo9-store-the-piece"]],
    ["On nothing it can name", "other", ["p1-t1305-wo13-store-the-piece"]], ["Stuck", "stuck", ["p1-t1302-wo12-store-the-piece"]]]);
  const m = v.rows[0].marks[0];
  assert.deepEqual([m.x, m.edge, m.label], [5 / 48, false, "p1-t1502-wo5-store-the-piece · 5h"]);
  assert.deepEqual([v.usual.x, v.usual.text, v.limit.x, v.limit.text], [5 / 48, "usual 5h", 24 / 48, "limit 24h"]);
});

test("an order waiting past the scale is drawn at its edge with its age", () => {
  const m = W.healthView(doc()).waiting.rows[3].marks[0];
  assert.deepEqual([m.order, m.x, m.edge, m.label], ["p1-t1305-wo11-store-the-piece", 1, true, "p1-t1305-wo11-store-the-piece · 2d 2h, past the scale"]);
  const d = doc();
  d.health.waiting = [];
  assert.equal(W.healthView(d).waiting.empty, "No order is waiting.");
});

test("orders confirmed each day, fourteen days, with the middle day; today is drawn fainter", () => {
  const c = W.healthView(doc()).confirmed;
  assert.equal(c.days.length, 14);
  assert.deepEqual(c.days.filter((x) => x.n).map((x) => [x.day, x.n, x.frac]), [["2026-11-18", 1, 1]]);
  assert.deepEqual(c.days.map((x) => x.today), Array(13).fill(false).concat([true]));
  assert.deepEqual([c.max, c.median.text, c.median.frac], [1, "middle day 0", 0]);
});

// the review of #47 (screens 10): the kit's upgrades from the work document, marked on Health's charts over days
test("an upgrade in the fourteen days is marked on its day, on the orders chart and on the mail chart", () => {
  const c = W.healthView(doc()).confirmed;
  assert.deepEqual(c.days.filter((x) => x.up).map((x) => [x.day, x.up]), [["2026-11-15", "kit v2.0.0"]]);
  assert.equal(c.days[0].up, null);
  const m = W.mailView(mail(), [{ day: "2026-10-06", version: "v10" }, { day: "2026-08-01", version: "v9" }]);
  assert.deepEqual(m.days.filter((x) => x.up).map((x) => [x.day, x.up]), [["2026-10-06", "kit v10"]]);
  assert.deepEqual(W.mailView(mail()).days.filter((x) => x.up), []);
});

test("housekeeping: each repository's last run against every_days, and what it returned; older than the limit is red", () => {
  const k = W.healthView(doc()).housekeeping;
  assert.equal(k.every, "every 7 days");
  assert.deepEqual(k.rows.map((r) => [r.repository, r.last, r.tone, r.text]), [
    ["crew/gauge", "2d ago", "muted", "gauges · returned 1 behaviour finding · gap9"],
    ["crew/relay", "1d ago", "muted", "ops · stopped before it returned"],
    ["crew/store", "9d ago", "stuck", "builders · returned 1 fixed"]]);
  const d = doc();
  d.health.housekeeping = { read: false, every_days: null, rows: [] };
  assert.equal(W.healthView(d).housekeeping.empty, "No housekeeping record yet: the housekeeper writes it at its first run.");
  d.health.housekeeping = { read: true, every_days: 7, rows: [] };
  assert.equal(W.healthView(d).housekeeping.empty, "No housekeeping run yet.");
});

test("mail: letters this week by kind, letters and words each day, wrong form, unfiled over a day", () => {
  const m = W.mailView(mail());
  assert.equal(m.week.text, "this week (2026-10-05 to 2026-10-11)");
  assert.deepEqual(m.week.kinds.map((k) => [k.kind, k.n]), [["hands", 14], ["decision", 18], ["awareness", 6], ["none", 2]]);
  assert.equal(m.days.length, 14);
  assert.deepEqual(m.days.slice(-2).map((x) => [x.day, x.letters, x.words, x.today]), [["2026-10-11", 169, 36344, false],
    ["2026-10-12", 71, 15800, true]]);
  assert.deepEqual([m.maxLetters, m.maxWords], [169, 38785]);
  assert.equal(m.wrongForm, "Letters in the wrong form: not recorded on these days.");
  assert.equal(m.unfiled, "Unfiled over a day: none · 9 letters in your inbox, the oldest 7 days");
  const d = mail();
  d.days.forEach((r) => { r.badFormat = 0; });
  d.days[d.days.length - 3].badFormat = 2;
  d.now = "2026-10-12T12:00:00Z";
  d.stuck = [{ agent: "builders", letter: "a.md", pokes: 2, since: "2026-10-11T06:00:00Z" },
    { agent: "gauges", letter: "b.md", pokes: 1, since: "2026-10-12T06:00:00Z" }];
  const n = W.mailView(d);
  assert.equal(n.wrongForm, "Letters in the wrong form this week: 2");
  assert.equal(n.unfiled, "Unfiled over a day: 1 · 9 letters in your inbox, the oldest 7 days");
});

// the review of #47 (screens 11): one day does not set the letters chart's scale; it is drawn at the top with its figure
test("an outlier day is capped at the chart's top and marked with its figure, as Efficiency's chart does", () => {
  const d = mail();
  d.days.find((r) => r.d === "2026-10-08").files = 1580;
  const m = W.mailView(d);
  const x = m.days.find((r) => r.day === "2026-10-08");
  assert.ok(m.maxLetters < 1580 && m.maxLetters >= 169, "the scale is the rest's, not the outlier's: " + m.maxLetters);
  assert.deepEqual([x.letters, x.lettersFrac, x.lettersOver], [1580, 1, "1580"]);
  const y = m.days.find((r) => r.day === "2026-10-11");
  assert.deepEqual([y.lettersOver, y.lettersFrac], [null, 169 / m.maxLetters]);
  assert.equal(m.lettersClipped, true);
  assert.equal(W.mailView(mail()).lettersClipped, false);
  assert.equal(W.mailView(mail()).maxLetters, 169);
});

test("a day with no letters draws as zero, not as a gap", () => {
  const d = mail();
  d.days = d.days.filter((r) => r.d !== "2026-10-08");
  const x = W.mailView(d).days.find((r) => r.day === "2026-10-08");
  assert.deepEqual([x.letters, x.words, x.lettersFrac, x.wordsFrac], [0, 0, 0, 0]);
  assert.equal(W.mailView({ days: [] }).empty, "No letter recorded yet.");
});

// the review of #47 (screens 12): Health's new block keeps the page's margin, as the other screens' blocks do; so do the
// signals right under it
test("Health's top block and the signals under it have the page margin", () => {
  const css = require("node:fs").readFileSync(require("node:path").join(__dirname, "..", "static", "app.css"), "utf8");
  assert.match(css, /#view-health \.hw-top \{ margin: 0 var\(--gutter\) 18px; \}/);
  assert.match(css, /#view-health \.hb-signals \{ margin: 0 var\(--gutter\) 12px;/);
});

// v19.6 (K1): the pace of the weekly limit, in points, under the top line: holding (with when picking resumes) or
// running under it; none before the watcher has a reading, and the usage screen's own figure is unchanged
test("the pace line under the top line: holding, running, or none", () => {
  const d = doc();
  d.health.pace = { holding: true, used: 60, line: 20.7, ceiling: 87, resumes_at: 0,
    words: "holding to the pace: 60 of the week used, the line at 21, the ceiling 87; picking resumes at 2026-11-23 04:12" };
  assert.deepEqual(W.healthView(d).pace, { text: "Pace: " + d.health.pace.words, tone: "other" });
  d.health.pace = { holding: false, words: "running under the pace: 5 of the week used, the line at 21, the ceiling 87" };
  assert.deepEqual(W.healthView(d).pace, { text: "Pace: " + d.health.pace.words, tone: "muted" });
  delete d.health.pace;
  assert.equal(W.healthView(d).pace, null);
});

// v19.6 (K2): Health names a definition never measured and one that started over agents.start_size_warn
test("subagents never measured, and over the start-size warning", () => {
  const d = doc();
  d.health.subagents = { unmeasured: ["trade/review", "vault/reader"], warn: 30000,
    over: [{ definition: "trade/scout", start: 41000, probe: true }] };
  const s = W.healthView(d).subagents;
  assert.equal(s.unmeasured, "2 subagent definitions never measured: trade/review, vault/reader. factory probe measures them.");
  assert.deepEqual(s.over, ["trade/scout started at 41k, over the warning of 30k (by a probe)"]);
  d.health.subagents = { unmeasured: [], over: [], warn: null };
  assert.deepEqual(W.healthView(d).subagents, { unmeasured: null, over: [] });
  delete d.health.subagents;
  assert.equal(W.healthView(d).subagents, null);
});

// v19.6 (K3): an agent whose session reported another model than the one before it; the first review of #49
// (figures 2): each agent against its own, so a trade is named, and the move stands a day, so not "its last session"
test("a moved model is said, once per agent", () => {
  const d = doc();
  d.health.models = [{ type: "planner", agent: "planner", session: "s-3", from: "Opus 5", to: "Opus 5.5",
    t: 1764000000 }, { type: "trade", agent: "gauges", session: "s-4", from: "Sonnet", to: "Opus", t: 1764000000 }];
  assert.deepEqual(W.healthView(d).models,
    ["The planner's model moved: a session reported Opus 5.5, the one before it Opus 5.",
     "The model of gauges (trade) moved: a session reported Opus, the one before it Sonnet."]);
  d.health.models = [];
  assert.deepEqual(W.healthView(d).models, []);
  delete d.health.models;
  assert.deepEqual(W.healthView(d).models, []);
});
