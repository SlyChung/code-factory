// v19.6 (K4): the figures that decide the Opus question, on Efficiency's order panels: each Opus seat's share of all
// the week's weighted tokens, the headline on the same base, tests orders and code orders apart, a denied order's two
// passes, an order's estimated points of the weekly limit, a day with marked ledger rows as incomplete; every panel
// names its unit, and an estimate says it is one.
const test = require("node:test");
const assert = require("node:assert/strict");
const S = require("./_samples.js");
const W = require("../static/work-logic.js");

function doc() {
  const d = S.load("fleet-monitor-work", "sample-work.json");
  Object.assign(d.spend.figures, {
    week_tokens: 32800, by_model: { opus: 17500 / 32800, sonnet: 15300 / 32800 }, opus_share: 17500 / 32800,
    seats: [
      { seat: "vault", label: "the vault's own session", weighted: 5000, share: 5000 / 32800, models: ["opus"] },
      { seat: "spec", label: "the planner's spec and phase jobs", weighted: 10000, share: 10000 / 32800, models: ["opus"] },
      { seat: "test-inspector", label: "the test-inspector subagent", weighted: 0, share: 0, models: [] }],
    kinds: { code: { orders: 2, weighted: 18000, median: 9000, points: 0.42 },
      tests: { orders: 1, weighted: 3000, median: 3000, points: null } },
    denied_passes: [{ order: "p1-t1501-wo3-store-the-piece-tests", agent: "builders", type: "trade", denied_at: 1, first: 3300, second: 1500 }],
    incomplete_days: ["2026-11-17"]
  });
  d.spend.confirmed.marks[0].points = { pct: 1.64, shared: 1 };
  d.spend.confirmed.marks[1].points = { pct: 0.05, shared: 0 };
  return d;
}
const fig = (v, label) => v.figures.find((f) => f.label === label);

test("the headline is Opus's share of all the week's weighted tokens", () => {
  const f = fig(W.spendView(doc()), "Opus's share of all the week's weighted tokens");
  assert.equal(f.text, "53% of 32.8k (Sonnet 47%)");
  const d = doc();
  Object.assign(d.spend.figures, { week_tokens: 0, by_model: {}, opus_share: null });
  assert.equal(fig(W.spendView(d), "Opus's share of all the week's weighted tokens").text, "no tokens this week");
});

test("the first review of #49 (figures 3): a store that cannot be read is not a quiet week", () => {
  const d = doc();
  Object.assign(d.spend.figures, { week_tokens: 0, by_model: {}, opus_share: null, seats: [], kinds: {}, denied_passes: [],
    unavailable: "the history store could not be read (database is locked)" });
  const v = W.spendView(d);
  ["Opus's share of all the week's weighted tokens", "Each Opus seat's share of all the week's weighted tokens",
    "Tests orders and code orders this week, in weighted tokens"].forEach((label) => {
    assert.equal(fig(v, label).text, "could not be read: the history store could not be read (database is locked)", label);
  });
});

test("the second review of #49 (figures 5): the incomplete days and the subagent days are not quiet either", () => {
  const gone = "could not be read: the history store could not be read (database is locked)";
  const d = doc();
  Object.assign(d.spend.figures, { incomplete_days: [], unavailable: "the history store could not be read (database is locked)" });
  d.spend.subagent_days = [];
  let v = W.spendView(d);
  assert.equal(fig(v, "Days the ledger holds incomplete").text, gone);
  assert.equal(v.subagents.empty, gone);
  const e = doc();                   // the week's figures read, the subagent days alone could not be
  Object.assign(e.spend, { subagent_days: [], subagent_days_unavailable: "the history store could not be read (database is locked)" });
  v = W.spendView(e);
  assert.equal(v.subagents.empty, gone);
  e.spend.subagent_days_unavailable = null;
  assert.equal(W.spendView(e).subagents.empty, "No subagent run recorded in the last 14 days.");
});

test("the first review of #49 (figures 5, 10): a partial estimate says so; one point; the rest of the week", () => {
  const d = doc();
  d.spend.confirmed.marks[0].points = { pct: 1.04, shared: 0, partial: true };
  const m = W.spendView(d).confirmed.marks;
  assert.equal(m[0].label.split(" · ").pop(), "about 1 point of the weekly limit (a partial estimate: the meter was not " +
    "read across the whole order)");
  const f = fig(W.spendView(doc()), "Each Opus seat's share of all the week's weighted tokens");
  assert.match(f.text, / · the rest of the week 54% \(17\.8k\)$/);
});

test("each Opus seat's share of the week, apart", () => {
  const f = fig(W.spendView(doc()), "Each Opus seat's share of all the week's weighted tokens");
  assert.equal(f.text, "the vault's own session 15% (5k) · the planner's spec and phase jobs 30% (10k) · " +
    "the test-inspector subagent none this week · the rest of the week 54% (17.8k)");
  const d = doc();
  d.spend.figures.seats[0].models = ["sonnet"];
  assert.match(fig(W.spendView(d), "Each Opus seat's share of all the week's weighted tokens").text,
    /^the vault's own session 15% \(5k, on Sonnet\)/);
  d.spend.figures.seats.forEach((s) => { s.share = null; s.weighted = 0; });
  assert.equal(fig(W.spendView(d), "Each Opus seat's share of all the week's weighted tokens").text, "no tokens this week");
});

test("the second review of #49 (figures 1): a seat on Opus and other models names its Opus part", () => {
  const label = "Each Opus seat's share of all the week's weighted tokens";
  const d = doc();
  Object.assign(d.spend.figures.seats[1], { weighted: 16000, share: 16000 / 32800, models: ["haiku", "opus", "sonnet"],
    opus: 13500, rest_subagents: true });
  assert.match(fig(W.spendView(d), label).text,
    / · the planner's spec and phase jobs 49% \(16k: 13\.5k on Opus, its subagents on Haiku and Sonnet\) · /);
  d.spend.figures.seats[1].rest_subagents = false;
  assert.match(fig(W.spendView(d), label).text, /\(16k: 13\.5k on Opus, the rest on Haiku and Sonnet\)/);
  delete d.spend.figures.seats[1].opus;             // a document without the Opus part still names Opus
  assert.match(fig(W.spendView(d), label).text, /\(16k, on Opus, Haiku and Sonnet\)/);
});

test("tests orders and code orders apart, with the estimate said", () => {
  const f = fig(W.spendView(doc()), "Tests orders and code orders this week, in weighted tokens");
  assert.equal(f.text, "code 2 orders, 18k, the middle 9k, about 0.4 points of the weekly limit (an estimate) · " +
    "tests 1 order, 3k, the middle 3k");
});

test("the second review of #49 (figures 4): a kind holding a partial order says its estimate is partial", () => {
  const d = doc();
  d.spend.figures.kinds.code.partial = true;
  const f = fig(W.spendView(d), "Tests orders and code orders this week, in weighted tokens");
  assert.equal(f.text, "code 2 orders, 18k, the middle 9k, about 0.4 points of the weekly limit (a partial estimate: " +
    "the meter was not read across the whole order) · tests 1 order, 3k, the middle 3k");
});

test("a denied order's first pass and its second", () => {
  const f = fig(W.spendView(doc()), "Denied orders this week, first pass and second, in weighted tokens");
  assert.equal(f.text, "p1-t1501-wo3-store-the-piece-tests (builders) 3.3k, then 1.5k");
  const d = doc();
  d.spend.figures.denied_passes = [];
  assert.equal(fig(W.spendView(d), "Denied orders this week, first pass and second, in weighted tokens").text,
    "no order denied this week");
});

test("an order's mark carries its estimated points, and says when another order shared them", () => {
  const m = W.spendView(doc()).confirmed.marks;
  assert.equal(m[0].label, "p1-t1-wo1-store-the-piece · builders · 441k weighted · 1 part · about 1.6 points of the weekly limit " +
    "(an estimate, shared with 1 other order)");
  assert.equal(m[1].label.split(" · ").pop(), "under 0.1 points of the weekly limit (an estimate)");
  assert.equal(m[2].label, "p1-t1501-wo3-store-the-piece-tests · builders · 334.5k weighted · 1 part");
});

test("a day holding marked ledger rows is incomplete, not quiet", () => {
  const d = doc();
  const v = W.spendView(d);
  assert.equal(fig(v, "Days the ledger holds incomplete").text,
    "2026-11-17: rows the ledger fault wrote are left out, so the day's figures are incomplete, not quiet");
  d.spend.subagent_days = [{ day: "2026-11-17", name: "scout", runs: 1, tokens: 100, served: 0 }];
  d.spend.subagent_today = "2026-11-20";
  const s = W.spendView(d).subagents;
  assert.deepEqual(s.incomplete, [false, false, false, true, false, false, false]);
  assert.equal(s.rows[0].cells[3], "100 · 1 (incomplete)");
  d.spend.figures.incomplete_days = [];
  assert.equal(fig(W.spendView(d), "Days the ledger holds incomplete").text, "none this week");
});

test("every panel names its unit", () => {
  const v = W.spendView(doc());
  assert.equal(v.confirmed.unit, "weighted tokens");
  assert.equal(v.agents.unit, "weighted tokens");
  assert.equal(v.subagents.unit, "tokens as counted (not weighted) and runs, each day");
  v.figures.forEach((f) => assert.ok(f.unit, f.label + " names no unit"));
  v.figures.filter((f) => /points/.test(f.text)).forEach((f) => assert.match(f.text, /an estimate/));
});
