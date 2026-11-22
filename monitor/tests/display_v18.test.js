// v18 (K1, item 13): the monitor on the first factory's shape. A meter far behind pace with its reset days away gave
// the Lanes pace block a line wider than a phone ("pace 49.7% · target 87% · reset Wed 14:53 (2d 23h)"): the block
// sized to its content (flex: none) and the line never wrapped, so the page scrolled sideways at 390 px.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const css = fs.readFileSync(path.join(__dirname, "..", "static", "app.css"), "utf8");
function rulesUnder(width) {
  const out = [];
  const re = new RegExp("@media \\(max-width: " + width + "px\\) \\{([\\s\\S]*?)\\n\\}", "g");
  let m;
  while ((m = re.exec(css))) out.push(m[1]);
  return out.join("\n");
}

test("under 820 px (the Lanes phone rules) the Lanes pace block takes the row's width and its summary line wraps", () => {
  const phone = rulesUnder(820);
  assert.match(phone, /#view-lanes \.pace \{[^}]*flex: 1 1 100%/, "the block can shrink to the screen");
  assert.match(phone, /#view-lanes \.pace \{[^}]*min-width: 0/);
  assert.match(phone, /#view-lanes \.pace \.s \{[^}]*overflow-wrap: anywhere/, "the summary line wraps");
});
