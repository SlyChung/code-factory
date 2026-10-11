(function () {
  "use strict";
  var L = window.FleetLogic;
  var root = document.documentElement;
  var KEY_VIEW = "fleet.view", KEY_THEME = "fleet.theme";

  function store(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* storage unavailable */ } }
  function load(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }

  // Theme: dark default.
  var themeBtn = document.getElementById("theme-toggle");
  function setTheme(t) {
    root.setAttribute("data-theme", t);
    themeBtn.textContent = t === "dark" ? "Light" : "Dark";
    themeBtn.setAttribute("aria-label", "Switch to " + (t === "dark" ? "light" : "dark") + " theme");
  }
  setTheme(load(KEY_THEME) === "light" ? "light" : "dark");
  themeBtn.addEventListener("click", function () {
    var next = root.getAttribute("data-theme") === "light" ? "dark" : "light";
    setTheme(next);
    store(KEY_THEME, next);
  });

  // Routing.
  var tabs = Array.prototype.slice.call(document.querySelectorAll(".tab"));
  var views = Array.prototype.slice.call(document.querySelectorAll(".view"));
  function render() {
    var r = L.parseRoute(location.hash);
    tabs.forEach(function (t) {
      if (t.getAttribute("data-view") === r.view) t.setAttribute("aria-current", "page");
      else t.removeAttribute("aria-current");
    });
    views.forEach(function (v) { v.hidden = v.getAttribute("data-view") !== r.view; });
    document.getElementById("mail-id").textContent = r.id ? "Message: " + r.id : "";
    store(KEY_VIEW, r.view);
  }
  window.addEventListener("hashchange", render);
  if (!location.hash) {
    var last = load(KEY_VIEW);
    var v = L.VIEWS.indexOf(last) !== -1 ? last : "strips";
    location.replace("#/" + v);
  }
  render();

  // Badge and title (counts are zero until live data lands in a later step).
  var badge = document.getElementById("mail-badge");
  function setCounts(waiting, unhandled) {
    badge.textContent = String(unhandled);
    badge.hidden = !(unhandled > 0);
    document.title = L.pageTitle(waiting, unhandled);
  }
  setCounts(0, 0);

  // Clock (status suffix is a static "live" until the SSE step).
  var clock = document.getElementById("clock");
  function tick() { clock.textContent = L.formatClock(new Date()) + " · live"; }
  tick();
  setInterval(tick, 1000);
})();
