// Runs static/login.js against a stub location / history / fetch / DOM. Not a browser: it proves the script's
// sequence (read the fragment, remove it from the address bar, show the form, POST on Sign in, navigate or show the
// failure), not that a real browser behaves the same.
// v16.4: the login makes a remembered device. The form names it and chooses how long it is remembered (30 days, 90
// days, 1 year, never; the factory's default first); with no token in the link, it takes a pairing code from Health.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const src = fs.readFileSync(path.join(__dirname, "..", "static", "login.js"), "utf8");
const FAIL = "Sign-in failed. Open the login link the collector printed.";
const BAD_CODE = "That code is wrong, used or expired. Ask for a new one on Health.";
const OPTIONS = { lifetimes: [30, 90, 365, "never"], device_days: 90 };

function node(extra) {
  return Object.assign({ hidden: true, value: "", textContent: "", children: [], listeners: {},
    appendChild(c) { this.children.push(c); return c; }, addEventListener(t, f) { this.listeners[t] = f; } }, extra);
}

function run(hash, response) {
  const calls = [];
  const els = { "login-msg": node({ textContent: "Signing in…" }), "login-form": node(), "code-row": node(),
    code: node(), name: node(), days: node() };
  const location = {
    hash, pathname: "/login", search: "", replaced: [],
    replace(u) { calls.push(["replace", u]); this.replaced.push(u); },
  };
  const history = { replaceState(...a) { calls.push(["replaceState", ...a]); location.hash = ""; } };
  const fetches = [];
  const win = { listeners: {}, addEventListener(t, f) { this.listeners[t] = f; } };
  const sandbox = {
    window: win,
    document: { getElementById: (id) => els[id] || null, createElement: () => node() },
    location, history,
    fetch(url, init) {
      fetches.push({ url, init, hashAtCall: location.hash });
      if (url === "/api/login-options") return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(OPTIONS) });
      return response instanceof Error ? Promise.reject(response) : Promise.resolve(response);
    },
  };
  vm.createContext(sandbox);
  vm.runInContext(src, sandbox);
  const logins = () => fetches.filter((f) => f.url === "/api/login");
  const submit = () => els["login-form"].listeners.submit({ preventDefault() {} });
  return { calls, els, msg: els["login-msg"], location, fetches, logins, submit, win,
    settle: () => new Promise((r) => setImmediate(r)) };
}

test("the fragment is removed from the address bar before anything else; nothing is POSTed before Sign in", async () => {
  const r = run("#abc_DEF-123", { ok: true, status: 204 });
  assert.deepEqual(r.calls[0], ["replaceState", null, "", "/login"]);
  assert.equal(r.location.hash, "", "fragment gone");
  assert.equal(r.logins().length, 0);
  assert.equal(r.els["login-form"].hidden, false, "the form shows");
  assert.equal(r.els["code-row"].hidden, true, "no code field: the link carried the token");
});

test("Sign in POSTs the token, the name and the lifetime as JSON", async () => {
  const r = run("#abc_DEF-123", { ok: true, status: 204 });
  await r.settle();
  r.els.name.value = "the desk";
  r.els.days.value = "never";
  r.submit();
  const [f] = r.logins();
  assert.equal(f.init.method, "POST");
  assert.equal(f.init.headers["Content-Type"], "application/json");
  assert.deepEqual(JSON.parse(f.init.body), { token: "abc_DEF-123", name: "the desk", days: "never" });
  assert.equal(f.hashAtCall, "", "the POST is made after the fragment was cleared");
  assert.equal(f.init.credentials, "same-origin");
});

test("the lifetimes, the factory's default chosen", async () => {
  const r = run("#tok", { ok: true, status: 204 });
  await r.settle();
  const opts = r.els.days.children;
  assert.deepEqual(opts.map((o) => [o.value, o.textContent]), [["30", "30 days"], ["90", "90 days (default)"],
    ["365", "1 year"], ["never", "Never"]]);
  assert.equal(r.els.days.value, "90");
});

test("an empty name and the default lifetime are left to the collector", async () => {
  const r = run("#tok", { ok: true, status: 204 });
  r.submit();
  assert.deepEqual(JSON.parse(r.logins()[0].init.body), { token: "tok" });
});

test("success navigates to / with replace (no history entry for the login URL)", async () => {
  const r = run("#tok", { ok: true, status: 204 });
  r.submit();
  await r.settle();
  assert.deepEqual(r.location.replaced, ["/"]);
});

test("a 401 shows the failure line and does not navigate; a 429 says wait", async () => {
  let r = run("#wrong", { ok: false, status: 401 });
  r.submit();
  await r.settle();
  assert.deepEqual(r.location.replaced, []);
  assert.equal(r.msg.textContent, FAIL);
  r = run("#wrong", { ok: false, status: 429 });
  r.submit();
  await r.settle();
  assert.equal(r.msg.textContent, "Too many tries: wait a minute.");
});

test("a network error shows the failure line", async () => {
  const r = run("#tok", new Error("offline"));
  r.submit();
  await r.settle();
  assert.deepEqual(r.location.replaced, []);
  assert.equal(r.msg.textContent, FAIL);
});

test("no fragment: the code field, and nothing is POSTed until a code is typed", async () => {
  for (const h of ["", "#"]) {
    const r = run(h, { ok: false, status: 401 });
    assert.equal(r.els["code-row"].hidden, false, JSON.stringify(h));
    r.submit();
    assert.equal(r.logins().length, 0);
    r.els.code.value = "abcd 2345";
    r.submit();
    await r.settle();
    assert.deepEqual(JSON.parse(r.logins()[0].init.body), { code: "abcd 2345" });
    assert.equal(r.msg.textContent, BAD_CODE);
  }
});

test("the login link pasted into a tab already on /login (a hash change, no reload) is read", async () => {
  const r = run("", { ok: true, status: 204 });
  assert.equal(r.els["code-row"].hidden, false);
  r.location.hash = "#pasted-token";
  r.win.listeners.hashchange();
  assert.equal(r.location.hash, "", "read and removed again");
  assert.equal(r.els["code-row"].hidden, true);
  r.submit();
  assert.deepEqual(JSON.parse(r.logins()[0].init.body), { token: "pasted-token" });
});

test("login.html and login.js: no inline script, no external URL, nothing stored", () => {
  const html = fs.readFileSync(path.join(__dirname, "..", "static", "login.html"), "utf8");
  const scripts = [...html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/g)];
  assert.equal(scripts.length, 1);
  assert.match(scripts[0][1], /src="\/static\/login\.js"/);
  assert.equal(scripts[0][2].trim(), "");
  assert.doesNotMatch(html + src, /https?:\/\//i);
  assert.doesNotMatch(src, /localStorage|sessionStorage|document\.cookie|console\./);
  for (const id of ["login-form", "code-row", "code", "name", "days", "login-msg"]) assert.match(html, new RegExp('id="' + id + '"'));
});
