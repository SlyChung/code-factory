// The review of #26 (v17.5), items 1 and 5:
//   1 the phone list cut off the recipient ("orches… 9 · 2 unread …"): under 720 px a row's `from → to` takes its own
//     line above the counts and wraps whole, never an ellipsis
//   5 a link's count sat on the stroke (a wide link) or under the travelling dot (a thin one): it is set off the link
//     by half the link's width plus a few pixels, on the side away from the bow
// static/mailgraph-logic.js and static/app.css.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const G = require("../static/mailgraph-logic.js");

const css = fs.readFileSync(path.join(__dirname, "..", "static", "app.css"), "utf8");
function rulesUnder(width) {
  const out = [];
  const re = new RegExp("@media \\(max-width: " + width + "px\\) \\{([\\s\\S]*?)\\n\\}", "g");
  let m;
  while ((m = re.exec(css))) out.push(m[1]);
  return out.join("\n");
}

test("1: under 720 px a list row's names wrap whole on their own line, above the counts", () => {
  const phone = rulesUnder(720);
  assert.match(phone, /\.mg-list \.wrow \{[^}]*flex-wrap: wrap/);
  assert.match(phone, /\.mg-list \.wrow \.l \{[^}]*flex: 1 0 100%/, "the names take the whole line");
  assert.match(phone, /\.mg-list \.wrow \.l \{[^}]*white-space: normal/);
  assert.match(phone, /\.mg-list \.wrow \.l \{[^}]*overflow: visible/);
  assert.match(phone, /\.mg-list \.wrow \.l \{[^}]*text-overflow: clip/);
});

test("5: a link's count is set off the link by half its width plus a few pixels", () => {
  const a = { x: 0, y: 0 }, b = { x: 400, y: 0 };
  for (const [bow, width] of [[0, 1.5], [0, 7], [1, 1.5], [1, 7]]) {
    const p = G.linkPath(a, b, bow);
    const c = G.countAt(p, width);
    const mid = G.along(p, 0.5);
    const off = Math.hypot(c.x - mid.x, c.y - mid.y);
    assert.ok(off >= width / 2 + G.COUNT_GAP - 0.01, `bow ${bow}, width ${width}: ${off.toFixed(2)} px off`);
    assert.ok(off <= width / 2 + G.COUNT_GAP + 12, "and still beside it");
  }
  // the side away from the bow, so a two-way pair's counts sit apart
  const p = G.linkPath(a, b, 1), q = G.linkPath(b, a, 1);
  assert.ok(G.countAt(p, 3).y * G.countAt(q, 3).y < 0);
});
