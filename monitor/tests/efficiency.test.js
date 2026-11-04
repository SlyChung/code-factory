// v15 K5: the Efficiency screen's logic (static/efficiency-logic.js), without a browser, on a constructed
// /api/efficiency document: the headline, the bars by activity per day, the agents' table and its sorting, a trade's
// subagents, model changes and trials, startup, the residual, the weights and the approximations.
const test = require("node:test");
const assert = require("node:assert/strict");
const E = require("../static/efficiency-logic.js");

function doc() {
  return {
    weights: "input 1 · output 5 · cache read 0.1 · cache write 1.25; Opus 5 · Fable 5 · Sonnet 3 · Haiku 1 · other 3",
    approximate: ["Tokens go to the activity of the call before them."],
    fit: { slope: 0.05, rate: 0.1, r2: 0.93, n: 40, se: 0.004 },
    headline: {
      this: { weighted: 6900, proven: 3, tasks: 1, per_req: 2300, per_task: 6900, share: { pct: 0.000115, err: 0.0000092, r2: 0.93, n: 40 } },
      last: { weighted: 6000, proven: 2, tasks: 1, per_req: 3000, per_task: 6000, share: null }, change: 2300 / 3000 - 1 },
    days: [{ day: "2026-11-06", by: { code: 3000, mail: 600, tests: 1500, startup: 500 } }, { day: "2026-11-07", by: { rework: 300 } }],
    agents: [
      { agent: "builders", model: "Sonnet", weighted: 11400, tasks: 2, proven: 5, per_req: 2280, per_task: 5700, rework_share: 0.026,
        overhead_share: 0.053, mistakes: { "tests rejected": 1, "run failed": 1 }, mistakes_per_10: 10, weeks: [{ week: "2026-10-29", per_req: 3000 }, { week: "2026-11-05", per_req: 1800 }],
        subs: [{ sub: "test-maker", model: "Sonnet", weighted: 1500, per_req: 300, activities: { tests: 1500 }, mistakes: { "tests rejected": 1 } }] },
      { agent: "vault", model: "Opus", weighted: 500, tasks: 0, proven: 0, per_req: null, per_task: null, rework_share: 0,
        overhead_share: 1, mistakes: {}, mistakes_per_10: null, weeks: [], subs: [] }],
    models: [{ agent: "builders", sub: "", from: "Sonnet", to: "Haiku", day: "2026-11-06",
      before: { proven: 12, per_req: 3000, rework_share: 0, mistakes_per_10: 5 }, after: { proven: 4, per_req: 2000, rework_share: 0.1, mistakes_per_10: 0 },
      verdict: "not enough to judge yet" }],
    trials: [{ agent: "builders", sub: "review", during: "haiku", before: "inherit", start: 0, end: 1 }],
    startup: [{ agent: "vault", starts: 2, per_start: 250 }], starts_by_day: [{ day: "2026-11-06", n: 2 }],
    residual: [{ week: "2026-11-05", pct: 1.2, over: false }, { week: "2026-10-29", pct: 0, over: true }],
    phases: [], releases: [],
  };
}

test("the headline: tokens per requirement this week, the change, the share of the week with its error bar", () => {
  const h = E.headline(doc());
  assert.equal(h.value, "2.3k");
  assert.equal(h.unit, "weighted tokens per requirement proven");
  assert.equal(h.change, "▼ −23% from last week");
  assert.equal(h.tone, "good", "fewer tokens per requirement is better");
  assert.equal(h.share, "≈ 0.00012% of the week ± 0.00001 (r² 0.93, 40 readings)");
  assert.equal(h.perTask, "6.9k per task done");
  const d = doc(); d.headline.this.share = null; d.fit = { slope: null, n: 3, reason: "too few readings to fit: 3 of the 8 needed" };
  assert.equal(E.headline(d).share, "share of the week: too few readings to fit: 3 of the 8 needed");
  const e = doc(); e.headline.this.per_req = null; e.headline.change = null;
  assert.deepEqual([E.headline(e).value, E.headline(e).change], ["—", "no requirement proven yet this week"]);
});

test("where the tokens went: one bar a day, shares by activity in a fixed order, rework in the danger colour", () => {
  const bars = E.bars(doc());
  assert.deepEqual(bars.map((b) => b.day), ["2026-11-06", "2026-11-07"]);
  assert.deepEqual(bars[0].parts.map((p) => p.activity), ["code", "tests", "mail", "startup"]);
  assert.deepEqual(bars[0].parts.map((p) => Math.round(p.share * 1000)), [536, 268, 107, 89]);
  assert.equal(bars[1].parts[0].cls, "a-rework danger");
  assert.deepEqual(E.ACTIVITIES.slice(0, 3), ["code", "tests", "review"]);
});

test("the agents' table sorts by any column, and a trade opens to its subagents", () => {
  let s = E.initial();
  assert.deepEqual(E.rows(doc(), s).map((r) => r.name), ["builders", "vault"], "by weighted tokens, most first");
  s = E.sortBy(s, "agent");
  assert.deepEqual(E.rows(doc(), s).map((r) => r.name), ["builders", "vault"]);
  s = E.sortBy(s, "agent");
  assert.deepEqual(E.rows(doc(), s).map((r) => r.name), ["vault", "builders"], "a second press turns it round");
  s = E.sortBy(E.initial(), "per_req");
  assert.deepEqual(E.rows(doc(), s).map((r) => r.name), ["builders", "vault"], "no figure sorts last");
  s = E.toggle(E.initial(), "builders");
  const r = E.rows(doc(), s);
  assert.deepEqual(r.map((x) => x.name), ["builders", "test-maker", "vault"]);
  assert.equal(r[1].sub, true);
  const b = r[0];
  assert.deepEqual([b.model, b.done, b.perReq, b.rework, b.mistakes, b.overhead], ["Sonnet", "2 tasks · 5 requirements", "2.3k", "2.6%", "10 per 10 tasks", "5.3%"]);
  assert.equal(b.perReqTitle, "5.7k per task");
  assert.equal(b.mistakesTitle, "tests rejected 1 · run failed 1");
  assert.equal(r[1].mistakes, "tests rejected 1");
  assert.equal(b.spark.length, 2);
  assert.ok(b.open && b.canOpen && !r[2].canOpen);
});

test("model changes and trials: the change marked, its before and after, never a verdict on too little", () => {
  const m = E.models(doc());
  assert.deepEqual(m.changes.map((c) => c.title), ["builders · Sonnet → Haiku · 2026-11-06"]);
  assert.equal(m.changes[0].verdict, "not enough to judge yet");
  assert.deepEqual(m.changes[0].rows, [["tokens per requirement", "3k", "2k"], ["rework share", "0%", "10%"], ["mistakes per 10 tasks", "5", "0"]]);
  assert.deepEqual(m.trials, ["builders.review on haiku (its own inherit)"]);
});

test("startup, the residual, the weights and the approximations", () => {
  assert.deepEqual(E.startup(doc()), [{ agent: "vault", text: "250 per start · 2 starts" }]);
  assert.deepEqual(E.residual(doc()), [{ week: "2026-11-05", text: "1.2 points" }, { week: "2026-10-29", text: "0 (the fit gives the fleet more than the meter read)" }]);
  assert.match(E.footer(doc()), /^Weights: input 1/);
  assert.deepEqual(E.approximate(doc()), ["Tokens go to the activity of the call before them."]);
});

test("formatting", () => {
  assert.deepEqual([E.k(950), E.k(2300), E.k(1.25e6), E.k(null)], ["950", "2.3k", "1.25M", "—"]);
});
