// v17.11 (K1, K3): Health reads top to bottom. A summary on top, the long list last; a long list folds.
const test = require("node:test");
const assert = require("node:assert/strict");
const H = require("../static/health-logic.js");
const S = require("./_samples.js");
H.configure(S.factory());

const NOW = "2026-11-21T12:00:00-05:00";
const ago = (days) => new Date(Date.parse(NOW) - days * 86400000).toISOString();
// 41 stuck letters across two agents: 40 for one (the oldest 19 days), 1 for another
function stuck() {
  const out = [];
  for (let i = 0; i < 40; i++) out.push({ agent: "builders", letter: "2026-11-0" + (i % 9 + 1) + "-orchestrator-n" + i + ".md", pokes: 3, since: ago(19 - (i % 10)) });
  out.push({ agent: "readers", letter: "2026-11-20-vault-x.md", pokes: 3, since: ago(1) });
  return out;
}

// ---------------------------------------------------------------- K1
test("K1: one summary line for 41 stuck letters across two agents", () => {
  const top = H.layoutSignals({ now: NOW, stuck: stuck() }).top;
  assert.deepEqual(top.map((s) => [s.kind, s.text, s.more]), [["stuck", "stuck: 41 letters, 2 agents, the oldest 19 d", "stuck"]]);
  const one = H.layoutSignals({ now: NOW, stuck: [stuck()[40]] }).top;
  assert.equal(one[0].text, "stuck: 1 letter, 1 agent, the oldest 1 d");
});

test("K1: the last section groups the stuck letters by agent, oldest first, and folds an agent's at 8", () => {
  const last = H.layoutSignals({ now: NOW, stuck: stuck() }).last;
  assert.equal(last.length, 1);
  assert.equal(last[0].kind, "stuck");
  assert.deepEqual(last[0].groups.map((g) => [g.agent, g.rows.length]), [["builders", 40], ["readers", 1]]);
  const ages = last[0].groups[0].rows.map((r) => r.since);
  assert.deepEqual(ages, ages.slice().sort(), "oldest first");
  const f = H.fold(last[0].groups[0].rows, false);
  assert.deepEqual([f.shown.length, f.total, f.toggle], [8, 40, "show all 40"]);
  assert.deepEqual([H.fold(last[0].groups[1].rows, false).toggle], [null]);
});

test("K1: a part that keeps failing, the alarm and \"not counted\" stay in full on top", () => {
  const doc = { now: NOW, stuck: stuck(),
    failing: [{ source: "letters", since: ago(1), error: "OSError" }],
    watch: { alarm: { line: "the fleet is silent" } },
    not_counted: [{ agent: "keeper", calls: 40, last_usage: null }, { agent: "builders", calls: 12, last_usage: null }] };
  const top = H.layoutSignals(doc).top;
  const kinds = top.map((s) => s.kind);
  assert.equal(kinds.filter((k) => k === "meter").length, 2, "each not-counted line in full");
  assert.ok(top.some((s) => s.kind === "failing" && !s.more));
  assert.ok(top.some((s) => s.kind === "watch" && /^alarm: /.test(s.text) && !s.more));
  assert.equal(kinds[kinds.length - 1], "stuck", "the urgent ones first, then the summaries");
});

test("K1: nothing is removed: a kind of several lines is one summary line on top and every line at the end", () => {
  const doc = { now: NOW, mailboxes: [{ mailbox: "keeper", count: 3 }, { mailbox: "builders", count: 2, finished: 1 }] };
  const L = H.layoutSignals(doc);
  assert.deepEqual(L.top.map((s) => [s.text, s.tone, s.more]), [["mailboxes: 2 lines", "amber", "mailbox"]]);
  assert.deepEqual(L.last[0].rows.map((r) => r.text), ["keeper: 3 waiting", "builders: 2 waiting · 1 finished (factory mail sweep files them)"]);
  const single = H.layoutSignals({ now: NOW, mailboxes: [{ mailbox: "keeper", count: 3 }] });
  assert.deepEqual([single.top[0].text, single.top[0].more, single.last.length], ["keeper: 3 waiting", undefined, 0]);
});

// ---------------------------------------------------------------- K3
const rows = (n) => Array.from({ length: n }, (_, i) => ({ text: "row " + i }));

test("K3: a list folds at 9 rows and not at 8", () => {
  assert.deepEqual(H.fold(rows(8), false), { shown: rows(8), total: 8, more: 0, toggle: null });
  const f = H.fold(rows(9), false);
  assert.deepEqual([f.shown.length, f.more, f.toggle], [8, 1, "show all 9"]);
  const o = H.fold(rows(9), true);
  assert.deepEqual([o.shown.length, o.toggle], [9, "show fewer"]);
  assert.equal(H.FOLD_ROWS, 8);
});

test("K3: rows that differ only by date are one row with a count, opening to the dates", () => {
  const letters = [];
  for (let i = 0; i < 14; i++) letters.push({ d: "2026-11-" + String(7 + i).padStart(2, "0"), sender: "builders", to: "orchestrator", found: "YAML front matter" });
  letters.push({ d: "2026-11-19", sender: "readers", to: "keeper", found: "no header" });
  const g = H.groupLetters(letters);
  assert.deepEqual(g.map((r) => [r.text, r.count]), [["from builders to orchestrator · YAML front matter · 11-20 × 14", 14],
    ["from readers to keeper · no header · 11-19", 1]]);
  assert.equal(g[0].dates.length, 14);
  assert.equal(g[0].dates[0], "2026-11-20", "newest first");
});

test("K3: a list follows the window chosen at the top", () => {
  const d = { days: [], formatLetters: [] };
  for (let i = 1; i <= 30; i++) {
    const day = "2026-10-" + String(i).padStart(2, "0");
    d.days.push({ d: day, wd: true, files: 30, badFormat: 1 });
    d.formatLetters.push({ d: day, sender: "s" + (i % 3), to: "vault", found: "no header" });
  }
  const P = H.prepare(d);
  const letters = (key) => H.conventions(P, H.windowOf(P, key)).filter((c) => c.id === "badFormat")[0].letters;
  assert.equal(letters("30d").length, 30);
  assert.equal(letters("7d").length, 7);
  assert.equal(H.groupLetters(letters("7d")).reduce((n, r) => n + r.count, 0), 7);
});

test("K3: opening a list keeps its box's height, so the panel below keeps its place (the layout helper)", () => {
  for (const n of [3, 8, 9, 40, 213]) {
    assert.equal(H.listBox(n, true).rows, H.listBox(n, false).rows, n + " rows");
    assert.equal(H.listBox(n, true).scroll, n > 8);
  }
  assert.equal(H.listBox(40, false).rows, 8);
  assert.equal(H.listBox(3, false).rows, 3);
});
