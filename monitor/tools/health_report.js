#!/usr/bin/env node
// Mail health: the SPEC-mail-health §7 table (the handoff's baselines) for the three audit periods, from an /api/health
// document, computed by the page's own static/health-logic.js. Counts only.
//
//   python3 collector/health_source.py CORRESPONDENCE --vault VAULT > health.json
//   python3 collector/health_source.py CORRESPONDENCE --vault VAULT --without graph > health-no-graph.json
//   node tools/health_report.js health.json health-no-graph.json
//
// One column block per document, so the with/without graph check of SPEC §10.5 reads side by side.
"use strict";
const fs = require("node:fs");
const path = require("node:path");
const H = require(path.join(__dirname, "..", "static", "health-logic.js"));

const PERIODS = [["before rebuild", "2026-09-07", "2026-09-27"], ["rebuild week", "2026-09-29", "2026-10-05"],
  ["after the move", "2026-10-06", "2026-10-11"]];
const ROWS = [["Working days", (st) => String(st.wd.length)], ["Distinct letters per working day", "dist"],
  ["Letter files per working day", "files"], ["Copy share", "copy"], ["Words of mail per working day", "words"],
  ["Median letter", "median"], ["Over the cap", "over"], ["Acknowledgements", "ack"],
  ["Letters to {owner} per working day", (st) => H.fmt(H.value("toA", st), "dec1") + " (" + round2(H.value("toA", st)) + ")"],
  ["Ask kinds: decision / hands / awareness / none", (st) => { const a = H.asksOf(st.all); return [a[1], a[0], a[2], a[3]].join(" / "); }],
  ["Words to {owner} per mail day", "wA"], ["Orchestrator on the letter", "orch"], ["Plan traffic", "plan"],
  ["Trade to trade (period total)", "t2t"], ["Inspector activity (period total)", "insp"], ["WO in filename", "woFile"],
  ["Letters per work order (median)", "perWO"], ["Work released by the orchestrator", "released"]];

function round2(v) { return v === null || v === undefined ? "—" : String(Math.round(v * 100) / 100); }

function table(file) {
  const doc = JSON.parse(fs.readFileSync(file, "utf8"));
  const P = H.prepare(doc);
  // the owner is the document's last routing group
  const mailbox = Array.isArray(doc.groups) && doc.groups.length ? String(doc.groups[doc.groups.length - 1]) : "owner";
  const owner = mailbox.charAt(0).toUpperCase() + mailbox.slice(1);
  const sets = PERIODS.map((p) => H.setOf(P, P.complete.filter((r) => r.d >= p[1] && r.d <= p[2])));
  const out = ["## " + path.basename(file), "", "| Metric | " + PERIODS.map((p) => p[0]).join(" | ") + " |", "|---|---|---|---|"];
  for (const [label, f] of ROWS) {
    out.push("| " + label.replace("{owner}", owner) + " | " + sets.map((st) => (typeof f === "function" ? f(st) : H.fmt(H.value(f, st), H.METRICS[f].fmt))).join(" | ") + " |");
  }
  return out.join("\n");
}

if (require.main === module) {
  const files = process.argv.slice(2);
  if (!files.length) {
    process.stderr.write("usage: node tools/health_report.js HEALTH.json [MORE.json ...]\n");
    process.exit(2);
  }
  process.stdout.write(files.map(table).join("\n\n") + "\n");
}
module.exports = { table };
