const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const root = path.join(__dirname, "..");
const sdir = path.join(root, "static");
const read = (p) => fs.readFileSync(p, "utf8");

test("no http(s) URLs in index.html, app.css, app.js, health.js, health-logic.js, board.js, board-logic.js, roadmap.js", () => {
  for (const f of ["index.html", "app.css", "app.js", "health.js", "health-logic.js", "board.js", "board-logic.js", "roadmap.js"]) {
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

test("index.html asset URLs are the absolute /static/ URLs, each an existing file, and no <base>", () => {
  const refs = assetRefs("index.html");
  // v15: the Efficiency screen's two; v15.4: the Routes panel's two; v16.4: Health's devices; v17.2: the Design screen's two;
  // v17.5: the mail graph's logic; v17.11 (K2): the charts' one scale rule; V20 addendum (package 20, K3): the manifest; v21.7: the Places screen's two
  assert.deepEqual(refs.slice().sort(), ["app.css", "app.js", "board-logic.js", "board.js", "design-logic.js", "design.js", "devices-logic.js", "efficiency-logic.js", "efficiency.js", "fonts/plex.css", "halt-logic.js", "health-logic.js", "health.js", "logic.js", "mailgraph-logic.js", "manifest.json", "places-logic.js", "places.js", "presence-logic.js", "roadmap.js", "routes-logic.js", "routes.js", "scale-logic.js", "tokens.css", "work-logic.js"].map((f) => SP + f));
  checkAbsolute("index.html", refs);
});

test("the tab bar is Lanes · Places · Board · Roadmap · Design · Mail · History · Efficiency · Health; Strips and Wall keep their views, out of the bar (the owner, 18:45; v15: Efficiency after History; v17.2: Design after Roadmap; v21.7: Places after Lanes)", () => {
  const html = read(path.join(sdir, "index.html"));
  const nav = html.split('<nav class="tabs"')[1].split("</nav>")[0];
  assert.deepEqual([...nav.matchAll(/data-view="([a-z]+)"/g)].map((m) => m[1]), ["lanes", "places", "board", "roadmap", "design", "mail", "history", "efficiency", "health"]);
  for (const v of ["strips", "wall"]) assert.match(html, new RegExp('<section class="view" id="view-' + v + '"'), v + "'s view stays");
});

test("login.html asset URLs are absolute /static/ URLs, each an existing file, and no <base>", () => {
  const refs = assetRefs("login.html");
  assert.ok(refs.includes(SP + "login.js") && refs.includes(SP + "tokens.css"));
  checkAbsolute("login.html", refs);
});

test("every CSS custom property the page uses is defined (tokens.css, or the stylesheet that uses it)", () => {
  const files = fs.readdirSync(sdir).filter((f) => /\.(css|js|html)$/.test(f));
  const css = files.filter((f) => f.endsWith(".css")).map((f) => read(path.join(sdir, f))).join("\n");
  const defined = new Set([...css.matchAll(/(--[A-Za-z0-9_-]+)\s*:/g)].map((m) => m[1]));
  const tokens = read(path.join(sdir, "tokens.css"));
  assert.ok([...tokens.matchAll(/(--[A-Za-z0-9_-]+)\s*:/g)].length > 10, "tokens.css defines the palette");
  const missing = new Set();
  for (const f of files) {
    for (const m of read(path.join(sdir, f)).matchAll(/var\(\s*(--[A-Za-z0-9_-]+)\s*([,)])/g)) {
      if (m[2] === ")" && !defined.has(m[1])) missing.add(f + ": " + m[1]);
    }
  }
  assert.deepEqual([...missing], []);
});

test("app.css: every .v-title rule is scoped under .view so the tag rule `.view h2` cannot outrank it", () => {
  const css = read(path.join(sdir, "app.css"));
  const rules = [...css.matchAll(/(^|[\s,{}])(\.view\s+)?\.v-title\s*\{/g)];
  assert.ok(rules.length >= 2, "desktop and phone .v-title rules");
  for (const m of rules) assert.ok(m[2], ".v-title rule must be written .view .v-title");
});

test("the sign-off banner's text is the largest on the Board (review of #2, item 7)", () => {
  const css = read(path.join(sdir, "app.css"));
  const size = (sel) => { const m = new RegExp(sel.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "\\s*\\{[^}]*font-size:\\s*(\\d+(?:\\.\\d+)?)px").exec(css); return m ? +m[1] : null; };
  const banner = size("#view-board .bd-banner-t");
  assert.ok(banner, "the banner title has a size");
  const board = [...css.matchAll(/#view-board [^{]*\{[^}]*font-size:\s*(\d+(?:\.\d+)?)px/g)].map((m) => +m[1]);
  assert.equal(Math.max(...board), banner, "nothing on the Board is larger than the banner's text");
  assert.ok(size("#view-board .bd-banner-k") > size("#view-board .bd-goal-t") - 1, "the kicker is not dwarfed by the phase's title");
});

// v17.3 (A2): the alarm's banner sits above every view, hidden until the snapshot carries an alarm, announced as an alert
test("v17.3: index.html has the alarm banner, hidden, as an alert, before the views", () => {
  const html = require("node:fs").readFileSync(require("node:path").join(__dirname, "..", "static", "index.html"), "utf8");
  const m = html.match(/<div[^>]*id="alarm-banner"[^>]*>/);
  assert.ok(m, "the banner");
  assert.match(m[0], /\bhidden\b/);
  assert.match(m[0], /role="alert"/);
  assert.ok(html.indexOf('id="alarm-banner"') < html.indexOf('id="view-'), "above the views");
});
