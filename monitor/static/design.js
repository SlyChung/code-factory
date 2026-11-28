// The Design screen (v17.2, K3). Reads GET /api/design (built with the Roadmap, from the vault's Questions/<goal>/
// notes) and draws, from the top: the headline (the current goal's design gaps found in build per requirement, so far,
// against the last finished goal's), a row per goal in phase order, the kinds over the phases with the selected phase's
// counts, the current goal's open questions, and the next goal. Read-only; createElement only. app.js calls
// FleetDesign.show(ctx, goal) when the view opens, changed(ctx) on a new board build, and tick(ctx) once a second.
(function () {
  "use strict";
  var D = window.DesignLogic;
  var RELOAD_MS = 60000;
  var SVGNS = "http://www.w3.org/2000/svg";
  var KIND_COLOR = { silent: "var(--a-code)", contradiction: "var(--bad)", interface: "var(--a-mail)", untestable: "var(--a-tests)",
    prerequisite: "var(--a-spec)", ruling: "var(--a-review)", other: "var(--muted)" };
  var S = { doc: null, state: "idle", error: null, readAt: null, seq: 0, ctx: null, goal: null };

  function el(tag, cls, text) { var n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; }
  function append(p, kids) { kids.forEach(function (k) { if (k) p.appendChild(typeof k === "string" ? document.createTextNode(k) : k); }); return p; }
  function clear(n) { while (n.firstChild) n.removeChild(n.firstChild); }
  function link(href, cls, text) { var a = el("a", cls, text); a.setAttribute("href", href); return a; }
  function section(title, kids) { return append(el("section", "dz-sec"), [el("h3", "dz-h", title)].concat(kids)); }
  function body() { return document.getElementById("body-design"); }
  function shown() { var v = document.getElementById("view-design"); return !!v && !v.hidden; }

  function fetchDoc() {
    if (typeof fetch !== "function") return;
    var seq = ++S.seq;
    S.readAt = S.ctx ? S.ctx.mono() : 0;
    if (!S.doc) S.state = "loading";
    fetch("/api/design", { cache: "no-store" }).then(function (r) {
      return r.json().then(function (j) { return j; }, function () { return null; }).then(function (j) {
        if (!r.ok) throw new Error((j && j.error) || "status " + r.status);
        return j;
      });
    }).then(function (d) {
      if (seq !== S.seq) return;
      if (!d || !Array.isArray(d.phases)) throw new Error("bad design document");
      S.doc = d; S.state = "ok"; S.error = null;
      render();
    }).catch(function (e) {
      if (seq !== S.seq) return;
      S.state = "fail"; S.error = (e && e.message) || "unavailable";
      render();
    });
    render();
  }

  function selected() {
    var rows = (S.doc && S.doc.kinds && S.doc.kinds.phases) || [];
    if (S.goal && rows.some(function (p) { return p.goal === S.goal; })) return S.goal;
    var cur = S.doc && S.doc.headline && S.doc.headline.current;
    return cur ? cur.goal : (rows.length ? rows[rows.length - 1].goal : null);
  }

  function headNode(d) {
    var h = D.headline(d);
    return append(el("div", "dz-head"), [el("p", "dz-big", h.text), h.change ? el("p", "dz-change " + h.tone, h.change) : null]);
  }

  function phasesNode(d) {
    var rows = D.phaseRows(d);
    if (!rows.length) return el("p", "dz-note", "No goal on the board yet.");
    var t = el("table", "dz-table");
    var heads = ["Phase", "Goal", "State", "Requirements", "Found in review", "Found in build", "Build per requirement",
      "Catch rate", "Gap hunt", "Backfilled"];
    append(t, [append(el("thead"), [append(el("tr"), heads.map(function (h) { return el("th", null, h); }))])]);
    var tb = el("tbody"), pick = selected();
    rows.forEach(function (r) {
      var tr = el("tr", r.goal === pick ? "on" : null);
      append(tr, [el("td", null, r.phase), append(el("td"), [link(r.href, "dz-goal", r.goal)]), el("td", null, r.state),
        el("td", "dz-num", r.requirements), el("td", "dz-num", r.review), el("td", "dz-num", r.build), el("td", "dz-num", r.perReq),
        el("td", "dz-num", r.catchRate), el("td", null, r.hunt), el("td", "dz-mark", r.backfilledText)]);
      if (r.title) tr.title = r.title;
      tb.appendChild(tr);
    });
    t.appendChild(tb);
    return append(el("div", "dz-scroll"), [t]);
  }

  function kindsNode(d) {
    var c = D.kindChart(d);
    if (!c.phases.length) return el("p", "dz-note", "No phase finished or under way yet.");
    var pick = selected();
    var plot = el("div", "dz-plot");
    var g = document.createElementNS(SVGNS, "svg");
    g.setAttribute("viewBox", "0 0 100 100"); g.setAttribute("preserveAspectRatio", "none"); g.setAttribute("class", "dz-lines");
    g.setAttribute("role", "img");
    g.setAttribute("aria-label", "Gaps found in build per requirement, by kind, over the phases");
    c.series.forEach(function (s) {
      var pts = s.points.filter(function (p) { return p.value !== null; });
      if (!pts.length || !pts.some(function (p) { return p.value; })) return;
      var pl = document.createElementNS(SVGNS, "polyline");
      pl.setAttribute("points", pts.map(function (p) { return p.x.toFixed(2) + "," + (100 - p.y).toFixed(2); }).join(" "));
      pl.setAttribute("class", "dz-line" + (s.through ? " through" : ""));
      pl.setAttribute("style", "stroke: " + KIND_COLOR[s.kind]);
      g.appendChild(pl);
    });
    var axis = el("div", "dz-axis");           // the review of #23 (item 3): an axis with values
    axis.setAttribute("aria-hidden", "true");
    c.ticks.forEach(function (t) {
      var tick = el("span", "dz-yt", t.label);
      tick.style.bottom = t.pct.toFixed(2) + "%";
      var line = el("i", "dz-grid");
      line.style.bottom = t.pct.toFixed(2) + "%";
      append(axis, [line, tick]);
    });
    var cols = el("div", "dz-cols");
    c.phases.forEach(function (goal) {
      var b = el("a", "dz-col" + (goal === pick ? " on" : ""), goal);
      b.setAttribute("href", "#/design?goal=" + encodeURIComponent(goal));
      cols.appendChild(b);
    });
    append(plot, [axis, g, cols]);
    var key = el("div", "dz-key");
    c.series.forEach(function (s) {
      var sw = el("i", "dz-sw");
      sw.style.background = KIND_COLOR[s.kind];
      key.appendChild(append(el("span", s.through ? "through" : null), [sw, s.kind]));
    });
    var t = el("table", "dz-table dz-kt");
    append(t, [append(el("thead"), [append(el("tr"), [el("th", null, pick || ""), el("th", null, "Found in review"),
      el("th", null, "Found in build"), el("th", null, "")])])]);
    var tb = el("tbody");
    D.kindTable(d, pick).forEach(function (r) {
      tb.appendChild(append(el("tr", r.through ? "through" : null), [el("td", null, r.kind), el("td", "dz-num", String(r.review)),
        el("td", "dz-num", String(r.build)), el("td", "dz-flag", r.through ? "keeps getting through" : "")]));
    });
    t.appendChild(tb);
    var note = D.throughText(d);
    return append(el("div", "dz-kinds"), [append(el("div", "dz-chart"), [plot, key]), append(el("div", "dz-scroll"), [t]),
      note ? el("p", "dz-through", note) : null]);
  }

  function openNode(d) {
    var rows = D.openRows(d);
    if (!rows.length) return el("p", "dz-note", "No open question in the current goal.");
    var ul = el("ul", "dz-open");
    rows.forEach(function (q) {
      var li = el("li");
      append(li, [el("span", "dz-qt", q.title), el("span", "dz-chip", q.kind), el("span", "dz-chip", q.found),
        el("span", "dz-age", q.age)]);
      if (q.tasks.length) {
        var parks = el("span", "dz-parks", "parks ");
        q.tasks.forEach(function (t, i) { append(parks, [i ? ", " : null, link(t.href, null, t.id)]); });
        li.appendChild(parks);
      }
      li.appendChild(el("code", "dz-path", q.path));
      ul.appendChild(li);
    });
    return ul;
  }

  function defaultsNode(d) {                    // v18.5 (K2)
    var rows = D.defaultsRows(d);
    if (!rows.length) return el("p", "dz-note", "No provisional decision yet.");
    var t = append(el("table", "dz-table"), [append(el("thead"), [append(el("tr"), [el("th", null, "Goal"),
      el("th", null, "Kind"), el("th", null, "Made"), el("th", null, "Confirmed"), el("th", null, "Overturned"),
      el("th", null, "Median to an answer")])])]);
    var tb = el("tbody");
    rows.forEach(function (r) {
      tb.appendChild(append(el("tr"), [el("td", null, r.goal), el("td", null, r.kind), el("td", "dz-num", String(r.made)),
        el("td", "dz-num", String(r.confirmed)), el("td", "dz-num", String(r.overturned)), el("td", "dz-num", r.median)]));
    });
    t.appendChild(tb);
    return append(el("div", "dz-scroll"), [t]);
  }

  function nextNode(d) {
    var n = D.nextView(d);
    if (!n) return el("p", "dz-note", "No goal planned after this one.");
    var box = el("div", "dz-next tone-" + n.tone);
    append(box, [el("p", "dz-nt", n.title)].concat(n.lines.map(function (l) { return el("p", null, l); })));
    return box;
  }

  function render() {
    var b = body();
    if (!b) return;
    clear(b);
    if (S.state === "fail" && !S.doc) { b.appendChild(el("p", "dz-note bad", "Design unavailable: " + S.error)); return; }
    if (!S.doc) { b.appendChild(el("p", "dz-note", "Reading the design notes…")); return; }
    var d = S.doc;
    append(b, [headNode(d), section("Phases", [phasesNode(d)]), section("By kind", [kindsNode(d)]),
      section("Open questions", [openNode(d)]), section("Defaults against rulings", [defaultsNode(d)]),
      section("Next goal", [nextNode(d)]),
      S.state === "fail" ? el("p", "dz-note bad", "Refresh failed: " + S.error + " (showing the last read)") : null]);
  }

  window.FleetDesign = {
    show: function (ctx, goal) {
      S.ctx = ctx; S.goal = goal || null;
      if (!S.doc || S.state === "fail" || !S.readAt || ctx.mono() - S.readAt >= RELOAD_MS) fetchDoc(); else render();
    },
    changed: function (ctx) { S.ctx = ctx; if (shown()) fetchDoc(); },      // a new board build: the notes may have moved
    hide: function () { /* nothing runs while hidden */ },
    tick: function (ctx) { if (shown() && S.readAt !== null && ctx.mono() - S.readAt >= RELOAD_MS) fetchDoc(); }
  };
})();
