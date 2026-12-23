/* Pure logic, no DOM. Works in a browser (window.FleetLogic) and in node (module.exports). */
(function () {
  "use strict";
  var VIEWS = ["strips", "wall", "lanes", "history", "mail", "health", "board", "roadmap", "efficiency", "design", "places"];
  // The tab bar (the owner, 18:45): Strips and Wall are out of it but still route; the page starts on Lanes.
  var BAR = ["lanes", "places", "board", "roadmap", "design", "mail", "history", "efficiency", "health"];   // v21.7: Places after Lanes   // v17.2: Design after Roadmap   // v15: Efficiency after History
  var START = "lanes";
  var DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  var MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

  function pad(n) { return (n < 10 ? "0" : "") + n; }

  // "#/mail/msg-0412" -> {view:"mail", id:"msg-0412"}. Unknown or empty -> strips.
  function parseRoute(hash) {
    var h = String(hash == null ? "" : hash).replace(/^#/, "");
    var query = null, qi = h.indexOf("?");          // v17.2: a view may carry a query (#/efficiency?activity=mail)
    if (qi !== -1) {
      query = {};
      h.slice(qi + 1).split("&").forEach(function (kv) {
        if (!kv) return;
        var eq = kv.indexOf("="), k = eq === -1 ? kv : kv.slice(0, eq), v = eq === -1 ? "" : kv.slice(eq + 1);
        try { query[decodeURIComponent(k)] = decodeURIComponent(v); } catch (e) { /* a malformed pair is left out */ }
      });
      h = h.slice(0, qi);
    }
    var parts = h.split("/").filter(function (p) { return p !== ""; });
    var view = parts[0];
    if (VIEWS.indexOf(view) === -1) return { view: START, id: null };
    if (query && parts.length === 1) return { view: view, id: null, query: query };
    if ((view === "mail" || view === "board" || view === "lanes") && parts.length === 2) {   // lanes: v16.6, an agent
      var id = parts[1];
      try { id = decodeURIComponent(id); } catch (e) { /* keep raw */ }
      return { view: view, id: id };
    }
    if (parts.length > 1) return { view: START, id: null };
    return { view: view, id: null };
  }

  // A letter's Mail id (its file name without .md) -> the task's or goal's ID its name carries, else null. The kit's
  // hooks/mailnames.py LETTER_RE: <date>-<sender>[-<task>][-wo-<n>]-<slug>; no slug word is task-shaped.
  var LETTER_RE = /^[0-9]{4}-[0-9]{2}-[0-9]{2}-[a-z0-9][a-z0-9_]*-(?:((?:(?![tg][0-9]+-)[a-z0-9]+-)+?[tg][0-9]+)-)?(?:wo-[0-9]+-)?[a-z0-9]+(?:-[a-z0-9]+)*$/;
  function taskOf(id) {
    var m = LETTER_RE.exec(String(id == null ? "" : id));
    return m && m[1] ? m[1] : null;
  }

  // Local time of the given Date: "Fri 09 Oct · 09:01:42" (24h).
  function formatClock(d) {
    return DAYS[d.getDay()] + " " + pad(d.getDate()) + " " + MONTHS[d.getMonth()] +
      " · " + pad(d.getHours()) + ":" + pad(d.getMinutes()) + ":" + pad(d.getSeconds());
  }

  // "FLEET" (the factory block's title) when both zero, else "(W·M) FLEET".
  var TITLE = "FLEET";
  function pageTitle(waitingCount, unhandledCount) {
    var w = waitingCount | 0, m = unhandledCount | 0;
    if (w <= 0 && m <= 0) return TITLE;
    return "(" + w + "·" + m + ") " + TITLE;
  }

  // ---- Step 2: derived state, sections, counts, ages, timeline, pace ----
  var STALE_MS = 60000;
  var WINDOW_MS = 15 * 60 * 1000;
  var PACE_TOLERANCE = 1.0; // pts; default only. app.js owns the real constant and passes it to pace().
  var STATES = ["working", "waiting", "idle", "stale", "offline"];
  var ON_DEMAND = [];           // v18.2 (K7): the agents started per task: a stopped one reads "on demand", not offline
  // The roster's order within each section and the owner's mailbox and name, from the snapshot's `factory` block
  // (configure). Until one arrives: the three core roles in their usual order, everyone else by name, owner "owner".
  var CORE_ORDER = ["vault", "planner", "inspector"];
  var TRADE_ORDER = [];
  var DAEMON_ORDER = [];
  var MEMORY_ORDER = [];
  var OWNER = { mailbox: "owner", name: "Owner" };
  // v16.1 (K1): agents outside the fleet's sections (the millwright), by name -> kind; every mailbox that is not its
  // agent's name (the millwright's, issues) -> the agent; how many days an owed letter waits before the waiting graph
  // hides it (monitor.waiting_stale_days). From the snapshot's factory block, like the rest.
  var OUTSIDE = {};
  var MAILBOX_OF = {};
  var WAITING_STALE_DAYS = 7;

  // factory: {owner: {mailbox, name}, roster: [{name, kind}]} (the collector's snapshot.factory). Missing parts keep
  // what they had. The order arrays are refilled in place.
  function configure(factory) {
    if (!factory || typeof factory !== "object") return;
    if (typeof factory.title === "string" && factory.title) TITLE = factory.title;
    var o = factory.owner;
    if (o && typeof o.mailbox === "string" && o.mailbox) {
      OWNER.mailbox = o.mailbox;
      OWNER.name = typeof o.name === "string" && o.name ? o.name : o.mailbox.charAt(0).toUpperCase() + o.mailbox.slice(1);
    }
    if (Array.isArray(factory.outside)) {
      Object.keys(OUTSIDE).forEach(function (k) { delete OUTSIDE[k]; });
      factory.outside.forEach(function (o) { if (o && typeof o.name === "string" && o.name) OUTSIDE[o.name] = o.kind || "agent"; });
    }
    if (factory.mailboxes && typeof factory.mailboxes === "object") {
      Object.keys(MAILBOX_OF).forEach(function (k) { delete MAILBOX_OF[k]; });
      Object.keys(factory.mailboxes).forEach(function (m) {
        if (typeof factory.mailboxes[m] === "string" && factory.mailboxes[m]) MAILBOX_OF[m] = factory.mailboxes[m];
      });
    }
    WAITING_STALE_DAYS = typeof factory.waiting_stale_days === "number" && factory.waiting_stale_days > 0 ? factory.waiting_stale_days : 7;
    ON_DEMAND = Array.isArray(factory.on_demand) ? factory.on_demand.slice() : [];   // v18.2 (K7)
    if (!Array.isArray(factory.roster)) return;
    var by = { core: CORE_ORDER, trade: TRADE_ORDER, daemon: DAEMON_ORDER, memory: MEMORY_ORDER };
    Object.keys(by).forEach(function (k) { by[k].length = 0; });
    factory.roster.forEach(function (r) {
      if (r && typeof r.name === "string" && by[r.kind]) by[r.kind].push(r.name);
    });
  }
  function owner() { return { mailbox: OWNER.mailbox, name: OWNER.name }; }

  function ms(iso) { var t = Date.parse(iso); return isNaN(t) ? null : t; }

  // Collector extension (protocol v1.3): the oldest tool call still in flight, {tool, sinceMs, calls}, or null.
  function runningOf(agent) {
    var r = agent && agent.tool_running;
    if (!r || typeof r !== "object" || typeof r.tool !== "string" || !r.tool) return null;
    var since = ms(r.since);
    if (since === null) return null;
    return { tool: r.tool, sinceMs: since, calls: typeof r.calls === "number" && r.calls > 0 ? r.calls : 1 };
  }
  function silentFor(agent, nowMs) {
    var lu = ms(agent.last_update);
    return lu !== null && nowMs - lu > STALE_MS;
  }

  // An unrecognised raw state is treated as "offline" so every agent is counted exactly once.
  // A working agent silent for more than 60 s is stale, unless a tool call of it is still in flight: one long tool
  // sends nothing until it ends, so it is working (see longRun).
  function displayState(agent, nowMs) {
    var s = agent && agent.state;
    if (s === "waiting") return "waiting";
    if (s === "idle") return "idle";
    if (s === "working") return silentFor(agent, nowMs) && !runningOf(agent) ? "stale" : "working";
    return "offline";
  }

  // A working agent that is silent only because one tool call is running: {tool, sec} (sec since the call began),
  // else null. Its age reads "running Bash 4m 12s" instead of turning stale.
  function longRun(agent, nowMs) {
    if (!agent || agent.state !== "working" || !silentFor(agent, nowMs)) return null;
    var r = runningOf(agent);
    return r ? { tool: r.tool, sec: Math.max(0, (nowMs - r.sinceMs) / 1000), calls: r.calls } : null;
  }

  function byName(a, b) { return a.name < b.name ? -1 : a.name > b.name ? 1 : (a.id < b.id ? -1 : a.id > b.id ? 1 : 0); }
  function sinceKey(a) { var t = ms(a.state_since); return t === null ? Infinity : t; }
  function bySince(a, b) { var d = sinceKey(a) - sinceKey(b); return d !== 0 && !isNaN(d) ? d : byName(a, b); }
  // Subagent order is by first appearance. state_since moves on every state change, so ordering on it
  // would reorder rows; opts.spawn maps id -> ms of the first appearance and wins over state_since when present.
  function bySpawn(spawn) {
    if (!spawn) return bySince;
    function key(a) { return typeof spawn[a.id] === "number" ? spawn[a.id] : sinceKey(a); }
    return function (a, b) { var d = key(a) - key(b); return d !== 0 && !isNaN(d) ? d : byName(a, b); };
  }

  // Known names in their fixed order, then unknown names alphabetically.
  function ordered(list, fixed) {
    var known = [], rest = [];
    fixed.forEach(function (n) { list.forEach(function (a) { if (a.name === n) known.push(a); }); });
    list.forEach(function (a) { if (fixed.indexOf(a.name) === -1) rest.push(a); });
    rest.sort(byName);
    return known.concat(rest);
  }

  function plural(n, one, many) { return n + " " + (n === 1 ? one : (many || one + "s")); }

  // Returns [{key, title, text, items:[{agent, nested}]}]. opts.merge joins Daemons and Memory
  // under "Daemons & memory" (Wall and Lanes). Empty sections are omitted.
  // Subagents nest under their parent (matched on id, else name) wherever it is; a subagent whose parent
  // is not in the list is kept, un-nested, at the end of Trades (its kind's section).
  function sections(agents, opts) {
    var merge = !!(opts && opts.merge);
    var order = bySpawn(opts && opts.spawn);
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
    Object.keys(kids).forEach(function (k) { kids[k].sort(order); });
    var orphans = subs.filter(function (s) { return !claimed[s.id]; }).sort(order);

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

  // Each agent counted once, by display state.
  function counts(agents, nowMs) {
    var c = { working: 0, waiting: 0, idle: 0, stale: 0, offline: 0 };
    (agents || []).forEach(function (a) { c[displayState(a, nowMs)]++; });
    return c;
  }

  // token format: under 1 M as "256k", at or above 1 M as "1.0M"; unknown as "—".
  function formatTokens(n) {
    if (typeof n !== "number" || !isFinite(n) || n < 0) return "\u2014";
    var k = Math.round(n / 1000);
    if (k >= 1000) return (n / 1e6).toFixed(1) + "M";
    if (n > 0 && k === 0) return "<1k";
    return k + "k";
  }

  // The context of one agent (collector protocol v1.3): the percentage (context_pct, else tokens / limit),
  // whether it is hot (>= 70), and the "tokens / limit" text. The limit comes from the agent (never a constant here);
  // kind "window" means no compaction limit was reported and the model's context window is shown, labelled so.
  function contextOf(agent) {
    var lim = agent && typeof agent.context_limit === "number" && agent.context_limit > 0 ? agent.context_limit : null;
    var tok = agent && typeof agent.context_tokens === "number" && agent.context_tokens >= 0 ? agent.context_tokens : null;
    var pct = agent && typeof agent.context_pct === "number" ? agent.context_pct : null;
    if (pct === null && tok !== null && lim !== null) pct = Math.min(100, Math.round(tok / lim * 100));
    var win = lim !== null && agent.context_limit_kind === "window";
    return {
      pct: pct, hot: pct !== null && pct >= CONTEXT_HOT,
      tokText: lim === null ? "" : formatTokens(tok) + " / " + formatTokens(lim) + (win ? " window" : ""),
      limitKind: lim === null ? null : (win ? "window" : "compaction"),
      title: lim === null ? "" : (win ? "Context window (no compaction limit reported)" : "Compaction limit")
    };
  }

  // format.
  function formatAge(sec) {
    sec = Math.max(0, Math.floor(sec));
    if (sec < 60) return sec + "s";
    if (sec < 3600) return Math.floor(sec / 60) + "m " + pad(sec % 60) + "s";
    return Math.floor(sec / 3600) + "h " + pad(Math.floor((sec % 3600) / 60)) + "m";
  }

  // Age text per display state. style: "strips" (suffix "ago"), "wall", "lanes" ("for" on waiting).
  function ageText(agent, nowMs, style) {
    var run = longRun(agent, nowMs);
    if (run) return "running " + run.tool + " " + formatAge(run.sec);
    var st = displayState(agent, nowMs);
    var lu = ms(agent.last_update), ss = ms(agent.state_since);
    var sinceLu = lu === null ? 0 : (nowMs - lu) / 1000;
    var sinceSs = ss === null ? 0 : (nowMs - ss) / 1000;
    if (st === "waiting") return style === "strips" ? "waiting " + formatAge(sinceSs) : (style === "lanes" ? "for " : "") + formatAge(sinceSs);
    if (st === "stale") return "stale " + formatAge(sinceLu);
    if (st === "offline") return ON_DEMAND.indexOf(agent.name) >= 0 ? "on demand" : "seen " + formatAge(sinceLu) + " ago";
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

  // tolerance (pts) defaults to PACE_TOLERANCE; app.js passes its own constant.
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

  // v16.6 (K2): the line under a lane's name, from the collector's `on` (collector/lane_line.py), most specific first:
  // "clock-t4 · job-12 · tests", else "answering <slug> from <sender>", else "waiting on R-57", else "idle since 21:40";
  // then "· writing tests for 6 min". -> {parts: [{text, href?, cls?}], text} or null when the collector sent none.
  function laneLine(on, nowMs, offsetMin) {
    if (!on || typeof on !== "object") return null;
    var parts = [], tail = [];
    var sep = function () { if (parts.length) parts.push({ text: " \u00b7 " }); };
    if (on.task) {
      parts.push({ text: on.task, href: "#/board/" + encodeURIComponent(on.task) });
      if (on.wo) { sep(); parts.push({ text: on.wo }); }
      if (on.stage) { sep(); parts.push({ text: on.stage }); }
    } else if (on.letter) {
      parts.push({ text: "answering " }, { text: on.letter.slug, cls: "mono" }, { text: " from " + on.letter.sender });
    } else if (on.run) {
      parts.push({ text: "waiting on " + (on.run.number ? "R-" + on.run.number : "a run request") });
    } else if (on.idle_since) {
      var t = Date.parse(on.idle_since);
      if (isFinite(t)) {
        var d = new Date(t + (offsetMin || 0) * 60000);
        var hm = pad(d.getUTCHours()) + ":" + pad(d.getUTCMinutes());
        parts.push({ text: "idle since " + (nowMs - t >= 86400000 ? formatDayTime(t, offsetMin) : hm) });
      }
    }
    if (on.activity) {
      var a = Date.parse(on.activity_since), b = Date.parse(on.activity_last), dur = "";
      if (isFinite(a) && isFinite(b) && b >= a) {
        var min = Math.round((b - a) / 60000) + 1;
        dur = " for " + (min < 60 ? min + " min" : Math.floor(min / 60) + "h " + (min % 60) + "m");
      }
      tail.push({ text: on.activity + dur });
    }
    // v16.7 (K3): restarted fresh in the last hour, by `factory fresh`
    if (on.fresh && on.fresh.at) {
      var ft = Date.parse(on.fresh.at);
      if (isFinite(ft)) {
        var fd = new Date(ft + (offsetMin || 0) * 60000);
        tail.push({ text: "fresh " + pad(fd.getUTCHours()) + ":" + pad(fd.getUTCMinutes()) +
          (on.fresh.from ? ", from " + Math.round(on.fresh.from / 1000) + "k" : "") });
      }
    }
    tail.forEach(function (p) { sep(); parts.push(p); });
    if (!parts.length) return null;
    return { parts: parts, text: parts.map(function (p) { return p.text; }).join("") };
  }

  // Like formatClock, but for an instant (ms) shown at a fixed offset, independent of the browser timezone.
  function formatClockAt(ms_, offsetMin) {
    var d = new Date(ms_ + (offsetMin || 0) * 60000);
    return DAYS[d.getUTCDay()] + " " + pad(d.getUTCDate()) + " " + MONTHS[d.getUTCMonth()] +
      " \u00b7 " + pad(d.getUTCHours()) + ":" + pad(d.getUTCMinutes()) + ":" + pad(d.getUTCSeconds());
  }

  // timeline. Positions are percentages of the 15-minute window ending at nowMs.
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
    var ticks = tickTimes(agent, nowMs).map(pct);
    return { segments: segs, ticks: ticks };
  }

  // The tool-call instants (ms) that timeline() draws, in the same order. app.js uses them to find fresh ticks.
  function tickTimes(agent, nowMs) {
    var start = nowMs - WINDOW_MS, out = [];
    ((agent.history && agent.history.tool_calls) || []).forEach(function (t) {
      var v = ms(t);
      if (v !== null && v >= start && v <= nowMs) out.push(v);
    });
    return out;
  }

  // ---- Stage 3: Lanes spans ----
  // key -> {ms, bin (minutes; null = raw ticks), every (label step, minutes), label: text on the button}
  var LANE_SPANS = {
    "15m": { ms: 15 * 60000, bin: null, label: "15 m" },
    "1h": { ms: 3600000, bin: 1, every: 10, label: "1 h" },
    "6h": { ms: 6 * 3600000, bin: 5, every: 60, label: "6 h" },
    "24h": { ms: 24 * 3600000, bin: 15, every: 180, label: "24 h" }
  };
  var LANE_SPAN_KEYS = ["15m", "1h", "6h", "24h"];
  var EDGE_LEFT_PCT = 3;     // labels closer than 3% to an edge are dropped
  var EDGE_RIGHT_PCT = 92;   // ... the reference also keeps clear of the pinned "now" (its 18:00 at 94.6% is absent)

  function spanOf(key) { return LANE_SPANS[key] ? key : "15m"; }

  // Axis labels for a window [fromMs, toMs] shown at a fixed UTC offset (minutes east): [{text, pct}].
  // 15 m: -15m -10m -5m at 0, 1/3 and 2/3 (as the reference). Longer spans: clock times on whole steps (10 min, 1 h, 3 h),
  // "HH:MM", a midnight as "Sun 00:00"; dropped when within 3% of the left edge or past 92% (room for "now").
  function axisLabels(key, fromMs, toMs, offsetMin) {
    var sp = LANE_SPANS[spanOf(key)];
    if (!sp.bin) return [{ text: "\u221215m", pct: 0 }, { text: "\u221210m", pct: 100 / 3 }, { text: "\u22125m", pct: 200 / 3 }];
    var off = (offsetMin || 0) * 60000, step = sp.every * 60000, out = [];
    var first = Math.ceil((fromMs + off) / step) * step - off;
    for (var t = first; t < toMs; t += step) {
      var pct = (t - fromMs) / (toMs - fromMs) * 100;
      if (pct < EDGE_LEFT_PCT || pct > EDGE_RIGHT_PCT) continue;
      var d = new Date(t + off), hm = pad(d.getUTCHours()) + ":" + pad(d.getUTCMinutes());
      out.push({ text: (d.getUTCHours() === 0 && d.getUTCMinutes() === 0 ? DAYS[d.getUTCDay()] + " " : "") + hm, pct: pct });
    }
    return out;
  }

  // The legend's first item for a span: "one tick per tool call", or the bar description with the busiest bar.
  function spanLegend(key, busiest) {
    var sp = LANE_SPANS[spanOf(key)];
    if (!sp.bin) return "one tick per tool call";
    return "tool calls per " + sp.bin + " min \u00b7 height \u221a scaled, shared across lanes \u00b7 busiest bar " + (busiest | 0);
  }

  // bar height (px) for a bin, 0 for an empty bin.
  function binHeight(calls, max) {
    if (!(calls > 0) || !(max > 0)) return 0;
    return 2 + Math.round(Math.sqrt(calls / max) * 24);
  }

  // A history row moved to a new window end: the window [fromMs, fromMs + n*binMs) slides right whole bins at a time
  // until `toMs` falls inside it (new bins are empty). Returns {fromMs, calls, flags} (new arrays; input untouched).
  function slideBins(fromMs, binMs, calls, flags, toMs) {
    var n = calls.length, k = Math.max(0, Math.floor((toMs - fromMs) / binMs) - n + 1);
    if (k <= 0) return { fromMs: fromMs, calls: calls.slice(), flags: flags.slice() };
    var c = calls.slice(Math.min(k, n)), f = flags.slice(Math.min(k, n));
    while (c.length < n) { c.push(0); f.push(""); }
    return { fromMs: fromMs + k * binMs, calls: c, flags: f };
  }

  // Overlays for a long span: [{kind: "workbase"|"waiting"|"stale"|"offline", left, width}] (percent of the window).
  // histSegs ({state, from, to}) come from /api/history and are drawn up to histNowMs (when it was read); after that the
  // agent's own 15-minute history (snapshot + SSE) takes over, so a state change since the fetch shows at once. A working
  // agent that is stale now is drawn stale from its last update, as at 15 m. `since` clips a live subagent to its spawn.
  function spanSegments(agent, nowMs, fromMs, toMs, histSegs, histNowMs, since) {
    var out = [], lo = Math.max(fromMs, since || fromMs);
    function pct(t) { return Math.min(100, Math.max(0, (t - fromMs) / (toMs - fromMs) * 100)); }
    function add(state, a, b) {
      var kind = state === "working" ? "workbase" : state;
      if (kind !== "workbase" && kind !== "waiting" && kind !== "stale" && kind !== "offline") return;
      a = Math.max(a, lo); b = Math.min(b, toMs);
      if (b > a) out.push({ kind: kind, left: pct(a), width: pct(b) - pct(a) });
    }
    var cut = typeof histNowMs === "number" ? histNowMs : fromMs;
    (histSegs || []).forEach(function (s) {
      var a = ms(s.from), b = s.to == null ? cut : ms(s.to);
      if (a !== null && b !== null) add(s.state, a, Math.min(b, cut));
    });
    var st = displayState(agent, nowMs), lu = ms(agent.last_update);
    ((agent.history && agent.history.segments) || []).forEach(function (s) {
      var a = ms(s.from), b = s.to == null ? nowMs : ms(s.to);
      if (a === null || b === null) return;
      if (st === "stale" && s.state === "working" && lu !== null) b = Math.min(b, lu);
      add(s.state, Math.max(a, cut), b);
    });
    if (st === "stale" && lu !== null) add("stale", Math.max(lu, cut), nowMs);
    return out;
  }

  // ---- Stage 4: History ----
  var HISTORY_SPANS = {
    "1h": { ms: 3600000, bin: 1, lanes: "1h", label: "1 h" },
    "6h": { ms: 6 * 3600000, bin: 5, lanes: "6h", label: "6 h" },
    "24h": { ms: 24 * 3600000, bin: 15, lanes: "24h", label: "24 h" },
    "7d": { ms: 7 * 86400000, bin: 60, label: "7 d" },
    "reset": { ms: null, bin: 60, label: "This week" },
    // v15 (K9): the factory's whole life, at daily bins, so the timeline can be seen whole
    "4w": { ms: 28 * 86400000, bin: 1440, label: "4 weeks", daily: true },
    "all": { ms: null, bin: 1440, label: "All", daily: true, all: true }
  };
  var HISTORY_SPAN_KEYS = ["1h", "6h", "24h", "7d", "reset", "4w", "all"];
  var WEEK_MS = 7 * 86400000;
  function historySpanOf(k) { return HISTORY_SPANS[k] ? k : "7d"; }

  // The window of a span: `back` steps of one span before now. This week (v14.2) is the whole week, week_start to
  // reset_at, on a fixed axis whatever the time; `back` steps a whole week. With no reset_at, a week after the start.
  // All (v15) runs from the first record kept (firstMs; the collector's `from=all`) to now, and does not step.
  function historyWindow(key, nowMs, back, weekStartMs, resetAtMs, firstMs) {
    var sp = HISTORY_SPANS[historySpanOf(key)];
    if (sp.all) {
      var first = typeof firstMs === "number" && !isNaN(firstMs) && firstMs < nowMs ? firstMs : nowMs - 28 * 86400000;
      return { fromMs: first, toMs: nowMs, live: true, all: true };
    }
    if (!sp.ms) {
      var ok = function (t) { return typeof t === "number" && !isNaN(t); };
      var ws = ok(weekStartMs) ? weekStartMs : nowMs - WEEK_MS;
      var re = ok(resetAtMs) && resetAtMs > ws ? resetAtMs : ws + WEEK_MS;
      var wb = Math.max(0, back | 0);
      return { fromMs: ws - wb * WEEK_MS, toMs: re - wb * WEEK_MS, live: wb === 0, week: true };
    }
    var b = Math.max(0, back | 0), to = nowMs - b * sp.ms;
    return { fromMs: to - sp.ms, toMs: to, live: b === 0 };
  }

  // Axis labels: as Lanes for 1 h / 6 h / 24 h; days ("Tue 06" at each midnight) for 7 d. This week: a day from the
  // reset day to the next, at the reset's hour (Thu 08 ... Thu 15); the two at the ends are marked edge "l" and "r".
  function historyAxis(key, fromMs, toMs, offsetMin) {
    var sp = HISTORY_SPANS[historySpanOf(key)];
    if (sp.lanes) return axisLabels(sp.lanes, fromMs, toMs, offsetMin);
    var off = (offsetMin || 0) * 60000, out = [];
    if (sp.daily) {      // 4 weeks and All: a midnight every few days, at most eight labels
      var step = Math.max(1, Math.ceil((toMs - fromMs) / 86400000 / 7));
      for (var s = Math.ceil((fromMs + off) / 86400000) * 86400000 - off, i = 0; s < toMs; s += 86400000, i++) {
        if (i % step) continue;
        var p = (s - fromMs) / (toMs - fromMs) * 100;
        if (p < EDGE_LEFT_PCT || p > EDGE_RIGHT_PCT) continue;
        var dx = new Date(s + off);
        out.push({ text: DAYS[dx.getUTCDay()] + " " + pad(dx.getUTCDate()), pct: p });
      }
      return out;
    }
    if (!sp.ms) {
      for (var k = 0; fromMs + k * 86400000 <= toMs + 1000; k++) {
        var at = fromMs + k * 86400000, dd = new Date(at + off), lb = { text: DAYS[dd.getUTCDay()] + " " + pad(dd.getUTCDate()),
          pct: Math.min(100, (at - fromMs) / (toMs - fromMs) * 100) };
        if (k === 0) lb.edge = "l";
        else if (at >= toMs - 1000) lb.edge = "r";
        out.push(lb);
      }
      return out;
    }
    for (var t = Math.ceil((fromMs + off) / 86400000) * 86400000 - off; t < toMs; t += 86400000) {
      var pct = (t - fromMs) / (toMs - fromMs) * 100;
      if (pct < EDGE_LEFT_PCT || pct > EDGE_RIGHT_PCT) continue;
      var d = new Date(t + off);
      out.push({ text: DAYS[d.getUTCDay()] + " " + pad(d.getUTCDate()), pct: pct });
    }
    return out;
  }

  // "Sun 04 Oct 19:18" at a fixed offset.
  function formatDayTime(msv, offsetMin) {
    var d = new Date(msv + (offsetMin || 0) * 60000);
    return DAYS[d.getUTCDay()] + " " + pad(d.getUTCDate()) + " " + MONTHS[d.getUTCMonth()] + " " + pad(d.getUTCHours()) + ":" + pad(d.getUTCMinutes());
  }
  function windowText(w, offsetMin) {
    return formatDayTime(w.fromMs, offsetMin) + " \u2192 " + (w.live && !w.week ? "now" : formatDayTime(w.toMs, offsetMin));
  }
  // Where an instant sits across a window, in % (0 to 100).
  function nowPct(t, fromMs, toMs) { return Math.max(0, Math.min(100, (t - fromMs) / (toMs - fromMs) * 100)); }
  // This week's projection (v14.2): from now's reading to reset_at at the week's average rate so far, the figure
  // pace() calls projected ("projects N% at reset"), as a path in the chart's 1000 x 100 box, its end value and where
  // it sits (top, %). Null when pace() has no projection yet, or the window is not the week now is in.
  function projection(usage, nowMs, fromMs, toMs) {
    var p = pace(usage, nowMs), re = ms(usage.reset_at);
    if (p.projected === null || re === null || nowMs < fromMs || nowMs > toMs || re > toMs + 60000) return null;
    var span = toMs - fromMs;
    function f(n) { return (Math.round(n * 10) / 10).toFixed(1); }
    function y(v) { return 100 - Math.max(0, Math.min(100, v)); }
    return { d: "M" + f((nowMs - fromMs) / span * 1000) + " " + f(y(usage.used_pct)) + "L" + f((re - fromMs) / span * 1000) + " " +
      f(y(p.projected)), end: p.projected, text: Math.round(p.projected) + "%", top: y(p.projected) };
  }
  // "Thu 08 Oct 12:18–13:18"
  function binRangeText(startMs, binMs, offsetMin) {
    var e = new Date(startMs + binMs + (offsetMin || 0) * 60000);
    return formatDayTime(startMs, offsetMin) + "\u2013" + pad(e.getUTCHours()) + ":" + pad(e.getUTCMinutes());
  }

  // cell level: f = sqrt(calls / max) -> l0 (0), l1 (< .30), l2 (< .55), l3 (< .80), l4.
  function heatLevel(calls, max) {
    if (!(calls > 0) || !(max > 0)) return "l0";
    var f = Math.sqrt(calls / max);
    return f < 0.30 ? "l1" : f < 0.55 ? "l2" : f < 0.80 ? "l3" : "l4";
  }

  function pointsOf(doc) {
    return ((doc && doc.usage && doc.usage.points) || []).map(function (p) { return { t: ms(p.t), v: p.used_pct, src: p.source }; })
      .filter(function (p) { return p.t !== null && typeof p.v === "number"; });
  }
  // The used % at an instant: the last reading at or before it (a reset point counts), or null.
  function usageAt(points, tMs) {
    var v = null;
    for (var i = 0; i < points.length && points[i].t <= tMs; i++) v = points[i].v;
    return v;
  }

  // row 1 as paths in a 1000 x 100 box (y = 100 - %): the used line, the target line of every week the window
  // touches (0 % at its start to target_pct at its reset; earlier weeks are known from the reset points), and the
  // deviation fill between them; the reset markers. week: {start, reset_at, target_pct} (the current week).
  function chartGeometry(doc, fromMs, toMs) {
    var pts = pointsOf(doc), span = toMs - fromMs, wk = (doc && doc.week) || null;
    var target = wk && typeof wk.target_pct === "number" ? wk.target_pct : 87;
    function x(t) { return Math.max(0, Math.min(1000, (t - fromMs) / span * 1000)); }
    function y(v) { return 100 - Math.max(0, Math.min(100, v)); }
    function f(n) { return (Math.round(n * 10) / 10).toFixed(1); }
    var weeks = [], resets = [];
    pts.forEach(function (p) { if (p.src === "reset") { weeks.push({ start: p.t - WEEK_MS, reset: p.t }); resets.push(p.t); } });
    if (wk && ms(wk.start) !== null && ms(wk.reset_at) !== null) weeks.push({ start: ms(wk.start), reset: ms(wk.reset_at) });
    // half-open: an instant at a reset belongs to the week that starts there
    function weekOf(t) { for (var i = 0; i < weeks.length; i++) if (t >= weeks[i].start && t < weeks[i].reset) return weeks[i]; return null; }
    function tgt(t, w) { return target * Math.max(0, Math.min(1, (t - w.start) / (w.reset - w.start))); }
    // runs: readings split at each reset (the reset's "old week" point ends one run, its 0 starts the next)
    var runs = [], cur = [];
    pts.forEach(function (p) {
      if (p.src === "reset") { if (cur.length) runs.push(cur); cur = [p]; } else cur.push(p);
    });
    if (cur.length) runs.push(cur);
    var used = "", dev = "";
    runs.forEach(function (r) {
      r = r.filter(function (p) { return p.t >= fromMs && p.t <= toMs; });
      if (!r.length) return;
      used += r.map(function (p, i) { return (i ? "L" : "M") + f(x(p.t)) + " " + f(y(p.v)); }).join("");
      var w = weekOf(r[0].t) || weekOf(r[r.length - 1].t - 1);
      if (!w) return;
      dev += r.map(function (p, i) { return (i ? "L" : "M") + f(x(p.t)) + " " + f(y(p.v)); }).join("") +
        r.slice().reverse().map(function (p) { return "L" + f(x(p.t)) + " " + f(y(tgt(p.t, w))); }).join("") + "Z";
    });
    var tline = "";
    weeks.forEach(function (w) {
      var a = Math.max(w.start, fromMs), b = Math.min(w.reset, toMs);
      if (b > a) tline += "M" + f(x(a)) + " " + f(y(tgt(a, w))) + "L" + f(x(b)) + " " + f(y(tgt(b, w)));
    });
    return { used: used, target: tline, dev: dev,
      // (a window that starts at the reset shows its marker at the left edge)
      resets: resets.filter(function (t) { return t >= fromMs && t < toMs; }).map(function (t) { return { t: t, pct: (t - fromMs) / span * 100 }; }),
      targetAt: function (t) { var w = weekOf(t); return w ? tgt(t, w) : null; } };
  }

  // row 2: on-pace rate (points per bin), bar heights (% of the taller of the peak and the rate), the peak.
  function burnGeometry(burn, binMinutes, target) {
    var rate = (typeof target === "number" ? target : 87) / 10080 * binMinutes;
    var peak = -1, max = 0, above = 0;
    (burn || []).forEach(function (b, i) { if (b > max) { max = b; peak = i; } if (b > rate) above++; });
    var scale = Math.max(max, rate) || 1;
    return { rate: rate, ratePct: rate / scale * 100, peak: peak, above: above,
      heights: (burn || []).map(function (b) { return Math.max(0, b) / scale * 100; }) };
  }
  // "per hour", "per 15 min" ...
  function binWords(binMinutes) { return binMinutes === 1440 ? "day" : binMinutes === 60 ? "hour" : binMinutes + " min"; }
  function binsWords(binMinutes) { return binMinutes === 1440 ? "days" : binMinutes === 60 ? "hours" : "bins"; }   // as the references
  // The on-pace rate as the references print it: 0.52, 0.13, 0.043, 0.009 (three decimals below 0.1).
  function formatRate(r) { return r < 0.1 ? r.toFixed(3) : r.toFixed(2); }

  // The heatmap's rows: sections in roster order, each trade with its specialist types (by run count),
  // shares of the span's used points (a trade's own row includes its types), call totals, and the shared cell maximum
  // over every row on screen (expanded type rows included).
  var HISTORY_SECTIONS = [["core", "Core"], ["trade", "Trades"], ["daemon", "Daemons"], ["memory", "Memory"]];
  function historyRows(doc, expanded) {
    var used = doc && doc.usage && doc.usage.used_pts > 0 ? doc.usage.used_pts : 0;
    var specs = (doc && doc.specialists) || [], out = [], max = 0;
    function sum(a) { return (a || []).reduce(function (x, y) { return x + y; }, 0); }
    function share(p) { return used > 0 ? (p || 0) / used : 0; }
    var known = HISTORY_SECTIONS.map(function (s) { return s[0]; });
    var secs = HISTORY_SECTIONS.concat([["other", "Other"]]);
    secs.forEach(function (sec) {
      var rows = ((doc && doc.agents) || []).filter(function (a) { return sec[0] === "other" ? known.indexOf(a.kind) === -1 : a.kind === sec[0]; });
      if (!rows.length) return;
      out.push({ type: "section", key: sec[0], title: sec[1] });
      rows.forEach(function (a) {
        var types = specs.filter(function (g) { return g.parent === a.id; }).sort(function (p, q) { return q.runs - p.runs || (p.name < q.name ? -1 : 1); });
        var runs = types.reduce(function (n, g) { return n + (g.runs || 0); }, 0);
        var pts = (a.usage_pts || 0) + types.reduce(function (n, g) { return n + (g.usage_pts || 0); }, 0);
        var open = !!(expanded && expanded[a.id]) && types.length > 0;
        out.push({ type: "agent", id: a.id, name: a.id, model: a.model || "", kind: a.kind, calls: a.calls || [], flags: a.flags || [],
          total: sum(a.calls), share: share(pts), runs: runs, types: types.length, open: open });
        (a.calls || []).forEach(function (c) { if (c > max) max = c; });
        if (open) types.forEach(function (g) {
          out.push({ type: "spec", id: a.id + "\u203a" + g.name, name: g.name, parent: a.id, runs: g.runs, calls: g.calls || [],
            flags: g.flags || [], total: sum(g.calls), share: share(g.usage_pts) });
          (g.calls || []).forEach(function (c) { if (c > max) max = c; });
        });
      });
    });
    return { rows: out, max: max, basis: doc && doc.share_basis === "calls" ? "calls" : "tokens" };
  }

  // The readout for bin i: its time range, the used % at its end, the burn and how many times the on-pace rate, and the
  // three busiest agents by calls. peak: the default card's wording.
  function historyReadout(doc, i, offsetMin) {
    var from = ms(doc.from), binMs = doc.bin_minutes * 60000, burn = (doc.usage && doc.usage.burn_pts) || [];
    var target = doc.week && typeof doc.week.target_pct === "number" ? doc.week.target_pct : 87;
    var rate = target / 10080 * doc.bin_minutes, b = burn[i] || 0;
    var top = ((doc.agents) || []).map(function (a) { return { id: a.id, n: (a.calls || [])[i] || 0 }; })
      .filter(function (x) { return x.n > 0; }).sort(function (p, q) { return q.n - p.n || (p.id < q.id ? -1 : 1); }).slice(0, 3);
    var end = usageAt(pointsOf(doc), from + (i + 1) * binMs);
    var pace = rate > 0 ? b / rate : 0;
    return { range: binRangeText(from + i * binMs, binMs, offsetMin), usedEnd: end, burn: b, pace: pace, top: top,
      burnText: "+" + b.toFixed(2) + " pts (" + pace.toFixed(1) + "\u00d7 pace)",
      peakText: "+" + b.toFixed(2) + " pts (" + pace.toFixed(1) + "\u00d7 pace)" + (top.length ? " \u00b7 busiest " + top[0].id + ", " + top[0].n + " calls" : ""),
      hoverText: (end === null ? "" : "used " + end.toFixed(1) + "% at end \u00b7 ") + "+" + b.toFixed(2) + " pts (" + pace.toFixed(1) + "\u00d7 pace)" +
        (top.length ? " \u00b7 " + top.map(function (x) { return x.id + " " + x.n; }).join(", ") : " \u00b7 no calls") };
  }

  // Which sources the span's readings came from: "live rate limits", "meter" or both, with counts.
  function usageSources(doc) {
    var c = {};
    pointsOf(doc).forEach(function (p) { if (p.src !== "reset") c[p.src] = (c[p.src] || 0) + 1; });
    var parts = [];
    if (c.rate_limits) parts.push("live rate limits " + c.rate_limits);
    if (c.meter) parts.push("meter " + c.meter);
    Object.keys(c).forEach(function (k) { if (k !== "rate_limits" && k !== "meter") parts.push(k + " " + c[k]); });
    return parts.length ? "readings: " + parts.join(" \u00b7 ") : "no readings in this span";
  }

  // ---- Step 4: SSE events, connection state, change highlighting, subagent removal ----
  var CONTEXT_HOT = 70;      // context_pct at or above this is red; crossing it flashes the cell
  var RECONNECT_MS = 5000;   // disconnected this long -> "reconnecting..."
  var OFFLINE_MS = 30000;    // disconnected this long -> "offline since HH:MM:SS", data dims
  var LINGER_MS = 8000;      // a removed subagent's row stays this long
  var COLLAPSE_MS = 300;     // then collapses over this long

  function copyAssign(a, b) { var o = {}, k; for (k in a) o[k] = a[k]; for (k in b) o[k] = b[k]; return o; }
  function indexById(list, id) {
    for (var i = 0; i < list.length; i++) if (list[i] && list[i].id === id) return i;
    return -1;
  }

  // Apply one SSE event to a snapshot and return the NEW snapshot; the input is never mutated.
  // An unknown event name, malformed data or an unknown agent id returns the same snapshot object (identity),
  // so a caller can tell "nothing changed" with ===.
  //   agent          upsert by id (an unknown id is appended)
  //   agent_removed  drop the agent. The 8 s linger is the caller's job (removalPhase); this is the final removal.
  //   tool_call      set tool; append t to history.tool_calls (once; ticks older than 15 min before t are
  //                  dropped); last_update is not touched: staleness follows agent events only
  //   usage          replace;   mail  upsert by id (a new message goes first, as in the snapshot: newest first)
  function applyEvent(snap, name, data) {
    if (snap && name === "usage" && data === null) return copyAssign(snap, { usage: null }); // collector: meter gone
    if (!snap || !data || typeof data !== "object" || Array.isArray(data)) return snap;
    if (name === "sources") return copyAssign(snap, { sources: data });
    var agents = snap.agents || [], i, arr;
    if (name === "agent") {
      if (typeof data.id !== "string" || !data.id) return snap;
      i = indexById(agents, data.id);
      arr = agents.slice();
      if (i === -1) arr.push(data); else arr[i] = data;
      return copyAssign(snap, { agents: arr });
    }
    if (name === "agent_removed") {
      i = indexById(agents, data.id);
      if (i === -1) return snap;
      arr = agents.slice();
      arr.splice(i, 1);
      return copyAssign(snap, { agents: arr });
    }
    if (name === "tool_call") {
      i = indexById(agents, data.id);
      if (i === -1) return snap;
      var a = agents[i], patch = {};
      if (typeof data.tool === "string" || data.tool === null) patch.tool = data.tool;
      var t = ms(data.t);
      if (t !== null) {
        var calls = (a.history && a.history.tool_calls) || [];
        if (calls.indexOf(data.t) === -1) {
          calls = calls.filter(function (c) { var v = ms(c); return v === null || v >= t - WINDOW_MS; }).concat([data.t]);
          patch.history = copyAssign(a.history || { segments: [] }, { tool_calls: calls });
        }
      }
      arr = agents.slice();
      arr[i] = copyAssign(a, patch);
      return copyAssign(snap, { agents: arr });
    }
    if (name === "usage") return copyAssign(snap, { usage: data });
    if (name === "mail") {
      if (typeof data.id !== "string" || !data.id) return snap;
      var mail = (snap.mail || []).slice();
      i = indexById(mail, data.id);
      if (i === -1) mail.unshift(data); else mail[i] = data;
      return copyAssign(snap, { mail: mail });
    }
    return snap;
  }

  // indicator: how long the stream has been down (ms; null or <= 0 when it is up) -> the state.
  // < 5 s live (a blip is not shown), 5 s up to 30 s reconnecting, 30 s and more offline (data dims).
  function connectionState(disconnectedMs) {
    var d = typeof disconnectedMs === "number" && disconnectedMs > 0 ? disconnectedMs : 0;
    if (d >= OFFLINE_MS) return { state: "offline", dim: true };
    if (d >= RECONNECT_MS) return { state: "reconnecting", dim: false };
    return { state: "live", dim: false };
  }

  // "09:01:42" at a fixed offset (minutes east of UTC); used for "offline since HH:MM:SS".
  function formatTimeAt(ms_, offsetMin) {
    var d = new Date(ms_ + (offsetMin || 0) * 60000);
    return pad(d.getUTCHours()) + ":" + pad(d.getUTCMinutes()) + ":" + pad(d.getUTCSeconds());
  }

  // timeline of a removed subagent, from the moment agent_removed arrived:
  //   0 .. 8 s "linger" (dimmed, age reads "done"), 8 s .. 8.3 s "collapse" (height closes), after that "gone".
  function removalPhase(elapsedMs) {
    var e = typeof elapsedMs === "number" && elapsedMs > 0 ? elapsedMs : 0;
    if (e < LINGER_MS) return "linger";
    if (e < LINGER_MS + COLLAPSE_MS) return "collapse";
    return "gone";
  }

  // The row colour a display state flashes in: purple working, amber waiting, red stale; none otherwise.
  function rowFlash(displayStateName) {
    return displayStateName === "working" || displayStateName === "waiting" || displayStateName === "stale" ? displayStateName : null;
  }

  // What flashes when `prev` becomes `next`, evaluated at nowMs. Returns {cells, row}:
  //   cells  subset of ["tool", "task", "context"] in that order: tool changed (to anything, including none);
  //          task.done went up (both tasks present); context_pct crossed up through 70 (both values present)
  //   row    "working" | "waiting" | "stale" when the DISPLAY state changed to that, else null
  // Nothing else flashes: last_update, state_since, model, task title and a fall in done/context are silent, so an
  // age-only update (or an identical agent) gives {cells: [], row: null}. A missing prev (a new agent) is silent
  // too: appearing is a separate one-shot flash.
  function diffAgent(prev, next, nowMs) {
    var out = { cells: [], row: null };
    if (!prev || !next) return out;
    if ((prev.tool == null ? null : prev.tool) !== (next.tool == null ? null : next.tool)) out.cells.push("tool");
    var pd = prev.task && typeof prev.task.done === "number" ? prev.task.done : null;
    var nd = next.task && typeof next.task.done === "number" ? next.task.done : null;
    if (pd !== null && nd !== null && nd > pd) out.cells.push("task");
    var pc = typeof prev.context_pct === "number" ? prev.context_pct : null;
    var nc = typeof next.context_pct === "number" ? next.context_pct : null;
    if (pc !== null && nc !== null && pc < CONTEXT_HOT && nc >= CONTEXT_HOT) out.cells.push("context");
    var ps = displayState(prev, nowMs), ns = displayState(next, nowMs);
    if (ps !== ns) out.row = rowFlash(ns);
    return out;
  }

  // ---- Step 5: Mail view helpers, safe Markdown, clipboard payload ----

  // "Fri 09 Oct 07:49" from the ISO string's own wall-clock fields (no browser timezone). "" if unparsable.
  function formatReceived(iso) {
    var m = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/.exec(String(iso));
    if (!m) return "";
    var d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3]));
    return DAYS[d.getUTCDay()] + " " + m[3] + " " + MONTHS[+m[2] - 1] + " " + m[4] + ":" + m[5];
  }

  // The "Copy for Claude Design" payload, exact.
  // The known parts of "kind · model": the collector sends null where the sender is not in its roster.
  function fromParts(msg) {
    return [msg.from_kind, msg.from_model].filter(function (x) { return x !== null && x !== undefined && x !== ""; });
  }
  function copyPayload(msg) {
    var parts = fromParts(msg);
    return "# " + msg.subject + "\n\nFrom: " + msg.from_name + (parts.length ? " (" + parts.join(" · ") + ")" : "") + "\n" +
      "Received: " + formatReceived(msg.received_at) + " · " + msg.id + "\n\n" + msg.body_md;
  }

  // Characters as a person counts them (code points, not UTF-16 units).
  function charCount(s) { return Array.from(String(s)).length; }

  // The status text after a successful copy. kind: "design" | "text".
  function copiedText(kind, s) {
    return kind === "design" ? "Copied for Claude Design · Markdown, " + charCount(s) + " chars"
      : "Copied text · " + charCount(s) + " chars";
  }
  var CLIPBOARD_BLOCKED = "Clipboard blocked here. Open the preview below and select the text.";

  // Newest first (ties keep the input order).
  function mailNewestFirst(mail) {
    return (mail || []).map(function (m, i) { return { m: m, i: i, t: ms(m.received_at) }; }).sort(function (a, b) {
      var ta = a.t === null ? -Infinity : a.t, tb = b.t === null ? -Infinity : b.t;
      return tb !== ta ? (tb > ta ? 1 : -1) : a.i - b.i;
    }).map(function (x) { return x.m; });
  }

  // The Mail view's list model. filter: "unhandled" | "all". Items are newest first with their age text and
  // flags; `old` (amber age) is true only for an unhandled message of 1 h or more.
  // v19.5 (K7): kind filters the list by each letter's kind (Health's classifier); "any" or none shows every kind.
  // kinds: the letters the Unhandled/All choice shows, by kind, for the filter's buttons.
  var MAIL_KINDS = ["hands", "decision", "awareness", "none"];
  function mailView(mail, filter, nowMs, kind) {
    var all = mailNewestFirst(mail);
    var unhandled = all.filter(function (m) { return !m.handled; });
    var mb = mailbox(mail, nowMs);
    var base = filter === "all" ? all : unhandled;
    var on = MAIL_KINDS.indexOf(kind) !== -1;
    var shown = on ? base.filter(function (m) { return m.kind === kind; }) : base;
    var kinds = [["any", base.length]].concat(MAIL_KINDS.map(function (k) {
      return [k, base.filter(function (m) { return m.kind === k; }).length]; }));
    var items = shown.map(function (m) {
      var t = ms(m.received_at), sec = t === null ? 0 : Math.max(0, (nowMs - t) / 1000);
      return { msg: m, ageText: formatMailAge(sec), old: !m.handled && sec >= 3600,
        tagText: [m.tag || "", m.handled ? "handled" : ""].filter(Boolean).join(" · "),
        kindText: m.kind || "kind not recorded" };
    });
    return { items: items, rows: foldMail(items, nowMs), unhandledCount: unhandled.length, allCount: all.length, kinds: kinds,
      summary: unhandled.length ? unhandled.length + " unhandled · oldest " + mb.oldestText : "0 unhandled",
      oldestText: mb.oldestText, oldestOld: mb.oldestOld };
  }

  // v18.5 (K5): a flood folds. Letters from one sender with one subject (and alike handled or not), each within an hour
  // of the newest of them, are one row with a count; the row opens the newest. Only the list folds: nothing is filed,
  // moved or deleted, and the counts above are the letters'. items: mailView's, newest first.
  var FOLD_WITHIN_MS = 3600000;
  function foldMail(items, nowMs) {
    var rows = [], open = {};
    items.forEach(function (it) {
      var m = it.msg, key = JSON.stringify([m.from, m.subject, !!m.handled]), t = ms(m.received_at);
      var r = open[key];
      if (r && t !== null && r.t !== null && r.t - t <= FOLD_WITHIN_MS) {
        r.count++; r.ids.push(m.id); r.old = r.old || it.old;
        r.oldestT = t;
        return;
      }
      r = open[key] = { msg: m, ageText: it.ageText, tagText: it.tagText, kindText: it.kindText, old: it.old, count: 1, ids: [m.id], t: t,
        oldestT: t, newestText: it.ageText };
      rows.push(r);
    });
    rows.forEach(function (r) {
      r.oldestText = r.oldestT === null ? r.newestText : formatMailAge(Math.max(0, (nowMs - r.oldestT) / 1000));
      if (r.count > 1 && r.oldestText !== r.newestText) r.ageText = r.newestText + "\u2013" + r.oldestText;
      delete r.t; delete r.oldestT;
    });
    return rows;
  }

  // Which message the viewer shows: the wanted id if that message exists (even when the filter hides it, so a
  // link to a handled message works), else the newest in the filter, else null (empty state).
  function resolveSelection(mail, filter, wantedId) {
    var list = mail || [];
    if (wantedId != null && indexById(list, wantedId) !== -1) return wantedId;
    var shown = mailNewestFirst(list).filter(function (m) { return filter === "all" || !m.handled; });
    return shown.length ? shown[0].id : null;
  }

  // After `id` is marked handled under the Unhandled filter: the next unhandled message in list order (the one
  // below it, i.e. older), else the one above, else null. orderedIds is the list as shown before the change.
  function nextAfterHandled(orderedIds, id) {
    var i = orderedIds.indexOf(id);
    if (i === -1) return orderedIds.length ? orderedIds[0] : null;
    if (i + 1 < orderedIds.length) return orderedIds[i + 1];
    if (i > 0) return orderedIds[i - 1];
    return null;
  }

  // "UNHANDLED · DESIGN BRIEF" / "HANDLED · …"
  function mailKicker(msg) {
    return (msg.handled ? "HANDLED" : "UNHANDLED") + (msg.tag ? " · " + String(msg.tag).toUpperCase() : "");
  }

  // Minimal safe Markdown -> node description tree. No HTML is ever produced or interpreted: everything outside
  // the supported syntax stays literal text, and app.js builds DOM with createElement/textContent.
  //   blocks: {type:"h2", text} {type:"p", inline} {type:"ul"|"ol", items:[inline,...]} {type:"code", text}
  //   inline: [{type:"text"|"code"|"bold", text}]
  function parseInline(src) {
    var out = [], re = /`([^`\n]+)`|\*\*([^*\n]+?)\*\*/g, last = 0, m;
    src = String(src);
    function text(t) { if (t) { if (out.length && out[out.length - 1].type === "text") out[out.length - 1].text += t; else out.push({ type: "text", text: t }); } }
    while ((m = re.exec(src))) {
      text(src.slice(last, m.index));
      if (m[1] !== undefined) out.push({ type: "code", text: m[1] }); else out.push({ type: "bold", text: m[2] });
      last = m.index + m[0].length;
    }
    text(src.slice(last));
    return out;
  }

  function parseMarkdown(src) {
    var lines = String(src == null ? "" : src).replace(/\r\n?/g, "\n").split("\n");
    var blocks = [], i = 0, para = null, list = null;
    function flush() {
      if (para) { blocks.push({ type: "p", inline: parseInline(para.join(" ")) }); para = null; }
      list = null;
    }
    while (i < lines.length) {
      var line = lines[i], m;
      if (/^\s*```/.test(line)) {              // fenced code: to the closing fence, or to the end if unclosed
        flush();
        var code = [];
        i++;
        while (i < lines.length && !/^\s*```\s*$/.test(lines[i])) { code.push(lines[i]); i++; }
        i++;
        blocks.push({ type: "code", text: code.join("\n") });
        continue;
      }
      if (/^\s*$/.test(line)) { flush(); i++; continue; }
      if ((m = /^## +(.*\S)\s*$/.exec(line))) { flush(); blocks.push({ type: "h2", text: m[1] }); i++; continue; }
      var li = /^(?:- +(.*)|\d+\. +(.*))$/.exec(line);
      if (li) {
        var type = li[1] !== undefined ? "ul" : "ol";
        if (para) { blocks.push({ type: "p", inline: parseInline(para.join(" ")) }); para = null; }
        if (!list || list.type !== type) { list = { type: type, items: [], raw: [] }; blocks.push(list); }
        list.raw.push([li[1] !== undefined ? li[1] : li[2]]);
        i++; continue;
      }
      if (list && /^\s+\S/.test(line)) { list.raw[list.raw.length - 1].push(line.trim()); i++; continue; } // wrapped item
      if (list) list = null;
      (para = para || []).push(line.trim());
      i++;
    }
    flush();
    blocks.forEach(function (b) {
      if (b.raw) { b.items = b.raw.map(function (r) { return parseInline(r.join(" ")); }); delete b.raw; }
    });
    return blocks;
  }

  // ================================================================ Item 7: letters awaiting a reply
  // Everything here is derived from each agent's `awaiting` list; nothing is new on the wire but that list,
  // message.asks and sources.letters.
  var OWED_LEVEL = { other: 1, you: 2, loop: 3 };       // §8.2: the highest level open at a moment wins
  var OWED_CLASS = { 1: "g", 2: "a", 3: "r" };

  // §6 / §8.1: "45s", "47m", "2h 10m", "1d 2h", truncated (26 h 59 m reads 1d 2h; never rounded up).
  function formatOwedAge(sec) {
    sec = Math.max(0, Math.floor(sec));
    if (sec < 60) return sec + "s";
    if (sec < 3600) return Math.floor(sec / 60) + "m";
    if (sec < 86400) return Math.floor(sec / 3600) + "h " + pad(Math.floor((sec % 3600) / 60)) + "m";
    return Math.floor(sec / 86400) + "d " + Math.floor((sec % 86400) / 3600) + "h";
  }
  // v16.8 (K2): the read hook's first reads, when the collector has them: an edge's unread and read-not-answered letters,
  // each with the age of its oldest. Without them (no record) the edge keeps its one age.
  function addReads(edge, e, nowMs) {
    if (typeof e.unread !== "number" || typeof e.read !== "number") return;
    edge.unread = (edge.unread || 0) + e.unread;
    edge.read = (edge.read || 0) + e.read;
    [["unread_since", "unreadSec"], ["read_since", "readSec"]].forEach(function (k) {
      var t = ms(e[k[0]]);
      if (t === null) return;
      var age = Math.max(0, (nowMs - t) / 1000);
      if (edge[k[1]] === undefined || age > edge[k[1]]) edge[k[1]] = age;
    });
  }
  // "unread 3h 00m · read, not answered 2h 00m", or the edge's one age when there is no record of reads
  function owedAge(e) {
    if (typeof e.unread !== "number") return formatOwedAge(e.ageSec);
    var parts = [];
    if (e.unread && e.unreadSec !== undefined) parts.push("unread " + formatOwedAge(e.unreadSec));
    if (e.read && e.readSec !== undefined) parts.push("read, not answered " + formatOwedAge(e.readSec));
    return parts.length ? parts.join(" · ") : formatOwedAge(e.ageSec);
  }
  // §10: with sources.letters failing the page shows no chips (and the existing sources notice).
  function lettersOk(snap) {
    var s = snap && snap.sources && snap.sources.letters;
    return !(s && s.ok === false);
  }
  // A main agent's awaiting list as the data gives it (the owner first, then oldest). Subagents never carry one.
  function awaitingOf(agent, snap) {
    if (!agent || agent.kind === "subagent" || !Array.isArray(agent.awaiting) || !lettersOk(snap)) return [];
    return agent.awaiting.filter(function (e) { return e && typeof e.to === "string" && e.count > 0 && ms(e.since) !== null; });
  }
  // The roster as the page knows it: the main agents of the snapshot in section order (core, trades, daemons, memory).
  function rosterOf(snap) {
    var out = [];
    sections((snap && snap.agents) || []).forEach(function (sec) {
      sec.items.forEach(function (it) { if (it.agent.kind !== "subagent") out.push(it.agent); });
    });
    return out;
  }

  // Loop edges (§8.6): an agent -> agent edge whose recipient can reach the waiter back through agent -> agent edges.
  // edges: [{from, to}] with `to` an agent; -> {key "from>to": true}, plus the groups (union-find over loop edges).
  function loopEdges(edges) {
    var next = {};
    edges.forEach(function (e) { (next[e.from] = next[e.from] || []).push(e.to); });
    function reaches(a, b) {
      var seen = {}, todo = [a];
      while (todo.length) {
        var x = todo.pop();
        if (x === b) return true;
        if (seen[x]) continue;
        seen[x] = true;
        (next[x] || []).forEach(function (y) { todo.push(y); });
      }
      return false;
    }
    var on = {}, parent = {};
    function root(x) { if (parent[x] === undefined) parent[x] = x; while (parent[x] !== x) x = parent[x] = parent[parent[x]]; return x; }
    edges.forEach(function (e) {
      if (reaches(e.to, e.from)) { on[e.from + ">" + e.to] = true; parent[root(e.from)] = root(e.to); }
    });
    var groups = {};
    Object.keys(parent).forEach(function (x) { (groups[root(x)] = groups[root(x)] || []).push(x); });
    return { on: on, groups: Object.keys(groups).map(function (k) { return groups[k]; }) };
  }

  // The whole "who is waiting on whom" picture, from every agent's awaiting. Edges come in roster order of the waiter,
  // then in the order of its list. kinds: "you" (owed by the owner), "session" (a design session), "agent".
  // v16.1 (K1): an ower named by a mailbox that is not its agent's name (the millwright's, issues) is that agent, and an
  // agent outside the sections (the millwright) is an agent; one waiter's letters to one agent are one edge.
  // opts.hideStale: leave out every edge whose oldest letter is older than monitor.waiting_stale_days (w.hidden says
  // how many); without it, every edge, as the chips and bands read them.
  function waits(snap, nowMs, opts) {
    var roster = rosterOf(snap), rank = {}, kindOf = {};
    roster.forEach(function (a, i) { rank[a.id] = i; kindOf[a.id] = a.kind; });
    Object.keys(OUTSIDE).forEach(function (name, i) {
      if (rank[name] === undefined) { rank[name] = roster.length + i; kindOf[name] = OUTSIDE[name]; }
    });
    var edges = [], byKey = {};
    roster.forEach(function (a) {
      awaitingOf(a, snap).forEach(function (e) {
        var t = ms(e.since), to = MAILBOX_OF[e.to] || e.to, key = a.id + ">" + to;
        var oid = to === OWNER.mailbox && typeof e.oldest_id === "string" && e.oldest_id ? e.oldest_id : null;
        var have = byKey[key];
        if (have) {
          have.count += e.count;
          addReads(have, e, nowMs);
          if (t < have.sinceMs) { have.sinceMs = t; have.ageSec = Math.max(0, (nowMs - t) / 1000); if (oid) have.oldestId = oid; }
          return;
        }
        edges.push(byKey[key] = { from: a.id, to: to, count: e.count, sinceMs: t, ageSec: Math.max(0, (nowMs - t) / 1000),
          oldestId: oid, kind: to === OWNER.mailbox ? "you" : rank[to] !== undefined ? "agent" : "session", loop: false });
        addReads(byKey[key], e, nowMs);
      });
    });
    var hidden = { edges: 0, letters: 0, days: WAITING_STALE_DAYS };
    if (opts && opts.hideStale) {
      var limit = WAITING_STALE_DAYS * 86400;
      edges = edges.filter(function (e) {
        if (e.ageSec <= limit) return true;
        hidden.edges += 1; hidden.letters += e.count;
        return false;
      });
    }
    var lp = loopEdges(edges.filter(function (e) { return e.kind === "agent"; }));
    edges.forEach(function (e) { e.loop = !!lp.on[e.from + ">" + e.to]; });
    var loops = lp.groups.map(function (members) {
      members.sort(function (x, y) { return rank[x] - rank[y]; });
      var inLoop = edges.filter(function (e) { return e.loop && members.indexOf(e.from) !== -1; });
      var formed = Math.max.apply(null, inLoop.map(function (e) { return e.sinceMs; }));
      var title;
      if (members.length === 2) title = members[0] + " ⇄ " + members[1];
      else {   // walk the cycle from the first member, roster-first at every fork
        var path = [members[0]], at = members[0];
        while (path.length <= members.length) {
          var outs = inLoop.filter(function (e) { return e.from === at; }).map(function (e) { return e.to; })
            .sort(function (x, y) { return rank[x] - rank[y]; });
          var nx = outs.filter(function (x) { return path.indexOf(x) === -1; })[0];
          if (nx === undefined) { path.push(members[0]); break; }
          path.push(nx); at = nx;
        }
        title = path.join(" → ");
      }
      return { members: members, formedMs: formed, ageSec: Math.max(0, (nowMs - formed) / 1000), title: title,
        sub: members.length === 2 ? "each is waiting on a reply from the other" : "each is waiting on the next" };
    }).sort(function (x, y) { return rank[x.members[0]] - rank[y.members[0]]; });
    var waiting = roster.filter(function (a) { return edges.some(function (e) { return e.from === a.id; }); }).map(function (a) { return a.id; });
    var owers = [OWNER.mailbox], sessions = [];
    edges.forEach(function (e) { if (e.kind === "session" && sessions.indexOf(e.to) === -1) sessions.push(e.to); });
    sessions.sort();
    owers = owers.concat(sessions).concat(roster.map(function (a) { return a.id; }).concat(Object.keys(OUTSIDE)).filter(function (id, i, all) {
      return all.indexOf(id) === i && edges.some(function (e) { return e.to === id; });
    }));
    var letters = 0, oldest = null;
    edges.forEach(function (e) { letters += e.count; if (oldest === null || e.sinceMs < oldest) oldest = e.sinceMs; });
    return { edges: edges, loops: loops, waiting: waiting, owers: owers, kindOf: kindOf, rank: rank, hidden: hidden,
      notWaiting: roster.filter(function (a) { return waiting.indexOf(a.id) === -1; }).map(function (a) { return a.id; }),
      letters: letters, oldestSec: oldest === null ? null : Math.max(0, (nowMs - oldest) / 1000),
      ownerOwed: edges.reduce(function (n, e) { return n + (e.kind === "you" ? e.count : 0); }, 0) };
  }
  function edgeOf(w, from, to) {
    for (var i = 0; i < w.edges.length; i++) if (w.edges[i].from === from && w.edges[i].to === to) return w.edges[i];
    return null;
  }
  function mailboxKindText(w, name) {
    return name === OWNER.mailbox ? "you" : w.rank[name] !== undefined ? "agent" : "design session";
  }

  // §8.1: the chips of one agent. At most two, then a "+N" chip whose title lists the rest.
  // -> [{text, cls ("aw an" | "aw lp" | "aw"), href (the owner only), title, aria}]
  function chips(agent, w, snap) {
    var seen = {};
    var list = awaitingOf(agent, snap).map(function (raw) {
      var e = { to: MAILBOX_OF[raw.to] || raw.to, count: raw.count };      // v16.1: issues is the millwright
      var edge = edgeOf(w, agent.id, e.to), loop = !!(edge && edge.loop);
      if (seen[e.to]) return null;
      seen[e.to] = true;
      if (edge) e.count = edge.count;
      var text = "awaiting " + e.to + (e.count > 1 ? " ×" + e.count : "") + " · " +
        formatOwedAge(edge ? edge.ageSec : 0) + (loop ? " · loop" : "");
      if (e.to === OWNER.mailbox) {
        var id = edge && edge.oldestId;
        return { text: text, cls: "aw an", href: id ? "#/mail/" + encodeURIComponent(id) : null,
          title: id ? null : OWNER.mailbox + " (you)", aria: text + (id ? ", open the oldest letter" : "") };
      }
      var title = e.to + " (" + mailboxKindText(w, e.to) + ")";
      if (loop) {
        var back = w.edges.filter(function (x) { return x.loop && x.from === e.to; }).map(function (x) { return x.to; });
        title += " · " + e.to + " is also waiting on " + back.join(", ");
      }
      return { text: text, cls: "aw" + (loop ? " lp" : ""), href: null, title: title, aria: null };
    }).filter(Boolean);
    if (list.length <= 2) return list;
    var rest = list.slice(2);
    return list.slice(0, 2).concat([{ text: "+" + rest.length, cls: "aw", href: null,
      title: rest.map(function (c) { return c.text; }).join("\n"), aria: null }]);
  }

  // §8.2 "Others owe": every owed letter not owed by the owner, owers by count then by age.
  function othersOwe(w) {
    var by = {}, total = 0, oldest = null, unread = 0, read = 0, known = false;
    w.edges.forEach(function (e) {
      if (e.kind === "you") return;
      total += e.count;
      if (typeof e.unread === "number") { known = true; unread += e.unread; read += e.read || 0; }   // v16.8 (K2)
      if (oldest === null || e.ageSec > oldest) oldest = e.ageSec;
      var o = by[e.to] || (by[e.to] = { name: e.to, count: 0, age: 0 });
      o.count += e.count;
      o.age = Math.max(o.age, e.ageSec);
    });
    var owers = Object.keys(by).map(function (k) { return by[k]; }).sort(function (a, b) { return b.count - a.count || b.age - a.age || (a.name < b.name ? -1 : 1); });
    return { total: total, oldestSec: oldest, text: owers.map(function (o) { return o.name + " " + o.count; }).join(" · "),
      reads: known ? [unread ? unread + " unread" : "", read ? read + " read, not answered" : ""].filter(Boolean).join(" · ") : "" };
  }

  // §8.2 / §8.5 bands: spans [{agent, to, since (ms), until (ms | null = still open)}] over [fromMs, toMs] -> per
  // agent [{left, width (percent of the window), level 1..3, cls}]. Moment by moment the highest level open wins; an
  // agent -> agent span is a loop while the recipient can reach the waiter back through spans open at that moment.
  // isAgent(name) says whether a recipient is an agent.
  function owedBands(spans, fromMs, toMs, nowMs, isAgent) {
    var span = toMs - fromMs, out = {};
    if (!(span > 0)) return out;
    var list = spans.map(function (s) {
      return { agent: s.agent, to: s.to, a: s.since, b: s.until === null || s.until === undefined ? nowMs : s.until };
    }).filter(function (s) { return s.b > fromMs && s.a < toMs && s.b > s.a; });
    var cuts = [fromMs, toMs];
    list.forEach(function (s) { [s.a, s.b].forEach(function (t) { if (t > fromMs && t < toMs) cuts.push(t); }); });
    cuts.sort(function (x, y) { return x - y; });
    var per = {};
    for (var i = 0; i + 1 < cuts.length; i++) {
      var a = cuts[i], b = cuts[i + 1];
      if (b <= a) continue;
      var mid = (a + b) / 2, open = list.filter(function (s) { return s.a <= mid && mid < s.b; });
      if (!open.length) continue;
      var lp = loopEdges(open.filter(function (s) { return isAgent(s.to); }).map(function (s) { return { from: s.agent, to: s.to }; })).on;
      var lv = {};
      open.forEach(function (s) {
        var l = s.to === OWNER.mailbox ? OWED_LEVEL.you : lp[s.agent + ">" + s.to] ? OWED_LEVEL.loop : OWED_LEVEL.other;
        if (!lv[s.agent] || l > lv[s.agent]) lv[s.agent] = l;
      });
      Object.keys(lv).forEach(function (ag) {
        var segs = per[ag] || (per[ag] = []), last = segs[segs.length - 1];
        if (last && last.b === a && last.level === lv[ag]) last.b = b;
        else segs.push({ a: a, b: b, level: lv[ag] });
      });
    }
    Object.keys(per).forEach(function (ag) {
      out[ag] = per[ag].map(function (s) {
        var left = (s.a - fromMs) / span * 100;
        return { left: Math.round(left * 1000) / 1000, width: Math.round((s.b - s.a) / span * 100000) / 1000,
          level: s.level, cls: OWED_CLASS[s.level] };
      });
    });
    return out;
  }
  // The Lanes band source: each agent's current awaiting as open spans.
  function awaitingSpans(snap) {
    var out = [];
    rosterOf(snap).forEach(function (a) {
      awaitingOf(a, snap).forEach(function (e) { out.push({ agent: a.id, to: e.to, since: ms(e.since), until: null }); });
    });
    return out;
  }
  // The History band source: /api/history `owed`.
  function historySpans(doc) {
    return ((doc && doc.owed) || []).map(function (o) {
      return { agent: o.agent, to: o.to, since: ms(o.since), until: o.until ? ms(o.until) : null };
    }).filter(function (s) { return s.since !== null && typeof s.agent === "string" && typeof s.to === "string"; });
  }

  // §8.6 ledger geometry. Positions are fixed by rule: waiters on the left in roster order (56 px rows of 40 px nodes),
  // owers on the right (the owner first in a 52 px node, then design sessions alphabetically, then agents in roster order).
  // Edges are cubic curves in a 1000-wide viewBox from x 180 (18 %) to x 800 (80 %), fanned 18 px apart at a waiter and
  // 10 px apart at an ower. Labels sit at the waiting end.
  // v16.1 (K1): a row is as tall as its edges need, the row height or perEdge px an edge, whichever is more, its node in
  // the row's middle, so a waiter's labels, fanOut px apart, never reach the next row's; the owers' rows the same.
  var LEDGER = { top: 30, row: 56, node: 40, you: 52, gap: 12, fanOut: 18, fanIn: 10, x1: 180, x2: 800, pad: 22, perEdge: 20 };
  function ledger(w) {
    var G = LEDGER, left = {}, right = {}, nodes = [];
    var outs = {}, ins = {};
    w.edges.forEach(function (e) { (outs[e.from] = outs[e.from] || []).push(e); (ins[e.to] = ins[e.to] || []).push(e); });
    var y = G.top;
    w.waiting.forEach(function (id) {
      var rowH = Math.max(G.row, (outs[id] || []).length * G.perEdge), top = y + (rowH - G.row) / 2;
      left[id] = { top: top, mid: top + G.node / 2 };
      nodes.push({ side: "left", id: id, top: top, h: G.node, loop: w.edges.some(function (e) { return e.loop && (e.from === id || e.to === id); }) });
      y += rowH;
    });
    y = G.top;
    w.owers.forEach(function (name) {
      var you = name === OWNER.mailbox, h = you ? G.you : G.node, base = you ? G.you + G.gap : G.row;
      var rowH = Math.max(base, (ins[name] || []).length * G.perEdge), top = y + (rowH - base) / 2;
      right[name] = { top: top, mid: top + h / 2 };
      nodes.push({ side: "right", id: name, top: top, h: h, you: you,
        loop: w.edges.some(function (e) { return e.loop && (e.from === name || e.to === name); }) });
      y += rowH;
    });
    function fan(list, e, step) { var i = list.indexOf(e); return (i - (list.length - 1) / 2) * step; }
    var edges = w.edges.map(function (e) {
      var y1 = left[e.from].mid + fan(outs[e.from], e, G.fanOut), y2 = right[e.to].mid + fan(ins[e.to], e, G.fanIn);
      var label = (e.loop ? "loop · " : "") + plural(e.count, "letter") + " · " + owedAge(e);
      return { from: e.from, to: e.to, y1: y1, y2: y2, cls: e.loop ? "loop" : e.kind, label: label, href: e.oldestId ? "#/mail/" + encodeURIComponent(e.oldestId) : null,
        d: "M" + G.x1 + " " + y1 + " C" + (G.x1 + 260) + " " + y1 + " " + (G.x2 - 260) + " " + y2 + " " + G.x2 + " " + y2 };
    });
    var brackets = w.loops.map(function (lp) {
      var mids = lp.members.map(function (m) { return left[m] ? left[m].mid : null; }).filter(function (v) { return v !== null; });
      var lo = Math.min.apply(null, mids), hi = Math.max.apply(null, mids);
      return { top: lo - 10, height: hi - lo + 20, title: "Loop: " + lp.title };
    });
    var bottom = 0;
    nodes.forEach(function (n) { bottom = Math.max(bottom, n.top + n.h); });
    return { height: nodes.length ? bottom + G.pad : 0, nodes: nodes, edges: edges, brackets: brackets };
  }
  // v16.1 (K1): the boxes the ledger draws, in px, for a ledger width px wide: nodes (the waiters' 18 %, the owers' 20 %)
  // and the labels (12 px monospace, 6 px padding each side, centred on their y), as the CSS draws them.
  var LABEL = { offset: 10, pad: 12, ch: 7.3, half: 8 };
  function ledgerBoxes(g, width) {
    var nodes = g.nodes.map(function (n) {
      var l = n.side === "left" ? 0 : width * 0.8, r = n.side === "left" ? width * 0.18 : width;
      return { id: n.id, left: l, right: r, top: n.top, bottom: n.top + n.h };
    });
    var labels = g.edges.map(function (e) {
      var l = width * 0.18 + LABEL.offset;
      return { left: l, right: l + LABEL.pad + e.label.length * LABEL.ch, top: e.y1 - LABEL.half, bottom: e.y1 + LABEL.half };
    });
    return { nodes: nodes, labels: labels };
  }
  // The graph's words: the header line, the aria-label and the phone list (loops first, then every other edge).
  // v16.1 (K1): what the toggle hides, and the one line the panel shows when it hides everything.
  function waitsText(w) {
    var head = plural(w.waiting.length, "agent") + " · " + plural(w.letters, "letter") + " owed a reply" +
      (w.oldestSec === null ? "" : " · oldest " + formatOwedAge(w.oldestSec));
    var loopsText = w.loops.length ? " · " + plural(w.loops.length, "loop") + ": " + w.loops.map(function (l) { return l.title; }).join(", ") : "";
    var aria = "Who is waiting on whom. " + w.edges.map(function (e) {
      return e.from + " waits on " + e.to + ", " + (e.loop ? "loop · " : "") + plural(e.count, "letter") + " · " + owedAge(e);
    }).join(". ");
    var rows = w.loops.map(function (l) {
      return { cls: "loop", l: l.title, r: "loop · " + formatOwedAge(l.ageSec), href: null, names: l.members.slice() };
    }).concat(w.edges.filter(function (e) { return !e.loop; }).map(function (e) {
        return { cls: e.kind, l: e.from + " → " + e.to, r: plural(e.count, "letter") + " · " + owedAge(e),
          href: e.oldestId ? "#/mail/" + encodeURIComponent(e.oldestId) : null, names: [e.from, e.to] };
      }));
    var h = w.hidden || { edges: 0, letters: 0, days: WAITING_STALE_DAYS };
    return { head: head, loops: loopsText, aria: aria, rows: rows,
      hidden: h.letters ? " · " + h.letters + " older than " + plural(h.days, "day") + " hidden" : "",
      allHidden: h.letters && !w.edges.length ? "All " + plural(h.letters, "owed letter") + " are older than " +
        plural(h.days, "day") + ": show all to see them." : "",
      foot: w.notWaiting.length ? "Not waiting on a reply: " + w.notWaiting.join(" · ") : "" };
  }

  // ---------------------------------------------------------------- v16.1 (K3): trace one agent's lines
  // target: {node: id} (a waiter, an ower, or both) or {edge: "from>to"} -> {nodes: {id: true}, edges: {"from>to": true}},
  // what stays at full strength; null for none. Only the edges w holds: a hidden one stays hidden.
  function traced(w, target) {
    if (!target) return null;
    var nodes = {}, edges = {};
    w.edges.forEach(function (e) {
      var key = e.from + ">" + e.to;
      if (target.edge ? target.edge === key : e.from === target.node || e.to === target.node) {
        edges[key] = true; nodes[e.from] = true; nodes[e.to] = true;
      }
    });
    if (target.node) nodes[target.node] = true;
    return { nodes: nodes, edges: edges };
  }
  // The highlight: what the pointer or the focus is on (hover) and what a click or Enter pinned. A pin wins; a click on
  // the pinned node, on empty space, or Escape clears it; a click on another node moves it.
  function traceInitial() { return { hover: null, pin: null }; }
  function traceReduce(s, a) {
    var hover = s.hover, pin = s.pin;
    if (a.type === "enter") hover = a.node ? { node: a.node } : a.edge ? { edge: a.edge } : null;
    else if (a.type === "leave" || a.type === "blur") hover = null;
    else if (a.type === "focus") hover = { node: a.node };
    else if (a.type === "click" || (a.type === "key" && a.key === "Enter" && a.node)) {
      if (pin === a.node) { pin = null; hover = null; } else pin = a.node;
    } else if (a.type === "empty" || a.type === "escape" || (a.type === "key" && a.key === "Escape")) { pin = null; hover = null; }
    return { hover: hover, pin: pin };
  }
  function traceActive(s) { return s.pin ? { node: s.pin } : s.hover; }
  // The header while a node or an edge is highlighted: its totals over the edges shown; a node's own hidden letters.
  // all: every edge (waits without hideStale); shown: what the graph draws.
  function traceText(all, shown, target) {
    if (!target) return "";
    if (target.edge) {
      var e = shown.edges.filter(function (x) { return x.from + ">" + x.to === target.edge; })[0];
      return e ? e.from + " → " + e.to + " · " + plural(e.count, "letter") + " · " + formatOwedAge(e.ageSec) : "";
    }
    var id = target.node, touch = function (x) { return x.from === id || x.to === id; };
    var mine = shown.edges.filter(touch), outs = mine.filter(function (x) { return x.from === id; }).length;
    var ins = mine.length - outs, letters = 0, oldest = 0, every = 0;
    mine.forEach(function (x) { letters += x.count; oldest = Math.max(oldest, x.ageSec); });
    all.edges.filter(touch).forEach(function (x) { every += x.count; });
    var parts = [id];
    if (outs) parts.push("waiting on " + outs);
    if (ins) parts.push("owed by " + ins);
    if (mine.length) parts.push(plural(letters, "letter"), "oldest " + formatOwedAge(oldest));
    return parts.join(" · ") + (every > letters ? " · " + (every - letters) + " older hidden" : "");
  }
  // The phone list's rows that touch a name (every row when none is given).
  function rowsTouching(rows, id) {
    return id ? rows.filter(function (r) { return (r.names || []).indexOf(id) !== -1; }) : rows;
  }

  // v17.1 (K5): the Reply box under an open letter: shown while the Handled switch is on (the snapshot's `reply`); the
  // protocol's five openings, "awareness, no action" first chosen; "Mark handled" ticked unless the letter is filed.
  function replyBox(snap, msg) {
    var r = snap && snap.reply;
    if (!r || !r.enabled || !msg) return null;
    return { openings: (r.openings || []).slice(), asking: r.default || "awareness, no action", markHandled: true,
      showTick: !msg.handled, max: r.max_chars || 8000 };
  }
  function replyCount(text, max) {
    var n = (text || "").length;
    return { text: n + " / " + max, over: n > max, empty: !(text || "").trim() };
  }
  // One Send, one POST: the reply written, its recipient poked, the original filed if ticked. Never a GET.
  function replyRequest(id, body, asking, handled) {
    return { url: "/api/mail/" + encodeURIComponent(id) + "/reply", method: "POST",
      body: JSON.stringify({ body: body, asking: asking, handled: !!handled }) };
  }
  function replyResult(j) {
    if (!j) return "Not sent";
    if (j.error) return "Not sent" + (j.step ? " (" + j.step + ")" : "") + ": " + j.error;
    var out = ["Reply filed: " + j.written];
    if (j.failed === "poke") out.push("the poke failed: poke it by hand");
    else if (j.poke) out.push(j.poke);
    if (j.handled === "moved") out.push("the original filed");
    else if (j.failed === "handled") out.push("the original was not filed (" + j.handled + ")");
    return out.join(" \u00b7 ");
  }

  // v17.11 (K6): the usage chart's readout leaves the plot. It sits in a strip of its own above the plot (under it below
  // 720 px), never over the usage line, the pace line or the projection; a thin marker shows the hour it describes.
  // The layout helper: plot {x, y, w, h} in px, the highlighted bin i of n, the page's width.
  var READOUT_STRIP = 46, READOUT_PHONE = 720;
  function readoutLayout(plot, i, n, width) {
    var phone = width < READOUT_PHONE;
    var box = phone ? { x: plot.x, y: plot.y + plot.h, w: plot.w, h: READOUT_STRIP }
      : { x: plot.x, y: plot.y - READOUT_STRIP, w: plot.w, h: READOUT_STRIP };
    return { where: phone ? "below" : "above", readout: box, marker: { x: plot.x + (i + 0.5) / n * plot.w } };
  }
  // v21 (K8): a document the collector served from what it kept, older than its cache, says how old it is; "" when young
  function keptNote(doc, nowMs) {
    var k = doc && doc.kept;
    if (!k || !k.as_of) return "";
    var at = Date.parse(k.as_of);
    if (isNaN(at)) return "";
    var secs = Math.max(0, Math.round(((nowMs == null ? Date.now() : nowMs) - at) / 1000));
    var age = secs < 90 ? secs + " second" + (secs === 1 ? "" : "s") : secs < 5400 ? Math.round(secs / 60) + " minutes"
      : Math.round(secs / 3600) + " hours";
    var d = new Date(at);
    return "Shown as read at " + pad(d.getHours()) + ":" + pad(d.getMinutes()) + ", " + age + " ago" +
      (k.reading_since ? "; the collector is reading it again." : ".");
  }

  var api = { keptNote: keptNote, readoutLayout: readoutLayout, replyBox: replyBox, replyCount: replyCount, replyRequest: replyRequest, replyResult: replyResult, laneLine: laneLine, configure: configure, owner: owner, VIEWS: VIEWS, BAR: BAR, START: START, parseRoute: parseRoute, taskOf: taskOf, formatClock: formatClock, pageTitle: pageTitle,
    STATES: STATES, STALE_MS: STALE_MS, WINDOW_MS: WINDOW_MS, PACE_TOLERANCE: PACE_TOLERANCE,
    displayState: displayState, sections: sections, counts: counts, runningOf: runningOf, longRun: longRun,
    formatTokens: formatTokens, contextOf: contextOf,
    LANE_SPANS: LANE_SPANS, LANE_SPAN_KEYS: LANE_SPAN_KEYS, spanOf: spanOf, axisLabels: axisLabels, spanLegend: spanLegend,
    binHeight: binHeight, slideBins: slideBins, spanSegments: spanSegments,
    HISTORY_SPANS: HISTORY_SPANS, HISTORY_SPAN_KEYS: HISTORY_SPAN_KEYS, historySpanOf: historySpanOf, historyWindow: historyWindow, projection: projection, nowPct: nowPct,
    historyAxis: historyAxis, formatDayTime: formatDayTime, windowText: windowText, binRangeText: binRangeText,
    heatLevel: heatLevel, usageAt: usageAt, pointsOf: pointsOf, chartGeometry: chartGeometry, burnGeometry: burnGeometry,
    binWords: binWords, binsWords: binsWords, formatRate: formatRate, historyRows: historyRows, historyReadout: historyReadout, usageSources: usageSources,
    formatAge: formatAge, ageText: ageText, formatMailAge: formatMailAge, mailbox: mailbox,
    isoWall: isoWall, pace: pace, timeline: timeline,
    tickTimes: tickTimes, applyEvent: applyEvent, connectionState: connectionState, formatTimeAt: formatTimeAt,
    removalPhase: removalPhase, rowFlash: rowFlash, diffAgent: diffAgent,
    CONTEXT_HOT: CONTEXT_HOT, RECONNECT_MS: RECONNECT_MS, OFFLINE_MS: OFFLINE_MS, LINGER_MS: LINGER_MS, COLLAPSE_MS: COLLAPSE_MS,
    formatReceived: formatReceived, copyPayload: copyPayload, charCount: charCount, copiedText: copiedText,
    CLIPBOARD_BLOCKED: CLIPBOARD_BLOCKED, mailNewestFirst: mailNewestFirst, mailView: mailView, foldMail: foldMail,
    resolveSelection: resolveSelection, nextAfterHandled: nextAfterHandled, mailKicker: mailKicker,
    parseInline: parseInline, parseMarkdown: parseMarkdown,
    fromParts: fromParts, syncedNow: syncedNow, isoOffsetMinutes: isoOffsetMinutes, formatClockAt: formatClockAt,
    formatOwedAge: formatOwedAge, owedAge: owedAge, lettersOk: lettersOk, awaitingOf: awaitingOf, rosterOf: rosterOf, loopEdges: loopEdges,
    waits: waits, chips: chips, othersOwe: othersOwe, owedBands: owedBands, awaitingSpans: awaitingSpans,
    historySpans: historySpans, ledger: ledger, LEDGER: LEDGER, ledgerBoxes: ledgerBoxes, waitsText: waitsText,
    traced: traced, traceInitial: traceInitial, traceReduce: traceReduce, traceActive: traceActive, traceText: traceText,
    rowsTouching: rowsTouching };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else window.FleetLogic = api;
})();
