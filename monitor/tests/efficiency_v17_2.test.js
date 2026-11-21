// v17.2 (K1, K2): the Efficiency screen's lines by activity, the drill-down by agent, and the table by release.
// static/efficiency-logic.js, no DOM.
const test = require("node:test");
const assert = require("node:assert/strict");
const E = require("../static/efficiency-logic.js");
const L = require("../static/logic.js");

function doc() {
  return {
    days: [{ day: "2026-11-06", by: { code: 3000, mail: 600 } }, { day: "2026-11-07", by: { mail: 900, rework: 300 } },
      { day: "2026-11-08", by: { code: 1200 } }],
    activity_by_agent: {
      code: { builders: { weighted: 3600, subs: { "test-maker": 600 }, days: { "2026-11-06": 2400, "2026-11-08": 1200 } },
        pipes: { weighted: 600, subs: {}, days: { "2026-11-06": 600 } } },
      mail: { orchestrator: { weighted: 1000, subs: {}, days: { "2026-11-06": 400, "2026-11-07": 600 } },
        vault: { weighted: 500, subs: {}, days: { "2026-11-06": 200, "2026-11-07": 300 } } },
      rework: { builders: { weighted: 300, subs: {}, days: { "2026-11-07": 300 } } } },
    releases: [],
  };
}

// ---- K1: lines
test("K1: one line per activity, a dashed total, today's point hollow, from the same numbers as the bars", () => {
  const c = E.lines(doc(), "2026-11-08", {});
  assert.deepEqual(c.series.map((s) => s.activity), ["code", "mail", "rework"]);
  const code = c.series[0];
  assert.deepEqual(code.points.map((p) => p.value), [3000, 0, 1200]);
  assert.deepEqual(c.total.points.map((p) => p.value), [3600, 1200, 1200]);
  assert.equal(c.total.dashed, true);
  assert.deepEqual(code.points.map((p) => p.hollow), [false, false, true], "today so far");
  // the review of #23 (item 1) changed this: the stacked bars' scale only while the total is shown; by default the
  // largest activity sets it (display_review23.test.js)
  assert.equal(E.lines(doc(), "2026-11-08", {}, true).top, E.chart(doc(), "2026-11-08").top, "the total shown: the bars' scale");
  assert.deepEqual(code.points.map((p) => Math.round(p.x)), [17, 50, 83], "each day at its column's centre");
  const stacked = E.chart(doc(), "2026-11-08");
  assert.deepEqual(stacked.bars.map((b) => b.total), c.total.points.map((p) => p.value));
});

test("K1: the legend toggles a line, a double-click isolates one and a second restores all", () => {
  let h = E.toggleLine({}, "mail");
  assert.deepEqual(h, { mail: true });
  assert.equal(E.lines(doc(), "2026-11-08", h).series.find((s) => s.activity === "mail").hidden, true);
  h = E.toggleLine(h, "mail");
  assert.deepEqual(h, {});
  const all = ["code", "mail", "rework"];
  h = E.isolateLine({}, "mail", all);
  assert.deepEqual(h, { code: true, rework: true });
  assert.deepEqual(E.isolateLine(h, "mail", all), {}, "isolating the one already alone shows every line again");
});

test("K1: a day's hover line lists every activity, largest first", () => {
  assert.equal(E.dayText(doc(), "2026-11-07", "2026-11-08"),
    "2026-11-07: 1.2k tokens · 0% building (code, tests, review) · busiest: mail — mail 900 · rework 300");
  assert.match(E.dayText(doc(), "2026-11-08", "2026-11-08"), /^Today so far: /);
});

test("K1: the drill-down: each agent's tokens and share, adding to 100%, subagents behind it", () => {
  const dr = E.drill(doc(), "code");
  assert.equal(dr.title, "code, by agent");
  assert.deepEqual(dr.agents.map((a) => [a.agent, a.weighted]), [["builders", 3600], ["pipes", 600]]);
  assert.equal(Math.round(dr.agents.reduce((n, a) => n + a.share, 0) * 1000) / 1000, 1);
  assert.deepEqual(dr.agents[0].subs, [{ sub: "test-maker", weighted: 600, share: 600 / 3600, text: "test-maker 600" }]);
  assert.equal(dr.agents[0].shareText, "86%");
});

test("K1: the drill-down's lines: the top five agents, the rest summed as others", () => {
  const d = doc();
  d.activity_by_agent.mail = {};
  ["a1", "a2", "a3", "a4", "a5", "a6", "a7"].forEach((a, i) => {
    d.activity_by_agent.mail[a] = { weighted: 700 - i * 100, subs: {}, days: { "2026-11-06": 700 - i * 100 } };
  });
  const dr = E.drill(d, "mail");
  assert.deepEqual(dr.lines.map((s) => s.agent), ["a1", "a2", "a3", "a4", "a5", "others"]);
  assert.equal(dr.lines[5].points[0].value, 300, "a6 200 + a7 100");
});

test("K1: an empty window says so", () => {
  const d = { days: [], activity_by_agent: {}, releases: [] };
  assert.equal(E.lines(d, "2026-11-08", {}).empty, true);
  assert.deepEqual(E.drill(d, "mail"), { title: "mail, by agent", empty: true, text: "No mail tokens in this window.",
    agents: [], lines: [] });
});

test("K1: the URL carries the open activity, and a link opens it", () => {
  assert.equal(E.activityHash("mail"), "#/efficiency?activity=mail");
  assert.equal(E.activityHash(null), "#/efficiency");
  assert.deepEqual(L.parseRoute("#/efficiency?activity=mail"), { view: "efficiency", id: null, query: { activity: "mail" } });
  assert.deepEqual(L.parseRoute("#/efficiency"), { view: "efficiency", id: null });
  assert.equal(E.activityOf(L.parseRoute("#/efficiency?activity=code%20x")), "code x");
  assert.equal(E.activityOf(L.parseRoute("#/efficiency")), null);
});

test("K1: the chart's mode, lines by default, remembered as said", () => {
  assert.equal(E.chartMode(null), "lines");
  assert.equal(E.chartMode("stacked"), "stacked");
  assert.equal(E.chartMode("pie"), "lines");
});

// ---- K2: by release
function rel() {
  const agent = (a, w, by) => ({ agent: a, weighted: w, proven: 4, tasks: 1, per_req: w / 4, per_task: w, by_activity: by,
    rework_share: 0, overhead_share: 0.1 });
  return [
    { release: "v17", carried: ["v16.7", "v16.8"], t0: Date.parse("2026-11-05T10:00:00Z") / 1000,
      t1: Date.parse("2026-11-07T09:00:00Z") / 1000, days: 1.96, short: false, current: false, weighted: 12000, proven: 12,
      tasks: 3, per_req: 1000, per_task: 4000, by_activity: { mail: 0.32, code: 0.25, tests: 0.18, spec: 0.1, review: 0.08,
        rework: 0.07 }, rework_share: 0.07, overhead_share: 0.2, gaps_build: 3, gaps_per_req: 0.25, change: null,
      by_agent: [agent("orchestrator", 4000, { mail: 0.32, other: 0.68 }), agent("builders", 8000, { code: 1 })] },
    { release: "v17.1", carried: [], t0: Date.parse("2026-11-07T09:00:00Z") / 1000, t1: Date.parse("2026-11-07T15:00:00Z") / 1000,
      days: 0.25, short: true, current: false, weighted: 900, proven: 0, tasks: 0, per_req: null, per_task: null,
      by_activity: { mail: 1 }, rework_share: 0, overhead_share: 1, gaps_build: 0, gaps_per_req: null, change: null, by_agent: [] },
    { release: "v17.2", carried: [], t0: Date.parse("2026-11-07T15:00:00Z") / 1000, t1: Date.parse("2026-11-09T15:00:00Z") / 1000,
      days: 2, short: false, current: true, weighted: 8000, proven: 10, tasks: 2, per_req: 800, per_task: 4000,
      by_activity: { code: 0.5, mail: 0.18, tests: 0.32 }, rework_share: 0, overhead_share: 0.1, gaps_build: 1,
      gaps_per_req: 0.1, change: -0.2, by_agent: [] }];
}

test("K2: one row per install, newest first, every column's text", () => {
  const t = E.releaseTable({ releases: rel() }, E.releaseInitial(), 0);
  assert.deepEqual(t.rows.map((r) => r.release), ["v17.2", "v17.1", "v17"]);
  const v17 = t.rows[2];
  assert.equal(v17.title, "carried v16.7, v16.8");
  assert.equal(v17.cells.installed, "2026-11-05 10:00");
  assert.equal(v17.cells.live, "2.0 d");
  assert.equal(t.rows[1].cells.live, "<1 day", "a window under a day is marked, its figures shown");
  assert.equal(t.rows[1].cells.perDay, "3.6k");
  assert.equal(v17.cells.perReq, "1k");
  assert.equal(v17.cells.mix, "mail 32% · code 25% · tests 18% · spec 10% · other 15%");
  assert.equal(t.rows[0].cells.change, "−20%");
  assert.equal(t.rows[0].changeTone, "good");
  assert.equal(v17.cells.change, "–", "withheld");
});

test("K2: the mix's shares, named and other, sum to 100%", () => {
  const parts = E.mixParts({ mail: 0.32, code: 0.25, tests: 0.18, spec: 0.1, review: 0.08, rework: 0.07 });
  assert.deepEqual(parts.map((p) => p.activity), ["mail", "code", "tests", "spec", "other"]);
  assert.equal(Math.round(parts.reduce((n, p) => n + p.share, 0) * 1000) / 1000, 1);
});

test("K2: every column sorts; overhead and gaps hidden by default; the picker shows them", () => {
  let s = E.releaseInitial();
  assert.deepEqual(s.hidden, ["overhead", "gaps"]);
  let t = E.releaseTable({ releases: rel() }, s, 0);
  assert.ok(!t.columns.some((c) => c.key === "overhead" || c.key === "gaps"));
  s = E.releaseSort(s, "perReq");
  t = E.releaseTable({ releases: rel() }, s, 0);
  assert.deepEqual(t.rows.map((r) => r.release), ["v17", "v17.2", "v17.1"], "largest first; none last");
  s = E.showColumn(s, "gaps", true);
  t = E.releaseTable({ releases: rel() }, s, 0);
  assert.ok(t.columns.some((c) => c.key === "gaps"));
  assert.equal(t.rows.find((r) => r.release === "v17").cells.gaps, "0.25");
});

test("K2: a row opens to the same columns per agent", () => {
  let s = E.releaseToggle(E.releaseInitial(), "v17");
  const v17 = E.releaseTable({ releases: rel() }, s, 0).rows.find((r) => r.release === "v17");
  assert.equal(v17.open, true);
  assert.deepEqual(v17.agents.map((a) => [a.agent, a.cells.mix]), [["builders", "code 100%"],
    ["orchestrator", "other 68% · mail 32%"]], "largest first; other is an activity too");
});

test("K2: the CSV holds the table as shown: its columns, numbers and no other field", () => {
  const csv = E.releaseCsv({ releases: rel() }, E.releaseInitial(), 0);
  const lines = csv.trim().split("\n");
  assert.equal(lines[0], "release,installed,live_days,tokens_per_day,per_requirement,per_task,mail,code,tests,spec,other,rework," +
    "did_nothing_share,change");                                    // v17.9 (K3): the wake-ups that did nothing, their share
  assert.equal(lines.length, 4);
  assert.equal(lines[3], "v17,2026-11-05 10:00,1.96,6122,1000,4000,0.32,0.25,0.18,0.1,0.15,0.07,,");
  assert.ok(!/carried|by_agent|\//.test(csv.replace(/[0-9]{4}-[0-9]{2}-[0-9]{2}/g, "")));
});

test("K1: on a narrow screen the day labels thin out to fit, today's always shown", () => {
  assert.equal(E.labelStep(28, 1300), 1, "a desktop: every day");
  assert.equal(E.labelStep(28, 340), 4, "a phone: every fourth");
  assert.equal(E.labelStep(0, 340), 1);
  assert.deepEqual([0, 1, 4, 27].map((i) => E.labelShown(i, 28, 4)), [true, false, true, true]);
});
