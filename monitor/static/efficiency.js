// The Efficiency screen (v15, K5). Reads GET /api/efficiency and draws, from the top: the headline (weighted tokens per
// requirement proven this week), where the tokens went (a bar a day by activity), the agents (sortable; a room opens to
// its subagents), model changes and trials, startup, and the share outside the fleet; the weights in use and what is
// approximate at the foot. createElement only (no markup strings). A reading screen: nothing animates.
// app.js calls FleetEfficiency.show(ctx) when the view opens and FleetEfficiency.tick(ctx) once a second while shown.
// v19.5 (K5): with the board's record (GET /api/work), what the orders cost comes after where the tokens went: each
// order confirmed as one mark by its tokens with the middle order and the 85th of 100, by agent type beside it; the
// agents this week, each one's own session beside its subagents'; the four figures the series was built to move. The
// tables there before stay, folded below.
(function () {
  "use strict";
  var E = window.EfficiencyLogic;
  var W = window.WorkLogic;
  var HL = window.HaltLogic;      // V20 halt review (H-10): the halted hatch's key and a day's share
  var RELOAD_MS = 60000;
  var SVGNS = "http://www.w3.org/2000/svg";
  var HEAD = [["agent", "Agent"], ["model", "Model"], ["done", "Done"], ["per_req", "Tokens per requirement"],
    ["rework", "Rework"], ["mistakes", "Mistakes"], ["overhead", "Overhead"]];

  function el(tag, cls, text) { var n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; }
  function append(p, kids) { kids.forEach(function (k) { if (k) p.appendChild(typeof k === "string" ? document.createTextNode(k) : k); }); return p; }
  function clear(n) { while (n.children.length) n.removeChild(n.children[n.children.length - 1]); n.textContent = ""; }
  function section(title, kids) { return append(el("section", "ef-sec"), [el("h3", "ef-h", title)].concat(kids)); }

  // K9: the span the screen covers: 4 weeks (‹ › step four weeks) or All
  var S = { full: false, doc: null, state: "idle", error: null, readAt: null, q: null, seq: 0, table: E.initial(), ctx: null, span: "4w", back: 0, work: null, foldOpen: false,
    mode: E.chartMode(load("fleet.efficiency.chart")), hidden: {}, activity: null, rel: relState() };
  // v17.2: what is remembered per browser (the chart's mode, the release table's columns); private browsing keeps nothing
  function load(key) { try { return window.localStorage.getItem(key); } catch (e) { return null; } }
  function save(key, value) { try { window.localStorage.setItem(key, value); } catch (e) { /* not kept */ } }
  function relState() {
    var s = E.releaseInitial(), saved = load("fleet.efficiency.columns");
    if (saved !== null) { try { var h = JSON.parse(saved); if (Array.isArray(h)) s.hidden = h.filter(function (x) { return typeof x === "string"; }); } catch (e) { /* default */ } }
    return s;
  }
  function svg(tag, attrs) {
    var n = document.createElementNS(SVGNS, tag);
    Object.keys(attrs || {}).forEach(function (k) { n.setAttribute(k, attrs[k]); });
    return n;
  }
  function stroke(a) { return a === "rework" ? "var(--bad)" : "var(--a-" + a + ")"; }
  var DAY = 86400000;
  // the page's synced clock and the factory's offset (app.js's ctx), the browser's when there is none yet
  function nowMs() { return S.ctx && S.ctx.now ? S.ctx.now() : Date.now(); }
  function offsetMin() { return S.ctx && S.ctx.offsetMin ? S.ctx.offsetMin() : 0; }
  function query() { return E.spanQuery(S.span, S.back, nowMs(), offsetMin()); }

  // v19.5 (K5): the work document's `spend`; a 503 (no board record) leaves the screen as it was
  function fetchWork() {
    if (typeof fetch !== "function") return;
    fetch("/api/work", { cache: "no-store" }).then(function (r) { return r.ok ? r.json() : null; }).then(function (w) {
      S.work = w && w.spend ? w : null;
      render();
    }).catch(function () { S.work = null; render(); });
  }

  function spendNodes(d) {
    var v = W.spendView(S.work, d);
    var c = v.confirmed;
    var strip;
    if (c.empty) strip = el("p", "ef-note", c.empty);
    else {
      var plot = el("div", "ef-strip");
      plot.setAttribute("role", "img");
      plot.setAttribute("aria-label", "Each order confirmed in the last " + c.days + " days by its weighted tokens: " +
        c.marks.map(function (m) { return m.label; }).join("; ") + (c.median ? "; " + c.median.text : "") + (c.p85 ? "; " + c.p85.text : ""));
      var track = el("div", "ef-strip-t");
      c.marks.forEach(function (m) {
        var dot = el("i", "ef-dot");
        dot.style.left = (m.x * 100) + "%";
        dot.title = m.label;
        track.appendChild(dot);
      });
      [[c.median, "med"], [c.p85, "p85"]].forEach(function (q) {
        if (!q[0]) return;
        var line = el("span", "ef-q " + q[1]);
        line.style.left = (q[0].x * 100) + "%";
        line.title = q[0].text;
        track.appendChild(line);
      });
      append(plot, [track, append(el("div", "ef-strip-x"), [el("span", null, "0"), el("span", "ef-strip-n", c.axis), el("span", null, c.top)])]);
      strip = append(el("div", "ef-strip-w"), [plot, el("p", "ef-small", [c.median ? c.median.text : null, c.p85 ? c.p85.text : null,
        W.plural(c.marks.length, "order") + " in the last " + c.days + " days"].filter(Boolean).join(" · "))]);
    }
    var types = c.byType.length ? append(el("table", "ef-tbl ef-types"), [append(el("thead"), [append(el("tr"),
      ["Agent type", "Orders", "Middle", "85 of 100 under"].map(function (h) { return el("th", null, h); }))]),
      append(el("tbody"), c.byType.map(function (t) {
        return append(el("tr"), [el("td", null, t.type), el("td", "num", t.orders), el("td", "num", t.median), el("td", "num", t.p85)]);
      }))]) : null;
    var a = v.agents, agents;
    if (a.empty) agents = el("p", "ef-note", a.empty);
    else {
      agents = append(el("table", "ef-tbl ef-week"), [append(el("thead"), [append(el("tr"), ["Agent", "Own session", "Subagents",
        "Orders", "Tokens per requirement", "Rework"].map(function (h) { return el("th", null, h); }))]),
        append(el("tbody"), a.rows.map(function (r) {
          var bar = append(el("span", "ef-pair"), [el("i", "own"), el("i", "sub")]);
          bar.children[0].style.width = (r.ownFrac * 100) + "%";
          bar.children[1].style.width = (r.subFrac * 100) + "%";
          bar.title = "own session " + r.own + " · subagents " + r.subagents;
          return append(el("tr"), [append(el("td"), [el("b", null, r.agent), " ", el("span", "ef-small", r.type || ""), bar]),
            el("td", "num", r.own), el("td", "num", r.subagents), el("td", "num", r.orders), el("td", "num", r.perReq), el("td", "num", r.rework)]);
        }))]);
    }
    var figs = append(el("dl", "ef-figs"), v.figures.map(function (f) {      // v19.6 (K4): each names its unit
      return append(el("div"), [append(el("dt"), [f.label, el("span", "ef-unit", f.unit)]), el("dd", null, f.text)]);
    }));
    return [
      section("Each order confirmed, by its " + v.confirmed.unit, [el("p", "ef-small", v.since), append(el("div", "ef-orders"), [strip, types])]),
      section("Agents this week", [agents, el("p", "ef-small", "In " + v.agents.unit + ". Own session solid, its subagents " +
        "striped, on one scale: the longest " +
        "bar is the week's largest agent. Rework is the ledger's share of tokens spent redoing work.")]),
      section("Tokens by list, each week", [listsNode(v.lists)]),     // v22.3 (K8)
      section("The figures the series was built to move", [figs]),
      section("Subagents by day", [subagentNode(v.subagents)])        // v19.6 (K2)
    ];
  }

  // v22.3 (K8): how each week's tokens on work orders split between goal work and the punch list
  function listsNode(l) {
    if (l.empty) return el("p", "ef-note", l.empty);
    return append(el("div", "ef-lists"), [append(el("table", "ef-tbl ef-lists-t"), [append(el("thead"), [append(el("tr"),
      [el("th", null, "Week of")].concat(l.heads.map(function (h) {
        return append(el("th"), [el("i", "ef-lsw " + h.key), h.text]); }), [el("th", null, "Weighted tokens")]))]),
      append(el("tbody"), l.rows.map(function (r) {
        var bar = el("span", "ef-share");
        r.parts.forEach(function (p) { if (p.frac) { var i = el("i", p.key); i.style.flexGrow = String(p.frac); bar.appendChild(i); } });
        return append(el("tr"), [append(el("td"), [r.week, bar])].concat(r.parts.map(function (p) { return el("td", "num", p.text); }),
          [el("td", "num", r.tokens)]));
      }))]), el("p", "ef-small", "Work orders only; an order counts in the week it ended, under the list its task was on when it was first picked.")]);
  }

  // H-10 of the halt review: the one key for the halted hatch
  function haltKey() {
    var i = el("i", "lg-halt");
    i.setAttribute("aria-hidden", "true");
    return append(el("span", "lg-halt-key"), [i, HL ? HL.KEY : "halted by the owner"]);
  }
  // v19.6 (K2): one row a subagent type: tokens and runs each of the last seven days, then the fourteen days' total and
  // the share of its own tokens spent on an order. H-10 of the halt review: a halted day's column says its minutes and
  // is hatched over the day's share, with the key under the table
  function subagentNode(s) {
    if (s.empty) return el("p", "ef-note", s.empty);
    var halt = S.ctx && S.ctx.halt ? S.ctx.halt() : null;
    var halted = s.days.map(function (d) { return HL ? HL.minutesText(HL.dayMinutes(halt, d)) : null; });
    function mark(n, i) {
      if (!halted[i]) return n;
      n.className = (n.className ? n.className + " " : "") + "halt";
      n.title = s.days[i] + ": " + halted[i];
      n.style.backgroundSize = HL.shareSize(halt, s.days[i]);
      return n;
    }
    return append(el("div", "ef-subdays"), [append(el("table", "ef-tbl ef-subdays-t"), [
      append(el("thead"), [append(el("tr"), [el("th", null, "Subagent")].concat(s.days.map(function (d, i) {
        return mark(el("th", null, d.slice(5) + (s.incomplete && s.incomplete[i] ? " (incomplete)" : "") +       // v19.6 (K4)
          (halted[i] ? " (" + halted[i] + ")" : "")), i);
      }),
        ["14 days", s.servedHead].map(function (h) { return el("th", null, h); })))]),
      append(el("tbody"), s.rows.map(function (r) {
        return append(el("tr"), [el("td", "mono", r.name)].concat(r.cells.map(function (c, i) { return mark(el("td", "num", c), i); }),
          [el("td", "num", r.total), el("td", "num", r.served)]));
      }))]), el("p", "ef-small", s.unit.charAt(0).toUpperCase() + s.unit.slice(1) + ", in the factory's time zone. A probe (factory probe) is not a run. A day " +
        "marked incomplete holds ledger rows the ledger fault wrote, left out: incomplete, not quiet."),
      halted.some(Boolean) ? haltKey() : null]);
  }

  function fetchDoc() {
    fetchWork();
    if (typeof fetch !== "function") return;
    var seq = ++S.seq;
    S.readAt = S.ctx ? S.ctx.mono() : 0;
    S.q = query();
    if (!S.doc) S.state = "loading";
    fetch("/api/efficiency" + S.q, { cache: "no-store" }).then(function (r) {
      return r.json().then(function (j) { return j; }, function () { return null; }).then(function (j) {
        if (!r.ok) throw new Error((j && j.error) || "status " + r.status);
        return j;
      });
    }).then(function (d) {
      if (seq !== S.seq) return;
      if (!d || !d.headline) throw new Error("bad efficiency document");
      S.doc = d; S.state = "ok"; S.error = null;
      render();
    }).catch(function (e) {
      if (seq !== S.seq) return;
      S.state = "fail"; S.error = (e && e.message) || "unavailable";
      render();
    });
    render();
  }

  function body() { return document.getElementById("body-efficiency"); }

  function spark(values) {
    var pts = values.filter(function (v) { return v != null; });
    if (pts.length < 2) return el("span", "ef-spark none", pts.length ? "" : "—");
    var max = Math.max.apply(null, pts), min = Math.min.apply(null, pts), span = max - min || 1;
    var s = document.createElementNS(SVGNS, "svg");
    s.setAttribute("viewBox", "0 0 60 16"); s.setAttribute("class", "ef-spark"); s.setAttribute("aria-hidden", "true");
    var line = document.createElementNS(SVGNS, "polyline");
    line.setAttribute("points", values.map(function (v, i) {
      return v == null ? null : (i / (values.length - 1) * 60).toFixed(1) + "," + (15 - (v - min) / span * 14).toFixed(1);
    }).filter(Boolean).join(" "));
    s.appendChild(line);
    return s;
  }

  function headlineNode(d) {
    var h = E.headline(d);
    return append(el("div", "ef-head"), [
      append(el("div", "ef-big"), [el("strong", null, h.value), el("span", "ef-unit", h.unit)]),
      el("p", "ef-change " + h.tone, h.change), el("p", "ef-share", h.share),
      el("p", "ef-small", h.perTask + " · " + h.last)]);
  }

  function spanNode() {
    var bar = el("div", "ef-span");
    [["4w", "4 weeks"], ["all", "All"]].forEach(function (s) {
      var b = el("button", S.span === s[0] ? "on" : null, s[1]);
      b.type = "button"; b.setAttribute("aria-pressed", S.span === s[0] ? "true" : "false");
      b.addEventListener("click", function () { S.span = s[0]; S.back = 0; fetchDoc(); });
      bar.appendChild(b);
    });
    [["\u2039", "Earlier", 1], ["\u203a", "Later", -1]].forEach(function (s) {
      var b = el("button", "ef-step", s[0]);
      b.type = "button"; b.setAttribute("aria-label", s[1]);
      b.disabled = S.span === "all" || (s[2] < 0 && S.back === 0);
      b.addEventListener("click", function () { S.back = Math.max(0, S.back + s[2]); fetchDoc(); });
      bar.appendChild(b);
    });
    return bar;
  }

  // the factory's day now (YYYY-MM-DD), for today's bar
  function todayDay() { return new Date(nowMs() + offsetMin() * 60000).toISOString().slice(0, 10); }

  // v16.1 (K2): a bar a day, its height the day's weighted tokens on one scale for the span, its segments the day's
  // activities; a y axis in tokens; a line in words above (today, or the day under the pointer); the legend only what
  // the span holds.
  // v17.11 (K2): the chart's "full scale" switch, shown while a day is over the top or the switch is on; it lasts for as
  // long as the page is open, and holds for the bars and the lines alike
  function fullSwitch(clipped) {
    if (!clipped && !S.full) return null;
    var sw = el("button", "ef-full", S.full ? "fitted scale" : "full scale");
    sw.type = "button";
    sw.setAttribute("aria-pressed", S.full ? "true" : "false");
    sw.addEventListener("click", function () { S.full = !S.full; render(); });
    return sw;
  }
  function barsNode(d) {
    var c = E.chart(d, todayDay(), S.full), list = c.bars;
    if (!list.length) return el("p", "ef-note", "No tokens recorded yet.");
    var words = el("p", "ef-tw", c.headline);
    var sw = fullSwitch(c.clipped);
    words.setAttribute("aria-live", "polite");
    var plot = el("div", "ef-plot");
    var axis = el("div", "ef-axis");
    axis.setAttribute("aria-hidden", "true");
    c.ticks.forEach(function (t) {
      var tick = el("span", "ef-yt", t.label);
      tick.style.bottom = t.pct.toFixed(2) + "%";
      var line = el("i", "ef-grid");
      line.style.bottom = t.pct.toFixed(2) + "%";
      append(axis, [line, tick]);
    });
    var wrap = el("div", "ef-bars");
    wrap.setAttribute("role", "img");
    wrap.setAttribute("aria-label", "Weighted tokens a day, by activity. " + c.headline);
    list.forEach(function (b) {
      var bar = el("div", "ef-bar" + (b.today ? " today" : ""));
      bar.title = b.title;
      bar.style.height = b.height.toFixed(2) + "%";
      b.parts.forEach(function (p) {
        var seg = el("span", "ef-seg " + p.cls);
        seg.style.height = (b.height ? p.height / b.height * 100 : 0).toFixed(2) + "%";
        bar.appendChild(seg);
      });
      var col = append(el("div", "ef-col"), [bar]);
      if (b.over) col.appendChild(el("span", "ef-brk", b.overLabel));     // v17.11 (K2): at the top, its real number
      var lab = append(el("span", "ef-dl"), [b.day.slice(5)]);
      if (b.today) lab.appendChild(el("span", "ef-sofar", "so far"));
      var day = append(el("div", "ef-day"), [col, lab]);
      day.addEventListener("mouseenter", function () { words.textContent = b.line; });
      day.addEventListener("mouseleave", function () { words.textContent = c.headline; });
      wrap.appendChild(day);
    });
    append(plot, [axis, wrap]);
    // a narrow screen scrolls the bars inside their box: open it at today's end
    if (typeof setTimeout === "function") setTimeout(function () { wrap.scrollLeft = wrap.scrollWidth; }, 0);
    var tl = timelineNode(d, list[0].day, list[list.length - 1].day);
    var key = el("div", "ef-key");
    c.legend.forEach(function (l) {
      append(key, [append(el("span"), [el("i", "ef-sw " + l.cls), l.activity])]);
    });
    if (tl.haltKey) key.appendChild(haltKey());      // H-10: the strip's hatch, keyed
    return append(el("div"), [words, sw, tl, plot, key]);
  }

  // K9: the phases and releases behind a chart, over the days it covers (first to last, the factory's days). The review
  // of #47 (screens 10): with the kit's upgrades from the work document (W.kitTimeline), and in the lines mode too.
  // V20 (H5): the timeline with the owner's halt on it, from the live snapshot (app.js's ctx); a copy
  function withHalt(tl) {
    var h = S.ctx && S.ctx.halt ? S.ctx.halt() : null;
    if (!h || !(h.spans || []).length) return tl;
    var out = {};
    Object.keys(tl || {}).forEach(function (k) { out[k] = tl[k]; });
    out.halt = h;
    return out;
  }
  function timelineNode(d, firstDay, lastDay) {
    var off = offsetMin() * 60000;
    var from = Date.parse(firstDay + "T00:00:00Z") - off, to = Date.parse(lastDay + "T00:00:00Z") + DAY - off;
    var b0 = body();
    var g = E.timeline(withHalt(W ? W.kitTimeline(d.timeline, S.work) : d.timeline), from, to, nowMs(), offsetMin(), (b0 && b0.clientWidth) || 0);
    var tl = el("div", "ef-tl");
    tl.style.height = (24 + g.rows * 14) + "px";
    g.gaps.forEach(function (s) {   // v19.2 (A8): hours whose use was lost, behind everything else
      var n = el("span", "ef-gap");
      n.title = s.title; n.style.left = s.left.toFixed(2) + "%"; n.style.width = s.width.toFixed(2) + "%";
      tl.appendChild(n);
    });
    tl.haltKey = g.halts.length > 0;
    g.halts.forEach(function (s) {  // V20 (H5): the owner's halted spans, as the phases' bands
      var n = el("span", "ef-halt");
      n.title = s.title; n.style.left = s.left.toFixed(2) + "%"; n.style.width = s.width.toFixed(2) + "%";
      tl.appendChild(n);
    });
    g.bands.forEach(function (b, i) {
      var n = el("a", "ef-band" + (i % 2 ? " alt" : ""), b.label);
      n.href = b.href; n.title = b.title; n.style.left = b.left.toFixed(2) + "%"; n.style.width = b.width.toFixed(2) + "%";
      tl.appendChild(n);
    });
    g.ticks.forEach(function (t) {
      var n = el("span", "ef-tick " + t.kind);
      n.title = t.title; n.style.left = t.pct.toFixed(2) + "%";
      if (t.row !== null) {   // close labels stack in rows; with no room, the tick's title says it on hover
        var lab = el("span", "ef-tl-l" + (t.flip ? " flip" : ""), t.label);
        lab.style.top = (t.row * 14) + "px";
        n.appendChild(lab);
      }
      tl.appendChild(n);
    });
    if (g.partial) {
      var p = el("span", "ef-partial", g.partial.text);
      p.style.left = g.partial.pct.toFixed(2) + "%";
      tl.appendChild(p);
    }
    return tl;
  }

  // v17.2 (K1): stacked | lines, remembered per browser
  function modeNode() {
    var bar = el("div", "ef-span ef-mode");
    bar.setAttribute("role", "group");
    bar.setAttribute("aria-label", "Chart");
    E.CHART_MODES.slice().reverse().forEach(function (m) {
      var b = el("button", S.mode === m ? "on" : null, m);
      b.type = "button"; b.setAttribute("aria-pressed", S.mode === m ? "true" : "false");
      b.addEventListener("click", function () { S.mode = m; save("fleet.efficiency.chart", m); render(); });
      bar.appendChild(b);
    });
    return bar;
  }

  function openActivity(a) {
    S.activity = a;
    var h = E.activityHash(a);
    try { history.replaceState(null, "", h); } catch (e) { location.hash = h; }
    render();
  }

  // v17.2 (K1): a line a day per activity, the total dashed, today's point hollow; the legend toggles a line (a
  // double-click isolates one), its "by agent" or a click on a line opens the drill-down; a day's hover fills the line
  // in words above, every activity's value largest first
  function linesNode(d) {
    var today = todayDay(), c = E.lines(d, today, S.hidden, S.showTotal, S.full);
    if (c.empty) return el("p", "ef-note", "No tokens recorded yet.");
    var sw = fullSwitch(c.clipped);                       // v17.11 (K2)
    var words = el("p", "ef-tw", E.dayText(d, today, today));
    words.setAttribute("aria-live", "polite");
    var plot = el("div", "ef-plot");
    var axis = el("div", "ef-axis");
    axis.setAttribute("aria-hidden", "true");
    c.ticks.forEach(function (t) {
      var tick = el("span", "ef-yt", t.label);
      tick.style.bottom = t.pct.toFixed(2) + "%";
      var line = el("i", "ef-grid");
      line.style.bottom = t.pct.toFixed(2) + "%";
      append(axis, [line, tick]);
    });
    var wrap = el("div", "ef-lwrap");
    var area = el("div", "ef-larea");
    var g = svg("svg", { viewBox: "0 0 100 100", preserveAspectRatio: "none", class: "ef-lines", role: "img",
      "aria-label": "Weighted tokens a day, a line per activity. " + E.dayText(d, today, today) });
    function poly(points, cls, color, dash) {
      return svg("polyline", { points: points.map(function (p) { return p.x.toFixed(2) + "," + (100 - p.y).toFixed(2); }).join(" "),
        class: cls, style: "stroke: " + color + (dash ? "; stroke-dasharray: 4 3" : "") });
    }
    // the review of #23: the total only once its legend entry is on (1); each line solid to yesterday, dashed into
    // today's point so far (2)
    if (!c.total.hidden) {
      g.appendChild(poly(c.total.solid, "ef-total", "var(--muted)", true));
      if (c.total.tail.length) g.appendChild(poly(c.total.tail, "ef-total ef-tail", "var(--muted)", true));
    }
    c.series.forEach(function (sr) {
      if (sr.hidden) return;
      var pl = poly(sr.solid, "ef-line", stroke(sr.activity));
      if (sr.tail.length) g.appendChild(poly(sr.tail, "ef-line ef-tail", stroke(sr.activity), true));
      var hit = poly(sr.points, "ef-hit", "transparent");
      hit.addEventListener("click", function () { openActivity(sr.activity); });
      var t = svg("title"); t.textContent = sr.activity + ": open by agent";
      hit.appendChild(t);
      append(g, [pl, hit]);
      sr.points.forEach(function (p) {
        if (!p.hollow) return;
        var dot = el("span", "ef-today");
        dot.style.left = p.x.toFixed(2) + "%"; dot.style.bottom = p.y.toFixed(2) + "%";
        dot.style.borderColor = stroke(sr.activity);
        dot.title = sr.activity + ", today so far";
        area.appendChild(dot);
      });
    });
    area.insertBefore(g, area.firstChild);
    // v17.11 (K2): a day over the top: one break mark at the edge with its highest real number
    var over = {};
    c.series.concat(c.showTotal ? [c.total] : []).forEach(function (sr) {
      if (sr.hidden) return;
      sr.points.forEach(function (p) { if (p.over && (!over[p.day] || p.value > over[p.day].value)) over[p.day] = p; });
    });
    Object.keys(over).forEach(function (day) {
      var b = el("span", "ef-brk ef-brk-l", over[day].label);
      b.style.left = over[day].x.toFixed(2) + "%";
      area.appendChild(b);
    });
    var cols = el("div", "ef-lcols");
    var b0 = body(), n = c.total.points.length, step = E.labelStep(n, ((b0 && b0.clientWidth) || 0) - 44);
    c.total.points.forEach(function (p, i) {
      var col = el("div", "ef-lcol");
      if (E.labelShown(i, n, step)) {
        var lab = append(el("span", "ef-dl"), [p.day.slice(5)]);
        if (p.hollow) lab.appendChild(el("span", "ef-sofar", "so far"));
        col.appendChild(lab);
      }
      col.addEventListener("mouseenter", function () { words.textContent = E.dayText(d, p.day, today); });
      col.addEventListener("mouseleave", function () { words.textContent = E.dayText(d, today, today); });
      cols.appendChild(col);
    });
    append(wrap, [area, cols]);
    append(plot, [axis, wrap]);
    var tl = timelineNode(d, c.total.points[0].day, c.total.points[c.total.points.length - 1].day);   // the review of #47 (10)
    var all = c.series.map(function (sr) { return sr.activity; });
    var key = el("div", "ef-key ef-lkey");
    c.series.forEach(function (sr) {
      var b = append(el("button", "ef-lk" + (sr.hidden ? " off" : "")), [el("i", "ef-sw " + sr.cls), sr.activity]);
      b.type = "button"; b.setAttribute("aria-pressed", sr.hidden ? "false" : "true");
      b.title = "Click to show or hide; double-click to show only this";
      var timer = null;
      b.addEventListener("click", function () {     // a double-click is not two toggles
        if (timer) return;
        timer = setTimeout(function () { timer = null; S.hidden = E.toggleLine(S.hidden, sr.activity); render(); }, 220);
      });
      b.addEventListener("dblclick", function () {
        if (timer) { clearTimeout(timer); timer = null; }
        S.hidden = E.isolateLine(S.hidden, sr.activity, all); render();
      });
      var open = el("button", "ef-by", "by agent");
      open.type = "button"; open.setAttribute("aria-label", sr.activity + ", by agent");
      open.addEventListener("click", function () { openActivity(sr.activity); });
      key.appendChild(append(el("span", "ef-lki"), [b, open]));
    });
    var tot = append(el("button", "ef-lk" + (c.showTotal ? "" : " off")), [el("i", "ef-sw ef-sw-total"), "total"]);
    tot.type = "button"; tot.setAttribute("aria-pressed", c.showTotal ? "true" : "false");
    tot.title = "Click to draw the day's total (its value is always in the line above)";
    tot.addEventListener("click", function () { S.showTotal = !S.showTotal; render(); });
    key.appendChild(append(el("span", "ef-lki"), [tot]));
    if (tl.haltKey) key.appendChild(haltKey());      // H-10: the strip's hatch, keyed
    return append(el("div"), [words, sw, tl, plot, key]);
  }

  // v17.2 (K1): "<activity>, by agent": a bar per agent (its tokens, its share; ▸ its subagents) and a line a day for the
  // top five agents, the rest as others. Esc or × closes it.
  var PALETTE = ["var(--a-code)", "var(--a-mail)", "var(--a-tests)", "var(--a-spec)", "var(--a-review)", "var(--muted)"];
  function drillNode(d) {
    var dr = E.drill(d, S.activity, todayDay());
    var close = el("button", "ef-close", "×");
    close.type = "button"; close.setAttribute("aria-label", "Close");
    close.addEventListener("click", function () { openActivity(null); });
    var head = append(el("div", "ef-drill-h"), [el("h4", null, dr.title), close]);
    var panel = append(el("div", "ef-drill"), [head]);
    panel.setAttribute("role", "region");
    panel.setAttribute("aria-label", dr.title);
    if (dr.empty) return append(panel, [el("p", "ef-note", dr.text)]);
    var list = el("div", "ef-dbars");
    dr.agents.forEach(function (a) {
      var row = el("div", "ef-drow");
      var name = el("span", "ef-dname");
      if (a.subs.length) {
        var x = el("button", "ef-x", S.dsub && S.dsub[a.agent] ? "▾" : "▸");
        x.type = "button"; x.setAttribute("aria-expanded", S.dsub && S.dsub[a.agent] ? "true" : "false");
        x.setAttribute("aria-label", "Show " + a.agent + "'s subagents");
        x.addEventListener("click", function () { S.dsub = S.dsub || {}; S.dsub[a.agent] = !S.dsub[a.agent]; render(); });
        name.appendChild(x);
      }
      name.appendChild(document.createTextNode(a.agent));
      var bar = el("span", "ef-dbar");
      var fill = el("i");
      fill.style.width = (a.share * 100).toFixed(1) + "%";
      fill.style.background = stroke(S.activity);
      bar.appendChild(fill);
      append(row, [name, bar, el("span", "ef-num", a.text + " · " + a.shareText)]);
      list.appendChild(row);
      if (S.dsub && S.dsub[a.agent]) a.subs.forEach(function (sb) { list.appendChild(el("div", "ef-dsub", sb.text)); });
    });
    var g = svg("svg", { viewBox: "0 0 100 100", preserveAspectRatio: "none", class: "ef-dlines", "aria-hidden": "true" });
    var axis = el("div", "ef-axis");           // the review of #23 (item 3): the main chart's axis, first and last day
    axis.setAttribute("aria-hidden", "true");
    dr.ticks.forEach(function (t) {
      var tick = el("span", "ef-yt", t.label);
      tick.style.bottom = t.pct.toFixed(2) + "%";
      var line = el("i", "ef-grid");
      line.style.bottom = t.pct.toFixed(2) + "%";
      append(axis, [line, tick]);
    });
    var days = append(el("div", "ef-dlabels"), [el("span", "ef-dl", dr.days.first), el("span", "ef-dl", dr.days.last)]);
    var key = el("div", "ef-key");
    function dpoly(points, cls, color, dash) {
      return svg("polyline", { class: cls, style: "stroke: " + color + (dash ? "; stroke-dasharray: 4 3" : ""),
        points: points.map(function (p) { return p.x.toFixed(2) + "," + (100 - p.y).toFixed(2); }).join(" ") });
    }
    dr.lines.forEach(function (sr, i) {   // the review of #25 (item 6): solid to yesterday, dashed into today, as the main chart
      g.appendChild(dpoly(sr.solid, "ef-line", PALETTE[i % PALETTE.length]));
      if (sr.tail.length) g.appendChild(dpoly(sr.tail, "ef-line ef-tail", PALETTE[i % PALETTE.length], true));
      var sw = el("i", "ef-sw");
      sw.style.background = PALETTE[i % PALETTE.length];
      key.appendChild(append(el("span"), [sw, sr.agent]));
    });
    var wrap = append(el("div", "ef-lwrap ef-dwrap"), [append(el("div", "ef-larea"), [g]), days]);
    return append(panel, [list, append(el("div", "ef-plot ef-dplot"), [axis, wrap]), key]);
  }

  // v17.2 (K2): tokens per release, one row per install; every column sorts; ▸ opens the same columns per agent; a picker
  // shows the hidden columns (overhead and gaps, by default; remembered per browser); CSV downloads the table as shown
  function releaseNode(d) {
    var t = E.releaseTable(d, S.rel, offsetMin());
    if (!t.rows.length) return el("p", "ef-note", "No release in the record yet.");
    var table = el("table", "ef-table ef-rel");
    var tr = el("tr");
    t.columns.forEach(function (c) {
      var th = el("th");
      var b = el("button", "ef-sort", c.label);
      b.type = "button";
      if (S.rel.sort === c.key) th.setAttribute("aria-sort", S.rel.dir > 0 ? "ascending" : "descending");
      b.addEventListener("click", function () { S.rel = E.releaseSort(S.rel, c.key); render(); });
      th.appendChild(b);
      tr.appendChild(th);
    });
    append(table, [append(el("thead"), [tr])]);
    var tb = el("tbody");
    t.rows.forEach(function (r) {
      var row = el("tr", r.current ? "ef-cur" : null);
      t.columns.forEach(function (c) {
        var td = el("td", c.key === "release" || c.key === "installed" || c.key === "mix" ? null : "ef-num");
        if (c.key === "release") {
          if (r.canOpen) {
            var x = el("button", "ef-x", r.open ? "▾" : "▸");
            x.type = "button"; x.setAttribute("aria-expanded", r.open ? "true" : "false");
            x.setAttribute("aria-label", (r.open ? "Hide " : "Show ") + r.release + " by agent");
            x.addEventListener("click", function () { S.rel = E.releaseToggle(S.rel, r.release); render(); });
            td.appendChild(x);
          }
          td.appendChild(document.createTextNode(r.cells.release));
          if (r.undercounted) td.appendChild(el("span", "ef-under", r.undercounted));    // v17.8 (K1)
          if (r.title) td.title = r.title;
        } else {
          td.textContent = r.cells[c.key];
          if (c.key === "change" && r.changeTone) td.className += " " + r.changeTone;
          if (c.key === "live" && r.short) td.className += " ef-short";
        }
        row.appendChild(td);
      });
      tb.appendChild(row);
      r.agents.forEach(function (a) {
        var sub = el("tr", "ef-subrow");
        t.columns.forEach(function (c) {
          var td = el("td", c.key === "release" ? "ef-name" : (c.key === "mix" ? null : "ef-num"),
            c.key === "release" ? a.agent : a.cells[c.key]);
          if (c.key === "release" && a.undercounted) td.appendChild(el("span", "ef-under", a.undercounted));
          sub.appendChild(td);
        });
        tb.appendChild(sub);
      });
    });
    table.appendChild(tb);
    var picker = el("details", "ef-cols");
    picker.appendChild(el("summary", null, "Columns"));
    E.RELEASE_COLUMNS.forEach(function (c) {
      if (c.key === "release") return;
      var box = el("input");
      box.type = "checkbox"; box.checked = (S.rel.hidden || []).indexOf(c.key) === -1;
      box.addEventListener("change", function () {
        S.rel = E.showColumn(S.rel, c.key, box.checked);
        save("fleet.efficiency.columns", JSON.stringify(S.rel.hidden));
        render();
      });
      picker.appendChild(append(el("label"), [box, " " + c.label]));
    });
    var csv = el("button", "ef-csv", "CSV");
    csv.type = "button";
    csv.addEventListener("click", function () {
      var blob = new Blob([E.releaseCsv(S.doc, S.rel, offsetMin())], { type: "text/csv" });
      var a = el("a");
      a.href = URL.createObjectURL(blob); a.download = "tokens-by-release.csv";
      document.body.appendChild(a); a.click(); document.body.removeChild(a);
      setTimeout(function () { URL.revokeObjectURL(a.href); }, 0);
    });
    return append(el("div"), [append(el("div", "ef-reltools"), [picker, csv]), append(el("div", "ef-scroll"), [table])]);
  }

  // v18.3 (K4): the vault's work by day: its own calls, its context, tokens by the vault and each worker, workers sent
  function vaultWorkNode(d) {
    var t = E.vaultWork(d);
    if (!t.rows.length) return el("p", "ef-note", "No vault work in this window.");
    return append(el("div", "ef-scroll"), [el("h3", null, "The vault's work"), plainTable(t)]);
  }
  // v22.2 (K5): the inspections by day, light beside strict
  function inspectionsNode(d) {
    var t = E.inspections(d);
    if (!t.rows.length) return [el("p", "ef-note", "No ruling recorded in this window: each is, from v22.2.")];
    return [append(el("div", "ef-scroll"), [plainTable(t)]), t.questions ? el("p", "ef-small", t.questions) : null];
  }
  // v2.0.0 (part 3, K4): the kit's merges by space
  function mergesNode(d) {
    var t = E.merges(d);
    if (!t.rows.length) return [el("p", "ef-note", "Nothing merged by the kit in this window.")];
    return [append(el("div", "ef-scroll"), [plainTable(t)]),
      el("p", "ef-small", "Full: the space held as many orders, from pick to merge, as its orders_at_once.")];
  }
  function plainTable(t) {
    var table = el("table", "ef-table");
    var hr = el("tr");
    t.head.forEach(function (h) { hr.appendChild(el("th", null, h)); });
    table.appendChild(append(el("thead"), [hr]));
    var body = el("tbody");
    t.rows.forEach(function (r) {
      var tr = el("tr");
      r.forEach(function (c) { tr.appendChild(el("td", null, c)); });
      body.appendChild(tr);
    });
    table.appendChild(body);
    return table;
  }

  // v17.9 (K4): weighted tokens per task done, a point a day with a task done (hollow when the day is undercounted),
  // a dashed mark at each release
  function taskLineNode(d) {
    var line = E.taskLine(d);
    if (!line.points.length) return el("p", "ef-note", "No task done in this window yet: no tokens per task to draw.");
    var top = Math.max.apply(null, line.points.map(function (p) { return p.value; })) || 1;
    var g = svg("svg", { viewBox: "0 0 100 40", preserveAspectRatio: "none", class: "ef-taskline", role: "img",
                         "aria-label": "weighted tokens per task done, by day" });
    var y = function (v) { return (38 - 34 * v / top).toFixed(2); };
    line.marks.forEach(function (m) {
      var x = (2 + 96 * m.x).toFixed(2);
      g.appendChild(svg("line", { x1: x, x2: x, y1: "2", y2: "38", class: "ef-relmark" }));
      var t = svg("title"); t.textContent = m.release + " installed " + m.day; g.lastChild.appendChild(t);
    });
    if (line.points.length > 1) {
      g.appendChild(svg("polyline", { class: "ef-taskpath", points: line.points.map(function (p) {
        return (2 + 96 * p.x).toFixed(2) + "," + y(p.value); }).join(" ") }));
    }
    line.points.forEach(function (p) {
      var c = svg("circle", { cx: (2 + 96 * p.x).toFixed(2), cy: y(p.value), r: "1.2",
                              class: p.hollow ? "ef-taskpt hollow" : "ef-taskpt" });
      var t = svg("title"); t.textContent = p.day + ": " + E.k(p.value) + " per task" + (p.hollow ? " (undercounted)" : "");
      c.appendChild(t);
      g.appendChild(c);
    });
    return append(el("div", "ef-taskline-box"), [el("p", "ef-small", "Weighted tokens per task done, by day"), g]);
  }

  // v21 (K5): places allowed (a step line) against places used (points), by the hour, with each release marked
  function capacityNode() {
    var c = E.capacity(S.work);
    if (!c.points.length) return el("p", "ef-note", "No capacity record yet: the watcher writes one line every ten minutes.");
    var g = svg("svg", { viewBox: "0 0 100 40", preserveAspectRatio: "none", class: "ef-taskline", role: "img",
                         "aria-label": "places allowed and in use, by hour" });
    var y = function (v) { return (38 - 34 * v / c.top).toFixed(2); };
    var X = function (p) { return (2 + 96 * p.x).toFixed(2); };
    c.marks.forEach(function (m) {
      g.appendChild(svg("line", { x1: X(m), x2: X(m), y1: "2", y2: "38", class: "ef-relmark" }));
      var t = svg("title"); t.textContent = m.release + " installed " + m.day; g.lastChild.appendChild(t);
    });
    g.appendChild(svg("polyline", { class: "ef-allowed", points: c.points.map(function (p) {
      return X(p) + "," + y(p.allowed); }).join(" ") }));
    c.used.forEach(function (s) {
      g.appendChild(svg("polyline", { class: "ef-taskpath", points: s.map(function (p) { return X(p) + "," + y(p.used); }).join(" ") }));
    });
    return append(el("div", "ef-taskline-box"), [el("p", "ef-small", "Places allowed (grey) and in use (line), by hour"),
      g, el("p", null, c.text), idleNode(c)]);
  }

  // v21.2 (K3): the rooms idle in each class, by hour, a line a class, with each release marked
  function idleNode(c) {
    var d = c.idle;
    if (!d || !d.points.length) return el("p", "ef-note", d ? d.text : "");
    var g = svg("svg", { viewBox: "0 0 100 40", preserveAspectRatio: "none", class: "ef-taskline", role: "img",
                         "aria-label": "rooms idle in each class, by hour" });
    var y = function (v) { return (38 - 34 * v / d.top).toFixed(2); };
    var X = function (p) { return (2 + 96 * p.x).toFixed(2); };
    c.marks.forEach(function (m) {
      g.appendChild(svg("line", { x1: X(m), x2: X(m), y1: "2", y2: "38", class: "ef-relmark" }));
      var t = svg("title"); t.textContent = m.release + " installed " + m.day; g.lastChild.appendChild(t);
    });
    d.classes.forEach(function (k, i) {
      g.appendChild(svg("polyline", { class: "ef-idle ef-idle-" + i, points: d.points.map(function (p) {
        return X(p) + "," + y(p[k]); }).join(" ") }));
      var t = svg("title"); t.textContent = d.words[k]; g.lastChild.appendChild(t);
    });
    var key = el("p", "ef-small");
    d.classes.forEach(function (k, i) { key.appendChild(el("span", "ef-idle-key ef-idle-" + i, d.words[k])); });
    return append(el("div", "ef-taskline-box"), [el("p", "ef-small", "Rooms idle, by why, by hour"), g, key,
      el("p", null, d.text)]);
  }

  function tableNode(d) {
    var t = el("table", "ef-table");
    var tr = el("tr");
    HEAD.forEach(function (h) {
      var th = el("th");
      var b = el("button", "ef-sort", h[1]);
      b.type = "button";
      if (S.table.sort === h[0]) th.setAttribute("aria-sort", S.table.dir > 0 ? "ascending" : "descending");
      b.addEventListener("click", function () { S.table = E.sortBy(S.table, h[0]); render(); });
      th.appendChild(b);
      tr.appendChild(th);
    });
    tr.appendChild(el("th", null, "By week"));
    append(t, [append(el("thead"), [tr])]);
    var tb = el("tbody");
    E.rows(d, S.table).forEach(function (r) {
      var row = el("tr", r.sub ? "ef-subrow" : null);
      var name = el("td", "ef-name");
      if (r.canOpen) {
        var x = el("button", "ef-x", r.open ? "▾" : "▸");
        x.type = "button";
        x.setAttribute("aria-expanded", r.open ? "true" : "false");
        x.setAttribute("aria-label", (r.open ? "Hide " : "Show ") + r.name + "'s subagents");
        x.addEventListener("click", function () { S.table = E.toggle(S.table, r.name); render(); });
        name.appendChild(x);
      }
      name.appendChild(document.createTextNode(r.name));
      if (r.undercounted) name.appendChild(el("span", "ef-under", r.undercounted));   // v17.8 (K1)
      if (r.compactions) name.appendChild(el("span", "ef-compact", r.compactions));    // v17.9 (K1)
      if (r.wakeups) name.appendChild(el("span", "ef-compact", r.wakeups));          // v17.9 (K3)
      var per = el("td", "ef-num", r.perReq);
      if (r.perReqTitle) per.title = r.perReqTitle;
      var mist = el("td", "ef-num", r.mistakes);
      if (r.mistakesTitle) mist.title = r.mistakesTitle;
      append(row, [name, el("td", null, r.model), el("td", null, r.done), per, el("td", "ef-num", r.rework), mist,
        el("td", "ef-num", r.overhead), append(el("td"), [spark(r.spark)])]);
      tb.appendChild(row);
    });
    t.appendChild(tb);
    var note = E.fleetNote(d), wake = E.fleetWakeups(d);             // v17.9 (K3): the fleet's wake-ups that did nothing
    return append(el("div"), [append(el("div", "ef-scroll"), [t]), note ? el("p", "ef-note", note) : null,
                              wake ? el("p", "ef-note", wake) : null]);
  }

  function modelsNode(d) {
    var m = E.models(d);
    var out = [];
    m.trials.forEach(function (t) { out.push(el("p", "ef-trial", "Trial: " + t)); });
    m.changes.forEach(function (c) {
      var t = append(el("table", "ef-ba"), [append(el("tr"), [el("th", null, ""), el("th", null, "before"), el("th", null, "after")])]);
      c.rows.forEach(function (r) { t.appendChild(append(el("tr"), [el("td", null, r[0]), el("td", "ef-num", r[1]), el("td", "ef-num", r[2])])); });
      out.push(append(el("div", "ef-change-card"), [el("p", "ef-ct", c.title), t, c.verdict ? el("p", "ef-verdict", c.verdict) : null]));
    });
    if (!out.length) out.push(el("p", "ef-note", "No model change and no trial in the record."));
    return out;
  }

  // v17.1 (K1): design gaps found in build per requirement, phase by phase
  function designNode(d) {
    var rows = E.designPhases(d);
    if (!rows.length) return [el("p", "ef-note", "No phase started yet.")];
    var t = append(el("table", "ef-ba ef-design"), [append(el("tr"), ["phase", "goal", "found in build", "found in review",
      "per requirement", "change", ""].map(function (h) { return el("th", null, h); }))]);
    rows.forEach(function (r) {
      t.appendChild(append(el("tr"), [el("td", null, r.phase), el("td", null, r.goal), el("td", "ef-num", r.build),
        el("td", "ef-num", r.review), el("td", "ef-num", r.perReq), el("td", "ef-num", r.change), el("td", "ef-note", r.state)]));
    });
    return [append(el("div", "ef-scroll"), [t])];
  }

  function render() {
    var b = body();
    if (!b) return;
    clear(b);
    if (S.state === "fail" && !S.doc) { b.appendChild(el("p", "ef-note bad", "Efficiency unavailable: " + S.error)); return; }
    if (!S.doc) { b.appendChild(el("p", "ef-note", "Reading the ledger…")); return; }
    var d = S.doc;
    var start = E.startup(d), res = E.residual(d);
    append(b, [].concat([
      headlineNode(d),
      window.FleetLogic && window.FleetLogic.keptNote(d) ? el("p", "ef-note", window.FleetLogic.keptNote(d)) : null,   // v21 (K8)
      section("Where the tokens went", [append(el("div", "ef-bar-row"), [spanNode(), modeNode()]),
        S.mode === "lines" ? linesNode(d) : barsNode(d), S.activity ? drillNode(d) : null]),
    ].concat(S.work && W ? spendNodes(d) : [], [
      section("By release", [releaseNode(d), taskLineNode(d), vaultWorkNode(d)]),
      section("Inspections", inspectionsNode(d)),
      section("Merges by space", mergesNode(d))
    ], S.work ? [section("Places", [capacityNode()])] : [], fold(S.work && W, [
      section("Agents", [tableNode(d)]),
      section("Model changes and trials", modelsNode(d)),
      section("Design gaps by phase", designNode(d)),
      section("Startup", start.length ? start.map(function (s) { return el("p", null, s.agent + ": " + s.text); })
        : [el("p", "ef-note", "No session start recorded yet.")]),
      section("Outside the fleet", res.length ? res.map(function (r) { return el("p", null, "week of " + r.week + ": " + r.text); })
        : [el("p", "ef-note", "Not enough meter readings to tell yet.")])]), [
      append(el("footer", "ef-foot"), [el("p", null, E.footer(d))].concat(E.approximate(d).map(function (a) {
        return el("p", "ef-approx", "Approximate: " + a);
      })))])));
  }

  // v19.5 (K5): with the order panels above, the tables there before fold below; without them, they stay open
  function fold(on, nodes) {
    if (!on) return nodes;
    var n = el("details", "ef-fold");
    if (S.foldOpen) n.open = true;
    n.addEventListener("toggle", function () { S.foldOpen = n.open; });
    return [append(n, [el("summary", "ef-h", "The ledger's tables: agents, model changes and trials, design gaps, startup, " +
      "outside the fleet")].concat(nodes))];
  }

  // v17.2 (K1): a link opens the drill-down (#/efficiency?activity=mail); Esc closes it
  function fromHash() {
    var r = window.FleetLogic ? window.FleetLogic.parseRoute(location.hash) : null;
    S.activity = E.activityOf(r);
  }
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && S.activity && document.getElementById("view-efficiency") &&
        !document.getElementById("view-efficiency").hidden) openActivity(null);
  });

  function show(ctx) {
    S.ctx = ctx;
    fromHash();
    if (!S.doc || (ctx && ctx.mono() - S.readAt > RELOAD_MS)) fetchDoc();
    else render();
  }
  function hide() { /* nothing runs while hidden */ }
  // re-read every RELOAD_MS, and when the window moves: the synced clock arrived after the first read, or the factory's
  // day turned
  function tick(ctx) {
    if (ctx && S.readAt !== null && (ctx.mono() - S.readAt > RELOAD_MS || query() !== S.q)) fetchDoc();
  }

  window.FleetEfficiency = { show: show, hide: hide, tick: tick };
})();
