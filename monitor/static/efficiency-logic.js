// The Efficiency screen (v15, K5): pure functions over the /api/efficiency document, and the screen's state (the agents'
// table's sort and the rooms opened). No DOM. Browser: window.EfficiencyLogic; node: module.exports.
(function () {
  "use strict";
  var SCALE = typeof module !== "undefined" && module.exports ? require("./scale-logic.js") : window.ScaleLogic;   // v17.11
  var HALT = typeof module !== "undefined" && module.exports ? require("./halt-logic.js") : window.HaltLogic;   // V20 (H5)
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
  function chart(doc, today, full) {
    var days = (doc && doc.days) || [];
    var max = 0, present = {};
    var rows = days.map(function (d) {
      var by = d.by || {}, total = 0;
      ACTIVITIES.forEach(function (a) { if (by[a] > 0) { total += by[a]; present[a] = true; } });
      max = Math.max(max, total);
      return { day: d.day, by: by, total: total };
    });
    var scaled = SCALE.ceiling(rows.map(function (r) { return r.total; }), function (m) { var n = niceTop(m); return n.step * n.n; }, full);
    var nice = niceTop(scaled.top), top = nice.step * nice.n;   // v17.11 (K2): one outlier does not set the scale
    var ticks = [];
    for (var i = 0; i <= nice.n; i++) ticks.push({ value: i * nice.step, label: k(i * nice.step), pct: i / nice.n * 100 });
    var bars = rows.map(function (r) {
      var m = SCALE.mark(r.total, top, k);
      var line = dayLine(r.day, today, r.total, r.by), isToday = r.day === today;
      var parts = ACTIVITIES.filter(function (a) { return r.by[a] > 0; }).map(function (a) {
        return { activity: a, weighted: r.by[a], share: r.total ? r.by[a] / r.total : 0, height: r.total ? r.by[a] / r.total * m.y * 100 : 0,
          cls: "a-" + a + (a === "rework" ? " danger" : "") };
      });
      var listed = parts.slice().sort(function (x, y) { return y.weighted - x.weighted; }).map(function (p) {
        return p.activity + " " + k(p.weighted) + " (" + Math.round(p.share * 100) + "%)";
      });
      return { day: r.day, total: r.total, height: m.y * 100, over: m.over, overLabel: m.label, parts: parts, today: isToday,
        label: r.day.slice(5) + (isToday ? " so far" : ""), line: line, title: [line].concat(listed).join("\n") };
    });
    var mine = bars.filter(function (b) { return b.today; })[0];
    return { top: top, ticks: ticks, bars: bars, clipped: scaled.clipped,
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
  // v17.8 (K1): a row whose window holds calls with no tokens (the meter was blind for an hour or more)
  function undercounted(share) {
    return share ? "undercounted: " + pct(share) + " of calls had no tokens" : "";
  }
  // v17.9 (K3): the wake-ups that did nothing, beside an agent's row and for the fleet; an undercounted row shows the
  // counts and no cost
  function wakeText(w, whose) {
    if (!w || !w.wakeups) return "";
    var head = w.wakeups + (w.wakeups === 1 ? " wake-up" : " wake-ups") + " \u00b7 " + w.nothing + " did nothing \u00b7 ";
    return head + (w.cost == null ? "cost not counted (undercounted)" : k(w.cost) + ", " + pct(w.share) + " of " + whose);
  }
  function fleetWakeups(doc) {
    var f = doc && doc.wakeups && doc.wakeups.fleet;
    return f && f.wakeups ? "Fleet: " + wakeText(f, "the tokens") : "";
  }
  // v17.9 (K4): weighted tokens per task done, by day: a point a day with a task done (hollow when undercounted), x in
  // 0..1 across the days shown, and a mark at each release's day
  // v18.3 (K4): the vault's work by day, beside tokens per task done: {head, rows} of text cells
  function vaultWork(doc) {
    var v = (doc && doc.vault_work) || {}, workers = v.workers || [], days = v.days || [];
    var head = ["Day", "Its own calls", "Its context", "The vault"].concat(workers, ["Workers sent"]);
    var rows = days.map(function (d) {
      var c = d.calls || {}, x = d.context || {}, w = d.weighted || {}, s = d.workers || {};
      var calls = ["reads", "writes", "shell", "sends", "other"].map(function (kind) {
        return (c[kind] || 0) + " " + kind; }).join(" \u00b7 ");
      var ctx = x.median === null || x.median === undefined ? "\u2014" : k(x.median) + " median \u00b7 " + k(x.largest) + " largest";
      var sent = workers.map(function (name) {
        var r = s[name] || {}, n = r.sent || 0;
        return name + " " + n + (r.no_check ? " (" + r.no_check + " without a check line)" : "");
      }).join(" \u00b7 ");
      return [String(d.day || "").slice(5), calls, ctx, k(w.vault || 0)].concat(
        workers.map(function (name) { return k(w[name] || 0); }), [sent]);
    });
    return { head: head, rows: rows };
  }
  // v22.2 (K5): the inspections by day, light beside strict: how many were denied, how long a report waited and how long
  // its ruling took (the middle one's), its tokens, and the faults found later in work that was confirmed
  function inspections(doc) {
    var d = (doc && doc.inspections) || {}, days = d.days || [], none = "\u2014";
    function of(n, all) { return all ? n + " of " + all + " (" + Math.round(100 * n / all) + "%)" : none; }
    function min(v) { return v === null || v === undefined ? none : Math.round(v) + " min"; }
    function tok(v) { return v === null || v === undefined ? none : k(v); }
    function row(name, r) {
      var a = r.all, l = r.light, s = r.strict;
      return [name, of(a.denied, a.n), of(a.first_denied, a.first), min(a.waited), of(l.denied, l.n), min(l.took), tok(l.tokens),
        of(s.denied, s.n), min(s.took), tok(s.tokens), String(a.filed),
        a.later ? a.later + " (light " + l.later + ", strict " + s.later + ")" : "0"];
    }
    return { head: ["Day", "Denied", "Denied at the first look", "Wait to start", "Light: denied", "Light: ruling", "Light: tokens",
        "Strict: denied", "Strict: ruling", "Strict: tokens", "New faults filed as tasks", "Faults found later"],
      rows: days.length ? [row("All shown", d.total)].concat(days.map(function (x) { return row(String(x.day).slice(5), x); })) : [],
      questions: (d.questions || []).length ? "What the denials named: " + d.questions.map(function (q) {
        return q[0] + " " + q[1]; }).join(" \u00b7 ") : null };
  }
  // v2.0.0 (part 3, K4): by space, what was merged, what came back from its merge and how long the space stood full
  function merges(doc) {
    var rows = ((doc && doc.merges) || {}).spaces || [], none = "\u2014";
    return { head: ["Space", "Merged", "Sent back: conflict", "Sent back: red suite", "Sent back: other", "Stuck for it", "Confirmed to merged", "Stood full"],
      rows: rows.map(function (r) {
        return [r.space, String(r.merged), String(r.conflicts), String(r.red), String(r.other || 0), String(r.stuck),
          r.took === null || r.took === undefined ? none : Math.round(r.took) + " min", r.full + " h (" + Math.round(100 * r.share) + "%)"]; }) };
  }
  function taskLine(doc) {
    var t = (doc && doc.task_line) || {}, days = t.days || [], n = days.length;
    var at = {};
    days.forEach(function (d, i) { at[d.day] = n > 1 ? i / (n - 1) : 0; });
    return { days: days.map(function (d) { return d.day; }),
      points: days.filter(function (d) { return d.per_task != null; }).map(function (d) {
        return { day: d.day, value: d.per_task, hollow: !!d.undercounted, x: at[d.day] };
      }),
      marks: (t.releases || []).filter(function (m) { return m.day in at; }).map(function (m) {
        return { release: m.release, day: m.day, x: at[m.day] };
      }) };
  }
  // v21 (K5): places allowed against places used, an hour a point over the work document's capacity record, each
  // release a mark; and what held the factory back in each hour: the limit (every place in use, or none allowed, while
  // an agent sat idle with work on its list) or a lack of work (a place free and no agent idle with work).
  function capacity(w) {
    var c = w && w.capacity, all = (c && c.hours) || [];
    var hours = all.filter(function (h) { return h.allowed != null; }), older = all.length - hours.length;
    if (!all.length) return { points: [], used: [], marks: [], top: 1, text: null };
    var t0 = all[0].t, t1 = all[all.length - 1].t, span = t1 - t0;
    var x = function (t) { return span > 0 ? (t - t0) / span : 0; };
    var limit = 0, nowork = 0, allowedHours = 0, uncounted = 0;
    var points = hours.map(function (h) {
      if (h.allowed > 0) allowedHours += 1;
      if (h.in_use == null) uncounted += 1;
      else if (h.idle_with_work > 0 && h.in_use >= h.allowed) limit += 1;
      else if (h.in_use < h.allowed && !h.idle_with_work) nowork += 1;
      return { t: h.t, x: x(h.t), allowed: h.allowed, used: h.in_use, idle: h.idle_with_work };
    });
    var top = Math.max.apply(null, points.map(function (p) { return Math.max(p.allowed, p.used || 0); }).concat([1]));
    var marks = ((w && w.upgrades) || []).map(function (u) {
      var t = Date.parse(u.day + "T00:00:00Z") / 1000;
      return { release: u.version, day: u.day, x: x(t), t: t };
    }).filter(function (m) { return m.t >= t0 && m.t <= t1; });
    var n = function (k) { return k + (k === 1 ? " hour" : " hours"); };
    var used = [[]];                              // v2.0.0 (part 4): the line of those in use breaks at an hour that could not be counted
    points.forEach(function (p) { if (p.used == null) used.push([]); else used[used.length - 1].push(p); });
    return { points: points, used: used.filter(function (s) { return s.length; }), marks: marks, top: top,
      text: (!hours.length ? "" : "Places allowed in " + n(allowedHours) + " of " + n(points.length) + ". The limit held work back in " +
        n(limit) + "; a lack of work left places unused in " + n(nowork) + "." +
        (uncounted ? " In " + n(uncounted) + " what ran could not be counted." : "") + (older ? " " : "")) +
        (older ? n(older) + " from before v2.0.0 counted orders, and " + (older === 1 ? "is" : "are") + " not measured." : ""), idle: idleClasses(all, x) };
  }
  // v21.2 (K3): the room-hours in each idle class, an hour a point; an hour whose lines predate v21.2 is not measured
  // (never drawn as zero)
  var IDLE_WORDS = { "can pick": "could pick an order", "behind": "held behind another agent's order",
    "question": "held on a question or a run request", "no work": "no work" };
  function idleClasses(hours, x) {
    var classes = Object.keys(IDLE_WORDS), sums = {}, unmeasured = 0, top = 1;
    classes.forEach(function (k) { sums[k] = 0; });
    var points = hours.filter(function (h) {
      if (!h.classes) unmeasured += 1;
      return !!h.classes;
    }).map(function (h) {
      var p = { t: h.t, x: x(h.t) };
      classes.forEach(function (k) { p[k] = h.classes[k] || 0; sums[k] += p[k]; if (p[k] > top) top = p[k]; });
      return p;
    });
    var r = function (v) { return Math.round(v * 10) / 10; };
    return { classes: classes, words: IDLE_WORDS, points: points, top: top, unmeasured: unmeasured,
      text: points.length ? "Idle room-hours: " + classes.map(function (k) { return IDLE_WORDS[k] + " " + r(sums[k]); }).join(
        ", ") + "." + (unmeasured ? " " + unmeasured + (unmeasured === 1 ? " hour" : " hours") + " before v21.2: not measured." : "")
        : "Why rooms sat idle is not measured yet: the record says it from v21.2." };
  }
  // v17.9 (K1): the agent's compactions and fresh starts over the window, beside its row; nothing when it had none
  function compactionsText(a) {
    var c = a.compactions || 0, f = a.fresh || 0;
    if (!c && !f) return "";
    return c + (c === 1 ? " compaction" : " compactions") + " \u00b7 " + f + (f === 1 ? " fresh start" : " fresh starts");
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
        overhead: pct(a.overhead_share), spark: (a.weeks || []).map(function (w) { return w.per_req; }),
        undercounted: undercounted(a.undercounted), compactions: compactionsText(a), wakeups: wakeText(a.wakeups, "its tokens") });
      if (open) {
        a.subs.forEach(function (sb) {
          out.push({ name: sb.sub, sub: true, parent: a.agent, canOpen: false, open: false, model: sb.model || "—",
            done: "", perReq: k(sb.per_req), perReqTitle: "", rework: pct((sb.activities || {}).rework / sb.weighted || 0),
            mistakes: mistakesText(sb.mistakes) || "—", mistakesTitle: "", overhead: "",
            mix: ACTIVITIES.filter(function (x) { return (sb.activities || {})[x] > 0; }).map(function (x) {
              return { activity: x, share: sb.activities[x] / (sb.weighted || 1) };
            }), spark: [], undercounted: "", compactions: "", wakeups: "" });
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
    var m = /^v(0|[1-9][0-9]{0,3})\.(0|[1-9][0-9]{0,3})\.(0|[1-9][0-9]{0,3})$/.exec(name || "");
    return m ? [+m[1], +m[2], +m[3]] : [-1, -1, -1];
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
    var out = { bands: [], ticks: [], partial: null, rows: 1, gaps: [], halts: [] };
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
        return a[0] - b[0] || a[1] - b[1] || a[2] - b[2];
      });
      out.ticks.push({ kind: "release", pct: pctOf(t), label: rs.map(function (r) { return r.short; }).join(" \u00b7 "),
        title: d + " \u00b7 " + rs.map(function (r) { return r.short + " " + (r.name || "") + carrying(r.carried); }).join(" \u00b7 ") });
    });
    (tl.marks || []).forEach(function (m) {
      var t = Date.parse(m.t);
      if (isNaN(t) || t < fromMs || t >= toMs) return;
      out.ticks.push({ kind: m.kind, pct: pctOf(t), label: m.label, title: m.label });
    });
    // V20 (H5): the owner's halt (tl.halt, the snapshot's block): each halted span a band, as the phases are, and each
    // halt and resume an event tick, as the releases are; nothing moved in a band and no alarm fired
    if (HALT && tl.halt) {
      out.halts = HALT.bands(tl.halt, fromMs, toMs, nowMs);
      HALT.events(tl.halt, fromMs, toMs, nowMs).forEach(function (e) {
        out.ticks.push({ kind: e.kind, pct: e.pct, label: e.text, title: e.title });
      });
    }
    placeLabels(out, widthPx);
    // v19.2 (A8): the hours holding a row the ledger fault wrote, marked and left out of every figure: drawn over the
    // chart, so a low or empty stretch there is never read as a quiet time
    (tl.incomplete || []).forEach(function (s) {
      var a = Date.parse(s.from), b = Date.parse(s.to);
      if (isNaN(a) || isNaN(b) || b <= fromMs || a >= toMs) return;
      a = Math.max(a, fromMs); b = Math.min(b, toMs);
      out.gaps.push({ left: pctOf(a), width: (b - a) / span * 100,
        title: "incomplete: " + s.from.slice(0, 13).replace("T", " ") + ":00 to " + s.to.slice(0, 13).replace("T", " ") +
          ":00 UTC; the ledger fault's rows are marked and left out, and the true use of these hours is lost" });
    });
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

  // ---------------------------------------------------------------- v17.2 (K1): lines, and each activity by agent
  var CHART_MODES = ["lines", "stacked"];
  function chartMode(saved) { return CHART_MODES.indexOf(saved) === -1 ? "lines" : saved; }
  // a day's x, at the centre of its column (the columns share the width equally, as the bars do)
  function xAt(i, n) { return n ? (i + 0.5) / n * 100 : 50; }
  // One line per activity (weighted tokens a day, its swatch), the total dashed, today's point hollow ("so far"); on the
  // same scale as the stacked bars, from the same `days`. hidden: {activity: true} for the lines the legend turned off.
  // The review of #23: (1) scaled to the largest activity shown, the total out of the plot until showTotal (its legend
  // entry; the hover line keeps its value); (2) each line solid to yesterday, its tail into today's point dashed.
  function axisOf(max) {
    var nice = niceTop(max), top = nice.step * nice.n, ticks = [];
    for (var i = 0; i <= nice.n; i++) ticks.push({ value: i * nice.step, label: k(i * nice.step), pct: i / nice.n * 100 });
    return { top: top, ticks: ticks };
  }
  function splitToday(points) {
    var n = points.length;
    if (!n || !points[n - 1].hollow) return { solid: points, tail: [] };
    return { solid: points.slice(0, n - 1), tail: points.slice(Math.max(0, n - 2)) };
  }
  function lines(doc, today, hidden, showTotal, full) {
    var days = (doc && doc.days) || [], hid = hidden || {};
    var c = chart(doc, today), present = c.legend.map(function (l) { return l.activity; });
    var sum = function (by) { return ACTIVITIES.reduce(function (n, a) { return n + (by[a] > 0 ? by[a] : 0); }, 0); };
    var shown = present.filter(function (a) { return !hid[a]; });
    if (!shown.length) shown = present;
    var max = 0, peaks = [];
    days.forEach(function (d) {
      var by = d.by || {}, peak = 0;
      shown.forEach(function (a) { peak = Math.max(peak, by[a] || 0); });
      if (showTotal) peak = Math.max(peak, sum(by));
      peaks.push(peak);
      max = Math.max(max, peak);
    });
    // v17.11 (K2): one outlier does not set the scale: the rule over each day's highest line shown
    var scaled = SCALE.ceiling(peaks, function (m) { var n = niceTop(m); return n.step * n.n; }, full);
    var ax = axisOf(scaled.top), top = max > 0 ? ax.top : c.top;
    function pts(get) {
      var p = days.map(function (d, i) {
        var v = get(d.by || {}), m = SCALE.mark(v, top, k);
        return { day: d.day, value: v, x: xAt(i, days.length), y: m.y * 100, over: m.over, label: m.label,
          hollow: d.day === today };
      });
      var sp = splitToday(p);
      return { points: p, solid: sp.solid, tail: sp.tail };
    }
    var total = pts(sum);
    return { top: top, ticks: max > 0 ? ax.ticks : c.ticks, empty: !days.length, legend: c.legend, showTotal: !!showTotal,
      clipped: scaled.clipped,
      series: present.map(function (a) {
        var p = pts(function (by) { return by[a] || 0; });
        return { activity: a, cls: "a-" + a + (a === "rework" ? " danger" : ""), hidden: !!hid[a],
          points: p.points, solid: p.solid, tail: p.tail };
      }),
      total: { dashed: true, hidden: !showTotal, points: total.points, solid: total.solid, tail: total.tail } };
  }
  function toggleLine(hidden, a) {
    var out = {};
    Object.keys(hidden || {}).forEach(function (k) { if (hidden[k]) out[k] = true; });
    if (out[a]) delete out[a]; else out[a] = true;
    return out;
  }
  // a double-click shows only that line; on the line already alone, every line again
  function isolateLine(hidden, a, all) {
    var alone = all.every(function (x) { return x === a ? !(hidden || {})[x] : !!(hidden || {})[x]; });
    if (alone) return {};
    var out = {};
    all.forEach(function (x) { if (x !== a) out[x] = true; });
    return out;
  }
  // a day's line, as the bar's hover says it, then every activity's tokens, largest first
  function dayText(doc, day, today) {
    var d = ((doc && doc.days) || []).filter(function (x) { return x.day === day; })[0];
    var by = (d && d.by) || {}, total = 0;
    ACTIVITIES.forEach(function (a) { if (by[a] > 0) total += by[a]; });
    var listed = ACTIVITIES.filter(function (a) { return by[a] > 0; })
      .sort(function (x, y) { return by[y] - by[x] || ACTIVITIES.indexOf(x) - ACTIVITIES.indexOf(y); })
      .map(function (a) { return a + " " + k(by[a]); });
    return dayLine(day, today, total, by) + (listed.length ? " — " + listed.join(" · ") : "");
  }
  // "<activity>, by agent": each agent's tokens in it and its share (they add to 100%), its subagents behind it; and a
  // line a day for the top five agents, the rest summed as "others"
  var DRILL_TOP = 5;
  // the review of #25 (item 6): today: the factory's day; each line solid to yesterday, its tail into today dashed
  function drill(doc, activity, today) {
    var by = ((doc && doc.activity_by_agent) || {})[activity] || {};
    var names = Object.keys(by).filter(function (a) { return by[a].weighted > 0; });
    var total = names.reduce(function (n, a) { return n + by[a].weighted; }, 0);
    var title = activity + ", by agent";
    if (!total) return { title: title, empty: true, text: "No " + activity + " tokens in this window.", agents: [], lines: [] };
    names.sort(function (x, y) { return by[y].weighted - by[x].weighted || (x < y ? -1 : 1); });
    var agents = names.map(function (a) {
      var w = by[a].weighted, subs = Object.keys(by[a].subs || {}).sort(function (x, y) { return by[a].subs[y] - by[a].subs[x]; });
      return { agent: a, weighted: w, share: w / total, shareText: Math.round(w / total * 100) + "%", text: k(w),
        subs: subs.map(function (s) { return { sub: s, weighted: by[a].subs[s], share: by[a].subs[s] / w, text: s + " " + k(by[a].subs[s]) }; }) };
    });
    var days = ((doc && doc.days) || []).map(function (d) { return d.day; });
    function series(agent, list) {
      return { agent: agent, points: days.map(function (day, i) {
        return { day: day, x: xAt(i, days.length), hollow: day === today,
          value: list.reduce(function (n, a) { return n + ((by[a].days || {})[day] || 0); }, 0) };
      }) };
    }
    var out = names.slice(0, DRILL_TOP).map(function (a) { return series(a, [a]); });
    if (names.length > DRILL_TOP) out.push(series("others", names.slice(DRILL_TOP)));
    var max = 0;
    out.forEach(function (s) { s.points.forEach(function (p) { max = Math.max(max, p.value); }); });
    var ax = axisOf(max), top = max > 0 ? ax.top : 0;     // the review of #23 (item 3): the main chart's axis
    out.forEach(function (s) {
      s.points.forEach(function (p) { p.y = top ? p.value / top * 100 : 0; });
      var sp = splitToday(s.points);
      s.solid = sp.solid; s.tail = sp.tail;
    });
    return { title: title, empty: false, agents: agents, lines: out, top: top, ticks: ax.ticks,
      days: { first: days.length ? days[0].slice(5) : "", last: days.length ? days[days.length - 1].slice(5) : "" } };
  }
  // the day labels under the lines: every k-th, so each has 38 px; the last (today's) always
  function labelStep(n, widthPx) { return n && widthPx > 0 ? Math.max(1, Math.ceil(n * 38 / widthPx)) : 1; }
  function labelShown(i, n, step) { return i === n - 1 || (i % step === 0 && n - 1 - i >= Math.ceil(step / 2)); }
  function activityHash(a) { return a ? "#/efficiency?activity=" + encodeURIComponent(a) : "#/efficiency"; }
  function activityOf(route) { return (route && route.query && route.query.activity) || null; }

  // ---------------------------------------------------------------- v17.2 (K2): tokens per release
  var RELEASE_COLUMNS = [
    { key: "release", label: "Release" }, { key: "installed", label: "Installed" }, { key: "live", label: "Live" },
    { key: "perDay", label: "Tokens / day" }, { key: "perReq", label: "Per requirement" }, { key: "perTask", label: "Per task done" },
    { key: "mix", label: "Mail · code · tests · spec · other" }, { key: "rework", label: "Rework" },
    { key: "nothing", label: "Did nothing" },                       // v17.9 (K3): the wake-ups that did nothing, their share
    { key: "overhead", label: "Overhead" }, { key: "gaps", label: "Gaps per requirement" }, { key: "change", label: "Δ vs previous" }];
  var RELEASE_HIDDEN = ["overhead", "gaps"];
  function releaseInitial() { return { sort: "installed", dir: -1, open: {}, hidden: RELEASE_HIDDEN.slice() }; }
  function releaseSort(s, key) {
    var same = s.sort === key;
    return { sort: key, dir: same ? -s.dir : (key === "release" ? 1 : -1), open: s.open, hidden: s.hidden };
  }
  function releaseToggle(s, release) {
    var open = {};
    Object.keys(s.open || {}).forEach(function (r) { open[r] = s.open[r]; });
    open[release] = !open[release];
    return { sort: s.sort, dir: s.dir, open: open, hidden: s.hidden };
  }
  function showColumn(s, key, on) {
    var hidden = (s.hidden || []).filter(function (c) { return c !== key; });
    if (!on) hidden.push(key);
    return { sort: s.sort, dir: s.dir, open: s.open, hidden: hidden };
  }
  // the four largest activities named, the rest as other; they sum to 1
  function mixParts(by) {
    var keys = Object.keys(by || {}).filter(function (a) { return by[a] > 0; })
      .sort(function (x, y) { return by[y] - by[x] || (x < y ? -1 : 1); });
    var named = keys.slice(0, 4).map(function (a) { return { activity: a, share: by[a] }; });
    var rest = keys.slice(4).reduce(function (n, a) { return n + by[a]; }, 0);
    if (rest > 0) {
      var o = named.filter(function (p) { return p.activity === "other"; })[0];
      if (o) o.share += rest; else named.push({ activity: "other", share: rest });
    }
    return named;
  }
  function mixText(by) {
    var parts = mixParts(by);
    return parts.length ? parts.map(function (p) { return p.activity + " " + Math.round(p.share * 100) + "%"; }).join(" · ") : "—";
  }
  function stamp(t, offsetMin) {
    var s = new Date(t * 1000 + (offsetMin || 0) * 60000).toISOString();
    return s.slice(0, 10) + " " + s.slice(11, 16);
  }
  function relCells(r, offsetMin) {
    return { release: r.release, installed: r.t0 != null ? stamp(r.t0, offsetMin) : "—",
      live: (r.short ? "<1 day" : (r.days != null ? r.days.toFixed(1) + " d" : "—")) +
        (r.halted_days ? " (" + r.halted_days.toFixed(1) + " d halted, left out)" : ""),     // V20 (H5)
      perDay: r.days ? k(r.weighted / r.days) : "—", perReq: k(r.per_req), perTask: k(r.per_task),
      mix: mixText(r.by_activity), rework: pct(r.rework_share), overhead: pct(r.overhead_share), nothing: pct(r.nothing_share),
      gaps: r.gaps_per_req == null ? "—" : r.gaps_per_req.toFixed(2),
      change: r.change == null ? "–" : (r.change > 0 ? "+" : "") + minus(Math.round(r.change * 100) + "%") };
  }
  function relValue(r, key) {
    if (key === "release") return r.release;
    if (key === "installed") return r.t0;
    if (key === "live") return r.days;
    if (key === "perDay") return r.days ? r.weighted / r.days : null;
    if (key === "perReq") return r.per_req;
    if (key === "perTask") return r.per_task;
    if (key === "mix") return (r.by_activity || {}).mail;
    if (key === "rework") return r.rework_share;
    if (key === "nothing") return r.nothing_share;
    if (key === "overhead") return r.overhead_share;
    if (key === "gaps") return r.gaps_per_req;
    return r.change;
  }
  function releaseTable(doc, s, offsetMin) {
    var list = ((doc && doc.releases) || []).slice();
    list.sort(function (a, b) {
      var x = relValue(a, s.sort), y = relValue(b, s.sort);
      if (x == null && y == null) return 0;
      if (x == null) return 1;
      if (y == null) return -1;
      return (x < y ? -1 : x > y ? 1 : 0) * s.dir;
    });
    var hidden = s.hidden || [];
    return { columns: RELEASE_COLUMNS.filter(function (c) { return hidden.indexOf(c.key) === -1; }),
      hiddenColumns: RELEASE_COLUMNS.filter(function (c) { return hidden.indexOf(c.key) !== -1; }),
      rows: list.map(function (r) {
        var open = !!(s.open || {})[r.release];
        return { release: r.release, title: r.carried && r.carried.length ? "carried " + r.carried.join(", ") : "",
          cells: relCells(r, offsetMin), changeTone: r.change == null ? "" : r.change < 0 ? "good" : "bad", open: open,
          canOpen: !!(r.by_agent && r.by_agent.length), short: !!r.short, current: !!r.current,
          undercounted: undercounted(r.undercounted),
          agents: open ? (r.by_agent || []).slice().sort(function (a, b) { return b.weighted - a.weighted; }).map(function (a) {
            var c = relCells({ release: a.agent, t0: null, days: r.days, short: r.short, weighted: a.weighted, per_req: a.per_req,
              per_task: a.per_task, by_activity: a.by_activity, rework_share: a.rework_share, overhead_share: a.overhead_share,
              gaps_per_req: null, change: null }, offsetMin);
            c.installed = ""; c.change = "";
            return { agent: a.agent, cells: c, undercounted: undercounted(a.undercounted) };
          }) : [] };
      }) };
  }
  // the table as shown, as CSV: its visible columns, numbers only (the mix as one column per named share), never a path
  // or a letter's content
  var CSV_MIX = ["mail", "code", "tests", "spec"];
  function releaseCsv(doc, s, offsetMin) {
    var t = releaseTable(doc, s, offsetMin), byRel = {};
    ((doc && doc.releases) || []).forEach(function (r) { byRel[r.release] = r; });
    var head = [], cols = t.columns.map(function (c) { return c.key; });
    var NAMES = { release: "release", installed: "installed", live: "live_days", perDay: "tokens_per_day",
      perReq: "per_requirement", perTask: "per_task", rework: "rework", nothing: "did_nothing_share", overhead: "overhead", gaps: "gaps_per_requirement",
      change: "change" };
    cols.forEach(function (c) { if (c === "mix") head = head.concat(CSV_MIX, ["other"]); else head.push(NAMES[c]); });
    function num(x) { return x == null || !isFinite(x) ? "" : String(Math.round(x * 100) / 100); }
    var lines = [head.join(",")];
    t.rows.forEach(function (row) {
      var r = byRel[row.release], out = [];
      cols.forEach(function (c) {
        if (c === "release") out.push(r.release);
        else if (c === "installed") out.push(row.cells.installed);
        else if (c === "live") out.push(num(r.days));
        else if (c === "perDay") out.push(r.days ? String(Math.round(r.weighted / r.days)) : "");
        else if (c === "perReq") out.push(num(r.per_req));
        else if (c === "perTask") out.push(num(r.per_task));
        else if (c === "mix") {
          var by = r.by_activity || {}, named = 0;
          CSV_MIX.forEach(function (a) { named += by[a] || 0; out.push(num(by[a] || 0)); });
          out.push(num(Math.max(0, 1 - named)));
        } else if (c === "rework") out.push(num(r.rework_share));
        else if (c === "nothing") out.push(num(r.nothing_share));
        else if (c === "overhead") out.push(num(r.overhead_share));
        else if (c === "gaps") out.push(num(r.gaps_per_req));
        else if (c === "change") out.push(num(r.change));
      });
      lines.push(out.join(","));
    });
    return lines.join("\n") + "\n";
  }

  var api = { capacity: capacity, idleClasses: idleClasses, relCells: relCells, inspections: inspections, merges: merges, vaultWork: vaultWork, wakeText: wakeText, fleetWakeups: fleetWakeups, taskLine: taskLine, undercounted: undercounted, labelStep: labelStep, labelShown: labelShown, lines: lines, toggleLine: toggleLine, isolateLine: isolateLine, dayText: dayText, drill: drill, activityHash: activityHash, activityOf: activityOf, chartMode: chartMode, CHART_MODES: CHART_MODES, releaseInitial: releaseInitial, releaseSort: releaseSort, releaseToggle: releaseToggle, showColumn: showColumn, mixParts: mixParts, mixText: mixText, releaseTable: releaseTable, releaseCsv: releaseCsv, RELEASE_COLUMNS: RELEASE_COLUMNS, designPhases: designPhases, ACTIVITIES: ACTIVITIES, timeline: timeline, spanQuery: spanQuery, COLUMNS: COLUMNS, k: k, pct: pct, headline: headline, bars: bars, chart: chart, initial: initial,
    sortBy: sortBy, toggle: toggle, rows: rows, models: models, startup: startup, residual: residual, footer: footer,
    approximate: approximate, fleetNote: fleetNote };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else window.EfficiencyLogic = api;
})();
