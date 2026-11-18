// The Efficiency screen (v15, K5): pure functions over the /api/efficiency document, and the screen's state (the agents'
// table's sort and the trades opened). No DOM. Browser: window.EfficiencyLogic; node: module.exports.
(function () {
  "use strict";
  // The activities in a fixed order, so a day's bar reads the same way every day; rework apart, in the danger colour.
  var ACTIVITIES = ["code", "tests", "review", "orientation", "spec", "mail", "setup", "startup", "other", "rework"];
  var COLUMNS = ["agent", "model", "done", "per_req", "rework", "mistakes", "overhead"];

  function k(n) {
    if (n === null || n === undefined || !isFinite(n)) return "—";
    var a = Math.abs(n);
    if (a >= 1e6) return trim((n / 1e6).toFixed(2)) + "M";
    if (a >= 1e3) return trim((n / 1e3).toFixed(1)) + "k";
    return String(Math.round(n));
  }
  function trim(s) { return s.indexOf(".") === -1 ? s : s.replace(/0+$/, "").replace(/\.$/, ""); }
  function pct(x) { return x === null || x === undefined ? "—" : trim((x * 100).toFixed(1)) + "%"; }
  function sig(x) { return x === 0 ? "0" : String(Number(x.toPrecision(2))); }
  function minus(s) { return s.replace("-", "−"); }

  // ---------------------------------------------------------------- 1. the headline
  function headline(doc) {
    var h = (doc && doc.headline) || {}, t = h.this || {}, f = (doc && doc.fit) || {};
    var change = h.change === null || h.change === undefined ? (t.per_req == null ? "no requirement proven yet this week" : "nothing to compare with last week")
      : (h.change < 0 ? "▼ " : "▲ +") + minus(Math.round(h.change * 100) + "%") + " from last week";
    var shown = t.share ? sig(t.share.pct) : "";
    // the error bar to two significant figures, so a small error is not read as none
    var share = t.share ? "≈ " + shown + "% of the week" + (t.share.err != null ? " ± " + sig(t.share.err) : "") +
      " (r² " + t.share.r2.toFixed(2) + ", " + t.share.n + " readings)"
      : "share of the week: " + (f.reason || "no requirement to price yet");
    // v16.6 (K1): no rate, no figure: a rate of 0 or none reads as words, as the Roadmap's estimate does
    return { value: t.per_req ? k(t.per_req) : "no figure yet", unit: "weighted tokens per requirement proven", change: change,
      tone: h.change == null ? "flat" : h.change <= 0 ? "good" : "bad", share: share,
      perTask: k(t.per_task) + " per task done", last: k((h.last || {}).per_req) + " last week" };
  }

  // ---------------------------------------------------------------- 2. where the tokens went
  function bars(doc) {
    return ((doc && doc.days) || []).map(function (d) {
      var total = 0;
      Object.keys(d.by).forEach(function (a) { total += d.by[a]; });
      var parts = ACTIVITIES.filter(function (a) { return d.by[a] > 0; }).map(function (a) {
        return { activity: a, share: total ? d.by[a] / total : 0, weighted: d.by[a], cls: "a-" + a + (a === "rework" ? " danger" : "") };
      });
      return { day: d.day, total: total, parts: parts };
    });
  }

  // v16.1 (K2): how much, and on what. Each bar is the day's weighted tokens on one scale for the span (a percentage
  // of the axis' top), its segments the day's activities stacked in the fixed order; three or four round ticks; the
  // legend only what the span holds; a line in words for today (so far), and the same line on any day's hover, with
  // each activity's tokens and share, largest first. today: the factory's day (YYYY-MM-DD).
  var BUILDING = ["code", "tests", "review"];
  var STEPS = [1, 2, 2.5, 5];
  function niceTop(max) {
    if (!(max > 0)) return { step: 1, n: 1 };
    for (var e = Math.floor(Math.log10(max)) - 1; e < 20; e++) {
      for (var i = 0; i < STEPS.length; i++) {
        var step = STEPS[i] * Math.pow(10, e), n = Math.ceil(max / step - 1e-9);
        if (n <= 3) return { step: step, n: Math.max(n, 2) };
      }
    }
    return { step: max, n: 1 };
  }
  function dayLine(day, today, total, by) {
    var head = (day === today ? "Today so far" : day) + ": ";
    if (!total) return head + "no tokens yet";
    var building = BUILDING.reduce(function (n, a) { return n + (by[a] || 0); }, 0);
    var busiest = ACTIVITIES.filter(function (a) { return by[a] > 0; })
      .sort(function (x, y) { return by[y] - by[x] || ACTIVITIES.indexOf(x) - ACTIVITIES.indexOf(y); })[0];
    return head + k(total) + " tokens · " + Math.round(building / total * 100) + "% building (" + BUILDING.join(", ") +
      ") · busiest: " + busiest;
  }
  function chart(doc, today) {
    var days = (doc && doc.days) || [];
    var max = 0, present = {};
    var rows = days.map(function (d) {
      var by = d.by || {}, total = 0;
      ACTIVITIES.forEach(function (a) { if (by[a] > 0) { total += by[a]; present[a] = true; } });
      max = Math.max(max, total);
      return { day: d.day, by: by, total: total };
    });
    var nice = niceTop(max), top = nice.step * nice.n;
    var ticks = [];
    for (var i = 0; i <= nice.n; i++) ticks.push({ value: i * nice.step, label: k(i * nice.step), pct: i / nice.n * 100 });
    var bars = rows.map(function (r) {
      var line = dayLine(r.day, today, r.total, r.by), isToday = r.day === today;
      var parts = ACTIVITIES.filter(function (a) { return r.by[a] > 0; }).map(function (a) {
        return { activity: a, weighted: r.by[a], share: r.total ? r.by[a] / r.total : 0, height: top ? r.by[a] / top * 100 : 0,
          cls: "a-" + a + (a === "rework" ? " danger" : "") };
      });
      var listed = parts.slice().sort(function (x, y) { return y.weighted - x.weighted; }).map(function (p) {
        return p.activity + " " + k(p.weighted) + " (" + Math.round(p.share * 100) + "%)";
      });
      return { day: r.day, total: r.total, height: top ? r.total / top * 100 : 0, parts: parts, today: isToday,
        label: r.day.slice(5) + (isToday ? " so far" : ""), line: line, title: [line].concat(listed).join("\n") };
    });
    var mine = bars.filter(function (b) { return b.today; })[0];
    return { top: top, ticks: ticks, bars: bars,
      legend: ACTIVITIES.filter(function (a) { return present[a]; }).map(function (a) {
        return { activity: a, cls: "a-" + a + (a === "rework" ? " danger" : "") };
      }),
      headline: mine ? mine.line : dayLine(today, today, 0, {}) };
  }

  // ---------------------------------------------------------------- 3. the agents
  function initial() { return { sort: "weighted", dir: -1, open: {} }; }
  function sortBy(s, key) {
    var same = s.sort === key;
    return { sort: key, dir: same ? -s.dir : (key === "agent" || key === "model" ? 1 : -1), open: s.open };
  }
  function toggle(s, agent) {
    var open = {};
    Object.keys(s.open).forEach(function (a) { open[a] = s.open[a]; });
    open[agent] = !open[agent];
    return { sort: s.sort, dir: s.dir, open: open };
  }
  function mistakesText(m) {
    var keys = Object.keys(m || {});
    return keys.length ? keys.map(function (x) { return x + " " + m[x]; }).join(" · ") : "";
  }
  function value(a, key) {
    if (key === "agent") return a.agent;
    if (key === "model") return a.model || "";
    if (key === "done") return a.proven;
    if (key === "rework") return a.rework_share;
    if (key === "mistakes") return a.mistakes_per_10;
    if (key === "overhead") return a.overhead_share;
    return a[key];
  }
  function rows(doc, s) {
    var list = ((doc && doc.agents) || []).slice();
    list.sort(function (a, b) {
      var x = value(a, s.sort), y = value(b, s.sort);
      if (x == null && y == null) return a.agent < b.agent ? -1 : 1;
      if (x == null) return 1;                       // no figure sorts last, either way
      if (y == null) return -1;
      if (x < y) return -s.dir;
      if (x > y) return s.dir;
      return a.agent < b.agent ? -1 : 1;
    });
    var out = [];
    list.forEach(function (a) {
      var open = !!s.open[a.agent] && (a.subs || []).length > 0;
      out.push({ name: a.agent, sub: false, canOpen: (a.subs || []).length > 0, open: open, model: a.model || "—",
        done: a.tasks + (a.tasks === 1 ? " task" : " tasks") + " · " + a.proven + (a.proven === 1 ? " requirement" : " requirements"),
        perReq: k(a.per_req), perReqTitle: k(a.per_task) + " per task", rework: pct(a.rework_share),
        mistakes: a.mistakes_per_10 == null ? "—" : trim(a.mistakes_per_10.toFixed(1)) + " per 10 tasks", mistakesTitle: mistakesText(a.mistakes),
        overhead: pct(a.overhead_share), spark: (a.weeks || []).map(function (w) { return w.per_req; }) });
      if (open) {
        a.subs.forEach(function (sb) {
          out.push({ name: sb.sub, sub: true, parent: a.agent, canOpen: false, open: false, model: sb.model || "—",
            done: "", perReq: k(sb.per_req), perReqTitle: "", rework: pct((sb.activities || {}).rework / sb.weighted || 0),
            mistakes: mistakesText(sb.mistakes) || "—", mistakesTitle: "", overhead: "",
            mix: ACTIVITIES.filter(function (x) { return (sb.activities || {})[x] > 0; }).map(function (x) {
              return { activity: x, share: sb.activities[x] / (sb.weighted || 1) };
            }), spark: [] });
        });
      }
    });
    return out;
  }

  // ---------------------------------------------------------------- 4. model changes and trials
  function models(doc) {
    var changes = ((doc && doc.models) || []).map(function (c) {
      var b = c.before || {}, a = c.after || {};
      var n = function (x) { return x == null ? "—" : trim(Number(x).toFixed(1)); };
      return { title: c.agent + (c.sub ? "." + c.sub : "") + " · " + c.from + " → " + c.to + " · " + c.day,
        verdict: c.verdict, rows: [["tokens per requirement", k(b.per_req), k(a.per_req)],
          ["rework share", pct(b.rework_share), pct(a.rework_share)], ["mistakes per 10 tasks", n(b.mistakes_per_10), n(a.mistakes_per_10)]] };
    });
    var trials = ((doc && doc.trials) || []).map(function (t) {
      return t.agent + (t.sub ? "." + t.sub : "") + " on " + t.during + " (its own " + t.before + ")";
    });
    return { changes: changes, trials: trials };
  }

  // ---------------------------------------------------------------- 5. startup, 6. outside the fleet
  function startup(doc) {
    return ((doc && doc.startup) || []).map(function (s) {
      return { agent: s.agent, text: k(s.per_start) + " per start · " + s.starts + (s.starts === 1 ? " start" : " starts") };
    });
  }
  function residual(doc) {
    return ((doc && doc.residual) || []).map(function (r) {
      return { week: r.week, text: r.over ? "0 (the fit gives the fleet more than the meter read)" : trim(r.pct.toFixed(2)) + " points" };
    });
  }
  // v15 re-review: the agents that serve every task (the vault, the orchestrator, the inspector), in one line
  function fleetNote(doc) {
    var n = ((doc && doc.fleet_measured) || []).slice();
    if (!n.length) return "";
    var names = n.length === 1 ? n[0] : n.slice(0, -1).join(", ") + " and " + n[n.length - 1];
    return names + (n.length === 1 ? " serves every task: it is" : " serve every task: they are") +
      " measured against the whole fleet's requirements and tasks.";
  }
  // v16.7 (K2): and how many ledger rows the meter's fit covers, the rest estimated from the price ratios
  function footer(doc) {
    var out = "Weights: " + ((doc && doc.weights) || "—"), r = doc && doc.weights_rows;
    if (r && typeof r.fitted === "number") {
      out += " \u00b7 ledger rows: " + (r.fitted ? r.fitted + " fitted against the meter, " + r.estimated + " estimated from the price ratios"
        : r.estimated + " estimated from the price ratios (no fit yet)");
    }
    return out;
  }
  function approximate(doc) { return ((doc && doc.approximate) || []).slice(); }

  // ---------------------------------------------------------------- K9: the timeline on every chart over time
  // v15.3 (K2): what an install carried, the point releases its walk applied before the release installed
  function carrying(list) {
    return list && list.length ? ", carrying " + list.map(function (c) { return c.release + " " + c.title; }).join("; ") : "";
  }

  // tl: the document's `timeline` ({goals, releases, marks, ledger_since}); the window [fromMs, toMs); nowMs ends a goal
  // still working; offsetMin: the factory's offset east of UTC (its days). -> {bands, ticks, partial}: bands and ticks in
  // % across the window; one day's releases share a tick, in release order; where the ledger starts, when it does in it.
  function releaseKey(name) {
    var m = /^v([0-9]{1,4})(?:\.([0-9]{1,4}))?$/.exec(name || "");
    return m ? [+m[1], m[2] === undefined ? -1 : +m[2]] : [-1, -1];
  }
  var LABEL_PX = 6.6, LABEL_PAD = 10, LABEL_ROWS = 3;
  // widthPx (the chart's width, optional): each tick's label goes on the lowest of LABEL_ROWS rows where it does not
  // run into the label before it (row null: no room, its title on hover only); a label that would run past the right
  // edge sits left of its tick (flip). Without a width, every label is on row 0, as before.
  function placeLabels(out, widthPx) {
    var order = out.ticks.slice().sort(function (a, b) { return a.pct - b.pct; });
    var ends = [];
    order.forEach(function (t) {
      t.row = 0; t.flip = false;
      if (!widthPx) return;
      var w = (String(t.label).length * LABEL_PX + LABEL_PAD) / widthPx * 100;
      t.flip = t.pct + w > 100;
      var a = t.flip ? t.pct - w : t.pct;
      t.row = null;
      for (var r = 0; r < LABEL_ROWS; r++) {
        if (ends[r] === undefined || ends[r] <= a) { t.row = r; ends[r] = a + w; break; }
      }
    });
    out.rows = widthPx ? Math.max(1, ends.length) : 1;
  }
  function timeline(tl, fromMs, toMs, nowMs, offsetMin, widthPx) {
    var out = { bands: [], ticks: [], partial: null, rows: 1 };
    if (!tl) return out;
    var off = (offsetMin || 0) * 60000, span = toMs - fromMs;
    var dayMs = function (d) { return Date.UTC(+d.slice(0, 4), +d.slice(5, 7) - 1, +d.slice(8, 10)) - off; };
    var pctOf = function (t) { return (t - fromMs) / span * 100; };
    (tl.goals || []).forEach(function (g) {
      if (!g.started) return;
      var a = dayMs(g.started), b = g.accomplished ? dayMs(g.accomplished) + 86400000 : nowMs;
      if (b <= fromMs || a >= toMs) return;
      a = Math.max(a, fromMs); b = Math.min(b, toMs);
      var label = (g.phase ? "PHASE " + g.phase + " \u00b7 " : "") + (g.title || g.id);
      out.bands.push({ id: g.id, label: label, left: pctOf(a), width: (b - a) / span * 100, href: "#/roadmap",
        title: g.id + " \u00b7 " + label + " \u00b7 " + (g.accomplished ? g.started + " to " + g.accomplished : "since " + g.started) });
    });
    var byDay = {};
    (tl.releases || []).forEach(function (r) { if (r.d) (byDay[r.d] = byDay[r.d] || []).push(r); });
    Object.keys(byDay).sort().forEach(function (d) {
      var t = dayMs(d);
      if (t < fromMs || t >= toMs) return;
      var rs = byDay[d].slice().sort(function (x, y) {
        var a = releaseKey(x.short), b = releaseKey(y.short);
        return a[0] - b[0] || a[1] - b[1];
      });
      out.ticks.push({ kind: "release", pct: pctOf(t), label: rs.map(function (r) { return r.short; }).join(" \u00b7 "),
        title: d + " \u00b7 " + rs.map(function (r) { return r.short + " " + (r.name || "") + carrying(r.carried); }).join(" \u00b7 ") });
    });
    (tl.marks || []).forEach(function (m) {
      var t = Date.parse(m.t);
      if (isNaN(t) || t < fromMs || t >= toMs) return;
      out.ticks.push({ kind: m.kind, pct: pctOf(t), label: m.label, title: m.label });
    });
    placeLabels(out, widthPx);
    var since = Date.parse(tl.ledger_since || "");
    if (!isNaN(since) && since > fromMs && since < toMs) {
      out.partial = { pct: pctOf(since), text: "the ledger starts here: before it, the meter and the base measures only" };
    }
    return out;
  }

  // The span's query: 4 weeks ending on the factory's today (back: how many four-week steps earlier), or "" for All.
  // nowMs: the page's synced clock; offsetMin: the factory's offset east of UTC, so the days are the factory's.
  function spanQuery(span, back, nowMs, offsetMin) {
    if (span === "all") return "";
    var day = function (t) { return new Date(t + (offsetMin || 0) * 60000).toISOString().slice(0, 10); };
    var to = nowMs - (back || 0) * 28 * 86400000;
    return "?from=" + day(to - 27 * 86400000) + "&to=" + day(to);
  }

  // v17.1 (K1): design gaps found in build per requirement, phase by phase, each against the one before it; a finished
  // phase's figure is final (frozen at accomplished), the working one's so far.
  function designPhases(doc) {
    var prev = null;
    return ((doc && doc.phases) || []).map(function (p) {
      var has = p.gaps_per_req !== null && p.gaps_per_req !== undefined;
      var change = has && prev ? minus(Math.round((p.gaps_per_req / prev - 1) * 100) + "%") : "";
      if (has && prev && p.gaps_per_req > prev) change = "+" + change;
      if (has && p.gaps_per_req) prev = p.gaps_per_req;
      var num = function (n) { return n === null || n === undefined ? "\u2014" : String(n); };
      return { goal: p.goal, phase: p.phase || "", build: num(p.gaps_build), review: num(p.gaps_review),
        perReq: has ? p.gaps_per_req.toFixed(2) : "\u2014", change: change,
        state: (p.frozen ? "final" : "so far") + (p.backfilled ? " \u00b7 " + p.backfilled + " backfilled" : "") };
    });
  }

  var api = { designPhases: designPhases, ACTIVITIES: ACTIVITIES, timeline: timeline, spanQuery: spanQuery, COLUMNS: COLUMNS, k: k, pct: pct, headline: headline, bars: bars, chart: chart, initial: initial,
    sortBy: sortBy, toggle: toggle, rows: rows, models: models, startup: startup, residual: residual, footer: footer,
    approximate: approximate, fleetNote: fleetNote };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else window.EfficiencyLogic = api;
})();
