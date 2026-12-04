// v19.5: pure functions over GET /api/work (collector/work_source.py), the one document of work every screen reads:
// the Board's three views (By goal, By agent, Unplanned), the Roadmap's phases, the Design screen's gaps and the Health
// screen's waits. No DOM. Browser: window.WorkLogic; node: module.exports. Nothing here works out a figure the collector
// gives: it words and orders them. Colour is never the only sign: every tone has its word.
(function () {
  "use strict";

  var VIEWS = [{ key: "goal", label: "By goal" }, { key: "agent", label: "By agent" }, { key: "unplanned", label: "Unplanned" }];
  // An order's status in its bar: the order drawn, the class, the word
  var STATUS = [
    { key: "done", cls: "seg-done", word: "done" },
    { key: "reported", cls: "seg-prog", word: "reported" },
    { key: "picked", cls: "seg-prog", word: "picked" },
    { key: "open", cls: "seg-todo", word: "open" },
    { key: "new", cls: "seg-todo", word: "new" },
    { key: "held", cls: "seg-held tone-other", word: "held" },
    { key: "stuck", cls: "seg-stuck", word: "stuck" }
  ];
  var LEVELS = ["scope", "goal", "task", "order"];

  function plural(n, one, many) { return n + " " + (n === 1 ? one : (many || one + "s")); }

  // seconds -> "45m", "5h", "2d 2h"
  function dur(s) {
    if (s === null || s === undefined || isNaN(s)) return "";
    s = Math.max(0, Math.round(s));
    if (s < 3600) return Math.max(1, Math.round(s / 60)) + "m";
    if (s < 86400) return Math.floor(s / 3600) + "h";
    var d = Math.floor(s / 86400), h = Math.floor((s % 86400) / 3600);
    return d + "d" + (h ? " " + h + "h" : "");
  }

  // What holds an order (the collector's `hold`), as a box: tone (you: amber, stuck: red, other: grey, moving:
  // purple), a kicker that says it in words, the text, and a mono sub-line. subjectOf(mailId) names a letter.
  function holdBox(h, subjectOf) {
    if (!h) return { tone: "moving", kicker: "NOTHING HOLDS IT", text: "", sub: "", kind: null };
    var age = dur(h.age), at = age ? " · " + age : "";
    var letter = h.letter && subjectOf ? subjectOf(h.letter) : null;
    switch (h.kind) {
      case "you":
        return { tone: "you", kind: "you", kicker: "HELD ON YOU" + at, text: h.text || "",
          sub: h.question + " · put to you" + (letter ? " · " + letter : ""), question: h.question, letter: h.letter || null };
      case "run":
        return { tone: "you", kind: "run", kicker: "RUN REQUEST ON YOU" + at, text: h.run + " waits for you to run it or deny it",
          sub: "factory run " + h.run, run: h.run };
      case "vault":
        return { tone: "other", kind: "vault", kicker: "HELD ON THE VAULT" + at, text: h.text || "",
          sub: h.question + " · put to " + (h.to || "the vault"), question: h.question };
      case "other":
        return { tone: "other", kind: "other", kicker: "HELD ON " + String(h.to || "another agent").toUpperCase() + at,
          text: h.text || "", sub: h.question + " · put to " + (h.to || "another agent"), question: h.question };
      case "order":
        return { tone: "other", kind: "order", kicker: "HELD ON " + h.order + at,
          text: h.order + (h.agent ? " (" + h.agent + ")" : "") + " is " + (h.status || "not done"), sub: "comes after it",
          order: h.order };
      case "stuck":
        return { tone: "stuck", kind: "stuck", kicker: "STUCK, SHOWN TO YOU" + at, text: h.why || "",
          sub: h.by === "denials" ? "stuck by denials: the planner writes its replacement" : "yours: factory board free" };
      default:
        return { tone: "other", kind: "unnamed", kicker: "HELD" + at, text: "held on nothing it can name", sub: "" };
    }
  }

  function openPhase(w) {
    var n = w && w.open_phase;
    return n === null || n === undefined ? null : (w.phases || []).filter(function (p) { return p.number === n; })[0] || null;
  }

  // The By goal view's top line: the phase, then its counts, each with its tone
  function phaseLine(w) {
    var p = openPhase(w);
    if (!p) return null;
    var c = p.counts;
    return [
      { text: "phase " + p.number, tone: "plain" },
      { text: plural(c.goals, "goal"), tone: "plain" },
      { text: plural(c.tasks, "task"), tone: "plain" },
      { text: plural(c.orders, "work order"), tone: "plain" },
      { text: c.held_on_you + " held on you", tone: c.held_on_you ? "you" : "muted" },
      { text: c.held_on_others + " held on others", tone: c.held_on_others ? "other" : "muted" },
      { text: c.stuck + " stuck", tone: c.stuck ? "stuck" : "muted" }
    ];
  }

  // A goal's bar: one segment per status present, in STATUS order; frac of the goal's orders
  function segments(bar) {
    var total = 0;
    Object.keys(bar || {}).forEach(function (k) { total += bar[k]; });
    return STATUS.filter(function (s) { return (bar || {})[s.key]; }).map(function (s) {
      return { key: s.key, cls: s.cls, n: bar[s.key], frac: total ? bar[s.key] / total : 0, label: bar[s.key] + " " + s.word };
    });
  }

  function byId(rows) { var m = {}; (rows || []).forEach(function (r) { m[r.id] = r; }); return m; }

  // A task's orders in order: each with its agent and status; joined: it comes after the one before it; free: it
  // comes after nothing and nothing after it
  function orderChips(t, orders) {
    var prev = null;
    return (t.orders || []).map(function (oid) {
      var o = orders[oid] || { id: oid };
      var chip = { id: oid, agent: o.agent || "", status: o.status || "", joined: !!(prev && (o.after || []).indexOf(prev) >= 0),
        free: o.linked === false, text: oid + " · " + (o.agent || "?") + " · " + (o.status || "?") };
      prev = oid;
      return chip;
    });
  }

  function noOrdersText(t) {
    var n = t.no_orders;
    if (!n) return null;
    return "No work orders yet: " + (n.when === "now" ? "the planner writes them now (" + n.why + ")" : n.why);
  }

  // The By goal view: each goal of the open phase with its tasks
  function goalView(w, subjectOf) {
    var p = openPhase(w);
    if (!p) return { empty: "No phase is open. The Roadmap shows the phases planned and what each still needs.", line: null, goals: [] };
    var goals = byId(w.goals), tasks = byId(w.tasks), orders = byId(w.orders);
    var out = p.goals.map(function (gid) {
      var g = goals[gid];
      var c = g.counts;
      return {
        id: g.id, title: g.title, state: g.state,
        counts: plural(c.tasks, "task") + " · " + plural(c.orders, "order") + " · " + c.held_on_you + " held on you · " +
          c.held_on_others + " held on others · " + c.stuck + " stuck",
        segments: segments(g.bar), proven: g.proven + " of " + plural(g.requirements, "requirement") + " proven",
        tasks: g.tasks.map(function (tid) {
          var t = tasks[tid];
          return { id: t.id, title: t.title, state: t.state, hold: holdBox(t.hold, subjectOf), holdOrder: t.hold ? t.hold.held : null,
            orders: orderChips(t, orders), noOrders: noOrdersText(t) };
        })
      };
    });
    return { empty: out.length ? null : "Phase " + p.number + " is open and has no goals yet.", line: phaseLine(w), goals: out };
  }

  // The By agent view: each agent's job list as the kit ranks it, its model and what it is doing above it
  function agentView(w) {
    var agents = (w.agents || []).map(function (a) {
      return {
        name: a.name, head: [a.model || "model unknown", a.doing || "not running"].join(" · "),
        jobs: (a.jobs || []).map(function (j) {
          var h = holdBox(j.hold);
          return { order: j.order, status: j.status, task: j.task || "",
            waits: j.hold ? (h.kind === "unnamed" ? h.text + (j.hold.age ? " · " + dur(j.hold.age) : "") : h.kicker.toLowerCase()) : (j.waits && j.waits.length ? "waits on " + j.waits.join(", ") : ""),
            tone: j.hold ? h.tone : "moving" };
        }),
        empty: (a.jobs || []).length ? null : "No work orders."
      };
    });
    var k = w.week || {};
    var week = "Last 7 days: " + plural(k.runs || 0, "run request") + " · " + plural(k.answered || 0, "question") + " answered · " +
      plural(k.confirmed || 0, "verdict") + " confirmed · " + (k.denied || 0) + " denied";
    return { agents: agents, week: week };
  }

  function gapRow(r) {
    return { gap: r.gap === "kit" ? (r.rule || "kit check") : r.gap, level: r.level, phase: r.phase, where: (r.where || []).join(", ") || "—",
      missing: r.missing || "", kind: r.kind || "other", holds: (r.holds || []).join(", ") || "nothing named", age: dur(r.age) || "—",
      why: r.why || "not recorded" };
  }

  // The Unplanned view: counts, then the three tables in order, then what else the planner found
  function unplannedView(w) {
    var u = (w && w.unplanned) || {};
    var c = u.counts || { with_you: 0, with_vault: 0, planner_gaps: 0, tasks_without_orders: 0 };
    var total = c.with_you + c.with_vault + c.planner_gaps + c.tasks_without_orders;
    var tables = [
      { key: "you", title: "With you", tone: "you", rows: (u.with_you || []).map(gapRow),
        none: "No gap waits on you." },
      { key: "vault", title: "With the vault", tone: "other", rows: (u.with_vault || []).map(gapRow),
        none: "No gap waits on the vault." },
      { key: "planner", title: "The planner fills, from the code", tone: "other",
        rows: ((u.planner || {}).gaps || []).map(gapRow),
        tasks: ((u.planner || {}).tasks || []).map(function (t) {
          var f = t.found || {};
          return { task: t.task, title: t.title || "", phase: t.phase, when: t.when === "now" ? "now: " + t.why : t.why,
            found: [plural(f.gaps || 0, "gap") + " filed", (f.already_true || 0) + " already true"].join(" · ") };
        }),
        none: "Every task has its work orders." }
    ];
    var f = u.found;
    var found = f ? "Also found this phase (phase " + f.phase + "): " + plural(f.already_true, "requirement") +
      " already true in the code · " + plural(f.untestable, "requirement") + " that could not be tested as written · " +
      plural(f.split, "task") + " split across trades · " + plural(f.replaced, "order") + " replaced after denials" : null;
    return {
      empty: total ? null : "Nothing is unplanned: no gap is open, and every task has its work orders.",
      counts: [plural(c.with_you, "gap") + " with you", plural(c.with_vault, "gap") + " with the vault",
        plural(c.planner_gaps, "gap") + " with the planner", plural(c.tasks_without_orders, "task") + " without orders"],
      tables: tables, found: found
    };
  }

  // A view key from a hash part or a remembered choice; By goal by default
  function viewKey(k) { return VIEWS.some(function (v) { return v.key === k; }) ? k : "goal"; }

  var api = { VIEWS: VIEWS, STATUS: STATUS, LEVELS: LEVELS, dur: dur, plural: plural, holdBox: holdBox, openPhase: openPhase,
    phaseLine: phaseLine, segments: segments, orderChips: orderChips, noOrdersText: noOrdersText, goalView: goalView,
    agentView: agentView, gapRow: gapRow, unplannedView: unplannedView, viewKey: viewKey };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else window.WorkLogic = api;
})();
