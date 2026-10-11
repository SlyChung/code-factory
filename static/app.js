(function () {
  "use strict";
  var L = window.FleetLogic;
  var root = document.documentElement;
  var KEY_VIEW = "fleet.view", KEY_THEME = "fleet.theme";
  var PACE_TOLERANCE_PTS = 1.0; // SPEC 4.6: within +-this many points of pace_now counts as "on pace"
  var TICK_MS = 1000;           // SPEC 4.5: ages, stale, counts and pace are re-derived once per second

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
  function setCls(n, c) { if (n.className !== c) n.className = c; }
  function setW(n, pct) { var v = pct + "%"; if (n.style.width !== v) n.style.width = v; }
  function setLeft(n, pct) { var v = pct + "%"; if (n.style.left !== v) n.style.left = v; }
  function attr(n, k, v) { if (n.getAttribute(k) !== String(v)) n.setAttribute(k, v); }
  function append(parent, kids) { kids.forEach(function (k) { parent.appendChild(k); }); return parent; }
  function r1(x) { return (Math.round(x * 10) / 10).toFixed(1); }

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
    document.getElementById("mail-id").textContent = r.id ? "Message: " + r.id : "";
    store(KEY_VIEW, r.view);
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
  var clock = document.getElementById("clock");
  // The collector's wall clock, shown at the offset of snapshot.now so it does not depend on the browser timezone.
  // The "live" suffix is static until the SSE step.
  function drawClock(now) {
    setText(clock, L.formatClockAt(now, cur.offsetMin) + " · live");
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
    var ctx = a.context_pct == null ? null : Number(a.context_pct);
    return {
      st: st, hasTask: hasTask,
      title: hasTask ? t.title : (st === "offline" ? "no heartbeat" : "no active task"),
      prog: prog, frac: hasTask ? t.done + "/" + t.total : "",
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
  function structureSig(secs) {
    return JSON.stringify(secs.map(function (s) {
      return [s.key, s.items.map(function (i) { return i.agent.id + (i.nested ? "^" : ""); })];
    }));
  }
  function usageBlock(usage, now) {
    var p = L.pace(usage, now, PACE_TOLERANCE_PTS);
    var proj = p.projected == null ? "" : " · projects " + Math.round(p.projected) + "%";
    return {
      p: p,
      used: r1(usage.used_pct) + "%",
      foot: "pace now " + r1(p.paceNow) + "% · target " + usage.target_pct + "% · reset " + p.resetText +
        " (" + p.leftText + ")" + proj,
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
    var s = { rows: {}, sig: null, counts: {}, secEls: [] };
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
    s.rows[a.id] = r;
    return r;
  }
  function updateStripsRow(r, a, nested, now) {
    var m = vm(a, now);
    setCls(r.root, "row s-" + m.st + (nested ? " child" : ""));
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
    setText(r.age, L.ageText(a, now, "strips"));
  }
  function renderStrips(snap, now) {
    var body = document.getElementById("body-strips");
    if (!strips) strips = buildStrips(body);
    var s = strips;
    var secs = L.sections(snap.agents);
    var sig = structureSig(secs);
    if (sig !== s.sig) {
      s.sig = sig;
      s.secHost.textContent = "";
      s.secEls = secs.map(function (sec) {
        var wrap = el("div", "sec");
        var h = el("div", "sec-h");
        var hb = el("b", null, sec.title.toUpperCase()), hs = el("span");
        append(h, [hb, hs]);
        wrap.appendChild(h);
        sec.items.forEach(function (i) { wrap.appendChild(stripsRow(s, i.agent).root); });
        s.secHost.appendChild(wrap);
        return { hs: hs };
      });
    }
    secs.forEach(function (sec, i) {
      setText(s.secEls[i].hs, sec.text);
      sec.items.forEach(function (it) { updateStripsRow(s.rows[it.agent.id], it.agent, it.nested, now); });
    });
    var c = L.counts(snap.agents, now);
    COUNTERS.forEach(function (k) {
      setText(s.counts[k[0]], String(c[k[0]]));
      var d = s.counts[k[0]].parentNode;
      setCls(d, "cnt" + (k[0] === "working" ? " w" : k[0] === "waiting" ? " wait" : k[0] === "stale" ? " st" : "") +
        (k[0] === "offline" ? " off" : ""));
    });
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
    var w = { tiles: {}, sig: null, counts: {}, secEls: [] };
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
    append(t.root, [t.name, t.meta, t.task, append(el("div", "bar"), [t.track, t.n]),
      append(el("div", "t-foot"), [t.tool, append(el("span", "ctx"), ["ctx", t.ctrack, t.cval].map(function (x) { return typeof x === "string" ? document.createTextNode(x) : x; }))])]);
    w.tiles[a.id] = t;
    return t;
  }
  function updateWallTile(t, a, mini, now) {
    var m = vm(a, now);
    setCls(t.root, "tile s-" + m.st + (mini ? " mini" : ""));
    attr(t.root, "aria-label", a.name + ", " + STATE_LABEL[m.st].toLowerCase());
    setText(t.chipLabel, STATE_LABEL[m.st]);
    setText(t.age, L.ageText(a, now, "wall"));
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
    var secs = L.sections(snap.agents, { merge: true });
    var sig = structureSig(secs);
    if (sig !== w.sig) {
      w.sig = sig;
      w.secHost.textContent = "";
      w.secEls = secs.map(function (sec) {
        var sx = el("section");
        var hs = el("span");
        append(sx, [append(el("div", "sec-h"), [el("h2", null, sec.title), hs])]);
        if (sec.key === "trades") {
          var groups = [], loose = [];
          sec.items.forEach(function (it) {
            if (!it.nested && it.agent.kind !== "subagent") groups.push({ top: it.agent, subs: [] });
            else if (it.nested && groups.length) groups[groups.length - 1].subs.push(it.agent);
            else loose.push(it.agent);
          });
          groups.forEach(function (g) {
            var gr = el("div", "group");
            gr.appendChild(wallTile(w, g.top).root);
            if (g.subs.length) {
              var specs = el("div", "specs");
              specs.appendChild(el("div", "specs-h", g.subs.length + (g.subs.length === 1 ? " subagent" : " subagents")));
              g.subs.forEach(function (a) { specs.appendChild(wallTile(w, a).root); });
              gr.appendChild(specs);
            }
            sx.appendChild(gr);
          });
          if (loose.length) {
            var lg = el("div", "grid loose");
            loose.forEach(function (a) { lg.appendChild(wallTile(w, a).root); });
            sx.appendChild(lg);
          }
        } else {
          var g2 = el("div", "grid");
          sec.items.forEach(function (it) { g2.appendChild(wallTile(w, it.agent).root); });
          sx.appendChild(g2);
        }
        w.secHost.appendChild(sx);
        return { hs: hs };
      });
    }
    secs.forEach(function (sec, i) {
      setText(w.secEls[i].hs, sec.text);
      sec.items.forEach(function (it) { updateWallTile(w.tiles[it.agent.id], it.agent, it.nested, now); });
    });
    var c = L.counts(snap.agents, now);
    COUNTERS.forEach(function (k) {
      setText(w.counts[k[0]], String(c[k[0]]));
      setCls(w.counts[k[0]].parentNode, "stat" + (k[0] === "working" ? " w" : k[0] === "waiting" ? " wait" : k[0] === "stale" ? " st" : k[0] === "offline" ? " off" : ""));
    });
    var u = snap.usage, ub = usageBlock(u, now);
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
    setText(w.us2, "Resets " + ub.p.resetText + " · " + ub.p.leftText);
  }

  // ---------------------------------------------------------------- Lanes
  var lanes = null;
  function buildLanes(body) {
    var l = { lanes: {}, sig: null, tally: {}, secEls: [], attnSig: null, cards: {}, hlTimer: null };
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
    var axis = el("div", "axis");
    axis.setAttribute("aria-hidden", "true");
    var ticks = el("div", "ticks mono");
    ["−15m", "−10m", "−5m", "now"].forEach(function (t) { ticks.appendChild(el("span", null, t)); });
    append(axis, [el("span", null, "AGENT"), ticks, el("span", null, "CURRENT")]);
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
    o.segs = el("span", "segs"); o.ticks = el("span", "ticks-h");
    append(o.tl, [o.segs, o.ticks]);
    o.mk = el("i", "mk"); o.mk.setAttribute("aria-hidden", "true");
    o.stLabel = el("span"); o.tool = el("span", "tool");
    o.age = el("span", "age mono");
    o.task = el("span", "task");
    o.fill = el("span", "fl pf"); o.trk = append(el("span", "trk"), [o.fill]); o.frac = el("b");
    o.cfill = el("span", "fl"); o.ctrk = append(el("span", "trk"), [o.cfill]); o.cval = el("b");
    var mTask = append(el("span", "m"), [o.trk, o.frac]);
    var mCtx = append(el("span", "m ctx"), [document.createTextNode("ctx"), o.ctrk, o.cval]);
    o.now = append(el("div", "now"), [
      append(el("span", "st"), [o.mk, o.stLabel, o.tool]), o.age, o.task,
      append(el("div", "meters"), [mTask, mCtx])]);
    append(o.root, [o.who, o.tl, o.now]);
    l.lanes[a.id] = o;
    return o;
  }
  function updateLane(o, a, nested, now) {
    var m = vm(a, now);
    setCls(o.root, "lane s-" + m.st + (nested ? " child" : "") + (o.hl ? " hl" : ""));
    attr(o.root, "aria-label", a.name + ", " + STATE_LABEL[m.st].toLowerCase());
    setText(o.nm, a.name);
    setText(o.km, (KIND_LABEL[a.kind] || a.kind) + " · " + (a.model || ""));
    setText(o.stLabel, STATE_LABEL[m.st]);
    setText(o.tool, a.tool || "");
    setText(o.age, L.ageText(a, now, "lanes"));
    setCls(o.task, "task" + (m.hasTask ? "" : " none"));
    setText(o.task, m.title);
    progressBar(o.trk, o.fill, m.prog, "Task progress");
    setText(o.frac, m.frac);
    setCls(o.cfill, "fl" + (m.ctxHot ? " hot" : ""));
    progressBar(o.ctrk, o.cfill, m.ctxW, "Context used");
    setCls(o.cval, m.ctxHot ? "hot" : "");
    setText(o.cval, m.ctxText);
    var tl = L.timeline(a, now);
    syncSpans(o.segs, tl.segments, "seg ", function (d, s2) {
      setCls(d, "seg " + s2.kind); setLeft(d, r2(s2.left)); setW(d, r2(s2.width));
    });
    syncSpans(o.ticks, tl.ticks, "tick", function (d, p) { setLeft(d, r2(p)); });
  }
  // Keep host's children in step with list: reuse existing spans, add or drop only at the end.
  function syncSpans(host, list, cls, fill) {
    while (host.children.length > list.length) host.removeChild(host.children[host.children.length - 1]);
    list.forEach(function (item, i) {
      var d = host.children[i];
      if (!d) { d = el("span", cls); host.appendChild(d); }
      fill(d, item);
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

  function renderLanes(snap, now) {
    var body = document.getElementById("body-lanes");
    if (!lanes) lanes = buildLanes(body);
    var l = lanes;
    var secs = L.sections(snap.agents, { merge: true });
    var sig = structureSig(secs);
    if (sig !== l.sig) {
      l.sig = sig;
      l.secHost.textContent = "";
      l.secEls = secs.map(function (sec) {
        var wrap = el("div", "sec-wrap");
        var hs = el("span", "n");
        wrap.appendChild(append(el("div", "sec"), [document.createTextNode(sec.title + " "), hs]));
        sec.items.forEach(function (it) { wrap.appendChild(lane(l, it.agent).root); });
        l.secHost.appendChild(wrap);
        return { hs: hs };
      });
    }
    secs.forEach(function (sec, i) {
      setText(l.secEls[i].hs, sec.text);
      sec.items.forEach(function (it) { updateLane(l.lanes[it.agent.id], it.agent, it.nested, now); });
    });
    var c = L.counts(snap.agents, now);
    COUNTERS.forEach(function (k) { setText(l.tally[k[0]], String(c[k[0]])); });
    var u = snap.usage, ub = usageBlock(u, now);
    setText(l.v, ub.used);
    setW(l.u, Math.min(100, u.used_pct));
    setLeft(l.mn, ub.p.paceNow); setLeft(l.mg, u.target_pct);
    attr(l.bullet, "aria-label", ub.aria);
    setText(l.d, ub.p.label);
    setCls(l.d, "d " + ub.p.tone);
    setText(l.s, "pace " + r1(ub.p.paceNow) + "% · target " + u.target_pct + "% · reset " + ub.p.resetText + " (" + ub.p.leftText + ")");
    renderAttn(l, snap, now);
  }

  // ---------------------------------------------------------------- Boot
  function renderAll(snap, now) {
    renderStrips(snap, now);
    renderWall(snap, now);
    renderLanes(snap, now);
    var c = L.counts(snap.agents, now);
    var mb = L.mailbox(snap.mail, now);
    setCounts(c.waiting, mb.count);
    renderBurn(snap.usage, L.pace(snap.usage, now, PACE_TOLERANCE_PTS));
    drawClock(now);
  }
  function onSnapshot(snap) {
    var base = Date.parse(snap.now);
    var off = L.isoOffsetMinutes(snap.now);
    if (isNaN(base)) throw new Error("snapshot.now is not an ISO time");
    cur = { snap: snap, baseMs: base, recvAt: mono(),
      offsetMin: off === null ? -new Date(base).getTimezoneOffset() : off };
    renderAll(snap, base); // delta is 0 here: the page shows the snapshot's own moment
  }
  // Once per second: re-derive from the same snapshot at the synced "now". Everything below updates existing
  // nodes (text, class, width, left) and never recreates a row, tile or lane, so animations and scroll survive.
  function tick() {
    if (cur) renderAll(cur.snap, nowMs());
  }
  setInterval(tick, TICK_MS);

  fetch("/api/snapshot", { cache: "no-store" })
    .then(function (r) {
      if (!r.ok) throw new Error("status " + r.status);
      return r.json();
    })
    .then(onSnapshot)
    .catch(function (e) { showError("Could not load the snapshot (" + e.message + ")."); });
  function showError(msg) {
    var b = document.getElementById("body-strips");
    b.textContent = "";
    var p = el("p", "ph err", msg);
    p.setAttribute("role", "alert");
    b.appendChild(p);
  }
})();
