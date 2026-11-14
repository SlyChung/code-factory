// The login page. The collector prints one "open ... /login#<token>" line; the token rides in the URL fragment, which
// the browser never sends to a server. This script reads it and removes it from the address bar at once (so it stays out
// of the history entry). v16.4: a login makes a remembered device, so the page shows a form first: the device's name and
// how long it is remembered (30 days, 90 days, 1 year or never, the factory's default chosen); with no token in the
// link, a pairing code from Health's "Add a device". Sign in POSTs it to /api/login and, on success, goes to the board.
// The server sets the cookie; the script never stores the token or the code anywhere.
(function () {
  "use strict";
  var LABEL = { 30: "30 days", 90: "90 days", 365: "1 year", never: "Never" };
  var $ = function (id) { return document.getElementById(id); };
  var msg = $("login-msg"), form = $("login-form"), codeRow = $("code-row"), code = $("code"), name = $("name"), days = $("days");
  var FAIL = "Sign-in failed. Open the login link the collector printed.";
  function say(t) { if (msg) msg.textContent = t; }

  var token = "", by = "code";
  // The fragment, read and removed from the address bar at once; again on a hash change (the printed link pasted into
  // a tab already on /login does not reload the page).
  function start() {
    var fresh = String(location.hash || "").replace(/^#/, "");
    history.replaceState(null, "", location.pathname + location.search);
    if (fresh) token = fresh;
    by = token ? "token" : "code";
    if (codeRow) codeRow.hidden = by === "token";
    say(by === "token" ? "Name this device and choose how long to remember it."
      : "Enter the pairing code from Health → Add a device, on a screen that is signed in.");
  }
  start();
  if (typeof window !== "undefined" && window.addEventListener) window.addEventListener("hashchange", start);

  function lifetimes(opts) {
    if (!days) return;
    var chosen = "";
    opts.lifetimes.forEach(function (v) {
      var o = document.createElement("option");
      o.value = String(v);
      o.textContent = (LABEL[v] || v + " days") + (v === opts.device_days ? " (default)" : "");
      if (v === opts.device_days) chosen = String(v);
      days.appendChild(o);
    });
    days.value = chosen;
    days.chosen = chosen;
  }
  var OFFERED = { lifetimes: [30, 90, 365, "never"], device_days: null };    // the default unknown: the collector's applies
  fetch("/api/login-options", { cache: "no-store", credentials: "same-origin" }).then(function (r) {
    return r.ok ? r.json() : null;
  }).then(function (o) { lifetimes(o && o.lifetimes ? o : OFFERED); }, function () { lifetimes(OFFERED); });

  if (form) form.hidden = false;

  function body() {
    var out = {};
    if (by === "token") out.token = token;
    else if (code && String(code.value || "").trim()) out.code = String(code.value);
    else return null;
    if (name && String(name.value || "").trim()) out.name = String(name.value).trim();
    var d = days ? String(days.value || "") : "";
    if (d && d !== days.chosen) out.days = d === "never" ? "never" : Number(d);
    return out;
  }
  function failed(status) {
    say(status === 429 ? "Too many tries: wait a minute." : by === "code"
      ? "That code is wrong, used or expired. Ask for a new one on Health." : FAIL);
  }
  if (form) form.addEventListener("submit", function (e) {
    e.preventDefault();
    var b = body();
    if (!b) { say("Type the pairing code first."); return; }
    fetch("/api/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(b),
      credentials: "same-origin",
      cache: "no-store"
    }).then(function (r) {
      if (r.ok) location.replace("/");
      else failed(r.status);
    }, function () { failed(0); });
  });
})();
