// The login page. The collector prints one "open ... /login#<token>" line; the token rides in the URL
// fragment, which the browser never sends to a server. This script reads it, removes it from the address bar at once
// (so it stays out of the history entry), POSTs it to /api/login and, on success, goes to the board. The server sets
// the cookie; the script never stores the token anywhere.
(function () {
  "use strict";
  var msg = document.getElementById("login-msg");
  function fail() {
    if (msg) msg.textContent = "Sign-in failed. Open the login link the collector printed.";
  }
  var token = String(location.hash || "").replace(/^#/, "");
  history.replaceState(null, "", location.pathname + location.search);
  if (!token) { fail(); return; }
  fetch("/api/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ token: token }),
    credentials: "same-origin",
    cache: "no-store"
  }).then(function (r) {
    if (r.ok) location.replace("/");
    else fail();
  }, fail);
})();
