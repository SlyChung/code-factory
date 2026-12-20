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

  // v17.11 (K5): how to open this monitor on a phone, from GET /api/devices' route ({public_host, port}). Unset: the
  // README's steps ("On your phone"), this factory's port in them, and the factory.toml line to add. Set: the phone's
  // address, shown beside the pairing code, and the one tailscale serve line. Never a token: the route holds none.
  // V20 addendum (package 20, K2): on monitor.public_port, when it is not 443, the command and the address carry it.
  function phoneRoute(route) {
    if (!route) return null;
    var pp = route.public_port && route.public_port !== 443 ? route.public_port : null;
    var serve = "tailscale serve --bg --https=" + (pp || 443) + " http://127.0.0.1:" + route.port;
    if (route.public_host)
      return { address: "https://" + route.public_host + (pp ? ":" + pp : "") + "/login",
        steps: ["Run this once, yourself: " + serve] };
    return { address: null, steps: [
      "1. In factory.toml, add this, with this server's full MagicDNS name (the name your tailnet's admin page shows " +
        "for it), then restart the monitor:\n[monitor]\npublic_host = \"<this server's MagicDNS name>\"",
      "2. Run this once, yourself (the kit never runs tailscale): " + serve,
      "3. In your tailnet's admin page, turn HTTPS and MagicDNS on; on the phone, sign the Tailscale app in to the " +
        "same tailnet.",
      "4. Here, Add a device, and enter its code on the phone at https://<public_host>/login."] };
  }

  // v21.1 (K3): how this browser is signed in, from GET /api/devices' signed_in ({by: "front door", user} or
  // {by: "device", name}); null from a collector that does not say.
  function signedIn(doc) {
    var s = doc && doc.signed_in;
    if (!s) return null;
    if (s.by === "front door") return "This browser: signed in by the front door as " + s.user;
    return "This browser: a remembered device" + (s.name ? ", " + s.name : "");
  }

  // v21.1 (K1, K3): the front door's line: on, or off and why. Off because nothing is set is no fault; any other off
  // (no file, a file others can read, an empty secret) is, since the owner set it up and it is not working.
  function frontDoor(doc) {
    var f = doc && doc.front_door;
    if (!f) return null;
    if (f.on) return { text: "Front door: on", fail: false };
    var why = String(f.why || "off");
    return { text: "Front door: " + why, fail: !/^off: (not set|no users are listed)/.test(why) };
  }

  // v21.1 (K2): a devices record that could not be read: why, or null when it read.
  function recordLine(doc) {
    var r = doc && doc.record;
    return r && r.ok === false ? String(r.why || "the devices record could not be read") : null;
  }

  var api = { signedIn: signedIn, frontDoor: frontDoor, recordLine: recordLine, phoneRoute: phoneRoute, lifetimes: lifetimes, rows: rows, ago: ago, codeText: codeText, codeLeft: codeLeft, OFFERED: OFFERED };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.DevicesLogic = api;
})(this);
