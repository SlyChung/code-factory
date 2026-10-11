// Runs static/login.js against a stub location / history / fetch / DOM. Not a browser: it proves the script's
// sequence (read the fragment, remove it from the address bar, POST it, navigate or show the failure), not that
// a real browser behaves the same.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const src = fs.readFileSync(path.join(__dirname, "..", "static", "login.js"), "utf8");
const FAIL = "Sign-in failed. Open the login link the collector printed.";

function run(hash, response) {
  const calls = [];
  const msg = { textContent: "Signing in…" };
  const location = {
    hash, pathname: "/login", search: "", replaced: [],
    replace(u) { calls.push(["replace", u]); this.replaced.push(u); },
  };
  const history = { replaceState(...a) { calls.push(["replaceState", ...a]); location.hash = ""; } };
  const fetches = [];
  const sandbox = {
    document: { getElementById: (id) => (id === "login-msg" ? msg : null) },
    location, history,
    fetch(url, init) {
      fetches.push({ url, init, hashAtCall: location.hash });
      return response instanceof Error ? Promise.reject(response) : Promise.resolve(response);
    },
  };
  vm.createContext(sandbox);
  vm.runInContext(src, sandbox);
  return { calls, msg, location, fetches, settle: () => new Promise((r) => setImmediate(r)) };
}

test("the fragment is removed from the address bar before anything else, then POSTed as JSON", async () => {
  const r = run("#abc_DEF-123", { ok: true, status: 204 });
  assert.deepEqual(r.calls[0], ["replaceState", null, "", "/login"]);
  assert.equal(r.location.hash, "", "fragment gone");
  assert.equal(r.fetches.length, 1);
  const f = r.fetches[0];
  assert.equal(f.url, "/api/login");
  assert.equal(f.init.method, "POST");
  assert.equal(f.init.headers["Content-Type"], "application/json");
  assert.deepEqual(JSON.parse(f.init.body), { token: "abc_DEF-123" });
  assert.equal(f.hashAtCall, "", "the POST is made after the fragment was cleared");
  assert.equal(f.init.credentials, "same-origin");
});

test("success navigates to / with replace (no history entry for the login URL)", async () => {
  const r = run("#tok", { ok: true, status: 204 });
  await r.settle();
  assert.deepEqual(r.location.replaced, ["/"]);
  assert.equal(r.msg.textContent, "Signing in…");
});

test("a 401 shows the muted failure line and does not navigate", async () => {
  const r = run("#wrong", { ok: false, status: 401 });
  await r.settle();
  assert.deepEqual(r.location.replaced, []);
  assert.equal(r.msg.textContent, FAIL);
});

test("a network error shows the failure line", async () => {
  const r = run("#tok", new Error("offline"));
  await r.settle();
  assert.deepEqual(r.location.replaced, []);
  assert.equal(r.msg.textContent, FAIL);
});

test("no fragment: nothing is POSTed and the failure line shows", async () => {
  for (const h of ["", "#"]) {
    const r = run(h, { ok: true, status: 204 });
    await r.settle();
    assert.equal(r.fetches.length, 0, JSON.stringify(h));
    assert.equal(r.msg.textContent, FAIL);
    assert.deepEqual(r.location.replaced, []);
  }
});

test("login.html and login.js: no inline script, no external URL, nothing stored", () => {
  const html = fs.readFileSync(path.join(__dirname, "..", "static", "login.html"), "utf8");
  const scripts = [...html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/g)];
  assert.equal(scripts.length, 1);
  assert.match(scripts[0][1], /src="\/static\/login\.js"/);
  assert.equal(scripts[0][2].trim(), "");
  assert.doesNotMatch(html + src, /https?:\/\//i);
  assert.doesNotMatch(src, /localStorage|sessionStorage|document\.cookie|console\./);
});
