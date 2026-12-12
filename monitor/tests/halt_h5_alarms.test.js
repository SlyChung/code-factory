// V20 (H5): no alarm fires because of a halt. The collector marks `held: true` what a halt raised (the watcher's alarm
// and silences, a stuck letter, the floor's red items: collector/health_source.py); Health shows each muted under
// "held while halted", never red and never on top as urgent, and nothing is removed. Ages that turn a letter or a link
// red leave halted time out.
const test = require("node:test");
const assert = require("node:assert/strict");
const HLG = require("../static/health-logic.js");
const WL = require("../static/work-logic.js");
const G = require("../static/mailgraph-logic.js");

const AT = (h) => new Date(Date.parse("2026-10-12T16:00:00Z") - h * 3600000).toISOString();
function doc() {
  return {
    now: "2026-10-12T12:00:00-04:00",
    watch: { alarm: { line: "5 of 9 agents silent", since: AT(1), cause: null, held: true },
      silent: [{ agent: "builders", since: "2026-10-12T11:00:00-04:00", held: true },
        { agent: "gauges", since: "2026-10-12T09:00:00-04:00" }], down: [], nolane: [] },
    floor: { findings: [{ tone: "red", what: "builders not working: 3 told, no reply", held: true }],
      stuck: [{ order: "job-7", task: "clock-t2", stage: "tests", since: "2026-10-12T11:00:00-04:00", held: true }],
      idle_free: [{ trade: "builders", hours: 30, free: "job-9", held: true }],
      board: { for_owner: [{ order: "job-11", agent: "gauges", why: "held 30 h", held: true }] } },
    stuck: [{ agent: "builders", letter: "2026-10-12-orchestrator-clock-t2-go.md", pokes: 3,
      since: "2026-10-12T11:00:00-04:00", held: true }],
  };
}

test("what the halt raised is never red: only what was there before it stays red", () => {
  const red = HLG.signals(doc()).filter((s) => s.tone === "red").map((s) => s.text);
  assert.deepEqual(red, ["gauges: not answering since 09:00 (session up)"]);
});

test("each held item is still shown, muted, under held while halted", () => {
  const held = HLG.signals(doc()).filter((s) => s.kind === "held");
  assert.equal(held.length, 7);
  assert.ok(held.every((s) => s.tone === "" && /^held while halted: /.test(s.text)), JSON.stringify(held));
  const texts = held.map((s) => s.text);
  assert.ok(texts.includes("held while halted: alarm: 5 of 9 agents silent"), texts.join("\n"));
  assert.ok(texts.includes("held while halted: builders: not answering since 11:00 (session up)"));
  assert.ok(texts.includes("held while halted: builders not working: 3 told, no reply"));
  assert.ok(texts.includes("held while halted: held 30 h: job-11 (gauges)"));
  assert.ok(texts.some((t) => /^held while halted: stuck: builders has not answered /.test(t)));
});

test("a held alarm is not urgent: nothing held goes on top in red, and no stuck summary for held letters", () => {
  const top = HLG.layoutSignals(doc()).top;
  assert.deepEqual(top.filter((s) => s.tone === "red").map((s) => s.text), ["gauges: not answering since 09:00 (session up)"]);
  assert.ok(!top.some((s) => s.kind === "stuck"), "every stuck letter is held");
  const h = top.find((s) => s.kind === "held");
  assert.deepEqual([h.tone, h.text], ["", "held while halted: 7 lines"]);
});

test("never halted: nothing is marked, nothing changes", () => {
  const d = JSON.parse(JSON.stringify(doc()), (k, v) => (k === "held" ? undefined : v));
  assert.ok(!HLG.signals(d).some((s) => s.kind === "held"));
  assert.ok(HLG.signals(d).filter((s) => s.tone === "red").length >= 6);
});

test("unfiled over a day leaves halted time out", () => {
  const base = { now: "2026-10-12T12:00:00-04:00", days: [{ d: "2026-10-12", today: true, files: 1, open: 0 }],
    stuck: [{ agent: "builders", letter: "x.md", since: AT(30) }] };
  assert.match(WL.mailView(base, []).unfiled, /^Unfiled over a day: 1 /);
  const halted = Object.assign({}, base, { halt: { halted: false, spans: [{ from: AT(28), to: AT(10) }] } });
  assert.match(WL.mailView(halted, []).unfiled, /^Unfiled over a day: none /, "30 h waited, 18 of them halted");
});

test("a mail link goes red on time waited, not time halted", () => {
  const snap = { factory: { owner: { mailbox: "owner" }, roster: [{ name: "builders" }, { name: "gauges" }], mail_old_hours: 24 },
    mail_edges: [{ from: "builders", to: "gauges", count: 1, unread: 1, read: 0, owed: 1, oldest: AT(30), oldest_unread: AT(30),
      letters: [{ t: AT(30), unread: true, owed: true }] }] };
  const now = Date.parse("2026-10-12T16:00:00Z");
  assert.equal(G.graph(snap, now).links[0].red, true);
  snap.halt = { halted: false, spans: [{ from: AT(28), to: AT(10) }] };
  const l = G.graph(snap, now).links[0];
  assert.equal(l.red, false);
  assert.equal(Math.round(l.ageSec / 3600), 30, "its age is still the letter's own");
});
