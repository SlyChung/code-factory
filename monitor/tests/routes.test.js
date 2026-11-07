// v15.4 (K2): the Routes panel on the Mail screen (static/routes-logic.js): two sender-by-mailbox matrices side by
// side, each with a dropdown of periods; the left defaults to the version before the current one, the right to current.
// Cells are letters per working day on one scale shared by both; a period with no whole working day shows raw counts and
// "so far, N hours". No DOM.
const test = require("node:test");
const assert = require("node:assert/strict");
const R = require("../static/routes-logic.js");

const PERIODS = [
  { id: "v15", release: "v15", hours: 96, working_days: 3, total: 120 },
  { id: "v15.3", release: "v15.3", hours: 30, working_days: 1, total: 45 },
  { id: "current", release: "v16", hours: 6, working_days: 0, total: 30 },
];

function doc(over) {
  return Object.assign({
    period: "v15.3", release: "v15.3", hours: 30, working_days: 1, total: 45, working_total: 40, partial: false,
    per_working_day: 40, owner_share: 0.25, owner: "amelia", busiest: { from: "conductor", to: "keeper", n: 30 },
    senders: ["conductor", "keeper"], mailboxes: ["keeper", "amelia"],
    cells: [{ from: "conductor", to: "keeper", n: 30, wd: 28, per_day: 28 }, { from: "keeper", to: "amelia", n: 15, wd: 12, per_day: 12 }],
    periods: PERIODS,
  }, over || {});
}

const PARTIAL = doc({ period: "current", release: "v16", hours: 6, working_days: 0, total: 30, working_total: 0, partial: true,
  per_working_day: null, owner_share: 0, busiest: { from: "conductor", to: "keeper", n: 30 }, senders: ["conductor"],
  mailboxes: ["keeper"], cells: [{ from: "conductor", to: "keeper", n: 30, wd: 0, per_day: null }] });

test("the left defaults to the version before current, the right to current", () => {
  assert.deepEqual(R.defaults(PERIODS), { left: "v15.3", right: "current" });
  assert.deepEqual(R.defaults([PERIODS[2]]), { left: "current", right: "current" }, "one period: both sides show it");
  assert.deepEqual(R.defaults([]), { left: null, right: null });
});

test("the state machine: periods, then a document per side; a pick asks for that side again", () => {
  let s = R.initial();
  assert.deepEqual([s.state, R.wanted(s)], ["idle", []]);
  s = R.reduce(s, { type: "doc", side: "right", doc: PARTIAL });            // the first read is current's, for the list
  assert.deepEqual([s.left, s.right], ["v15.3", "current"]);
  assert.deepEqual(R.wanted(s), ["left"], "the left period is read next");
  s = R.reduce(s, { type: "doc", side: "left", doc: doc() });
  assert.deepEqual([s.state, R.wanted(s)], ["ready", []]);
  s = R.reduce(s, { type: "pick", side: "left", id: "v15" });
  assert.deepEqual([s.left, R.wanted(s)], ["v15", ["left"]]);
  s = R.reduce(s, { type: "error", side: "left", text: "no period v15" });
  assert.equal(s.errors.left, "no period v15");
  assert.deepEqual(R.wanted(s), [], "an error is not asked again until the next pick");
  assert.equal(R.query("v15.3"), "?period=v15.3");
  assert.equal(R.query("v15@2026-11-05"), "?period=v15%402026-11-05");
});

test("cells show letters per working day, coloured on one scale shared by both matrices; hover has the raw count", () => {
  const left = doc(), right = doc({ period: "current", release: "v16", per_working_day: 70, working_total: 70,
    cells: [{ from: "conductor", to: "keeper", n: 60, wd: 56, per_day: 56 }] });
  const max = R.scale([left, right]);
  assert.equal(max, 56);
  const m = R.matrix(left, max);
  assert.deepEqual(m.cols, ["keeper", "amelia"]);
  assert.deepEqual(m.rows.map((r) => r.sender), ["conductor", "keeper"]);
  const c = m.rows[0].cells[0];
  assert.deepEqual([c.text, c.level, c.title], ["28.0", 3, "conductor → keeper: 30 letters, 28 on 1 working day"]);
  assert.deepEqual(m.rows[0].cells[1], { to: "amelia", text: "", level: 0, title: "conductor → amelia: none" });
  assert.equal(R.matrix(right, max).rows[0].cells[0].level, 5);
});

test("a period with no whole working day shows raw counts and so far, N hours, never a per-day figure", () => {
  const m = R.matrix(PARTIAL, 30);
  assert.equal(m.partial, true);
  assert.equal(m.note, "so far, 6 hours: raw counts, no whole working day yet");
  assert.deepEqual([m.rows[0].cells[0].text, m.rows[0].cells[0].title], ["30", "conductor → keeper: 30 letters"]);
  assert.deepEqual(m.summary, ["30 letters so far, in 6 hours", "0% filed to amelia", "busiest: conductor → keeper, 30"]);
});

test("below each matrix: letters per working day, the share filed to the owner, the busiest route", () => {
  assert.deepEqual(R.matrix(doc(), 30).summary, ["40.0 letters per working day (1 working day)", "25% filed to amelia",
    "busiest: conductor → keeper, 30"]);
  assert.deepEqual(R.matrix(doc({ total: 0, cells: [], senders: [], mailboxes: [], busiest: null, owner_share: null,
    per_working_day: null, working_days: 0, partial: true, hours: 2 }), 1).summary, ["no letters in 2 hours"]);
});

test("the dropdown names each period by its release, current with its own", () => {
  assert.deepEqual(R.options(PERIODS), [{ id: "v15", label: "v15 · 96 h · 3 working days" },
    { id: "v15.3", label: "v15.3 · 30 h · 1 working day" }, { id: "current", label: "current (v16) · since the install, 6 h" }]);
});

test("a past period with no whole working day says its hours, not so far", () => {
  const past = Object.assign({}, PARTIAL, { period: "v15.2", release: "v15.2", hours: 7 });
  const m = R.matrix(past, 30);
  assert.equal(m.note, "7 hours: raw counts, no whole working day");
  assert.equal(m.summary[0], "30 letters in 7 hours");
});
