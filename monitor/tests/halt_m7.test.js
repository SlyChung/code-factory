// Package 19 (M-7): Efficiency's subagent table, rendered, keeps H-10's mark on a halted day: the column's header says
// "(halted N)", its cells and header carry the `halt` class hatched over the day's share, and the key sits under the
// table with its 16 x 12 px swatch. static/efficiency.js runs against a minimal DOM stub (as app.smoke.test.js runs
// app.js), on a constructed /api/efficiency document and the work sample with subagent days.
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const S = require("./_samples.js");
const CSS = require("./_css_cascade.js");

const rd = (f) => fs.readFileSync(path.join(__dirname, "..", "static", f), "utf8");

class Node_ {
  constructor(tag, ids) { this.tag = tag; this.ids = ids; this.children = []; this.parentNode = null; this.attrs = {}; this.className = ""; this.style = {}; this.hidden = false; this._text = ""; this.listeners = {}; }
  appendChild(n) { if (n.parentNode) n.parentNode.removeChild(n); this.children.push(n); n.parentNode = this; return n; }
  insertBefore(n, ref) { if (!ref) return this.appendChild(n); if (n.parentNode) n.parentNode.removeChild(n); this.children.splice(this.children.indexOf(ref), 0, n); n.parentNode = this; return n; }
  removeChild(n) { this.children.splice(this.children.indexOf(n), 1); n.parentNode = null; return n; }
  get firstChild() { return this.children[0] || null; }
  get lastChild() { return this.children.length ? this.children[this.children.length - 1] : null; }
  get textContent() { return this.tag === "#text" ? this._text : this._text + this.children.map((c) => c.textContent).join(""); }
  set textContent(v) { this.children.forEach((c) => { c.parentNode = null; }); this.children = []; this._text = String(v); }
  setAttribute(k, v) { this.attrs[k] = String(v); if (k === "id") this.ids[v] = this; }
  getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; }
  removeAttribute(k) { delete this.attrs[k]; }
  addEventListener(t, f) { (this.listeners[t] = this.listeners[t] || []).push(f); }
  getBoundingClientRect() { return { left: 0, top: 0, width: 1000, height: 100 }; }
  all(pred, out = []) { this.children.forEach((c) => { if (pred(c)) out.push(c); c.all(pred, out); }); return out; }
}

// the /api/efficiency document's least (tests/efficiency.test.js's shape)
const EFF = {
  weights: "input 1 · output 5", approximate: [], fit: { slope: null, n: 0, reason: "too few readings to fit: 0 of the 8 needed" },
  headline: { this: { weighted: 0, proven: 0, tasks: 0, per_req: null, per_task: null, share: null }, last: null, change: null },
  days: [], agents: [], models: [], trials: [], startup: [], starts_by_day: [], residual: [], phases: [], releases: [],
};
const DAYS = ["2026-11-14", "2026-11-15", "2026-11-16", "2026-11-17", "2026-11-18", "2026-11-19", "2026-11-20"];

async function render(halt) {
  const ids = {};
  const mk = (tag) => new Node_(tag, ids);
  const body = mk("div");
  body.setAttribute("id", "body-efficiency");
  const view = mk("section");
  view.setAttribute("id", "view-efficiency");
  view.appendChild(body);
  const work = S.load("fleet-monitor-work", "sample-work.json");
  work.spend.subagent_days = [
    { day: "2026-11-15", name: "scout", runs: 2, tokens: 30000, served: 30000 },
    { day: "2026-11-17", name: "scout", runs: 1, tokens: 10000, served: 0 },
    { day: "2026-11-20", name: "review", runs: 1, tokens: 5000, served: 5000 }];
  const json = (d) => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(JSON.parse(JSON.stringify(d))) });
  const NOW = Date.parse("2026-11-20T15:00:00Z");
  const sandbox = {
    document: { getElementById: (id) => ids[id], createElement: mk, createElementNS: (ns, t) => mk(t),
      createTextNode: (t) => { const n = mk("#text"); n._text = String(t); return n; }, addEventListener() {} },
    location: { hash: "#/efficiency" }, localStorage: { getItem: () => null, setItem() {} }, console,
    fetch: (url) => (url.startsWith("/api/work") ? json(work) : url.startsWith("/api/efficiency") ? json(EFF) : Promise.reject(new Error(url))),
  };
  sandbox.window = sandbox;
  vm.createContext(sandbox);
  for (const f of ["logic.js", "halt-logic.js", "scale-logic.js", "work-logic.js", "efficiency-logic.js", "efficiency.js"]) vm.runInContext(rd(f), sandbox);
  sandbox.FleetEfficiency.show({ now: () => NOW, offsetMin: () => 0, mono: () => 0, halt: () => halt });
  for (let i = 0; i < 6; i++) await new Promise((r) => setImmediate(r));
  return body;
}
const cls = (n, c) => n.all((x) => x.className.split(" ").includes(c));
// a rendered node's ancestry for tests/_css_cascade.js, under the page's own (index.html)
function chainOf(n) {
  const out = [];
  for (let p = n; p && p.attrs.id !== "view-efficiency"; p = p.parentNode) out.unshift({ tag: p.tag, id: p.attrs.id || null, classes: p.className.split(" ").filter(Boolean) });
  out[0].classes = ["vbody"];
  return [{ tag: "html", classes: [] }, { tag: "body", classes: [] }, { tag: "main", id: "main", classes: [] },
    { tag: "section", id: "view-efficiency", classes: ["view"] }].concat(out);
}

test("M-7: Efficiency's subagent table, rendered, marks a halted day's column and keys it", async () => {
  const halt = { halted: false, spans: [], days: { "2026-11-15": 30, "2026-11-17": 360, "2026-11-19": 1440 } };
  const body = await render(halt);
  const table = cls(body, "ef-subdays-t")[0];
  assert.ok(table, "the subagent table is drawn");
  const heads = cls(table, "halt").filter((n) => n.tag === "th");
  assert.deepEqual(heads.map((n) => n.textContent), ["11-15 (halted 30 min)", "11-17 (halted 6 h)", "11-19 (halted 24 h)"]);
  assert.deepEqual(heads.map((n) => n.style.backgroundSize), ["2.08% 100%", "25% 100%", "100% 100%"], "hatched over the day's share");
  assert.deepEqual(heads.map((n) => n.title), ["2026-11-15: halted 30 min", "2026-11-17: halted 6 h", "2026-11-19: halted 24 h"]);
  const rows = table.all((n) => n.tag === "tr").slice(1);
  assert.equal(rows.length, 2, "scout and review");
  rows.forEach((r) => {
    const marked = r.children.map((c, i) => (c.className.split(" ").includes("halt") ? i : null)).filter((i) => i !== null);
    assert.deepEqual(marked, [2, 4, 6], "each row's cells on the halted days, after the name");
  });
  const unmarked = table.all((n) => n.tag === "th").filter((n) => !n.className.split(" ").includes("halt")).map((n) => n.textContent);
  assert.ok(unmarked.includes("11-14") && unmarked.includes("11-20"), "a day without a halt is not marked: " + unmarked.join(", "));
  // the key under the table, its swatch styled as on every other screen
  const sub = table.parentNode;
  const key = sub.all((n) => n.className === "lg-halt-key")[0];
  assert.ok(key, "the key under the table");
  assert.equal(key.textContent, "halted by the owner");
  const css = rd("app.css");
  const at = (n, prop) => (CSS.value(css, chainOf(n), prop) || {}).value;
  assert.deepEqual([at(cls(key, "lg-halt")[0], "width"), at(cls(key, "lg-halt")[0], "height")], ["16px", "12px"]);
  // the hatch itself: a halted header and a halted cell are drawn hatched, over the share alone; a plain one is not
  [heads[1], cls(rows[0], "halt")[0]].forEach((n) => {
    assert.match(at(n, "background") || "", /^repeating-linear-gradient/, n.tag + " hatched");
    assert.equal(at(n, "background-repeat"), "no-repeat", n.tag + " over its share alone");
  });
  assert.equal(at(rows[0].children[1], "background"), undefined, "a day without a halt is not hatched");
});

test("M-7: without a halted day the table carries no mark and no key", async () => {
  const body = await render({ halted: false, spans: [], days: {} });
  const table = cls(body, "ef-subdays-t")[0];
  assert.ok(table);
  assert.equal(cls(table, "halt").length, 0);
  assert.equal(table.parentNode.all((n) => n.className === "lg-halt-key").length, 0);
});
