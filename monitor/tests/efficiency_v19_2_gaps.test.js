// v19.2 addendum, A8: the hours holding a row the ledger fault wrote (marked by `factory ledger repair`, left out of every
// figure) show on every chart over time, through the timeline each one draws: a gap is never read as a quiet time.
//
//   node --test tests/efficiency_v19_2_gaps.test.js     (in monitor/)
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const E = require("../static/efficiency-logic.js");

const T = Date.UTC(2026, 10, 20), H = 3600000;

test("each marked span inside the window is a gap, placed and titled; one outside is not", () => {
  const tl = { incomplete: [
    { from: new Date(T + 10 * H).toISOString(), to: new Date(T + 13 * H).toISOString() },
    { from: new Date(T - 5 * H).toISOString(), to: new Date(T - 4 * H).toISOString() }] };
  const g = E.timeline(tl, T, T + 24 * H, T + 24 * H, 0);
  assert.equal(g.gaps.length, 1);
  assert.ok(Math.abs(g.gaps[0].left - 10 / 24 * 100) < 1e-9);
  assert.ok(Math.abs(g.gaps[0].width - 3 / 24 * 100) < 1e-9);
  assert.match(g.gaps[0].title, /incomplete/);
  assert.match(g.gaps[0].title, /left out/);
});

test("a span that runs past the window is cut to it", () => {
  const tl = { incomplete: [{ from: new Date(T + 20 * H).toISOString(), to: new Date(T + 30 * H).toISOString() }] };
  const g = E.timeline(tl, T, T + 24 * H, T + 24 * H, 0);
  assert.ok(Math.abs(g.gaps[0].left + g.gaps[0].width - 100) < 1e-9);
});

test("History and Efficiency draw the gaps", () => {
  const app = fs.readFileSync(path.join(__dirname, "..", "static", "app.js"), "utf8");
  const eff = fs.readFileSync(path.join(__dirname, "..", "static", "efficiency.js"), "utf8");
  const css = fs.readFileSync(path.join(__dirname, "..", "static", "app.css"), "utf8");
  assert.match(app, /g\.gaps\.forEach/);
  assert.match(eff, /g\.gaps\.forEach/);
  assert.match(css, /\.htl-gap/);
  assert.match(css, /\.ef-gap/);
});
