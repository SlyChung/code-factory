/* Pure logic, no DOM. Works in a browser (window.FleetLogic) and in node (module.exports). */
(function () {
  "use strict";
  var VIEWS = ["strips", "wall", "lanes", "mail"];
  var DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  var MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

  function pad(n) { return (n < 10 ? "0" : "") + n; }

  // "#/mail/msg-0412" -> {view:"mail", id:"msg-0412"}. Unknown or empty -> strips.
  function parseRoute(hash) {
    var h = String(hash == null ? "" : hash).replace(/^#/, "");
    var parts = h.split("/").filter(function (p) { return p !== ""; });
    var view = parts[0];
    if (VIEWS.indexOf(view) === -1) return { view: "strips", id: null };
    if (view === "mail" && parts.length === 2) {
      var id = parts[1];
      try { id = decodeURIComponent(id); } catch (e) { /* keep raw */ }
      return { view: "mail", id: id };
    }
    if (parts.length > 1) return { view: "strips", id: null };
    return { view: view, id: null };
  }

  // Local time of the given Date: "Fri 09 Oct · 09:01:42" (24h).
  function formatClock(d) {
    return DAYS[d.getDay()] + " " + pad(d.getDate()) + " " + MONTHS[d.getMonth()] +
      " · " + pad(d.getHours()) + ":" + pad(d.getMinutes()) + ":" + pad(d.getSeconds());
  }

  // "FLEET" when both zero, else "(W·M) FLEET".
  function pageTitle(waitingCount, unhandledCount) {
    var w = waitingCount | 0, m = unhandledCount | 0;
    if (w <= 0 && m <= 0) return "FLEET";
    return "(" + w + "·" + m + ") FLEET";
  }

  var api = { VIEWS: VIEWS, parseRoute: parseRoute, formatClock: formatClock, pageTitle: pageTitle };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else window.FleetLogic = api;
})();
