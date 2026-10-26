const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const root = path.join(__dirname, "..");
const sdir = path.join(root, "static");
const read = (p) => fs.readFileSync(p, "utf8");
const S = require("./_samples.js");   // the toy factory and the design samples translated into it

test("no http(s) URLs in index.html, app.css, app.js, health.js, health-logic.js", () => {
  for (const f of ["index.html", "app.css", "app.js", "health.js", "health-logic.js"]) {
    assert.doesNotMatch(read(path.join(sdir, f)), /https?:\/\//i, f);
  }
});

const SP = "/" + "static" + "/";

function assetRefs(name) {
  const html = read(path.join(sdir, name));
  assert.doesNotMatch(html, /<base[\s>]/i, name + " must not use <base>");
  const tags = [...html.matchAll(/<(?:link|script)\b[^>]*>/gi)].map((m) => m[0]);
  return tags.map((t) => (t.match(/\b(?:href|src)="([^"]*)"/) || [])[1]).filter((r) => r !== undefined);
}

function checkAbsolute(name, refs) {
  for (const r of refs) {
    assert.ok(r.startsWith(SP) && r.length > SP.length && !r.startsWith(SP + "/"), name + ": must be an absolute " + SP + " URL: " + r);
    assert.doesNotMatch(r, /\.\./, name + ": no traversal: " + r);
    assert.ok(fs.existsSync(path.join(sdir, r.slice(SP.length))), name + ": missing file for " + r);
  }
}

test("index.html asset URLs are the seven absolute /static/ URLs, each an existing file, and no <base>", () => {
  const refs = assetRefs("index.html");
  assert.deepEqual(refs.slice().sort(), ["app.css", "app.js", "fonts/plex.css", "health-logic.js", "health.js", "logic.js", "tokens.css"].map((f) => SP + f));
  checkAbsolute("index.html", refs);
});

test("login.html asset URLs are absolute /static/ URLs, each an existing file, and no <base>", () => {
  const refs = assetRefs("login.html");
  assert.ok(refs.includes(SP + "login.js") && refs.includes(SP + "tokens.css"));
  checkAbsolute("login.html", refs);
});

test("tokens.css is byte-identical to the design copy but for the owner in one comment", () => {
  const a = fs.readFileSync(path.join(sdir, "tokens.css"));
  // the design copy names its factory's owner in one comment; the page's says "the owner" there
  const owner = S.sampleNames().owner, Owner = owner.charAt(0).toUpperCase() + owner.slice(1);
  const b = Buffer.from(fs.readFileSync(path.join(root, "design/fleet-monitor-handoff/static/tokens.css"), "utf8")
    .replace("needs " + Owner + "'s input", "needs the owner's input"));
  assert.ok(a.equals(b));
});

test("app.css: every .v-title rule is scoped under .view so the tag rule `.view h2` cannot outrank it", () => {
  const css = read(path.join(sdir, "app.css"));
  const rules = [...css.matchAll(/(^|[\s,{}])(\.view\s+)?\.v-title\s*\{/g)];
  assert.ok(rules.length >= 2, "desktop and phone .v-title rules");
  for (const m of rules) assert.ok(m[2], ".v-title rule must be written .view .v-title");
});
