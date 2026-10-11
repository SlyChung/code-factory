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

  // ---- Step 2: derived state, sections, counts, ages, timeline, pace ----
  var STALE_MS = 60000;
  var WINDOW_MS = 15 * 60 * 1000;
  var PACE_TOLERANCE = 1.0; // pts; default only. app.js owns the real constant and passes it to pace().
  var STATES = ["working", "waiting", "idle", "stale", "offline"];
  var CORE_ORDER = ["vault", "orchestrator", "inspector"];
  var TRADE_ORDER = ["pipelines", "parsers"];
  var DAEMON_ORDER = ["dragoman", "sandman"];
  var MEMORY_ORDER = ["trunk", "graph"];

  function ms(iso) { var t = Date.parse(iso); return isNaN(t) ? null : t; }

  // SPEC 4.1. An unrecognised raw state is treated as "offline" so every agent is counted exactly once.
  function displayState(agent, nowMs) {
    var s = agent && agent.state;
    if (s === "waiting") return "waiting";
    if (s === "idle") return "idle";
    if (s === "working") {
      var lu = ms(agent.last_update);
      if (lu !== null && nowMs - lu > STALE_MS) return "stale";
      return "working";
    }
    return "offline";
  }

  function byName(a, b) { return a.name < b.name ? -1 : a.name > b.name ? 1 : (a.id < b.id ? -1 : a.id > b.id ? 1 : 0); }
  function sinceKey(a) { var t = ms(a.state_since); return t === null ? Infinity : t; }
  function bySince(a, b) { var d = sinceKey(a) - sinceKey(b); return d !== 0 && !isNaN(d) ? d : byName(a, b); }

  // Known names in their fixed order, then unknown names alphabetically.
  function ordered(list, fixed) {
    var known = [], rest = [];
    fixed.forEach(function (n) { list.forEach(function (a) { if (a.name === n) known.push(a); }); });
    list.forEach(function (a) { if (fixed.indexOf(a.name) === -1) rest.push(a); });
    rest.sort(byName);
    return known.concat(rest);
  }

  function plural(n, one, many) { return n + " " + (n === 1 ? one : (many || one + "s")); }

  // SPEC 4.2. Returns [{key, title, text, items:[{agent, nested}]}]. opts.merge joins Daemons and Memory
  // under "Daemons & memory" (Wall and Lanes). Empty sections are omitted.
  // Subagents nest under their parent (matched on id, else name) wherever it is; a subagent whose parent
  // is not in the list is kept, un-nested, at the end of Trades (its kind's section).
  function sections(agents, opts) {
    var merge = !!(opts && opts.merge);
    var list = (agents || []).slice();
    var subs = list.filter(function (a) { return a.kind === "subagent"; });
    var tops = list.filter(function (a) { return a.kind !== "subagent"; });
    var kids = {}, claimed = {};
    function parentOf(sub) {
      for (var i = 0; i < tops.length; i++) if (tops[i].id === sub.parent) return tops[i];
      for (var j = 0; j < tops.length; j++) if (tops[j].name === sub.parent) return tops[j];
      return null;
    }
    subs.forEach(function (s) {
      var p = parentOf(s);
      if (p) { (kids[p.id] = kids[p.id] || []).push(s); claimed[s.id] = true; }
    });
    Object.keys(kids).forEach(function (k) { kids[k].sort(bySince); });
    var orphans = subs.filter(function (s) { return !claimed[s.id]; }).sort(bySince);

    function build(topList, extra) {
      var items = [];
      topList.forEach(function (a) {
        items.push({ agent: a, nested: false });
        (kids[a.id] || []).forEach(function (c) { items.push({ agent: c, nested: true }); });
      });
      (extra || []).forEach(function (a) { items.push({ agent: a, nested: false }); });
      return items;
    }
    function ofKind(kind) { return tops.filter(function (a) { return a.kind === kind; }); }

    var out = [];
    var core = ofKind("core"), trades = ofKind("trade"), daemons = ofKind("daemon"), memory = ofKind("memory");
    var known = ["core", "trade", "daemon", "memory"];
    var other = tops.filter(function (a) { return known.indexOf(a.kind) === -1; }).sort(byName);

    if (core.length) {
      var ci = build(ordered(core, CORE_ORDER));
      out.push({ key: "core", title: "Core", text: plural(ci.length, "agent"), items: ci });
    }
    if (trades.length || orphans.length) {
      var ti = build(ordered(trades, TRADE_ORDER), orphans);
      var nTrades = trades.length;
      var nLive = subs.length;
      out.push({ key: "trades", title: "Trades",
        text: plural(nTrades, "trade") + " · " + plural(nLive, "live subagent"), items: ti });
    }
    var di = build(ordered(daemons, DAEMON_ORDER)), mi = build(ordered(memory, MEMORY_ORDER));
    if (merge) {
      var all = di.concat(mi);
      if (all.length) out.push({ key: "daemons-memory", title: "Daemons & memory", text: plural(all.length, "agent"), items: all });
    } else {
      if (di.length) out.push({ key: "daemons", title: "Daemons", text: plural(di.length, "agent"), items: di });
      if (mi.length) out.push({ key: "memory", title: "Memory", text: plural(mi.length, "agent"), items: mi });
    }
    if (other.length) {
      var oi = build(other);
      out.push({ key: "other", title: "Other", text: plural(oi.length, "agent"), items: oi });
    }
    return out;
  }

  // SPEC 4.3. Each agent counted once, by display state.
  function counts(agents, nowMs) {
    var c = { working: 0, waiting: 0, idle: 0, stale: 0, offline: 0 };
    (agents || []).forEach(function (a) { c[displayState(a, nowMs)]++; });
    return c;
  }

  // SPEC 4.5 format.
  function formatAge(sec) {
    sec = Math.max(0, Math.floor(sec));
    if (sec < 60) return sec + "s";
    if (sec < 3600) return Math.floor(sec / 60) + "m " + pad(sec % 60) + "s";
    return Math.floor(sec / 3600) + "h " + pad(Math.floor((sec % 3600) / 60)) + "m";
  }

  // Age text per display state. style: "strips" (suffix "ago"), "wall", "lanes" ("for" on waiting).
  function ageText(agent, nowMs, style) {
    var st = displayState(agent, nowMs);
    var lu = ms(agent.last_update), ss = ms(agent.state_since);
    var sinceLu = lu === null ? 0 : (nowMs - lu) / 1000;
    var sinceSs = ss === null ? 0 : (nowMs - ss) / 1000;
    if (st === "waiting") return style === "strips" ? "waiting " + formatAge(sinceSs) : (style === "lanes" ? "for " : "") + formatAge(sinceSs);
    if (st === "stale") return "stale " + formatAge(sinceLu);
    if (st === "offline") return "seen " + formatAge(sinceLu) + " ago";
    return formatAge(sinceLu) + (style === "strips" ? " ago" : "");
  }

  // Mail age: no seconds once past a minute: "45s", "22m", "1h 12m".
  function formatMailAge(sec) {
    sec = Math.max(0, Math.floor(sec));
    if (sec < 60) return sec + "s";
    if (sec < 3600) return Math.floor(sec / 60) + "m";
    return Math.floor(sec / 3600) + "h " + pad(Math.floor((sec % 3600) / 60)) + "m";
  }

  // Unhandled mail, oldest first, with ages. Used by the Mailbox panel, badge and title.
  function mailbox(mail, nowMs) {
    var items = (mail || []).filter(function (m) { return !m.handled; }).map(function (m) {
      var t = ms(m.received_at);
      var sec = t === null ? 0 : Math.max(0, (nowMs - t) / 1000);
      return { msg: m, ageSec: sec, ageText: formatMailAge(sec), old: sec > 3600 };
    });
    items.sort(function (a, b) { return b.ageSec - a.ageSec; });
    return { count: items.length, items: items,
      oldestText: items.length ? items[0].ageText : null, oldestOld: items.length ? items[0].old : false };
  }

  // "Thu 05:00" from an ISO string's own wall-clock fields (timezone independent).
  function isoWall(iso) {
    var m = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/.exec(String(iso));
    if (!m) return "";
    var d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3]));
    return DAYS[d.getUTCDay()] + " " + m[4] + ":" + m[5];
  }

  // SPEC 4.6. tolerance (pts) defaults to PACE_TOLERANCE; app.js passes its own constant.
  // Edge cases: an unparsable or non-positive week span gives elapsed 0; "now" past reset_at (the week rolled
  // over before the next snapshot) clamps elapsed to 1 and hours_left to 0, so no NaN and no negative duration;
  // hours_left <= 0 gives required null (no division); projected is null until elapsed >= 0.05.
  function pace(usage, nowMs, tolerance) {
    var tol = typeof tolerance === "number" && tolerance >= 0 ? tolerance : PACE_TOLERANCE;
    var ws = ms(usage.week_start), re = ms(usage.reset_at);
    var span = ws !== null && re !== null ? re - ws : 0;
    var elapsed = span > 0 ? (nowMs - ws) / span : 0;
    elapsed = Math.min(1, Math.max(0, elapsed));
    var paceNow = usage.target_pct * elapsed;
    var delta = usage.used_pct - paceNow;
    var hoursLeft = re !== null ? Math.max(0, (re - nowMs) / 3600000) : 0;
    var label, tone;
    // 1e-9 so a delta that is +-1.0 in exact arithmetic is not pushed out by float error.
    if (Math.abs(delta) <= tol + 1e-9) { label = "on pace"; tone = "good"; }
    else {
      label = (delta > 0 ? "+" : "\u2212") + Math.abs(delta).toFixed(1) + " pts " + (delta > 0 ? "ahead of" : "behind") + " pace";
      tone = "bad";
    }
    var left = Math.floor(hoursLeft / 24) + "d " + Math.floor(hoursLeft % 24) + "h";
    return { elapsed: elapsed, paceNow: paceNow, delta: delta, label: label, tone: tone,
      projected: elapsed >= 0.05 ? usage.used_pct / elapsed : null,
      required: hoursLeft > 0 ? (usage.target_pct - usage.used_pct) / hoursLeft : null,
      hoursLeft: hoursLeft, resetText: isoWall(usage.reset_at), leftText: left };
  }

  // The collector's "now" at an instant after the snapshot arrived: snapshot.now plus the time elapsed on a
  // monotonic clock (performance.now) since it arrived. Never goes backwards, ignores the browser wall clock.
  function syncedNow(snapshotNowMs, receivedAtMs, currentMs) {
    var el = currentMs - receivedAtMs;
    return snapshotNowMs + (isFinite(el) && el > 0 ? el : 0);
  }

  // Offset of an ISO string in minutes east of UTC ("-04:00" -> -240, "Z" -> 0), or null if it has none.
  function isoOffsetMinutes(iso) {
    var m = /(Z|([+-])(\d{2}):?(\d{2}))$/.exec(String(iso));
    if (!m) return null;
    if (m[1] === "Z") return 0;
    return (m[2] === "-" ? -1 : 1) * (+m[3] * 60 + +m[4]);
  }

  // Like formatClock, but for an instant (ms) shown at a fixed offset, independent of the browser timezone.
  function formatClockAt(ms_, offsetMin) {
    var d = new Date(ms_ + (offsetMin || 0) * 60000);
    return DAYS[d.getUTCDay()] + " " + pad(d.getUTCDate()) + " " + MONTHS[d.getUTCMonth()] +
      " \u00b7 " + pad(d.getUTCHours()) + ":" + pad(d.getUTCMinutes()) + ":" + pad(d.getUTCSeconds());
  }

  // SPEC 5.4 timeline. Positions are percentages of the 15-minute window ending at nowMs.
  function timeline(agent, nowMs) {
    var start = nowMs - WINDOW_MS;
    var st = displayState(agent, nowMs);
    var lu = ms(agent.last_update);
    var segs = [];
    function pct(t) { return Math.min(100, Math.max(0, (t - start) / WINDOW_MS * 100)); }
    var hist = (agent.history && agent.history.segments) || [];
    hist.forEach(function (s) {
      if (s.state !== "working" && s.state !== "waiting" && s.state !== "offline") return;
      var from = ms(s.from), to = s.to == null ? nowMs : ms(s.to);
      if (from === null || to === null) return;
      if (st === "stale" && s.state === "working" && lu !== null) to = Math.min(to, lu);
      var l = pct(from), r = pct(to);
      if (r > l) segs.push({ kind: s.state, left: l, width: r - l });
    });
    if (st === "stale" && lu !== null) {
      var l2 = pct(lu);
      if (100 > l2) segs.push({ kind: "stale", left: l2, width: 100 - l2 });
    }
    var ticks = [];
    ((agent.history && agent.history.tool_calls) || []).forEach(function (t) {
      var v = ms(t);
      if (v !== null && v >= start && v <= nowMs) ticks.push(pct(v));
    });
    return { segments: segs, ticks: ticks };
  }

  var api = { VIEWS: VIEWS, parseRoute: parseRoute, formatClock: formatClock, pageTitle: pageTitle,
    STATES: STATES, STALE_MS: STALE_MS, WINDOW_MS: WINDOW_MS, PACE_TOLERANCE: PACE_TOLERANCE,
    displayState: displayState, sections: sections, counts: counts,
    formatAge: formatAge, ageText: ageText, formatMailAge: formatMailAge, mailbox: mailbox,
    isoWall: isoWall, pace: pace, timeline: timeline,
    syncedNow: syncedNow, isoOffsetMinutes: isoOffsetMinutes, formatClockAt: formatClockAt };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else window.FleetLogic = api;
})();
