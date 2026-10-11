// Runs static/app.js against a minimal DOM stub and the sample snapshot. Not a browser: it proves the
// render code executes without error and writes the expected text, not that it looks right.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const root = path.join(__dirname, "..");
const snapshot = JSON.parse(fs.readFileSync(path.join(root, "design/fleet-monitor-handoff/sample-snapshot.json"), "utf8"));

class Node_ {
  constructor(tag) { this.tag = tag; this.children = []; this.parentNode = null; this.attrs = {}; this.className = ""; this.style = {};
    this.hidden = false; this._text = ""; this.listeners = {}; this.classList = { add: (c) => { if (!this.className.split(" ").includes(c)) this.className += " " + c; }, remove: (c) => { this.className = this.className.split(" ").filter((x) => x !== c).join(" "); } }; }
  appendChild(n) { if (n.parentNode) n.parentNode.children.splice(n.parentNode.children.indexOf(n), 1); n.parentNode = this; this.children.push(n); return n; }
  get textContent() { return this.tag === "#text" ? this._text : this._text + this.children.map((c) => c.textContent).join(""); }
  set textContent(v) { this.children.forEach((c) => { c.parentNode = null; }); this.children = []; this._text = String(v); }
  setAttribute(k, v) { this.attrs[k] = String(v); if (k === "id") ids[v] = this; }
  getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; }
  removeAttribute(k) { delete this.attrs[k]; }
  addEventListener(t, f) { (this.listeners[t] = this.listeners[t] || []).push(f); }
  scrollIntoView() {}
  all(pred, out = []) { this.children.forEach((c) => { if (pred(c)) out.push(c); c.all(pred, out); }); return out; }
}
const ids = {};
const mk = (tag) => new Node_(tag);
const body = mk("body");
for (const id of ["theme-toggle", "mail-badge", "clock", "mail-id", "body-strips", "body-wall", "body-lanes"]) { const n = mk("x"); n.attrs.id = id; ids[id] = n; body.appendChild(n); }
const tabs = ["strips", "wall", "lanes", "mail"].map((v) => { const t = mk("a"); t.attrs["data-view"] = v; return t; });
const views = ["strips", "wall", "lanes", "mail"].map((v) => { const t = mk("section"); t.attrs["data-view"] = v; t.hidden = true; return t; });
const documentStub = {
  documentElement: mk("html"), title: "FLEET",
  getElementById: (id) => ids[id], createElement: mk,
  createTextNode: (t) => { const n = mk("#text"); n._text = String(t); return n; },
  querySelectorAll: (sel) => (sel === ".tab" ? tabs : sel === ".view" ? views : []),
};
const sandbox = {
  document: documentStub, location: { hash: "#/strips", replace() {} }, localStorage: { getItem: () => null, setItem() {} },
  addEventListener() {}, setInterval() {}, setTimeout() {}, console,
  fetch: () => Promise.resolve({ ok: true, json: () => Promise.resolve(JSON.parse(JSON.stringify(snapshot))) }),
};
sandbox.window = sandbox;
vm.createContext(sandbox);
const rd = (f) => fs.readFileSync(path.join(root, "static", f), "utf8");

test("app.js renders all three views from the sample without error", async () => {
  vm.runInContext(rd("logic.js"), sandbox);
  vm.runInContext(rd("app.js"), sandbox);
  await new Promise((r) => setImmediate(r));
  await new Promise((r) => setImmediate(r));

  const cls = (n, c) => n.all((x) => x.className.split(" ").includes(c));
  const text = (n) => n.textContent.replace(/\s+/g, " ");

  // Strips
  const rows = cls(ids["body-strips"], "row");
  assert.equal(rows.length, 12);
  const ageOf = (r) => cls(r, "c-age")[0].textContent;
  const rowOf = (name) => rows.find((r) => cls(r, "nm")[0].textContent === name);
  assert.equal(ageOf(rowOf("orchestrator")), "waiting 6m 40s");
  assert.equal(ageOf(rowOf("pdf_extract")), "stale 1m 34s");
  assert.equal(ageOf(rowOf("trunk")), "seen 2h 14m ago");
  assert.match(rowOf("orchestrator").className, /s-waiting/);
  assert.match(rowOf("pdf_extract").className, /s-stale/);
  assert.match(rowOf("pdf_extract").className, /child/);
  assert.equal(cls(ids["body-strips"], "cnt").map((c) => c.children[0].textContent).join(","), "7,1,2,1,1");
  assert.match(text(ids["body-strips"]), /2 trades · 3 live subagents/);
  assert.match(text(ids["body-strips"]), /3 unhandled · oldest 1h 12m/);
  assert.match(text(ids["body-strips"]), /pace now 14\.5% · target 87% · reset Thu 05:00 \(5d 19h\) · projects 95%/);
  assert.match(text(ids["body-strips"]), /\+1\.3 pts ahead of pace/);
  assert.equal(cls(ids["body-strips"], "slot").length, 2);
  assert.equal(cls(ids["body-strips"], "msg").length, 3);

  // Wall
  const tiles = cls(ids["body-wall"], "tile");
  assert.equal(tiles.length, 12);
  assert.equal(cls(ids["body-wall"], "group").length, 2);
  assert.match(text(ids["body-wall"]), /Daemons & memory4 agents/);
  assert.match(text(ids["body-wall"]), /2 subagents/);
  assert.match(ids["body-wall"].all((n) => n.className === "ring")[0].style.background, /conic-gradient\(var\(--fg\) 0 15\.8%/);

  // Lanes
  const lanes = cls(ids["body-lanes"], "lane");
  assert.equal(lanes.length, 12);
  assert.equal(cls(ids["body-lanes"], "card").length, 2);
  assert.match(text(ids["body-lanes"]), /Waiting on you · 6m 40s/);
  assert.match(text(ids["body-lanes"]), /3 unhandled/);
  assert.equal(ids["body-lanes"].all((n) => n.className === "seg stale").length, 1);

  // Badge and title
  assert.equal(ids["mail-badge"].textContent, "3");
  assert.equal(ids["mail-badge"].hidden, false);
  assert.equal(documentStub.title, "(1·3) FLEET");
});

test("app.js never writes data through innerHTML/outerHTML/insertAdjacentHTML/document.write", () => {
  assert.doesNotMatch(rd("app.js"), /innerHTML|outerHTML|insertAdjacentHTML|document\.write|eval\(|new Function/);
});
