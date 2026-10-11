const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const root = path.join(__dirname, "..");
const sdir = path.join(root, "static");
const read = (p) => fs.readFileSync(p, "utf8");

test("no http(s) URLs in index.html, app.css, app.js", () => {
  for (const f of ["index.html", "app.css", "app.js"]) {
    assert.doesNotMatch(read(path.join(sdir, f)), /https?:\/\//i, f);
  }
});

test("relative href/src in index.html exist (fonts/plex.css may be missing but must be referenced)", () => {
  const html = read(path.join(sdir, "index.html"));
  const refs = [...html.matchAll(/\b(?:href|src)="([^"]*)"/g)].map((m) => m[1]);
  assert.ok(refs.includes("fonts/plex.css"), "fonts/plex.css must be referenced");
  for (const r of refs) {
    if (r.startsWith("#") || r === "") continue;
    assert.doesNotMatch(r, /^[a-z]+:|^\/\//i, "no absolute URL: " + r);
    if (r === "fonts/plex.css") continue;
    assert.ok(fs.existsSync(path.join(sdir, r)), "missing: " + r);
  }
});

test("tokens.css is byte-identical to the design copy", () => {
  const a = fs.readFileSync(path.join(sdir, "tokens.css"));
  const b = fs.readFileSync(path.join(root, "design/fleet-monitor-handoff/static/tokens.css"));
  assert.ok(a.equals(b));
});
