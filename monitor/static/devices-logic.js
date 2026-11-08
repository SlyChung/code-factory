// Remembered devices (v16.4): the lifetimes the login form and "Add a device" offer, Health's device rows, a pairing
// code as it is shown. Pure logic, no DOM: static/health.js draws it (static/login.js, one script by design, has its
// own few lines); tests/devices.test.js tests this file in node.
(function (root) {
  "use strict";
  var OFFERED = [30, 90, 365, "never"];
  var LABEL = { 30: "30 days", 90: "90 days", 365: "1 year", never: "Never" };

  // The lifetimes, the factory's default (monitor.device_days) chosen when the form offers it.
  function lifetimes(opts) {
    var list = (opts && opts.lifetimes) || OFFERED, def = opts ? opts.device_days : 90;
    return list.map(function (v) { return { value: v, label: LABEL[v] || v + " days", on: v === def }; });
  }

  function pad(n) { return (n < 10 ? "0" : "") + n; }
  function day(t, utc) {
    var d = new Date(t * 1000);
    return utc ? d.getUTCFullYear() + "-" + pad(d.getUTCMonth() + 1) + "-" + pad(d.getUTCDate())
      : d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate());
  }
  function ago(now, t) {
    var s = Math.max(0, now - t);
    if (s < 60) return "now";
    if (s < 3600) return Math.floor(s / 60) + " min ago";
    if (s < 86400) return Math.floor(s / 3600) + " h ago";
    var d = Math.floor(s / 86400);
    return d + (d === 1 ? " day ago" : " days ago");
  }

  // Health's rows: name (this one marked), made, last seen, expiry ("never" for none). utc: dates in UTC (tests).
  function rows(doc, opt) {
    var now = doc && doc.now, utc = opt && opt.utc;
    return ((doc && doc.devices) || []).map(function (d) {
      return { id: d.id, name: d.name, this: !!d.this, label: d.name + (d.this ? " · this one" : ""),
        made: day(d.made, utc), seen: ago(now, d.seen), expires: d.expires == null ? "never" : day(d.expires, utc) };
    });
  }

  function codeText(code) { return String(code || "").slice(0, 4) + " " + String(code || "").slice(4); }
  function codeLeft(now, expires) {
    var s = expires - now;
    return s <= 0 ? "expired" : "valid " + Math.ceil(s / 60) + " min";
  }

  var api = { lifetimes: lifetimes, rows: rows, ago: ago, codeText: codeText, codeLeft: codeLeft, OFFERED: OFFERED };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.DevicesLogic = api;
})(this);
