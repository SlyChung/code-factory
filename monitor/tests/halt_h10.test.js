// V20 halt review, H-10: one legend key for the halted hatch ("halted by the owner"), shown where a hatch can appear
// and only when one does; History's per-agent rows and Efficiency's subagent table marked; a daily column hatched by
// the day's share of halted minutes, not whole for any minute.
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const HL = require("../static/halt-logic.js");

const rd = (f) => fs.readFileSync(path.join(__dirname, "..", "static", f), "utf8");
const H = { halted: false, spans: [], days: { "2026-12-09": 1, "2026-12-10": 360, "2026-12-11": 1440, "2026-12-12": 2000 } };

test("H-10: one key, its words", () => {
  assert.equal(HL.KEY, "halted by the owner");
});

test("H-10: a day's share halted, from its minutes, at most the whole day", () => {
  assert.equal(HL.share(H, "2026-12-10"), 0.25);
  assert.equal(HL.share(H, "2026-12-09"), 1 / 1440);
  assert.equal(HL.share(H, "2026-12-11"), 1);
  assert.equal(HL.share(H, "2026-12-12"), 1);
  assert.equal(HL.share(H, "2026-12-08"), 0);
  assert.equal(HL.share(null, "2026-12-10"), 0);
  assert.equal(HL.shareSize(H, "2026-12-10"), "25% 100%", "a CSS background-size: the hatch over the day's share");
  assert.equal(HL.shareSize(H, "2026-12-08"), null);
});

test("H-10: the key is one class, and every screen with a hatch names it", () => {
  const css = rd("app.css");
  assert.ok(/\.lg-halt\s*\{/.test(css), "one key class");
  for (const f of ["app.js", "health.js", "efficiency.js", "design.js"]) assert.match(rd(f), /HL\.KEY/, f);
});

test("H-10: the daily columns and Efficiency's subagent table hatch by the day's share", () => {
  assert.match(rd("health.js"), /HL\.shareSize/, "Health's daily columns");
  assert.match(rd("design.js"), /HL\.shareSize/, "Design's open gaps");
  const eff = rd("efficiency.js");
  const sub = eff.slice(eff.indexOf("function subagentNode"), eff.indexOf("function fetchDoc"));
  assert.match(sub, /HL\.shareSize|HALT\.shareSize/, "the subagent table's halted days");
  assert.match(sub, /minutesText/, "with the minutes said");
  const css = rd("app.css");
  assert.match(css, /background-repeat: no-repeat/, "the hatch drawn over the share alone");
});
