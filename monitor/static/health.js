// The Health screen. Reads GET /api/health and draws it with
// createElement / createElementNS only (no markup strings). A reading screen: nothing animates. app.js calls
// FleetHealth.show() when the view opens and FleetHealth.tick() once a second while it is shown.
(function () {
  "use strict";
  var H = window.HealthLogic;
  var WL = window.WorkLogic;      // v19.5 (K6): the top, what needs the owner, from GET /api/work
  var HL = window.HaltLogic;      // V20 (H5): the owner's halt, the first reason nothing moves
  var SVG_NS = "http:" + "//www.w3.org/2000/svg"; // split: static.test.js forbids URL literals (a namespace, not a request)
  var KEY_WIN = "fleet.healthWindow";
  var RELOAD_MS = 10 * 60000;     // mail is recomputed nightly; the open-items count with every collector pass
  var BADGE_GAP = 0.042;          // badges closer than this (fraction of the chart) stagger to a second row
  var COLORS = ["var(--s1)", "var(--s2)", "var(--s3)", "var(--s4)", "var(--s5)", "var(--s6)", "var(--s7)"];

  function store(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* storage unavailable */ } }
  function load(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  function el(tag, cls, text) { var n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; }
  function sv(tag, attrs) { var n = document.createElementNS(SVG_NS, tag); Object.keys(attrs || {}).forEach(function (k) { n.setAttribute(k, attrs[k]); }); return n; }
  function append(p, kids) { kids.forEach(function (k) { if (k) p.appendChild(typeof k === "string" ? document.createTextNode(k) : k); }); return p; }
  function clear(n) { while (n.children.length) n.removeChild(n.children[n.children.length - 1]); n.textContent = ""; }
  function pct(x) { return (Math.round(x * 100000) / 1000) + "%"; }
  function css(n, k, v) { n.style[k] = v; return n; }
  function txt(t) { return document.createTextNode(t); }

  var S = { open: {}, full: {}, doc: null, P: null, key: WINDOW_KEY(load(KEY_WIN)), custom: { from: null, to: null }, sel: null, hover: null,
    state: "idle", error: null, readAt: null, seq: 0, built: null, ctx: null, work: null };
  function WINDOW_KEY(k) { return H.WINDOW_KEYS.indexOf(k) !== -1 ? k : "30d"; }

  // ---------------------------------------------------------------- data
  // v19.5 (K6): the work document; without a board record the screen keeps its old view
  function fetchWork() {
    if (typeof fetch !== "function") return;
    fetch("/api/work", { cache: "no-store" }).then(function (r) { return r.ok ? r.json() : null; }).then(function (w) {
      S.work = w && w.health ? w : null;
      render();
    }).catch(function () { S.work = null; render(); });
  }

  function fetchDoc() {
    if (typeof fetch !== "function") return;
    fetchWork();
    var seq = ++S.seq;
    S.readAt = S.ctx ? S.ctx.mono() : 0;
    if (!S.doc) S.state = "loading";
    fetch("/api/health", { cache: "no-store" }).then(function (r) {
      return r.json().then(function (j) { return j; }, function () { return null; }).then(function (j) {
        if (!r.ok) throw new Error((j && j.error) || "status " + r.status);
        return j;
      });
    }).then(function (d) {
      if (seq !== S.seq) return;
      if (!d || !Array.isArray(d.days)) throw new Error("bad health document");
      S.doc = d; S.P = H.prepare(d); S.state = "ok"; S.error = null;
      if (!S.sel || !S.P.ups.some(function (u) { return u.d === S.sel; })) { var s = H.defaultSelection(S.P); S.sel = s ? s.d : null; }
      render();
    }).catch(function (e) {
      if (seq !== S.seq) return;
      S.state = "fail"; S.error = (e && e.message) || "unavailable";
      render();
    });
    render();
  }

  // ---------------------------------------------------------------- the shell (built once)
  function build(body) {
    var b = { winBtns: {} };
    var bar = el("div", "hb-bar");
    var segc = el("div", "hb-segc");
    segc.setAttribute("role", "group"); segc.setAttribute("aria-label", "Window");
    H.WINDOW_KEYS.forEach(function (k) {
      var btn = el("button");
      btn.type = "button";
      btn.addEventListener("click", function () { setWindow(k); });
      b.winBtns[k] = btn; segc.appendChild(btn);
    });
    b.cust = el("div", "hb-cust");
    b.cFrom = el("select"); b.cTo = el("select");
    b.cFrom.setAttribute("aria-label", "From"); b.cTo.setAttribute("aria-label", "To");
    [b.cFrom, b.cTo].forEach(function (s) { s.addEventListener("change", function () { S.custom = { from: b.cFrom.value, to: b.cTo.value }; render(); }); });
    append(b.cust, [txt("from"), b.cFrom, txt("to"), b.cTo]);
    b.winB = el("b"); b.winS = el("span");
    var src = el("p", "hb-src", "From the mailboxes the collector already reads. Numbers only: no letter text, no ask lines, no titles.");
    append(bar, [segc, b.cust, append(el("div", "hb-win"), [b.winB, b.winS]), src]);
    b.note = el("p", "hb-note");
    b.main = el("div", "hb-main");
    b.devices = el("section", "hb-panel hb-devices");      // v16.4: drawn on its own, so a re-render keeps it
    b.devices.setAttribute("aria-label", "Devices");
    b.last = el("div", "hb-lastwrap");                       // v17.11 (K1): the full lists, the page's last section
    append(body, [bar, b.note, b.main, b.devices, b.last]);
    return b;
  }

  // ---------------------------------------------------------------- v16.4: remembered devices
  var DV = window.DevicesLogic;
  var DEV = { doc: null, error: null, code: null, opts: null, busy: false };
  function getJSON(url) {
    return fetch(url, { cache: "no-store", credentials: "same-origin" }).then(function (r) {
      return r.json().then(function (j) { return j; }, function () { return null; }).then(function (j) {
        if (!r.ok) throw new Error((j && j.error) || "status " + r.status);
        return j;
      });
    });
  }
  function postJSON(url, body) {
    return fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, credentials: "same-origin",
      body: JSON.stringify(body || {}) }).then(function (r) {
      return r.json().then(function (j) { return j; }, function () { return null; }).then(function (j) {
        if (!r.ok) throw new Error((j && j.error) || "status " + r.status);
        return j;
      });
    });
  }
  function fetchDevices() {
    if (typeof fetch !== "function" || !DV) return;
    getJSON("/api/login-options").then(function (o) { DEV.opts = o; drawDevices(); }, function () {});
    getJSON("/api/devices").then(function (d) { DEV.doc = d; DEV.error = null; drawDevices(); },
      function (e) { DEV.error = (e && e.message) || "unavailable"; drawDevices(); });
  }
  function lifetimeSelect(label, chosen, onChange) {
    var s = el("select");
    s.setAttribute("aria-label", label);
    if (chosen === null) { var keep = el("option", null, "Change…"); keep.value = ""; s.appendChild(keep); }
    DV.lifetimes(DEV.opts).forEach(function (o) {
      var n = el("option", null, o.label + (o.on ? " (default)" : ""));
      n.value = String(o.value);
      s.appendChild(n);
    });
    s.value = chosen === null ? "" : String(chosen);
    s.addEventListener("change", function () { if (s.value) onChange(s.value === "never" ? "never" : Number(s.value)); });
    return s;
  }
  function act(promise) {
    DEV.busy = true;
    promise.then(function () { DEV.busy = false; fetchDevices(); }, function (e) {
      DEV.busy = false; DEV.error = (e && e.message) || "failed"; drawDevices();
    });
  }
  function drawDevices() {
    var b = S.built;
    if (!b || !b.devices || !DV) return;
    var sec = b.devices;
    clear(sec);
    var def = (DV.lifetimes(DEV.opts).filter(function (o) { return o.on; })[0] || {}).value;
    var newDays = def === undefined ? 90 : def;
    var add = el("button", "hb-add", "Add a device");
    add.type = "button";
    add.addEventListener("click", function () {
      postJSON("/api/devices/pair", { days: newDays }).then(function (c) { DEV.code = c; drawDevices(); },
        function (e) { DEV.error = (e && e.message) || "failed"; drawDevices(); });
    });
    var pick = lifetimeSelect("A new device lasts", newDays, function (v) { newDays = v; });
    append(sec, [append(el("div", "hb-ph"), [el("h2", null, "Devices"),
      el("span", null, "remembered across restarts · each until it expires or is revoked")]),
      append(el("div", "hb-dev-add"), [add, el("span", null, "lasts"), pick])]);
    var route = DV.phoneRoute && DEV.doc ? DV.phoneRoute(DEV.doc.route) : null;     // v17.11 (K5)
    if (DEV.code) {
      var now = Date.now() / 1000;
      append(sec, [append(el("div", "hb-code"), [el("strong", null, DV.codeText(DEV.code.code)),
        el("span", null, DV.codeLeft(now, DEV.code.expires) + " · once · on the phone, open " +
          (route && route.address ? route.address : "this monitor's address") + " and enter it")])]);
    }
    if (route) {
      var how = el("div", "hb-phone");
      how.appendChild(el("p", "hb-phone-k", route.address ? "On a phone: " + route.address : "On a phone"));
      route.steps.forEach(function (line) { how.appendChild(el("p", "hb-phone-s", line)); });
      sec.appendChild(how);
    }
    if (DEV.error) sec.appendChild(el("p", "hb-note fail", "Devices: " + DEV.error));
    if (DV.signedIn && DEV.doc) {                         // v21.1 (K3): how this browser is in; the front door
      var said = DV.signedIn(DEV.doc), door = DV.frontDoor(DEV.doc), rec = DV.recordLine(DEV.doc);
      if (said) sec.appendChild(el("p", "hb-note hb-signed", said));
      if (door) sec.appendChild(el("p", "hb-note hb-door" + (door.fail ? " fail" : ""), door.text));
      if (rec) sec.appendChild(el("p", "hb-note fail", "Devices: " + rec));      // v21.1 (K2)
    }
    var list = el("div", "hb-dev-list");
    DV.rows(DEV.doc).forEach(function (r) {
      var revoke = el("button", "hb-revoke", "Revoke");
      revoke.type = "button";
      revoke.setAttribute("aria-label", "Revoke " + r.name);
      revoke.addEventListener("click", function () { act(postJSON("/api/devices/" + r.id + "/revoke", {})); });
      var change = lifetimeSelect("How long " + r.name + " lasts from now", null, function (v) {
        act(postJSON("/api/devices/" + r.id + "/lifetime", { days: v }));
      });
      append(list, [append(el("div", "hb-dev" + (r.this ? " this" : "")), [
        append(el("div", "hb-dev-name"), [el("strong", null, r.name), r.this ? el("span", "hb-this", "this one") : null]),
        el("div", "hb-dev-m", "made " + r.made + " · last seen " + r.seen + " · expires " + r.expires),
        append(el("div", "hb-dev-act"), [change, revoke])])]);
    });
    if (DEV.doc && !DEV.doc.devices.length) list.appendChild(el("p", "hb-note", "No remembered device."));
    sec.appendChild(list);
  }
  function setWindow(k) {
    if (k === S.key) return;
    S.key = k; S.hover = null;
    store(KEY_WIN, k);
    if (k === "custom" && S.P && !S.custom.from) {
      var c = S.P.complete;
      S.custom = { from: c.length > 6 ? c[c.length - 7].d : c[0].d, to: c[c.length - 1].d };
    }
    render();
  }
  function select(d) { S.sel = d; S.hover = null; render(); }

  // ---------------------------------------------------------------- render
  function render() {
    var body = document.getElementById("body-health");
    if (!body) return;
    if (!S.built) S.built = build(body);
    var b = S.built, P = S.P;
    H.WINDOW_KEYS.forEach(function (k) {
      var on = k === S.key;
      b.winBtns[k].className = on ? "on" : "";
      b.winBtns[k].setAttribute("aria-pressed", on ? "true" : "false");
      b.winBtns[k].textContent = P ? H.windowLabel(P, k) : H.windowLabel({ ups: [], today: null }, k);
    });
    drawRecomputed();
    b.note.hidden = S.state === "ok";
    b.note.textContent = S.state === "fail" ? "Mail health unavailable: " + S.error : S.state === "loading" ? "Loading mail health…" : "";
    b.note.className = "hb-note" + (S.state === "fail" ? " fail" : "");
    b.cust.hidden = S.key !== "custom";
    if (!P) { if (b.last) clear(b.last); return; }
    if (S.key === "custom") fillSelects(b, P);
    var W = H.windowOf(P, S.key, S.custom);
    if (!W) { b.winB.textContent = "No complete day yet"; b.winS.textContent = ""; clear(b.main); clear(b.last); return; }
    b.winB.textContent = W.text;
    clear(b.winS);
    var wdSpan = el("span", W.thin ? "thin" : null, W.wdText);
    append(b.winS, [wdSpan, txt(P.today ? " · today shown, not counted" : "")]);
    var focus = focusKey();
    clear(b.main);
    var cols = H.columns(P, W), sel = P.ups.filter(function (u) { return u.d === S.sel; })[0] || null;
    var cmp = sel ? H.comparison(P, sel) : null;
    // v17 (K2): the signals in one block, most urgent first (health-logic.js signals): a part that keeps failing, stuck
    // letters, the issues mailbox by age, calls without tokens, the vault's decision notes and citations
    // v17.11 (K1): the urgent lines in full, one line per other kind; a summed-up kind links to its list at the end
    S.haltSig = JSON.stringify(haltOf());
    var still = stillNode();                       // V20 (H5, ruling 9): the one reason nothing moves, first
    if (still) b.main.appendChild(still);
    if (S.work) b.main.appendChild(workTop());
    if (P.layout.top.length) b.main.appendChild(append(el("div", "hb-signals", null), P.layout.top.map(function (sg) {
      var p = el("p", "hb-sig " + sg.kind + (sg.tone ? " " + sg.tone : ""), sg.text);
      if (sg.more) {
        var go = el("button", "hb-more", "the full list");
        go.type = "button";
        go.addEventListener("click", function () { var t = document.getElementById("hb-last-" + sg.more); if (t && t.scrollIntoView) t.scrollIntoView(); });
        append(p, [txt(" · "), go]);
      }
      return p;
    })));
    if (P.rulesEdits.length) b.main.appendChild(append(el("div", "hb-signals hb-edits", null),     // v17.4 (K4)
      [el("p", "hb-sig", "Rules edits, the millwright's last " + P.rulesEdits.length + " in the crews' repositories:"),
        foldList("edits", P.rulesEdits.map(function (line) { return { text: line }; }), function (r) { return el("p", "hb-sig hb-edit", r.text); })]));
    append(b.main, [headline(P, W), daily(P, W, cols, sel, cmp),
      append(el("div", "hb-duo"), [routingPanel(P, W), conventionsPanel(P, W)]), upgradesPanel(P, sel),
      el("p", "hb-foot", (S.doc && S.doc.sample ? "Sample data is synthetic. Its period averages reproduce the 10-12 audit. " : "") +
        "A working day is a complete day with at least 20 letter files; today is left out until it ends. Words = file bytes ÷ 6.3.")]);
    clear(b.last);
    var last = lastSection(P);
    if (last) b.last.appendChild(last);
    restoreFocus(focus);
  }
  // ---------------------------------------------------------------- V20 (H5): the reason nothing moves, on top
  // Ruling 9: one reason, halted, then the usage gate shut, then the pace hold; the other two below it, smaller, so a
  // resume under a shut gate is no surprise; under it, who still works past the grace (H-8) and each session left in a
  // hand-written interrupted record (ruling 6; the kit interrupts nothing). The halt from the
  // live snapshot (app.js's ctx), else this document's; the gate and the pace from the work document. It wakes nobody.
  function haltOf() {
    var h = S.ctx && S.ctx.halt ? S.ctx.halt() : null;
    return h || (S.doc && S.doc.halt) || null;
  }
  function stillNode() {
    if (!HL) return null;
    var wh = (S.work && S.work.health) || {}, h = haltOf(), r = HL.reason(h, wh.gate, wh.pace);
    if (!r) return null;
    var sec = el("section", "hw-still " + r.main.kind);
    sec.setAttribute("role", "status");
    sec.setAttribute("aria-label", "Why nothing moves");
    sec.appendChild(el("p", "hw-still-main", r.main.text));
    r.also.forEach(function (a) { sec.appendChild(el("p", "hw-still-also " + a.kind, a.text)); });
    if (r.note) sec.appendChild(el("p", "hw-small", r.note));
    if (r.main.kind === "halt") {
      HL.workingLines(h).forEach(function (t) { sec.appendChild(el("p", "hw-small hw-working", t)); });   // H-8
      HL.interruptedLines(h).forEach(function (t) { sec.appendChild(el("p", "hw-small hw-intr", t)); });
    }
    return sec;
  }
  // ---------------------------------------------------------------- v19.5 (K6): what needs the owner, on top
  function hwPanel(title, kids) { return append(el("section", "hw-panel"), [el("h2", "hw-h", title)].concat(kids)); }
  function waitNode(v) {
    if (v.empty) return el("p", "hw-note", v.empty);
    var n = el("div", "hw-wait");
    n.setAttribute("role", "img");
    n.setAttribute("aria-label", "Orders waiting now, by age (" + v.axis + "): " + v.rows.map(function (r) {
      return r.label + " " + r.marks.map(function (m) { return m.label; }).join(", "); }).join("; ") +
      (v.usual ? "; " + v.usual.text : "") + "; " + v.limit.text);
    v.rows.forEach(function (r) {
      var track = el("div", "hw-track");
      r.marks.forEach(function (m) {
        var dot = el("i", "hw-dot " + r.tone + (m.edge ? " edge" : ""));
        dot.style.left = (m.x * 100) + "%";
        dot.title = m.label;
        track.appendChild(dot);
        if (m.edge) track.appendChild(css(el("span", "hw-edge", m.label), "right", "0"));
      });
      [[v.usual, "usual"], [v.limit, "limit"]].forEach(function (q) {
        if (!q[0]) return;
        track.appendChild(css(el("span", "hw-q " + q[1]), "left", (q[0].x * 100) + "%"));
      });
      n.appendChild(append(el("div", "hw-row"), [el("span", "hw-rl " + r.tone, r.label), track]));
    });
    var x = append(el("div", "hw-x"), [el("span", null, "0"), el("span", "hw-xn", v.axis), el("span", null, v.axis.split(" to ")[1])]);
    return append(el("div"), [n, x, el("p", "hw-small", [v.usual ? v.usual.text : null, v.limit.text,
      "the usual wait is the dotted line, the limit the solid"].filter(Boolean).join(" · "))]);
  }
  function barsNode(days, label, valueOf, fracOf, top, axis, overOf) {
    var n = el("div", "hw-bars");
    n.setAttribute("role", "img");
    n.setAttribute("aria-label", label + ": " + days.map(function (d) { return d.day.slice(5) + " " + valueOf(d); }).join(", "));
    var cols = el("div", "hw-cols");
    var halt = haltOf();
    days.forEach(function (d) {
      var bar = el("i", "hw-bar");
      bar.style.height = Math.round(fracOf(d) * 100) + "%";
      var hm = HL ? HL.minutesText(HL.dayMinutes(halt, d.day)) : null;     // V20 (H5): a halted day, with its minutes
      var area = el("div", "hw-area");
      if (hm) { area.style.backgroundSize = HL.shareSize(halt, d.day); n.haltKey = true; }    // H-10: the day's share
      cols.appendChild(append(el("div", "hw-col" + (d.today ? " today" : "") + (d.up ? " up" : "") + (hm ? " halt" : "")), [append(area, [bar,
        overOf && overOf(d) ? null : el("span", "hw-v", String(valueOf(d))), d.up ? el("span", "hw-up", d.up) : null,
        overOf && overOf(d) ? el("span", "hw-brk", overOf(d)) : null]), el("span", "hw-d", d.day.slice(8))]));   // #47 (11)
      cols.lastChild.title = d.day + ": " + valueOf(d) + (d.today ? " so far today" : "") + (d.up ? " · " + d.up : "") + (hm ? " · " + hm : "");
    });
    return append(n, [append(el("div", "hw-sy"), [el("span", "hw-sy-t", String(top)), el("span", "hw-sy-n", axis), el("span", "hw-sy-b", "0")]), cols]);
  }
  // H-10 of the halt review: the one key for the halted hatch, under a chart that has a halted day
  function haltKey() {
    var i = el("i", "lg-halt");
    i.setAttribute("aria-hidden", "true");
    return append(el("span", "lg-halt-key"), [i, HL.KEY]);
  }
  function confirmedNode(c) {
    var n = barsNode(c.days, "Orders confirmed each day, the last fourteen days", function (d) { return d.n; },
      function (d) { return d.frac; }, c.max, c.axis);
    var med = css(el("span", "hw-med"), "bottom", "calc(22px + (100% - 22px) * " + c.median.frac + ")");
    med.title = c.median.text;
    n.appendChild(med);
    return append(el("div"), [n, el("p", "hw-small", c.median.text + " · today is drawn fainter, as it has not ended"),
      n.haltKey ? haltKey() : null]);
  }
  function housekeepingNode(k) {
    if (k.empty) return el("p", "hw-note", k.empty);
    return append(el("div"), [el("p", "hw-small", "Each repository's last run, against " + k.every + "; red is older."),
      append(el("table", "hw-tbl"), [append(el("tbody"), k.rows.map(function (r) {
        return append(el("tr"), [el("td", "mono", r.repository), el("td", "num " + r.tone, r.last), el("td", null, r.text)]);
      }))])]);
  }
  function mailNode(m) {
    if (m.empty) return el("p", "hw-note", m.empty);
    var kinds = append(el("p", "hw-kinds"), [el("span", "hw-small", "Letters " + m.week.text + ": ")].concat(m.week.kinds.map(function (k, i) {
      return append(el("span", "hw-kind"), [(i ? " · " : ""), el("b", null, String(k.n)), " " + k.kind]); })));
    var letters = barsNode(m.days, "Letters each day", function (d) { return d.letters; }, function (d) { return d.lettersFrac; }, m.maxLetters, "letters",
        function (d) { return d.lettersOver; }),
      words = barsNode(m.days, "Words each day", function (d) { return WL.tok(d.words); }, function (d) { return d.wordsFrac; }, WL.tok(m.maxWords), "words",
        function (d) { return d.wordsOver; });
    return append(el("div"), [kinds, letters, words,
      el("p", "hw-small", "A day with no letter is drawn as zero; today is fainter." + (m.lettersClipped || m.wordsClipped
        ? " A day far over the rest is drawn at the top with its figure." : "")), letters.haltKey ? haltKey() : null,
      el("p", "hw-line", m.wrongForm), el("p", "hw-line", m.unfiled)]);
  }
  // the review of #47 (screens 2): each order the top line counts, linked to its task on the Board, with what to do
  function itemsNode(top) {
    var ul = el("ul", "hw-items");
    top.items.forEach(function (it) {
      var a = el("a", "hw-it-o", it.order + (it.task ? " · " + it.task : ""));
      a.setAttribute("href", it.href);
      ul.appendChild(append(el("li", "hw-it " + it.tone), [a, " · ", el("span", "hw-it-w", it.what), it.age ? " · " + it.age : "",
        " · ", el("code", "hw-it-a", it.action)]));
    });
    var more = el("a", "hw-it-more", "the full lists, on the Board");
    more.setAttribute("href", top.more);
    return append(el("div", "hw-itbox"), [ul, more]);
  }
  function workTop() {
    var sec = el("div", "hw-top");
    if (S.work) {
      var v = WL.healthView(S.work);
      sec.appendChild(append(el("p", "hw-line1"), v.top.parts.map(function (p, i) {
        return append(el("span"), [i ? " · " : "", el("b", "hw-t " + p.tone, p.text)]); })));
      if (v.top.items.length) sec.appendChild(itemsNode(v.top));     // the review of #47 (screens 2): each one, named
      sec.appendChild(el("p", "hw-note", v.top.counts));            // the second review of #47: what it counts
      // v19.6: the pace (K1), a moved model (K3) and the subagent definitions (K2), under the orders the top line counts;
      // the first review of #49 (10c): its sample showed them drawn over each other and over the list
      // V20 (H5): a pace that holds is one of the reasons nothing moves, said once, in the reasons above
      var holding = !!(HL && S.work.health && S.work.health.pace && S.work.health.pace.holding);
      var notes = [v.pace && !holding ? append(el("p", "hw-pace"), [el("b", "hw-t " + v.pace.tone, v.pace.text)]) : null]
        .concat(v.models.map(function (m) { return el("p", "hw-small hw-model", m); }));
      if (v.subagents && (v.subagents.unmeasured || v.subagents.over.length))
        notes = notes.concat([v.subagents.unmeasured ? el("p", "hw-small", v.subagents.unmeasured) : null],
          v.subagents.over.map(function (o) { return el("p", "hw-small", o); }));
      if (notes.some(Boolean)) sec.appendChild(append(el("div", "hw-notes"), notes));
      append(sec, [append(el("div", "hw-grid"), [hwPanel("Waiting now, by age", [waitNode(v.waiting)]),
        hwPanel("Orders confirmed each day", [confirmedNode(v.confirmed)]),
        hwPanel("Housekeeping", [housekeepingNode(v.housekeeping)]),
        S.doc ? hwPanel("Mail", [mailNode(WL.mailView(S.doc, S.work.upgrades))]) : null])]);
    }
    return sec;
  }

  // v17.11 (K1): the page's last section: each summed-up kind's full list; the stuck letters by agent, oldest first
  function lastSection(P) {
    if (!P.layout.last.length) return null;
    var sec = el("section", "hb-panel hb-last");
    sec.setAttribute("aria-label", "The full lists");
    sec.appendChild(append(el("div", "hb-ph"), [el("h2", null, "The full lists")]));
    P.layout.last.forEach(function (L) {
      var box = el("div", "hb-lastk");
      box.id = "hb-last-" + L.kind;
      box.appendChild(el("h3", null, L.title));
      (L.groups || [{ agent: null, rows: L.rows }]).forEach(function (g) {
        if (g.agent) {
          var head = el("p", "hb-lasta", g.agent + " · " + g.rows.length);
          if (L.kind === "stuck" && window.FleetPoke) {      // v18.4 (K7): beside a stuck letter's agent
            var pk = el("button", "poke-btn", "Poke"), pkSaid = el("span", "poke-said");
            pk.type = "button";
            pkSaid.hidden = true;                             // H-11: a refusal, beside the button
            pk.addEventListener("click", function () { window.FleetPoke(g.agent, pk, pkSaid); });
            head.appendChild(pk);
            head.appendChild(pkSaid);
          }
          box.appendChild(head);
        }
        box.appendChild(foldList(L.kind + ":" + (g.agent || ""), g.rows, function (r) {
          return el("p", "hb-sig " + L.kind + (r.tone ? " " + r.tone : L.kind === "stuck" ? " red" : ""), r.text);
        }));
      });
      sec.appendChild(box);
    });
    return sec;
  }
  // v17.11 (K3): a list of its first 8 rows and "show all N"; open, it scrolls inside the same height (H.listBox), so no
  // other panel moves. The choice lasts while the page is open.
  function foldList(id, rows, draw) {
    var open = !!S.open[id], f = H.fold(rows, open), box = H.listBox(rows.length, open);
    var wrap = el("div", "hb-fold"), list = el("div", "hb-fold-rows" + (box.scroll ? " open" : ""));
    if (box.scroll) list.style.maxHeight = (box.rows * 1.7) + "em";
    f.shown.forEach(function (r) { list.appendChild(draw(r)); });
    wrap.appendChild(list);
    if (f.toggle) {
      var t = el("button", "hb-fold-t", f.toggle);
      t.type = "button";
      t.setAttribute("aria-expanded", open ? "true" : "false");
      t.setAttribute("data-hk", "fold:" + id);
      t.addEventListener("click", function () { S.open[id] = !S.open[id]; render(); });
      wrap.appendChild(t);
    }
    return wrap;
  }
  function fillSelects(b, P) {
    [b.cFrom, b.cTo].forEach(function (s, i) {
      if (s.children.length !== P.complete.length) {
        clear(s);
        P.complete.forEach(function (r) { var o = el("option", null, H.mmdd(r.d)); o.value = r.d; s.appendChild(o); });
      }
      s.value = i === 0 ? S.custom.from : S.custom.to;
    });
  }
  function focusKey() { var a = document.activeElement; return a && a.getAttribute ? a.getAttribute("data-hk") : null; }
  function restoreFocus(k) {
    if (!k || !document.querySelector) return;
    var n = document.querySelector('[data-hk="' + k + '"]');
    if (n && n.focus) n.focus();
  }
  function drawRecomputed() {
    var clock = document.getElementById("clock");
    if (!clock) return;
    if (!S.rc) { S.rc = el("span", "hb-rc"); clock.appendChild(S.rc); }
    var shown = viewShown(), t = S.doc && S.doc.recomputed_at;
    S.rc.hidden = !(shown && t);
    S.rc.textContent = t ? " · mail recomputed " + String(t).slice(11, 16) : "";
  }
  function viewShown() { var v = document.getElementById("view-health"); return !!v && !v.hidden; }

  // ---------------------------------------------------------------- headline (§4.1)
  function headline(P, W) {
    var sec = el("section", "hb-strip");
    sec.setAttribute("aria-label", "Headline");
    append(sec, [append(el("div", "hb-sh"), [el("h2", null, "Headline"), el("span", null, H.headlineText(P))])]);
    var grid = el("div", "hb-tiles");
    H.tiles(P, W).forEach(function (t) {
      var tile = el("div", "hb-tile" + (t.amber ? " amb" : "") + (t.lead ? " lead" : ""));
      append(tile, [el("span", "tk", t.key), append(el("span", "tv"), [el("b", null, t.value), el("span", null, t.unit)]),
        el("span", "tn", t.note), t.change ? el("span", "td " + t.change.tone, t.change.text) : null, spark(t)]);
      grid.appendChild(tile);
    });
    sec.appendChild(grid);
    return sec;
  }
  function spark(t) {
    var sp = t.spark;
    if (!sp) return null;
    var w = el("div", "spw");
    w.setAttribute("aria-hidden", "true");
    var y = append(el("div", "spy"), [el("span", null, sp.topText), el("span", null, sp.halfText), el("span", null, "0")]);
    var box = append(el("div", "spb"), [el("span", "gt")]);
    var g = sv("svg", { viewBox: "0 0 100 100", preserveAspectRatio: "none" });
    if (t.target) g.appendChild(sv("path", { "class": "tg", d: "M0 0 L100 0" }));
    if (sp.pts.length) g.appendChild(sv("path", { "class": "sl", d: sp.pts.map(function (p, i) { return (i ? "L" : "M") + (p.x * 100).toFixed(2) + " " + ((1 - p.y) * 100).toFixed(2); }).join(" ") }));
    box.appendChild(g);
    sp.pts.forEach(function (p, i) {
      var d = el("span", "dot" + (i === sp.pts.length - 1 ? " last" : ""));
      css(d, "left", pct(p.x)); css(d, "top", pct(1 - p.y));
      box.appendChild(d);
      // its real number beside it, inside the plot at the top edge (the tile's change line sits right above the plot)
      if (p.over) box.appendChild(css(el("span", "brk sp-brk" + (p.x > 0.6 ? " sp-brk-l" : ""), p.label), "left", pct(p.x)));
    });
    append(w, [y, box, append(el("div", "sx"), [el("span", null, sp.from), el("span", null, sp.lastText), el("span", null, sp.to)])]);
    return w;
  }

  // ---------------------------------------------------------------- the daily panel (§4.2-4.5)
  function hrow(lab, plot, side, cls) {
    return append(el("div", "hb-row" + (cls ? " " + cls : "")), [lab || el("div"), plot, side || el("div")]);
  }
  function lab(parts) { return append(el("div", "hb-lab"), parts); }
  function colLeft(cols, d) { var i = cols.findIndex(function (c) { return c.d === d; }); return i < 0 ? null : i / cols.length; }
  function daily(P, W, cols, sel, cmp) {
    var sec = el("section", "hb-panel hb-daily");
    var inboxTitle = "Daily mail and " + H.owner().name + "'s inbox";
    sec.setAttribute("aria-label", inboxTitle);
    var legend = append(el("div", "hb-legend"), [
      append(el("span"), [el("i", "lk files"), txt("letter files")]), append(el("span"), [el("i", "lk dist"), txt("distinct letters")]),
      append(el("span"), [el("i", "lk nw"), txt("not a working day")]), append(el("span"), [el("i", "lk era"), txt("average per working day between versions")]),
      sel ? append(el("span"), [el("i", "sw af"), txt(H.mmdd(sel.d) + ": after")]) : null,
      sel ? append(el("span"), [el("i", "sw b4"), txt("before")]) : null]);
    append(sec, [append(el("div", "hb-ph"), [el("h2", null, inboxTitle),
      el("span", null, "One column per day. Grey days had fewer than 20 letter files and are not in any average."), legend])]);
    var tb = el("div", "hb-tbody");
    var n = cols.length;
    // overlays shared by every chart: freeze bands, comparison bands, markers
    var frz = H.freezes(cols), marks = H.badges(P, cols, BADGE_GAP), bands = [];
    var haltNow = haltOf(), halts = HL ? cols.map(function (c, i) {     // V20 (H5): the halted days, by their minutes
      var m = HL.dayMinutes(haltNow, c.d);
      return m ? { x: i / n, w: Math.min(1, m / 1440) / n, title: c.d + ": " + HL.minutesText(m) } : null;
    }).filter(Boolean) : [];
    if (halts.length) legend.appendChild(haltKey());     // H-10: the hatch's key, when a day in the window has one
    if (cmp && sel) {
      if (cmp.before.length) bands.push(band(cols, cmp.before[0].d, sel.d, "b4"));
      if (cmp.after.length) bands.push(band(cols, sel.d, H.addDays(cmp.after[cmp.after.length - 1].d, 1), "af"));
    }
    function overlays(ch, label) {
      frz.forEach(function (f) {
        var s = css(css(el("span", "frz"), "left", pct(f.x0)), "width", pct(f.x1 - f.x0));
        if (label) s.appendChild(el("span", null, "freeze"));
        ch.appendChild(s);
      });
      bands.forEach(function (b) { if (b) ch.appendChild(css(css(el("span", "wb " + b.cls), "left", pct(b.x0)), "width", pct(b.x1 - b.x0))); });
      marks.forEach(function (m) {
        var x = colLeft(cols, m.u.d);
        ch.appendChild(css(el("span", "hbm" + (m.cls ? " " + m.cls : "") + (sel && m.u.d === sel.d ? " sel" : "")), "left", pct(x)));
      });
      halts.forEach(function (f) {                   // V20 (H5): each halted day, its share of the day hatched
        var s = css(css(el("span", "hb-hlt"), "left", pct(f.x)), "width", pct(f.w));
        s.title = f.title;
        ch.appendChild(s);
      });
    }
    // versions lane
    var lane = el("div", "hb-plot vlane");
    marks.forEach(function (m) {
      var x = colLeft(cols, m.u.d), on = sel && m.u.d === sel.d;
      var full = "v" + m.u.v + " · " + H.mmdd(m.u.d) + " · " + m.u.name + (m.u.proposed ? " (proposed)" : m.u.kind === "other" ? " (" + m.u.note + ")" : "");
      var bt = el("button", "vb" + (m.cls ? " " + m.cls : "") + (on ? " sel" : ""), "v" + m.u.v);
      bt.type = "button"; bt.title = full; bt.setAttribute("aria-label", full); bt.setAttribute("aria-pressed", on ? "true" : "false");
      bt.setAttribute("data-hk", "vb" + m.u.v);
      css(css(bt, "left", pct(x)), "top", m.row ? "28px" : "4px");
      bt.addEventListener("click", function () { select(m.u.d); });
      lane.appendChild(bt);
    });
    tb.appendChild(hrow(lab([el("span", "k", "Versions"), el("span", "sub", "upgrades listed below the chart")]), lane));
    // average per working day between versions
    var erow = el("div", "hb-plot erow");
    var str = H.stretches(P, cols);
    str.forEach(function (s) {
      var title = "Average letter files per working day, " + H.mmdd(s.from) + (s.to ? " to " + H.mmdd(H.addDays(s.to, -1)) : " on");
      var e = append(el("span", "eb" + (s.x1 - s.x0 < 0.12 ? " nr" : "")), [el("span", null, s.text)]);
      e.title = title;
      erow.appendChild(css(css(e, "left", pct(colStart(cols, s.from))), "width", pct(colEnd(cols, s.to) - colStart(cols, s.from))));
    });
    tb.appendChild(hrow(lab([el("span", "sub", "average per working day between versions")]), erow));
    // letter files per day
    var set = H.setOf(P, W.days, false), mailScale = H.chartScale(cols, [function (r) { return r.files; }, function (r) { return r.dist; }], S.full.mail);
    var top = mailScale.top;
    var mail = chart("mail", cols, top);
    overlays(mail, true);
    var sDist = H.series(cols, function (r) { return r.dist; }, top), sFiles = H.series(cols, function (r) { return r.files; }, top);
    lines(mail, [["dist", sDist.d], ["files", sFiles.d]]);
    points(mail, sFiles.pts, null);
    str.forEach(function (s) {
      var e = css(css(css(el("span", "era"), "left", pct(colStart(cols, s.from))), "width", pct(colEnd(cols, s.to) - colStart(cols, s.from))), "top", pct(1 - s.avg / top));
      mail.appendChild(e);
    });
    yLabels(mail, top, "int");
    var files = H.value("files", set), totFiles = W.days.reduce(function (a, r) { return a + r.files; }, 0);
    mail.setAttribute("role", "img");
    mail.setAttribute("aria-label", "Letter files per day, " + H.longDay(W.from) + " to " + H.longDay(W.to) + ". " + H.fmt(files, "int") + " per working day.");
    hits(mail, cols, "mail", function (r) {
      return [["letter files", r.files], ["distinct letters", r.dist], ["words of mail", H.kfmt(r.words || 0)],
        ["median letter", (r.med || 0) + " words"], ["letters to " + H.owner().name, r.toA]];
    });
    tb.appendChild(hrow(lab([el("span", "k", "Letter files per day"), fullSwitch("mail", mailScale), el("span", "big", H.fmt(files, "int")),
      el("span", "sub", "per working day · " + H.fmt(H.value("dist", set), "int") + " distinct · copy share " + H.fmt(H.value("copy", set), "pct")),
      el("span", "sub", H.fmt(H.value("words", set), "k") + " words of mail per working day")]), mail,
      append(el("div", "hb-side"), [el("span", "k", "In this window"),
        append(el("span"), [txt("median letter "), el("b", null, H.fmt(H.value("median", set), "words"))]),
        append(el("span"), [txt("over the 400-word cap "), el("b", null, H.fmt(H.value("over", set), "pct"))]),
        append(el("span"), [txt("letter files "), el("b", null, H.thousands(totFiles)), txt(" on "), el("b", null, String(W.days.length)), txt(" days")])])));
    // sent by
    var sndScale = H.chartScale(cols, H.GROUPS.map(function (g, i) { return function (r) { return r.wd && !r.today ? (r.snd || [])[i] : 0; }; }), S.full.snd);
    var stop = sndScale.top;
    var snd = chart("snd", cols, stop);
    overlays(snd, false);
    var ls = [];
    H.GROUPS.forEach(function (g, i) {
      var srs = H.series(cols, function (r) { return (r.snd || [])[i]; }, stop);
      ls.push(["g" + i, srs.d, COLORS[i]]);
      points(snd, srs.pts.filter(function (p) { return p.kind !== "nw"; }), COLORS[i]);
    });
    lines(snd, ls);
    yLabels(snd, stop, "int");
    hits(snd, cols, "snd", function (r) { return H.GROUPS.map(function (g, i) { return [H.SHORT[g], (r.snd || [])[i] || 0, COLORS[i]]; }); });
    var side = el("div", "hb-side sidel");
    H.senders(P, W, cols, stop).forEach(function (o) {
      var d = append(el("span", "dl"), [css(el("i"), "background", COLORS[o.i]), txt(o.short + " "), el("b", null, o.shareText)]);
      side.appendChild(css(d, "top", pct(o.y)));
    });
    tb.appendChild(hrow(lab([el("span", "k", "Sent by"), fullSwitch("snd", sndScale), el("span", "sub", "letter files per working day, by sender group; the label shows each group's share")]), snd, side, "snd"));
    // the owner's inbox
    var ib = H.inbox(P, W);
    var key = el("div", "hb-lgi");
    var styles = { tot: "tot", hands: "hands", dec: "dec", aw: "awr", none: "none" };
    ib.key.forEach(function (k) {
      var g = sv("svg", { viewBox: "0 0 26 10", "aria-hidden": "true" });
      g.appendChild(sv("path", { "class": "ln " + styles[k[0]], d: "M1 5 L25 5" }));
      key.appendChild(append(el("span", "lgk"), [g, txt(k[1] + " "), el("b", null, String(k[2]))]));
    });
    tb.appendChild(hrow(null, key, null, "keyrow"));
    var inbScale = H.chartScale(cols, [function (r) { return r.toA; }], S.full.inb), itop = inbScale.top;
    var inb = chart("inbox", cols, itop);
    overlays(inb, false);
    var tot = H.series(cols, function (r) { return r.toA; }, itop);
    lines(inb, [["tot", tot.d], ["hands", H.series(cols, function (r) { return (r.ask || [])[0]; }, itop).d],
      ["dec", H.series(cols, function (r) { return (r.ask || [])[1]; }, itop).d], ["awr", H.series(cols, function (r) { return (r.ask || [])[2]; }, itop).d],
      ["none", H.series(cols, function (r) { return (r.ask || [])[3]; }, itop).d]]);
    points(inb, tot.pts, null);
    yLabels(inb, itop, "int");
    hits(inb, cols, "inbox", function (r) {
      var a = r.ask || [0, 0, 0, 0];
      return [["letters to " + H.owner().name, r.toA], ["hands", a[0]], ["decision", a[1]], ["awareness", a[2]], ["no ask line", a[3]],
        ["words to " + H.owner().name, H.kfmt(r.wA || 0)], ["open at end of day", r.open === null || r.open === undefined ? "·" : r.open + (r.oldest ? " · oldest " + r.oldest + " d" : "")]];
    });
    var now = P.today || P.complete[P.complete.length - 1];
    var oldest = now && now.oldest;
    tb.appendChild(hrow(lab([el("span", "k", "Letters to " + H.owner().name), fullSwitch("inb", inbScale), el("span", "big", H.fmt(ib.toA, "dec1")),
      el("span", "sub", "per working day · " + H.fmt(ib.wA, "k1") + " words per day with any")]), inb,
      append(el("div", "hb-side"), [el("span", "k", "Open now"), el("span", "big amb", now && now.open !== null && now.open !== undefined ? String(now.open) : "—"),
        oldest ? append(el("span"), [txt("oldest "), el("span", "amb", oldest + " d"), txt(", from " + H.longDay(H.addDays(now.d, -oldest)))]) : null,
        append(el("span"), [txt("asks in window "), el("b", null, ib.kinds[0] + " hands · " + ib.kinds[1] + " decision · " + ib.kinds[2] + " awareness · " + ib.kinds[3] + " none")])])));
    // open at end of day, and the shared axis
    var nums = el("div", "hb-plot nums");
    nums.setAttribute("aria-hidden", "true");
    H.openRow(cols).forEach(function (o, i) { nums.appendChild(css(el("span", o.amber ? "amb" : null, o.text), "left", pct((i + 0.5) / n))); });
    tb.appendChild(hrow(lab([el("span", "sub", "open at end of day")]), nums, null, "numsrow"));
    var ticks = el("div", "hb-plot ticks");
    ticks.setAttribute("aria-hidden", "true");
    H.axis(cols).forEach(function (a) {
      ticks.appendChild(css(append(el("span", a.now ? "tnow" : [a.nw ? "nw" : "", a.a === "Mon" || cols.length <= 11 ? "" : "mid"].join(" ").trim() || null), [el("span", "ta", a.a), el("span", "tb", a.b)]), "left", pct(a.x)));
    });
    tb.appendChild(hrow(null, ticks));
    // the upgrades in the window, by version
    var uk = el("div", "hb-uk");
    marks.forEach(function (m) {
      var u = m.u, tg = H.tagOf(u), on = sel && u.d === sel.d;
      var bt = append(el("button", on ? "sel" : null), [el("span", "v", "v" + u.v), el("span", "d", H.mmdd(u.d)),
        append(el("span", u.kind === "other" ? "other" : null), [txt(u.name), tg ? el("span", "t" + (tg.cls ? " " + tg.cls : ""), tg.text) : null])]);
      bt.type = "button"; bt.setAttribute("aria-pressed", on ? "true" : "false"); bt.setAttribute("data-hk", "uk" + u.v);
      bt.addEventListener("click", function () { select(u.d); });
      uk.appendChild(bt);
    });
    tb.appendChild(hrow(lab([el("span", "k", "Upgrades"), el("span", "sub", "in this window, by version")]), uk, null, "ukrow"));
    sec.appendChild(tb);
    drawHover();
    return sec;
  }
  function colStart(cols, d) { var i = cols.findIndex(function (c) { return c.d >= d; }); return i < 0 ? 1 : i / cols.length; }
  function colEnd(cols, d) { if (d === null || d === undefined) return 1; return colStart(cols, d); }
  function band(cols, from, toExcl, cls) {
    var x0 = colStart(cols, from), x1 = colStart(cols, toExcl);
    return x1 > x0 ? { x0: x0, x1: x1, cls: cls } : null;
  }
  function chart(kind, cols, top) {
    var ch = el("div", "hb-plot ch k-" + kind);
    ch.appendChild(css(el("span", "hg"), "top", "50%"));
    ch.appendChild(css(el("span", "hg"), "top", "0%"));
    ch._top = top; ch._kind = kind;
    return ch;
  }
  function lines(ch, list) {
    var g = sv("svg", { "class": "lc", viewBox: "0 0 1000 100", preserveAspectRatio: "none", "aria-hidden": "true" });
    list.forEach(function (l) {
      if (!l[1]) return;
      var p = sv("path", { "class": "ln " + l[0], d: l[1] });
      if (l[2]) p.style.stroke = l[2];
      g.appendChild(p);
    });
    ch.appendChild(g);
  }
  function points(ch, pts, color) {
    pts.forEach(function (p) {
      if (p.y === null) return;
      var s = el("span", "pt" + (p.kind === "nw" ? " nw" : p.kind === "td" ? " td" : ""));
      s.setAttribute("aria-hidden", "true");
      if (color) s.style.setProperty ? s.style.setProperty("--c", color) : (s.style["--c"] = color);
      ch.appendChild(css(css(s, "left", pct(p.x)), "top", pct(p.y)));
      if (p.over) ch.appendChild(css(el("span", "brk", p.label), "left", pct(p.x)));   // v17.11 (K2): its real number
    });
  }
  // v17.11 (K2): the chart's "full scale" switch, shown while a point is over the top or the switch is on; the choice
  // lasts while the page is open.
  function fullSwitch(id, scale) {
    if (!scale.clipped && !S.full[id]) return null;
    var b = el("button", "hb-full", S.full[id] ? "fitted scale" : "full scale");
    b.type = "button";
    b.setAttribute("aria-pressed", S.full[id] ? "true" : "false");
    b.setAttribute("data-hk", "full:" + id);
    b.addEventListener("click", function () { S.full[id] = !S.full[id]; render(); });
    return b;
  }
  function yLabels(ch, top) {
    ch.appendChild(css(el("span", "yl", H.scaleText(top / 2, "int")), "top", "50%"));
    ch.appendChild(css(el("span", "yl", H.scaleText(top, "int")), "top", "0%"));
  }
  // §4.5: one transparent full-height button per day; hover, focus or tap highlights the column in all three charts.
  var CHARTS = {};
  function hits(ch, cols, kind, rows) {
    var g = el("div", "hits");
    css(g, "gridTemplateColumns", "repeat(" + cols.length + ", minmax(0, 1fr))");
    cols.forEach(function (r, i) {
      var b = el("button", "hit");
      b.type = "button";
      b.setAttribute("aria-label", H.longDay(r.d) + ", " + H.status(r) + ": " + rows(r).map(function (x) { return x[1] + " " + x[0]; }).join(", "));
      b.setAttribute("data-hk", kind + "-" + r.d);
      ["pointerenter", "focus", "click"].forEach(function (ev) { b.addEventListener(ev, function () { if (S.hover !== i) { S.hover = i; drawHover(); } }); });
      g.appendChild(b);
    });
    g.addEventListener("pointerleave", function () { if (S.hover !== null) { S.hover = null; drawHover(); } });
    ch._hov = el("span", "hov"); ch._tip = el("div", "tip");
    ch._hov.hidden = true; ch._tip.hidden = true;
    ch._cols = cols; ch._rows = rows;
    append(ch, [ch._hov, ch._tip, g]);
    CHARTS[kind] = ch;
  }
  function drawHover() {
    Object.keys(CHARTS).forEach(function (k) {
      var ch = CHARTS[k], i = S.hover, cols = ch._cols;
      if (!cols) return;
      var on = i !== null && i >= 0 && i < cols.length;
      ch._hov.hidden = !on; ch._tip.hidden = !on;
      if (!on) return;
      var r = cols[i], n = cols.length;
      css(css(ch._hov, "left", pct(i / n)), "width", pct(1 / n));
      clear(ch._tip);
      ch._tip.appendChild(el("b", null, H.longDay(r.d) + " · " + H.status(r)));
      ch._rows(r).forEach(function (x) {
        var name = el("span", null, x[0]);
        if (x[2]) name.insertBefore(css(el("i", "ck"), "background", x[2]), name.firstChild || null);
        ch._tip.appendChild(append(el("div", "r"), [name, el("span", null, String(x[1]))]));
      });
      if ((i + 0.5) / n > 0.5) { css(ch._tip, "left", "auto"); css(ch._tip, "right", "calc(" + pct(1 - i / n) + " + 8px)"); }
      else { css(ch._tip, "right", "auto"); css(ch._tip, "left", "calc(" + pct((i + 1) / n) + " + 8px)"); }
    });
  }

  // ---------------------------------------------------------------- routing and conventions (§4.6, §4.7)
  function routingPanel(P, W) {
    var R = H.routing(P, W), sec = el("section", "hb-panel");
    sec.setAttribute("aria-label", "Routing health");
    append(sec, [append(el("div", "hb-ph"), [el("h2", null, "Routing health"),
      el("span", null, "who writes to whom · letter files · " + W.wd.length + " working days · " + H.mmdd(W.from) + " → " + H.mmdd(W.to))])]);
    var rb = el("div", "hb-rbody"), left = el("div");
    var mx = el("div", "mx");
    mx.setAttribute("role", "table");
    mx.setAttribute("aria-label", "Letter files by sender group (rows) and recipient mailbox group (columns) in this window");
    var names = H.GROUPS.map(function (g) { return g; });
    function role(n, r) { n.setAttribute("role", r); return n; }
    mx.appendChild(role(el("span", "mxl cx", "from ↓ to →"), "columnheader"));
    names.forEach(function (g) { mx.appendChild(role(el("span", "mxl cx", H.SHORT[g]), "columnheader")); });
    names.forEach(function (g, i) {
      mx.appendChild(role(append(el("span", "mxl"), [el("span", "lg", g), el("span", "sm", H.SHORT[g])]), "rowheader"));
      for (var j = 0; j < 7; j++) {
        var c = R.cells[i * 7 + j];
        var cell = el("span", "cl" + (c.level ? " l" + c.level : " z") + (c.out ? " out" : ""), c.text);
        cell.setAttribute("title", g + " → " + names[j] + ": " + c.v + " letter files");
        cell.setAttribute("role", "cell");
        mx.appendChild(cell);
      }
    });
    var key = append(el("div", "mxk"), [append(el("span"), [txt("fewer "), append(el("span", "ramp"), [el("i", "l1"), el("i", "l2"), el("i", "l3"), el("i", "l4")]), txt(" more")]),
      append(el("span"), [el("i", "sw"), txt("outlined: between fleet agents")])]);
    append(left, [mx, key, sessionsBlock(P, W)]);
    var rn = el("div", "rn");
    // v11: no "work released by the orchestrator": under v10 only the orchestrator sends work orders
    function rl(name, val, em) { return append(el("div", "rl"), [el("span", null, name), append(el("span"), [el("b", null, val), em ? el("em", null, em) : null])]); }
    append(rn, [rl("Orchestrator on the letter", H.fmt(R.orch, "pct"), "of " + H.thousands(R.between) + " between agents"),
      rl("Plan traffic", H.fmt(R.plan, "pct")), rl("Trade to trade", H.thousands(R.t2t), "letters"), rl("Inspector activity", H.thousands(R.insp), "letters")]);
    append(rb, [left, rn]);
    sec.appendChild(rb);
    return sec;
  }
  function sessionsBlock(P, W) {
    var S2 = H.sessions(P, W), box = el("div", "dsx");
    append(box, [append(el("div", "dsh"), [el("span", "k", "Design sessions"), el("span", null, S2.head)])]);
    var t = el("div", "dst");
    t.setAttribute("role", "table");
    ["Session", "From it", "To it", "Last letter"].forEach(function (h, i) { t.appendChild(el("span", "dhd" + (i ? " n" : ""), h)); });
    var openS = !!S.open.sessions, fs = H.fold(S2.rows, openS);        // v17.11 (K3): the table folds at 8 rows
    fs.shown.forEach(function (o) {
      append(t, [append(el("span", "nm"), [txt(o.name), o.isNew ? el("span", "new", "NEW") : null]), el("span", "n", H.thousands(o.from)),
        el("span", "n", H.thousands(o.to)), el("span", "n", o.lastText)]);
    });
    append(t, [el("span", "tot", "all sessions"), el("span", "n tot", H.thousands(S2.total.from)), el("span", "n tot", H.thousands(S2.total.to)), el("span", "tot")]);
    box.appendChild(t);
    if (fs.toggle) {
      var tg = el("button", "hb-fold-t", fs.toggle);
      tg.type = "button";
      tg.setAttribute("aria-expanded", openS ? "true" : "false");
      tg.setAttribute("data-hk", "fold:sessions");
      tg.addEventListener("click", function () { S.open.sessions = !S.open.sessions; render(); });
      box.appendChild(tg);
    }
    return box;
  }
  function conventionsPanel(P, W) {
    var sec = el("section", "hb-panel");
    sec.setAttribute("aria-label", "Conventions and work orders");
    append(sec, [append(el("div", "hb-ph"), [el("h2", null, "Conventions and work orders"),
      el("span", null, W.wd.length + " working days · " + H.mmdd(W.from) + " → " + H.mmdd(W.to))])]);
    var cv = el("div", "cv");
    H.conventions(P, W).forEach(function (c) {
      append(cv, [append(el("div", "cr"), [el("span", "n", c.name), el("b", null, c.text),
        append(el("span", "cbar"), [css(el("i"), "width", pct(Math.max(0, Math.min(1, c.v === null ? 0 : c.v))))]), el("span", "cxt", c.ctx)])]);
      if (c.letters && c.letters.length) cv.appendChild(stemList(c.id, c.letters));
    });
    sec.appendChild(cv);
    return sec;
  }

  // The letters from the wrong sender, or to the wrong mailbox, by their names' parts (the owner, 18:42): never a body
  // or an ask line. A letter in the owner's mailbox links to it in Mail; Mail has no page for the others.
  // v17.11 (K3): rows that differ only by date are one row with a count, opening to the dates; the list folds at 8.
  function stemList(id, letters) {
    var ul = foldList(id, H.groupLetters(letters), function (g) {
      // a stem from the wrong sender names its stem; a letter in the wrong format its sender, mailbox and header found
      var li = el("div", "stem-li");
      if (g.mail_id) { var a = el("a", null, g.text); a.setAttribute("href", "#/mail/" + encodeURIComponent(g.mail_id)); li.appendChild(a); }
      else if (g.count > 1) {
        var key = id + "@" + g.text, open = !!S.open[key], b = el("button", "stem-dates", g.text);
        b.type = "button";
        b.setAttribute("aria-expanded", open ? "true" : "false");
        b.setAttribute("data-hk", "dates:" + key);
        b.addEventListener("click", function () { S.open[key] = !S.open[key]; render(); });
        li.appendChild(b);
        if (open) li.appendChild(el("span", "stem-d", g.dates.map(H.mmdd).join(", ")));
      } else li.appendChild(el("span", null, g.text));
      return li;
    });
    ul.classList.add("stem-list");
    ul.setAttribute("aria-label", "Letters, by their names' parts");
    return ul;
  }

  // ---------------------------------------------------------------- upgrades (§4.8)
  function upgradesPanel(P, sel) {
    var sec = el("section", "hb-panel hb-ups");
    sec.setAttribute("aria-label", "Upgrades");
    var h = el("span");
    append(h, [txt("from the factory's installs, named by the decision notes' "), el("code", null, "factory:"), txt(" lines · each compared on up to 4 working days either side")]);
    append(sec, [append(el("div", "hb-ph"), [el("h2", null, "Upgrades"), h])]);
    if (P.kit) {                                  // v14 (K6): the releases this factory has not installed yet
      var kb = append(el("div", "hb-kit"), [el("strong", null, P.kit.line)]);
      if (P.kit.installed) kb.appendChild(el("div", "hb-kit-m", P.kit.installed));                // v15.3
      P.kit.missed.forEach(function (m) { kb.appendChild(el("div", "hb-kit-m", m.release + " · " + m.title)); });
      (P.kit.trials || []).forEach(function (t) { kb.appendChild(el("div", "hb-kit-m", t)); });   // v15 (K6)
      if (P.store) kb.appendChild(el("div", "hb-kit-m", P.store));                               // v15 (K8)
      sec.appendChild(kb);
    }
    (P.notInstalled || []).forEach(function (t) { sec.appendChild(el("div", "hb-kit-m", t)); });   // v15.3
    var ug = el("div", "ug"), list = el("div", "ulist");
    P.ups.slice().reverse().forEach(function (u) {
      var tg = H.tagOf(u), on = sel && u.d === sel.d;
      var bt = el("button", "ui" + (on ? " sel" : "") + (u.kind === "other" ? " other" : ""));
      bt.type = "button"; bt.setAttribute("aria-pressed", on ? "true" : "false"); bt.setAttribute("data-hk", "ui" + u.v);
      if (u.hover) bt.title = u.hover;                                                               // v15.3
      append(bt, [append(el("span", "dt"), [el("span", "vv", "v" + u.v), txt(H.mmdd(u.d))]),
        append(el("span", "nmu"), [txt(u.name), tg ? el("span", "tg" + (tg.cls ? " " + tg.cls : ""), tg.text) : null]),
        el("span", "mv", H.movesText(u))]);
      bt.addEventListener("click", function () { select(u.d); });
      list.appendChild(bt);
    });
    var card = el("div", "ucard");
    if (!sel) card.appendChild(el("p", "cempty", "Select an upgrade to compare the working days before and after it."));
    else {
      var c = H.card(P, sel);
      var dl = el("dl", "cwin");
      append(dl, [append(el("dt"), [el("i", "sw b4"), txt("Before")]), el("dd", null, c.beforeText),
        append(el("dt"), [el("i", "sw af"), txt("After")]), el("dd", null, c.afterText)]);
      append(card, [el("span", "ck", c.kicker), el("h3", "ct", c.title), dl]);
      if (c.rows.length) {
        var ba = el("div", "ba");
        ba.setAttribute("role", "table");
        ba.appendChild(append(el("div", "bar0"), [el("span", null, "Should move"), el("span", null, "Before"), el("span", null, "After"), el("span", null, "Change")]));
        c.rows.forEach(function (r) { ba.appendChild(append(el("div", "brw"), [el("span", null, r.label), el("span", null, r.before), el("span", null, r.after), el("span", r.tone, r.change)])); });
        card.appendChild(ba);
      }
      if (c.note) card.appendChild(el("p", "warn", c.note));
    }
    append(ug, [list, card]);
    sec.appendChild(ug);
    return sec;
  }

  // ---------------------------------------------------------------- app.js hooks
  window.FleetHealth = {
    // ctx: {mono(): monotonic ms}. Called when the Health view opens; reads /api/health unless a read is fresh.
    show: function (ctx) {
      S.ctx = ctx;
      if (!S.doc || S.state === "fail" || ctx.mono() - (S.readAt || 0) >= RELOAD_MS) fetchDoc();
      else render();
      fetchDevices();                                  // v16.4
    },
    // Once a second while the view is shown: re-read when the last read is older than RELOAD_MS.
    tick: function (ctx) {
      S.ctx = ctx;
      if (S.P && JSON.stringify(haltOf()) !== S.haltSig) render();     // V20 (H5): a halt or a resume, at once
      if (S.readAt !== null && ctx.mono() - S.readAt >= RELOAD_MS) fetchDoc();
      drawRecomputed();
    },
    hide: function () { drawRecomputed(); },
    _state: S
  };
})();
