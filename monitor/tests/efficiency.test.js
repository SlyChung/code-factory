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
  assert.equal(h.share, "≈ 0.00012% of the week ± 0.0000092 (r² 0.93, 40 readings)", "the error bar to two significant figures");
  const small = doc(); small.headline.this.share = { pct: 3.17, err: 0.03, r2: 0.99, n: 845 };
  assert.equal(E.headline(small).share, "≈ 3.2% of the week ± 0.03 (r² 0.99, 845 readings)", "a small error is not read as none");
  assert.equal(h.perTask, "6.9k per task done");
  const d = doc(); d.headline.this.share = null; d.fit = { slope: null, n: 3, reason: "too few readings to fit: 3 of the 8 needed" };
  assert.equal(E.headline(d).share, "share of the week: too few readings to fit: 3 of the 8 needed");
  const e = doc(); e.headline.this.per_req = null; e.headline.change = null;
  // v16.6 (K1): no rate reads as words, as the Roadmap's estimate does
  assert.deepEqual([E.headline(e).value, E.headline(e).change], ["no figure yet", "no requirement proven yet this week"]);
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

// ---- v15 K9: a timeline of phases and releases on every chart over time
const DAYMS = 86400000;
const T = Date.parse("2026-11-01T00:00:00Z");
const TL = {
  goals: [{ id: "p1-clock1", phase: "1", title: "The clock ticks", started: "2026-11-02", accomplished: "2026-11-05" },
          { id: "p1-clock2", phase: null, title: "The store commits", started: "2026-11-06", accomplished: null },
          { id: "p1-ledger1", phase: "2", title: "Not started", started: null, accomplished: null }],
  releases: [{ d: "2026-11-04", short: "v2.14.2", name: "Point releases" }, { d: "2026-11-04", short: "v2.14.0", name: "The owner designs" },
             { d: "2026-11-08", short: "v2.15.0", name: "Token efficiency" }],
  marks: [{ kind: "trial", t: "2026-11-07T12:00:00Z", label: "trial: builders.review on haiku" },
          { kind: "model", t: "2026-11-09T00:00:00Z", label: "builders: Sonnet → Haiku" }],
  ledger_since: "2026-11-03T00:00:00Z",
};

test("K9: phases are bands, from started to accomplished or now, labelled as the Roadmap labels them", () => {
  const g = E.timeline(TL, T, T + 10 * DAYMS, T + 9.5 * DAYMS, 0);
  assert.deepEqual(g.bands.map((b) => [b.id, b.label, Math.round(b.left), Math.round(b.width)]),
    [["p1-clock1", "PHASE 1 · The clock ticks", 10, 40], ["p1-clock2", "The store commits", 50, 45]]);
  assert.equal(g.bands[1].title, "p1-clock2 · The store commits · since 2026-11-06");
  assert.equal(g.bands[0].title, "p1-clock1 · PHASE 1 · The clock ticks · 2026-11-02 to 2026-11-05");
  assert.equal(g.bands[0].href, "#/roadmap");
});

test("K9: releases are ticks; two on one day share one, in release order; trials and model changes have their own", () => {
  const g = E.timeline(TL, T, T + 10 * DAYMS, T + 9.5 * DAYMS, 0);
  const rel = g.ticks.filter((t) => t.kind === "release");
  assert.deepEqual(rel.map((t) => [t.label, Math.round(t.pct)]), [["v2.14.0 · v2.14.2", 30], ["v2.15.0", 70]]);
  assert.equal(rel[0].title, "2026-11-04 · v2.14.0 The owner designs · v2.14.2 Point releases");
  assert.deepEqual(g.ticks.filter((t) => t.kind !== "release").map((t) => [t.kind, t.label]),
    [["trial", "trial: builders.review on haiku"], ["model", "builders: Sonnet → Haiku"]]);
  assert.deepEqual([Math.round(g.partial.pct), g.partial.text], [20, "the ledger starts here: before it, the meter and the base measures only"]);
  const late = E.timeline(TL, T + 5 * DAYMS, T + 10 * DAYMS, T + 9.5 * DAYMS, 0);
  assert.equal(late.partial, null, "a window after the ledger began says nothing");
  assert.deepEqual(late.bands.map((b) => b.id), ["p1-clock2"], "only what the window touches");
});

// ---- v15 review: the span's window is in the factory's days, from the page's synced clock
test("the 4-week window ends on the factory's today, from the synced clock; ‹ steps four weeks; All has none", () => {
  const now = Date.parse("2026-10-12T01:30:00Z");          // 21:30 on 11 Oct in a factory at UTC−4
  assert.equal(E.spanQuery("4w", 0, now, -240), "?from=2026-09-14&to=2026-10-11");
  assert.equal(E.spanQuery("4w", 1, now, -240), "?from=2026-08-17&to=2026-09-13");
  assert.equal(E.spanQuery("4w", 0, now, 0), "?from=2026-09-15&to=2026-10-12");
  assert.equal(E.spanQuery("all", 0, now, -240), "");
});

test("K9: labels of ticks close together stack in rows, past three rows hover only, and a label at the right edge turns left", () => {
  const tl = { releases: [{ d: "2026-11-02", short: "v2.9.0", name: "a" }, { d: "2026-11-03", short: "v2.9.1", name: "b" }],
    marks: [{ kind: "model", t: "2026-11-02T06:00:00Z", label: "builders: Sonnet → Haiku" },
            { kind: "trial", t: "2026-11-02T12:00:00Z", label: "trial: builders.review on haiku" },
            { kind: "trial", t: "2026-11-09T12:00:00Z", label: "trial ends: builders.review" },
            { kind: "trial", t: "2026-11-02T18:00:00Z", label: "trial ends: builders.review" }] };
  const g = E.timeline(tl, T, T + 10 * DAYMS, T + 10 * DAYMS, 0, 800);
  const by = (l) => g.ticks.filter((t) => t.label === l);
  const rows = g.ticks.slice().sort((a, b) => a.pct - b.pct).map((t) => [t.label, t.row]);
  // 800 px: a label is about 6.6 px a character; each goes on the lowest row it fits, else hover only
  assert.deepEqual(rows, [["v2.9.0", 0], ["builders: Sonnet → Haiku", 1], ["trial: builders.review on haiku", 2],
    ["trial ends: builders.review", 0], ["v2.9.1", null], ["trial ends: builders.review", 0]]);
  assert.equal(by("v2.9.0")[0].flip, false);
  assert.equal(g.ticks.find((t) => t.pct > 80).flip, true, "a label that would run past the right edge sits left of its tick");
  assert.equal(g.rows, 3);
  const plain = E.timeline(tl, T, T + 10 * DAYMS, T + 10 * DAYMS, 0);
  assert.ok(plain.ticks.every((t) => t.row === 0 && t.flip === false), "no width given: one row, as before");
});

// ---- v15 re-review: the agents that serve every task are measured against the whole fleet, and the screen says so
test("the agents measured against the whole fleet's requirements are named in one line", () => {
  assert.equal(E.fleetNote({ fleet_measured: ["inspector", "orchestrator", "vault"] }),
    "inspector, orchestrator and vault serve every task: they are measured against the whole fleet's requirements and tasks.");
  assert.equal(E.fleetNote({ fleet_measured: ["vault"] }),
    "vault serves every task: it is measured against the whole fleet's requirements and tasks.");
  assert.equal(E.fleetNote({ fleet_measured: [] }), "");
  assert.equal(E.fleetNote({}), "");
});

test("v15.3 K2: an install's tick reads the release installed, and its hover lists the point releases it carried", () => {
  const tl = { goals: [], marks: [], releases: [{ d: "2026-11-05", short: "v2.16.0", name: "The whole version", carried: [
    { release: "v2.15.1", title: "The Efficiency source survives" }, { release: "v2.15.2", title: "A vault you can browse" },
    { release: "v2.15.3", title: "The installed version on every screen" }] }] };
  const g = E.timeline(tl, T, T + 10 * DAYMS, T + 9.5 * DAYMS, 0);
  const rel = g.ticks.filter((t) => t.kind === "release");
  assert.equal(rel[0].label, "v2.16.0");
  assert.equal(rel[0].title, "2026-11-05 · v2.16.0 The whole version, carrying v2.15.1 The Efficiency source survives; " +
    "v2.15.2 A vault you can browse; v2.15.3 The installed version on every screen");
});

// ---------------------------------------------------------------- v16.1 (K2): where the tokens went, how much and on what
function span() {
  return { days: [
    { day: "2026-11-05", by: { spec: 600000, code: 30000, mail: 120000, other: 50000 } },
    { day: "2026-11-06", by: { code: 900000, tests: 300000, review: 100000, spec: 200000 } },
    { day: "2026-11-07", by: { spec: 1100000, code: 30000, tests: 10000, review: 8000, mail: 52000 } }] };
}

test("v16.1: each bar's height is the day's tokens, on one scale for the span", () => {
  const c = E.chart(span(), "2026-11-07");
  assert.deepEqual(c.bars.map((b) => b.total), [800000, 1500000, 1200000]);
  assert.ok(c.bars[0].height < c.bars[2].height && c.bars[2].height < c.bars[1].height, "different totals, different heights");
  assert.equal(c.bars[1].height, c.bars[1].total / c.top * 100, "a percentage of the axis' top");
  const segs = c.bars[1].parts;
  assert.deepEqual(segs.map((p) => p.activity), ["code", "tests", "review", "spec"], "stacked in the fixed order");
  assert.ok(Math.abs(segs.reduce((n, p) => n + p.height, 0) - c.bars[1].height) < 1e-9, "the segments add up to the bar");
});

test("v16.1: a y axis of three or four round ticks in tokens", () => {
  const c = E.chart(span(), "2026-11-07");
  assert.ok(c.ticks.length >= 3 && c.ticks.length <= 4, c.ticks.map((t) => t.label).join(" "));
  assert.deepEqual(c.ticks.map((t) => t.label), ["0", "500k", "1M", "1.5M"]);
  assert.equal(c.top, 1500000);
  assert.deepEqual(E.chart({ days: [{ day: "2026-11-07", by: { code: 1234567 } }] }, "2026-11-07").ticks.map((t) => t.label),
    ["0", "500k", "1M", "1.5M"]);
});

test("v16.1: the legend lists only the activities present in the span, in stacking order", () => {
  const c = E.chart(span(), "2026-11-07");
  assert.deepEqual(c.legend.map((l) => l.activity), ["code", "tests", "review", "spec", "mail", "other"]);
  assert.equal(E.chart({ days: [{ day: "2026-11-07", by: { rework: 5 } }] }, "2026-11-07").legend[0].cls, "a-rework danger");
});

test("v16.1: today's bar says so far, under its day and in its hover", () => {
  const c = E.chart(span(), "2026-11-07");
  assert.deepEqual(c.bars.map((b) => [b.label, b.today]), [["11-05", false], ["11-06", false], ["11-07 so far", true]]);
  assert.match(c.bars[2].title, /^Today so far: 1\.2M tokens/);
  assert.match(c.bars[1].title, /^2026-11-06: 1\.5M tokens/);
});

test("v16.1: the headline in words, for today; the same line, with each activity largest first, on hover", () => {
  const c = E.chart(span(), "2026-11-07");
  assert.equal(c.headline, "Today so far: 1.2M tokens · 4% building (code, tests, review) · busiest: spec");
  assert.equal(c.bars[1].line, "2026-11-06: 1.5M tokens · 87% building (code, tests, review) · busiest: code");
  assert.equal(c.bars[2].title, c.headline + "\nspec 1.1M (92%)\nmail 52k (4%)\ncode 30k (3%)\ntests 10k (1%)\nreview 8k (1%)");
  assert.equal(E.chart(span(), "2026-11-09").headline, "Today so far: no tokens yet", "a day with none says so");
});

// v16.7 (K2): the ledger's weighted tokens, fitted against the meter or estimated from the price ratios
test("v16.7: the footer says how many ledger rows are fitted and how many estimated", () => {
  const d = doc();
  d.weights_rows = { fitted: 1200, estimated: 35 };
  assert.match(E.footer(d), /· ledger rows: 1200 fitted against the meter, 35 estimated from the price ratios$/);
  d.weights_rows = { fitted: 0, estimated: 12 };
  assert.match(E.footer(d), /· ledger rows: 12 estimated from the price ratios \(no fit yet\)$/);
  delete d.weights_rows;
  assert.match(E.footer(d), /^Weights: input 1/);
});

// ---- v17.1 (K1): design gaps found in build per requirement, phase by phase
test("v17.1: the phases' design gaps, oldest first, frozen ones marked, the change against the phase before", () => {
  const d = doc();
  d.phases = [
    { goal: "p1-clock1", phase: "1", requirements: 11, gaps_build: 3, gaps_review: 2, gaps_per_req: 0.27, frozen: true, backfilled: 1 },
    { goal: "p1-clock2", phase: "2", requirements: 20, gaps_build: 2, gaps_review: 5, gaps_per_req: 0.1, frozen: false, backfilled: 0 },
    { goal: "p1-clock3", phase: "3", requirements: null, gaps_build: null, gaps_review: null, gaps_per_req: null, frozen: false, backfilled: 0 }];
  const rows = E.designPhases(d);
  assert.deepEqual(rows.map((r) => [r.goal, r.phase, r.build, r.review, r.perReq, r.change, r.state]), [
    ["p1-clock1", "1", "3", "2", "0.27", "", "final · 1 backfilled"],
    ["p1-clock2", "2", "2", "5", "0.10", "−63%", "so far"],
    ["p1-clock3", "3", "—", "—", "—", "", "so far"]]);
  assert.deepEqual(E.designPhases({ phases: [] }), []);
});
