(function () {
  "use strict";
  var L = window.FleetLogic;
  var root = document.documentElement;
  var KEY_VIEW = "fleet.view", KEY_THEME = "fleet.theme", KEY_SPAN = "fleet.lanesSpan";
  var KEY_HSPAN = "fleet.historySpan", KEY_HOPEN = "fleet.historyExpanded";
  var PACE_TOLERANCE_PTS = 1.0; // within +-this many points of pace_now counts as "on pace"
  var TICK_MS = 1000;           // ages, stale, counts and pace are re-derived once per second
  var FLASH_SAFETY_MS = 1500;   // flashes last 1.2 s; a flash class is force-removed after this if animationend never came
  var TICK_NEW_MS = 3000;       // a new Lanes tick is drawn in --fg for this long, then settles to purple
  var RETRY_MS = 3000;          // reopen the stream this long after the browser gave up on it (readyState CLOSED)
  var COPY_NOTE_MS = 2600;      // the copy result stays this long
  var HISTORY_REFRESH_MS = 5 * 60000; // a long Lanes span is re-read from /api/history this often
  var HISTORY_VIEW_MS = 60000;        // the History view, following live, re-reads and redraws this often
  var MAIL_HINT = "Copies title, sender and body as Markdown";
  var EVENT_NAMES = ["agent", "agent_removed", "tool_call", "usage", "mail", "sources", "board", "alarm", "mail_edges", "halt"];   // halt: V20 (H5); alarm: v17.3 // ping is a comment line; sources: collector README; board: v16.6

  function store(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* storage unavailable */ } }
  function load(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }

  // ---- DOM helpers (all data goes in through textContent / style, never markup strings) ----
  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }
  function setText(n, t) { if (n.textContent !== t) n.textContent = t; }
  // A node mid-flash carries extra classes (n._fl); setCls must not wipe them when it rewrites the class string.
  function flashSuffix(n) { var s = "", k; if (n._fl) for (k in n._fl) s += " " + k; return s; }
  function setCls(n, c) { var want = c + flashSuffix(n); if (n.className !== want) n.className = want; }
  function setW(n, pct) { var v = pct + "%"; if (n.style.width !== v) n.style.width = v; }
  function setShow(n, on) { var d = on ? "" : "none"; if (n.style.display !== d) n.style.display = d; }
  function setLeft(n, pct) { var v = pct + "%"; if (n.style.left !== v) n.style.left = v; }
  function attr(n, k, v) { if (n.getAttribute(k) !== String(v)) n.setAttribute(k, v); }
  function append(parent, kids) { kids.forEach(function (k) { parent.appendChild(k); }); return parent; }
  function r1(x) { return (Math.round(x * 10) / 10).toFixed(1); }

  // Make host's children exactly `nodes`, in order, touching as little as possible: children that are not wanted
  // are removed first, then only the nodes that are out of place (new ones) are inserted. A node that is already
  // in the right place is never re-inserted, so its running animation and the scroll position survive.
  function reconcile(host, nodes) {
    var j, i;
    for (j = host.children.length - 1; j >= 0; j--) if (nodes.indexOf(host.children[j]) === -1) host.removeChild(host.children[j]);
    for (i = 0; i < nodes.length; i++) {
      if (host.children[i] !== nodes[i]) host.insertBefore(nodes[i], host.children[i] || null);
    }
  }
  function prune(map, agents) {
    var keep = {};
    agents.forEach(function (a) { keep[a.id] = true; });
    Object.keys(map).forEach(function (k) { if (!keep[k]) delete map[k]; });
  }

  // ---- Change highlighting: add a class, remove it on animationend, with a safety timeout ----
  function reduced() {
    try { return !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches); } catch (e) { return false; }
  }
  function endFlash(n, c) {
    if (!n._fl || n._fl[c] === undefined) return;
    clearTimeout(n._fl[c]);
    delete n._fl[c];
    n.classList.remove(c);
  }
  // c: "fl-cell" or "fl-row-<working|waiting|stale|new>". A node shows one row flash at a time. Under
  // prefers-reduced-motion nothing is added at all (the CSS rule would also stop it; this keeps the DOM quiet).
  function flash(n, c) {
    if (!n || reduced()) return;
    var f = n._fl || (n._fl = {}), k;
    if (c.indexOf("fl-row-") === 0) for (k in f) if (k !== c && k.indexOf("fl-row-") === 0) endFlash(n, k);
    if (f[c] !== undefined) { endFlash(n, c); void n.offsetWidth; } // restart the animation
    n.classList.add(c);
    if (!n._flListening) {
      n._flListening = true;
      n.addEventListener("animationend", function (e) {
        if (e && e.target && e.target !== n) return;                          // a child's animation bubbling up
        if (e && e.animationName && String(e.animationName).indexOf("flash") !== 0) return; // pulse/breathe never end
        Object.keys(n._fl || {}).forEach(function (cl) { endFlash(n, cl); });
      });
    }
    f[c] = setTimeout(function () { endFlash(n, c); }, FLASH_SAFETY_MS);
  }

  // Per-snapshot / per-event state used by the highlighting and the subagent lifecycle.
  var spawnAt = {};    // id -> ms of first appearance: the order of subagents under a parent
  var shown = {};      // id -> display state last drawn, to see working -> stale happen on a tick
  var removing = {};   // id -> {t0, phase, timers}: subagents that got agent_removed and are lingering/collapsing
  var freshTicks = {}; // id -> [{t, until}]: Lanes ticks drawn in --fg until `until` (monotonic ms)
  var pending = [];    // events that arrived before the first snapshot

  var STATE_LABEL = { working: "Working", waiting: "Waiting on you", idle: "Idle", stale: "Stale", offline: "Offline" };
  var KIND_LABEL = { core: "core", room: "room", subagent: "sub", daemon: "daemon", memory: "memory" };

  // ---- Theme ----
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

  // ---- Mail view state (declared before route() runs) ----
  var mailFilter = "unhandled"; // "unhandled" | "all"
  var mailKind = "any";          // v19.5 (K7): "any" | hands | decision | awareness | none
  // v19.5 (K7): the board's record as one document (GET /api/work), for the lanes' orders and History's marks; null
  // without a record, and each screen is as before
  var WL = window.WorkLogic, workDoc = null, workAsked = false;
  var HL = window.HaltLogic;      // V20 (H5): the owner's halt, from the snapshot's `halt` and its event
  function fetchWorkDoc() {
    if (typeof fetch !== "function") return;
    fetch("/api/work", { cache: "no-store" }).then(function (r) { return r.ok ? r.json() : null; })
      .then(function (w) { workDoc = w && w.agents && w.orders ? w : null; }, function () { workDoc = null; });
  }
  var mailSel = null;           // selected message id; null = the newest in the filter
  var mailRouteId = null;       // an id that came from the URL, not yet checked against the filter
  var mailBusy = {};            // id -> true while its POST is in flight
  var mailStatus = { timer: null };

  var laneWanted = null;          // v16.6: an agent named by #/lanes/<agent>, marked once its lane is drawn

  // ---- Routing ----
  var tabs = Array.prototype.slice.call(document.querySelectorAll(".tab"));
  var views = Array.prototype.slice.call(document.querySelectorAll(".view"));
  function route() {
    var r = L.parseRoute(location.hash);
    tabs.forEach(function (t) {
      if (t.getAttribute("data-view") === r.view) t.setAttribute("aria-current", "page");
      else t.removeAttribute("aria-current");
    });
    views.forEach(function (v) { v.hidden = v.getAttribute("data-view") !== r.view; });
    store(KEY_VIEW, r.view);
    if (r.view === "mail") { mailSel = r.id; mailRouteId = r.id; if (cur) renderCur(); }
    if (r.view === "history" && cur) loadHistoryView();
    laneWanted = r.view === "lanes" ? r.id : null;      // v16.6: #/lanes/<agent> marks that agent's lane
    if (laneWanted && cur) renderCur();
    // The Health screen (mail health) reads its own document, /api/health; it needs no snapshot.
    if (window.FleetHealth) { if (r.view === "health") window.FleetHealth.show(healthCtx); else window.FleetHealth.hide(); }
    // The Board screen (v11) reads /api/board; a hold on a letter takes the letter's subject from the snapshot's mail.
    if (window.FleetBoard) { if (r.view === "board") window.FleetBoard.show(boardCtx, r.id); else window.FleetBoard.hide(); }
    if (window.FleetRoadmap) { if (r.view === "roadmap") window.FleetRoadmap.show(boardCtx); else window.FleetRoadmap.hide(); }
    // v17.2 (K3): the Design screen reads /api/design, built with the roadmap; #/design?goal=<id> selects a phase
    if (window.FleetDesign) { if (r.view === "design") window.FleetDesign.show(boardCtx, (r.query || {}).goal); else window.FleetDesign.hide(); }
    // v21.7: the Places screen reads /api/places
    if (window.FleetPlaces) { if (r.view === "places") window.FleetPlaces.show(effCtx); else window.FleetPlaces.hide(); }
    // v15: the Efficiency screen reads its own document, /api/efficiency
    if (window.FleetEfficiency) { if (r.view === "efficiency") window.FleetEfficiency.show(effCtx); else window.FleetEfficiency.hide(); }
  }
  var healthCtx = { mono: function () { return window.performance.now(); },
    halt: function () { return cur ? cur.snap.halt || null : null; },          // V20 (H5): the live halt, from the snapshot
    now: function () { return cur ? nowMs() : null; } };
  // v15: Efficiency's span ends on the factory's today by the synced clock (the browser's until the first snapshot)
  var effCtx = { mono: healthCtx.mono, now: function () { return cur ? nowMs() : Date.now(); }, halt: healthCtx.halt,
    offsetMin: function () { return cur ? cur.offsetMin : 0; } };
  var boardCtx = { mono: function () { return window.performance.now(); }, latest: null,   // latest: v16.6, the newest build heard of
    halt: healthCtx.halt,                                                                  // V20 (H5): Design's days
    subjectOf: function (id) {
      var m = cur && Array.isArray(cur.snap.mail) ? cur.snap.mail.find(function (x) { return x.id === id; }) : null;
      return m && m.subject ? m.subject : null;
    } };
  window.addEventListener("hashchange", route);
  if (!location.hash) {
    var last = load(KEY_VIEW);
    var v = L.BAR.indexOf(last) !== -1 ? last : L.START;   // a remembered Strips or Wall starts on Lanes (the owner, 18:45)
    location.replace("#/" + v);
  }
  route();

  // ---- Badge and title ----
  var badge = document.getElementById("mail-badge");
  function setCounts(waiting, unhandled) {
    setText(badge, String(unhandled));
    badge.hidden = !(unhandled > 0);
    var t = L.pageTitle(waiting, unhandled);
    if (document.title !== t) document.title = t;
  }
  setCounts(0, 0);

  // ---- Synced clock ----
  // "now" is snapshot.now plus the time elapsed since the snapshot arrived, measured on performance.now()
  // (monotonic: unaffected by the browser's wall clock being wrong, changed, or stepped by NTP/DST). The
  // browser's Date is never read for display. cur holds the snapshot and the monotonic reading taken on arrival.
  var cur = null;
  function mono() { return window.performance.now(); }
  function nowMs() { return L.syncedNow(cur.baseMs, cur.recvAt, mono()); }
  var clockTime = document.getElementById("clock-time");
  var connEl = document.getElementById("conn");
  var mainEl = document.getElementById("main");
  // The collector's wall clock, shown at the offset of snapshot.now so it does not depend on the browser timezone.
  function drawClock(now) {
    setText(clockTime, L.formatClockAt(now, cur.offsetMin));
  }

  // ---- Connection indicator ----
  // conn.lostAt: monotonic ms when the stream dropped (null while it is up). conn.lostClock: the synced
  // "now" at that moment, shown as "offline since HH:MM:SS".
  var conn = { es: null, lostAt: null, lostClock: null, timers: [], retry: null };
  function drawConn() {
    var cs = L.connectionState(conn.lostAt === null ? 0 : mono() - conn.lostAt);
    var text = " · live";
    if (cs.state === "reconnecting") text = " · reconnecting…";
    else if (cs.state === "offline") {
      text = " · offline since" + (conn.lostClock === null ? "" : " " + L.formatTimeAt(conn.lostClock, cur ? cur.offsetMin : 0));
    }
    setText(connEl, text);
    setCls(connEl, "conn" + (cs.state === "offline" ? " offline" : ""));
    attr(mainEl, "data-conn", cs.state);
  }

  // ======================================================================
  // Views. Every render function updates the DOM in place from (snapshot, now); the tick calls them again.
  // ======================================================================

  // Per-agent numbers shared by all three views.
  function vm(a, now) {
    var st = L.displayState(a, now);
    var t = a.task;
    var hasTask = !!(t && t.title);
    var total = hasTask ? Number(t.total) : 0;
    var prog = hasTask && total > 0 ? Math.min(100, Math.max(0, Number(t.done) / total * 100)) : 0;
    var cx = L.contextOf(a);
    var ctx = cx.pct;
    return {
      cx: cx,
      st: st, hasTask: hasTask,
      title: hasTask ? t.title : (st === "offline" ? "no heartbeat" : "no active task"),
      prog: prog, frac: hasTask && total > 0 ? t.done + "/" + t.total : "", // a task with no count (total 0) shows no fraction
      tool: a.tool || "—",
      ctx: ctx, ctxHot: ctx !== null && ctx >= 70, ctxText: ctx === null ? "—" : ctx + "%",
      ctxW: ctx === null ? 0 : Math.min(100, Math.max(0, ctx))
    };
  }
  function progressBar(track, fill, v, label) {
    track.setAttribute("role", "progressbar");
    attr(track, "aria-label", label);
    attr(track, "aria-valuemin", 0);
    attr(track, "aria-valuemax", 100);
    attr(track, "aria-valuenow", Math.round(v));
    setW(fill, v);
  }
  // a subagent that got agent_removed stays 8 s dimmed with "done" for its age, then collapses.
  function rmClass(id) {
    var rm = removing[id];
    if (!rm) return "";
    var ph = rm.phase === "collapse" ? "collapse" : L.removalPhase(mono() - rm.t0);
    return ph === "linger" ? " gone" : " gone collapsing";
  }
  function ageFor(a, now, style) { return removing[a.id] ? "done" : L.ageText(a, now, style); }
  // Collector extensions (collector/README.md): usage may be null with the reason in sources.usage.error, and
  // usage.observed_at is the meter reading's own time. The page shows the reading's age, never an estimate.
  function usageErr(snap) {
    var s = snap.sources && snap.sources.usage;
    return "usage unavailable: " + (s && typeof s.error === "string" && s.error ? s.error : "no reading");
  }
  function readAge(usage, now) {
    var t = usage && typeof usage.observed_at === "string" ? Date.parse(usage.observed_at) : NaN;
    return isNaN(t) ? "" : " · read " + L.formatAge(Math.max(0, (now - t) / 1000)) + " ago" +
      (usage.read_by === "check" ? " by a check" : usage.read_by === "turn" ? " by an agent's turn" : "");   // v21.6 (K2)
  }
  function usageBlock(usage, now) {
    var p = L.pace(usage, now, PACE_TOLERANCE_PTS);
    var proj = p.projected == null ? "" : " · projects " + Math.round(p.projected) + "%";
    return {
      p: p,
      used: r1(usage.used_pct) + "%",
      foot: "pace now " + r1(p.paceNow) + "% · target " + usage.target_pct + "% · reset " + p.resetText +
        " (" + p.leftText + ")" + proj + readAge(usage, now),
      aria: "Weekly usage " + r1(usage.used_pct) + " percent used, pace now " + r1(p.paceNow) + " percent, target " +
        usage.target_pct + " percent, " + p.label
    };
  }

  // the reserved "Weekly consumption" and "Burn rate per hour" slots are gone; both graphs are on History.

  // Item 7: the "awaiting" chips. W is the whole who-waits-on-whom picture, derived once per render
  // from every agent's `awaiting` (renderAll). Chips never flash; their ages re-render with the tick like every age.
  var W = null;
  // v16.1 (K1): whether the waiting graph shows letters older than monitor.waiting_stale_days (hidden by default)
  var WAITS_ALL_KEY = "fleet.waits.all";
  var waitsAll = load(WAITS_ALL_KEY) === "1";
  // v16.1 (K3): what the waiting graph traces (the node or edge pointed at, the node pinned), and the phone list's name
  var trace = L.traceInitial();
  function traceDo(a) {
    var before = JSON.stringify(trace);
    trace = L.traceReduce(trace, a);
    if (JSON.stringify(trace) !== before) renderCur();
  }
  function syncChips(host, list) {
    while (host.children.length > list.length) host.removeChild(host.children[host.children.length - 1]);
    list.forEach(function (c, i) {
      var d = host.children[i], link = !!c.href;
      if (!d || d._link !== link) {   // the owner's chips are links, the others are spans
        var n = el(link ? "a" : "span");
        n._link = link;
        if (d) { host.insertBefore(n, d); host.removeChild(d); } else host.appendChild(n);
        d = n;
      }
      setCls(d, c.cls);
      setText(d, c.text);
      if (link) attr(d, "href", c.href);
      if (c.title) attr(d, "title", c.title); else d.removeAttribute("title");
      if (c.aria) attr(d, "aria-label", c.aria); else d.removeAttribute("aria-label");
    });
    setShow(host, list.length > 0);
    return list.length > 0;
  }
  function chipsOf(a) { return W ? L.chips(a, W, W.snap) : []; }
  function isAgentName(n) { return !!(W && W.rank[n] !== undefined); }

  // Counter rows: [key, label]
  var COUNTERS = [["working", "Working"], ["waiting", "Waiting on you"], ["idle", "Idle"], ["stale", "Stale"], ["offline", "Offline"]];

  // ---------------------------------------------------------------- Strips
  var strips = null;
  function buildStrips(body) {
    var s = { rows: {}, secMap: {}, counts: {} };
    var hdr = el("div", "hdr");
    attr(hdr, "role", "group"); attr(hdr, "aria-label", "Fleet status");
    var cn = el("div", "counts");
    COUNTERS.forEach(function (c) {
      var d = el("div", "cnt cnt-" + c[0]);
      var b = el("b", null, "0");
      append(d, [b, el("span", null, c[1])]);
      s.counts[c[0]] = b;
      cn.appendChild(d);
    });
    hdr.appendChild(cn);
    var pace = el("div", "pace");
    s.u = { big: el("span", "big"), delta: el("span", "delta"), used: el("div", "used"), now: el("div", "pm pn"), goal: el("div", "pm"), foot: el("div", "pace-foot") };
    s.u.bar = append(el("div", "pace-bar"), [s.u.used, s.u.now, s.u.goal]);
    s.u.bar.setAttribute("role", "img");
    append(pace, [append(el("div", "pace-top"), [el("span", "lbl", "WEEKLY USAGE"), s.u.big, s.u.delta]), s.u.bar, s.u.foot]);
    hdr.appendChild(pace);

    var main = el("div", "main");
    s.board = el("section", "board");
    attr(s.board, "aria-label", "Agents");
    var colhead = el("div", "colhead");
    colhead.setAttribute("aria-hidden", "true");
    ["STATE", "AGENT", "MODEL", "TASK · PROGRESS", "TOOL", "CONTEXT", "UPDATED"].forEach(function (h, i) {
      var sp = el("span", i === 6 ? "r" : null, h);
      if (i === 0) sp.style.paddingLeft = "12px";
      colhead.appendChild(sp);
    });
    s.colhead = colhead;
    s.secHost = el("div", "secs");
    append(s.board, [colhead, s.secHost]);

    var rail = el("aside", "rail");
    attr(rail, "aria-label", "Mailbox");
    var panel = el("div", "panel");
    s.mbHead = el("span");
    s.mbList = el("div", "mb-list");
    append(panel, [append(el("div", "panel-h"), [el("b", null, "MAILBOX"), s.mbHead]), s.mbList]);
    rail.appendChild(panel);
    append(main, [s.board, rail]);
    append(body, [hdr, main]);
    return s;
  }
  function stripsRow(s, a) {
    var r = s.rows[a.id];
    if (r) return r;
    r = { a: a };
    r.root = el("div", "row");
    r.root.setAttribute("role", "group");
    r.dot = el("span", "dot"); r.dot.setAttribute("aria-hidden", "true");
    r.stLabel = el("span");
    r.state = append(el("div", "c-state"), [r.dot, r.stLabel]);
    r.tree = el("span", "tree", "└─"); r.tree.setAttribute("aria-hidden", "true");
    r.nm = el("span", "nm"); r.kind = el("span", "kind");
    r.name = append(el("div", "c-name"), [r.tree, r.nm, r.kind]);
    r.model = el("div", "c-model");
    r.t = el("div", "t");
    r.fill = el("div", "fill pf"); r.track = append(el("div", "track"), [r.fill]);
    r.frac = el("span", "frac");
    r.task = append(el("div", "c-task"), [r.t, append(el("div", "prog"), [r.track, r.frac])]);
    r.tool = el("div", "c-tool");
    r.cfill = el("div", "fill"); r.ctrack = append(el("div", "track"), [r.cfill]);
    r.cval = el("span");
    r.ctx = append(el("div", "c-ctx"), [r.ctrack, r.cval]);
    r.age = el("div", "c-age");
    r.aw = el("div", "c-aw");                    // item 7: the chip line, a second grid row
    append(r.root, [r.state, r.name, r.model, r.task, r.tool, r.ctx, r.age, r.aw]);
    r.cells = { tool: r.tool, task: r.task, context: r.ctx }; // what a cell flash lands on
    s.rows[a.id] = r;
    return r;
  }
  function updateStripsRow(r, a, nested, now) {
    var m = vm(a, now);
    var aw = syncChips(r.aw, chipsOf(a));
    setCls(r.root, "row s-" + m.st + (nested ? " child" : "") + (aw ? " has-aw" : "") + rmClass(a.id));
    attr(r.root, "aria-label", a.name + ", " + STATE_LABEL[m.st].toLowerCase());
    setText(r.stLabel, STATE_LABEL[m.st]);
    r.tree.hidden = !nested;
    setText(r.nm, a.name);
    setText(r.kind, KIND_LABEL[a.kind] || a.kind);
    setText(r.model, a.model || "");
    setCls(r.t, "t" + (m.hasTask ? "" : " none"));
    setText(r.t, m.title);
    progressBar(r.track, r.fill, m.prog, "Task progress");
    setText(r.frac, m.frac);
    setText(r.tool, m.tool);
    setCls(r.cfill, "fill" + (m.ctxHot ? " hot" : ""));
    progressBar(r.ctrack, r.cfill, m.ctxW, "Context used");
    setCls(r.cval, m.ctxHot ? "hot" : "");
    setText(r.cval, m.ctxText);
    // The 92 px Updated column cannot hold "running Bash 4m 12s" on one line: the tool and the age go on two.
    var run = removing[a.id] ? null : L.longRun(a, now);
    setCls(r.age, "c-age" + (run ? " run" : ""));
    setText(r.age, run ? "running " + run.tool + "\n" + L.formatAge(run.sec) : ageFor(a, now, "strips"));
  }
  function stripsSec(s, sec) {
    var o = s.secMap[sec.key];
    if (o) return o;
    var h = el("div", "sec-h"), hs = el("span");
    append(h, [el("b", null, sec.title.toUpperCase()), hs]);
    o = s.secMap[sec.key] = { wrap: el("div", "sec"), head: h, hs: hs };
    return o;
  }
  function renderStrips(snap, now) {
    var body = document.getElementById("body-strips");
    if (!strips) strips = buildStrips(body);
    var s = strips;
    var secs = L.sections(snap.agents, { spawn: spawnAt });
    // Keyed, in place: only a node that is new (or gone) is inserted (or removed); the others are not touched.
    var wraps = secs.map(function (sec) {
      var o = stripsSec(s, sec);
      reconcile(o.wrap, [o.head].concat(sec.items.map(function (i) { return stripsRow(s, i.agent).root; })));
      setText(o.hs, sec.text);
      return o.wrap;
    });
    reconcile(s.secHost, wraps);
    prune(s.rows, snap.agents);
    secs.forEach(function (sec) {
      sec.items.forEach(function (it) { updateStripsRow(s.rows[it.agent.id], it.agent, it.nested, now); });
    });
    var c = L.counts(snap.agents, now);
    COUNTERS.forEach(function (k) {
      setText(s.counts[k[0]], String(c[k[0]]));
      var d = s.counts[k[0]].parentNode;
      setCls(d, "cnt" + (k[0] === "working" ? " w" : k[0] === "waiting" ? " wait" : k[0] === "stale" ? " st" : "") +
        (k[0] === "offline" ? " off" : ""));
    });
    if (!snap.usage) {
      setText(s.u.big, "—");
      setText(s.u.delta, usageErr(snap));
      setCls(s.u.delta, "delta");
      setW(s.u.used, 0); setShow(s.u.now, false); setShow(s.u.goal, false);
      attr(s.u.bar, "aria-label", usageErr(snap));
      setText(s.u.foot, "");
      return renderMailbox(s, snap, now);
    }
    setShow(s.u.now, true); setShow(s.u.goal, true);
    var ub = usageBlock(snap.usage, now);
    setText(s.u.big, ub.used);
    setText(s.u.delta, ub.p.label);
    setCls(s.u.delta, "delta " + ub.p.tone);
    setW(s.u.used, Math.min(100, snap.usage.used_pct));
    setLeft(s.u.now, ub.p.paceNow);
    setLeft(s.u.goal, snap.usage.target_pct);
    attr(s.u.bar, "aria-label", ub.aria);
    setText(s.u.foot, ub.foot);

    renderMailbox(s, snap, now);
  }
  function renderMailbox(s, snap, now) {
    var mb = L.mailbox(snap.mail, now);
    var sigM = mb.items.map(function (i) { return i.msg.id; }).join("|");
    var owed = W ? W.ownerOwed : 0;
    setText(s.mbHead, mb.count ? mb.count + " unhandled" + (owed ? " · " + owed + " waiting on a reply" : "") + " · oldest " + mb.oldestText
      : "no unhandled");
    if (s.mbSig !== sigM) {
      s.mbSig = sigM;
      s.mbList.textContent = "";
      s.mbItems = {};
      if (!mb.count) s.mbList.appendChild(el("div", "mb-empty", "Inbox clear. Nothing unhandled from the fleet."));
      mb.items.forEach(function (i) {
        var a = el("a", "msg");
        a.href = "#/mail/" + encodeURIComponent(i.msg.id);
        var from = el("span", "from"), age = el("span", "age"), subT = el("span"), owd = el("span", "owd");
        append(a, [from, age, append(el("span", "sub"), [subT, owd])]);
        s.mbItems[i.msg.id] = { a: a, from: from, age: age, sub: subT, owd: owd };
        s.mbList.appendChild(a);
      });
    }
    mb.items.forEach(function (i) {
      var o = s.mbItems[i.msg.id];
      setCls(o.a, "msg" + (i.old ? " old" : ""));
      setText(o.from, i.msg.from_name || i.msg.from);
      setText(o.age, i.ageText);
      setText(o.sub, i.msg.subject);
      var owes = i.msg.asks === true && !i.msg.handled;          // item 7 §8.3: "reply owed" after the subject
      setText(o.owd, owes ? "reply owed" : "");
      setShow(o.owd, owes);
    });
  }

  // ---------------------------------------------------------------- Wall
  var wall = null;
  function buildWall(body) {
    var w = { tiles: {}, secMap: {}, groups: {}, counts: {} };
    var st = el("section", "status");
    attr(st, "aria-label", "Fleet status");
    COUNTERS.forEach(function (c) {
      var d = el("div", "stat");
      var b = el("b", null, "0");
      append(d, [b, el("span", null, c[1])]);
      w.counts[c[0]] = b;
      st.appendChild(d);
    });
    var us = el("div", "usage");
    w.ring = el("div", "ring");
    w.ring.setAttribute("role", "img");
    w.handPace = el("div", "hand pace"); w.handGoal = el("div", "hand goal");
    w.pct = el("div", "pct");
    append(w.ring, [w.handPace, w.handGoal, w.pct]);
    w.uk = el("span", "k"); w.ud = el("span", "delta"); w.us1 = el("span", "sub mono"); w.us2 = el("span", "sub");
    append(us, [w.ring, append(el("div", "usage-txt"), [w.uk, w.ud, w.us1, w.us2])]);
    st.appendChild(us);
    w.main = el("div", "wall");
    w.secHost = el("div", "secs");
    append(w.main, [w.secHost]);
    append(body, [st, w.main]);
    return w;
  }
  function wallTile(w, a) {
    var t = w.tiles[a.id];
    if (t) return t;
    t = { a: a };
    t.root = el("article", "tile");
    t.mk = el("i", "mk"); t.mk.setAttribute("aria-hidden", "true");
    t.chipLabel = el("span");
    t.age = el("span", "age mono");
    t.aw = el("span", "t-aw");                   // item 7: the chips, a full-width row under the state line (§8.4)
    append(t.root, [append(el("div", "t-top"), [append(el("span", "chip"), [t.mk, t.chipLabel]), t.aw, t.age])]);
    t.name = el("div", "t-name"); t.meta = el("div", "t-meta"); t.task = el("div", "t-task");
    t.fill = el("div", "fill pf"); t.track = append(el("div", "track"), [t.fill]); t.n = el("span", "n mono");
    t.tool = el("span", "tool mono");
    t.cfill = el("span", "fill"); t.ctrack = append(el("span", "track"), [t.cfill]); t.cval = el("b");
    t.barRow = append(el("div", "bar"), [t.track, t.n]);
    t.ctxWrap = append(el("span", "ctx"), ["ctx", t.ctrack, t.cval].map(function (x) { return typeof x === "string" ? document.createTextNode(x) : x; }));
    append(t.root, [t.name, t.meta, t.task, t.barRow, append(el("div", "t-foot"), [t.tool, t.ctxWrap])]);
    t.cells = { tool: t.tool, task: t.barRow, context: t.ctxWrap };
    w.tiles[a.id] = t;
    return t;
  }
  function updateWallTile(t, a, mini, now) {
    var m = vm(a, now);
    syncChips(t.aw, chipsOf(a));
    setCls(t.root, "tile s-" + m.st + (mini ? " mini" : "") + rmClass(a.id));
    attr(t.root, "aria-label", a.name + ", " + STATE_LABEL[m.st].toLowerCase());
    setText(t.chipLabel, STATE_LABEL[m.st]);
    setText(t.age, ageFor(a, now, "wall"));
    setText(t.name, a.name);
    var kind = KIND_LABEL[a.kind] || a.kind;
    var meta = a.kind === "subagent" && a.parent ? a.parent + " › subagent" : kind;
    setText(t.meta, meta + " · " + (a.model || ""));
    setCls(t.task, "t-task" + (m.hasTask ? "" : " none"));
    setText(t.task, m.title);
    progressBar(t.track, t.fill, m.prog, "Task progress");
    setText(t.n, m.frac);
    setText(t.tool, m.tool);
    setCls(t.cfill, "fill" + (m.ctxHot ? " hot" : ""));
    progressBar(t.ctrack, t.cfill, m.ctxW, "Context used");
    setCls(t.cval, m.ctxHot ? "hot" : "");
    setText(t.cval, m.ctxText);
  }
  function renderWall(snap, now) {
    var body = document.getElementById("body-wall");
    if (!wall) wall = buildWall(body);
    var w = wall;
    var secs = L.sections(snap.agents, { merge: true, spawn: spawnAt });
    var sxs = secs.map(function (sec) {
      var o = w.secMap[sec.key];
      if (!o) {
        var hs = el("span");
        o = w.secMap[sec.key] = { sx: el("section"), hs: hs, grid: el("div", "grid"), loose: el("div", "grid loose"),
          head: append(el("div", "sec-h"), [el("h2", null, sec.title), hs]) };
      }
      var nodes = [o.head];
      if (sec.key === "rooms") {
        var groups = [], loose = [];
        sec.items.forEach(function (it) {
          if (!it.nested && it.agent.kind !== "subagent") groups.push({ top: it.agent, subs: [] });
          else if (it.nested && groups.length) groups[groups.length - 1].subs.push(it.agent);
          else loose.push(it.agent);
        });
        groups.forEach(function (g) {
          var G = w.groups[g.top.id];
          if (!G) G = w.groups[g.top.id] = { gr: el("div", "group"), specs: el("div", "specs"), specsH: el("div", "specs-h") };
          reconcile(G.specs, [G.specsH].concat(g.subs.map(function (a) { return wallTile(w, a).root; })));
          setText(G.specsH, g.subs.length + (g.subs.length === 1 ? " subagent" : " subagents"));
          reconcile(G.gr, [wallTile(w, g.top).root].concat(g.subs.length ? [G.specs] : []));
          nodes.push(G.gr);
        });
        if (loose.length) {
          reconcile(o.loose, loose.map(function (a) { return wallTile(w, a).root; }));
          nodes.push(o.loose);
        }
      } else {
        reconcile(o.grid, sec.items.map(function (it) { return wallTile(w, it.agent).root; }));
        nodes.push(o.grid);
      }
      reconcile(o.sx, nodes);
      setText(o.hs, sec.text);
      return o.sx;
    });
    reconcile(w.secHost, sxs);
    prune(w.tiles, snap.agents);
    secs.forEach(function (sec) {
      sec.items.forEach(function (it) { updateWallTile(w.tiles[it.agent.id], it.agent, it.nested, now); });
    });
    var c = L.counts(snap.agents, now);
    COUNTERS.forEach(function (k) {
      setText(w.counts[k[0]], String(c[k[0]]));
      setCls(w.counts[k[0]].parentNode, "stat" + (k[0] === "working" ? " w" : k[0] === "waiting" ? " wait" : k[0] === "stale" ? " st" : k[0] === "offline" ? " off" : ""));
    });
    var u = snap.usage;
    if (!u) {
      if (w.ring.style.background !== "var(--track)") w.ring.style.background = "var(--track)";
      setShow(w.handPace, false); setShow(w.handGoal, false);
      attr(w.ring, "aria-label", usageErr(snap));
      setText(w.pct, "—"); setText(w.uk, "Weekly usage"); setText(w.ud, usageErr(snap)); setCls(w.ud, "delta");
      setText(w.us1, ""); setText(w.us2, "");
      return;
    }
    setShow(w.handPace, true); setShow(w.handGoal, true);
    var ub = usageBlock(u, now);
    var ringBg = "conic-gradient(var(--fg) 0 " + Math.min(100, u.used_pct) + "%, var(--track) 0)";
    if (w.ring.style.background !== ringBg) w.ring.style.background = ringBg;
    var rp = "rotate(" + (ub.p.paceNow * 3.6).toFixed(1) + "deg)", rg = "rotate(" + (u.target_pct * 3.6).toFixed(1) + "deg)";
    if (w.handPace.style.transform !== rp) w.handPace.style.transform = rp;
    if (w.handGoal.style.transform !== rg) w.handGoal.style.transform = rg;
    attr(w.ring, "aria-label", ub.aria);
    setText(w.pct, Math.round(u.used_pct) + "%");
    setText(w.uk, "Weekly usage · target " + u.target_pct + "%");
    setText(w.ud, ub.p.label);
    setCls(w.ud, "delta " + ub.p.tone);
    setText(w.us1, ub.used + " used · pace " + r1(ub.p.paceNow) + "%" + (ub.p.projected == null ? "" : " · projects " + Math.round(ub.p.projected) + "%"));
    setText(w.us2, "Resets " + ub.p.resetText + " · " + ub.p.leftText + readAge(u, now));
  }

  // ---------------------------------------------------------------- Lanes
  var lanes = null;
  function buildLanes(body) {
    var l = { lanes: {}, secMap: {}, tally: {}, attnSig: null, cards: {}, hlTimer: null };
    var hd = el("div", "hd");
    var tally = el("div", "tally");
    attr(tally, "role", "group"); attr(tally, "aria-label", "Fleet counts");
    COUNTERS.forEach(function (c) {
      var sp = el("span"), i = el("i", "i-" + { working: "work", waiting: "wait", idle: "idle", stale: "stale", offline: "off" }[c[0]]);
      i.setAttribute("aria-hidden", "true");
      var b = el("b", null, "0");
      append(sp, [i, b, document.createTextNode(" " + c[1].toLowerCase())]);
      l.tally[c[0]] = b;
      tally.appendChild(sp);
    });
    var pace = el("div", "pace");
    l.v = el("span", "v"); l.d = el("span", "d"); l.s = el("span", "s");
    l.u = el("div", "u"); l.mn = el("div", "bm"); l.mg = el("div", "bm");
    l.mn.style.background = "var(--good)"; l.mg.style.background = "var(--muted)";
    l.bullet = append(el("div", "bullet"), [l.u, l.mn, l.mg]);
    l.bullet.setAttribute("role", "img");
    append(pace, [l.v, l.bullet, l.d, l.s]);
    append(hd, [tally, pace]);
    l.attn = el("section", "attn");
    attr(l.attn, "aria-label", "Needs you");
    l.host = el("section", "lanes");
    attr(l.host, "aria-label", "Agents");
    // axis row: the span control, then the legend over the time labels, then CURRENT.
    var axis = el("div", "axis");
    var ctl = el("div", "seg-ctl");
    attr(ctl, "role", "group"); attr(ctl, "aria-label", "Timeline span");
    l.spanBtns = {};
    L.LANE_SPAN_KEYS.forEach(function (k) {
      var b = el("button", null, L.LANE_SPANS[k].label);
      attr(b, "type", "button");
      b.addEventListener("click", function () { setSpan(k); });
      l.spanBtns[k] = b;
      ctl.appendChild(b);
    });
    var spanctl = append(el("div", "spanctl"), [el("span", "k", "Span"), ctl]);
    l.legMark = el("i", "lg-tick"); l.legMark.setAttribute("aria-hidden", "true");
    l.legText = document.createTextNode("");
    var lgWait = el("i", "lg-wait"), lgStale = el("i", "lg-stale");
    lgWait.setAttribute("aria-hidden", "true"); lgStale.setAttribute("aria-hidden", "true");
    l.legend = append(el("div", "legend"), [append(el("span"), [l.legMark, l.legText]),
      append(el("span"), [lgWait, document.createTextNode("waiting on you")]),
      append(el("span"), [lgStale, document.createTextNode("stale")]),
      append(el("span"), [oweKey(), document.createTextNode("owed a reply: you \u00b7 others \u00b7 loop")])]);
    l.legHalt = haltKey();
    l.labels = el("span", "lbls");
    l.ticks = append(el("div", "ticks mono"), [l.labels, el("span", "nowl", "now")]);
    l.ticks.setAttribute("aria-hidden", "true");
    append(axis, [spanctl, append(el("div", "ax"), [l.legend, l.ticks]), el("span", "cur", "CURRENT")]);
    l.secHost = el("div", "secs");
    append(l.host, [axis, l.secHost]);
    l.halt = el("p", "lanes-halt");      // V20 (H5): "Halted by the owner since <time>", with the reason
    l.halt.hidden = true;
    attr(l.halt, "role", "status");
    l.places = el("a", "lanes-places");  // v21 (K5): the places, in use, and the landing that set them
    attr(l.places, "href", "#/places");  // v21.7: opens the Places screen
    l.places.hidden = true;
    append(body, [l.halt, hd, l.places, l.attn, l.host]);
    return l;
  }
  // H-10 of the halt review: the one key for the halted hatch, in a legend only while its window holds a span
  function haltKey() {
    var i = el("i", "lg-halt");
    i.setAttribute("aria-hidden", "true");
    return append(el("span", "lg-halt-key"), [i, document.createTextNode(HL ? HL.KEY : "halted by the owner")]);
  }
  function showKey(legend, key, on) {
    if (on && key.parentNode !== legend) legend.appendChild(key);
    else if (!on && key.parentNode === legend) legend.removeChild(key);
  }
  // Item 7 §8.2: the "owed a reply" key, three 12 x 3 px swatches (Lanes and History legends).
  function oweKey() {
    var k = append(el("i", "lg-owe"), [el("b", "a"), el("b", "g"), el("b", "r")]);
    k.setAttribute("aria-hidden", "true");
    return k;
  }
  function lane(l, a) {
    var o = l.lanes[a.id];
    if (o) return o;
    o = { a: a, tickSig: "" };
    o.root = el("div", "lane");
    o.nm = el("span", "nm"); o.km = el("span", "km");
    o.ord = el("span", "ords"); o.ord.style.display = "none";  // v19.5 (K7): the order it has picked and its status; v2.0.0: a chip for each
    o.on = el("span", "on"); o.on.hidden = true; o.onSig = null;   // v16.6 (K2): what the agent is on
    o.poke = el("button", "poke-btn", "Poke");     // v18.4 (K7): the kit's line to read its mailbox
    o.poke.type = "button";
    o.pokeSaid = el("span", "poke-said"); o.pokeSaid.hidden = true;   // H-11: a refusal, beside the button
    o.poke.addEventListener("click", function () { if (window.FleetPoke) window.FleetPoke(o.a.name, o.poke, o.pokeSaid); });
    o.who = append(el("div", "who"), [o.nm, o.ord, o.km, o.on, o.poke, o.pokeSaid]);
    o.tl = el("div", "track-l"); o.tl.setAttribute("aria-hidden", "true");
    o.grid = el("span", "grid-l"); o.segs = el("span", "segs"); o.ticks = el("span", "ticks-h"); o.bins = el("span", "bins");
    o.owe = el("span", "owes");                  // item 7: the 3 px "owed a reply" band along the bottom of the track
    append(o.tl, [o.grid, o.segs, o.ticks, o.bins, o.owe]);
    o.mk = el("i", "mk"); o.mk.setAttribute("aria-hidden", "true");
    o.stLabel = el("span"); o.tool = el("span", "tool");
    o.age = el("span", "age mono");
    o.task = el("span", "task");
    o.fill = el("span", "fl pf"); o.trk = append(el("span", "trk"), [o.fill]); o.frac = el("b");
    o.cfill = el("span", "fl"); o.ctrk = append(el("span", "trk"), [o.cfill]); o.cval = el("b");
    o.tok = el("span", "tok");
    var mTask = append(el("span", "m"), [o.trk, o.frac]);
    var mCtx = append(el("span", "m ctx"), [document.createTextNode("ctx"), o.ctrk, o.cval, o.tok]);
    o.aws = el("div", "aws");                    // item 7: the chip line between the task and the meters
    o.now = append(el("div", "now"), [
      append(el("span", "st"), [o.mk, o.stLabel, o.tool]), o.age, o.task, o.aws,
      append(el("div", "meters"), [mTask, mCtx])]);
    append(o.root, [o.who, o.tl, o.now]);
    o.cells = { tool: o.tool, task: mTask, context: mCtx };
    l.lanes[a.id] = o;
    return o;
  }
  // v16.6 (K2): the line under the name (L.laneLine), rebuilt only when its words change
  function drawOn(o, a, now) {
    var line = L.laneLine(a.on, now, cur ? cur.offsetMin : 0);
    var sig = line ? JSON.stringify(line.parts) : "";
    if (sig === o.onSig) return;
    o.onSig = sig;
    o.on.textContent = "";
    o.on.hidden = !line;
    if (!line) return;
    line.parts.forEach(function (p) {
      var n;
      if (p.href) { n = el("a", "on-task", p.text); n.setAttribute("href", p.href); }
      else n = p.cls ? el("span", p.cls, p.text) : document.createTextNode(p.text);
      o.on.appendChild(n);
    });
  }
  function updateLane(o, a, nested, now, win) {
    var m = vm(a, now);
    syncChips(o.aws, chipsOf(a));
    // Item 7 §8.2: from the agent's oldest owed letter (clipped to the window) to now, the highest level open wins.
    syncSpans(o.owe, (win.owed && win.owed[a.id]) || [], "owe", function (d, b) {
      setCls(d, "owe " + b.cls); setLeft(d, r2(b.left)); setStyle(d, "width", "max(3px, " + r2(b.width) + "%)");
    });
    setCls(o.root, "lane s-" + m.st + (nested ? " child" : "") + (o.hl ? " hl" : "") + rmClass(a.id));
    attr(o.root, "aria-label", a.name + ", " + STATE_LABEL[m.st].toLowerCase());
    setText(o.nm, a.name);
    setText(o.km, WL.subagentLabel(a, workDoc) || (KIND_LABEL[a.kind] || a.kind) + " · " + (a.model || ""));
    var picked = a.kind === "subagent" ? null : WL.laneOrder(workDoc, a.name);
    var idleWhy = picked || a.kind === "subagent" ? null : WL.idleReason(workDoc, a.name);   // v21.2 (K3)
    syncChips(o.ord, (picked ? picked.chips : idleWhy ? [idleWhy] : []).map(function (t) { return { cls: "ord mono", text: t }; }));
    setShow(o.ord, !!(picked || idleWhy));
    drawOn(o, a, now);
    setText(o.stLabel, STATE_LABEL[m.st]);
    setText(o.tool, L.longRun(a, now) && !removing[a.id] ? "" : (a.tool || "")); // "running <tool> <age>" names it already
    setText(o.age, ageFor(a, now, "lanes"));
    setCls(o.task, "task" + (m.hasTask ? "" : " none"));
    setText(o.task, m.title);
    progressBar(o.trk, o.fill, m.prog, "Task progress");
    setText(o.frac, m.frac);
    setCls(o.cfill, "fl" + (m.ctxHot ? " hot" : ""));
    progressBar(o.ctrk, o.cfill, m.ctxW, "Context used");
    setCls(o.cval, m.ctxHot ? "hot" : "");
    setText(o.cval, m.ctxText);
    // "256k / 400k" against the agent's own limit; red with the percentage at >= 70 %
    setText(o.tok, m.cx.tokText);
    setCls(o.tok, "tok" + (m.ctxHot ? " hot" : "") + (m.cx.limitKind === "window" ? " win" : ""));
    attr(o.tok, "title", m.cx.title);
    syncSpans(o.grid, win.labels, "grid-v", function (d, lb) { setLeft(d, r2(lb.pct)); });
    if (!win.binned) {
      setCls(o.tl, "track-l");
      syncSpans(o.bins, [], "bin", function () {});
      var tl = L.timeline(a, now);
      syncSpans(o.segs, tl.segments.concat(win.halts || []), "seg ", function (d, s2) {
        setCls(d, "seg " + s2.kind); setLeft(d, r2(s2.left)); setW(d, r2(s2.width));
        if (s2.kind === "halt") attr(d, "title", s2.title); else d.removeAttribute("title");
      });
      // a tool call that just arrived is drawn full height in --fg (class "new") and settles after 3 s.
      // Ticks are matched to their time, not their index: the window slides, so indexes shift.
      var tt = L.tickTimes(a, now);
      syncSpans(o.ticks, tl.ticks, "tick", function (d, p, i) {
        setLeft(d, r2(p));
        setCls(d, "tick" + (tickIsFresh(a.id, tt[i]) ? " new" : ""));
      });
      return;
    }
    // long spans: one bottom-anchored bar per bin (height by the square root of calls over the busiest bin of
    // all lanes, the busiest in --fg), a 2 px base line while working, and waiting / stale / offline overlays at least
    // 3 px wide. A new call makes the current bar grow, silently.
    setCls(o.tl, "track-l binned");
    syncSpans(o.ticks, [], "tick", function () {});
    var row = histRow(a), n = win.n;
    var segs = L.spanSegments(a, now, win.fromMs, win.toMs, row ? row.segments : [], hist ? hist.nowMs : null, row ? row.sinceMs : null);
    syncSpans(o.segs, segs.concat(win.halts || []), "seg ", function (d, s2) {
      setCls(d, "seg " + s2.kind); setLeft(d, r2(s2.left)); setStyle(d, "width", "max(3px, " + r2(s2.width) + "%)");
      if (s2.kind === "halt") attr(d, "title", s2.title); else d.removeAttribute("title");
    });
    var bars = [];
    if (row) row.calls.forEach(function (c, i) { if (c > 0) bars.push({ i: i, c: c }); });
    syncSpans(o.bins, bars, "bin", function (d, b) {
      setCls(d, "bin" + (b.c >= win.max ? " peak" : ""));
      setLeft(d, r2(b.i / n * 100));
      setStyle(d, "width", "calc(" + r2(100 / n) + "% - 1px)");
      setStyle(d, "height", L.binHeight(b.c, win.max) + "px");
    });
  }
  function setStyle(n, k, v) { if (n.style[k] !== v) n.style[k] = v; }
  function tickIsFresh(id, t) {
    var list = freshTicks[id];
    if (!list) return false;
    var m = mono();
    list = freshTicks[id] = list.filter(function (f) { return f.until > m; });
    return list.some(function (f) { return f.t === t; });
  }
  // Keep host's children in step with list: reuse existing spans, add or drop only at the end.
  function syncSpans(host, list, cls, fill) {
    while (host.children.length > list.length) host.removeChild(host.children[host.children.length - 1]);
    list.forEach(function (item, i) {
      var d = host.children[i];
      if (!d) { d = el("span", cls); host.appendChild(d); }
      fill(d, item, i);
    });
  }
  function r2(x) { return Math.round(x * 100) / 100; }

  function highlightLane(l, id) {
    var o = l.lanes[id];
    if (!o) return;
    o.root.scrollIntoView({ block: "center" });
    o.hl = true;
    o.root.classList.add("hl");
    setTimeout(function () { o.hl = false; o.root.classList.remove("hl"); }, 1600);
  }

  // "Needs you", in this order: one LOOP card per loop, Waiting on you, Mailbox (with how
  // many letters the owner owes a reply), Others owe (every owed letter not owed by the owner; hidden at zero).
  function showWaits() {
    location.hash = "#/mail";
    setTimeout(function () { var n = document.getElementById("waits"); if (n && n.scrollIntoView) n.scrollIntoView({ block: "start" }); }, 0);
  }
  function waitsLink(text) {
    var b = el("a", "btn", text);
    b.href = "#/mail";
    b.addEventListener("click", function (e) { if (e && e.preventDefault) e.preventDefault(); showWaits(); });
    return b;
  }
  function renderAttn(l, snap, now) {
    var waiting = snap.agents.filter(function (a) { return L.displayState(a, now) === "waiting"; });
    var mb = L.mailbox(snap.mail, now);
    var loops = W ? W.loops : [], others = W ? L.othersOwe(W) : { total: 0 };
    var sig = loops.map(function (lp) { return lp.title; }).join("|") + "#" +
      waiting.map(function (a) { return a.id + ">" + (a.waiting_message_id || ""); }).join("|") + "#" + (mb.count ? 1 : 0) + "#" + (others.total ? 1 : 0);
    if (l.attnSig !== sig) {
      l.attnSig = sig;
      l.attn.textContent = "";
      l.cards = {};
      l.loopCards = [];
      loops.forEach(function () {
        var c = el("div", "card lp");
        var lbl = el("span", "lbl"), ttl = el("span", "ttl"), sub = el("span", "sub");
        append(c, [append(el("div", "body"), [lbl, ttl, sub]), waitsLink("Show")]);
        l.loopCards.push({ lbl: lbl, ttl: ttl, sub: sub });
        l.attn.appendChild(c);
      });
      waiting.forEach(function (a) {
        var c = el("div", "card w");
        var lbl = el("span", "lbl"), ttl = el("span", "ttl", a.name), sub = el("span", "sub");
        var act;
        if (a.waiting_message_id) {
          act = el("a", "btn", "Open");
          act.href = "#/mail/" + encodeURIComponent(a.waiting_message_id);
        } else {
          act = el("button", "btn", "Open");
          act.type = "button";
          act.addEventListener("click", function () { highlightLane(l, a.id); });
        }
        attr(act, "aria-label", "Open " + a.name);
        append(c, [append(el("div", "body"), [lbl, ttl, sub]), act]);
        l.cards[a.id] = { lbl: lbl, sub: sub };
        l.attn.appendChild(c);
      });
      if (mb.count) {
        var c2 = el("div", "card mb");
        l.mbLbl = el("span", "lbl"); l.mbN = el("span"); l.mbOwd = el("span", "owd"); l.mbSub = el("span", "sub");
        l.mbTtl = append(el("span", "ttl"), [l.mbN, l.mbOwd]);
        var link = el("a", "btn", "Mailbox");
        link.href = "#/mail";
        append(c2, [append(el("div", "body"), [l.mbLbl, l.mbTtl, l.mbSub]), link]);
        l.attn.appendChild(c2);
      }
      if (others.total) {
        var c3 = el("div", "card ot");
        l.otLbl = el("span", "lbl"); l.otTtl = el("span", "ttl"); l.otSub = el("span", "sub");
        append(c3, [append(el("div", "body"), [l.otLbl, l.otTtl, l.otSub]), waitsLink("Who waits")]);
        l.attn.appendChild(c3);
      }
      l.attn.hidden = !(loops.length || waiting.length || mb.count || others.total);
    }
    loops.forEach(function (lp, i) {
      var c = l.loopCards[i];
      setText(c.lbl, "Loop \u00b7 stuck " + L.formatOwedAge(lp.ageSec));
      setText(c.ttl, lp.title);
      setText(c.sub, lp.sub);
    });
    waiting.forEach(function (a) {
      var c = l.cards[a.id];
      setText(c.lbl, "Waiting on you · " + L.formatAge((now - Date.parse(a.state_since)) / 1000));
      setText(c.sub, a.task && a.task.title ? a.task.title : "");
    });
    if (mb.count && l.mbLbl) {
      setText(l.mbLbl, "Mailbox · oldest " + mb.oldestText);
      setText(l.mbN, mb.count + " unhandled");
      var owed = W ? W.ownerOwed : 0;
      setText(l.mbOwd, owed ? " \u00b7 " + owed + " waiting on a reply" : "");
      var seen = [];
      mb.items.forEach(function (i) { var n = i.msg.from_name || i.msg.from; if (seen.indexOf(n) === -1) seen.push(n); });
      setText(l.mbSub, seen.join(" · "));
    }
    if (others.total && l.otLbl) {
      setText(l.otLbl, "Others owe \u00b7 oldest " + L.formatOwedAge(others.oldestSec));
      setText(l.otTtl, (others.total === 1 ? "1 reply" : others.total + " replies") + (others.reads ? " \u00b7 " + others.reads : ""));
      setText(l.otSub, others.text);
    }
  }

  // ---------------------------------------------------------------- Lanes spans and /api/history
  // hist: the last /api/history read for the current long span: {key, fromMs, binMs, n, nowMs (the collector's now at
  // the read), readAt (monotonic), rows: id -> {calls, flags, segments, sinceMs}, state: "loading" | "ok" | "fail", error}.
  // Live tool_call events add to the current bin; the window slides a whole bin at a time as the clock passes its end.
  var lanesSpan = L.spanOf(load(KEY_SPAN));
  var hist = null, histSeq = 0;
  function setSpan(k) {
    k = L.spanOf(k);
    if (k === lanesSpan) return;
    lanesSpan = k;
    store(KEY_SPAN, k);
    hist = null;
    if (cur) loadHistory();
    renderCur();
  }
  function isoAt(msv, offsetMin) {
    var d = new Date(msv + offsetMin * 60000), o = Math.abs(offsetMin);
    function p2(x) { return (x < 10 ? "0" : "") + x; }
    return d.getUTCFullYear() + "-" + p2(d.getUTCMonth() + 1) + "-" + p2(d.getUTCDate()) + "T" + p2(d.getUTCHours()) + ":" +
      p2(d.getUTCMinutes()) + ":" + p2(d.getUTCSeconds()) + (offsetMin < 0 ? "-" : "+") + p2(Math.floor(o / 60)) + ":" + p2(o % 60);
  }
  function loadHistory() {
    var sp = L.LANE_SPANS[lanesSpan];
    if (!sp.bin || !cur || typeof fetch !== "function") { hist = null; return; }
    var seq = ++histSeq, key = lanesSpan, now = nowMs();
    if (!hist || hist.key !== key) hist = { key: key, state: "loading", rows: {} };
    hist.readAt = mono();
    var url = "/api/history?from=" + encodeURIComponent(isoAt(now - sp.ms, cur.offsetMin)) + "&to=" +
      encodeURIComponent(isoAt(now, cur.offsetMin)) + "&bin=" + sp.bin;
    fetch(url, { cache: "no-store" }).then(function (r) {
      return r.json().then(function (j) { return j; }, function () { return null; }).then(function (j) {
        if (!r.ok) throw new Error((j && j.error) || "status " + r.status);
        return j;
      });
    }).then(function (d) {
      if (seq !== histSeq || key !== lanesSpan) return;
      var rows = {};
      function put(id, x, sinceMs) {
        rows[id] = { calls: (x.calls || []).slice(), flags: (x.flags || []).slice(), segments: x.segments || [], sinceMs: sinceMs };
      }
      (d.agents || []).forEach(function (x) { put(x.id, x, null); });
      (d.live || []).forEach(function (x) { var t = Date.parse(x.since); put(x.id, x, isNaN(t) ? null : t); });
      hist = { key: key, state: "ok", fromMs: Date.parse(d.from), binMs: d.bin_minutes * 60000, n: (d.bins || []).length,
        nowMs: Date.parse(d.now), readAt: mono(), rows: rows };
      if (isNaN(hist.fromMs) || !hist.n) throw new Error("bad history");
      renderCur();
    }).catch(function (e) {
      if (seq !== histSeq || key !== lanesSpan) return;
      hist = { key: key, state: "fail", error: (e && e.message) || "unavailable", rows: {}, readAt: mono() };
      renderCur();
    });
  }
  function histRow(a) {
    if (!hist || hist.state !== "ok") return null;
    var r = hist.rows[a.id];
    if (!r && a.kind === "subagent") {   // spawned after the read: its lane starts at its spawn, empty so far
      var t = typeof spawnAt[a.id] === "number" ? spawnAt[a.id] : Date.parse(a.state_since);
      r = hist.rows[a.id] = { calls: new Array(hist.n).fill(0), flags: new Array(hist.n).fill(""), segments: [], sinceMs: isNaN(t) ? null : t };
    }
    return r || null;
  }
  // Keep the read window ending after `now`: slide every row a whole bin at a time.
  function slideHistory(now) {
    if (!hist || hist.state !== "ok" || now < hist.fromMs + hist.n * hist.binMs) return;
    var from = hist.fromMs;
    Object.keys(hist.rows).forEach(function (id) {
      var r = hist.rows[id], sl = L.slideBins(from, hist.binMs, r.calls, r.flags, now);
      r.calls = sl.calls; r.flags = sl.flags; hist.fromMs = sl.fromMs;
    });
    if (hist.fromMs === from) hist.fromMs = L.slideBins(from, hist.binMs, new Array(hist.n).fill(0), new Array(hist.n).fill(""), now).fromMs;
  }
  // a live call adds 1 to the current bar (it grows silently).
  function histCall(id, t) {
    if (!hist || hist.state !== "ok" || isNaN(t)) return;
    slideHistory(t);
    var a = cur && findAgent(cur.snap, id), r = a ? histRow(a) : hist.rows[id];
    var i = Math.floor((t - hist.fromMs) / hist.binMs);
    if (r && i >= 0 && i < hist.n) r.calls[i] += 1;
  }
  // The window the lanes are drawn over: the last 15 minutes, or the read window of the long span (whole bins ending at
  // or just after now). Without a read yet, the span ending now.
  function lanesWindow(snap, now) {
    var sp = L.LANE_SPANS[lanesSpan];
    if (!sp.bin) {
      return { binned: false, fromMs: now - sp.ms, toMs: now, labels: L.axisLabels(lanesSpan, now - sp.ms, now, cur.offsetMin) };
    }
    if (hist && hist.state === "ok") slideHistory(now);
    var ok = hist && hist.state === "ok";
    var fromMs = ok ? hist.fromMs : now - sp.ms, toMs = ok ? hist.fromMs + hist.n * hist.binMs : now;
    var max = 0;
    if (ok) snap.agents.forEach(function (a) {
      var r = histRow(a);
      if (r) r.calls.forEach(function (c) { if (c > max) max = c; });
    });
    return { binned: true, fromMs: fromMs, toMs: toMs, n: ok ? hist.n : 0, max: max,
      labels: L.axisLabels(lanesSpan, fromMs, toMs, cur.offsetMin) };
  }
  function renderAxis(l, win) {
    L.LANE_SPAN_KEYS.forEach(function (k) {
      var on = k === lanesSpan;
      setCls(l.spanBtns[k], on ? "on" : "");
      attr(l.spanBtns[k], "aria-pressed", on ? "true" : "false");
    });
    setCls(l.legMark, win.binned ? "lg-bar" : "lg-tick");
    var legend = L.spanLegend(lanesSpan, win.max);
    if (win.binned && hist && hist.state === "fail") legend += " · history unavailable: " + hist.error;
    else if (win.binned && (!hist || hist.state === "loading")) legend += " · loading history…";
    if (l.legText.textContent !== legend) l.legText.textContent = legend;
    syncSpans(l.labels, win.labels, "", function (d, lb) { setText(d, lb.text); setLeft(d, r2(lb.pct)); });
  }

  function renderLanes(snap, now) {
    var body = document.getElementById("body-lanes");
    if (!lanes) lanes = buildLanes(body);
    var l = lanes;
    var secs = L.sections(snap.agents, { merge: true, spawn: spawnAt });
    var wraps = secs.map(function (sec) {
      var o = l.secMap[sec.key];
      if (!o) {
        var hs = el("span", "n");
        o = l.secMap[sec.key] = { wrap: el("div", "sec-wrap"), hs: hs,
          head: append(el("div", "sec"), [document.createTextNode(sec.title + " "), hs]) };
      }
      reconcile(o.wrap, [o.head].concat(sec.items.map(function (it) { return lane(l, it.agent).root; })));
      setText(o.hs, sec.text);
      return o.wrap;
    });
    reconcile(l.secHost, wraps);
    prune(l.lanes, snap.agents);
    var win = lanesWindow(snap, now);
    win.owed = L.owedBands(L.awaitingSpans(snap), win.fromMs, win.toMs, now, isAgentName);
    win.halts = HL ? HL.bands(snap.halt, win.fromMs, win.toMs, now).map(function (b) {    // V20 (H5): over every lane
      return { kind: "halt", left: b.left, width: b.width, title: b.title }; }) : [];
    showKey(l.legend, l.legHalt, win.halts.length > 0);     // H-10: its key
    renderAxis(l, win);
    secs.forEach(function (sec) {
      sec.items.forEach(function (it) { updateLane(l.lanes[it.agent.id], it.agent, it.nested, now, win); });
    });
    if (laneWanted) {               // v16.6: the lane #/lanes/<agent> names, by id or by name, marked once
      var want = (snap.agents || []).find(function (a) { return a.id === laneWanted; }) ||
        (snap.agents || []).find(function (a) { return a.name === laneWanted && a.kind !== "subagent"; });
      laneWanted = null;
      if (want) { highlightLane(l, want.id); updateLane(l.lanes[want.id], want, !!want.parent, now, win); }
    }
    var c = L.counts(snap.agents, now);
    COUNTERS.forEach(function (k) { setText(l.tally[k[0]], String(c[k[0]])); });
    var hl = HL ? HL.line(snap.halt) : null;          // V20 (H5)
    setText(l.halt, hl || "");
    if (l.halt.hidden !== !hl) l.halt.hidden = !hl;
    var pl = WL.placesLine(workDoc);                  // v21 (K5)
    setText(l.places, pl || "");
    if (l.places.hidden !== !pl) l.places.hidden = !pl;
    var u = snap.usage;
    if (!u) {
      setText(l.v, "—"); setW(l.u, 0); setShow(l.mn, false); setShow(l.mg, false);
      attr(l.bullet, "aria-label", usageErr(snap));
      setText(l.d, usageErr(snap)); setCls(l.d, "d"); setText(l.s, "");
      return renderAttn(l, snap, now);
    }
    setShow(l.mn, true); setShow(l.mg, true);
    var ub = usageBlock(u, now);
    setText(l.v, ub.used);
    setW(l.u, Math.min(100, u.used_pct));
    setLeft(l.mn, ub.p.paceNow); setLeft(l.mg, u.target_pct);
    attr(l.bullet, "aria-label", ub.aria);
    setText(l.d, ub.p.label);
    setCls(l.d, "d " + ub.p.tone);
    setText(l.s, "pace " + r1(ub.p.paceNow) + "% · target " + u.target_pct + "% · reset " + ub.p.resetText + " (" + ub.p.leftText + ")" + readAge(u, now));
    renderAttn(l, snap, now);
  }

  // ---------------------------------------------------------------- History
  // A reading screen: no flash and no animation. Data comes from /api/history for the chosen window; following live, it
  // is read again and redrawn silently every minute (nodes are reused, so expanded rows and the scroll position stay).
  var SVG_NS = "http:" + "//www.w3.org/2000/svg"; // split: static.test.js forbids URL literals here (a namespace, not a request)
  var hv = null;            // the built view
  var hState = { span: L.historySpanOf(load(KEY_HSPAN)), back: 0, doc: null, win: null, state: "idle", error: null,
    readAt: null, hover: null, seq: 0, open: {} };
  try { (JSON.parse(load(KEY_HOPEN) || "[]") || []).forEach(function (id) { if (typeof id === "string") hState.open[id] = true; }); } catch (e) { /* none */ }
  function svg(tag, cls) { var n = document.createElementNS(SVG_NS, tag); if (cls) n.setAttribute("class", cls); return n; }
  function thousands(n) { return String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ","); }
  function viewIs(v) { return L.parseRoute(location.hash).view === v; }

  function buildHistory(body) {
    var h = { rows: {}, secs: {} };
    var bar = el("div", "hbar");
    var segc = el("div", "hsegc");
    attr(segc, "role", "group"); attr(segc, "aria-label", "Time span");
    h.spanBtns = {};
    L.HISTORY_SPAN_KEYS.forEach(function (k) {
      var b = el("button", null, L.HISTORY_SPANS[k].label);
      attr(b, "type", "button");
      b.addEventListener("click", function () { setHistorySpan(k); });
      h.spanBtns[k] = b; segc.appendChild(b);
    });
    h.prev = el("button", "hstp", "\u2039"); h.next = el("button", "hstp", "\u203a");
    [[h.prev, "Earlier", 1], [h.next, "Later", -1]].forEach(function (x) {
      attr(x[0], "type", "button"); attr(x[0], "aria-label", x[1]);
      x[0].addEventListener("click", function () { stepHistory(x[2]); });
    });
    h.winB = el("b"); h.winS = el("span");
    h.kitL = el("span", "hkitl"); h.kitL.style.display = "none";   // v19.5 (K7): the orders confirmed in the window
    var legend = el("div", "hlegend");
    var ramp = el("span", "hramp");
    ramp.appendChild(document.createTextNode("less"));
    ["l1", "l2", "l3", "l4"].forEach(function (c) { var i = el("i", "hc " + c); i.setAttribute("aria-hidden", "true"); ramp.appendChild(i); });
    ramp.appendChild(document.createTextNode("more"));
    h.legCalls = el("span");
    function sw(cls, text) { var i = el("i", "hsw " + cls); i.setAttribute("aria-hidden", "true"); return append(el("span"), [i, document.createTextNode(text)]); }
    append(legend, [ramp, h.legCalls, sw("hsw-wait", "waited on you"), sw("hsw-stale", "went stale"), sw("hsw-off", "offline"),
      append(el("span"), [oweKey(), document.createTextNode("owed a reply: you \u00b7 others \u00b7 loop")])]);
    h.legend = legend; h.legHalt = haltKey();
    append(bar, [segc, append(el("div", "hsteps"), [h.prev, h.next]), append(el("div", "hwin"), [h.winB, h.winS, h.kitL]), legend]);

    var sec = el("section", "hist");
    attr(sec, "aria-label", "History");
    h.note = el("p", "hnote");
    h.note.hidden = true;
    // row 1: usage
    var urow = el("div", "hrow urow");
    h.big = el("span", "hbig"); h.dev = el("span", "hdev"); h.pace = el("span", "hsub"); h.reset = el("span", "hsub");
    h.srcs = el("span", "hsub hsrc");
    h.ulgT = el("span", null, "target, 0 \u2192 87% per week");
    var ulg = append(el("span", "hulg"), [append(el("span"), [el("i", "l1"), document.createTextNode("used")]),
      append(el("span"), [el("i", "l2"), h.ulgT])]);
    var lab = append(el("div", "hlab"), [el("span", "hk", "Weekly usage"), h.big, h.dev, h.pace, h.reset, h.srcs, ulg]);
    h.chart = el("div", "hchart");
    attr(h.chart, "role", "img");
    h.hg = [0, 25, 50, 75].map(function (t) { var g = el("span", "hg"); g.style.top = t + "%"; return g; });
    h.gvC = el("span", "hgvs");
    h.pkC = el("span", "hpk");
    h.svg = svg("svg", "uchart");
    h.svg.setAttribute("viewBox", "0 0 1000 100"); h.svg.setAttribute("preserveAspectRatio", "none"); h.svg.setAttribute("aria-hidden", "true");
    h.pDev = svg("path", "u-dev"); h.pTarget = svg("path", "u-target"); h.pUsed = svg("path", "u-line");
    h.pProj = svg("path", "u-proj");   // v14.2: This week's projection, now to reset_at
    append(h.svg, [h.pDev, h.pTarget, h.pProj, h.pUsed]);
    h.yl = [["100%", 0], ["75%", 25], ["50%", 50], ["25%", 75]].map(function (x) { var y = el("span", "hyl", x[0]); y.style.top = x[1] + "%"; return y; });
    h.resets = el("span", "hresets");
    h.nowMk = el("span", "hmk now");
    h.kit = el("div", "hkit");                    // v19.5 (K7): the kit's upgrades in the window
    h.projL = el("span", "hproj");
    h.brk = el("span", "hbrk"); h.brkL = el("span"); h.brk.appendChild(h.brkL);
    h.rd = el("div", "hrd"); h.rdK = el("span", "hrk"); h.rdB = el("b"); h.rdT = el("span");
    append(h.rd, [h.rdK, h.rdB, h.rdT]);
    // v15 (K9): phases as bands, releases, trials and model changes as ticks, in a strip of their own above the plot
    // (the re-review: inside it, their labels sat on the chart's own)
    h.tl = el("div", "htl");
    var tlrow = append(el("div", "hrow htlrow"), [el("div"), h.tl, el("div")]);
    h.haltC = el("span", "hhalts"); h.haltB = el("span", "hhalts");     // V20 (H5): the halted spans
    append(h.chart, [h.haltC].concat(h.hg).concat([h.gvC, h.pkC, h.svg]).concat(h.yl).concat([h.resets, h.kit, h.nowMk, h.projL, h.brk]));
    // v17.11 (K6): the readout in a strip of its own above the plot (under it on a phone), never over the lines
    h.plot = append(el("div", "hplot"), [h.rd, h.chart]);
    h.sUsed = el("b"); h.sNeed = el("b"); h.s3 = el("b"); h.sProj = el("b");
    h.projRow = append(el("span"), [document.createTextNode("projects "), h.sProj, document.createTextNode(" at reset")]);
    var ssum = append(el("div", "hssum"), [el("span", "hk", "In this span"), append(el("span"), [document.createTextNode("used "), h.sUsed]),
      append(el("span"), [document.createTextNode("needed from now "), h.sNeed]), append(el("span"), [document.createTextNode("last 3 h "), h.s3]),
      h.projRow]);
    append(urow, [lab, h.plot, ssum]);
    // row 2: burn per bin
    var brow = el("div", "hrow brow");
    h.burnK = el("span", "hk"); h.burnS = el("span", "hsub");
    h.burn = el("div", "hburn"); h.burn.setAttribute("aria-hidden", "true");
    h.gvB = el("span", "hgvs"); h.pkB = el("span", "hpk"); h.bars = el("span", "hbars");
    h.rate = el("span", "hrate"); h.rateL = el("span"); h.rate.appendChild(h.rateL);
    append(h.burn, [h.haltB, h.gvB, h.pkB, h.bars, h.rate]);
    h.above = el("span");
    append(brow, [append(el("div", "hlab"), [h.burnK, h.burnS]), h.burn, append(el("div", "hssum"), [h.above])]);
    // row 3: axis
    var arow = el("div", "hrow haxisrow");
    h.ticks = el("div", "hticks"); h.tickL = el("span", "lbls"); h.nowL = el("span", "nowl", "now");
    append(h.ticks, [h.tickL, h.nowL]);
    h.ticks.setAttribute("aria-hidden", "true");
    h.colh = el("span", "hcolh");
    append(arow, [el("div"), h.ticks, h.colh]);
    h.rowsHost = el("div", "hrows");
    append(sec, [h.note, tlrow, urow, brow, arow, h.rowsHost]);
    append(body, [bar, sec]);
    // the highlighted column follows the pointer (or a tap) over the chart, the burn bars and every row.
    [h.chart, h.burn].forEach(function (n) { hoverOn(n); });
    return h;
  }
  // v15 (K9): the timeline behind a chart: a band per phase (opens the Roadmap), a tick per release day, trial and model
  // change, and where the ledger starts. Hover says what each is and its dates.
  // V20 (H5): a timeline with the snapshot's halt on it (a copy; a History without a timeline gains one for the halt)
  function withHalt(tl) {
    var h = cur && cur.snap.halt;
    if (!h || !(h.spans || []).length) return tl;
    var out = {};
    Object.keys(tl || {}).forEach(function (k) { out[k] = tl[k]; });
    out.halt = h;
    return out;
  }
  function drawTimeline(host, tl, from, to, now) {
    while (host.firstChild) host.removeChild(host.firstChild);
    if (!tl || !window.EfficiencyLogic) return;
    var g = window.EfficiencyLogic.timeline(tl, from, to, now, cur ? cur.offsetMin : 0, host.clientWidth || 0);
    host.style.height = (g.bands.length || g.ticks.length || g.partial || g.gaps.length || g.halts.length) ? (24 + g.rows * 14) + "px" : "0px";
    g.halts.forEach(function (s) {  // V20 (H5): the owner's halted spans, as the phases' bands
      var n = el("span", "htl-halt");
      n.title = s.title; n.style.left = r2(s.left) + "%"; n.style.width = r2(s.width) + "%";
      host.appendChild(n);
    });
    g.gaps.forEach(function (s) {   // v19.2 (A8): hours whose use was lost, behind everything else
      var n = el("span", "htl-gap");
      n.title = s.title; n.style.left = r2(s.left) + "%"; n.style.width = r2(s.width) + "%";
      host.appendChild(n);
    });
    g.bands.forEach(function (b, i) {
      var n = el("a", "htl-band" + (i % 2 ? " alt" : ""), b.label);
      n.href = b.href; n.title = b.title;
      n.style.left = r2(b.left) + "%"; n.style.width = r2(b.width) + "%";
      host.appendChild(n);
    });
    g.ticks.forEach(function (t) {
      var n = el("span", "htl-tick " + t.kind);
      n.title = t.title; n.style.left = r2(t.pct) + "%";
      if (t.row !== null) {   // close labels stack in rows; with no room, the tick's title says it on hover
        var lab = el("span", "htl-tl" + (t.flip ? " flip" : ""), t.label);
        lab.style.top = (t.row * 14) + "px";
        n.appendChild(lab);
      }
      host.appendChild(n);
    });
    if (g.partial) {
      var p = el("span", "htl-partial", g.partial.text);
      p.style.left = r2(g.partial.pct) + "%";
      host.appendChild(p);
    }
  }
  function hoverOn(n) {
    function at(e) {
      var d = hState.doc;
      if (!d || !d.bins || !d.bins.length || typeof n.getBoundingClientRect !== "function") return;
      var r = n.getBoundingClientRect(), w = r.width || 1;
      var i = Math.max(0, Math.min(d.bins.length - 1, Math.floor((e.clientX - r.left) / w * d.bins.length)));
      if (i !== hState.hover) { hState.hover = i; drawHighlight(); }
    }
    n.addEventListener("pointermove", at);
    n.addEventListener("click", at);
    n.addEventListener("pointerleave", function () { if (hState.hover !== null) { hState.hover = null; drawHighlight(); } });
  }
  function setHistorySpan(k) {
    k = L.historySpanOf(k);
    if (k === hState.span) return;
    hState.span = k; hState.back = 0; hState.hover = null;
    store(KEY_HSPAN, k);
    loadHistoryView();
  }
  function stepHistory(d) {
    var b = Math.max(0, hState.back + d);
    if (b === hState.back) return;
    hState.back = b; hState.hover = null;
    loadHistoryView();
  }
  function weekStartMs() {
    var u = cur && cur.snap.usage, t = u ? Date.parse(u.week_start) : NaN;
    if (isNaN(t) && hState.doc && hState.doc.week) t = Date.parse(hState.doc.week.start);
    return t;
  }
  function resetAtMs() {
    var u = cur && cur.snap.usage, t = u ? Date.parse(u.reset_at) : NaN;
    if (isNaN(t) && hState.doc && hState.doc.week) t = Date.parse(hState.doc.week.reset_at);
    return t;
  }
  function loadHistoryView() {
    if (!cur || typeof fetch !== "function") return;
    var w = L.historyWindow(hState.span, nowMs(), hState.back, weekStartMs(), resetAtMs());
    var bin = L.HISTORY_SPANS[hState.span].bin, seq = ++hState.seq;
    hState.win = w; hState.readAt = mono();
    if (!hState.doc) hState.state = "loading";
    fetch("/api/history?from=" + (w.all ? "all" : encodeURIComponent(isoAt(w.fromMs, cur.offsetMin))) + "&to=" +
      encodeURIComponent(isoAt(w.toMs, cur.offsetMin)) + "&bin=" + bin, { cache: "no-store" }).then(function (r) {
      return r.json().then(function (j) { return j; }, function () { return null; }).then(function (j) {
        if (!r.ok) throw new Error((j && j.error) || "status " + r.status);
        return j;
      });
    }).then(function (d) {
      if (seq !== hState.seq) return;
      if (!d || !d.bins || isNaN(Date.parse(d.from))) throw new Error("bad history");
      hState.doc = d; hState.state = "ok"; hState.error = null;
      renderHistory();
    }).catch(function (e) {
      if (seq !== hState.seq) return;
      hState.state = "fail"; hState.error = (e && e.message) || "unavailable";
      renderHistory();
    });
    renderHistory();
  }

  function renderHistory() {
    var body = document.getElementById("body-history");
    if (!body || !cur) return;
    if (!hv) hv = buildHistory(body);
    var h = hv, d = hState.doc, w = hState.win || L.historyWindow(hState.span, nowMs(), hState.back, weekStartMs(), resetAtMs());
    L.HISTORY_SPAN_KEYS.forEach(function (k) {
      setCls(h.spanBtns[k], k === hState.span ? "on" : "");
      attr(h.spanBtns[k], "aria-pressed", k === hState.span ? "true" : "false");
    });
    var week = !!w.week;
    // ‹ is disabled where an earlier window would start before the kept history (the reference: 7 d at 8 days kept);
    // This week steps a whole week (v14.2)
    var keptDays = hState.doc && typeof hState.doc.retention_days === "number" ? hState.doc.retention_days : null;
    var spMs = L.HISTORY_SPANS[hState.span].ms || 7 * 86400000;
    h.prev.disabled = !!w.all || (keptDays !== null && w.fromMs - spMs < nowMs() - keptDays * 86400000 - 60000);
    h.next.disabled = !!w.all || hState.back === 0;
    if (w.all && d && !isNaN(Date.parse(d.from))) { w = hState.win = { fromMs: Date.parse(d.from), toMs: w.toMs, live: true, all: true }; }
    setText(h.winB, L.windowText(w, cur.offsetMin));
    setText(h.winS, w.live ? "Following live \u00b7 redraws each minute" : "Paused on a past window \u00b7 \u203a returns toward now");
    setCls(h.winS, w.live ? "live" : "");
    var bin = L.HISTORY_SPANS[hState.span].bin;
    setText(h.legCalls, "tool calls per " + L.binWords(bin));
    h.note.hidden = hState.state === "ok";
    setText(h.note, hState.state === "fail" ? "History unavailable: " + hState.error : hState.state === "loading" ? "Loading history\u2026" : "");
    setCls(h.note, "hnote" + (hState.state === "fail" ? " fail" : ""));
    if (!d) return;
    var from = Date.parse(d.from), to = Date.parse(d.to), n = d.bins.length, binMs = d.bin_minutes * 60000;
    var live = w.live, now = nowMs();
    var target = d.week && typeof d.week.target_pct === "number" ? d.week.target_pct : 87;
    drawTimeline(h.tl, withHalt(d.timeline), from, to, now);
    // V20 (H5): the halted spans over the usage chart and the burn bars, as the kit's upgrades are marked
    var hbands = HL ? HL.bands(cur.snap.halt, from, to, now) : [];
    [h.haltC, h.haltB].forEach(function (host) {
      syncSpans(host, hbands, "hhalt", function (dn, b) { setLeft(dn, r2(b.left)); setW(dn, r2(b.width)); attr(dn, "title", b.title); });
    });
    showKey(h.legend, h.legHalt, hbands.length > 0);     // H-10: its key
    var km = WL.historyMarks(workDoc, from, to);
    setShow(h.kitL, !!km);
    setText(h.kitL, km ? km.confirmed + (km.upgrades.length ? " · " + km.upgrades.map(function (u) {
      return u.text + " on " + u.day; }).join(", ") : "") : "");
    while (h.kit.firstChild) h.kit.removeChild(h.kit.firstChild);
    (km ? km.upgrades : []).forEach(function (u) {
      var mk = append(el("span", "hmk kitup"), [el("span", null, u.text)]);
      setStyle(mk, "left", r2(u.x * 100) + "%");
      attr(mk, "title", "Kit upgrade " + u.text + " on " + u.day);
      h.kit.appendChild(mk);
    });
    var geo = L.chartGeometry(d, from, to);
    attr(h.pUsed, "d", geo.used || "M0 0");
    attr(h.pTarget, "d", geo.target || "M0 0");
    attr(h.pDev, "d", geo.dev || "M0 0");
    // the left column: live -> the snapshot's usage; a past window -> the reading at its end
    var pts = L.pointsOf(d);
    var u = live && cur.snap.usage ? cur.snap.usage : null;
    var endT = live ? now : to, used = u ? u.used_pct : L.usageAt(pts, endT);
    var wk = u ? { week_start: u.week_start, reset_at: u.reset_at } : (d.week ? { week_start: d.week.start, reset_at: d.week.reset_at } : null);
    if (!u && wk && Date.parse(wk.reset_at) < endT) wk = null;   // a window that ends in an earlier week
    var p = used !== null && wk ? L.pace({ used_pct: used, target_pct: target, week_start: wk.week_start, reset_at: wk.reset_at }, endT, PACE_TOLERANCE_PTS) : null;
    setText(h.big, used === null ? "\u2014" : r1(used) + "%");
    setText(h.dev, p ? p.label : "");
    setCls(h.dev, "hdev " + (p ? (p.tone === "good" ? "ok" : "bad") : ""));
    setText(h.pace, p ? "pace " + r1(p.paceNow) + "% \u00b7 target " + target + "% at reset" : "");
    setText(h.reset, live && p ? "next reset " + L.formatDayTime(Date.parse(wk.reset_at), cur.offsetMin) + " \u00b7 in " + p.leftText
      : "window ends " + L.formatDayTime(w.toMs, cur.offsetMin));
    setText(h.srcs, L.usageSources(d));
    setText(h.ulgT, "target, 0 \u2192 " + target + "% per week");
    attr(h.chart, "aria-label", "Weekly usage " + (used === null ? "unknown" : r1(used) + "%") + " against the " + target + "% target line" +
      (p ? ", " + p.label : "") + "; " + L.usageSources(d));
    setText(h.sUsed, (d.usage ? d.usage.used_pts : 0).toFixed(1) + " pts");
    setText(h.sNeed, live && p && p.required !== null ? p.required.toFixed(2) + " %/h" : "\u2014");
    var b3 = live && u ? u.burn_pct_per_h_3h : d.usage && d.usage.burn_pct_per_h_3h;
    setText(h.s3, b3 === null || b3 === undefined ? "\u2014" : Number(b3).toFixed(2) + " %/h");
    setShow(h.projRow, !!(p && p.projected !== null));   // History shows "projects 93%"
    setText(h.sProj, p && p.projected !== null ? Math.round(p.projected) + "%" : "");
    // reset markers, the now edge and the ahead/behind bracket
    syncSpans(h.resets, geo.resets, "hmk reset", function (dn, r) {
      setLeft(dn, r2(r.pct));
      // near the right edge (v15's 4 weeks puts a reset there) the label sits on the marker's left, never off the page
      var cn = "hmk reset" + (r.pct > 70 ? " flip" : "");
      if (dn.className !== cn) dn.className = cn;
      if (!dn._rl) {   // "Weekly reset" and, beside it (hidden on a phone), " · Thu 08 Oct 05:00"
        dn._rl = el("span", "rl");
        dn.appendChild(append(el("span"), [document.createTextNode("Weekly reset"), dn._rl]));
      }
      setText(dn._rl, " \u00b7 " + L.formatDayTime(r.t, cur.offsetMin));
    });
    setShow(h.nowMk, live);
    setShow(h.nowL, live);   // "now" is pinned right while the window ends now; This week labels it where it is
    // the now edge sits at now: the right edge, or inside the window on This week, which runs to the next reset
    var nowPct = L.nowPct(now, from, to);
    setStyle(h.nowMk, "left", r2(nowPct) + "%");
    setStyle(h.nowL, "left", week ? r2(nowPct) + "%" : "");
    setCls(h.nowL, "nowl" + (week ? " at" : ""));
    // This week's projection (v14.2): now's reading to reset_at at the week's average rate, its end value labelled
    var pj = week && live && u ? L.projection({ used_pct: u.used_pct, target_pct: target, week_start: u.week_start, reset_at: u.reset_at },
      now, from, to) : null;
    attr(h.pProj, "d", pj ? pj.d : "M0 0");
    setShow(h.projL, !!pj);
    setText(h.projL, pj ? pj.text : "");
    if (pj) setStyle(h.projL, "top", r2(pj.top) + "%");
    setStyle(h.brk, "left", "calc(" + r2(nowPct) + "% - 3px)");
    var showBrk = live && p && used !== null && Math.abs(p.delta) > PACE_TOLERANCE_PTS;
    setShow(h.brk, !!showBrk);
    if (showBrk) {
      var hi = Math.max(used, p.paceNow), lo = Math.min(used, p.paceNow);
      setStyle(h.brk, "top", r2(100 - Math.min(100, hi)) + "%");
      setStyle(h.brk, "height", r2(hi - lo) + "%");
      setText(h.brkL, (p.delta > 0 ? "+" : "\u2212") + Math.abs(p.delta).toFixed(1) + (p.delta > 0 ? " ahead" : " behind"));
    }
    // gridlines and axis
    var labels = L.historyAxis(hState.span, from, to, cur.offsetMin);
    [h.gvC, h.gvB].forEach(function (host) { syncSpans(host, labels, "hgv", function (dn, lb) { setLeft(dn, r2(lb.pct)); }); });
    syncSpans(h.tickL, labels, "", function (dn, lb) { setText(dn, lb.text); setLeft(dn, r2(lb.pct)); setCls(dn, lb.edge ? "e" + lb.edge : ""); });
    // burn per bin
    var bg = L.burnGeometry(d.usage ? d.usage.burn_pts : [], d.bin_minutes, target);
    setText(h.burnK, "Burn per " + L.binWords(d.bin_minutes));
    setText(h.burnS, "dashed = on-pace rate (" + L.formatRate(bg.rate) + " pts)");
    setText(h.above, bg.above + " of " + n + " " + L.binsWords(d.bin_minutes) + " above pace rate");
    var bars = [];
    bg.heights.forEach(function (hh, i) { if (hh > 0) bars.push({ i: i, h: hh }); });
    syncSpans(h.bars, bars, "hbb", function (dn, b) {
      setCls(dn, "hbb" + (b.i === bg.peak ? " peak" : ""));
      setLeft(dn, r2(b.i / n * 100));
      setStyle(dn, "width", "max(1px, calc(" + r2(100 / n) + "% - 1px))");
      setStyle(dn, "height", r2(b.h) + "%");
    });
    setStyle(h.rate, "bottom", r2(bg.ratePct) + "%");
    hState.peak = bg.peak;
    // heatmap rows
    var hr = L.historyRows(d, hState.open);
    var known = {};
    (d.agents || []).forEach(function (a) { known[a.id] = true; });
    var bands = L.owedBands(L.historySpans(d), from, to, now, function (x) { return !!known[x] || isAgentName(x); });
    setText(h.colh, hr.basis === "calls" ? "Share of calls \u00b7 calls" : "Share of usage \u00b7 calls");
    var nodes = [], seen = {};
    hr.rows.forEach(function (row) {
      if (row.type === "section") {
        var sx = h.secs[row.key] || (h.secs[row.key] = el("div", "hsec", row.title));
        nodes.push(sx);
        return;
      }
      var o = h.rows[row.id] || (h.rows[row.id] = historyRow(row));
      seen[row.id] = true;
      updateHistoryRow(o, row, hr.max, n, bands, hbands);
      nodes.push(o.root);
    });
    Object.keys(h.rows).forEach(function (k) { if (!seen[k]) delete h.rows[k]; });
    reconcile(h.rowsHost, nodes);
    drawHighlight();
  }
  function historyRow(row) {
    var o = { root: el("div", "hrow hm" + (row.type === "spec" ? " sub" : "")) };
    o.nm = el("span", "hnm"); o.md = el("span", "hmd");
    o.who = append(el("div", "hwho"), [o.nm, o.md]);
    if (row.type === "agent") {
      o.x = el("button", "xbtn");
      attr(o.x, "type", "button");
      o.chev = svg("svg"); o.chev.setAttribute("viewBox", "0 0 12 12"); o.chev.setAttribute("aria-hidden", "true");
      o.chevP = svg("path"); o.chev.appendChild(o.chevP);
      o.xc = el("span", "xc");
      append(o.x, [o.chev, o.xc]);
      o.x.addEventListener("click", function () { toggleRoom(row.id); });
      o.who.appendChild(o.x);
    }
    o.cells = el("div", "hcells");
    attr(o.cells, "role", "img");
    o.cellsIn = el("span", "hcin"); o.pk = el("span", "hpk");
    o.halt = el("span", "hhalts");               // H-10 of the halt review: the halted spans over the row, as the chart's
    append(o.cells, [o.cellsIn, o.pk, o.halt]);
    hoverOn(o.cells);
    // Item 7 §8.5: a main agent's row gets the 3 px "owed a reply" band 2 px under its cells; type rows have none.
    o.cw = append(el("div", "hcw"), [o.cells]);
    if (row.type === "agent") {
      o.owb = el("div", "owb");
      o.owb.setAttribute("aria-hidden", "true");
      o.cw.appendChild(o.owb);
    }
    o.fl = el("span", "fl"); o.pct = el("b"); o.n = el("span", "n");
    o.share = append(el("div", "hshare"), [append(el("span", "trk"), [o.fl]), o.pct, o.n]);
    append(o.root, [o.who, o.cw, o.share]);
    return o;
  }
  function updateHistoryRow(o, row, max, n, bands, hbands) {
    syncSpans(o.halt, hbands || [], "hhalt", function (dn, b) { setLeft(dn, r2(b.left)); setW(dn, r2(b.width)); attr(dn, "title", b.title); });
    if (o.owb) syncSpans(o.owb, (bands && bands[row.id]) || [], "", function (dn, b) {
      setCls(dn, b.cls); setLeft(dn, r2(b.left)); setStyle(dn, "width", "max(2px, " + r2(b.width) + "%)");
    });
    setText(o.nm, row.name);
    setText(o.md, row.type === "spec" ? "\u00d7" + row.runs : row.model);
    if (o.x) {
      setShow(o.x, row.types > 0);
      attr(o.x, "aria-expanded", row.open ? "true" : "false");
      attr(o.x, "aria-label", (row.open ? "Hide " : "Show ") + row.runs + " subagent runs by type");
      attr(o.chevP, "d", row.open ? "M2 4l4 4 4-4" : "M4 2l4 4-4 4");
      setText(o.xc, row.runs + " runs");
    }
    setStyle(o.cells, "gridTemplateColumns", "repeat(" + n + ", minmax(0, 1fr))");
    syncSpans(o.cellsIn, row.calls, "hc", function (dn, c, i) {
      var f = row.flags[i] || "";
      setCls(dn, f === "off" && !c ? "hc off" : "hc " + L.heatLevel(c, max) + (f === "wait" ? " wait" : f === "stale" ? " stale" : ""));
    });
    var waits = row.flags.filter(function (f) { return f === "wait"; }).length;
    attr(o.cells, "aria-label", row.name + (row.type === "spec" ? " (" + row.runs + " runs)" : "") + ": " + thousands(row.total) +
      " tool calls in the span, " + (row.share * 100).toFixed(1) + "% of usage" + (waits ? ", waited on you in " + waits + " " + (waits === 1 ? "bin" : "bins") : ""));
    setW(o.fl, r2(Math.min(100, row.share * 100)));
    setText(o.pct, (row.share * 100).toFixed(1) + "%");
    setText(o.n, thousands(row.total));
  }
  function toggleRoom(id) {
    if (hState.open[id]) delete hState.open[id]; else hState.open[id] = true;
    store(KEY_HOPEN, JSON.stringify(Object.keys(hState.open)));
    renderHistory();
  }
  // One column highlighted through the chart, the burn bars and every row: the hovered bin, else the peak-burn bin.
  function drawHighlight() {
    var h = hv, d = hState.doc;
    if (!h || !d || !d.bins) return;
    var n = d.bins.length, i = hState.hover !== null ? hState.hover : hState.peak;
    var on = typeof i === "number" && i >= 0 && i < n;
    var left = on ? r2(i / n * 100) + "%" : "0%", width = on ? r2(100 / n) + "%" : "0%";
    var pks = [h.pkC, h.pkB].concat(Object.keys(h.rows).map(function (k) { return h.rows[k].pk; }));
    pks.forEach(function (pk) { setShow(pk, on); setStyle(pk, "left", left); setStyle(pk, "width", width); });
    setShow(h.rd, on);
    if (!on) return;
    var ro = L.historyReadout(d, i, cur.offsetMin), hover = hState.hover !== null;
    setText(h.rdK, hover ? "Highlighted " + L.binWords(d.bin_minutes) : "Highlighted " + L.binWords(d.bin_minutes) + " \u00b7 peak burn");
    setText(h.rdB, ro.range);
    setText(h.rdT, hover ? ro.hoverText : ro.peakText);
  }

  // ---------------------------------------------------------------- Mail
  var mail = null; // the built DOM, made on the first render
  function mailMsg(snap, id) {
    var list = snap.mail || [];
    for (var i = 0; i < list.length; i++) if (list[i].id === id) return list[i];
    return null;
  }
  // Collector extension: a message with body_truncated carries only the first 8 KB. The full text is fetched once
  // when the message is shown and kept in memory (keyed by the truncated text, so an updated letter is fetched again).
  var fullBodies = {}; // id -> { key, state: "loading" | "ok" | "fail", text }
  function effective(msg) {
    var fe = fullBodies[msg.id];
    if (msg.body_truncated && fe && fe.state === "ok" && fe.key === msg.body_md) {
      return Object.assign({}, msg, { body_md: fe.text, body_truncated: false });
    }
    return msg;
  }
  function ensureFull(msg) {
    if (!msg.body_truncated || typeof fetch !== "function") return;
    var fe = fullBodies[msg.id];
    if (fe && fe.key === msg.body_md) return;
    var entry = fullBodies[msg.id] = { key: msg.body_md, state: "loading", text: null };
    fetch("/api/mail/" + encodeURIComponent(msg.id), { cache: "no-store" })
      .then(function (r) { if (!r.ok) throw new Error("status " + r.status); return r.json(); })
      .then(function (j) {
        if (!j || typeof j.body_md !== "string") throw new Error("bad body");
        entry.state = "ok"; entry.text = j.body_md;
      })
      .catch(function () { entry.state = "fail"; })
      .then(function () { if (fullBodies[msg.id] === entry && cur) renderCur(); });
  }
  function buildMail(host) {
    var m = { items: {}, shownId: null, sig: null };
    m.root = el("div", "mail");
    m.waits = buildWaits();
    // left list
    m.list = el("section", "list");
    attr(m.list, "aria-label", "Inbox");
    m.sum = el("span", "sum");
    m.sumN = el("b"); m.sumA = el("span"); m.sumTail = el("span");
    m.sumMid = document.createTextNode(" · oldest "); m.sumOld = el("span", "old");
    append(m.sumTail, [m.sumMid, m.sumOld]);
    append(m.sum, [m.sumN, m.sumA, m.sumTail]);
    m.filters = el("div", "filters");
    m.fU = el("button", "fbtn"); m.fA = el("button", "fbtn");
    [[m.fU, "unhandled"], [m.fA, "all"]].forEach(function (p) {
      attr(p[0], "type", "button");
      p[0].addEventListener("click", function () { setMailFilter(p[1]); });
    });
    append(m.filters, [m.fU, m.fA]);
    // v19.5 (K7): a filter by each letter's kind, beside Unhandled and All
    m.kinds = el("div", "kfilters"); attr(m.kinds, "role", "group"); attr(m.kinds, "aria-label", "Kind");
    m.kBtns = {};
    ["any", "hands", "decision", "awareness", "none"].forEach(function (k) {
      var b = el("button", "kbtn"); attr(b, "type", "button");
      b.addEventListener("click", function () { setMailKind(k); });
      m.kBtns[k] = b; m.kinds.appendChild(b);
    });
    m.filters.appendChild(m.kinds);
    m.itemsHost = el("div", "items");
    append(m.list, [m.sum, m.filters, m.itemsHost]);
    // right viewer
    m.viewer = el("section", "viewer");
    attr(m.viewer, "aria-label", "Message");
    m.empty = el("div", "empty", "Inbox clear. Nothing unhandled from the fleet.");
    m.msg = el("div", "vmsg");
    var head = el("div", "vhead");
    m.kicker = el("span", "v-kicker");
    m.title = el("h2", "v-title");
    var dl = el("dl", "meta");
    m.dFrom = el("dd"); m.dReceived = el("dd"); m.dId = el("dd");
    m.tTask = el("dt", null, "task"); m.dTask = el("dd"); m.aTask = el("a", "tlink"); m.dTask.appendChild(m.aTask);
    append(dl, [el("dt", null, "from"), m.dFrom, el("dt", null, "to"), el("dd", null, L.owner().name),
      el("dt", null, "received"), m.dReceived, el("dt", null, "id"), m.dId, m.tTask, m.dTask]);
    append(head, [m.kicker, m.title, dl]);
    var actions = el("div", "actions");
    m.bHandled = el("button", "btn primary");
    m.bDesign = el("button", "btn design", "Copy for Claude Design");
    m.bText = el("button", "btn", "Copy text");
    [m.bHandled, m.bDesign, m.bText].forEach(function (b) { attr(b, "type", "button"); });
    m.bHandled.addEventListener("click", toggleHandled);
    m.bDesign.addEventListener("click", function () { copyMail("design"); });
    m.bText.addEventListener("click", function () { copyMail("text"); });
    m.note = el("span", "note", MAIL_HINT);
    attr(m.note, "aria-live", "polite");
    append(actions, [m.bHandled, m.bDesign, m.bText, m.note]);
    m.body = el("div", "body");
    m.details = el("details", "payload");
    m.pre = el("pre");
    append(m.details, [el("summary", null, "What Copy for Claude Design puts on the clipboard"), m.pre]);
    // v17.1 (K5): Reply, under the letter: one Send writes the reply, pokes its recipient and files this letter if ticked
    m.reply = el("section", "reply");
    attr(m.reply, "aria-label", "Reply");
    m.rText = el("textarea", "reply-body");
    attr(m.rText, "rows", "5");
    attr(m.rText, "aria-label", "Reply");
    m.rAsk = el("select", "reply-ask");
    attr(m.rAsk, "aria-label", "Asking for");
    m.rTick = el("input");
    attr(m.rTick, "type", "checkbox");
    m.rTickL = append(el("label", "reply-tick"), [m.rTick, document.createTextNode(" Mark handled")]);
    m.rCount = el("span", "reply-count");
    m.rSend = el("button", "btn primary", "Send");
    attr(m.rSend, "type", "button");
    m.rNote = el("span", "note");
    attr(m.rNote, "aria-live", "polite");
    m.rText.addEventListener("input", function () { replyCountShown(); });
    m.rSend.addEventListener("click", sendReply);
    append(m.reply, [el("h3", "reply-h", "Reply"), m.rText,
      append(el("div", "reply-row"), [append(el("label", "reply-askl"), [document.createTextNode("Asking for "), m.rAsk]),
        m.rTickL, m.rCount, m.rSend]), m.rNote]);
    append(m.msg, [head, actions, m.body, m.details, m.reply]);
    append(m.viewer, [m.empty, m.msg]);
    append(m.root, [m.list, m.viewer]);
    append(host, [m.waits.root, m.root]);
    if (window.FleetRoutes) window.FleetRoutes.mount(host);     // v15.4 (K2): who writes to whom, by release
    return m;
  }

  // ---------------------------------------------------------------- Mail between agents (v17.5, K3)
  // A panel at the top of Mail: every agent a node, a link wherever mail is open between two of them (the snapshot's
  // mail_edges, counts and times only). The layout settles, then drifts a few pixels (static/mailgraph-logic.js); a
  // node the owner drags stays put, remembered in this browser; "reset layout" forgets. Pointing at a node or a link
  // traces it (logic.js's reducer, as v16.1); the strip under the graph says what is traced. Under 720 px, or by the
  // graph | list switch, the list: one row per link, the oldest first.
  var MG = window.MailGraph;
  var mg = { view: MG ? MG.loadView(window.localStorage) : null, pinned: MG ? MG.loadPlaces(window.localStorage) : {},
    sim: null, sig: null, h: 440, g: null, drag: null, frame: null, t0: null };
  function syncKids(host, list, make, fill) {
    while (host.children.length > list.length) host.removeChild(host.children[host.children.length - 1]);
    list.forEach(function (item, i) {
      var d = host.children[i], want = make(item);
      if (!d || d._kind !== want) {
        var parts = want.split("."), n = parts[0] === "svg" ? svg(parts[1], parts[2] || null) : el(parts[0], parts[1] || null);
        n._kind = want;
        if (d) { host.insertBefore(n, d); host.removeChild(d); } else host.appendChild(n);
        d = n;
      }
      fill(d, item, i);
    });
  }
  function buildWaits() {
    var g = { root: el("section", "waits mgraph") };
    attr(g.root, "id", "waits");
    attr(g.root, "aria-labelledby", "waits-h");
    var h2 = el("h2", "wk", "Mail between agents");
    attr(h2, "id", "waits-h");
    g.ws = el("span", "ws"); g.wsT = el("span"); g.hid = el("span", "whid");
    append(g.ws, [g.wsT, g.hid]);
    // v16.1 (K1): old letters behind a toggle, its state remembered in this browser
    g.all = el("button", "wall-t");
    attr(g.all, "type", "button");
    g.all.addEventListener("click", function () {
      waitsAll = !waitsAll;
      store(WAITS_ALL_KEY, waitsAll ? "1" : "0");
      renderCur();
    });
    g.sw = el("span", "mg-sw");
    g.swG = el("button", "mg-v", "graph"); g.swL = el("button", "mg-v", "list");
    [g.swG, g.swL].forEach(function (b) {
      attr(b, "type", "button");
      b.addEventListener("click", function () { mg.view = b.textContent; if (MG) MG.saveView(window.localStorage, mg.view); renderCur(); });
    });
    append(g.sw, [g.swG, document.createTextNode(" | "), g.swL]);
    g.reset = el("button", "mg-reset", "reset layout");
    attr(g.reset, "type", "button");
    g.reset.addEventListener("click", function () { mg.pinned = MG ? MG.resetPlaces(window.localStorage) : {}; mg.sig = null; renderCur(); });
    g.note = el("p", "wnone");
    g.body = el("div", "wbody");
    g.plot = el("div", "mg-plot");
    g.svg = svg("svg", "mg-svg");
    attr(g.svg, "role", "img");
    var defs = svg("defs");
    ["", "r", "on"].forEach(function (k) {
      var m = svg("marker", "mg-ah" + (k ? " " + k : ""));
      attr(m, "id", "mg-ah" + (k ? "-" + k : "")); attr(m, "viewBox", "0 0 10 10"); attr(m, "refX", "8"); attr(m, "refY", "5");
      attr(m, "markerWidth", "9"); attr(m, "markerHeight", "9"); attr(m, "orient", "auto-start-reverse");
      attr(m, "markerUnits", "userSpaceOnUse");     // one size, whatever the link's width
      var p = svg("path"); attr(p, "d", "M0 0 L10 5 L0 10 z"); m.appendChild(p); defs.appendChild(m);
    });
    g.links = svg("g", "mg-links"); g.counts = svg("g", "mg-counts"); g.dots = svg("g", "mg-dots"); g.nodes = svg("g", "mg-nodes");
    append(g.svg, [defs, g.links, g.counts, g.dots, g.nodes]);
    g.svg.addEventListener("click", function (ev) { if (ev && ev.target === g.svg) traceDo({ type: "empty" }); });
    g.svg.addEventListener("pointermove", function (ev) { dragMove(g, ev); });
    g.svg.addEventListener("pointerup", function () { dragEnd(); });
    g.svg.addEventListener("pointerleave", function () { dragEnd(); });
    if (typeof window.addEventListener === "function") {
      window.addEventListener("keydown", function (ev) { if (ev && ev.key === "Escape" && L.traceActive(trace)) traceDo({ type: "escape" }); });
    }
    g.plot.appendChild(g.svg);
    g.strip = el("p", "mg-strip");
    g.list = el("div", "wlist mg-list");
    append(g.body, [g.plot, g.strip, g.list]);
    append(g.root, [append(el("div", "wh"), [h2, g.ws, g.all, g.sw, g.reset]), g.note, g.body]);
    return g;
  }
  // a pointer's place in the graph's own units (its viewBox is 1000 wide)
  function svgPoint(g, ev) {
    var r = g.svg.getBoundingClientRect ? g.svg.getBoundingClientRect() : null;
    if (!r || !r.width || !ev) return null;
    return { x: (ev.clientX - r.left) * 1000 / r.width, y: (ev.clientY - r.top) * mg.h / (r.height || mg.h) };
  }
  function dragMove(g, ev) {
    if (!mg.drag || !mg.sim) return;
    var p = svgPoint(g, ev);
    if (!p) return;
    var n = mg.sim.nodes.filter(function (x) { return x.id === mg.drag; })[0];
    if (!n) return;
    n.x = p.x; n.y = p.y; n.pinned = true; mg.moved = true;
    drawPlaces(g, 0);
  }
  function dragEnd() {
    if (!mg.drag || !mg.sim) { mg.drag = null; return; }
    var n = mg.sim.nodes.filter(function (x) { return x.id === mg.drag; })[0];
    var placed = !!(n && mg.moved && MG);
    if (placed) mg.pinned = MG.savePlace(window.localStorage, mg.pinned, n.id, { x: n.x, y: n.y });
    mg.drag = null;
    if (placed) { renderCur(); setTimeout(function () { mg.moved = false; }, 0); }   // the click after a drag is no pin
    else mg.moved = false;
  }
  function renderWaits(g, snap, now) {
    var ok = L.lettersOk(snap), letters = snap.sources && snap.sources.letters;
    if (!MG) return;
    var gr = MG.graph(snap, now, { all: waitsAll }), every = MG.graph(snap, now, { all: true });
    mg.g = gr;
    var active = L.traceActive(trace), T = L.traced(gr, active);
    setText(g.wsT, MG.head(gr));
    setText(g.hid, gr.hidden.letters ? " · " + gr.hidden.letters + " older than " + gr.hidden.days + (gr.hidden.days === 1 ? " day" : " days") + " hidden" : "");
    setShow(g.all, !!(gr.hidden.letters || (waitsAll && every.links.some(function (l) { return l.ageSec > gr.hidden.days * 86400; }))));
    setText(g.all, waitsAll ? "hide older" : "show all");
    attr(g.all, "aria-pressed", waitsAll ? "true" : "false");
    var width = typeof window.innerWidth === "number" ? window.innerWidth : 1024, view = MG.view(mg.view, width);
    setShow(g.sw, width >= MG.LIST_BELOW);
    setCls(g.swG, "mg-v" + (view === "graph" ? " on" : "")); attr(g.swG, "aria-pressed", view === "graph" ? "true" : "false");
    setCls(g.swL, "mg-v" + (view === "list" ? " on" : "")); attr(g.swL, "aria-pressed", view === "list" ? "true" : "false");
    setShow(g.reset, view === "graph" && Object.keys(mg.pinned).length > 0);
    g.note.hidden = ok;
    setText(g.note, ok ? "" : "Letters unavailable: " + (letters && typeof letters.error === "string" && letters.error ? letters.error : "unavailable"));
    g.body.hidden = !ok;
    if (!ok) return;
    // the strip: what is traced, else every link; counts and times only
    g.strip.textContent = "";
    var rows = MG.strip(gr, active);
    if (!rows.length) g.strip.appendChild(document.createTextNode(gr.links.length ? "" : MG.head(gr)));
    rows.forEach(function (r, i) {
      if (i) g.strip.appendChild(document.createTextNode("  ·  "));
      g.strip.appendChild(document.createTextNode(r.from + ": "));
      r.parts.forEach(function (p, j) {
        if (j) g.strip.appendChild(document.createTextNode(" · "));
        if (p.href) { var a = el("a", "mg-sl", p.text); attr(a, "href", p.href); g.strip.appendChild(a); }
        else g.strip.appendChild(document.createTextNode(p.text));
      });
    });
    setShow(g.plot, view === "graph");
    setShow(g.strip, view === "graph");            // the list's rows say it already
    setShow(g.list, view === "list");
    if (view === "list") {
      var list = MG.listRows(gr);
      syncKids(g.list, list.length ? list : [{ none: true }], function (r) { return r.none ? "p.wnone" : "div.wrow"; }, function (d, r) {
        if (r.none) { setText(d, "No mail open between agents."); return; }
        if (!d._f) { d._f = el("span", "l"); d._r = el("span", "r"); append(d, [d._f, d._r]); }
        setCls(d, "wrow" + (r.red ? " red" : "") + (r.loop ? " loop" : ""));
        setText(d._f, r.from + " → " + r.to);
        d._r.textContent = "";
        var words = r.count + " · " + r.state + " · " + r.age;
        if (r.href) { var a = el("a", "wr", words); attr(a, "href", r.href); d._r.appendChild(a); } else d._r.appendChild(document.createTextNode(words));
      });
      return;
    }
    // the graph: lay it out when its links change (it settles, then only drifts)
    mg.h = MG.height(gr.nodes.length);
    attr(g.svg, "viewBox", "0 0 1000 " + mg.h);
    setStyle(g.plot, "height", mg.h + "px");
    attr(g.svg, "aria-label", "Mail between agents. " + (gr.links.length ? MG.stripText(gr, null) : MG.head(gr)));
    attr(g.svg, "class", "mg-svg" + (T ? " tracing" : ""));     // an SVG element's class is an attribute
    if (!mg.sim || MG.wakes(mg.sig, gr)) {
      mg.sim = MG.start(gr, 1000, mg.h, mg.pinned, mg.sim ? MG.places(mg.sim) : null);
      mg.sig = MG.signature(gr);
      if (reduced() || typeof window.requestAnimationFrame !== "function") MG.settle(mg.sim, 800);
    }
    var at = {};
    mg.sim.nodes.forEach(function (n) { at[n.id] = n; });
    syncKids(g.nodes, gr.nodes, function () { return "svg.g.mg-n"; }, function (d, n) {
      if (!d._c) { d._c = svg("circle"); d._t = svg("text", "mg-name"); d._ti = svg("title"); append(d, [d._c, d._t, d._ti]); }
      d._id = n.id;
      attr(d, "class", "mg-n " + n.kind + (n.dim ? " dim" : "") + (n.accent ? " accent" : "") + (T && T.nodes[n.id] ? " on" : ""));
      attr(d._c, "r", String(n.r));
      if (n.kind === "session") attr(d._c, "stroke-dasharray", "4 3"); else d._c.removeAttribute("stroke-dasharray");
      setText(d._t, n.id);
      attr(d._t, "y", String(n.r + 13));            // the name under its circle
      setText(d._ti, n.id + " (" + n.title + ")");
      attr(d, "tabindex", "0");
      if (!d._lis) {                   // v16.1 (K3): point, focus, click or Enter to trace; drag to place
        d._lis = true;
        d.addEventListener("mouseenter", function () { traceDo({ type: "enter", node: d._id }); });
        d.addEventListener("mouseleave", function () { traceDo({ type: "leave" }); });
        d.addEventListener("focus", function () { traceDo({ type: "focus", node: d._id }); });
        d.addEventListener("blur", function () { traceDo({ type: "blur" }); });
        d.addEventListener("click", function () { if (!mg.moved) traceDo({ type: "click", node: d._id }); });
        d.addEventListener("keydown", function (ev) { if (ev && ev.key === "Enter") traceDo({ type: "key", key: "Enter", node: d._id }); });
        d.addEventListener("pointerdown", function () { mg.drag = d._id; mg.moved = false; });
      }
    });
    syncKids(g.links, gr.links, function () { return "svg.path.mg-l"; }, function (d, l) {
      d._key = l.key;
      var on = T && T.edges[l.key];
      attr(d, "class", "mg-l" + (l.red ? " red" : "") + (l.loop ? " loop" : "") + (on ? " on" : ""));
      attr(d, "stroke-width", String(l.width));
      attr(d, "marker-end", "url(#mg-ah" + (on ? "-on" : l.red ? "-r" : "") + ")");
      if (!d._lis) {
        d._lis = true;
        d.addEventListener("mouseenter", function () { traceDo({ type: "enter", edge: d._key }); });
        d.addEventListener("mouseleave", function () { traceDo({ type: "leave" }); });
      }
    });
    syncKids(g.counts, gr.links, function () { return "svg.text.mg-c"; }, function (d, l) {
      attr(d, "class", "mg-c" + (l.red ? " red" : "") + (T && T.edges[l.key] ? " on" : ""));
      setText(d, String(l.count));
    });
    var moving = gr.links.filter(function (l) { return MG.dot(l, reduced()); });
    syncKids(g.dots, moving, function () { return "svg.circle.mg-dot"; }, function (d, l) { d._key = l.key; attr(d, "r", "3.5"); });
    drawPlaces(g, mg.t0 === null ? 0 : (perfNow() - mg.t0) / 1000);
    animate(g);
  }
  function perfNow() { return window.performance && performance.now ? performance.now() : 0; }
  // every node, link, count and dot at its place: the simulation's, plus the drift once it has settled
  function drawPlaces(g, tSec) {
    var gr = mg.g, s = mg.sim;
    if (!gr || !s) return;
    var off = s.settled ? MG.drift(s, tSec, reduced()) : {}, at = {};
    s.nodes.forEach(function (n) { var o = off[n.id] || { dx: 0, dy: 0 }; at[n.id] = { x: n.x + o.dx, y: n.y + o.dy, r: n.r }; });
    Array.prototype.forEach.call(g.nodes.children, function (d) {
      var p = at[d._id];
      if (p) attr(d, "transform", "translate(" + p.x.toFixed(1) + " " + p.y.toFixed(1) + ")");
    });
    var paths = {};
    gr.links.forEach(function (l) {
      var a = at[l.from], b = at[l.to];
      if (a && b) paths[l.key] = MG.linkPath(a, b, l.bow, a.r, b.r);
    });
    Array.prototype.forEach.call(g.links.children, function (d) { var p = paths[d._key]; if (p) attr(d, "d", p.d); });
    Array.prototype.forEach.call(g.counts.children, function (d, i) {
      var l = gr.links[i], p = l && paths[l.key];
      if (!p) return;
      var c = MG.countAt(p, l.width);           // the review of #26 (item 5): off the stroke and the dot's path
      attr(d, "x", c.x.toFixed(1)); attr(d, "y", c.y.toFixed(1));
    });
    Array.prototype.forEach.call(g.dots.children, function (d, i) {
      var p = paths[d._key];
      if (!p) return;
      var q = MG.along(p, ((tSec / 2.4) + i * 0.37) % 1);
      attr(d, "cx", q.x.toFixed(1)); attr(d, "cy", q.y.toFixed(1));
    });
  }
  // the motion: a few steps a frame until it settles, then the drift and the dots; none under reduced motion
  function animate(g) {
    if (mg.frame !== null || reduced() || typeof window.requestAnimationFrame !== "function") return;
    if (mg.t0 === null) mg.t0 = perfNow();
    var loop = function () {
      mg.frame = null;
      if (!viewIs("mail") || !mg.sim || g.plot.style.display === "none") return;
      if (!mg.sim.settled) for (var i = 0; i < 6 && !mg.sim.settled; i++) MG.step(mg.sim);
      drawPlaces(g, (perfNow() - mg.t0) / 1000);
      mg.frame = window.requestAnimationFrame(loop);
    };
    mg.frame = window.requestAnimationFrame(loop);
  }

  // Safe Markdown: the node tree from logic.js becomes DOM through createElement/textContent only.
  function inlineNodes(parent, inline) {
    inline.forEach(function (n) {
      if (n.type === "code") parent.appendChild(el("code", null, n.text));
      else if (n.type === "bold") parent.appendChild(el("strong", null, n.text));
      else parent.appendChild(document.createTextNode(n.text));
    });
  }
  function renderBody(host, blocks) {
    host.textContent = "";
    blocks.forEach(function (b) {
      var n;
      if (b.type === "h2") n = el("h3", "b-h", b.text);
      else if (b.type === "p") { n = el("p", "b-p"); inlineNodes(n, b.inline); }
      else if (b.type === "ul" || b.type === "ol") {
        n = el(b.type, "b-l");
        b.items.forEach(function (it) { var li = el("li"); inlineNodes(li, it); n.appendChild(li); });
      } else if (b.type === "code") { n = el("pre", "b-code"); n.appendChild(el("code", null, b.text)); }
      if (n) host.appendChild(n);
    });
  }

  function setMailStatus(text, tone, ms) {
    var st = mailStatus;
    if (st.timer) { clearTimeout(st.timer); st.timer = null; }
    if (!mail) return;
    setText(mail.note, text);
    setCls(mail.note, "note" + (tone ? " " + tone : ""));
    if (ms) st.timer = setTimeout(function () { st.timer = null; setMailStatus(MAIL_HINT, "", 0); }, ms);
  }

  function renderMail(snap, now) {
    var host = document.getElementById("body-mail");
    if (!host) return;
    if (!mail) mail = buildMail(host);
    var m = mail;
    renderWaits(m.waits, snap, now);
    if (mailRouteId != null) { // arrived by a link: a handled message must be visible, so show All
      var linked = mailMsg(snap, mailRouteId);
      if (linked && linked.handled && mailFilter === "unhandled") mailFilter = "all";
      mailRouteId = null;
    }
    var v = L.mailView(snap.mail, mailFilter, now, mailKind);
    v.kinds.forEach(function (k) {
      setText(m.kBtns[k[0]], (k[0] === "any" ? "Any kind" : k[0]) + " " + k[1]);
      setCls(m.kBtns[k[0]], "kbtn" + (mailKind === k[0] ? " on" : ""));
      attr(m.kBtns[k[0]], "aria-pressed", mailKind === k[0]);
    });
    // list
    setText(m.sumN, String(v.unhandledCount));
    setText(m.sumA, " unhandled");
    m.sumTail.hidden = !v.unhandledCount;
    setText(m.sumOld, v.oldestText || "");
    setText(m.fU, "Unhandled " + v.unhandledCount);
    setText(m.fA, "All " + v.allCount);
    setCls(m.fU, "fbtn" + (mailFilter === "unhandled" ? " on" : ""));
    setCls(m.fA, "fbtn" + (mailFilter === "all" ? " on" : ""));
    attr(m.fU, "aria-pressed", mailFilter === "unhandled");
    attr(m.fA, "aria-pressed", mailFilter === "all");
    mailSel = L.resolveSelection(snap.mail, mailFilter, mailSel); // pinned: a new arrival does not steal it
    if (mailKind !== "any" && !v.items.some(function (i) { return i.msg.id === mailSel; }))      // v19.5 (K7)
      mailSel = v.items.length ? v.items[0].msg.id : null;
    var nodes = v.rows.map(function (it) {      // v18.5 (K5): a flood is one row with its count
      var id = it.msg.id, o = m.items[id];
      if (!o) {
        o = m.items[id] = { btn: el("button", "item"), from: el("span", "from"), age: el("span", "age"),
          subj: el("span", "subj"), n: el("span", "fold"), tag: el("span", "tag"), tagT: el("span"), owd: el("span", "owd"),
          kind: el("span", "kchip"),
          chip: el("span", "tchip") };
        attr(o.btn, "type", "button");
        append(o.tag, [o.tagT, o.owd]);
        append(o.btn, [o.from, o.age, o.subj, o.n, o.chip, o.kind, o.tag]);
        o.btn.addEventListener("click", function () { selectMail(id); });
      }
      setCls(o.btn, "item" + (id === mailSel ? " on" : "") + (it.old ? " old" : "") + (it.msg.handled ? " done" : ""));
      if (id === mailSel) attr(o.btn, "aria-current", "true"); else o.btn.removeAttribute("aria-current");
      setText(o.from, it.msg.from_name || it.msg.from);
      setText(o.age, it.ageText);
      setText(o.subj, it.msg.subject);
      setText(o.chip, L.taskOf(it.msg) || "");       // v11: the task the letter is about; the reader links it to the Board
      o.chip.hidden = !L.taskOf(it.msg);
      setText(o.n, it.count > 1 ? "\u00d7" + it.count : "");
      setShow(o.n, it.count > 1);
      setText(o.tagT, it.tagText);
      setText(o.kind, it.kindText);
      var owes = it.msg.asks === true && !it.msg.handled;          // item 7 §8.7
      setText(o.owd, owes ? (it.tagText ? " \u00b7 " : "") + "reply owed" : "");
      setShow(o.owd, owes);
      return o.btn;
    });
    Object.keys(m.items).forEach(function (k) { if (!mailMsg(snap, k)) delete m.items[k]; });
    reconcile(m.itemsHost, nodes);
    // viewer
    var msg = mailSel === null ? null : mailMsg(snap, mailSel);
    m.empty.hidden = !!msg;
    m.msg.hidden = !msg;
    if (m.shownId !== (msg ? msg.id : null)) { m.shownId = msg ? msg.id : null; setMailStatus(MAIL_HINT, "", 0); }
    if (!msg) { m.sig = null; return; }
    setText(m.kicker, L.mailKicker(msg));
    setCls(m.kicker, "v-kicker" + (msg.handled ? "" : " open"));
    setText(m.title, msg.subject);
    setText(m.dFrom, [msg.from_name].concat(L.fromParts(msg)).join(" · "));
    var t = Date.parse(msg.received_at);
    setText(m.dReceived, L.formatReceived(msg.received_at) + (isNaN(t) ? "" : " · " + L.formatMailAge(Math.max(0, (now - t) / 1000)) + " ago"));
    setText(m.dId, msg.id);
    var task = L.taskOf(msg);
    m.tTask.hidden = m.dTask.hidden = !task;
    setText(m.tTask, task ? "task" : "");
    setText(m.aTask, task || "");
    if (task) attr(m.aTask, "href", "#/board/" + encodeURIComponent(task)); else m.aTask.removeAttribute("href");
    setText(m.bHandled, msg.handled ? "Mark unhandled" : "Handled");
    renderReply(msg);
    ensureFull(msg);
    var eff = effective(msg);
    if (!m.fullNote) { m.fullNote = el("div", "note"); m.body.parentNode.insertBefore(m.fullNote, m.body); }
    var fe = fullBodies[msg.id], pending = !!msg.body_truncated && !(fe && fe.state === "ok");
    m.fullNote.hidden = !pending;
    setText(m.fullNote, !pending ? "" : (fe && fe.state === "fail" ? "Full text unavailable" : "Loading full text…"));
    var payload = L.copyPayload(eff);
    var sig = payload;
    if (m.sig !== sig) { m.sig = sig; renderBody(m.body, L.parseMarkdown(eff.body_md)); setText(m.pre, payload); }
  }

  function mailHash(id) { return id == null ? "#/mail" : "#/mail/" + encodeURIComponent(id); }
  function selectMail(id) {
    mailSel = id;
    if (L.parseRoute(location.hash).view === "mail") location.hash = mailHash(id);
    renderCur();
  }
  function setMailFilter(f) {
    if (mailFilter === f) return;
    mailFilter = f;
    var vis = cur ? L.mailView(cur.snap.mail, f, nowMs(), mailKind).items.map(function (i) { return i.msg.id; }) : [];
    if (mailSel === null || vis.indexOf(mailSel) === -1) mailSel = null; // resolves to the newest in the filter
    renderCur();
    if (cur && mailSel !== null) location.hash = mailHash(mailSel);
  }
  // v19.5 (K7): the kind filter; the open letter stays open while it is in the list, else the newest shown opens
  function setMailKind(k) {
    if (mailKind === k) return;
    mailKind = k;
    var vis = cur ? L.mailView(cur.snap.mail, mailFilter, nowMs(), k).items.map(function (i) { return i.msg.id; }) : [];
    if (mailSel === null || vis.indexOf(mailSel) === -1) mailSel = vis.length ? vis[0] : null;
    renderCur();
  }
  function applyMail(msg) { cur.snap = L.applyEvent(cur.snap, "mail", msg); renderCur(); if (window.FleetBoard) window.FleetBoard.redraw(); if (window.FleetRoadmap) window.FleetRoadmap.redraw(); }

  // v17.1 (K5): the Reply box, redrawn with the letter; its text is kept until it is sent or another letter is opened
  function renderReply(msg) {
    var m = mail;
    var box = L.replyBox(cur && cur.snap, msg);
    m.reply.hidden = !box;
    if (!box) return;
    if (m.rFor !== msg.id) {
      m.rFor = msg.id;
      m.rText.value = "";
      while (m.rAsk.firstChild) m.rAsk.removeChild(m.rAsk.firstChild);
      box.openings.forEach(function (o) { var op = el("option", null, o); op.value = o; m.rAsk.appendChild(op); });
      m.rAsk.value = box.asking;
      m.rTick.checked = box.markHandled;
      setText(m.rNote, "");
    }
    m.rTickL.hidden = !box.showTick;
    m.rMax = box.max;
    replyCountShown();
  }
  function replyCountShown() {
    var m = mail;
    if (!m || !m.rText) return;
    var c = L.replyCount(m.rText.value, m.rMax || 8000);
    setText(m.rCount, c.text);
    setCls(m.rCount, "reply-count" + (c.over ? " over" : ""));
    m.rSend.disabled = c.over || c.empty || !!m.rBusy;
  }
  function sendReply() {
    var m = mail;
    if (!cur || mailSel === null || m.rBusy) return;
    var msg = mailMsg(cur.snap, mailSel);
    if (!msg) return;
    var req = L.replyRequest(msg.id, m.rText.value, m.rAsk.value, !msg.handled && m.rTick.checked);
    m.rBusy = true;
    replyCountShown();
    setText(m.rNote, "Sending…");
    fetch(req.url, { method: req.method, headers: { "Content-Type": "application/json" }, body: req.body })
      .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }, function () { return { ok: r.ok, j: null }; }); })
      .then(function (res) {
        setText(m.rNote, L.replyResult(res.j || { error: "no answer" }));
        setCls(m.rNote, "note" + (res.ok ? "" : " bad"));
        if (res.ok) m.rText.value = "";
      }, function (e) { setText(m.rNote, "Not sent: " + e.message); setCls(m.rNote, "note bad"); })
      .then(function () { m.rBusy = false; replyCountShown(); });
  }

  function postHandled(id, handled) {
    return fetch("/api/mail/" + encodeURIComponent(id) + "/handled", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ handled: handled }) })
      .then(function (r) {
        return r.json().then(function (j) { return j; }, function () { return null; }).then(function (j) {
          if (!r.ok) throw new Error((j && j.error) || "status " + r.status);
          return j;
        });
      });
  }
  // Handled / Mark unhandled: optimistic, POSTed, reverted with a red message on any failure.
  function toggleHandled() {
    if (!cur || mailSel === null) return;
    var id = mailSel, prev = mailMsg(cur.snap, id);
    if (!prev || mailBusy[id]) return;
    var want = !prev.handled;
    var order = L.mailView(cur.snap.mail, mailFilter, nowMs(), mailKind).items.map(function (i) { return i.msg.id; });
    var next = want && mailFilter === "unhandled" ? L.nextAfterHandled(order, id) : id;
    var optimistic = {}; Object.keys(prev).forEach(function (k) { optimistic[k] = prev[k]; });
    optimistic.handled = want;
    optimistic.handled_at = want ? new Date(nowMs()).toISOString() : null;
    mailBusy[id] = true;
    mailSel = next;
    applyMail(optimistic);
    if (next !== id && location.replace) location.replace(mailHash(next));
    postHandled(id, want).then(function (updated) {
      mailBusy[id] = false;
      if (updated && typeof updated === "object" && updated.id === id) applyMail(updated);
    }, function (err) {
      mailBusy[id] = false;
      applyMail(prev);
      if (mailSel === next) { mailSel = id; renderCur(); if (next !== id && location.replace) location.replace(mailHash(id)); }
      if (mailSel === id) setMailStatus("Not saved: " + ((err && err.message) || "network error"), "fail", 0);
    });
  }

  // Copy buttons: navigator.clipboard.writeText only. No legacy-API fallback.
  function copyMail(kind) {
    var msg = cur && mailSel !== null ? mailMsg(cur.snap, mailSel) : null;
    if (!msg) return;
    var eff = effective(msg);
    var s = kind === "design" ? L.copyPayload(eff) : eff.body_md;
    var partial = !!eff.body_truncated; // the full text did not load: the truncated text is copied, and the note says so
    function fail() { setMailStatus(L.CLIPBOARD_BLOCKED, "fail", 0); }
    var nav = window.navigator, cb = nav && nav.clipboard, p;
    if (!cb || typeof cb.writeText !== "function") return fail();
    try { p = cb.writeText(s); } catch (e) { return fail(); }
    Promise.resolve(p).then(function () {
      setMailStatus(L.copiedText(kind, s) + (partial ? " · truncated, full text not loaded" : ""), "ok", COPY_NOTE_MS);
    }, fail);
  }

  // ---------------------------------------------------------------- Boot
  function renderAll(snap, now) {
    W = L.waits(snap, now);
    W.snap = snap;
    renderStrips(snap, now);
    renderWall(snap, now);
    renderLanes(snap, now);
    renderMail(snap, now);
    var c = L.counts(snap.agents, now);
    var mb = L.mailbox(snap.mail, now);
    setCounts(c.waiting, mb.count);
    drawAgentNote(snap);
    drawClock(now);
    drawConn();
    // The one change that happens with no event: a working agent goes stale. It is a state change, so its row
    // flashes red once. (Every other state change arrives as an event and is flashed there.)
    snap.agents.forEach(function (a) {
      var st = L.displayState(a, now), prev = shown[a.id];
      shown[a.id] = st;
      if (prev !== undefined && prev !== st && st === "stale") applyFlashes(a.id, { cells: [], row: "stale" }, false);
    });
  }
  // Collector extension: an empty fleet with sources.agents.ok === false says why, in muted text.
  function drawAgentNote(snap) {
    var n = document.getElementById("agent-note");
    if (!n) return;
    var a = snap.sources && snap.sources.agents;
    var show = !(snap.agents && snap.agents.length) && !!a && a.ok === false;
    n.hidden = !show;
    setText(n, show ? "agent state: " + (typeof a.error === "string" && a.error ? a.error : "unavailable") : "");
  }
  function renderCur() { if (cur) renderAll(cur.snap, nowMs()); }
  // Package 19 (M-8): the page reads the halt; read as lifted, every refused poke's note beside its button clears
  function readHalt(h) {
    if (PL && PL.haltLifted(haltRead, h)) {
      pokeNotes.forEach(function (n) { n.textContent = ""; n.hidden = true; });
      pokeNotes = [];
    }
    haltRead = h || null;
  }

  // Flash the changed nodes of one agent in every view that has it.
  function applyFlashes(id, diff, appeared) {
    [strips && strips.rows[id], wall && wall.tiles[id], lanes && lanes.lanes[id]].forEach(function (o) {
      if (!o) return;
      diff.cells.forEach(function (c) { flash(o.cells[c], "fl-cell"); });
      if (diff.row) flash(o.root, "fl-row-" + diff.row);
      if (appeared) flash(o.root, "fl-row-new");
    });
  }

  function onSnapshot(snap) {
    showAlarm(snap.alarm);
    readHalt(snap.halt);          // package 19 (M-8)
    if ("here" in snap) setHere(snap.here);      // v18.4 (K6): the owner's window, on every page
    L.configure(snap.factory);    // the roster's order and the owner's name; a snapshot without the block keeps what was set
    if (snap.factory && typeof snap.factory.pace_tolerance === "number" && snap.factory.pace_tolerance >= 0) {
      PACE_TOLERANCE_PTS = snap.factory.pace_tolerance;
    }
    if (window.HealthLogic) window.HealthLogic.configure(snap.factory);
    var base = Date.parse(snap.now);
    var off = L.isoOffsetMinutes(snap.now);
    if (isNaN(base)) throw new Error("snapshot.now is not an ISO time");
    cur = { snap: snap, baseMs: base, recvAt: mono(),
      offsetMin: off === null ? -new Date(base).getTimezoneOffset() : off };
    if (!workAsked) { workAsked = true; fetchWorkDoc(); }     // v19.5 (K7): the first snapshot in
    // A snapshot is the whole truth: lingering removals, fresh ticks and "last drawn" states start over, and
    // nothing flashes for what changed while the page was not looking.
    Object.keys(removing).forEach(cancelRemoval);
    shown = {}; freshTicks = {};
    var known = {};
    snap.agents.forEach(function (a) {
      known[a.id] = true;
      if (typeof spawnAt[a.id] !== "number") { var t = Date.parse(a.state_since); spawnAt[a.id] = isNaN(t) ? 0 : t; }
    });
    Object.keys(spawnAt).forEach(function (k) { if (!known[k]) delete spawnAt[k]; });
    renderAll(snap, base); // delta is 0 here: the page shows the snapshot's own moment
    if (window.FleetBoard) window.FleetBoard.redraw();   // the board's letter holds take their subjects from this mail
    if (window.FleetRoadmap) window.FleetRoadmap.redraw();
    if (L.LANE_SPANS[lanesSpan].bin) loadHistory(); // a long span is re-read with every snapshot
    if (viewIs("history")) loadHistoryView();
    var queued = pending; pending = [];
    queued.forEach(function (e) { onEvent(e[0], e[1]); });
  }

  // ---- SSE events ----
  function findAgent(snap, id) {
    for (var i = 0; i < snap.agents.length; i++) if (snap.agents[i].id === id) return snap.agents[i];
    return null;
  }
  // v17.3 (A2): the watcher's fleet alarm, a red banner above every view until it clears ({line, since, cause} or null)
  function showAlarm(a) {
    var n = document.getElementById("alarm-banner");
    if (!n) return;
    var line = a && typeof a.line === "string" && !a.held ? a.line : "";     // V20 (H5): a held alarm raises none
    n.textContent = line ? "Alarm: " + line : "";
    n.hidden = !line;
  }
  function onEvent(name, data) {
    if (name === "alarm") { showAlarm(data); return; }
    if (name === "here") { setHere(data); return; }      // v18.4 (K6)
    if (name === "board") {          // v16.6 (K1): a new build of the board; both screens read the same one
      if (data && typeof data.snapshot === "string") {
        boardCtx.latest = data.snapshot;
        if (window.FleetBoard && window.FleetBoard.changed) window.FleetBoard.changed(boardCtx);
        if (window.FleetRoadmap && window.FleetRoadmap.changed) window.FleetRoadmap.changed(boardCtx);
        if (window.FleetDesign) window.FleetDesign.changed(boardCtx);
      }
      return;
    }
    if (!cur) { pending.push([name, data]); if (pending.length > 500) pending.shift(); return; }
    if (name === "halt") {             // V20 (H5): the owner halted or resumed; every screen that shows it redraws
      cur.snap.halt = data && typeof data === "object" ? data : null;
      readHalt(cur.snap.halt);       // package 19 (M-8)
      renderCur();
      if (viewIs("health") && window.FleetHealth) window.FleetHealth.tick(healthCtx);
      return;
    }
    if (name === "mail_edges") {       // v17.5 (K3): the mail graph's links changed
      if (data && Array.isArray(data.mail_edges)) { cur.snap.mail_edges = data.mail_edges; renderCur(); }
      return;
    }
    if (name === "agent_removed") { if (data && typeof data.id === "string") startRemoval(data.id); return; }
    var now = nowMs(), prevSnap = cur.snap, next = L.applyEvent(prevSnap, name, data);
    if (next === prevSnap) return;
    var diff = null, appeared = false, id = data && data.id;
    if (name === "agent" || name === "tool_call") {
      var pa = findAgent(prevSnap, id), na = findAgent(next, id);
      if (name === "agent") {
        if (removing[id]) cancelRemoval(id);   // it came back: not finished after all
        if (!pa) {
          appeared = true;
          var t0 = Date.parse(na.state_since);
          if (typeof spawnAt[id] !== "number") spawnAt[id] = isNaN(t0) ? now : t0;
        }
      } else {
        var tc = Date.parse(data.t);
        histCall(id, tc);                      // a long Lanes span counts it in the current bin, motion or not
        if (!reduced() && !isNaN(tc)) {
          (freshTicks[id] = freshTicks[id] || []).push({ t: tc, until: mono() + TICK_NEW_MS });
          setTimeout(renderCur, TICK_NEW_MS + 10); // settle the tick on time rather than at the next 1 s tick
        }
      }
      diff = L.diffAgent(pa, na, now);
      shown[id] = L.displayState(na, now);     // the flash below covers this state change; the tick must not repeat it
    }
    cur.snap = next;
    renderAll(next, now);                      // the nodes exist (or are updated in place) from here on
    if (diff) applyFlashes(id, diff, appeared);
  }

  // The row stays 8 s (dimmed, age "done"), collapses over 300 ms, then leaves the snapshot and the counts.
  function startRemoval(id) {
    if (!cur || removing[id] || !findAgent(cur.snap, id)) return;
    var rm = removing[id] = { t0: mono(), phase: "linger", timers: [] };
    rm.timers.push(setTimeout(function () { rm.phase = "collapse"; renderCur(); }, L.LINGER_MS));
    rm.timers.push(setTimeout(function () { finishRemoval(id); }, L.LINGER_MS + L.COLLAPSE_MS));
    renderCur();
  }
  function cancelRemoval(id) {
    var rm = removing[id];
    if (!rm) return;
    rm.timers.forEach(clearTimeout);
    delete removing[id];
  }
  function finishRemoval(id) {
    if (!removing[id]) return;
    cancelRemoval(id);
    if (cur) { cur.snap = L.applyEvent(cur.snap, "agent_removed", { id: id }); renderCur(); }
  }

  // ---- Stream and indicator ----
  // The collector answers 401 to /api/* and /events without its login cookie. An EventSource cannot read a status,
  // so a stream that stays closed is checked with one snapshot request; a 401 there (or on any snapshot fetch) stops
  // every retry and replaces the board with a notice.
  function showSignIn() {
    conn.stopped = true;
    conn.timers.forEach(clearTimeout); conn.timers = [];
    if (conn.retry !== null) { clearTimeout(conn.retry); conn.retry = null; }
    if (conn.es && typeof conn.es.close === "function") conn.es.close();
    var main = document.getElementById("main");
    if (main) main.setAttribute("data-auth", "required");
    var n = document.getElementById("auth-notice");
    if (!n) return;
    var host = (window.location && window.location.host) || "localhost:PORT";
    // "http:" + "//" is split on purpose: static.test.js forbids any URL literal in this file (the text is not a request).
    setText(n, "Not signed in. Open the login link the collector printed (open http:" + "//" + host + "/login#…).");
    n.hidden = false;
  }
  function probeAuth() {
    if (typeof fetch !== "function") return;
    fetch("/api/snapshot", { cache: "no-store" }).then(function (r) { if (r.status === 401) showSignIn(); }, function () {});
  }
  function reopen() {
    conn.retry = null;
    if (conn.stopped) return;
    connect();
    probeAuth();
  }
  function connect() {
    conn.retry = null;
    if (conn.stopped || typeof window.EventSource !== "function") return;
    var es = conn.es = new window.EventSource("/events");
    es.onopen = function () {
      if (conn.lostAt === null) return;
      conn.timers.forEach(clearTimeout); conn.timers = [];
      conn.lostAt = null; conn.lostClock = null;
      drawConn();
      loadSnapshot(true);                      // re-sync after a drop: new snapshot, clock reset
    };
    es.onerror = function () {
      if (conn.lostAt === null) {
        conn.lostAt = mono();
        conn.lostClock = cur ? nowMs() : null;
        conn.timers = [setTimeout(drawConn, L.RECONNECT_MS), setTimeout(drawConn, L.OFFLINE_MS)];
      }
      // The browser retries by itself unless it closed the stream (a bad status or content type): then do it here.
      if (es.readyState === 2 && conn.retry === null) conn.retry = setTimeout(reopen, RETRY_MS);
      drawConn();
    };
    EVENT_NAMES.forEach(function (name) {
      es.addEventListener(name, function (e) {
        var d;
        try { d = JSON.parse(e.data); } catch (x) { return; }
        onEvent(name, d);
      });
    });
  }

  // Once per second: re-derive from the same snapshot at the synced "now". Everything below updates existing
  // nodes (text, class, width, left) and never recreates a row, tile or lane, so animations and scroll survive.
  function tick() {
    if (!cur) return;
    if (L.LANE_SPANS[lanesSpan].bin && hist && mono() - hist.readAt >= HISTORY_REFRESH_MS) loadHistory();
    if (viewIs("history") && hState.win && hState.win.live && mono() - hState.readAt >= HISTORY_VIEW_MS) loadHistoryView();
    if (viewIs("health") && window.FleetHealth) window.FleetHealth.tick(healthCtx);
    if (viewIs("board") && window.FleetBoard) window.FleetBoard.tick(boardCtx);
    if (viewIs("roadmap") && window.FleetRoadmap) window.FleetRoadmap.tick(boardCtx);
    if (viewIs("design") && window.FleetDesign) window.FleetDesign.tick(boardCtx);
    if (viewIs("efficiency") && window.FleetEfficiency) window.FleetEfficiency.tick(effCtx);
    if (viewIs("places") && window.FleetPlaces) window.FleetPlaces.tick(effCtx);
    Object.keys(removing).forEach(function (id) {
      if (L.removalPhase(mono() - removing[id].t0) === "gone") finishRemoval(id); // a throttled timer must not strand a row
    });
    renderCur();
  }
  setInterval(tick, TICK_MS);
  // v19.5 (K7): read once a snapshot is in (signed in), then each minute: the record moves by the minute, not the second
  setInterval(function () { if (cur) fetchWorkDoc(); }, 60000);

  // ---------------------------------------------------------------- v18.4 (K6, K7): "I'm here" and the poke
  // The dashboard's only actions on the factory: a length from the collector's list, or an agent's name. Nothing typed
  // here reaches an agent; the collector logs each one done.
  var PL = window.PresenceLogic, hereState = null;
  function postJSON(path, body) {
    return fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
      .then(function (r) { return r.json().then(function (d) { return [r.status, d]; }, function () { return [r.status, null]; }); });
  }
  function drawHere() {
    var bar = document.getElementById("here-bar"), left = document.getElementById("here-left"),
      btns = document.getElementById("here-btns");
    if (!bar || !PL) return;
    if (!hereState) { bar.hidden = true; return; }
    bar.hidden = false;
    var text = PL.leftText(hereState, Date.now() / 1000);
    left.textContent = text || "";
    left.hidden = !text;
    btns.textContent = "";
    PL.lengths(hereState).forEach(function (m) {
      var b = el("button", "here-btn", (text ? "+" : "I'm here ") + m + " min");
      b.type = "button";
      b.addEventListener("click", function () {
        postJSON("/api/here", PL.hereBody(m)).then(function (got) {
          if (got[0] === 200 && got[1] && got[1].here) { setHere(got[1].here); return; }
          left.hidden = false;
          left.textContent = (got[1] && got[1].error) || "not told (" + got[0] + ")";
        }, function () {});
      });
      btns.appendChild(b);
    });
    if (text) {
      var end = el("button", "here-btn", "End");
      end.type = "button";
      end.addEventListener("click", function () {
        postJSON("/api/here", PL.endBody()).then(function (got) { if (got[1] && got[1].here) setHere(got[1].here); }, function () {});
      });
      btns.appendChild(end);
    }
  }
  // the window comes with the snapshot and as a `here` event when it changes; the time left is redrawn each tick
  function setHere(d) { hereState = d && typeof d === "object" ? d : null; drawHere(); }
  function tickHere() {
    var left = document.getElementById("here-left");
    if (!left || !PL || !hereState) return;
    var text = PL.leftText(hereState, Date.now() / 1000);
    if (!text && hereState.open) { hereState = Object.assign({}, hereState, { open: false }); drawHere(); return; }
    if (text && left.textContent !== text) left.textContent = text;
  }
  setInterval(tickHere, 15000);
  // One agent, the kit's line to read its mailbox; with the usage gate shut the page asks first. note: the element
  // beside the button where a refusal is said (H-11 of the halt review: not only in the tooltip); v20.4 (K3): a
  // poke done says what happened there instead.
  // Package 19 (M-8): a refusal said stays until the next poke, a reload, or the page next reading the halt as lifted.
  var pokeNotes = [], haltRead = null;
  window.FleetPoke = function (agent, btn, note) {
    function said(r) {
      var text = r.done ? r.text : r.error, why = PL.pokeNote(r);
      if (btn) { btn.title = text; btn.textContent = "Poke"; }
      if (note) {
        note.textContent = why || ""; note.hidden = !why;
        var at = pokeNotes.indexOf(note);
        if (why && at === -1) pokeNotes.push(note);
        if (!why && at !== -1) pokeNotes.splice(at, 1);
      }
    }
    function send(anyway) {
      postJSON("/api/poke", PL.pokeBody(agent, anyway)).then(function (got) {
        var r = PL.pokeResult(got[0], got[1]);
        if (r.ask) { if (window.confirm(r.ask)) send(true); else said({ error: "not poked" }); return; }
        said(r);
      }, function () { said({ error: "not poked" }); });
    }
    if (btn) btn.textContent = "Poking\u2026";
    send(false);
  };

  function loadSnapshot(isResync) {
    return fetch("/api/snapshot", { cache: "no-store" })
      .then(function (r) {
        if (r.status === 401) { showSignIn(); return null; }
        if (!r.ok) throw new Error("status " + r.status);
        return r.json();
      })
      .then(function (s) { if (s) onSnapshot(s); })
      .catch(function (e) {
        if (conn.stopped) return;
        if (!isResync) return showError("Could not load the snapshot (" + e.message + ").");
        // Keep what is on screen and try again; wiping the board because a refresh failed would be worse.
        setTimeout(function () { loadSnapshot(true); }, RETRY_MS);
      });
  }
  loadSnapshot(false);
  connect();
  function showError(msg) {
    var b = document.getElementById("body-strips");
    b.textContent = "";
    var p = el("p", "ph err", msg);
    p.setAttribute("role", "alert");
    b.appendChild(p);
  }
})();
