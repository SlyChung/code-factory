// v16.6 (K1): one meaning per word. static/board-logic.js and static/efficiency-logic.js, without a browser: the bar's
// stuck segment and its line, the summary's two kinds of stuck with the agents they name, the legend, and no estimate
// or rate built on a figure that isn't there.
const test = require("node:test");
const assert = require("node:assert/strict");
const B = require("../static/board-logic.js");
const E = require("../static/efficiency-logic.js");

const NO_FIGURE = "no figure yet (no requirement proven since the ledger began)";
// the owner's p1-clock1 on 11-09, with the split: 17 done, 12 waiting on a stale agent (some claimed, some planned)
const P = { done: 17, in_progress: 3, stuck: 12, held: 1, to_do: 5, total: 38, pct: 17 / 38 };

test("the bar: five segments, stuck in red whatever the goal's first hold; held keeps its own segment, never red", () => {
  const segs = B.segments(P, { kind: "stale", agent: "parcels" });
  assert.deepEqual(segs.map((s) => [s.key, s.n]), [["done", 17], ["in_progress", 3], ["stuck", 12], ["held", 1], ["to_do", 5]]);
  assert.equal(segs[2].cls, "seg-stuck tone-stuck");
  assert.doesNotMatch(segs[3].cls, /tone-stuck/, "a stale first hold no longer paints the held tasks red");
  assert.ok(Math.abs(segs.reduce((a, s) => a + s.frac, 0) - 1) < 1e-9);
  assert.equal(B.segments(P, { kind: "you" })[3].cls, "seg-held tone-you", "a held task waiting on you stays amber");
});

test("the bar's line names the stuck ones when there are any, and reads as before when there are none", () => {
  assert.equal(B.barLine(P), "17 of 38 tasks done · 3 in progress · 12 stuck · 1 held · 5 to do");
  assert.equal(B.barLine({ done: 2, in_progress: 3, stuck: 0, held: 2, to_do: 2, total: 9 }),
    "2 of 9 tasks done · 3 in progress · 2 held · 2 to do");
});

test("the summary: stuck said two ways, each naming its agents", () => {
  const d = { phase: { index: 1, of: 3 }, summary: { tasks: 38, you: 0, stuck: 12, stale: 12, loop: 0, stale_agents: ["parcels"],
    loop_agents: [], others: 9, moving: 3 } };
  const parts = B.summary(d);
  assert.equal(parts.map((p) => p.text).join(" · "),
    "phase 1 of 3 · 38 tasks · 0 waiting on you · 12 waiting on a stale agent · 0 in a loop · 9 waiting on others · 3 moving");
  const stale = parts.find((p) => /stale/.test(p.text));
  assert.deepEqual([stale.tone, stale.agents], ["stuck", ["parcels"]]);
  const loop = parts.find((p) => /loop/.test(p.text));
  assert.deepEqual([loop.tone, loop.agents], ["muted", []]);
  assert.equal(B.laneHref("parcels"), "#/lanes/parcels");
});

test("the legend says which segment is which", () => {
  const leg = B.legend();
  assert.deepEqual(leg.map((l) => l.key), ["done", "in_progress", "stuck", "held", "to_do"]);
  assert.match(leg[2].text, /stuck: waiting on a stale agent or in a loop, whatever its state/);
  assert.match(leg[3].text, /held, not stuck/);
});

test("the Roadmap's estimate: no figure yet when the collector has none, never a product with 0", () => {
  assert.equal(B.estimateText({ place: "planned", estimate: { label: "estimate", text: NO_FIGURE } }), "estimate: " + NO_FIGURE);
  assert.equal(B.estimateText({ place: "current", estimate: { label: "estimate", n: 165, per_req: 0, tokens: 0, range: [0, 0],
    share_pct: 0, weeks: null } }), "estimate: " + NO_FIGURE, "an older collector's 165 × 0");
  assert.equal(B.estimateText({ place: "planned", estimate: { label: "estimate", text: "not broken down yet" } }),
    "estimate · not broken down yet", "unchanged");
});

test("the Efficiency headline: no figure yet for a rate of 0 or none, by the same rule", () => {
  const base = { headline: { this: { per_req: 0, per_task: 0, share: null }, last: {}, change: null }, fit: {} };
  assert.equal(E.headline(base).value, "no figure yet");
  base.headline.this.per_req = null;
  assert.equal(E.headline(base).value, "no figure yet");
  base.headline.this.per_req = 2300;
  assert.equal(E.headline(base).value, "2.3k");
});
