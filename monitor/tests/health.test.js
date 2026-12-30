// Mail health: the pure functions in static/health-logic.js
// against the mail health sample, as tools/serve_sample.py serves it (full dates, §10.1; no-record days as
// open: null), and the numbers its reference page shows.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const H = require("../static/health-logic.js");
const S = require("./_samples.js");   // the toy factory and its sample data (monitor/samples/)
H.configure(S.factory());

const PKG = path.join(__dirname, "..", "samples", "fleet-monitor-mail-health");
const ref = (f) => S.text("fleet-monitor-mail-health", "reference", f);
function sample() {
  const d = S.load("fleet-monitor-mail-health", "sample-mail-health.json");
  const full = (x) => "2026-" + x;
  d.days.forEach((r) => { r.d = full(r.d); if (r.open === 0 && r.oldest === 0) { r.open = null; r.oldest = null; } });
  d.wos.forEach((w) => { w.a = full(w.a); w.b = full(w.b); });
  d.upgrades.forEach((u) => { u.d = full(u.d); });
  return d;
}
const P = H.prepare(sample());
const period = (a, b) => H.setOf(P, P.complete.filter((r) => r.d >= a && r.d <= b));
const f = (id, st) => H.fmt(H.value(id, st), H.METRICS[id].fmt);

test("§7 the three audit periods: every figure of the audit table", () => {
  // before the rebuild, the rebuild week (09-28 is the rebuild day itself, not in it), after the move
  const rows = [["2026-09-07", "2026-09-27"], ["2026-09-29", "2026-10-05"], ["2026-10-06", "2026-10-11"]].map((p) => period(p[0], p[1]));
  const ids = ["dist", "files", "copy", "words", "median", "over", "ack", "orch", "plan", "t2t", "insp", "woFile", "perWO"];
  assert.deepEqual(rows.map((st) => st.wd.length), [9, 4, 3]);
  assert.deepEqual(rows.map((st) => ids.map((id) => f(id, st))), [
    ["134", "166", "19%", "96k", "593 words", "73%", "8.1%", "58%", "30%", "4", "12", "0%", "—"],
    ["118", "124", "5%", "38k", "302 words", "25%", "0.6%", "79%", "21%", "6", "7", "50%", "4"],
    ["102", "159", "36%", "33k", "273 words", "22%", "2.1%", "44%", "13%", "17", "39", "65%", "4"]]);
  // letters to Amelia per working day: 47 / 9, 49 / 4 (the table's 12.2; the reference card shows 12.3), 25 / 3
  assert.deepEqual(rows.map((st) => H.value("toA", st)), [47 / 9, 12.25, 25 / 3]);
  // ask kinds over every complete day, in board order hands, decision, awareness, none; words to Amelia per mail day
  assert.deepEqual(rows.map((st) => H.asksOf(st.all)), [[3, 29, 17, 0], [18, 45, 9, 7], [12, 9, 4, 2]]);
  assert.deepEqual(rows.map((st) => H.value("wA", st)), [9500, 6100, 2200]);
  assert.equal(H.METRICS.released, undefined, "W5: under v10 only the orchestrator sends work orders; the figure is gone");
});

test("§3 windows: 30 d is the default, the window ends yesterday, Since names the newest upgrade in force", () => {
  const W = H.windowOf(P, "30d");
  assert.deepEqual([W.text, W.wdText, W.days.length], ["Sat 12 Sep → Sun 11 Oct · 30 days", "13 working days", 30]);
  assert.equal(H.windowOf(P, "7d").text, "Mon 05 Oct → Sun 11 Oct · 7 days");
  assert.equal(H.windowOf(P, "all").text, "Mon 07 Sep → Sun 11 Oct · 35 days");
  assert.equal(H.windowLabel(P, "since"), "Since 10-10");                  // 10-12 is proposed, not in force
  assert.equal(H.windowOf(P, "since").wdText, "2 working days, too few to lean on");   // assert.equal(H.windowOf(P, "custom", { from: "2026-10-01", to: "2026-10-05" }).text, "Thu 01 Oct → Mon 05 Oct · 5 days");
  assert.ok(P.today && P.today.d === "2026-10-12" && !W.days.includes(P.today), "today is shown, never counted");
});

test("§4.1 headline tiles for 30 d, 7 d and All are the references'", () => {
  const tiles = (k) => H.tiles(P, H.windowOf(P, k)).map((t) => [t.value, t.unit, t.note, t.change && t.change.text, t.change && t.change.tone]);
  assert.deepEqual(tiles("30d"), [
    ["123", "per working day", "on 13 working days", "▼ −13% since 10-10", "good"],
    ["64k", "per working day", "on 13 working days", "▼ −11% since 10-10", "good"],
    ["8.1", "per working day", "on 13 working days", "▼ −35% since 10-10", "good"],
    ["24%", "of 141 asks", "on 13 working days", "▲ +53% since 10-10", "flat"],
    ["9", "7 d oldest", "now · oldest from Mon 05 Oct", "no change since 10-10", "flat"],
    // W5: the sixth tile is the v10 convention, letters carrying their task's ID; the sample's days predate it
    ["—", "of letter files", "on 13 working days", "— since 10-10", "flat"]]);
  assert.deepEqual(H.tiles(P, H.windowOf(P, "30d")).map((t) => t.id), ["dist", "words", "toA", "handsShare", "open", "taskFile"]);
  assert.equal(H.tiles(P, H.windowOf(P, "30d"))[5].key, "Task ID in filename");
  assert.deepEqual(tiles("7d").map((t) => t[0]), ["106", "34k", "9.5", "35%", "9", "—"]);
  assert.deepEqual(tiles("all").map((t) => t[0] + " " + t[1]), ["124 per working day", "70k per working day", "7.6 per working day",
    "22% of 157 asks", "9 7 d oldest", "— of letter files"]);
  assert.equal(H.headlineText(P), "Values are for the window; sparklines show the last 14 days, working days only. Change compares the 2 " +
    "working days since the last upgrade in force (10-10, fleet move) with the 4 before it.");
  // every sparkline has a labelled scale (§9)
  assert.deepEqual(H.tiles(P, H.windowOf(P, "30d")).map((t) => [t.spark.topText, t.spark.halfText, t.spark.from, t.spark.lastText, t.spark.to]), [
    ["200", "100", "09-28", "last 108", "10-11"], ["50k", "25k", "09-28", "last 36k", "10-11"], ["20", "10", "09-28", "last 7", "10-11"],
    ["100%", "50%", "09-28", "last 57%", "10-11"], ["10", "5", "09-28", "last 8", "10-11"], ["100%", "50%", "09-28", "last —", "10-11"]]);
  const html = ref("health.html");
  for (const t of ["123", "64k", "8.1", "24%"]) assert.ok(html.includes("<b>" + t + "</b>"), t);
});

test("a stem from the wrong sender: counted over every day that records it, with how many letters carried the two stems", () => {
  const days = [{ d: "2026-10-28", wd: true, files: 10, stems: 4, badStem: 1 }, { d: "2026-10-29", wd: false, files: 3, stems: 2, badStem: 1 },
    { d: "2026-10-27", wd: true, files: 8 }];
  assert.equal(H.value("badStem", { wd: days.filter((r) => r.wd), all: days }), 2, "every day counts: a wrong sender on a quiet day is still one");
  assert.equal(H.value("badStem", { wd: [], all: [{ d: "2026-10-27", files: 8 }] }), null);
  const c = H.conventions({ days: days, wos: [], complete: days, byDay: {} }, { days: days, wd: days.filter((r) => r.wd), from: "2026-10-27", to: "2026-10-29" })
    .filter((r) => r.id === "badStem")[0];   // v15.2: no longer the last row
  assert.deepEqual([c.name, c.text, c.ctx], ["Stem from the wrong sender", "2",
    "of 6 work packages, inspections and vault updates · a work package from the orchestrator only, an inspection from the orchestrator or the owner, a vault update to the vault only"]);
});

test("v15.2: letters in the wrong format, counted over every day that records it, each listed by sender", () => {
  const days = [{ d: "2026-10-28", wd: true, files: 10, badFormat: 2 }, { d: "2026-10-29", wd: false, files: 3, badFormat: 1 },
    { d: "2026-10-27", wd: true, files: 8 }];
  assert.equal(H.value("badFormat", { wd: days.filter((r) => r.wd), all: days }), 3);
  const P = { days: days, wos: [], complete: days, byDay: {},
    formatLetters: [{ d: "2026-10-29", sender: "millwright", to: "issues", mail_id: null }, { d: "2026-10-20", sender: "x", to: "y" }] };
  const c = H.conventions(P, { days: days, wd: days.filter((r) => r.wd), from: "2026-10-27", to: "2026-10-29" })
    .filter((r) => r.id === "badFormat")[0];
  assert.deepEqual([c.name, c.text], ["Letters in the wrong format", "3"]);
  assert.match(c.ctx, /protocol's \*\*From:\*\* block/);
  assert.deepEqual(c.letters.map((l) => l.sender), ["millwright"], "the window's only");
  assert.deepEqual(H.prepare({ days: [], formatLetters: [{ d: "2026-10-29", sender: "m", to: "i" }] }).formatLetters.length, 1);
});

test("W5: task IDs in filenames over working days that record them; a day before v11 has no record", () => {
  const days = [{ d: "2026-10-28", wd: true, files: 100, task: 40 }, { d: "2026-10-29", wd: true, files: 50, task: 35 },
    { d: "2026-10-27", wd: true, files: 80 }, { d: "2026-10-26", wd: false, files: 5, task: 5 }];
  assert.equal(H.value("taskFile", { wd: days.filter((r) => r.wd), all: days }), 75 / 150);
  assert.equal(H.value("taskFile", { wd: [{ d: "2026-10-27", wd: true, files: 80 }], all: [] }), null);
});

test("§4.2-4.4 the daily panel: stretches, side numbers, senders, inbox key, open row and axis", () => {
  const W = H.windowOf(P, "30d"), cols = H.columns(P, W), st = H.setOf(P, W.days);
  assert.equal(cols.length, 31);                                            // the window plus today
  assert.deepEqual(H.stretches(P, cols).map((s) => s.text), ["169/day", "124/day", "163/day", "157/day"]);
  assert.deepEqual(H.stretches(P, H.columns(P, H.windowOf(P, "all"))).map((s) => s.text), ["166/day", "124/day", "163/day", "157/day"]);
  assert.deepEqual(["files", "dist", "copy", "words", "median", "over"].map((id) => f(id, st)), ["153", "123", "20%", "64k", "525 words", "49%"]);
  assert.equal(H.chartTop(cols, [(r) => r.files, (r) => r.dist]), 250);
  assert.equal(H.senders(P, W, cols, 100).map((x) => x.short + " " + x.shareText).join(", "),
    "vault 27%, plan 30%, insp 1%, trades 20%, daemons 10%, design 8%, amelia 4%");
  const ib = H.inbox(P, W);
  assert.equal(ib.key.map((k) => k[1] + " " + k[2]).join(" · "), "all letters to Amelia 141 · hands 34 · decision 74 · awareness 24 · no ask line 9");
  assert.deepEqual([H.fmt(ib.toA, "dec1"), H.fmt(ib.wA, "k1")], ["8.1", "6.3k"]);
  // days before recording started show ·; amber from an oldest item of 4 days
  assert.equal(H.openRow(cols).map((o) => o.text + (o.amber ? "*" : "")).join(" "),
    Array(22).fill("·").join(" ") + " 2 3 9 8 7 7* 9* 8* 9*");
  assert.deepEqual(H.axis(cols).map((a) => a.a + " " + a.b + (a.nw ? " nw" : "") + (a.now ? " now" : "")),
    ["Mon 09-14", "Mon 09-21", "Mon 09-28 nw", "Mon 10-05", "today 10-12 now"]);
  // the reference draws the same open row and the same axis
  const html = ref("health.html");
  assert.ok(html.includes('<span class="nw" style="left: 53.226%"><b class="ta">Mon</b><b class="tb">09-28</b></span>'));
});

test("§4.6 routing: matrix levels, released, orchestrator, plan, trade to trade, inspector, design sessions", () => {
  const r = (k) => { const R = H.routing(P, H.windowOf(P, k)); return [H.fmt(R.orch, "pct"), R.between, H.fmt(R.plan, "pct"), R.t2t, R.insp]; };
  assert.deepEqual(r("30d"), ["61%", 1351, "24%", 26, 54]);
  assert.deepEqual(r("7d"), ["54%", 354, "16%", 17, 40]);
  assert.deepEqual(r("all"), ["61%", 1671, "25%", 27, 58]);
  assert.ok(!("released" in H.routing(P, H.windowOf(P, "30d"))) && !("woTD" in H.routing(P, H.windowOf(P, "30d"))));
  const R = H.routing(P, H.windowOf(P, "30d"));
  assert.equal(R.cells.slice(0, 7).map((c) => c.text + ":" + c.level).join(" "), "·:0 192:4 2:1 173:3 65:2 111:3 41:1");
  const html = ref("health.html");
  const want = [...html.matchAll(/<span class="cl ([^"]*)" role="cell"[^>]*>([^<]*)</g)].map((m) => [m[2], m[1].split(" ").filter((c) => c !== "out").join(" ")]);
  assert.deepEqual(R.cells.map((c) => [c.text, c.level ? "l" + c.level : "z"]), want);
  const S = H.sessions(P, H.windowOf(P, "30d"));
  assert.equal(S.head, "3 sessions · 639 letter files, 30% of all mail · any mailbox not on the roster and not amelia");
  assert.deepEqual(S.rows.map((o) => [o.name, o.isNew, o.from, o.to, o.lastText]),
    [["claude_alpha", false, 96, 270, "today"], ["claude_sigma", false, 73, 167, "today"], ["claude_gamma", true, 7, 26, "today"]]);
  assert.equal(H.sessions(P, H.windowOf(P, "all")).head.slice(0, 40), "3 sessions · 787 letter files, 30% of al");
  assert.ok(H.sessions(P, H.windowOf(P, "all")).rows.find((o) => o.name === "claude_gamma").isNew, "graph first wrote inside All too");
});

test("§4.7 conventions and work orders", () => {
  assert.deepEqual(H.conventions(P, H.windowOf(P, "30d")).map((c) => [c.name, c.text, c.ctx]), [
    ["Task ID in filename", "—", "of 1,986 letter files on working days"],
    ["WO in filename", "28%", "of 1,986 letter files on working days"],
    ["Letters per work order", "4", "median of 37 work orders opened in this window"],
    ["Same-day close", "57%", "orders whose first and last letters share a date"],
    ["Copy share", "20%", "1 − distinct letters ÷ letter files"],
    ["Acknowledgements", "4.6%", "slugs like received, noted, thanks, logged"],
    ["Stem from the wrong sender", "—", "no record in this window · a work package from the orchestrator only, an inspection from the orchestrator or the owner, a vault update to the vault only"],
    // v15.2 (K5): the sample's days predate the count
    ["Letters in the wrong format", "—", "a header other than the protocol's **From:** block, such as YAML front matter, by sender"]]);
  assert.deepEqual(H.conventions(P, H.windowOf(P, "7d")).map((c) => c.text), ["—", "62%", "4", "67%", "29%", "1.8%", "—", "—"]);
  // the owner, 2026-10-30: work packages and inspections from the right sender; the sample's days predate the count
  assert.deepEqual(H.conventions(P, H.windowOf(P, "30d")).map((c) => c.name).slice(-2, -1), ["Stem from the wrong sender"]);
  assert.equal(H.conventions(P, H.windowOf(P, "30d")).slice(-2)[0].text, "—");
  // an upgrade that named the retired figure keeps only the figures that still exist
  assert.equal(H.movesText(P.ups.find((u) => u.d === "2026-10-12")), "should move: plan traffic");
});

test("§4.8 upgrades: v1..v7 by date, default selection 10-06, and every card state", () => {
  assert.deepEqual(P.ups.map((u) => "v" + u.v + " " + u.d.slice(5) + " " + u.kind + (u.proposed ? " proposed" : "")), [
    "v1 09-28 mail", "v2 09-29 other", "v3 10-05 other", "v4 10-06 mail", "v5 10-07 mail", "v6 10-10 baseline", "v7 10-12 mail proposed"]);
  assert.equal(H.defaultSelection(P).d, "2026-10-06");
  const card = (d) => H.card(P, P.ups.find((u) => u.d === d));
  const v4 = card("2026-10-06");
  assert.deepEqual([v4.kicker, v4.beforeText, v4.afterText, v4.state], ["v4 · 10-06 · factory upgrade",
    "09-29, 09-30, 10-02, 10-05 · 4 working days", "10-06 · 1 working day (next marker 10-07)", "thin"]);
  assert.deepEqual(v4.rows.map((r) => [r.label, r.before, r.after, r.change, r.tone]), [
    ["Letters to Amelia per working day", "12.3", "9.0", "▼ −27%", "good"], ["Decision share of the owner's mail", "57%", "22%", "▼ −61%", "good"]]);
  const v1 = card("2026-09-28");
  assert.deepEqual([v1.beforeText, v1.afterText, v1.state], ["09-17, 09-21, 09-22, 09-24 · 4 working days", "09-29, 09-30, 10-02, 10-05 · 4 working days", "normal"]);
  assert.deepEqual(v1.rows.map((r) => [r.before, r.after, r.change]), [["101k", "38k", "▼ −62%"], ["593 words", "302 words", "▼ −49%"], ["7.6%", "0.6%", "▼ −92%"]]);
  const v7 = card("2026-10-12");
  assert.deepEqual([v7.kicker, v7.beforeText, v7.afterText, v7.state], ["v7 · 10-12 · proposed", "10-10, 10-11 · 2 working days (previous marker 10-10)",
    "starts when it is in force", "proposed"]);
  // v11: the v7 line also named "released", which is no longer a figure; only plan traffic is compared
  assert.deepEqual(v7.rows.map((r) => [r.before, r.after, r.change]), [["13%", "—", "waiting"]]);
  assert.equal(card("2026-10-07").state, "noday");
  assert.equal(card("2026-10-10").state, "baseline");
  assert.equal(card("2026-10-05").state, "other");
  // the reference's v4 card carries the same numbers
  const html = ref("health.html");
  for (const t of ["12.3", "9.0", "−27%", "−61%", "09-29, 09-30, 10-02, 10-05 · 4 working days"]) assert.ok(html.includes(t), t);
});

test("privacy (§9): the sample and every string the logic builds hold counts only, no slug or letter text", () => {
  const raw = fs.readFileSync(path.join(PKG, "sample-mail-health.json"), "utf8");
  assert.doesNotMatch(raw, /\.md\b|Asking for|Subject/i);
  const all = [];
  for (const k of ["7d", "30d", "all"]) {
    const W = H.windowOf(P, k), cols = H.columns(P, W);
    all.push(JSON.stringify([H.tiles(P, W), H.stretches(P, cols), H.inbox(P, W), H.routing(P, W), H.sessions(P, W), H.conventions(P, W)]));
  }
  P.ups.forEach((u) => all.push(JSON.stringify(H.card(P, u))));
  assert.doesNotMatch(all.join("\n"), /\.md\b|Asking for|Subject|wo-\d/i);
});

test("tools/health_report.js prints the §7 table from a document (the §10.5 with/without graph check)", () => {
  const os = require("node:os");
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "hr-"));
  const file = path.join(tmp, "health.json");
  fs.writeFileSync(file, JSON.stringify(sample()));
  try {
    const out = require("../tools/health_report.js").table(file);
    for (const row of ["| Working days | 9 | 4 | 3 |", "| Distinct letters per working day | 134 | 118 | 102 |",
      "| Copy share | 19% | 5% | 36% |", "| Ask kinds: decision / hands / awareness / none | 29 / 3 / 17 / 0 | 45 / 18 / 9 / 7 | 9 / 12 / 4 / 2 |",
      "| Words to Amelia per mail day | 9.5k | 6.1k | 2.2k |", "| Letters to Amelia per working day | 5.2 (5.22) | 12.3 (12.25) | 8.3 (8.33) |"]) {
      assert.ok(out.includes(row), row);
    }
    assert.doesNotMatch(out, /Work released/);
    assert.match(out, /\| Task ID in filename \| — \| — \| — \|/);
  } finally {
    fs.rmSync(tmp, { recursive: true, force: true });
  }
});

test("v14 K6: how far the factory is behind the kit, from the doc's kit standing", () => {
  const d = sample();
  d.kit = { release: "v2.12.0", latest: "v2.14.0", behind: 2,
    missed: [{ release: "v2.13.0", title: "The console" }, { release: "v2.14.0", title: "Design first" }] };
  const K = H.prepare(d).kit;
  assert.equal(K.line, "kit v2.12.0 · latest v2.14.0 · 2 behind");
  assert.deepEqual(K.missed.map((m) => m.release + " " + m.title), ["v2.13.0 The console", "v2.14.0 Design first"]);
  d.kit = { release: "v2.14.0", latest: "v2.14.0", behind: 0, missed: [] };
  assert.equal(H.prepare(d).kit.line, "kit v2.14.0 · latest v2.14.0 · up to date");
  assert.equal(H.prepare(sample()).kit, null);
});

test("v14.2 K1: an upgrade named for a release is labelled by it, and one day's releases go in release order", () => {
  const up = (d, short) => ({ d: d, short: short, name: "release " + short, status: "", kind: "mail", moves: [] });
  const Q = H.prepare({ days: [], wos: [], upgrades: [up("2026-11-04", "v2.14.10"), up("2026-11-04", "v2.14.2"), up("2026-11-04", "v2.14.0"),
    up("2026-11-01", "v2.13.0"), up("2026-09-28", "Rebuild")] });
  assert.deepEqual(Q.ups.map((u) => "v" + u.v + " " + u.short), ["v1 Rebuild", "v2.13.0 v2.13.0", "v2.14.0 v2.14.0", "v2.14.2 v2.14.2", "v2.14.10 v2.14.10"]);
  assert.equal(H.card(Q, Q.ups[3]).kicker.split(" · ")[0], "v2.14.2");
});

test("v15 K6: a trial running shows on Health with its days left", () => {
  const d = sample();
  d.kit = { release: "v15", latest: "v15", behind: 0, missed: [],
    trials: [{ agent: "builders", sub: null, during: "haiku", before: "sonnet", left: 2 },
             { agent: "builders", sub: "review", during: "haiku", before: "inherit", left: 1 }] };
  assert.deepEqual(H.prepare(d).kit.trials, ["trial: builders runs haiku (its own sonnet), 2 days left",
    "trial: builders.review runs haiku (its own inherit), 1 day left"]);
  d.kit.trials = [];
  assert.deepEqual(H.prepare(d).kit.trials, []);
});

test("v15 K8: what keeping everything costs, on Health", () => {
  const d = sample();
  d.store = { bytes: 12 * 1048576, ledger_rows: 34567, week: 2 * 1048576 };
  assert.equal(H.prepare(d).store, "history 12.0 MB · +2.0 MB in the last week · ledger 34,567 rows");
  d.store = { bytes: 900000, ledger_rows: 0, week: null };
  assert.equal(H.prepare(d).store, "history 0.9 MB · ledger 0 rows");
  delete d.store;
  assert.equal(H.prepare(d).store, null);
});

// ---- v15.1: a collector part that keeps failing, shown on Health (the type only, as the other sources)
test("v15.1: a source that keeps failing is named on Health, since when and its type", () => {
  const d = sample();
  d.failing = [{ source: "efficiency", since: "2026-11-05T14:02:31-05:00", error: "TypeError" }];
  assert.deepEqual(H.prepare(d).failing, ["efficiency: failing since 2026-11-05 14:02, TypeError"]);
  d.failing = [];
  assert.deepEqual(H.prepare(d).failing, []);
  delete d.failing;
  assert.deepEqual(H.prepare(d).failing, []);
});

test("v15.3 K2: Health says when the release was installed, lists a note for a release not installed, and each install's hover", () => {
  const d = sample();
  d.kit = { release: "v2.16.0", installed_on: "2026-11-05", latest: "v2.16.0", behind: 0, missed: [] };
  d.notInstalled = [{ short: "v2.17.0", d: "2026-11-08" }];
  d.upgrades = [{ d: "2026-11-05", short: "v2.16.0", name: "The whole version", kind: "other", status: "", moves: [],
    carried: [{ release: "v2.15.1", title: "First" }] }];
  const P = H.prepare(d);
  assert.equal(P.kit.installed, "installed v2.16.0 on 2026-11-05");
  assert.deepEqual(P.notInstalled, ["a note for a release not installed: v2.17.0 (2026-11-08)"]);
  assert.equal(P.ups[0].hover, "v2.16.0 The whole version, carrying v2.15.1 First");
  d.kit = { release: "v2.15.0", latest: "v2.16.0", behind: 1, missed: [] };
  assert.equal(H.prepare(d).kit.installed, null, "a factory with no record yet says nothing more");
});

test("v16.2: the vault's counts: decision notes by the marked default, without by:, and the citation findings", () => {
  const d = sample();
  d.decisions = { notes: 203, defaulted: 145, no_by: 3 };
  d.citations = 12;
  assert.deepEqual(H.prepare(d).vault, ["203 decision notes · 145 by the marked default (by: vault) · 3 with no by:",
    "12 citations in the crews' repositories break when a page moves (factory check citations)"]);
  d.decisions = { notes: 40, defaulted: 0, no_by: 0 };
  d.citations = 0;
  assert.deepEqual(H.prepare(d).vault, ["40 decision notes · each says who decided",
    "no citation in the crews' repositories breaks when a page moves"]);
  d.decisions = { notes: 1, defaulted: 1, no_by: 0 };
  d.citations = 1;
  assert.deepEqual(H.prepare(d).vault, ["1 decision note · 1 by the marked default (by: vault)",
    "1 citation in the crews' repositories breaks when a page moves (factory check citations)"]);
  assert.deepEqual(H.prepare(sample()).vault, [], "a document without them: no line");
});

// ---- v16.7 (K2): requests the plugin saw with no usage, per agent per day, so a day of calls with no tokens shows
test("v16.7: Health shows calls without tokens per agent per day", () => {
  const d = sample();
  d.calls_without_tokens = [{ day: "2026-11-08", agent: "vault", n: 1413 }, { day: "2026-11-08", agent: "inspector", n: 12 }];
  assert.deepEqual(H.prepare(d).noTokens, ["2026-11-08 · vault: calls without tokens: 1413",
    "2026-11-08 · inspector: calls without tokens: 12"]);
  delete d.calls_without_tokens;
  assert.deepEqual(H.prepare(d).noTokens, []);
});

// ---- v17.3 (K3): the issues line says when the millwright's session is down; at least amber then
test("v17.3: the issues line says the millwright is not running", () => {
  const d = sample();
  d.issues = { count: 2, oldest_days: 1, millwright: "down" };
  // v17.4 (K3) changed these lines' wording: "N new · oldest D d"
  assert.deepEqual(H.prepare(d).issues, { text: "issues: 2 new \u00b7 oldest 1 d \u00b7 the millwright is not running",
    tone: "amber" });
  d.issues = { count: 2, oldest_days: 6, millwright: "down" };
  assert.equal(H.prepare(d).issues.tone, "red");
  d.issues = { count: 2, oldest_days: 1, millwright: "running" };
  assert.deepEqual(H.prepare(d).issues, { text: "issues: 2 new \u00b7 oldest 1 d", tone: "" });
  d.issues = { count: 0, oldest_days: 0, millwright: "down" };
  assert.equal(H.prepare(d).issues, null, "nothing waits: no line");
});

// ---- v17.3, the watch addendum (A1, A3): the watcher's ceiling and the agents with no activity record
test("v17.3: Health says the watcher's ceiling was reached, and which agents have no activity record", () => {
  const d = sample();
  d.watch = { ceiling: { limit: 6, at: "2026-10-12T11:50:00-04:00" }, nolane: ["inspector", "store"] };
  const got = H.prepare(d).signals.filter((s) => s.kind === "watch");
  assert.deepEqual(got, [
    { kind: "watch", tone: "red", text: "watch: today's 6 reports are written (the ceiling); what else got stuck is here only" },
    { kind: "watch", tone: "amber", text: "inspector: no activity record; its plugin may not be reporting" },
    { kind: "watch", tone: "amber", text: "store: no activity record; its plugin may not be reporting" }]);
  d.watch = { ceiling: null, nolane: [] };
  assert.deepEqual(H.prepare(d).signals.filter((s) => s.kind === "watch"), []);
  delete d.watch;
  assert.deepEqual(H.prepare(d).signals.filter((s) => s.kind === "watch"), []);
});

// ---- v17.3, the watch addendum (A2): silent and down agents, the alarm, its command, the watcher's own passes
test("v17.3: Health names who is not answering, the alarm and the watcher", () => {
  const d = sample();
  d.watch = { ceiling: null, nolane: [], silent: [{ agent: "readers", since: "2026-10-12T23:31:00-04:00" }], down: ["store"],
    alarm: { line: "5 of 9 sessions have not answered since 23:31. Check the login, the network and the machine.",
      since: "2026-10-12T23:31:00-04:00", cause: null },
    cleared: null, alarm_cmd: { error: "exit 3", at: "2026-10-12T23:41:00-04:00" },
    watcher: { last: "2026-10-12T23:58:00-04:00", every: 60, late: true } };
  assert.deepEqual(H.prepare(d).signals.filter((s) => s.kind === "watch").map((s) => [s.tone, s.text]), [
    ["red", "alarm: 5 of 9 sessions have not answered since 23:31. Check the login, the network and the machine."],
    ["red", "watch: the alarm command failed: exit 3"],
    ["red", "watch: no pass since 23:58; the watcher may be down"],
    ["red", "readers: not answering since 23:31 (session up)"],
    ["red", "store: session down"]]);
  d.watch = { ceiling: null, nolane: [], silent: [], down: [], alarm: null, alarm_cmd: null,
    cleared: { since: "2026-10-12T23:31:00-04:00", lasted: 11400 }, watcher: { last: "2026-10-13T02:40:00-04:00", every: 60, late: false } };
  assert.deepEqual(H.prepare(d).signals.filter((s) => s.kind === "watch").map((s) => [s.tone, s.text]), [
    ["", "watch: the alarm of 23:31 cleared after 3 h 10 min"]]);
});

// ---- the first-day faults brief (K7): a silence stamped later than now is named as a fault, never shown as a time
test("first-day faults (K7): Health names a silence stamped later than now as a clock fault", () => {
  const d = sample();
  d.watch = { ceiling: null, nolane: [], silent: [], down: [], alarm: null, alarm_cmd: null, cleared: null,
    clock_faults: [{ agent: "builders", stamp: "2026-10-12T13:30:00-04:00" }] };
  assert.deepEqual(H.prepare(d).signals.filter((s) => s.kind === "watch").map((s) => [s.tone, s.text]), [
    ["red", "watch: builders: a silence stamped 2026-10-12 13:30 -04:00, later than now; the machine's clock or the " +
      "watch log is wrong"]]);
});

// ---- v17.3 (K5): an inspector's Verdict line that is none of the four is a finding on Health, never a guess
test("v17.3: a Verdict line none of the four is a signal", () => {
  const d = sample();
  d.verdictLetters = [{ d: "2026-10-10", sender: "inspector", to: "orchestrator", mail_id: null }];
  assert.deepEqual(H.prepare(d).signals.filter((s) => s.kind === "verdict"), [{ kind: "verdict", tone: "amber",
    text: "2026-10-10 \u00b7 inspector to orchestrator: a Verdict line that is none of tests accepted, tests rejected, " +
      "done accepted, done not accepted" }]);
  delete d.verdictLetters;
  assert.deepEqual(H.prepare(d).signals.filter((s) => s.kind === "verdict"), []);
});

// ---- v16.8 (K4): the `issues` mailbox on Health, its count and its oldest letter's age, amber from 2 days, red from 5
test("v16.8: Health shows the issues mailbox, amber after 2 days and red after 5", () => {
  const d = sample();
  d.issues = { count: 6, oldest_days: 11 };
  assert.deepEqual(H.prepare(d).issues, { text: "issues: 6 new · oldest 11 d", tone: "red" });   // v17.4's wording
  d.issues = { count: 1, oldest_days: 5 };
  assert.deepEqual(H.prepare(d).issues, { text: "issues: 1 new · oldest 5 d", tone: "red" });
  d.issues = { count: 2, oldest_days: 2 };
  assert.equal(H.prepare(d).issues.tone, "amber");
  d.issues = { count: 2, oldest_days: 1 };
  assert.equal(H.prepare(d).issues.tone, "");
  d.issues = { count: 0, oldest_days: 0 };
  assert.equal(H.prepare(d).issues, null, "an empty mailbox: no line");
  delete d.issues;
  assert.equal(H.prepare(d).issues, null);
});

// ---- v16.8 (K1): a letter the watcher marked stuck, in red, while it still waits
test("v16.8: Health shows a stuck letter in red", () => {
  const d = sample();
  d.now = "2026-10-12T12:00:00-04:00";
  d.stuck = [{ agent: "vault", letter: "2026-10-12-orchestrator-a-question.md", pokes: 3, since: "2026-10-12T10:00:00-04:00" }];
  assert.deepEqual(H.prepare(d).stuck,
    ["stuck: vault has not answered 2026-10-12-orchestrator-a-question.md after 3 pokes · waiting 2 h"]);
  delete d.stuck;
  assert.deepEqual(H.prepare(d).stuck, []);
});

// ---- v17 (K2): the signals the point releases added sit in one place, most urgent first, not one block per release
test("v17: Health's signals are one list, most urgent first", () => {
  const d = sample();
  d.now = "2026-10-12T12:00:00-04:00";
  d.failing = [{ source: "efficiency", since: "2026-10-12T09:00:00-04:00", error: "TypeError" }];
  d.stuck = [{ agent: "vault", letter: "2026-10-12-orchestrator-a.md", pokes: 3, since: "2026-10-12T10:00:00-04:00" }];
  d.issues = { count: 2, oldest_days: 3 };
  d.calls_without_tokens = [{ day: "2026-10-11", agent: "vault", n: 12 }];
  d.decisions = { notes: 4, defaulted: 1, no_by: 0 };
  d.citations = 0;
  const s = H.prepare(d).signals;
  assert.deepEqual(s.map((x) => [x.kind, x.tone]), [["failing", "red"], ["stuck", "red"], ["issues", "amber"],
    ["noTokens", "amber"], ["vault", ""], ["vault", ""]]);
  assert.equal(s[0].text, "efficiency: failing since 2026-10-12 09:00, TypeError");
  assert.match(s[4].text, /1 by the marked default \(by: vault\)/);
  assert.deepEqual(H.prepare(sample()).signals, [], "nothing to say: no list");
});

test("v17: health.js draws the signals in one block, and no longer one block per release", () => {
  const src = require("node:fs").readFileSync(require("node:path").join(__dirname, "..", "static", "health.js"), "utf8");
  assert.match(src, /P\.layout\.top/);          // v17.11 (K1): the summary on top, from the same signals
  for (const old of ["P.failing", "P.noTokens", "P.stuck", "P.issues", "P.vault"]) assert.ok(!src.includes(old), old);
});

// ---- v17.1 (K4): each mailbox's outstanding letters, and how many are about a closed task
test("v17.1: a mailbox's outstanding count, with how many are finished, after the issues line", () => {
  const d = sample();
  d.issues = { count: 2, oldest_days: 3 };
  d.mailboxes = [{ mailbox: "store", count: 124, finished: 118 }, { mailbox: "vault", count: 3, finished: 0 }];
  const s = H.prepare(d).signals;
  assert.deepEqual(s.map((x) => [x.kind, x.tone, x.text]), [
    ["issues", "amber", "issues: 2 new · oldest 3 d"],   // v17.4's wording
    ["mailbox", "amber", "store: 124 waiting · 118 finished (factory mail sweep files them)"],
    ["mailbox", "", "vault: 3 waiting"]]);
  d.mailboxes = [];
  delete d.issues;
  assert.deepEqual(H.prepare(d).signals, []);
});
