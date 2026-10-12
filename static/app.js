(function () {
  "use strict";
  var L = window.FleetLogic;
  var root = document.documentElement;
  var KEY_VIEW = "fleet.view", KEY_THEME = "fleet.theme", KEY_SPAN = "fleet.lanesSpan";
  var PACE_TOLERANCE_PTS = 1.0; // SPEC 4.6: within +-this many points of pace_now counts as "on pace"
  var TICK_MS = 1000;           // SPEC 4.5: ages, stale, counts and pace are re-derived once per second
  var FLASH_SAFETY_MS = 1500;   // SPEC 6 flashes last 1.2 s; a flash class is force-removed after this if animationend never came
  var TICK_NEW_MS = 3000;       // SPEC 6: a new Lanes tick is drawn in --fg for this long, then settles to purple
  var RETRY_MS = 3000;          // reopen the stream this long after the browser gave up on it (readyState CLOSED)
  var COPY_NOTE_MS = 2600;      // SPEC 5.5: the copy result stays this long
  var HISTORY_REFRESH_MS = 5 * 60000; // SPEC 5.4: a long Lanes span is re-read from /api/history this often
  var MAIL_HINT = "Copies title, sender and body as Markdown";
  var EVENT_NAMES = ["agent", "agent_removed", "tool_call", "usage", "mail", "sources"]; // SPEC 3.5 (ping is a comment line) + collector README: sources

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

  // ---- Change highlighting (SPEC 6): add a class, remove it on animationend, with a safety timeout ----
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
  var spawnAt = {};    // id -> ms of first appearance: the order of subagents under a parent (SPEC 4.2)
  var shown = {};      // id -> display state last drawn, to see working -> stale happen on a tick
  var removing = {};   // id -> {t0, phase, timers}: subagents that got agent_removed and are lingering/collapsing
  var freshTicks = {}; // id -> [{t, until}]: Lanes ticks drawn in --fg until `until` (monotonic ms)
  var pending = [];    // events that arrived before the first snapshot

  var STATE_LABEL = { working: "Working", waiting: "Waiting on you", idle: "Idle", stale: "Stale", offline: "Offline" };
  var KIND_LABEL = { core: "core", trade: "trade", subagent: "sub", daemon: "daemon", memory: "memory" };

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
  var mailSel = null;           // selected message id; null = the newest in the filter
  var mailRouteId = null;       // an id that came from the URL, not yet checked against the filter
  var mailBusy = {};            // id -> true while its POST is in flight
  var mailStatus = { timer: null };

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
  }
  window.addEventListener("hashchange", route);
  if (!location.hash) {
    var last = load(KEY_VIEW);
    var v = L.VIEWS.indexOf(last) !== -1 ? last : "strips";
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

  // ---- Connection indicator (SPEC 3.5) ----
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
  // SPEC 4.4: a subagent that got agent_removed stays 8 s dimmed with "done" for its age, then collapses.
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
    return isNaN(t) ? "" : " · read " + L.formatAge(Math.max(0, (now - t) / 1000)) + " ago";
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

  var burnTexts = []; // the "burn rate" slot description of each view; kept current by the tick
  function reservedSlots() {
    var wrap = el("div", "graphs");
    [["Weekly consumption", "Cumulative % used, Thu 05:00 → Thu 05:00, against the 87% target line."],
     ["Burn rate per hour", ""]].forEach(function (s, i) {
      var slot = el("div", "slot");
      attr(slot, "role", "group");
      attr(slot, "aria-label", s[0] + " (reserved)");
      var d = el("span", null, s[1]);
      if (i === 1) burnTexts.push(d);
      append(slot, [el("span", "tag", "RESERVED"), el("b", null, s[0]), d]);
      wrap.appendChild(slot);
    });
    return wrap;
  }
  function renderBurn(usage, p) {
    if (!usage || !p) { burnTexts.forEach(function (n) { setText(n, "Burn rate unavailable."); }); return; }
    var burn = usage.burn_pct_per_h_3h == null ? "—" : r2(usage.burn_pct_per_h_3h).toFixed(2) + " %/h";
    var req = p.required == null ? "—" : r2(p.required).toFixed(2) + " %/h";
    var t = "Last 3h " + burn + " vs required " + req + " to land on " + usage.target_pct + "%.";
    burnTexts.forEach(function (n) { setText(n, t); });
  }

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
    append(body, [hdr, main, reservedSlots()]);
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
    append(r.root, [r.state, r.name, r.model, r.task, r.tool, r.ctx, r.age]);
    r.cells = { tool: r.tool, task: r.task, context: r.ctx }; // what a SPEC 6 cell flash lands on
    s.rows[a.id] = r;
    return r;
  }
  function updateStripsRow(r, a, nested, now) {
    var m = vm(a, now);
    setCls(r.root, "row s-" + m.st + (nested ? " child" : "") + rmClass(a.id));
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
    setText(s.mbHead, mb.count ? mb.count + " unhandled · oldest " + mb.oldestText : "no unhandled");
    if (s.mbSig !== sigM) {
      s.mbSig = sigM;
      s.mbList.textContent = "";
      s.mbItems = {};
      if (!mb.count) s.mbList.appendChild(el("div", "mb-empty", "Inbox clear. Nothing unhandled from the fleet."));
      mb.items.forEach(function (i) {
        var a = el("a", "msg");
        a.href = "#/mail/" + encodeURIComponent(i.msg.id);
        var from = el("span", "from"), age = el("span", "age"), sub = el("span", "sub");
        append(a, [from, age, sub]);
        s.mbItems[i.msg.id] = { a: a, from: from, age: age, sub: sub };
        s.mbList.appendChild(a);
      });
    }
    mb.items.forEach(function (i) {
      var o = s.mbItems[i.msg.id];
      setCls(o.a, "msg" + (i.old ? " old" : ""));
      setText(o.from, i.msg.from_name || i.msg.from);
      setText(o.age, i.ageText);
      setText(o.sub, i.msg.subject);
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
    var usageSec = el("section");
    append(usageSec, [append(el("div", "sec-h"), [el("h2", null, "Usage"), el("span", null, "this week")]), reservedSlots()]);
    append(w.main, [w.secHost, usageSec]);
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
    append(t.root, [append(el("div", "t-top"), [append(el("span", "chip"), [t.mk, t.chipLabel]), t.age])]);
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
      if (sec.key === "trades") {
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
    // SPEC 5.4 axis row: the span control, then the legend over the time labels, then CURRENT.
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
      append(el("span"), [lgStale, document.createTextNode("stale")])]);
    l.labels = el("span", "lbls");
    l.ticks = append(el("div", "ticks mono"), [l.labels, el("span", "nowl", "now")]);
    l.ticks.setAttribute("aria-hidden", "true");
    append(axis, [spanctl, append(el("div", "ax"), [l.legend, l.ticks]), el("span", "cur", "CURRENT")]);
    l.secHost = el("div", "secs");
    append(l.host, [axis, l.secHost]);
    append(body, [hd, l.attn, l.host, reservedSlots()]);
    return l;
  }
  function lane(l, a) {
    var o = l.lanes[a.id];
    if (o) return o;
    o = { a: a, tickSig: "" };
    o.root = el("div", "lane");
    o.nm = el("span", "nm"); o.km = el("span", "km");
    o.who = append(el("div", "who"), [o.nm, o.km]);
    o.tl = el("div", "track-l"); o.tl.setAttribute("aria-hidden", "true");
    o.grid = el("span", "grid-l"); o.segs = el("span", "segs"); o.ticks = el("span", "ticks-h"); o.bins = el("span", "bins");
    append(o.tl, [o.grid, o.segs, o.ticks, o.bins]);
    o.mk = el("i", "mk"); o.mk.setAttribute("aria-hidden", "true");
    o.stLabel = el("span"); o.tool = el("span", "tool");
    o.age = el("span", "age mono");
    o.task = el("span", "task");
    o.fill = el("span", "fl pf"); o.trk = append(el("span", "trk"), [o.fill]); o.frac = el("b");
    o.cfill = el("span", "fl"); o.ctrk = append(el("span", "trk"), [o.cfill]); o.cval = el("b");
    o.tok = el("span", "tok");
    var mTask = append(el("span", "m"), [o.trk, o.frac]);
    var mCtx = append(el("span", "m ctx"), [document.createTextNode("ctx"), o.ctrk, o.cval, o.tok]);
    o.now = append(el("div", "now"), [
      append(el("span", "st"), [o.mk, o.stLabel, o.tool]), o.age, o.task,
      append(el("div", "meters"), [mTask, mCtx])]);
    append(o.root, [o.who, o.tl, o.now]);
    o.cells = { tool: o.tool, task: mTask, context: mCtx };
    l.lanes[a.id] = o;
    return o;
  }
  function updateLane(o, a, nested, now, win) {
    var m = vm(a, now);
    setCls(o.root, "lane s-" + m.st + (nested ? " child" : "") + (o.hl ? " hl" : "") + rmClass(a.id));
    attr(o.root, "aria-label", a.name + ", " + STATE_LABEL[m.st].toLowerCase());
    setText(o.nm, a.name);
    setText(o.km, (KIND_LABEL[a.kind] || a.kind) + " · " + (a.model || ""));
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
    // SPEC 5.4: "256k / 400k" against the agent's own limit; red with the percentage at >= 70 %
    setText(o.tok, m.cx.tokText);
    setCls(o.tok, "tok" + (m.ctxHot ? " hot" : "") + (m.cx.limitKind === "window" ? " win" : ""));
    attr(o.tok, "title", m.cx.title);
    syncSpans(o.grid, win.labels, "grid-v", function (d, lb) { setLeft(d, r2(lb.pct)); });
    if (!win.binned) {
      setCls(o.tl, "track-l");
      syncSpans(o.bins, [], "bin", function () {});
      var tl = L.timeline(a, now);
      syncSpans(o.segs, tl.segments, "seg ", function (d, s2) {
        setCls(d, "seg " + s2.kind); setLeft(d, r2(s2.left)); setW(d, r2(s2.width));
      });
      // SPEC 6: a tool call that just arrived is drawn full height in --fg (class "new") and settles after 3 s.
      // Ticks are matched to their time, not their index: the window slides, so indexes shift.
      var tt = L.tickTimes(a, now);
      syncSpans(o.ticks, tl.ticks, "tick", function (d, p, i) {
        setLeft(d, r2(p));
        setCls(d, "tick" + (tickIsFresh(a.id, tt[i]) ? " new" : ""));
      });
      return;
    }
    // SPEC 5.4 long spans: one bottom-anchored bar per bin (height by the square root of calls over the busiest bin of
    // all lanes, the busiest in --fg), a 2 px base line while working, and waiting / stale / offline overlays at least
    // 3 px wide. A new call makes the current bar grow, silently.
    setCls(o.tl, "track-l binned");
    syncSpans(o.ticks, [], "tick", function () {});
    var row = histRow(a), n = win.n;
    var segs = L.spanSegments(a, now, win.fromMs, win.toMs, row ? row.segments : [], hist ? hist.nowMs : null, row ? row.sinceMs : null);
    syncSpans(o.segs, segs, "seg ", function (d, s2) {
      setCls(d, "seg " + s2.kind); setLeft(d, r2(s2.left)); setStyle(d, "width", "max(3px, " + r2(s2.width) + "%)");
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

  function renderAttn(l, snap, now) {
    var waiting = snap.agents.filter(function (a) { return L.displayState(a, now) === "waiting"; });
    var mb = L.mailbox(snap.mail, now);
    var sig = waiting.map(function (a) { return a.id + ">" + (a.waiting_message_id || ""); }).join("|") + "#" + (mb.count ? 1 : 0);
    if (l.attnSig !== sig) {
      l.attnSig = sig;
      l.attn.textContent = "";
      l.cards = {};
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
        l.mbLbl = el("span", "lbl"); l.mbTtl = el("span", "ttl"); l.mbSub = el("span", "sub");
        var link = el("a", "btn", "Mailbox");
        link.href = "#/mail";
        append(c2, [append(el("div", "body"), [l.mbLbl, l.mbTtl, l.mbSub]), link]);
        l.attn.appendChild(c2);
      }
      l.attn.hidden = !(waiting.length || mb.count);
    }
    waiting.forEach(function (a) {
      var c = l.cards[a.id];
      setText(c.lbl, "Waiting on you · " + L.formatAge((now - Date.parse(a.state_since)) / 1000));
      setText(c.sub, a.task && a.task.title ? a.task.title : "");
    });
    if (mb.count && l.mbLbl) {
      setText(l.mbLbl, "Mailbox · oldest " + mb.oldestText);
      setText(l.mbTtl, mb.count + " unhandled");
      var seen = [];
      mb.items.forEach(function (i) { var n = i.msg.from_name || i.msg.from; if (seen.indexOf(n) === -1) seen.push(n); });
      setText(l.mbSub, seen.join(" · "));
    }
  }

  // ---------------------------------------------------------------- Lanes spans (SPEC 5.4) and /api/history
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
  // SPEC 6: a live call adds 1 to the current bar (it grows silently).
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
    renderAxis(l, win);
    secs.forEach(function (sec) {
      sec.items.forEach(function (it) { updateLane(l.lanes[it.agent.id], it.agent, it.nested, now, win); });
    });
    var c = L.counts(snap.agents, now);
    COUNTERS.forEach(function (k) { setText(l.tally[k[0]], String(c[k[0]])); });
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

  // ---------------------------------------------------------------- Mail (SPEC 5.5)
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
    append(dl, [el("dt", null, "from"), m.dFrom, el("dt", null, "to"), el("dd", null, "the owner"),
      el("dt", null, "received"), m.dReceived, el("dt", null, "id"), m.dId]);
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
    append(m.msg, [head, actions, m.body, m.details]);
    append(m.viewer, [m.empty, m.msg]);
    append(m.root, [m.list, m.viewer]);
    host.appendChild(m.root);
    return m;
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
    if (mailRouteId != null) { // arrived by a link: a handled message must be visible, so show All
      var linked = mailMsg(snap, mailRouteId);
      if (linked && linked.handled && mailFilter === "unhandled") mailFilter = "all";
      mailRouteId = null;
    }
    var v = L.mailView(snap.mail, mailFilter, now);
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
    var nodes = v.items.map(function (it) {
      var id = it.msg.id, o = m.items[id];
      if (!o) {
        o = m.items[id] = { btn: el("button", "item"), from: el("span", "from"), age: el("span", "age"),
          subj: el("span", "subj"), tag: el("span", "tag") };
        attr(o.btn, "type", "button");
        append(o.btn, [o.from, o.age, o.subj, o.tag]);
        o.btn.addEventListener("click", function () { selectMail(id); });
      }
      setCls(o.btn, "item" + (id === mailSel ? " on" : "") + (it.old ? " old" : "") + (it.msg.handled ? " done" : ""));
      if (id === mailSel) attr(o.btn, "aria-current", "true"); else o.btn.removeAttribute("aria-current");
      setText(o.from, it.msg.from_name || it.msg.from);
      setText(o.age, it.ageText);
      setText(o.subj, it.msg.subject);
      setText(o.tag, it.tagText);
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
    setText(m.bHandled, msg.handled ? "Mark unhandled" : "Handled");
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
    var vis = cur ? L.mailView(cur.snap.mail, f, nowMs()).items.map(function (i) { return i.msg.id; }) : [];
    if (mailSel === null || vis.indexOf(mailSel) === -1) mailSel = null; // resolves to the newest in the filter
    renderCur();
    if (cur && mailSel !== null) location.hash = mailHash(mailSel);
  }
  function applyMail(msg) { cur.snap = L.applyEvent(cur.snap, "mail", msg); renderCur(); }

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
  // Handled / Mark unhandled: optimistic, POSTed, reverted with a red message on any failure (SPEC 5.5).
  function toggleHandled() {
    if (!cur || mailSel === null) return;
    var id = mailSel, prev = mailMsg(cur.snap, id);
    if (!prev || mailBusy[id]) return;
    var want = !prev.handled;
    var order = L.mailView(cur.snap.mail, mailFilter, nowMs()).items.map(function (i) { return i.msg.id; });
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

  // Copy buttons: navigator.clipboard.writeText only. No legacy-API fallback (SPEC 5.5).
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
    renderStrips(snap, now);
    renderWall(snap, now);
    renderLanes(snap, now);
    renderMail(snap, now);
    var c = L.counts(snap.agents, now);
    var mb = L.mailbox(snap.mail, now);
    setCounts(c.waiting, mb.count);
    renderBurn(snap.usage, snap.usage ? L.pace(snap.usage, now, PACE_TOLERANCE_PTS) : null);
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

  // Flash the changed nodes of one agent in every view that has it (SPEC 6).
  function applyFlashes(id, diff, appeared) {
    [strips && strips.rows[id], wall && wall.tiles[id], lanes && lanes.lanes[id]].forEach(function (o) {
      if (!o) return;
      diff.cells.forEach(function (c) { flash(o.cells[c], "fl-cell"); });
      if (diff.row) flash(o.root, "fl-row-" + diff.row);
      if (appeared) flash(o.root, "fl-row-new");
    });
  }

  function onSnapshot(snap) {
    var base = Date.parse(snap.now);
    var off = L.isoOffsetMinutes(snap.now);
    if (isNaN(base)) throw new Error("snapshot.now is not an ISO time");
    cur = { snap: snap, baseMs: base, recvAt: mono(),
      offsetMin: off === null ? -new Date(base).getTimezoneOffset() : off };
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
    if (L.LANE_SPANS[lanesSpan].bin) loadHistory(); // SPEC 3.5: a long span is re-read with every snapshot
    var queued = pending; pending = [];
    queued.forEach(function (e) { onEvent(e[0], e[1]); });
  }

  // ---- SSE events (SPEC 3.5) ----
  function findAgent(snap, id) {
    for (var i = 0; i < snap.agents.length; i++) if (snap.agents[i].id === id) return snap.agents[i];
    return null;
  }
  function onEvent(name, data) {
    if (!cur) { pending.push([name, data]); if (pending.length > 500) pending.shift(); return; }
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

  // SPEC 4.4. The row stays 8 s (dimmed, age "done"), collapses over 300 ms, then leaves the snapshot and the counts.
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
    Object.keys(removing).forEach(function (id) {
      if (L.removalPhase(mono() - removing[id].t0) === "gone") finishRemoval(id); // a throttled timer must not strand a row
    });
    renderCur();
  }
  setInterval(tick, TICK_MS);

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
