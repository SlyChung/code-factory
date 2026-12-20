// The Design screen (v17.2, K3). Reads GET /api/design (built with the Roadmap, from the vault's Questions/<goal>/
// notes) and draws, from the top: the headline (the current goal's design gaps found in build per requirement, so far,
// against the last finished goal's), a row per goal in phase order, the kinds over the phases with the selected phase's
// counts, the current goal's open questions, and the next goal. Read-only; createElement only. app.js calls
// FleetDesign.show(ctx, goal) when the view opens, changed(ctx) on a new board build, and tick(ctx) once a second.
// v19.5 (K4): with the board's record (GET /api/work) the screen reads the work document: the headline (gaps found in
// build per requirement, this phase against the last), the phases as a table, the unplanned board in small, open gaps
// over fourteen days with a mark at each change order, the open phase by kind, the resolution doc, open questions
// with the orders each holds, and change orders. The defaults against rulings and the next goal stay from
// /api/design. Without a record, the v17.2 screen stays.
(function () {
  "use strict";
  var D = window.DesignLogic;
  var W = window.WorkLogic;
  var RELOAD_MS = 60000;
  var SVGNS = "http://www.w3.org/2000/svg";
  var KIND_COLOR = { silent: "var(--a-code)", contradiction: "var(--bad)", interface: "var(--a-mail)", untestable: "var(--a-tests)",
    prerequisite: "var(--a-spec)", ruling: "var(--a-review)", other: "var(--muted)" };
  var S = { doc: null, state: "idle", error: null, readAt: null, seq: 0, ctx: null, goal: null, work: null };

  function el(tag, cls, text) { var n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; }
  function append(p, kids) { kids.forEach(function (k) { if (k) p.appendChild(typeof k === "string" ? document.createTextNode(k) : k); }); return p; }
  function clear(n) { while (n.firstChild) n.removeChild(n.firstChild); }
  function link(href, cls, text) { var a = el("a", cls, text); a.setAttribute("href", href); return a; }
  function section(title, kids) { return append(el("section", "dz-sec"), [el("h3", "dz-h", title)].concat(kids)); }
  function body() { return document.getElementById("body-design"); }
  function shown() { var v = document.getElementById("view-design"); return !!v && !v.hidden; }

  function fetchWork() {
    fetch("/api/work", { cache: "no-store" }).then(function (r) { return r.ok ? r.json() : null; }).then(function (w) {
      S.work = w && Array.isArray(w.phases) ? w : null;
      render();
    }).catch(function () { S.work = null; render(); });
  }

  function fetchDoc() {
    if (typeof fetch !== "function") return;
    fetchWork();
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

  // ---------------------------------------------------------------- v19.5 (K4)
  function table(head, rows, numeric) {
    var t = el("table", "dz-table");
    append(t, [append(el("thead"), [append(el("tr"), head.map(function (h) { return el("th", null, h); }))])]);
    var tb = el("tbody");
    rows.forEach(function (cells) {
      tb.appendChild(append(el("tr"), cells.map(function (c, i) { return el("td", numeric && numeric(i) ? "dz-num" : null, c); })));
    });
    t.appendChild(tb);
    return append(el("div", "dz-scroll"), [t]);
  }

  function seriesNode(s) {
    if (s.empty) return el("p", "dz-note", s.empty);
    var n = el("div", "dz-series");
    var plot = el("div", "dz-splot");
    plot.setAttribute("role", "img");
    plot.setAttribute("aria-label", "Open gaps at each day's end, the last fourteen days: " +
      s.days.map(function (d) { return d.day.slice(5) + " " + d.open; }).join(", "));
    var axis = append(el("div", "dz-sy"), [el("span", "dz-sy-t", String(s.max)), el("span", "dz-sy-n", s.axis), el("span", "dz-sy-b", "0")]);
    var cols = el("div", "dz-scols");
    var marked = {};
    s.marks.forEach(function (m) { marked[m.day] = (marked[m.day] ? marked[m.day] + "; " : "") + m.text; });
    var HL = window.HaltLogic, halt = S.ctx && S.ctx.halt ? S.ctx.halt() : null, anyHalt = false;
    s.days.forEach(function (d) {
      var hm = HL ? HL.minutesText(HL.dayMinutes(halt, d.day)) : null;      // V20 (H5): a halted day, with its minutes
      var c = el("div", "dz-scol" + (marked[d.day] ? " mark" : "") + (hm ? " halt" : ""));
      c.title = d.day + ": " + W.plural(d.open, "gap") + " open" + (marked[d.day] ? " · change order " + marked[d.day] : "") +
        (hm ? " · " + hm : "");
      var bar = el("i", "dz-sbar"), area = el("div", "dz-sarea");
      bar.style.height = Math.round(d.frac * 100) + "%";
      if (hm) { area.style.backgroundSize = HL.shareSize(halt, d.day); anyHalt = true; }   // H-10: the day's share hatched
      append(c, [append(area, [bar, el("span", "dz-sv", d.open ? String(d.open) : "")]), el("span", "dz-sd", d.day.slice(8))]);
      cols.appendChild(c);
    });
    append(plot, [axis, cols]);
    n.appendChild(plot);
    if (anyHalt) {                    // H-10 of the halt review: the one key for the halted hatch
      var ki = el("i", "lg-halt");
      ki.setAttribute("aria-hidden", "true");
      n.appendChild(append(el("span", "lg-halt-key"), [ki, HL.KEY]));
    }
    n.appendChild(el("p", "dz-sx", s.under));
    if (s.marks.length) {
      var ul = el("ul", "dz-marks");
      s.marks.forEach(function (m) { ul.appendChild(append(el("li"), [el("span", "dz-mk", "▲ " + m.day), " change order " + m.text])); });
      n.appendChild(ul);
    } else n.appendChild(el("p", "dz-note", "No change to the spec in these fourteen days."));
    return n;
  }

  function kindsBars(k) {
    if (!k.phase) return el("p", "dz-note", "No phase under way.");
    var max = 0;
    k.rows.forEach(function (r) { max = Math.max(max, r.planning, r.build); });
    if (!max) return el("p", "dz-note", "No gap filed in phase " + k.phase + " yet.");
    var t = el("table", "dz-table dz-kt");
    append(t, [append(el("thead"), [append(el("tr"), ["Kind", "Found while planning", "Found in build"].map(function (h) { return el("th", null, h); }))])]);
    var tb = el("tbody");
    k.rows.forEach(function (r) {
      function cell(v, cls) {
        var bar = el("i", "dz-kb " + cls);
        bar.style.width = Math.round(v / max * 100) + "%";
        return append(el("td", "dz-kc"), [append(el("span", "dz-kt-bar"), [bar]), el("span", "dz-num", String(v))]);
      }
      tb.appendChild(append(el("tr"), [el("td", null, r.kind), cell(r.planning, "plan"), cell(r.build, "build")]));
    });
    t.appendChild(tb);
    return append(el("div", "dz-scroll"), [t, el("p", "dz-sx", "One scale for both columns: the longest bar is " + W.plural(max, "gap") + ".")]);
  }

  function workSections(w) {
    var v = W.designView(w);
    var out = [append(el("div", "dz-head"), [el("p", "dz-big tone-" + v.headline.tone, v.headline.text)])];
    out.push(section("Phases", [v.phases.rows.length ? table(v.phases.head, v.phases.rows.map(function (r) { return r.cells; }),
      function (i) { return i > 0; }) : el("p", "dz-note", "No phase finished or open yet.")]));
    out.push(section("Open gaps by level and by who has them", [table(["Level", "With you", "With the vault", "With the planner"],
      v.unplanned.rows.map(function (r) { return [r.level, String(r.owner), String(r.vault), String(r.planner)]; })
        .concat([["all", String(v.unplanned.totals.owner), String(v.unplanned.totals.vault), String(v.unplanned.totals.planner)]]),
      function (i) { return i > 0; })]));
    out.push(section("Open gaps, the last fourteen days", [seriesNode(v.series)]));
    out.push(section("By kind" + (v.kinds.phase ? ", phase " + v.kinds.phase : ""), [kindsBars(v.kinds)]));
    out.push(section("The resolution doc: settled by the vault, waiting for a design session", [v.resolution.empty
      ? el("p", "dz-note", v.resolution.empty)
      : append(el("ul", "dz-open"), v.resolution.lines.map(function (l) { return el("li", null, l); }))]));
    var qs = v.questions.length ? append(el("ul", "dz-open"), v.questions.map(function (q) {
      return append(el("li", "tone-" + q.tone), [el("span", "dz-chip", q.id), el("span", "dz-qt", q.text),
        el("span", "dz-who tone-" + q.tone, "with " + q.who), el("span", "dz-age", q.age), el("span", "dz-path", "holds " + q.holds)]);
    })) : el("p", "dz-note", "No question is open.");
    out.push(section("Open questions", [qs]));
    out.push(section("Change orders", [v.changeOrdersEmpty ? el("p", "dz-note", v.changeOrdersEmpty)
      : append(el("ul", "dz-open"), v.changeOrders.map(function (c) { return el("li", null, c.text); }))]));
    return out;
  }

  function render() {
    var b = body();
    if (!b) return;
    clear(b);
    if (S.work && W) {
      append(b, workSections(S.work).concat(S.doc ? [section("Defaults against rulings", [defaultsNode(S.doc)]),
        section("Next goal", [nextNode(S.doc)])] : []));
      return;
    }
    if (S.state === "fail" && !S.doc) { b.appendChild(el("p", "dz-note bad", "Design unavailable: " + S.error)); return; }
    if (!S.doc) { b.appendChild(el("p", "dz-note", "Reading the design notes…")); return; }
    var d = S.doc;
    append(b, [headNode(d), section("Phases", [phasesNode(d)]), section("By kind", [kindsNode(d)]),
      section("Open questions", [openNode(d)]), section("Defaults against rulings", [defaultsNode(d)]),
      section("Next goal", [nextNode(d)]),
      window.FleetLogic && window.FleetLogic.keptNote(d) ? el("p", "dz-note", window.FleetLogic.keptNote(d)) : null,   // v21 (K8)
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
