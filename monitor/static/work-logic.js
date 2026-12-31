// v19.5: pure functions over GET /api/work (collector/work_source.py), the one document of work every screen reads:
// the Board's three views (By goal, By agent, Unplanned), the Roadmap's phases, the Design screen's gaps and the Health
// screen's waits. No DOM. Browser: window.WorkLogic; node: module.exports. Nothing here works out a figure the collector
// gives: it words and orders them. Colour is never the only sign: every tone has its word.
(function () {
  "use strict";
  var SCALE = typeof module !== "undefined" && module.exports ? require("./scale-logic.js") : window.ScaleLogic;   // #47 (11)
  var HALT = typeof module !== "undefined" && module.exports ? require("./halt-logic.js") : window.HaltLogic;   // V20 (H5)

  var VIEWS = [{ key: "goal", label: "By goal" }, { key: "agent", label: "By agent" }, { key: "unplanned", label: "Unplanned" }];
  // An order's status in its bar: the order drawn, the class, the word
  var STATUS = [
    { key: "done", cls: "seg-done", word: "done" },
    { key: "confirmed", cls: "seg-prog", word: "confirmed, being merged" },      // v2.0.0 (part 3): done once the kit has merged it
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
          sub: "factory run " + h.run + ", or factory deny " + h.run + ' "<reason>"', run: h.run };   // as Needs you says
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
          sub: h.by === "denials" ? "stuck by denials: the planner writes its replacement"
            : h.by === "version" ? "a change of version: the planner has what failed put right and asks again, or gives it up"
            : "yours: factory board free " + (h.order || h.held || "<wo>"), order: h.order || h.held || null };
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

  // A goal's bar: one segment per status present, in STATUS order; frac of the goal's orders. With the goal's counts
  // (the review of #47, screens 5), the held split in two: held on the owner (amber, his) and held on others (grey).
  function segments(bar, counts) {
    var total = 0;
    Object.keys(bar || {}).forEach(function (k) { total += bar[k]; });
    var out = [];
    STATUS.filter(function (s) { return (bar || {})[s.key]; }).forEach(function (s) {
      var n = bar[s.key];
      if (s.key === "held" && counts) {
        var you = Math.min(n, counts.held_on_you || 0);
        [[you, "seg-held tone-you", "held on you", "held-you"], [n - you, s.cls, "held on others", "held"]].forEach(function (p) {
          if (p[0]) out.push({ key: p[3], cls: p[1], n: p[0], frac: total ? p[0] / total : 0, label: p[0] + " " + p[2] });
        });
        return;
      }
      out.push({ key: s.key, cls: s.cls, n: n, frac: total ? n / total : 0, label: n + " " + s.word });
    });
    return out;
  }

  // v22.3 (K8): a goal's bar in its parts, goal work first, then orders picked before the lists, then the punch list, its
  // segments drawn lower; each part's segments are fractions of the whole goal. No lists: the bar as it was.
  var PARTS = [["must", "goal work"], ["unrecorded", "list not recorded"], ["punch", "punch list"]];
  function goalSegments(g) {
    if (!g.lists) return segments(g.bar, g.counts || {});
    var total = 0, out = [];
    PARTS.forEach(function (p) { total += g.lists.kinds[p[0]].orders; });
    PARTS.forEach(function (p) {
      var k = g.lists.kinds[p[0]];
      segments(k.bar, k).forEach(function (s, i) {
        out.push({ key: s.key, cls: s.cls + (p[0] === "punch" ? " seg-punch" : "") + (i ? "" : " seg-part"), n: s.n,
          frac: total ? s.n / total : 0, part: p[0], label: p[1] + ": " + s.label });
      });
    });
    return out;
  }
  // a bar's segments in words, each part named once: "goal work: 1 stuck, 2 done; punch list: 1 picked"
  function segmentsText(segs) {
    var out = [], part = null;
    segs.forEach(function (s) {
      var text = s.part ? s.label.slice(s.label.indexOf(": ") + 2) : s.label;
      if (s.part && s.part !== part) out.push(s.label); else if (out.length) out[out.length - 1] += ", " + text; else out.push(text);
      part = s.part;
    });
    return out.join("; ");
  }
  // "Goal orders 84 of 96 · Punch list 31 done, 14 left, limit 10": orders for goal work, tasks for the punch list, as its
  // limit counts them (the limit is the phase's, so a goal's line has none)
  function listsLine(l) {
    if (!l) return null;
    var k = l.kinds, p = l.punch, away = [];
    [["merged", p.merged], ["dropped", p.dropped], ["moved", p.moved]].forEach(function (w) { if (w[1]) away.push(w[1] + " " + w[0]); });
    return "Goal orders " + k.must.done + " of " + k.must.orders + " · Punch list " + [p.done + " done"].concat(away, [p.left + " left"],
      l.limit === undefined ? [] : ["limit " + l.limit]).join(", ") +
      (k.unrecorded.orders ? " · " + plural(k.unrecorded.orders, "order") + " picked before the lists: not recorded" : "");
  }
  // what the lists make of the phase now: held by its punch list alone, and its check
  function listsNow(l) {
    if (!l) return [];
    var out = [], c = l.check;
    if (l.held_since) out.push({ text: "Held by its punch list alone · " + dur(l.held_seconds), tone: "other" });
    else if (l.held_seconds) out.push({ text: "Was held by its punch list alone for " + dur(l.held_seconds), tone: "muted" });
    if (c) out.push({ text: c.state === "waits" ? "Phase check waits: " + c.why : c.state === "settling" ? "Phase check: waits for the orders under way"
      : "Phase check " + c.order + ": " + (c.state === "open" ? "under way" : "ended" + (c.left_out ? ", " + plural(c.left_out, "part") +
        " not covered" : "")) + (c.blocks ? ", " + plural(c.blocks, "finding") + " blocked the phase" : ""), tone: "muted" });
    return out;
  }
  // what each kind cost the phase
  function listsCosts(l) {
    if (!l) return [];
    return PARTS.filter(function (p) { return l.kinds[p[0]].orders || l.kinds[p[0]].tokens; }).map(function (p) {
      var k = l.kinds[p[0]];
      return cap(p[1]) + ": " + plural(k.done, "order") + " done · " + tok(k.tokens) + " weighted tokens · " +
        (k.building ? dur(k.building) : "no time") + " building · " + plural(k.denials, "denial");
    });
  }

  // A goal card's edge (the review of #47, screens 5): an order held on the owner first, then a stuck one, then any order
  // moving or done, then held on others; a goal with no orders is grey
  function goalTone(g) {
    var c = g.counts || {}, bar = g.bar || {};
    if (c.held_on_you) return "you";
    if (c.stuck) return "stuck";
    if (["done", "confirmed", "reported", "picked", "open", "new"].some(function (k) { return bar[k]; })) return "moving";
    return "other";
  }

  function byId(rows) { var m = {}; (rows || []).forEach(function (r) { m[r.id] = r; }); return m; }

  // A task's orders in order: each with its agent and status; joined: it comes after the one before it; free: it
  // comes after nothing and nothing after it
  function orderChips(t, orders) {
    var prev = null;
    return (t.orders || []).map(function (oid) {
      var o = orders[oid] || { id: oid };
      var chip = { id: oid, agent: o.agent || "", status: o.status || "", joined: !!(prev && (o.after || []).indexOf(prev) >= 0),
        free: o.linked === false && !o.score, score: o.score || null,       // v21.2 (K1): a ready order's score in words
        text: oid + " · " + (o.agent || "?") + " · " + (o.status || "?") + (o.score ? " · " + o.score : "") };
      prev = oid;
      return chip;
    });
  }

  function noOrdersText(t) {
    var n = t.no_orders;
    if (!n) return null;
    return "No work orders yet: " + (n.when === "now" ? "the planner writes them now (" + n.why + ")" : n.why);
  }

  // The review of #47 (screens 4): a task with no orders that a gap holds (no_orders.when "gap"): the gap, from the
  // unplanned board's tables (the one whose `holds` names the task), in a box like a hold's: amber when it is with the
  // owner, grey otherwise. Not in the tables: its name from no_orders.why, grey.
  var GAP_WITH = { owner: "with you", vault: "with the vault", planner: "with the planner" };
  function gapHold(w, t) {
    var u = (w && w.unplanned) || {}, n = t.no_orders || {};
    var rows = (u.with_you || []).concat(u.with_vault || [], (u.planner || {}).gaps || []);
    var named = (String(n.why || "").match(/^(\S+) holds it/) || [])[1] || null;
    var g = rows.filter(function (r) { return (r.holds || []).indexOf(t.id) >= 0 && (!named || r.gap === named); })[0] ||
      rows.filter(function (r) { return named && r.gap === named; })[0] || null;
    var id = g ? g.gap : named || "a gap";
    var age = g ? dur(g.age) : "";
    return { tone: g && g.who === "owner" ? "you" : "other", kind: "gap", kicker: "HELD ON " + id + (age ? " · " + age : ""),
      text: g ? g.missing || "" : n.why || "", sub: g ? id + " · " + (GAP_WITH[g.who] || "with " + (g.who || "no one named")) : "",
      gap: id };
  }

  function taskHold(w, t, subjectOf) {
    if (!t.hold && t.no_orders && t.no_orders.when === "gap") return gapHold(w, t);
    return holdBox(t.hold, subjectOf);
  }

  // The By goal view: each goal of the open phase with its tasks
  function goalView(w, subjectOf) {
    var p = openPhase(w);
    if (!p) return { empty: "No phase is open. The Roadmap shows the phases planned and what each still needs.", line: null, goals: [],
      counts: null };
    var goals = byId(w.goals), tasks = byId(w.tasks), orders = byId(w.orders);
    var out = p.goals.map(function (gid) {
      var g = goals[gid];
      var c = g.counts;
      return {
        id: g.id, title: g.title, state: g.state, tone: goalTone(g),
        counts: plural(c.tasks, "task") + " · " + plural(c.orders, "order") + " · " + c.held_on_you + " held on you · " +
          c.held_on_others + " held on others · " + c.stuck + " stuck",
        segments: goalSegments(g), lists: listsLine(g.lists), proven: g.proven + " of " + plural(g.requirements, "requirement") + " proven",
        tasks: g.tasks.map(function (tid) {
          var t = tasks[tid];
          return { id: t.id, title: t.title, state: t.state, onList: t.list === "punch" ? "punch list" + (t.carried ? ", carried" : "") : null, hold: taskHold(w, t, subjectOf), holdOrder: t.hold ? t.hold.held : null,
            orders: orderChips(t, orders), noOrders: noOrdersText(t) };
        })
      };
    });
    return { empty: out.length ? null : "Phase " + p.number + " is open and has no goals yet.", line: phaseLine(w), goals: out,
      lists: listsLine(p.lists), listsNow: listsNow(p.lists), counts: BOARD_COUNTS };
  }

  // the second review of #47 (data 3): the planner's jobs the record holds; its spec jobs read git, and are not here
  var PLANNER_JOB = { phase: "plan its goals: write their tasks", stuck: "stuck by denials: write its replacement",
    orders: "write its orders", question: "a question put to it: answer it" };
  var PLANNER_NONE = "No jobs on the record: no phase to plan, no question, no stuck order, no task to order.";

  // The By agent view: each agent's job list as the kit ranks it, its model and what it is doing above it
  function agentView(w) {
    var agents = (w.agents || []).map(function (a) {
      return {
        name: a.name, head: [a.model || "model unknown", a.doing || "not running"].join(" · "),
        jobs: (a.jobs || []).map(function (j) {
          if (j.job) return { order: j.order, status: j.status, task: j.task && j.task !== j.order ? j.task : "",
            tone: "moving", waits: j.what || PLANNER_JOB[j.status] || "write its orders" };       // the planner's jobs
          var h = holdBox(j.hold);
          return { order: j.order, status: j.status, task: j.task || "",
            waits: j.hold ? (h.kind === "unnamed" ? h.text + (j.hold.age ? " · " + dur(j.hold.age) : "") : h.kicker.toLowerCase()) : (j.waits && j.waits.length ? "waits on " + j.waits.join(", ") : ""),
            tone: j.hold ? h.tone : "moving" };
        }),
        empty: (a.jobs || []).length ? null : a.type === "planner" ? PLANNER_NONE : "No work orders."
      };
    });
    var k = w.week || {};
    var week = "Last 7 days: " + plural(k.runs || 0, "run request") + " · " + plural(k.answered || 0, "question") + " answered · " +
      plural(k.confirmed || 0, "verdict") + " confirmed · " + (k.denied || 0) + " denied";
    return { agents: agents, week: week };
  }

  // The review of #47 (screens 17): a spec link as words: [[ ]] dropped, an alias wins, a block anchor (#^…) drops, a
  // heading reads after its page ("The Store › Readings")
  function readable(s) {
    s = String(s === null || s === undefined ? "" : s).replace(/^\[\[/, "").replace(/\]\]$/, "");
    var bar = s.indexOf("|");
    if (bar >= 0) return s.slice(bar + 1);
    var i = s.indexOf("#");
    if (i < 0) return s;
    var page = s.slice(0, i), anchor = s.slice(i + 1);
    if (!anchor || anchor.charAt(0) === "^") return page || anchor.replace(/^\^/, "");
    return page ? page + " › " + anchor : anchor;
  }
  function readableLinks(text) { return String(text).replace(/\[\[([^\]]+)\]\]/g, function (m, inner) { return readable(inner); }); }

  function gapRow(r) {
    return { gap: r.gap === "kit" ? (r.rule || "kit check") : r.gap, level: r.level, phase: r.phase,
      where: (r.where || []).map(readable).join(", ") || "—",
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
    // the review of #47 (screens 9): what the planner found, as tiles: a count and what it counts
    var word = function (n, one) { return n === 1 ? one : one + "s"; };
    var found = f ? { title: "Also found this phase (phase " + f.phase + ")", tiles: [
      { n: f.already_true || 0, text: word(f.already_true || 0, "requirement") + " already true in the code" },
      { n: f.untestable || 0, text: word(f.untestable || 0, "requirement") + " that could not be tested as written" },
      { n: f.split || 0, text: word(f.split || 0, "task") + " split across rooms" },
      { n: f.replaced || 0, text: word(f.replaced || 0, "order") + " replaced after denials" }] } : null;
    return {
      empty: total ? null : "Nothing is unplanned: no gap is open, and every task has its work orders.",
      counts: [plural(c.with_you, "gap") + " with you", plural(c.with_vault, "gap") + " with the vault",
        plural(c.planner_gaps, "gap") + " with the planner", plural(c.tasks_without_orders, "task") + " without orders"],
      tables: tables, found: found
    };
  }

  // ---------------------------------------------------------------- the Roadmap (K3)
  var HOLDER = { owner: "you", vault: "the vault", planner: "the planner" };

  function pct(x) { return Math.round(x * 100) + "%"; }

  // The four planning steps as counts: scope defined (and who has it when not), goals written, goals with their
  // tasks written, tasks with their orders
  function planSteps(st) {
    var sc = st.scope || {};
    return [
      { label: "Scope defined", text: sc.defined ? "yes" : "no: " + (HOLDER[sc.who] || "no one") + " " + (sc.who === "owner" ? "have" : "has") + " it",
        done: !!sc.defined },
      { label: "Goals written", text: String(st.goals || 0), done: (st.goals || 0) > 0 },
      { label: "Tasks written", text: st.tasks.done + " of " + st.tasks.of + " goals", done: st.tasks.of > 0 && st.tasks.done === st.tasks.of },
      { label: "Tasks with orders", text: st.ordered.done + " of " + st.ordered.of, done: st.ordered.of > 0 && st.ordered.done === st.ordered.of }
    ];
  }

  function openGaps(o) {
    return "Open gaps: " + (o.owner || 0) + " with you · " + (o.vault || 0) + " with the vault · " + (o.planner || 0) + " with the planner";
  }
  function openGapsYou(o) { return (o.owner || 0) + " with you"; }     // #47 second (screens 6): drawn amber when not 0

  // the second review of #47, the owner's ruling (screens 16): each goal's bar (as the Board's) and its share of
  // requirements proven, on every phase's card; and the key that says what each segment counts
  var BAR_KEY = [{ cls: "seg-done", text: "done" }, { cls: "seg-prog", text: "in progress: picked, reported or being merged" },
    { cls: "seg-todo", text: "to do: open or new" }, { cls: "seg-held tone-you", text: "held on you" },
    { cls: "seg-held tone-other", text: "held on others" }, { cls: "seg-stuck", text: "stuck" }];
  var LIST_KEY = { cls: "seg-done seg-punch", text: "lower: the punch list" };      // v22.3: only where a phase has lists
  function barKeys(w) {
    return ((w && w.phases) || []).some(function (p) { return p.lists; }) ? BAR_KEY.concat([LIST_KEY]) : BAR_KEY;
  }
  function goalBar(x) {
    return { segments: goalSegments(x),
      pct: x.requirements ? Math.round(100 * (x.proven || 0) / x.requirements) + "%" : "–" };
  }
  function goalLine(goals, gid, text, planned) {
    var x = goals[gid] || { id: gid, title: "", bar: {}, counts: { orders: 0 }, proven: 0, requirements: 0 };
    var b = planned ? { segments: [], pct: "–" } : goalBar(x);   // a phase to come has nothing begun to draw
    return { id: x.id, title: x.title, state: x.state, text: text ? text(x) : "", lists: planned ? null : listsLine(x.lists), segments: b.segments, pct: b.pct,
      proven: (x.proven || 0) + " of " + plural(x.requirements || 0, "requirement") + " proven" };
  }
  function place(p) { return p.state === "finished" ? "accomplished" : p.state === "open" ? "current" : "planned"; }
  function phaseCounts(w) {
    var n = { accomplished: 0, current: 0, planned: 0 };
    ((w && w.phases) || []).forEach(function (p) { n[place(p)] += 1; });
    return n;
  }

  function phaseItem(p, goals) {
    var c = p.counts, g = p.gaps, v = p.verdicts;
    var it = { type: "phase", number: p.number, state: p.state, title: "Phase " + p.number, goals: [], steps: null, gaps: null,
      you: null, lines: [], lists: listsLine(p.lists), listsNow: listsNow(p.lists), listsCosts: listsCosts(p.lists) };
    if (p.state === "finished") {
      it.kicker = "FINISHED · CLOSED " + (p.closed || "on a day not recorded") + (p.version ? " · VERSION " + p.version : "");
      it.tone = "done";
      it.lines = [
        plural(c.goals, "goal") + " · " + plural(c.tasks, "task") + " · " + plural(c.orders, "work order"),
        p.proven + " of " + plural(p.requirements, "requirement") + " proven",
        "Gaps: " + g.found_build + " found in build" + (g.build_per_requirement === null ? "" : " (" +
          g.build_per_requirement.toFixed(2) + " per requirement)") + " · " + g.found_planning + " found while planning · " +
          g.resolved_by_vault + " settled by the vault, " + g.to_owner + " put to you",
        v.confirmed + v.denied ? "Verdicts: " + v.denied + " of " + (v.confirmed + v.denied) + " denied (" + pct(v.denied_share) + ")"
          : "Verdicts: none recorded"
      ];
      it.goals = p.goals.map(function (gid) { return goalLine(goals, gid); });
      return it;
    }
    if (p.will_make) it.lines = ["Its close makes version " + p.will_make];       // v2.0.0 (part 1, K7)
    it.steps = planSteps(p.steps);
    if (p.state === "open") {
      it.kicker = "OPEN SINCE " + (p.opened || "a day not recorded");
      it.fill = p.requirements ? p.proven / p.requirements : 0;     // the spine's marker: the share of requirements proven
      it.tone = "moving";
      it.goals = p.goals.map(function (gid) {
        return goalLine(goals, gid, function (x) {
          return ((x.bar || {}).done || 0) + " of " + plural(x.counts.orders, "order") + " done · " + x.proven + " of " +
            plural(x.requirements, "requirement") + " proven"; });
      });
      it.you = c.held_on_you ? { text: plural(c.held_on_you, "order") + " held on you" + (p.oldest_on_you ? " · the oldest " +
        dur(p.oldest_on_you) : ""), tone: "you" } : { text: "No order held on you", tone: "muted" };
      it.gaps = openGaps(g.open);
      it.gapsYou = g.open.owner ? openGapsYou(g.open) : null;
      return it;
    }
    it.kicker = p.state === "planned" ? "PLANNED" : "BEING PLANNED";
    it.tone = "other";
    it.goals = p.goals.map(function (gid) { return goalLine(goals, gid, null, true); });
    it.gaps = openGaps(g.open);
    it.gapsYou = g.open.owner ? openGapsYou(g.open) : null;
    return it;
  }

  // The Roadmap's spine, oldest first: the finished phases (by the day each closed, or its
  // last goal was accomplished) and the kit's upgrades (by their
  // day) in the order of time, Now, the open phase, then the phases planned and being planned by number
  function phaseSpine(w, show) {
    var phases = (w && w.phases) || [];
    if (!phases.length) return [{ type: "empty", text: "No phases in the board's record yet: the owner writes the first phase's scope." }];
    var shown = function (p) { return !show || show[place(p)] !== false; };   // the toggles; the upgrades go with the finished
    phases = phases.filter(shown);
    var goals = byId(w.goals);
    var past = phases.filter(function (p) { return p.state === "finished"; }).map(function (p) {
      return { day: p.closed || p.accomplished || "", item: phaseItem(p, goals) };
    });
    (show && show.accomplished === false ? [] : w.upgrades || []).forEach(function (u) {
      past.push({ day: u.day || "", item: { type: "upgrade", kicker: "FACTORY UPGRADE · " + (u.day || "day not recorded"),
        // v21 (K8): the releases the install carried (a catch-up's walk), after the one installed
        text: "kit " + u.version + ((u.carried || []).length ? " (carried " + u.carried.join(", ") + ")" : ""),
        tone: "muted" } });
    });
    past.sort(function (a, b) { return a.day < b.day ? -1 : a.day > b.day ? 1 : 0; });
    var out = past.map(function (x) { return x.item; });
    out.push({ type: "now", text: "Now" + (w.version ? " · version " + w.version : ""), when: w.now || "" });
    phases.filter(function (p) { return p.state === "open"; }).forEach(function (p) { out.push(phaseItem(p, goals)); });
    phases.filter(function (p) { return p.state === "planned" || p.state === "planning"; }).forEach(function (p) {
      out.push(phaseItem(p, goals));
    });
    return out;
  }

  // ---------------------------------------------------------------- the Design screen (K4)
  function per(x) { return x === null || x === undefined ? "—" : x.toFixed(2); }
  function base(path) { return String(path || "").split("/").pop(); }
  function utcDay(t) { return new Date(t * 1000).toISOString().slice(0, 10); }

  function designView(w) {
    var phases = (w.phases || []);
    var open = openPhase(w);
    var done = phases.filter(function (p) { return p.state === "finished"; });
    var last = done.length ? done[done.length - 1] : null;
    var now = open || last;
    var headline;
    if (!now) headline = { text: "No phase yet: nothing is built against the spec.", tone: "muted" };
    else {
      var a = now.gaps.build_per_requirement;
      var head = per(a) + " gaps found in build per requirement in phase " + now.number;
      var prev = open ? last : (done.length > 1 ? done[done.length - 2] : null);
      if (!prev || prev.gaps.build_per_requirement === null || a === null) {
        headline = { text: head + "; no finished phase to set it against", tone: "muted" };
      } else {
        var b = prev.gaps.build_per_requirement;
        headline = { text: head + ", against " + per(b) + " in phase " + prev.number + ": " + (a < b ? "fewer" : a > b ? "more" : "the same"),
          tone: a < b ? "moving" : a > b ? "bad" : "muted" };     // the review of #47 (13): worse is red, not his amber
      }
    }
    var table = {
      head: ["Phase", "Requirements", "Gaps the planner found", "Gaps found in build", "In build per requirement",
        "Settled by the vault", "Came to you"],
      rows: phases.filter(function (p) { return p.state === "finished" || p.state === "open"; }).map(function (p) {
        var g = p.gaps;
        return { phase: p.number, state: p.state, cells: [p.number, String(p.requirements), String(g.found_planning),
          String(g.found_build), per(g.build_per_requirement), String(g.resolved_by_vault), String(g.to_owner)] };
      })
    };
    var d = w.design || { open_series: [], marks: [], by_level: {}, questions: [] };
    var totals = { owner: 0, vault: 0, planner: 0 };
    var small = { rows: LEVELS.map(function (lv) {
      var c = (d.by_level || {})[lv] || { owner: 0, vault: 0, planner: 0 };
      totals.owner += c.owner; totals.vault += c.vault; totals.planner += c.planner;
      return { level: lv, owner: c.owner, vault: c.vault, planner: c.planner };
    }), totals: totals };
    var max = 0;
    (d.open_series || []).forEach(function (r) { if (r.open > max) max = r.open; });
    var series = { axis: "open gaps", unit: "gaps", max: max,
      under: (d.open_series || []).length ? "Day of the month, " + d.open_series[0].day + " to " +       // #47 second (screens 2)
        d.open_series[d.open_series.length - 1].day + ", in the factory's time zone; each bar is the gaps open at the day's end, " +
        "today's now." : "",
      days: (d.open_series || []).map(function (r) { return { day: r.day, open: r.open, frac: max ? r.open / max : 0 }; }),
      marks: (d.marks || []).map(function (m) {
        return { day: m.day, text: m.name + ": closed " + plural(m.closed, "gap") + ", opened " + m.opened };
      }),
      empty: max ? null : "No gap was open in the last fourteen days." };
    var kinds = { phase: now ? now.number : null, rows: now ? Object.keys(now.gaps.by_kind).sort().map(function (k) {
      return { kind: k, planning: now.gaps.by_kind[k].planning, build: now.gaps.by_kind[k].build };
    }) : [] };
    var r = w.resolution || { open: [], read: false };
    var resolution = { lines: (r.open || []).map(function (l) { return readableLinks(String(l).replace(/^- /, "")); }),
      empty: !r.read ? "The resolution doc was not read: no vault is named, or it is not there yet."
        : (r.open || []).length ? null : "Nothing to review: the vault has settled nothing that waits for a design session." };
    var questions = (d.questions || []).map(function (q) {
      return { id: q.id, text: q.text, age: dur(q.age), holds: q.holds.length ? q.holds.join(", ") : "no order",
        who: q.holder === "you" ? "you" : q.holder === "vault" ? "the vault (" + q.to + ")" : (q.to || "someone not named"),
        tone: q.holder === "you" ? "you" : "other", letter: q.letter || null };
    });
    var cos = (w.change_orders || []).slice().sort(function (a, b) { return (b.t || 0) - (a.t || 0); }).map(function (c) {
      return { name: base(c.name), text: base(c.name) + " · from " + (c.from || "design") + " · " + (c.day || (c.t ? utcDay(c.t) : "day not recorded")) +
        " · closed " + plural(c.closed || 0, "gap") + " · opened " + (c.opened || 0) };
    });
    return { headline: headline, phases: table, unplanned: small, series: series, kinds: kinds, resolution: resolution,
      questions: questions, changeOrders: cos, changeOrdersEmpty: cos.length ? null : "No change order applied yet." };
  }

  // ---------------------------------------------------------------- the Efficiency screen's order panels (K5)
  // weighted tokens: "373.5k", "1.25M"; two decimals at most, none trailing
  function tok(n) {
    if (n === null || n === undefined || !isFinite(n)) return "—";
    var a = Math.abs(n);
    var t = a >= 1e6 ? (n / 1e6).toFixed(2) : a >= 1e3 ? (n / 1e3).toFixed(2) : String(Math.round(n));
    if (t.indexOf(".") >= 0) t = t.replace(/0+$/, "").replace(/\.$/, "");
    return t + (a >= 1e6 ? "M" : a >= 1e3 ? "k" : "");
  }
  function share(x) { return x === null || x === undefined ? "—" : Math.round(x * 100) + "%"; }
  function cap(s) { return s.charAt(0).toUpperCase() + s.slice(1); }
  // #49 first (figures 10): beside the seats, the rest of the week, so they visibly add up to the whole
  function restOfWeek(f, seats) {
    if (!f.week_tokens) return [];
    var used = seats.reduce(function (a, x) { return a + (x.weighted || 0); }, 0);
    var rest = Math.max(0, f.week_tokens - used);
    return ["the rest of the week " + share(rest / f.week_tokens) + " (" + tok(rest) + ")"];
  }
  // v19.6 (K4): an order's points of the weekly limit, from the meter's movement while it ran: always said to be an
  // estimate (other sessions, the owner's too, move the same meter), and said to be shared when another order was
  function points(p, shared, partial) {
    var r = Math.round(p * 10) / 10;            // #49 first (figures 10): "about 1 point"
    var n = p < 0.1 ? "under 0.1 points" : "about " + r + (r === 1 ? " point" : " points");
    return n + " of the weekly limit (" + (partial ? "a partial estimate: the meter was not read across the whole order"
      : "an estimate") + (shared ? ", shared with " + plural(shared, "other order") : "") + ")";     // figures 5
  }

  // An order's cost in its parts: its own session first, then each subagent run
  function orderParts(o) {
    return ((o && o.cost && o.cost.parts) || []).map(function (p, i) {
      return { name: p.name, model: p.model, own: i === 0, weighted: p.weighted,
        text: p.name + " · " + (p.model || "model unknown") + " · " + tok(p.weighted) + " weighted" +
          (p.start_size ? " · started at " + tok(p.start_size) : "") };
    });
  }

  function spendView(w, eff) {
    var s = (w && w.spend) || { counted: false, since: null, confirmed: { days: 28, marks: [], by_type: {} }, agents: [],
      figures: { by_model: {}, opus_share: null, denied: { denied: 0, of: 0, share: null }, start_sizes: {} } };
    var from = s.since_day || (s.since ? utcDay(s.since) : null);       // #47 second (data 5a): the factory's day
    var before = s.subagents_from && s.subagents_from_t && ((s.confirmed || {}).marks || []).some(function (m) { return m.ended < s.subagents_from_t; });
    var since = s.counted ? "Order costs counted since " + (from || "a day not recorded") + "." +
        (s.subagents === false ? " No subagent run is recorded yet, so each cost is its own session's."
          : before ? " Subagent runs count from " + s.subagents_from + ": the marks before it are each its own session's cost."
          : "")
      : "No order cost yet: the monitor counts them from " + (from ? from + ", as each order ends." : "the upgrade that records them.");
    var tail = from ? " Order costs count from " + from + "." : "";
    var c = s.confirmed, top = 0;
    c.marks.forEach(function (m) { if (m.weighted > top) top = m.weighted; });
    var at = function (v) { return top ? v / top : 0; };
    var confirmed = {
      axis: "weighted tokens per order", unit: "weighted tokens", top: tok(top), days: c.days,
      marks: c.marks.map(function (m) {
        return { order: m.order, type: m.type, x: at(m.weighted), label: m.order + " · " + (m.agent || "?") + " · " + tok(m.weighted) +
          " weighted · " + plural(m.parts, "part") + (m.points ? " · " + points(m.points.pct, m.points.shared, m.points.partial) : "") };
      }),
      median: c.median === null || c.median === undefined ? null : { x: at(c.median), text: "middle order " + tok(c.median) },
      p85: c.p85 === null || c.p85 === undefined ? null : { x: at(c.p85), text: "85 of 100 under " + tok(c.p85) },
      byType: Object.keys(c.by_type || {}).sort().map(function (t) {
        var b = c.by_type[t];
        return { type: t, orders: plural(b.orders, "order"), median: tok(b.median), p85: tok(b.p85) };
      }),
      empty: c.marks.length ? null : "No order confirmed in the last " + c.days + " days." + tail
    };
    var rework = {};
    ((eff && eff.agents) || []).forEach(function (a) { rework[a.agent] = a.rework_share; });
    var big = 0;
    s.agents.forEach(function (a) { big = Math.max(big, a.own + a.subagents); });
    var agents = {
      rows: s.agents.map(function (a) {
        return { agent: a.agent, type: a.type, own: tok(a.own), ownFrac: big ? a.own / big : 0,
          subagents: a.subagent_runs ? tok(a.subagents) + " in " + plural(a.subagent_runs, "run") : "none",
          subFrac: big ? a.subagents / big : 0, orders: plural(a.orders, "order"), perReq: tok(a.per_requirement),
          rework: a.agent in rework ? share(rework[a.agent]) : "—" };
      }),
      empty: s.agents.length ? null : "No order worked this week." + tail, unit: "weighted tokens"
    };
    var f = s.figures, bt = c.by_type || {};
    var models = Object.keys(f.by_model || {}).filter(function (m) { return m !== "opus"; })
      .sort(function (a, b) { return f.by_model[b] - f.by_model[a]; });
    var starts = Object.keys(f.start_sizes || {}).sort().map(function (t) {
      var x = f.start_sizes[t], subs = Object.keys(x.subagents || {});
      return t + " " + tok(x.own) + " own" + (subs.length ? "; subagents " + subs.map(function (n) { return n + " " + tok(x.subagents[n]); }).join(", ") : "");
    });
    // v19.6 (K4): the headline and each Opus seat are shares of all the week's weighted tokens (the ledger's, data
    // decision 3); tests and code orders apart; a denied order's two passes; the days the ledger holds incomplete
    var seats = f.seats || [], kinds = f.kinds || {}, passes = f.denied_passes || [], gaps = f.incomplete_days || [];
    var anySeat = seats.some(function (x) { return x.share !== null && x.share !== undefined; });
    var gone = f.unavailable ? "could not be read: " + f.unavailable : null;     // #49 first (figures 3): not a quiet week
    var figures = [
      { label: "Tokens for each order, by agent type", unit: "weighted tokens, the middle order",
        text: Object.keys(bt).length ? Object.keys(bt).sort().map(function (t) {
          return t + " " + tok(bt[t].median); }).join(" · ") : "no order confirmed yet" },
      { label: "Opus's share of all the week's weighted tokens", unit: "a share of the week's weighted tokens",
        text: gone || (f.opus_share === null || f.opus_share === undefined) ? gone || "no tokens this week"
          : share(f.opus_share) + " of " + tok(f.week_tokens) +
            (models.length ? " (" + models.map(function (m) { return cap(m) + " " + share(f.by_model[m]); }).join(", ") + ")" : "") },
      { label: "Each Opus seat's share of all the week's weighted tokens", unit: "a share of the week's weighted tokens",
        text: gone || !anySeat ? gone || "no tokens this week" : seats.map(function (x) {
          if (!x.weighted) return x.label + " none this week";
          var other = (x.models || []).filter(function (m) { return m !== "opus"; }).map(cap);
          var opus = other.length && (x.models || []).indexOf("opus") >= 0;
          // #49 second (figures 1): a seat partly on Opus names its Opus part, and whose the rest is
          return x.label + " " + share(x.share) + " (" + tok(x.weighted) +
            (!other.length ? "" : !opus ? ", on " + other.join(" and ")
              : typeof x.opus !== "number" ? ", on " + ["Opus"].concat(other.slice(0, -1)).join(", ") + " and " + other[other.length - 1]
              : ": " + tok(x.opus) + " on Opus, " + (x.rest_subagents ? "its subagents" : "the rest") + " on " + other.join(" and ")) + ")";
        }).concat(restOfWeek(f, seats)).join(" · ") },
      { label: "Tests orders and code orders this week, in weighted tokens", unit: "weighted tokens; points of the weekly limit",
        text: gone ? gone : Object.keys(kinds).length ? Object.keys(kinds).sort().map(function (k) {
          var x = kinds[k];
          return k + " " + plural(x.orders, "order") + ", " + tok(x.weighted) + ", the middle " + tok(x.median) +
            (x.points !== null && x.points !== undefined ? ", " + points(x.points, 0, x.partial) : "");     // #49 second (figures 4)
        }).join(" · ") : "no tests or code order this week" },
      { label: "Denied orders this week, first pass and second, in weighted tokens", unit: "weighted tokens",
        text: gone && !passes.length ? gone : passes.length ? passes.map(function (x) {
          return x.order + " (" + (x.agent || "?") + ") " + tok(x.first) + ", then " + tok(x.second);
        }).join(" · ") : "no order denied this week" },
      { label: "Verdicts denied this week", unit: "verdicts",
        text: f.denied.of ? f.denied.denied + " of " + f.denied.of + " (" + share(f.denied.share) + ")" : "no verdict this week" },
      // v2.0.0 (part 4, K7): what short orders and many subagents change
      { label: "Days for each requirement done, from the first pick to the last confirm", unit: "days, the middle requirement",
        text: usual(f.requirement_days, "requirement", function (d) { return d < 1 ? plural(Math.max(1, Math.round(d * 24)), "hour") : plural(Math.round(d * 10) / 10, "day"); }) },
      { label: "Subagents for each order", unit: "subagents, the middle order", text: usual(f.subagents_each, "order", String) },
      { label: "Rooms near their context's cap this week, taking no new order", unit: "hours",
        text: nearCap(f.near_cap) },
      { label: "Start sizes", unit: "tokens of context, the middle session",
        text: starts.length ? starts.join(" · ") : "none recorded yet" },
      { label: "Days the ledger holds incomplete", unit: "days",
        text: gaps.length ? gaps.join(", ") + ": rows the ledger fault wrote are left out, so the day's figures are " +
          "incomplete, not quiet" : gone || "none this week" }          // #49 second (figures 5): not quiet either
    ];
    // #49 second (figures 5): the collector says when the subagent days alone could not be read (null when they were);
    // a document without that word takes the week's
    var daysGone = !("subagent_days_unavailable" in s) ? gone
      : s.subagent_days_unavailable ? "could not be read: " + s.subagent_days_unavailable : null;
    return { since: since, confirmed: confirmed, agents: agents, figures: figures, lists: listWeeks(s.lists), subagents: subagentDays(w, gaps, daysGone) };
  }

  // v2.0.0 (part 4, K7): this week's middle and most beside the middle of four weeks
  function usual(x, what, say) {
    if (!x || !x.of) return "no " + what + " done yet";
    var four = "the last four weeks " + say(x.usual);
    if (!x.count) return "no " + what + " done this week; " + four;
    return say(x.median) + ", the most " + say(x.most) + " (" + plural(x.count, what) + "); " + four;
  }
  // much time near the cap is the sign that a room needs a second session
  function nearCap(x) {
    if (!x) return "not recorded";
    var names = Object.keys(x).sort(function (a, b) { return x[b] - x[a]; });
    if (!names.length) return "none this week";
    return names.map(function (n) { var h = x[n] / 3600; return n + " " + (h < 1 ? "under 1" : Math.round(h)) + " of 168 hours"; }).join(" · ");
  }

  // v22.3 (K8): each list's share of the tokens spent on work orders, a bar a week, the newest first
  var LIST_WORDS = [["must", "Goal work"], ["punch", "Punch list"], ["unrecorded", "Not recorded"]];
  function listWeeks(rows) {
    return { heads: LIST_WORDS.map(function (k) { return { key: k[0], text: k[1] }; }),
      empty: (rows || []).length ? null : "No order with its list recorded has ended yet: the share counts from the first phase with two lists.",
      rows: (rows || []).slice().reverse().map(function (r) {
        return { week: r.week, tokens: tok(r.tokens), parts: LIST_WORDS.map(function (k) {
          return { key: k[0], frac: r.shares[k[0]], text: r.shares[k[0]] ? share(r.shares[k[0]]) : "none" };
        }) };
      }) };
  }

  // v19.6 (K2): per subagent type per day, one row a type: the last seven days (the factory's), tokens and runs a day,
  // and over the fourteen the collector sends the tokens, the runs and the share that served an order
  function subagentDays(w, gaps, gone) {
    var s = (w && w.spend) || {}, rows = s.subagent_days || [];
    var end = s.subagent_today || String(w.now || "").slice(0, 10), days = [];
    var t = Date.parse(end + "T00:00:00Z");
    for (var i = 6; i >= 0; i--) days.push(new Date(t - i * 86400000).toISOString().slice(0, 10));
    var by = {}, order = [];
    rows.forEach(function (r) {
      if (!by[r.name]) { by[r.name] = { name: r.name, tokens: 0, runs: 0, served: 0, day: {} }; order.push(r.name); }
      var b = by[r.name];
      b.tokens += r.tokens; b.runs += r.runs; b.served += r.served; b.day[r.day] = r;
    });
    order.sort(function (a, b) { return by[b].tokens - by[a].tokens || (a < b ? -1 : 1); });
    var incomplete = days.map(function (d) { return (gaps || []).indexOf(d) >= 0; });
    return { days: days, incomplete: incomplete, unit: "tokens as counted (not weighted) and runs, each day",
      servedHead: "Its tokens on an order",        // #49 first (figures 4): its own tokens' share, not the orders' tokens
      rows: order.map(function (n) {
      var b = by[n];
      return { name: n, cells: days.map(function (d, i) {
        var x = b.day[d];
        return (x ? tok(x.tokens) + " · " + x.runs : "—") + (incomplete[i] ? " (incomplete)" : "");
      }),
        total: tok(b.tokens) + " in " + plural(b.runs, "run"), served: b.tokens ? share(b.served / b.tokens) : "—" };
    }), empty: rows.length ? null : gone || "No subagent run recorded in the last 14 days." };    // #49 second (figures 5)
  }

  // v19.5 (K6): the top of Health, what needs the owner, from the work document's `health`. The waits share one
  // scale, twice the held limit; a wait past it is drawn at its edge with its age. Amber is the owner's.
  var WAIT_LABEL = { you: "On you", run: "A run request, on you", vault: "On the vault", other: "On another agent",
    order: "On another order", unnamed: "On nothing it can name", stuck: "Stuck" };
  var WAIT_ORDER = ["you", "run", "vault", "other", "order", "unnamed", "stuck"];
  function hrs(s) { return Math.round(s / 3600) + "h"; }
  function num(x) { return String(Math.round(x * 10) / 10); }
  function returnedText(r) {
    if (r.outcome === "stopped") return "stopped before it returned";
    if (r.outcome !== "returned") return r.outcome || "no outcome recorded";
    var g = r.returned || { fixed: 0, behaviour: 0, security: 0, gaps: [] }, parts = [];
    if (g.fixed) parts.push(g.fixed + " fixed");
    if (g.behaviour) parts.push(plural(g.behaviour, "behaviour finding"));
    if (g.security) parts.push(plural(g.security, "security finding"));
    return "returned " + (parts.length ? parts.join(", ") : "nothing") + ((g.gaps || []).length ? " · " + g.gaps.join(", ") : "");
  }
  // The review of #47 (screens 2, 6): one order that waits, named: its task and the link to it on the Board, what holds
  // it, how long, and what to do about it (the owner's command where it is his)
  function orderItem(w, oid) {
    var o = ((w && w.orders) || []).filter(function (x) { return x.id === oid; })[0] || { id: oid };
    var h = o.hold || {}, q = h.question, what, action, tone = "other";
    switch (h.kind) {
      case "you":
        tone = "you"; what = "your answer to " + q + (h.text ? ": " + h.text : "");
        action = "factory board answer " + q + ' "<answer>"'; break;
      case "run":
        tone = "you"; what = "run request " + h.run;
        action = "factory run " + h.run + ", or factory deny " + h.run + ' "<reason>"'; break;
      case "stuck":
        tone = "stuck"; what = "stuck" + (h.why ? ": " + h.why : "");
        action = h.by === "denials" ? "the planner writes its replacement"
          : h.by === "version" ? "the planner has what failed put right and asks again, or gives it up" : "factory board free " + oid; break;
      case "vault": case "other":
        what = q + " to " + (h.to || (h.kind === "vault" ? "the vault" : "another agent")) + (h.text ? ": " + h.text : "");
        action = (h.kind === "vault" ? "the vault (" + (h.to || "its keeper") + ")" : h.to || "another agent") + " answers " + q; break;
      case "order":
        what = "after " + h.order + (h.agent ? " (" + h.agent + ")" : "");
        action = h.order + " is " + (h.status || "not done") + ": it comes after it"; break;
      default:
        what = "held on nothing it can name"; action = "look at its order on the Board";
    }
    if (o.status === "stuck" && !h.kind) { tone = "stuck"; what = "stuck"; action = "factory board free " + oid; }
    return { order: oid, task: o.task || null, href: o.task ? "#/board/" + encodeURIComponent(o.task) : "#/board", tone: tone,
      kind: h.kind || null, what: what, age: dur(h.age), action: action, seconds: h.age || 0 };
  }

  // The review of #47 (screens 6): the Board's top panel, what needs the owner: the orders held on a run request, then
  // on a question put to him, then the stuck ones; the oldest first in each
  var MINE = ["run", "you", "stuck"];
  // the second review of #47 (screens 1): each gap escalated to the owner too, after his questions, before stuck orders
  var OWNER_ORDER = ["run", "you", "gap", "stuck"];
  // the second review of #47, the owner's ruling: kit-made orders count on Health only, and each screen says what it counts
  var BOARD_COUNTS = "Counts the phase's work orders only; the kit's own orders (merge, mail, answer, gap) are counted on Health.";
  var OWNER_COUNTS = "Counts every order held on you or stuck, the kit's own too, and each gap with you.";
  var HEALTH_COUNTS = "Counts every order, the kit's own (merge, mail, answer, gap) too.";
  // asked: GET /api/answers, once read: a gap it leaves out is answered, or in a change order of his that waits, unless it was
  // raised after that read; with no items, a read that failed, which says nothing of any gap
  function ownerView(w, asked) {
    var open = asked && asked.items ? asked.items.map(answerKey) : null;
    // a question he answered since the record's document was built (one sent as a letter is answered in Mail, never listed)
    function answered(h) {
      return h.kind === "you" && !h.letter && open && open.indexOf("question:" + h.question) < 0 && !(asked.now < h.since);
    }
    var items = ((w && w.orders) || []).filter(function (o) { return o.hold && MINE.indexOf(o.hold.kind) >= 0 && !answered(o.hold); })
      .map(function (o) { return orderItem(w, o.id); })
      .concat((((w && w.unplanned) || {}).with_you || []).map(function (r) {
        return { order: r.gap, task: null, href: "#/board/:unplanned", tone: "you", kind: "gap",
          what: "gap: " + readableLinks(r.missing || "what is missing is not recorded"), age: dur(r.age),
          action: !open || (open.indexOf("gap:" + r.gap) < 0 && asked.now < r.since) || (open.indexOf("gap:" + r.gap) >= 0 && !asked.enabled)
            ? byHand({ kind: "gap", id: r.gap }) : open.indexOf("gap:" + r.gap) >= 0 ? "answer it here"
              : "with the vault: your answer or change order waits for it", seconds: r.age || 0 };
      }))
      .sort(function (a, b) { return OWNER_ORDER.indexOf(a.kind) - OWNER_ORDER.indexOf(b.kind) || b.seconds - a.seconds; });
    return { title: "Needs you · " + items.length, items: items, empty: items.length ? null : "Nothing on the board waits on you.",
      counts: OWNER_COUNTS };
  }

  // v2.0.0 (part 5, K3): what waits for the owner's answer (GET /api/answers), one card each
  var ANSWER_KIND = { question: "Question", gap: "Gap raised to you", vault: "Open question in the vault",
    delivery: "Document for the vault" };
  // with answering here off: how each kind is answered instead
  function byHand(it) {
    if (it.kind === "delivery") return "factory desk accept " + it.id + " " + it.mark + " (or decline)";
    return it.kind === "vault" ? "No command answers a note of the vault's: set monitor.handled on, or send the vault a ruling"
      : "factory board " + (it.kind === "gap" ? "gap answer " : "answer ") + it.id + " \"<your answer>\"";
  }
  function answerKey(it) { return it.kind + ":" + it.id; }
  function answersView(doc) {
    var items = ((doc && doc.items) || []).map(function (it) {
      return { since: it.since || 0, key: answerKey(it), kind: it.kind, id: it.id, head: (ANSWER_KIND[it.kind] || it.kind) + (it.by ? ", from " + it.by : ""),
        text: it.text || "", why: it.why || "", picks: it.kind === "delivery", holds: it.kind === "delivery" ? "The vault does not have it" : (it.holds || []).length ? "Holds up " + it.holds.join(", ") : "Holds nothing up",
        hand: doc.enabled ? null : byHand(it), age: it.since && doc.now ? dur(Math.max(0, doc.now - it.since)) : "",
        choices: (it.choices || []).map(function (c) { return { text: c, mark: c === it.default ? "the asker's own" : "" }; }) };
    });
    return { title: "To answer \u00b7 " + items.length, items: items, enabled: !!(doc && doc.enabled), max: (doc && doc.max_chars) || 8000,
      off: doc && !doc.enabled ? "Answering here is off (monitor.handled): each one says how to answer it." : null };
  }
  function answerRequest(it, text) {
    return { url: "/api/answers", method: "POST", body: JSON.stringify({ kind: it.kind, id: it.id, answer: text, since: it.since || null }) };
  }
  // what the page says after a send: settled (the card goes), or why not, with his words kept
  function answerResult(status, j) {
    if (status === 200) {
      return { settled: true, bad: false, text: "Answered: " + ((j && j.answered) || "") + (j && j.file ? " \u00b7 sent to the vault" : "") };
    }
    if (status === 401) return { settled: false, bad: true, out: true, text: "You are signed out. Sign in again: your words are kept here." };
    if (!j || !j.error) return { settled: false, bad: true, lost: true, text: "No answer came back: whether it was written is not known yet" };
    return { settled: false, bad: true, text: "Not written: " + j.error };
  }
  // what a send's note says after a read of the list. since: when the item was raised as it is listed now, undefined when it is
  // listed no more. -> the note, or null when it is over. His words are in it once his draft is gone from the card.
  function answerNote(n, since) {
    var out = Object.assign({}, n, { fresh: false }), same = since === n.since;
    if (n.settled || n.told) return since === undefined || same ? out : null;
    if (same) {
      if (n.lost) out.text = "Not written: no answer came back. Your words are kept: send them again.";
      return out;
    }
    out.text = (n.lost ? "No longer waiting as you read it: your answer was written, or it was settled elsewhere. The board says what stands."
      : n.out ? "Not written: you were signed out." : n.text.replace(/\.?$/, ".")) + " You wrote: " + n.words;
    return Object.assign(out, { told: true, since: since, bad: since !== undefined || !n.lost });
  }

  function healthView(w) {
    var h = w.health || {}, sm = h.summary || { stuck: 0, you: 0, others: 0 }, limit = h.limit || 86400, L = hrs(limit);
    var named = (w.summary || {}), past = named.past_limit || {};
    var top = { parts: [
      { text: sm.stuck ? sm.stuck + " stuck" : "none stuck", tone: sm.stuck ? "stuck" : "muted" },
      { text: (sm.you || "none") + " held on you past " + L, tone: sm.you ? "you" : "muted" },
      { text: (sm.others || "none") + " held on others past " + L, tone: sm.others ? "other" : "muted" }],
      items: (named.stuck || []).concat(past.you || [], past.others || []).map(function (oid) { return orderItem(w, oid); }),
      more: "#/board", counts: HEALTH_COUNTS };
    // v21.2 (K3): a report waiting past board.verdict_wait_minutes is a red item, and the top line says how many
    var late = named.late_verdicts || [];
    if (late.length) {
      top.parts.push({ text: plural(late.length, "report") + " waiting past the verdict wait of " +
        dur(named.verdict_wait || 1800), tone: "stuck" });
      top.items = top.items.concat(late.map(function (oid) { return orderItem(w, oid); }));
    }
    var scale = 2 * limit, rows = {};
    (h.waiting || []).forEach(function (x) {
      var age = x.age || 0, edge = age > scale;
      (rows[x.row] = rows[x.row] || []).push({ order: x.order, x: edge ? 1 : age / scale, edge: edge,
        label: x.order + " · " + dur(age) + (edge ? ", past the scale" : "") });
    });
    var waiting = { axis: "waiting, 0 to " + hrs(scale),
      rows: WAIT_ORDER.filter(function (k) { return rows[k]; }).map(function (k) {
        return { row: k, label: WAIT_LABEL[k], tone: k === "you" || k === "run" ? "you" : k === "stuck" ? "stuck" : "other", marks: rows[k] };
      }),
      usual: h.usual === null || h.usual === undefined ? null : { x: Math.min(1, h.usual / scale), text: "usual " + dur(h.usual) },
      limit: { x: limit / scale, text: "limit " + L },
      empty: (h.waiting || []).length ? null : "No order is waiting." };
    var cd = h.confirmed_days || [], max = 0;
    cd.forEach(function (d) { if (d.n > max) max = d.n; });
    var med = h.confirmed_median || 0;
    var confirmed = { axis: "orders confirmed", max: max,
      days: cd.map(function (d, i) {
        return { day: d.day, n: d.n, frac: max ? d.n / max : 0, today: i === cd.length - 1, up: upOn(w.upgrades, d.day) }; }),
      median: { n: med, frac: max ? med / max : 0, text: "middle day " + num(med) } };
    var hk = h.housekeeping || { read: false, rows: [] };
    var housekeeping = { every: hk.every_days ? "every " + plural(hk.every_days, "day") : "",
      rows: (hk.rows || []).map(function (r) {
        return { repository: r.repository, last: r.age === null || r.age === undefined ? "never" : dur(r.age) + " ago",
          tone: r.late ? "stuck" : "muted", text: (r.room ? r.room + " · " : "") + returnedText(r) };
      }),
      empty: !hk.read ? "No housekeeping record yet: the housekeeper writes it at its first run."
        : (hk.rows || []).length ? null : "No housekeeping run yet." };
    // v19.6 (K1): the weekly limit against its pace line, in points; none before the watcher has a reading
    // v19.6 (K2): the subagent definitions never measured, and those whose last start is over the warning
    var sb = h.subagents, subagents = sb ? {
      unmeasured: sb.unmeasured && sb.unmeasured.length ? plural(sb.unmeasured.length, "subagent definition") +
        " never measured: " + sb.unmeasured.join(", ") + ". factory probe measures them." : null,
      over: (sb.over || []).map(function (o) {
        return o.definition + " started at " + tok(o.start) + ", over the warning of " + tok(sb.warn) + (o.probe ? " (by a probe)" : ""); })
    } : null;
    var pace = h.pace && h.pace.words ? { text: "Pace: " + h.pace.words + (h.pace.read ? " \u00b7 " + h.pace.read : ""), tone: h.pace.holding ? "other" : "muted" } : null;
    // v19.6 (K3): an agent whose session reported another model than the one before it on the same configured model;
    // it stands a day from that session (#49 first, figures 2)
    var models = (h.models || []).map(function (m) {
      var who = m.agent && m.agent !== m.type ? "The model of " + m.agent + " (" + m.type + ")" : "The " + m.type + "'s model";
      return who + " moved: a session reported " + m.to + ", the one before it " + m.from + "."; });
    return { top: top, waiting: waiting, confirmed: confirmed, housekeeping: housekeeping, pace: pace,
      subagents: subagents, models: models };
  }

  // v19.5 (K6): Health's mail panel, from the Health document (GET /api/health): the week before today by kind,
  // letters and words each of fourteen days (a day with no record is zero), letters in the wrong form this week, and
  // what waits unfiled: letters the watcher found unanswered over a day, and the owner's inbox.
  var ASK = ["hands", "decision", "awareness", "none"];
  // The review of #47 (screens 10): the kit's upgrade on a day (the work document's `upgrades`), as History labels it
  function upOn(ups, day) {
    var u = (ups || []).filter(function (x) { return x.day === day; });
    return u.length ? u.map(function (x) { return "kit " + x.version; }).join(" · ") : null;
  }
  // ... and on Efficiency's time axes: the ledger's timeline with each upgrade as a "kitup" mark at its day's start (UTC),
  // but one the timeline already has as a release of that name on that day. A copy: the timeline is not written into.
  function kitTimeline(tl, w) {
    if (!w || !(w.upgrades || []).length) return tl;
    var base = tl || { goals: [], releases: [], marks: [] };
    var have = (base.releases || []).map(function (r) { return r.d + " " + r.short; });
    var marks = (base.marks || []).concat(w.upgrades.filter(function (u) { return u.day && have.indexOf(u.day + " " + u.version) < 0; })
      .map(function (u) { return { kind: "kitup", t: u.day + "T00:00:00Z", label: "kit " + u.version }; }));
    marks.sort(function (a, b) { return a.t < b.t ? -1 : a.t > b.t ? 1 : 0; });
    var out = {};
    Object.keys(base).forEach(function (k) { out[k] = base[k]; });
    out.marks = marks;
    return out;
  }
  function dayAdd(day, n) { return new Date(Date.parse(day + "T00:00:00Z") + n * 86400000).toISOString().slice(0, 10); }
  function mailView(doc, ups) {
    var days = (doc.days || []).slice().sort(function (a, b) { return a.d < b.d ? -1 : a.d > b.d ? 1 : 0; });
    if (!days.length) return { empty: "No letter recorded yet." };
    var by = {}, today = null;
    days.forEach(function (r) { by[r.d] = r; if (r.today) today = r; });
    var end = today ? today.d : days[days.length - 1].d;
    var week = [];
    for (var i = 7; i >= 1; i--) week.push(dayAdd(end, -i));
    var kinds = [0, 0, 0, 0], bad = 0, badSeen = false;
    week.forEach(function (d) {
      var r = by[d];
      if (!r) return;
      (r.ask || []).forEach(function (v, j) { kinds[j] += v || 0; });
      if (typeof r.badFormat === "number") { badSeen = true; bad += r.badFormat; }
    });
    var list = [], ml = 0, mw = 0;
    for (var k = 13; k >= 0; k--) {
      var d = dayAdd(end, -k), r = by[d] || {};
      list.push({ day: d, letters: r.files || 0, words: r.words || 0, today: !!(today && d === today.d), up: upOn(ups, d) });
    }
    // the review of #47 (screens 11): one day does not set the scale (scale-logic's rule, as Efficiency's chart): a day
    // over the top is drawn at it, with its figure
    var up = function (m) { return Math.ceil(m); };
    var sl = SCALE.ceiling(list.map(function (x) { return x.letters; }), up), sw = SCALE.ceiling(list.map(function (x) { return x.words; }), up);
    ml = sl.top; mw = sw.top;
    list.forEach(function (x) {
      var a = SCALE.mark(x.letters, ml, String), b = SCALE.mark(x.words, mw, tok);
      x.lettersFrac = a.y; x.lettersOver = a.label; x.wordsFrac = b.y; x.wordsOver = b.label;
    });
    var at = Date.parse(doc.now || ""), over = (doc.stuck || []).filter(function (s) {
      var t = Date.parse(s.since || "");       // V20 (H5): a day waited, halted time left out
      return !isNaN(at) && !isNaN(t) && (HALT ? HALT.waited(doc.halt, t, at) : at - t) > 86400000;
    }).length;
    var last = by[end] || {}, inbox = last.open === null || last.open === undefined ? "your inbox was not read"
      : last.open ? plural(last.open, "letter") + " in your inbox, the oldest " + plural(last.oldest || 0, "day") : "your inbox is empty";
    return { week: { text: "this week (" + week[0] + " to " + week[6] + ")",
        kinds: ASK.map(function (a, j) { return { kind: a, n: kinds[j] }; }) },
      days: list, maxLetters: ml, maxWords: mw, lettersClipped: sl.clipped, wordsClipped: sw.clipped,
      wrongForm: badSeen ? "Letters in the wrong form this week: " + bad : "Letters in the wrong form: not recorded on these days.",
      unfiled: "Unfiled over a day: " + (over || "none") + " · " + inbox };
  }

  // v19.5 (K7): Lanes. The order an agent has picked (its job whose status is picked) and that status; none: null.
  function laneOrder(w, name) {
    // v21 (K5): where subagents are counted, every order the agent has in work, each with its repository
    var several = w && w.places && w.places.max ? (w.places.agents || {})[name] : null;
    if (several && several.length) {
      return { order: several[0].order, status: several[0].status, orders: several,
        chips: several.map(orderChip), text: several.map(orderChip).join(", ") };
    }
    var a = ((w && w.agents) || []).filter(function (x) { return x.name === name; })[0];
    var j = a ? (a.jobs || []).filter(function (x) { return x.status === "picked"; })[0] : null;
    return j ? { order: j.order, status: j.status, text: j.order + " · " + j.status, chips: [j.order + " · " + j.status] } : null;
  }
  // v2.0.0 (part 4, K7): one order of a room's: its status, its space and the subagents that run on it, "builder ×2, scout"
  function orderChip(x) {
    var n = {}, subs = x.subagents || [];
    subs.forEach(function (t) { n[t] = (n[t] || 0) + 1; });
    var who = Object.keys(n).map(function (t) { return t + (n[t] > 1 ? " ×" + n[t] : ""); }).join(", ");
    return x.order + " · " + x.status + (x.repo ? " · " + x.repo : "") + (who ? " · " + who : "");
  }
  // v21 (K5): the places for Lanes' head, in one line; null when the factory counts none
  function placesLine(w) {
    var p = w && w.places;
    if (!p || !p.max) return null;
    var land = p.landing || {};
    var why = land.landing != null ? "the week lands at " + land.landing + " of " + land.ceiling
      : (land.why || "no landing yet");
    // v2.0.0 (part 4): those on a borrowed place and those in line; v21.2 (K3): the reports queued past the inspector's limit
    var lent = (p.borrowed ? " · " + p.borrowed + " borrowed" : "") + (p.in_line ? " · " + p.in_line + " in line" : "");
    var queued = p.queued ? " · " + p.queued + (p.queued === 1 ? " report" : " reports") + " queued" + (p.queued_why ? " (" + p.queued_why + ")" : "") : "";
    // v21.5 (K3, K4): the places a room could fill now and for how long; what the next place waits for
    var fillable = p.fillable ? " · " + p.fillable + (p.fillable === 1 ? " place" : " places") + " a room could fill, " +
      p.fillable_minutes + (p.fillable_minutes === 1 ? " minute" : " minutes") : "";
    return "Places " + p.places + ", " + p.max + " at most · " + (p.used == null ? "what runs cannot be counted" : p.used + " in use") + lent + queued + " · " + why +
      (p.next ? " · " + p.next : "") + fillable;
  }
  // v21.2 (K3): why an idle room is idle, in words, for its lane; null when it is not idle or nothing says
  function idleReason(w, name) {
    var p = w && w.places;
    var why = p && p.idle ? p.idle[name] : null;
    return why ? why.charAt(0).toUpperCase() + why.slice(1) : null;
  }
  // A subagent's lane: its parent and its own model, from the parent's picked order's parts (the newest part by that
  // name); without one, the model the lane reports. null for an agent that is not a subagent.
  function subagentLabel(a, w) {
    if (!a || a.kind !== "subagent") return null;
    var model = null, picked = laneOrder(w, a.parent);
    if (picked) {
      // v2.0.0 (part 4, K7): of the order its description names, as its room may have several in work
      var said = String((a.task && a.task.title) || "").match(/\bwo\d+\b/);
      var mine = said && (picked.orders || []).filter(function (x) { return new RegExp("\\b" + said[0] + "\\b").test(x.order); })[0];
      var o = ((w && w.orders) || []).filter(function (x) { return x.id === (mine || picked).order; })[0];
      orderParts(o).forEach(function (p) { if (!p.own && p.name === a.name && p.model) model = p.model; });
    }
    return "subagent of " + a.parent + " · " + (model || a.model || "model not reported");
  }

  // v19.5 (K7): History. The kit's upgrades in the range (each at its day's start, UTC) and the orders confirmed in it.
  function historyMarks(w, fromMs, toMs) {
    if (!w || !w.upgrades) return null;
    var span = toMs - fromMs;
    var ups = (w.upgrades || []).map(function (u) { return { u: u, t: Date.parse(u.day + "T00:00:00Z") }; })
      .filter(function (x) { return x.t >= fromMs && x.t <= toMs; })
      .map(function (x) { return { text: "kit " + x.u.version, day: x.u.day, x: span > 0 ? (x.t - fromMs) / span : 0 }; });
    var n = (w.confirmed || []).filter(function (c) { var t = c.at * 1000; return t >= fromMs && t < toMs; }).length;
    return { upgrades: ups, confirmed: n ? plural(n, "order") + " confirmed in this range" : "No order confirmed in this range." };
  }

  // A view key from a hash part or a remembered choice; By goal by default
  function viewKey(k) { return VIEWS.some(function (v) { return v.key === k; }) ? k : "goal"; }

  var api = { VIEWS: VIEWS, STATUS: STATUS, LEVELS: LEVELS, dur: dur, plural: plural, holdBox: holdBox, openPhase: openPhase,
    phaseLine: phaseLine, segments: segments, goalTone: goalTone, orderChips: orderChips, noOrdersText: noOrdersText, goalView: goalView,
    agentView: agentView, gapRow: gapRow, readable: readable, unplannedView: unplannedView, viewKey: viewKey, planSteps: planSteps,
    phaseSpine: phaseSpine, phaseCounts: phaseCounts, BAR_KEY: BAR_KEY, barKeys: barKeys, segmentsText: segmentsText, designView: designView, spendView: spendView, orderParts: orderParts, tok: tok,
    answersView: answersView, answerRequest: answerRequest, answerResult: answerResult, answerNote: answerNote, healthView: healthView, orderItem: orderItem, ownerView: ownerView, kitTimeline: kitTimeline, mailView: mailView, laneOrder: laneOrder, placesLine: placesLine, idleReason: idleReason, subagentLabel: subagentLabel,
    historyMarks: historyMarks };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else window.WorkLogic = api;
})();
