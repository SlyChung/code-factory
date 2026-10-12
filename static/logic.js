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

  // SPEC 4.1. An unrecognised raw state is treated as "offline" so every agent is counted exactly once.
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
  // Subagent order is by first appearance (SPEC 4.2). state_since moves on every state change, so ordering on it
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

  // SPEC 4.2. Returns [{key, title, text, items:[{agent, nested}]}]. opts.merge joins Daemons and Memory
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

  // SPEC 4.3. Each agent counted once, by display state.
  function counts(agents, nowMs) {
    var c = { working: 0, waiting: 0, idle: 0, stale: 0, offline: 0 };
    (agents || []).forEach(function (a) { c[displayState(a, nowMs)]++; });
    return c;
  }

  // SPEC 5.4 token format: under 1 M as "256k", at or above 1 M as "1.0M"; unknown as "—".
  function formatTokens(n) {
    if (typeof n !== "number" || !isFinite(n) || n < 0) return "\u2014";
    var k = Math.round(n / 1000);
    if (k >= 1000) return (n / 1e6).toFixed(1) + "M";
    if (n > 0 && k === 0) return "<1k";
    return k + "k";
  }

  // The context of one agent (SPEC 3.2, 5.4; collector protocol v1.3): the percentage (context_pct, else tokens / limit),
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

  // SPEC 4.5 format.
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

  // ---- Stage 3: Lanes spans (SPEC 5.4) ----
  // key -> {ms, bin (minutes; null = raw ticks), every (label step, minutes), label: text on the button}
  var LANE_SPANS = {
    "15m": { ms: 15 * 60000, bin: null, label: "15 m" },
    "1h": { ms: 3600000, bin: 1, every: 10, label: "1 h" },
    "6h": { ms: 6 * 3600000, bin: 5, every: 60, label: "6 h" },
    "24h": { ms: 24 * 3600000, bin: 15, every: 180, label: "24 h" }
  };
  var LANE_SPAN_KEYS = ["15m", "1h", "6h", "24h"];
  var EDGE_LEFT_PCT = 3;     // SPEC 5.4: labels closer than 3% to an edge are dropped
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

  // SPEC 5.4 bar height (px) for a bin, 0 for an empty bin.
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

  // ---- Step 4: SSE events, connection state, change highlighting, subagent removal ----
  var CONTEXT_HOT = 70;      // SPEC 4.1 / 6: context_pct at or above this is red; crossing it flashes the cell
  var RECONNECT_MS = 5000;   // SPEC 3.5: disconnected this long -> "reconnecting..."
  var OFFLINE_MS = 30000;    // SPEC 3.5: disconnected this long -> "offline since HH:MM:SS", data dims
  var LINGER_MS = 8000;      // SPEC 4.4: a removed subagent's row stays this long
  var COLLAPSE_MS = 300;     // SPEC 4.4: then collapses over this long

  function copyAssign(a, b) { var o = {}, k; for (k in a) o[k] = a[k]; for (k in b) o[k] = b[k]; return o; }
  function indexById(list, id) {
    for (var i = 0; i < list.length; i++) if (list[i] && list[i].id === id) return i;
    return -1;
  }

  // Apply one SSE event (SPEC 3.5) to a snapshot and return the NEW snapshot; the input is never mutated.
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

  // SPEC 3.5 indicator: how long the stream has been down (ms; null or <= 0 when it is up) -> the state.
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

  // SPEC 4.4 timeline of a removed subagent, from the moment agent_removed arrived:
  //   0 .. 8 s "linger" (dimmed, age reads "done"), 8 s .. 8.3 s "collapse" (height closes), after that "gone".
  function removalPhase(elapsedMs) {
    var e = typeof elapsedMs === "number" && elapsedMs > 0 ? elapsedMs : 0;
    if (e < LINGER_MS) return "linger";
    if (e < LINGER_MS + COLLAPSE_MS) return "collapse";
    return "gone";
  }

  // The row colour a display state flashes in (SPEC 6): purple working, amber waiting, red stale; none otherwise.
  function rowFlash(displayStateName) {
    return displayStateName === "working" || displayStateName === "waiting" || displayStateName === "stale" ? displayStateName : null;
  }

  // SPEC 6. What flashes when `prev` becomes `next`, evaluated at nowMs. Returns {cells, row}:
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

  // SPEC 5.5 "Copy for Claude Design" payload, exact.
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
  function mailView(mail, filter, nowMs) {
    var all = mailNewestFirst(mail);
    var unhandled = all.filter(function (m) { return !m.handled; });
    var mb = mailbox(mail, nowMs);
    var shown = filter === "all" ? all : unhandled;
    var items = shown.map(function (m) {
      var t = ms(m.received_at), sec = t === null ? 0 : Math.max(0, (nowMs - t) / 1000);
      return { msg: m, ageText: formatMailAge(sec), old: !m.handled && sec >= 3600,
        tagText: [m.tag || "", m.handled ? "handled" : ""].filter(Boolean).join(" · ") };
    });
    return { items: items, unhandledCount: unhandled.length, allCount: all.length,
      summary: unhandled.length ? unhandled.length + " unhandled · oldest " + mb.oldestText : "0 unhandled",
      oldestText: mb.oldestText, oldestOld: mb.oldestOld };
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

  var api = { VIEWS: VIEWS, parseRoute: parseRoute, formatClock: formatClock, pageTitle: pageTitle,
    STATES: STATES, STALE_MS: STALE_MS, WINDOW_MS: WINDOW_MS, PACE_TOLERANCE: PACE_TOLERANCE,
    displayState: displayState, sections: sections, counts: counts, runningOf: runningOf, longRun: longRun,
    formatTokens: formatTokens, contextOf: contextOf,
    LANE_SPANS: LANE_SPANS, LANE_SPAN_KEYS: LANE_SPAN_KEYS, spanOf: spanOf, axisLabels: axisLabels, spanLegend: spanLegend,
    binHeight: binHeight, slideBins: slideBins, spanSegments: spanSegments,
    formatAge: formatAge, ageText: ageText, formatMailAge: formatMailAge, mailbox: mailbox,
    isoWall: isoWall, pace: pace, timeline: timeline,
    tickTimes: tickTimes, applyEvent: applyEvent, connectionState: connectionState, formatTimeAt: formatTimeAt,
    removalPhase: removalPhase, rowFlash: rowFlash, diffAgent: diffAgent,
    CONTEXT_HOT: CONTEXT_HOT, RECONNECT_MS: RECONNECT_MS, OFFLINE_MS: OFFLINE_MS, LINGER_MS: LINGER_MS, COLLAPSE_MS: COLLAPSE_MS,
    formatReceived: formatReceived, copyPayload: copyPayload, charCount: charCount, copiedText: copiedText,
    CLIPBOARD_BLOCKED: CLIPBOARD_BLOCKED, mailNewestFirst: mailNewestFirst, mailView: mailView,
    resolveSelection: resolveSelection, nextAfterHandled: nextAfterHandled, mailKicker: mailKicker,
    parseInline: parseInline, parseMarkdown: parseMarkdown,
    fromParts: fromParts, syncedNow: syncedNow, isoOffsetMinutes: isoOffsetMinutes, formatClockAt: formatClockAt };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else window.FleetLogic = api;
})();
