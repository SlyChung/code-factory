// The Efficiency screen (v15, K5). Reads GET /api/efficiency and draws, from the top: the headline (weighted tokens per
// requirement proven this week), where the tokens went (a bar a day by activity), the agents (sortable; a trade opens to
// its subagents), model changes and trials, startup, and the share outside the fleet; the weights in use and what is
// approximate at the foot. createElement only (no markup strings). A reading screen: nothing animates.
// app.js calls FleetEfficiency.show(ctx) when the view opens and FleetEfficiency.tick(ctx) once a second while shown.
(function () {
  "use strict";
  var E = window.EfficiencyLogic;
  var RELOAD_MS = 60000;
  var SVGNS = "http://www.w3.org/2000/svg";
  var HEAD = [["agent", "Agent"], ["model", "Model"], ["done", "Done"], ["per_req", "Tokens per requirement"],
    ["rework", "Rework"], ["mistakes", "Mistakes"], ["overhead", "Overhead"]];

  function el(tag, cls, text) { var n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; }
  function append(p, kids) { kids.forEach(function (k) { if (k) p.appendChild(typeof k === "string" ? document.createTextNode(k) : k); }); return p; }
  function clear(n) { while (n.children.length) n.removeChild(n.children[n.children.length - 1]); n.textContent = ""; }
  function section(title, kids) { return append(el("section", "ef-sec"), [el("h3", "ef-h", title)].concat(kids)); }

  // K9: the span the screen covers: 4 weeks (‹ › step four weeks) or All
  var S = { doc: null, state: "idle", error: null, readAt: null, q: null, seq: 0, table: E.initial(), ctx: null, span: "4w", back: 0 };
  var DAY = 86400000;
  // the page's synced clock and the factory's offset (app.js's ctx), the browser's when there is none yet
  function nowMs() { return S.ctx && S.ctx.now ? S.ctx.now() : Date.now(); }
  function offsetMin() { return S.ctx && S.ctx.offsetMin ? S.ctx.offsetMin() : 0; }
  function query() { return E.spanQuery(S.span, S.back, nowMs(), offsetMin()); }

  function fetchDoc() {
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
  function barsNode(d) {
    var c = E.chart(d, todayDay()), list = c.bars;
    if (!list.length) return el("p", "ef-note", "No tokens recorded yet.");
    var words = el("p", "ef-tw", c.headline);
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
    // K9: the phases and releases behind the bars, over the days they cover
    var off = offsetMin() * 60000;
    var from = Date.parse(list[0].day + "T00:00:00Z") - off, to = Date.parse(list[list.length - 1].day + "T00:00:00Z") + DAY - off;
    var b0 = body();
    var g = E.timeline(d.timeline, from, to, nowMs(), offsetMin(), (b0 && b0.clientWidth) || 0);
    var tl = el("div", "ef-tl");
    tl.style.height = (24 + g.rows * 14) + "px";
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
    var key = el("div", "ef-key");
    c.legend.forEach(function (l) {
      append(key, [append(el("span"), [el("i", "ef-sw " + l.cls), l.activity])]);
    });
    return append(el("div"), [words, tl, plot, key]);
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
      var per = el("td", "ef-num", r.perReq);
      if (r.perReqTitle) per.title = r.perReqTitle;
      var mist = el("td", "ef-num", r.mistakes);
      if (r.mistakesTitle) mist.title = r.mistakesTitle;
      append(row, [name, el("td", null, r.model), el("td", null, r.done), per, el("td", "ef-num", r.rework), mist,
        el("td", "ef-num", r.overhead), append(el("td"), [spark(r.spark)])]);
      tb.appendChild(row);
    });
    t.appendChild(tb);
    var note = E.fleetNote(d);
    return append(el("div"), [append(el("div", "ef-scroll"), [t]), note ? el("p", "ef-note", note) : null]);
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
    append(b, [
      headlineNode(d),
      section("Where the tokens went", [spanNode(), barsNode(d)]),
      section("Agents", [tableNode(d)]),
      section("Model changes and trials", modelsNode(d)),
      section("Design gaps by phase", designNode(d)),
      section("Startup", start.length ? start.map(function (s) { return el("p", null, s.agent + ": " + s.text); })
        : [el("p", "ef-note", "No session start recorded yet.")]),
      section("Outside the fleet", res.length ? res.map(function (r) { return el("p", null, "week of " + r.week + ": " + r.text); })
        : [el("p", "ef-note", "Not enough meter readings to tell yet.")]),
      append(el("footer", "ef-foot"), [el("p", null, E.footer(d))].concat(E.approximate(d).map(function (a) {
        return el("p", "ef-approx", "Approximate: " + a);
      })))]);
  }

  function show(ctx) {
    S.ctx = ctx;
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
