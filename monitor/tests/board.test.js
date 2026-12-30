// static/board-logic.js: the Board screen's pure functions (v11), over the board sample as the collector builds it.
const test = require("node:test");
const assert = require("node:assert/strict");
const S = require("./_samples.js");
const B = require("../static/board-logic.js");

const doc = () => S.load("fleet-monitor-board", "sample-board.json");
const task = (d, id) => d.tasks.find((t) => t.id === id);

test("today is the collector's date, never the browser's; ages are whole days", () => {
  const d = doc();
  assert.equal(B.today(d), "2026-10-30");
  assert.equal(B.age("2026-10-27", "2026-10-30"), "3 d");
  assert.equal(B.age("2026-10-30", "2026-10-30"), "today");
  assert.equal(B.age(null, "2026-10-30"), "");
});

test("a target reads as a month, a day or later", () => {
  assert.equal(B.target("2026-11"), "Nov 2026");
  assert.equal(B.target("2026-11-20"), "20 Nov 2026");
  assert.equal(B.target("later"), "later");
  assert.equal(B.target(null), "no target");
});

test("the week's change: purple when up, muted when flat, down or unknown", () => {
  assert.deepEqual(B.week(0.11), { text: "+11% this week", tone: "good" });
  assert.deepEqual(B.week(0), { text: "no change this week", tone: "muted" });
  assert.deepEqual(B.week(-0.05), { text: "−5% this week", tone: "muted" });
  assert.deepEqual(B.week(null), { text: "no figure for this week", tone: "muted" });
});

test("every hold source becomes its box: kicker, text, mono sub-line and link", () => {
  const d = doc(), day = B.today(d);
  const subjects = { "2026-10-27-pipeworks-t10-which-size-unit": "Which unit for the store's size" };
  const sub = (id) => subjects[id] || null;
  // the owner, 18:42: every letter hold says which letter it is (subject, wo-<n>, sender, date; a link to yours)
  const you = B.holdBox(task(d, "p1-t10-builders").holds[0], day, sub);
  assert.deepEqual(you, { tone: "you", kicker: "WAITING ON YOU", text: "Which unit for the store's size",
    sub: "from pipeworks · 2026-10-27 · 3 d", letter: "2026-10-27-pipeworks-t10-which-size-unit",
    href: "#/mail/2026-10-27-pipeworks-t10-which-size-unit" });
  const plain = Object.assign({}, task(d, "p1-t10-builders").holds[0], { subject: null, order: "wo7" });
  assert.deepEqual([B.holdBox(plain, day, sub).text, B.holdBox(plain, day, sub).sub],
    ["(no subject)", "from pipeworks · " + "wo7 · 2026-10-27 · 3 d"]);
  const run = B.holdBox(task(d, "p1-t5-builders").holds[0], day, sub);
  assert.deepEqual([run.kicker, run.text, run.sub, run.href], ["WAITING ON YOU", "run the ledger's load test, which needs root", "run request · 2 d", null]);
  const agent = B.holdBox(task(d, "p1-t9-builders").holds[0], day, sub);
  assert.deepEqual([agent.tone, agent.kicker, agent.text, agent.sub, agent.letter, agent.href],
    ["other", "WAITING ON", "The old tests that read the ledger", "to parcels · from pipeworks · 2026-10-28 · 2 d",
     "2026-10-28-pipeworks-t9-old-test-list", null]);
  const design = B.holdBox(task(d, "p1-t7-builders").holds[0], day, sub);
  assert.deepEqual([design.text, design.sub], ["What a restart may lose", "to design session design_bench · from vault · 2026-10-26 · 4 d"]);
  const second = Object.assign({}, task(d, "p1-t9-builders").holds[0], { subject: "Which index", letter: "2026-10-29-pipeworks-t9-x", since: "2026-10-29" });
  assert.notDeepEqual([B.holdBox(second, day, sub).text, B.holdBox(second, day, sub).sub], [agent.text, agent.sub],
    "two letters on one task to one agent read differently");
  const blocked = B.holdBox(task(d, "p1-t8-builders").holds[0], day, sub);
  assert.deepEqual([blocked.kicker, blocked.href], ["BLOCKED BY A TASK", "#/board/p1-t7-builders"]);
  const loop = B.holdBox({ kind: "loop", agents: ["parcels", "pipeworks"] }, day, sub);
  assert.deepEqual([loop.tone, loop.kicker, loop.href], ["stuck", "LOOP", "#/mail"]);
  const stale = B.holdBox({ kind: "stale", agent: "parcels" }, day, sub);
  assert.deepEqual([stale.tone, stale.kicker], ["stuck", "STALE AGENT"]);
  const sign = B.holdBox({ kind: "you", source: "signoff", mail_id: "2026-10-29-vault-p1-clock2-ready" }, day, sub);
  assert.deepEqual([sign.kicker, sign.href], ["READY FOR YOUR SIGN-OFF", "#/mail/2026-10-29-vault-p1-clock2-ready"]);
});

test("a row's edge: broken red, first hold's tone, purple while moving, plain otherwise", () => {
  const d = doc();
  assert.equal(B.rowTone(task(d, "p1-t2-builders")), "stuck");
  assert.equal(B.rowTone(task(d, "p1-t3-builders")), "plain");
  assert.equal(B.rowTone(task(d, "p1-t4-builders")), "moving");
  assert.equal(B.rowTone(task(d, "p1-t5-builders")), "you");
  assert.equal(B.rowTone(task(d, "p1-t9-builders")), "other");
  assert.equal(B.rowTone(task(d, "p1-t7-builders")), "other");
});

test("the bar: its segments in order, the held one amber when the goal's first hold is on you, and its line", () => {
  const g = doc().goal;
  const segs = B.segments(g.progress, g.first_hold);
  // v16.6 (K1): a stuck segment (none stuck in the sample) between in progress and held
  assert.deepEqual(segs.map((s) => [s.key, s.n]), [["done", 2], ["in_progress", 3], ["stuck", 0], ["held", 2], ["to_do", 2]]);
  assert.equal(segs[3].cls, "seg-held tone-you");
  assert.ok(Math.abs(segs.reduce((a, s) => a + s.frac, 0) - 1) < 1e-9);
  assert.equal(B.barLine(g.progress), "2 of 9 tasks done · 3 in progress · 2 held · 2 to do");
  assert.equal(B.pct(g.progress.pct), "22%");
  assert.equal(B.barLine({ total: 0 }), "no tasks yet");
});

test("the summary line and its colours", () => {
  const parts = B.summary(doc());
  // v16.6 (K1): "stuck" said two ways
  assert.equal(parts.map((p) => p.text).join(" · "), "phase 2 of 4 · 9 tasks · 2 waiting on you · 0 waiting on a stale agent · 0 in a loop · 3 waiting on others · 2 moving · 1 broken");
  assert.deepEqual(parts.map((p) => p.tone), ["plain", "plain", "you", "muted", "muted", "plain", "moving", "stuck"]);
  const none = B.summary({ phase: { index: null, of: 4 }, summary: { tasks: 0 } });
  assert.equal(none[0].text, "no phase under way");
});

test("a requirement's result reads as words, with its tone", () => {
  const d = doc();
  const reqs = (id) => task(d, id).requirements;
  assert.deepEqual(reqs("p1-t2-builders").map((r) => B.resultLabel(r)), ["failing", "replaced by t3-r1"]);
  assert.deepEqual(reqs("p1-t4-builders").map((r) => B.resultLabel(r)), ["pending", "waiting on your run"]);
  assert.equal(B.resultLabel(reqs("p1-t7-builders")[0]), "no record yet");
  assert.deepEqual(reqs("p1-t4-builders").map((r) => B.resultTone(r)), ["muted", "you"]);
  assert.equal(B.resultTone(reqs("p1-t2-builders")[0]), "stuck");
});

test("the sender of a letter comes from its Mail id", () => {
  assert.equal(B.senderOf("2026-10-27-pipeworks-t10-which-size-unit"), "pipeworks");
  assert.equal(B.senderOf("not-a-letter"), null);
});

// ---------------------------------------------------------------- the Roadmap's spine
const road = () => S.load("fleet-monitor-board", "sample-roadmap.json");
const shape = (items) => items.map((i) => i.type === "goal" ? i.place + ":" + i.goal.id : i.type === "upgrade" ? "upgrade:" + i.up.short
  : i.type + ":" + (i.text || ""));

test("the spine: accomplished by sign-off day with the upgrades among them, under month headers; Now; current; planned along after:", () => {
  const items = B.spine(road());
  assert.deepEqual(shape(items), ["month:SEPTEMBER 2026", "accomplished:p1-clock1", "month:OCTOBER 2026", "upgrade:v10",
    "now:NOW · PHASE 2 OF 4", "current:p1-clock2", "planned:p1-clock3", "planned:p1-ledger1"]);
  const by = (id) => items.find((i) => i.goal && i.goal.id === id);
  assert.deepEqual(by("p1-clock1").date, ["Mon 28 Sep", "signed off"]);
  assert.deepEqual(by("p1-clock2").date, ["since Mon 05 Oct", "25 days"]);
  assert.deepEqual([by("p1-clock3").date, by("p1-ledger1").date], [["Dec 2026", "target"], ["later", "target"]]);
  assert.equal(items.find((i) => i.type === "now").main, "Fri 30 Oct");
  assert.deepEqual(by("p1-clock1").marker, { kind: "filled", fill: 1, tone: "moving" });
  assert.equal(by("p1-clock2").marker.kind, "fill");
  assert.equal(by("p1-clock2").marker.tone, "you", "held on you: the marker is amber, as the Board's row");
  assert.ok(Math.abs(by("p1-clock2").marker.fill - 2 / 9) < 1e-9);
  assert.equal(by("p1-clock3").marker.kind, "dashed");
});

test("the toggles hide their part; Now stays and says what is under it", () => {
  const d = road();
  assert.deepEqual(B.placeCounts(d), { accomplished: 1, current: 1, planned: 2 });
  const noPast = shape(B.spine(d, { accomplished: false, current: true, planned: true }));
  assert.ok(!noPast.some((s) => /^(month|accomplished|upgrade):/.test(s)), "the upgrades go with the accomplished");
  assert.deepEqual(shape(B.spine(d, { accomplished: false, current: false, planned: false })),
    ["now:NOW · PHASE 2 OF 4", "empty:The current phase is hidden."]);
  d.goals = d.goals.filter((g) => g.place !== "current");
  assert.deepEqual(shape(B.spine(d, { accomplished: false, current: true, planned: false })),
    ["now:NOW · NO PHASE UNDER WAY", "empty:Nothing in progress."]);
});

test("an accomplished goal with no date goes last among them, under its own header", () => {
  const d = road();
  d.goals.splice(1, 0, Object.assign({}, d.goals[0], { id: "p1-clock0", accomplished: null }));
  const s = shape(B.spine(d));
  assert.deepEqual(s.slice(0, 6), ["month:SEPTEMBER 2026", "accomplished:p1-clock1", "month:OCTOBER 2026", "upgrade:v10",
    "month:DATE UNKNOWN", "accomplished:p1-clock0"]);
  assert.deepEqual(B.spine(d).find((i) => i.goal && i.goal.id === "p1-clock0").date, ["no date", "signed off"]);
});

test("a phase ready for review: its marker is amber whatever its tasks hold", () => {
  const d = road();
  const g = d.goals.find((x) => x.place === "current");
  g.signoff = { mail_id: null }; g.first_hold = null;
  assert.equal(B.spine(d).find((i) => i.place === "current").marker.tone, "you");
});

// ---------------------------------------------------------------- visible(): the run console's, ported (W4)
const CASES = JSON.parse(require("node:fs").readFileSync(require("node:path").join(__dirname, "visible-cases.json"), "utf8")).cases;

test("visible() writes out every case as the console does, from the names the collector sends", () => {
  assert.ok(CASES.length >= 10);
  for (const c of CASES) assert.deepEqual(B.visible(c.text, c.names), [c.shown, c.odd], c.why);
});

test("visible() with no names still writes every odd character out, by code point", () => {
  assert.deepEqual(B.visible("a‮b", {}), ["a<U+202E>b", 1]);
  assert.deepEqual(B.visible("ok \u{1F600}", null), ["ok <U+1F600>", 1]);
});

test("a waiting request's row: its line, the root mark, the owner-run test, its age", () => {
  const q = S.load("fleet-monitor-board", "sample-board.json").queue[0];
  const r = B.requestRow(q, "2026-10-30");
  assert.deepEqual(r, { id: "2026-10-28-parcels-t5-load-test", task: "p1-t5-builders", from: "parcels",
    purpose: "run the ledger's load test, which needs root", user: "root", root: true, age: "2 d",
    test: "owner-run test → p1-t5-builders-load.txt · notify inspector" });
  const plain = B.requestRow(Object.assign({}, q, { user: "amelia", root: false, output: null, notify: null, owner_test: false }), "2026-10-30");
  assert.equal(plain.test, null);
});

// ---------------------------------------------------------------- review of #2, item 7: what the inspector reported
test("the sign-off line: the phase's own requirements as the inspector recorded them", () => {
  const g = (reqs) => ({ requirements: reqs });
  assert.equal(B.signoffLine(g([{ id: "p1-a1-r1", result: "passing", commit: "abc1234" }, { id: "p1-a1-r2", result: "passing", commit: "abc1234" },
    { id: "p1-a1-r3", result: "passing", commit: "abc1234" }])), "3 of 3 requirements passing at abc1234");
  assert.equal(B.signoffLine(g([{ id: "p1-a1-r1", result: "passing", commit: "abc1234" }, { id: "p1-a1-r2", result: "failing", commit: "def5678" }])),
    "1 of 2 requirements passing");
  assert.equal(B.signoffLine(g([{ id: "p1-a1-r1", result: null, commit: null }])), "no record from the inspector yet");
  assert.equal(B.signoffLine(g([])), "no requirements of its own");
});

// ---------------------------------------------------------------- the review of #2: the banner and the phase's breaks
test("the banner names the phase's own breaks, linking to the task", () => {
  assert.equal(B.bannerBreaks({ broken: [] }), null);
  assert.deepEqual(B.bannerBreaks({ broken: ["t2-r1"], broken_task: "p1-t2-builders" }), { text: "1 requirement broken in this phase: t2-r1", href: "#/board/p1-t2-builders" });
  assert.deepEqual(B.bannerBreaks({ broken: ["t2-r1", "t5-r3"], broken_task: "p1-t2-builders" }),
    { text: "2 requirements broken in this phase: t2-r1, t5-r3", href: "#/board/p1-t2-builders" });
});

test("v14.2 K1: upgrades on one day stand in release order on the spine, numeric by part", () => {
  const d = road();
  d.upgrades = ["v2.14.10", "v2.14.2", "v2.14.0"].map((r) => ({ d: "2026-10-20", short: r, name: "release " + r, kind: "mail", status: "" }));
  const ups = B.spine(d).filter((i) => i.type === "upgrade").map((i) => i.up.short);
  assert.deepEqual(ups, ["v2.14.0", "v2.14.2", "v2.14.10"]);
});

test("v14.2 K2: a card with phase: reads PHASE <n> · <title>, its ID beside; one without reads as before", () => {
  assert.deepEqual(B.cardHead({ id: "p1-clock2", title: "The store commits each tick", phase: "1.5" }),
    { phase: "PHASE 1.5", title: "The store commits each tick", id: "p1-clock2" });
  assert.deepEqual(B.cardHead({ id: "p1-clock2", title: "The store commits each tick", phase: null }),
    { phase: null, title: "The store commits each tick", id: "p1-clock2" });
  assert.deepEqual(B.cardHead({ id: "p1-clock2", title: "The store commits each tick" }).phase, null);
});

test("v14.2 K2: NOW · PHASE i OF n uses the current goal's phase:, of the highest phase on the line", () => {
  const d = road();
  const phases = { "p1-clock1": "8", "p1-clock2": "8b", "p1-clock3": "9", "p1-ledger1": "10" };
  d.goals.forEach((g) => { g.phase = phases[g.id]; });
  assert.equal(B.spine(d).find((i) => i.type === "now").text, "NOW · PHASE 8b OF 10");
  d.goals.forEach((g) => { if (g.id === "p1-ledger1") g.phase = null; });
  assert.equal(B.spine(d).find((i) => i.type === "now").text, "NOW · PHASE 8b OF 9", "the highest phase given");
  d.goals.forEach((g) => { if (g.id === "p1-clock2") g.phase = null; });
  assert.equal(B.spine(d).find((i) => i.type === "now").text, "NOW · PHASE 2 OF 4", "the current goal has none: as before");
  const s = B.summary({ phase: { index: "1", of: "3" }, summary: { tasks: 0 } });
  assert.equal(s[0].text, "phase 1 of 3", "the Board's summary reads the doc's phase as given");
});

test("v15 K7: a planned goal's card reads its estimate; one with no tasks reads not broken down yet", () => {
  assert.equal(B.estimateText({ place: "planned", estimate: { label: "estimate", n: 10, per_req: 225000, tokens: 2250000,
    range: [2000000, 3000000], share_pct: 0.1125, weeks: 0.5 } }),
    "estimate · 10 requirements × 225k = 2.25M (2M–3M) · 0.11% of a week · 0.5 weeks at the recent rate");
  assert.equal(B.estimateText({ place: "current", estimate: { label: "estimate", n: 4, per_req: 225000, tokens: 900000,
    range: [800000, 1200000], share_pct: null, weeks: 0.2 } }),
    "estimate for the 4 requirements left · 4 × 225k = 900k (800k–1.2M) · 0.2 weeks at the recent rate");
  assert.equal(B.estimateText({ place: "planned", estimate: { label: "estimate", text: "not broken down yet" } }), "estimate · not broken down yet");
  assert.equal(B.estimateText({ place: "accomplished", estimate: { label: "estimate", n: 1 } }), null, "none once accomplished");
  assert.equal(B.estimateText({ place: "planned" }), null);
});

test("v15.3 K2: an install's badge is labelled with the release installed; its hover lists the point releases carried", () => {
  const d = road();
  d.upgrades = [{ d: "2026-10-20", short: "v2.16.0", name: "The whole version", kind: "mail", status: "",
    carried: [{ release: "v2.15.1", title: "First" }, { release: "v2.15.2", title: "Second" }, { release: "v2.15.3", title: "Third" }] },
    { d: "2026-10-10", short: "v2.11.0", name: "From a note", kind: "mail", status: "" }];
  const ups = B.spine(d).filter((i) => i.type === "upgrade");
  assert.deepEqual(ups.map((i) => [i.up.short, i.title]), [["v2.11.0", "v2.11.0 From a note"],
    ["v2.16.0", "v2.16.0 The whole version, carrying v2.15.1 First; v2.15.2 Second; v2.15.3 Third"]]);
});

test("v16.5: a waiting request's row and a handled one lead with the request's number, when it has one", () => {
  const q = S.load("fleet-monitor-board", "sample-board.json").queue[0];
  assert.equal(B.requestRow(Object.assign({}, q, { number: 57, name: "p1-t5-run57" }), "2026-10-30").number, "p1-t5-run57");
  assert.equal(B.requestRow(q, "2026-10-30").number, undefined, "none yet: the row reads as before");
  assert.equal(B.numberLabel({ number: 12, name: "p1-t2-run12" }), "p1-t2-run12");
  assert.equal(B.numberLabel({}), "");
});

// ---- v17.1 (K1): the design-gap line on a Roadmap goal card, and its hover
test("v17.1: the card's line counts gaps found in build, per requirement, and in review; kinds largest first on hover", () => {
  const g = { place: "current", design: { build: 6, review: 1, per_req: 0.55, kinds: [["silent", 3], ["interface", 2], ["by hand", 1]],
    review_kinds: [["contradiction", 1]], by_hand: 1, backfilled: 0, late: 0, frozen: false } };
  const d = B.designText(g);
  assert.equal(d.text, "design gaps found in build: 6 (per requirement: 0.55) · found in review: 1");
  assert.equal(d.title, "found in build: silent 3 · interface 2 · by hand 1\nfound in review: contradiction 1");
});

test("v17.1: an accomplished goal's line is its design score, frozen; backfilled gaps are marked", () => {
  const g = { place: "accomplished", design: { build: 3, review: 0, per_req: 0.27, kinds: [["silent", 2], ["ruling", 1]],
    review_kinds: [], by_hand: 0, backfilled: 1, late: 2, frozen: true } };
  const d = B.designText(g);
  assert.equal(d.text, "design score: gaps found in build: 3 (per requirement: 0.27, 1 backfilled) · found in review: 0");
  assert.match(d.title, /^found in build: silent 2 · ruling 1\n/);
  assert.match(d.title, /2 filed after it was accomplished, not counted/);
});

test("v17.1: no requirements yet, no per requirement; nothing found and nothing planned, no line", () => {
  assert.equal(B.designText({ place: "planned", design: { build: 0, review: 2, per_req: null, kinds: [], review_kinds: [["silent", 2]],
    by_hand: 0, backfilled: 0, late: 0, frozen: false } }).text, "design gaps found in build: 0 · found in review: 2");
  assert.equal(B.designText({ place: "planned", design: { build: 0, review: 0, per_req: null, kinds: [], review_kinds: [],
    by_hand: 0, backfilled: 0, late: 0, frozen: false } }), null);
  assert.equal(B.designText({ place: "current" }), null, "an older collector sends no design");
});
