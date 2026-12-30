// Mail health: pure functions over the /api/health document.
// No DOM. Browser: window.HealthLogic; node: module.exports. Metric definitions are the Dashboard Handoff's.
(function () {
  "use strict";
  // The routing groups; the last is the owner's mailbox (configure), "owner" until a factory block arrives.
  var GROUPS = ["vault", "planner", "inspector", "trades", "daemons", "design", "owner"];
  var SHORT = { vault: "vault", planner: "plan", inspector: "insp", trades: "trades", daemons: "daemons", design: "design", owner: "owner" };
  var OWNER = { mailbox: "owner", name: "Owner" };
  var FLEET = [0, 1, 2, 3, 4];               // §6: between fleet agents = vault, planner, inspector, trades, daemons & memory
  var BEFORE_WD = 4;                          // §4.8 / §4.1: up to 4 working days on each side
  var DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  var MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  var DAY_MS = 86400000;
  var SCALE = typeof module !== "undefined" && module.exports ? require("./scale-logic.js") : window.ScaleLogic;   // v17.11

  function pad(n) { return (n < 10 ? "0" : "") + n; }
  // Dates are "YYYY-MM-DD"; arithmetic at UTC midnight, so no timezone enters.
  function dms(d) { return Date.UTC(+d.slice(0, 4), +d.slice(5, 7) - 1, +d.slice(8, 10)); }
  function dstr(t) { var x = new Date(t); return x.getUTCFullYear() + "-" + pad(x.getUTCMonth() + 1) + "-" + pad(x.getUTCDate()); }
  function addDays(d, n) { return dstr(dms(d) + n * DAY_MS); }
  function mmdd(d) { return d.slice(5); }
  function dowOf(d) { return DAYS[new Date(dms(d)).getUTCDay()]; }
  function longDay(d) { var x = new Date(dms(d)); return DAYS[x.getUTCDay()] + " " + pad(x.getUTCDate()) + " " + MONTHS[x.getUTCMonth()]; }
  function daysBetween(a, b) { return Math.round((dms(b) - dms(a)) / DAY_MS); }

  function sum(list, f) { var s = 0; for (var i = 0; i < list.length; i++) s += f(list[i]); return s; }
  function ratio(a, b) { return b > 0 ? a / b : null; }

  // ---------------------------------------------------------------- the document
  // doc: {days: [day records, oldest first], wos: [{n, a, b, l}], upgrades: [...], recomputed_at?}. Upgrades are numbered by
  // date from the oldest (v1 ...), fixed to the upgrade whatever the window (§4.2); one whose short name is a kit release
  // (vN or vN.M, v14.2 K1) is labelled by it, and one day's releases go in release order.
  function prepare(doc) {
    var days = (doc.days || []).slice().sort(function (a, b) { return a.d < b.d ? -1 : a.d > b.d ? 1 : 0; });
    var ups = (doc.upgrades || []).slice().sort(function (a, b) {
      return a.d < b.d ? -1 : a.d > b.d ? 1 : releaseOrder(a.short, b.short);
    })
      .map(function (u, i) {
        var proposed = /^proposed/i.test(u.status || "");
        var kind = u.kind === "baseline" ? "baseline" : u.kind === "mail" ? "mail" : "other";
        return { v: RELEASE.test(u.short || "") ? u.short.slice(1) : i + 1, d: u.d, short: u.short || "", name: u.name || u.short || "", kind: kind, proposed: proposed,
          note: u.note || (kind === "other" ? "not mail" : ""), moves: (u.moves || []).filter(function (m) { return METRICS[m]; }),
          cuts: kind !== "other",                         // §4.8: only mail and baseline markers cut windows (proposed ones too)
          hover: (u.short || "") + " " + (u.name || u.short || "") + ((u.carried || []).length ? ", carrying " +
            u.carried.map(function (c) { return c.release + " " + c.title; }).join("; ") : "") };
      });
    var today = null;
    days.forEach(function (r) { if (r.today) today = r; });
    var complete = days.filter(function (r) { return !r.today; });
    return { days: days, complete: complete, today: today, wos: doc.wos || [], ups: ups, byDay: index(days),
      stemLetters: doc.stemLetters || [], formatLetters: doc.formatLetters || [],
      recomputedAt: doc.recomputed_at || null, groups: doc.groups || GROUPS, kit: kitStanding(doc.kit), store: storeLine(doc.store),
      failing: failingLines(doc.failing), vault: vaultLines(doc), noTokens: noTokenLines(doc.calls_without_tokens),
      issues: issuesLine(doc.issues), stuck: stuckLines(doc.stuck, doc.now), rulesEdits: rulesEditLines(doc.rules_edits),
      signals: signals(doc), layout: layoutSignals(doc),        // v17.11 (K1): the summary on top, the lists last
      // v15.3 (K2): a decision note whose factory: line names a release the record never installed
      notInstalled: (doc.notInstalled || []).map(function (n) { return "a note for a release not installed: " + n.short + " (" + n.d + ")"; }) };
  }
  // v17.4 (K4): the millwright's last rules edits in the crews' repositories, newest first (the collector's order)
  function rulesEditLines(list) {
    return (list || []).map(function (e) { return e.repo + " " + e.sha + " " + e.date + " " + e.subject; });
  }
  // v16.2: the vault's counts, so a default stays visible and never reads as who decided: the decision notes by the
  // marked default (by: vault, by_default: true) and with no by: (K1); the crews' citations that break on a move (K4)
  function vaultLines(doc) {
    var out = [], d = doc.decisions, c = doc.citations;
    if (d && typeof d.notes === "number") {
      var parts = [d.notes + " decision note" + (d.notes === 1 ? "" : "s")];
      if (d.defaulted) parts.push(d.defaulted + " by the marked default (by: vault)");
      if (d.no_by) parts.push(d.no_by + " with no by:");
      if (!d.defaulted && !d.no_by) parts.push("each says who decided");
      out.push(parts.join(" · "));
    }
    if (typeof c === "number") {
      out.push(c ? c + " citation" + (c === 1 ? "" : "s") + " in the crews' repositories break" + (c === 1 ? "s" : "") +
        " when a page moves (factory check citations)" : "no citation in the crews' repositories breaks when a page moves");
    }
    return out;
  }
  // v16.7 (K2): requests the plugin saw with no usage, per agent per day: "2026-11-08 · vault: calls without tokens: 1413"
  function noTokenLines(list) {
    return (list || []).map(function (r) { return r.day + " \u00b7 " + r.agent + ": calls without tokens: " + r.n; });
  }
  // v16.8 (K4): the `issues` mailbox, so a kit defect nobody serves is seen: its count and its oldest letter's age, amber
  // from 2 days and red from 5 (as a stuck letter shows); null when nothing waits
  // v17.3 (K3): "· the millwright is not running" when its session is down (at least amber then: nobody reads them)
  // v17.4 (K3): "2 new · 5 waiting on the kit · oldest 14 d": the top's ages amber from 2 days and red from 5; what waits
  // on the kit (issues/waiting/) has its own, amber from 7 days and red from 14
  function issuesLine(box) {
    var n = (box && box.count) || 0, w = (box && box.waiting) || 0;
    if (!n && !w) return null;
    var d = n ? box.oldest_days || 0 : 0, wd = w ? box.waiting_oldest_days || 0 : 0, down = box.millwright === "down";
    var parts = [];
    if (n) parts.push(n + " new");
    if (w) parts.push(w + " waiting on the kit");
    parts.push("oldest " + Math.max(d, wd) + " d");
    var red = (n && d >= 5) || (w && wd >= 14), amber = (n && d >= 2) || (w && wd >= 7) || down;
    return { text: "issues: " + parts.join(" \u00b7 ") + (down ? " \u00b7 the millwright is not running" : ""),
      tone: red ? "red" : amber ? "amber" : "" };
  }
  // v17.1 (K4): each mailbox's letters waiting at its top, and how many are about a closed task, which the sweep files:
  // "store: 124 waiting · 118 finished"; amber when any is finished
  function mailboxLines(list) {
    return (list || []).filter(function (m) { return m && m.count; }).map(function (m) {
      return { text: m.mailbox + ": " + m.count + " waiting" +
        (m.finished ? " \u00b7 " + m.finished + " finished (factory mail sweep files them)" : ""), tone: m.finished ? "amber" : "" };
    });
  }
  // v16.8 (K1): the letters `factory watch` marked stuck after its pokes, still waiting: one red line each
  function stuckLines(list, now) {
    var at = Date.parse(now || "");
    return (list || []).map(function (s) {
      var h = isNaN(at) || !s.since ? null : Math.floor((at - Date.parse(s.since)) / 3600000);
      return "stuck: " + s.agent + " has not answered " + s.letter + " after " + s.pokes + " pokes" +
        (h === null || isNaN(h) ? "" : " \u00b7 waiting " + (h >= 48 ? Math.floor(h / 24) + " d" : h + " h"));
    });
  }
  // v17.8 (K1): the meter says when it cannot count. A session whose usage stopped arriving while its tool calls went on
  // (red: the spend shown is short), with when its usage last arrived; an agent's lines the plugin could not send (amber)
  function meterLines(doc) {
    var day = String((doc && doc.now) || "").slice(0, 10), out = [];
    ((doc && doc.not_counted) || []).forEach(function (r) {
      var who = r.sub ? r.agent + "'s " + r.sub : r.agent, at = r.last_usage;
      var when = !at ? "no usage recorded" : "last usage " + (at.slice(0, 10) === day ? at.slice(11, 16) : at.replace("T", " "));
      out.push({ tone: "red", text: who + ": not counted: " + r.calls + " tool calls in the last hour, no tokens \u00b7 " + when });
    });
    ((doc && doc.meter_dropped) || []).forEach(function (r) {
      out.push({ tone: "amber", text: r.agent + ": " + r.n + (r.n === 1 ? " line" : " lines") + " the meter could not send this session" });
    });
    // v19.2 (A6): readings the ledger refused: a counter that went back within one session, a minute past the bound
    ((doc && doc.ledger_anomalies) || []).forEach(function (r) {
      var why = r.kind === "bound" ? (r.tokens >= 1e9 ? (r.tokens / 1e9).toFixed(1) + " G" : Math.round(r.tokens / 1e6) + " M") +
        " tokens in a minute, past the bound" : "a counter went back within one session";
      out.push({ tone: "amber", text: r.day + " \u00b7 " + r.agent + ": " + r.n + (r.n === 1 ? " reading" : " readings") +
        " not added to the ledger: " + why });
    });
    return out;
  }
  // v17.9 (K1): compactions per agent per day, split three ways, the fresh starts beside them; a mid-job one named, amber
  function kTok(n) { return Math.round(n / 1000) + "k"; }
  function plural(n, one, many) { return n + " " + (n === 1 ? one : many); }
  // V20 (H5): no alarm fires because of a halt. The collector marks `held` what a halt raised (the watcher's alarm and
  // silences, a stuck letter, the floor's red items); the lines below leave them out, and heldLines words each one as
  // it would have been, muted, under "held while halted". Nothing is removed.
  function free(list) { return (list || []).filter(function (x) { return !(x && x.held); }); }
  function heldOnly(list) {
    return (list || []).filter(function (x) { return x && x.held; }).map(function (x) {
      var c = {};
      Object.keys(x).forEach(function (k) { if (k !== "held") c[k] = x[k]; });
      return c;
    });
  }
  function heldLines(doc) {
    var w = (doc && doc.watch) || {}, f = (doc && doc.floor) || {}, lines = [];
    var alarm = w.alarm && w.alarm.held ? heldOnly([w.alarm])[0] : null;
    watchLines({ alarm: alarm, silent: heldOnly(w.silent) }).forEach(function (l) { lines.push(l.text); });
    loopLines({ findings: heldOnly(f.findings) }).forEach(function (l) { lines.push(l.text); });
    floorLines({ stuck: heldOnly(f.stuck), idle_free: heldOnly(f.idle_free),
      board: { for_owner: heldOnly((f.board || {}).for_owner) } }, null).forEach(function (l) { lines.push(l.text); });
    stuckLines(heldOnly(doc && doc.stuck), doc && doc.now).forEach(function (t) { lines.push(t); });
    return lines.map(function (t) { return "held while halted: " + t; });
  }
  // v18.2 (K4): the floor, the kit's work-order pass: an order two floor.stall_hours windows at one stage (red), what the
  // pass could not decide, for as long as the kit keeps it (until its cause is gone: the review of #35, item 10) (amber),
  // and today's counts (doc.now's date). [{tone, text}]
  // v19 (K2): most urgent first: an order stalled, a trade idle with a free order, what the floor left, an order held,
  // then the counts that only inform
  function floorLines(f, now) {
    if (!f) return [];
    var out = [];
    var b = f.board || {};
    if (b.unreadable) {                            // v19.1: nothing moves while the board's record cannot be read
      out.push({ tone: "red", text: "the board's record cannot be read: " + b.unreadable + "; the floor moves nothing" });
    }
    free(b.for_owner).forEach(function (o) {     // v19.1 (K2): held past board.held_limit_hours, or stuck
      out.push({ tone: "red", text: o.why === "stuck" ? "stuck: " + o.order + " (" + o.agent + "): factory board free " + o.order
        : o.why + ": " + o.order + " (" + o.agent + ")" });
    });
    free(f.stuck).forEach(function (o) {
      out.push({ tone: "red", text: "stalled: " + o.order + " (" + o.task + ") at " + o.stage + " since " +
        String(o.since || "").slice(5, 10) + (o.waits_on ? ", waits on " + o.waits_on : "") });
    });
    free(f.idle_free).forEach(function (t) {     // v18.5 (K12): a trade idle with a free order, past stall_hours
      out.push({ tone: "red", text: t.trade + ": idle " + t.hours + " h with a free order, " + t.free });
    });
    (f.findings || []).forEach(function (x) {
      if (x.tone === "red") return;                // V20 (K3): an agent not working is a loop line (loopLines)
      out.push({ tone: "amber", text: /\.md$/.test(x.letter || "") ? "the floor left " + x.letter + ": " + x.what
        : "the floor: " + x.what });
    });
    (f.waiting || []).forEach(function (w) {      // the review of #41: an open task the kit does not hand out yet
      out.push({ tone: "amber", text: "open, not handed out: " + w.task + " waits on " + (w.on || []).join(", ") });
    });
    (f.held || []).forEach(function (o) {         // v18.5 (K9): a held order, with whom it waits on
      out.push({ tone: "amber", text: "held: " + o.order + " (" + o.task + ") at " + o.stage + " since " +
        String(o.since || "").slice(5, 10) + ", on " + (o.who === "owner" ? "the owner" : o.who) });
    });
    Object.keys(f.trades_today || {}).sort().forEach(function (trade) {
      var r = f.trades_today[trade];
      out.push({ tone: "", text: trade + " today: idle with a free order " + r.idle_free_hours + " h \u00b7 holds filed " +
        "in an order's first hour " + r.holds_first_hour + ", later " + r.holds_later });
    });
    var today = String(now || "").slice(0, 10);
    (f.days || []).forEach(function (d) {
      if (d.d === today && (d.acted || d.left || d.stalled)) {
        out.push({ tone: "", text: "the floor today: " + plural(d.acted, "letter", "letters") + " acted on \u00b7 " + d.left +
          " left for the orchestrator \u00b7 " + plural(d.stalled, "order", "orders") + " stalled" });
      }
    });
    return out;
  }
  // V20 (K3): the floor's red findings (an agent not working, a board nothing can move), served most urgent first:
  // placed with the watcher's lines, each shown in full
  function loopLines(f) {
    return free(f && f.findings).filter(function (x) { return x.tone === "red"; })
      .map(function (x) { return { tone: "red", text: x.what }; });
  }
  function compactionLines(rows) {
    var out = [];
    (rows || []).forEach(function (r) {
      (r.mid_at || []).forEach(function (m) {
        out.push({ tone: "amber", text: r.day + " \u00b7 " + r.agent + ": compacted mid-job at " + m.at +
          (m.before != null && m.after != null ? " (" + kTok(m.before) + " \u2192 " + kTok(m.after) + ")" : "") });
      });
      var n = (r.idle || 0) + (r.between || 0) + (r.mid || 0), parts = [];
      if (r.idle) parts.push(r.idle + " idle");
      if (r.between) parts.push(r.between + " between jobs");
      if (r.mid) parts.push(r.mid + " mid-job");
      out.push({ tone: "", text: r.day + " \u00b7 " + r.agent + ": " +
        (n ? plural(n, "compaction", "compactions") + " (" + parts.join(", ") + ")" : "no compaction") + " \u00b7 " +
        (r.fresh ? plural(r.fresh, "fresh start", "fresh starts") : "no fresh start") });
    });
    return out;
  }
  // v17.9 (K2): each agent's idle compaction as its settings render it; one that sets nothing runs on Claude Code's default
  function idleLine(rows) {
    if (!rows || !rows.length) return null;
    var set = [], dflt = [], bad = [];
    rows.forEach(function (r) {
      if (r.unreadable) bad.push(r.agent);
      else if (r.enabled === false) set.push(r.agent + " off");
      else if (r.enabled === true || r.min_tokens != null)
        set.push(r.agent + " on" + (r.min_tokens != null ? " at " + Number(r.min_tokens).toLocaleString("en-US") : ""));
      else dflt.push(r.agent);
    });
    var parts = set.slice();
    if (dflt.length) parts.push(dflt.join(", ") + " Claude Code's default");
    if (bad.length) parts.push(bad.join(", ") + " settings unreadable");
    return "idle compaction, as rendered: " + parts.join(" \u00b7 ");
  }
  // v17 (K2), v18 (K2), v19 (K2): the signals the point releases added, in one list, most urgent first, not a release at
  // a time: a part of the collector that keeps failing (what follows may be stale), the watcher (the alarm, the watcher
  // or a session down), the meter (sessions not counted: the spend shown is short), a session stopped at a permission
  // prompt (refusals alone amber), letters stuck after the watcher's pokes, the floor (an order stalled, a trade idle
  // with a free order, what the floor left, an order held, then its counts), the factory's MCP server, provisional
  // decisions, standing approvals, the issues mailbox by age, the mailboxes, calls without tokens, verdict lines; then
  // what only informs: the compactions, the vault's decision notes and citations, the idle-compaction settings.
  // [{kind, tone, text}]; [] when there is nothing to say.
  function signals(doc) {
    var out = [];
    function add(kind, tone, lines) { lines.forEach(function (t) { out.push({ kind: kind, tone: tone, text: t }); }); }
    add("failing", "red", failingLines(doc.failing));
    watchLines(doc.watch).forEach(function (w) { out.push({ kind: "watch", tone: w.tone, text: w.text }); });
    loopLines(doc.floor).forEach(function (l) { out.push({ kind: "loop", tone: l.tone, text: l.text }); });
    meterLines(doc).forEach(function (m) { out.push({ kind: "meter", tone: m.tone, text: m.text }); });
    if (doc.usage_check) out.push({ kind: "check", tone: "red", text: doc.usage_check.text });     // v21.6 (K2)
    if (doc.tracker && doc.tracker.tone !== "green") out.push({ kind: "tracker", tone: doc.tracker.tone, text: doc.tracker.text });     // v2.0.0
    // v18.5 (K4): a session waiting at a permission prompt is stopped (red, urgent); refusals alone are amber
    (doc.permissions || []).forEach(function (p) { out.push({ kind: "permission", tone: p.tone, text: p.text }); });
    add("stuck", "red", stuckLines(free(doc.stuck), doc.now));
    floorLines(doc.floor, doc.now).forEach(function (l) { out.push({ kind: "floor", tone: l.tone, text: l.text }); });
    heldLines(doc).forEach(function (t) { out.push({ kind: "held", tone: "", text: t }); });     // V20 (H5)
    // v19: the owner's chores, his: the kit hands none of them out
    var mine = (doc.owner_chores || []).map(function (c) { return c.task + " (" + c.state + ({ run: ", what to run comes as an agent's run request",
        rest: ", its run request comes once your own steps are recorded met" }[c.run] || "") + ")"; });
    if (mine.length) out.push({ kind: "owner", tone: "amber", text: "your chores: " + mine.join(", ") });
    // v18.7 (K1.5); v19 (K2): after the agents' and the floor's lines, a chat's connector being less urgent than work
    if (doc.mcp) out.push({ kind: "mcp", tone: doc.mcp.tone || "", text: doc.mcp.text });
    if (doc.provisional) out.push({ kind: "provisional", tone: "amber", text: doc.provisional });   // v18.5 (K1)
    add("standing", "amber", doc.standing || []);      // v18.4 (K1, A2): a suspended template, one past its watch
    var issues = issuesLine(doc.issues);
    if (issues) out.push({ kind: "issues", tone: issues.tone, text: issues.text });
    mailboxLines(doc.mailboxes).forEach(function (m) { out.push({ kind: "mailbox", tone: m.tone, text: m.text }); });
    add("noTokens", "amber", noTokenLines(doc.calls_without_tokens));
    // v17.3 (K5): a Verdict line that is none of the four, which the Efficiency records do not guess at
    add("verdict", "amber", (doc.verdictLetters || []).map(function (v) {
      return v.d + " \u00b7 " + v.sender + " to " + v.to + ": a Verdict line that is none of tests accepted, tests rejected, " +
        "done accepted, done not accepted";
    }));
    compactionLines(doc.compactions).forEach(function (c) { out.push({ kind: "compaction", tone: c.tone, text: c.text }); });
    add("vault", "", vaultLines(doc));
    var idle = idleLine(doc.idle_compaction);
    if (idle) out.push({ kind: "idle", tone: "", text: idle });
    return out;
  }
  // ---------------------------------------------------------------- v17.11 (K1, K3): a summary on top, the long list last
  // The owner, 11-21: one agent's 40 stuck letters opened Health on 40 red lines. Now the signals block holds the urgent
  // lines in full (a part that keeps failing, the alarm, "not counted") and one line per other kind; a kind of several
  // lines is summed up on top and listed in full in the page's last section. Nothing is removed, only moved and folded.
  var FOLD_ROWS = 8;            // a list shows this many rows, then "show all N" (one edit undoes)
  var KIND_LABEL = { stuck: "stuck", compaction: "compactions", idle: "idle compaction", watch: "the watcher",
    issues: "issues", mailbox: "mailboxes", noTokens: "calls without tokens", verdict: "verdict lines", vault: "the vault",
    meter: "the meter", failing: "failing", floor: "the floor", standing: "standing approvals",
    permission: "permission stops", provisional: "provisional decisions", mcp: "the MCP server",
    owner: "your chores", loop: "agents not working", held: "held while halted", check: "the usage check" };
  function urgent(s) {
    return s.kind === "failing" || s.kind === "loop" || (s.kind === "watch" && /^alarm/.test(s.text)) ||
      (s.kind === "meter" && / not counted: /.test(s.text)) || (s.kind === "permission" && s.tone === "red");
  }
  function worst(lines) {
    return lines.some(function (l) { return l.tone === "red"; }) ? "red" : lines.some(function (l) { return l.tone === "amber"; }) ? "amber" : "";
  }
  function stuckRows(list, now) {
    var texts = stuckLines(list, now);
    return (list || []).map(function (x, i) { return { agent: x.agent, since: x.since || "", text: texts[i] }; });
  }
  // The stuck letters by agent, each agent's oldest first, the agent with the oldest letter first.
  function stuckGroups(list, now) {
    var by = {};
    stuckRows(list, now).forEach(function (r) { (by[r.agent] = by[r.agent] || []).push(r); });
    return Object.keys(by).map(function (a) {
      var rows = by[a].sort(function (x, y) { return x.since < y.since ? -1 : x.since > y.since ? 1 : 0; });
      return { agent: a, rows: rows };
    }).sort(function (x, y) { return x.rows[0].since < y.rows[0].since ? -1 : x.rows[0].since > y.rows[0].since ? 1 : (x.agent < y.agent ? -1 : 1); });
  }
  function stuckSummary(list, now) {
    var at = Date.parse(now || ""), agents = {}, oldest = null;
    list.forEach(function (x) {
      agents[x.agent] = true;
      var t = Date.parse(x.since || "");
      if (!isNaN(t) && (oldest === null || t < oldest)) oldest = t;
    });
    var n = Object.keys(agents).length;
    return "stuck: " + plural(list.length, "letter", "letters") + ", " + plural(n, "agent", "agents") +
      (oldest === null || isNaN(at) ? "" : ", the oldest " + Math.max(0, Math.floor((at - oldest) / 86400000)) + " d");
  }
  // -> {top: [{kind, tone, text, more?}], last: [{kind, title, rows?, groups?}]}. `more` names the last section's list.
  function layoutSignals(doc) {
    var all = signals(doc), top = [], order = [], by = {};
    all.forEach(function (s) {
      if (urgent(s)) { top.push(s); return; }
      if (!by[s.kind]) { by[s.kind] = []; order.push(s.kind); }
      by[s.kind].push(s);
    });
    var last = [];
    order.forEach(function (k) {
      var lines = by[k];
      if (k === "stuck") {
        var list = free(doc.stuck);
        top.push({ kind: k, tone: "red", text: stuckSummary(list, doc.now), more: k });
        last.push({ kind: k, title: "Stuck letters, by agent, oldest first", groups: stuckGroups(list, doc.now) });
      } else if (lines.length === 1) {
        top.push(lines[0]);
      } else {
        top.push({ kind: k, tone: worst(lines), text: (KIND_LABEL[k] || k) + ": " + lines.length + " lines", more: k });
        last.push({ kind: k, title: (KIND_LABEL[k] || k).replace(/^./, function (c) { return c.toUpperCase(); }),
          rows: lines.map(function (l) { return { text: l.text, tone: l.tone }; }) });
      }
    });
    return { top: top, last: last };
  }
  // K3: any list shows its first FOLD_ROWS rows and "show all N"; open, every row and "show fewer".
  function fold(rows, open) {
    var total = rows.length;
    if (total <= FOLD_ROWS) return { shown: rows, total: total, more: 0, toggle: null };
    return { shown: open ? rows : rows.slice(0, FOLD_ROWS), total: total, more: total - FOLD_ROWS,
      toggle: open ? "show fewer" : "show all " + total };
  }
  // K3, the layout helper: a list's box is as tall open as folded (an open list scrolls inside it), so opening one list
  // never moves another panel. {rows: the box's height in rows, scroll}
  function listBox(n, open) { return { rows: Math.min(n, FOLD_ROWS), scroll: !!open && n > FOLD_ROWS }; }
  // K3: letters that differ only by date are one row with a count, "from builders to orchestrator · 11-20 × 14", newest
  // date shown, opening to the dates (newest first). Rows keep the order of their newest date, newest first.
  function letterKey(l) {
    return (l.stem ? l.stem + " from " : "from ") + l.sender + " to " + l.to + (l.task ? " · " + l.task : "") +
      (l.order ? " · " + l.order : "") + (l.found ? " · " + l.found : "");
  }
  function groupLetters(letters) {
    var by = {}, order = [];
    (letters || []).forEach(function (l) {
      var k = letterKey(l);
      if (!by[k]) { by[k] = { key: k, dates: [], mail_id: null }; order.push(k); }
      by[k].dates.push(l.d);
      if (l.mail_id && !by[k].mail_id) by[k].mail_id = l.mail_id;
    });
    return order.map(function (k) {
      var g = by[k];
      g.dates.sort().reverse();
      var n = g.dates.length;
      return { text: k + " · " + mmdd(g.dates[0]) + (n > 1 ? " × " + n : ""), count: n, dates: g.dates,
        mail_id: n === 1 ? g.mail_id : null };
    }).sort(function (x, y) { return x.dates[0] < y.dates[0] ? 1 : x.dates[0] > y.dates[0] ? -1 : 0; });
  }
  // v17.3, the watch addendum: the watcher's own state. A1: the day's ceiling of reports reached (red); A3: an agent
  // with no activity record while its session runs (amber, once each). [{tone, text}]
  // A2: the alarm, its failed command, the watcher's own silence (red), each silent agent and each session down (red),
  // and an alarm cleared in the past day with how long it lasted
  function watchLines(w) {
    var out = [];
    if (!w) return out;
    function hm(iso) { var s = String(iso || ""); return s.length >= 16 ? s.slice(11, 16) : "—"; }
    if (w.alarm && !w.alarm.held) out.push({ tone: "red", text: "alarm: " + w.alarm.line });
    if (w.alarm_cmd) out.push({ tone: "red", text: "watch: the alarm command failed: " + w.alarm_cmd.error });
    if (w.watcher && w.watcher.late) out.push({ tone: "red", text: "watch: no pass since " + hm(w.watcher.last) +
      "; the watcher may be down" });
    free(w.silent).forEach(function (s) {
      out.push({ tone: "red", text: s.agent + ": not answering since " + hm(s.since) + " (session up)" });
    });
    (w.down || []).forEach(function (a) { out.push({ tone: "red", text: a + ": session down" }); });
    if (w.cleared) {
      var m = Math.round((w.cleared.lasted || 0) / 60);
      out.push({ tone: "", text: "watch: the alarm of " + hm(w.cleared.since) + " cleared after " +
        (m >= 60 ? Math.floor(m / 60) + " h " + (m % 60) + " min" : m + " min") });
    }
    if (w.ceiling) out.push({ tone: "red", text: "watch: today's " + w.ceiling.limit +
      " reports are written (the ceiling); what else got stuck is here only" });
    (w.nolane || []).forEach(function (a) {
      out.push({ tone: "amber", text: a + ": no activity record; its plugin may not be reporting" });
    });
    (w.clock_faults || []).forEach(function (f) {    // the first-day faults brief (K7): never a "since" later than now
      var s = String(f.stamp || "");
      out.push({ tone: "red", text: "watch: " + f.agent + ": a silence stamped " + s.slice(0, 10) + " " + s.slice(11, 16) +
        (s.length > 19 ? " " + s.slice(19) : "") + ", later than now; the machine's clock or the watch log is wrong" });
    });
    (w.fresh_cancelled || []).forEach(function (f) {          // v17.8 (K2): three cancelled fresh restarts in a day
      out.push({ tone: "amber", text: f.agent + ": " + f.count + " fresh restarts cancelled today (no handoff note, or mail arrived)" });
    });
    return out;
  }
  // v15.1: the collector's parts that keep failing: "efficiency: failing since 2026-11-05 14:02, TypeError" (the type only)
  function failingLines(list) {
    return (list || []).map(function (f) {
      var s = String(f.since || "");
      return f.source + ": failing since " + (s.length >= 16 ? s.slice(0, 10) + " " + s.slice(11, 16) : "—") + ", " + f.error;
    });
  }
  // v2.0.0 (K6): a kit release is vN.N.N, always three numbers, ordered by part: v2.0.0 < v2.0.1 < v2.1.0 < v2.10.0. A name
  // that is no release sorts first. As bin/fleetkit.py's RELEASE and number().
  var RELEASE = /^v(0|[1-9][0-9]{0,3})\.(0|[1-9][0-9]{0,3})\.(0|[1-9][0-9]{0,3})$/;
  function releaseNumber(name) {
    var m = RELEASE.exec(name || "");
    return m ? [+m[1], +m[2], +m[3]] : [-1];
  }
  function releaseOrder(a, b) {
    var x = releaseNumber(a), y = releaseNumber(b);
    for (var i = 0; i < Math.max(x.length, y.length); i++) {
      if (i >= x.length) return -1;
      if (i >= y.length) return 1;
      if (x[i] !== y[i]) return x[i] - y[i];
    }
    return 0;
  }
  // v15 (K8): what keeping everything costs: the history's size, its growth in the last week, the ledger's rows
  function storeLine(s) {
    if (!s || typeof s.bytes !== "number") return null;
    var mb = function (b) { return (b / 1048576).toFixed(1) + " MB"; };
    return "history " + mb(s.bytes) + (typeof s.week === "number" ? " · +" + mb(s.week) + " in the last week" : "") +
      " · ledger " + thousandsOf(s.ledger_rows || 0) + " rows";
  }
  function thousandsOf(n) { return String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ","); }
  // v14 (K6): how far the factory is behind the kit checkout's tags, as `factory status` says it
  function kitStanding(k) {
    if (!k) return null;
    return { line: "kit " + (k.release || "none") + " · latest " + (k.latest || "none") + " · " +
      (k.behind ? k.behind + " behind" : "up to date"), missed: k.missed || [],
      installed: k.installed_on ? "installed " + k.release + " on " + k.installed_on : null,   // v15.3: from the record
      // v15 (K6): each model trial running, with its days left
      trials: (k.trials || []).map(function (t) {
        return "trial: " + t.agent + (t.sub ? "." + t.sub : "") + " runs " + t.during + " (its own " + t.before + "), " +
          t.left + (t.left === 1 ? " day" : " days") + " left";
      }) };
  }
  function index(days) { var o = {}; days.forEach(function (r) { o[r.d] = r; }); return o; }
  function inForce(u) { return u.kind !== "other" && !u.proposed; }

  // ---------------------------------------------------------------- the window (§3)
  // key: "7d" | "30d" | "all" | "since" | "custom" (custom: {from, to}). The window always ends at yesterday; today is
  // drawn but never counted.
  var WINDOW_KEYS = ["7d", "30d", "all", "since", "custom"];
  function sinceUpgrade(P) {
    var last = null;
    P.ups.forEach(function (u) { if (inForce(u) && (!P.today || u.d <= P.today.d)) last = u; });
    return last;
  }
  function windowOf(P, key, custom) {
    var c = P.complete;
    if (!c.length) return null;
    var end = c[c.length - 1].d, start = c[0].d, label;
    if (key === "7d") start = addDays(end, -6);
    else if (key === "30d") start = addDays(end, -29);
    else if (key === "since") { var s = sinceUpgrade(P); if (s) start = s.d; }
    else if (key === "custom" && custom && custom.from && custom.to) { start = custom.from; end = custom.to < end ? custom.to : end; }
    if (start < c[0].d) start = c[0].d;
    var days = c.filter(function (r) { return r.d >= start && r.d <= end; });
    var wd = days.filter(function (r) { return r.wd; });
    var n = daysBetween(start, end) + 1;
    return { key: key, from: start, to: end, days: days, wd: wd, n: n,
      text: longDay(start) + " → " + longDay(end) + " · " + n + (n === 1 ? " day" : " days"),
      wdText: wd.length + (wd.length === 1 ? " working day" : " working days") + (wd.length < 3 ? ", too few to lean on" : ""),
      thin: wd.length < 3 };
  }
  function windowLabel(P, key) {
    if (key === "since") { var s = sinceUpgrade(P); return s ? "Since " + mmdd(s.d) : "Since"; }
    return { "7d": "7 d", "30d": "30 d", all: "All", custom: "Custom" }[key];
  }

  // ---------------------------------------------------------------- metrics
  // Each metric over a set of day records. wd: the working days of the set; all: every complete day of the set (§6:
  // ask kinds, shares of the owner's mail, words to the owner, routing and work released use every complete day).
  function mxSum(list) {
    var m = new Array(49).fill(0);
    list.forEach(function (r) { (r.mx || []).forEach(function (v, i) { m[i] += v || 0; }); });
    return m;
  }
  function between(m) { var s = 0; FLEET.forEach(function (i) { FLEET.forEach(function (j) { s += m[i * 7 + j]; }); }); return s; }
  function medianOf(xs) {
    if (!xs.length) return null;
    var s = xs.slice().sort(function (a, b) { return a - b; }), h = s.length >> 1;
    return s.length % 2 ? s[h] : (s[h - 1] + s[h]) / 2;
  }
  // §5: the median over the files themselves when the day records carry their word counts (`wl`); otherwise (the
  // sample) the reference's approximation: the median of daily medians weighted by files.
  function medianLetter(wd) {
    if (wd.length && wd.every(function (r) { return Array.isArray(r.wl); })) {
      var all = [];
      wd.forEach(function (r) { all = all.concat(r.wl); });
      return medianOf(all);
    }
    var pts = wd.filter(function (r) { return r.files > 0; }).map(function (r) { return { v: r.med, w: r.files }; })
      .sort(function (a, b) { return a.v - b.v; });
    var tot = sum(pts, function (p) { return p.w; }), acc = 0;
    for (var i = 0; i < pts.length; i++) { acc += pts[i].w; if (acc >= tot / 2) return pts[i].v; }
    return null;
  }
  function woIn(P, from, to) { return P.wos.filter(function (w) { return w.a >= from && w.a <= to; }); }
  function asksOf(list) {
    var k = [0, 0, 0, 0];
    list.forEach(function (r) { (r.ask || []).forEach(function (v, i) { k[i] += v || 0; }); });
    return k;    // hands, decision, awareness, none
  }

  var METRICS = {
    dist: { label: "Distinct letters per working day", better: "lower", f: function (s) { return ratio(sum(s.wd, function (r) { return r.dist; }), s.wd.length); }, fmt: "int" },
    files: { label: "Letter files per working day", better: "lower", f: function (s) { return ratio(sum(s.wd, function (r) { return r.files; }), s.wd.length); }, fmt: "int" },
    words: { label: "Words of mail per working day", better: "lower", f: function (s) { return ratio(sum(s.wd, function (r) { return r.words; }), s.wd.length); }, fmt: "k" },
    median: { label: "Median letter", better: "lower", f: function (s) { return medianLetter(s.wd); }, fmt: "words" },
    over: { label: "Over the 400-word cap", better: "lower", f: function (s) { return ratio(sum(s.wd, function (r) { return r.over; }), sum(s.wd, function (r) { return r.files; })); }, fmt: "pct" },
    ack: { label: "Acknowledgements", better: "lower", f: function (s) { return ratio(sum(s.wd, function (r) { return r.ack; }), sum(s.wd, function (r) { return r.files; })); }, fmt: "pct1" },
    copy: { label: "Copy share", better: "lower", f: function (s) { var f = sum(s.wd, function (r) { return r.files; }); return f ? 1 - sum(s.wd, function (r) { return r.dist; }) / f : null; }, fmt: "pct" },
    toA: { label: "Letters to {owner} per working day", better: "lower", f: function (s) { return ratio(sum(s.wd, function (r) { return r.toA; }), s.wd.length); }, fmt: "dec1" },
    decShare: { label: "Decision share of the owner's mail", better: "lower", f: function (s) { var k = asksOf(s.cmp ? s.wd : s.all); return ratio(k[1], k[0] + k[1] + k[2] + k[3]); }, fmt: "pct" },
    handsShare: { label: "Hands share of the owner's mail", better: "neither", f: function (s) { var k = asksOf(s.cmp ? s.wd : s.all); return ratio(k[0], k[0] + k[1] + k[2] + k[3]); }, fmt: "pct" },
    wA: { label: "Words to {owner} per day with any", better: "lower", f: function (s) { var d = (s.cmp ? s.wd : s.all).filter(function (r) { return r.toA > 0; }); return ratio(sum(d, function (r) { return r.wA; }), d.length); }, fmt: "k1" },
    woFile: { label: "WO in filename", better: "higher", f: function (s) { return ratio(sum(s.wd, function (r) { return r.wo; }), sum(s.wd, function (r) { return r.files; })); }, fmt: "pct" },
    // v11: letters carry their task's ID (v10); a day recorded before the collector counted it has no task field
    // the owner, 2026-10-30: a work package from anyone but the orchestrator, an inspection from anyone but the
    // orchestrator or the owner; every day counts, a working day or not
    badStem: { label: "Stem from the wrong sender", better: "lower", f: function (s) { var d = s.all.filter(function (r) { return typeof r.badStem === "number"; }); return d.length ? sum(d, function (r) { return r.badStem; }) : null; }, fmt: "int" },
    // v15.2 (K5): a letter whose header is not the protocol's **From:** block (YAML front matter, or nothing)
    badFormat: { label: "Letters in the wrong format", better: "lower", f: function (s) { var d = s.all.filter(function (r) { return typeof r.badFormat === "number"; }); return d.length ? sum(d, function (r) { return r.badFormat; }) : null; }, fmt: "int" },
    taskFile: { label: "Task ID in filename", better: "higher", f: function (s) { var d = s.wd.filter(function (r) { return typeof r.task === "number"; }); return ratio(sum(d, function (r) { return r.task; }), sum(d, function (r) { return r.files; })); }, fmt: "pct" },
    perWO: { label: "Letters per work order", better: "lower", f: function (s) { return medianOf(s.wos.map(function (w) { return w.l; })); }, fmt: "int" },
    sameDay: { label: "Same-day close", better: "higher", f: function (s) { return ratio(s.wos.filter(function (w) { return w.a === w.b; }).length, s.wos.length); }, fmt: "pct" },
    orch: { label: "Orchestrator on the letter", better: "lower", f: function (s) { var m = mxSum(s.cmp ? s.wd : s.all), o = 0; FLEET.forEach(function (i) { FLEET.forEach(function (j) { if (i === 1 || j === 1) o += m[i * 7 + j]; }); }); return ratio(o, between(m)); }, fmt: "pct" },
    plan: { label: "Plan traffic", better: "lower", f: function (s) { var m = mxSum(s.cmp ? s.wd : s.all); return ratio(m[1] + m[7], between(m)); }, fmt: "pct" },
    t2t: { label: "Trade to trade", better: "neither", f: function (s) { var m = mxSum(s.cmp ? s.wd : s.all); return m[3 * 7 + 3] + m[3 * 7 + 4] + m[4 * 7 + 3] + m[4 * 7 + 4]; }, fmt: "int" },
    insp: { label: "Inspector activity", better: "neither", f: function (s) { var m = mxSum(s.cmp ? s.wd : s.all), t = 0; for (var j = 0; j < 7; j++) t += m[2 * 7 + j] + m[j * 7 + 2]; return t - m[16]; }, fmt: "int" }
  };
  // A set of days for the metrics: {wd, all, wos, cmp (true for before/after sides: working days only, §6)}.
  function setOf(P, days, cmp) {
    var from = days.length ? days[0].d : null, to = days.length ? days[days.length - 1].d : null;
    return { all: days, wd: days.filter(function (r) { return r.wd; }), wos: from ? woIn(P, from, to) : [], cmp: !!cmp };
  }
  function value(id, set) { return METRICS[id].f(set); }

  // ---------------------------------------------------------------- formatting
  function kfmt(v) { return v >= 9500 ? Math.round(v / 1000) + "k" : v >= 1000 ? (Math.round(v / 100) / 10) + "k" : String(Math.round(v)); }
  function thousands(n) { return String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ","); }
  function fmt(v, kind) {
    if (v === null || v === undefined || isNaN(v)) return "—";
    switch (kind) {
      case "int": return thousands(v);
      case "k": return kfmt(v);
      case "k1": return v >= 1000 ? (Math.round(v / 100) / 10) + "k" : String(Math.round(v));
      case "dec1": return (Math.round(v * 10) / 10).toFixed(1);
      case "pct": return Math.round(v * 100) + "%";
      case "pct1": return (Math.round(v * 1000) / 10).toFixed(1) + "%";
      case "words": return thousands(v) + " words";
      default: return String(v);
    }
  }
  // §4.1: every change is a percentage of the before value; purple for the better direction, red for the worse, grey for
  // neutral or under 2 %.
  function change(before, after, better) {
    if (before === null || after === null || before === undefined || after === undefined) return { text: "—", tone: "flat", pct: null };
    if (before === 0) return after === 0 ? { text: "no change", tone: "flat", pct: 0 } : { text: "new", tone: "flat", pct: null };
    var pct = (after - before) / before, r = Math.round(pct * 100);
    if (r === 0) return { text: "no change", tone: "flat", pct: pct };
    var good = better === "lower" ? pct < 0 : better === "higher" ? pct > 0 : null;
    var tone = good === null || Math.abs(pct) < 0.02 ? "flat" : good ? "good" : "bad";
    return { text: (pct < 0 ? "▼ −" : "▲ +") + Math.abs(r) + "%", tone: tone, pct: pct };
  }

  // ---------------------------------------------------------------- scales (§4.1: 1, 2, 2.5 or 5 x 10^n above the largest point)
  function niceTop(max) {
    if (!(max > 0)) return 1;
    var p = Math.pow(10, Math.floor(Math.log(max) / Math.LN10));
    var steps = [1, 2, 2.5, 5, 10];
    for (var i = 0; i < steps.length; i++) if (steps[i] * p > max) return steps[i] * p;
    return 10 * p;
  }
  function scaleText(v, kind) {
    if (kind === "pct") return Math.round(v * 100) + "%";
    if (kind === "k") return v >= 1000 ? (v / 1000) + "k" : String(v);
    return String(v);
  }

  // ---------------------------------------------------------------- headline tiles (§4.1)
  function lastUpgradeInForce(P) { return sinceUpgrade(P); }
  // The change line's sides: the working days since the last upgrade in force, and the 4 working days before it (not
  // bounded by neighbouring markers).
  function changeSides(P) {
    var u = lastUpgradeInForce(P);
    if (!u) return null;
    var after = P.complete.filter(function (r) { return r.d >= u.d; });
    var beforeWd = P.complete.filter(function (r) { return r.wd && r.d < u.d; }).slice(-BEFORE_WD);
    var beforeAll = beforeWd.length ? P.complete.filter(function (r) { return r.d >= beforeWd[0].d && r.d < u.d; }) : [];
    return { u: u, after: setOf(P, after, true), before: setOf(P, beforeAll, true) };
  }
  var TILES = [
    { id: "dist", key: "Distinct letters", unit: "per working day", better: "lower", day: function (r) { return r.dist; }, scale: "int" },
    { id: "words", key: "Words of mail", unit: "per working day", better: "lower", day: function (r) { return r.words; }, scale: "k" },
    { id: "toA", key: "Letters to {owner}", unit: "per working day", better: "lower", day: function (r) { return r.toA; }, scale: "int" },
    { id: "handsShare", key: "Hands share of the owner's mail", better: "neither", day: function (r) { var k = r.ask || []; var t = (k[0] || 0) + (k[1] || 0) + (k[2] || 0) + (k[3] || 0); return t ? k[0] / t : null; }, scale: "pct" },
    { id: "open", key: "Open items", better: "lower", day: function (r) { return r.open; }, scale: "int", amber: true },
    { id: "taskFile", key: "Task ID in filename", unit: "of letter files", better: "higher", day: function (r) { return typeof r.task === "number" && r.files ? r.task / r.files : null; }, scale: "pct" }
  ];
  function sparkline(P, tile) {
    var c = P.complete;
    if (!c.length) return null;
    var end = c[c.length - 1].d, start = addDays(end, -13);
    var pts = [];
    c.forEach(function (r) {
      if (r.d < start || !r.wd) return;
      var v = tile.day(r);
      if (v !== null && v !== undefined) pts.push({ d: r.d, x: daysBetween(start, r.d) / 13, v: v });
    });
    var top = tile.scale === "pct" ? 1 : SCALE.ceiling(pts.map(function (p) { return p.v; }), niceTop).top;   // v17.11 (K2)
    var last = pts.length ? pts[pts.length - 1] : null;
    var lastText = last === null ? "—" : tile.scale === "pct" ? Math.round(last.v * 100) + "%" : tile.scale === "k" ? kfmt(last.v) : thousands(last.v);
    return { from: mmdd(start), to: mmdd(end), top: top, topText: scaleText(top, tile.scale), halfText: scaleText(top / 2, tile.scale),
      // #32's follow-up 1: a short series clips now, so a clipped point carries its real number (K2.2), as the daily panel's do
      pts: pts.map(function (p) {
        var m = SCALE.mark(p.v, top, function (v) { return tile.scale === "k" ? kfmt(v) : thousands(v); });
        return { d: p.d, x: p.x, y: Math.max(0, m.y), over: m.over, label: m.label };
      }), lastText: "last " + lastText };
  }
  function tiles(P, W) {
    var sides = changeSides(P), set = setOf(P, W.days, false);
    var wdN = W.wd.length, on = "on " + wdN + (wdN === 1 ? " working day" : " working days");
    return TILES.map(function (t) {
      var o = { id: t.id, key: t.key, amber: !!t.amber, lead: !!t.lead, spark: sparkline(P, t), target: t.target || null };
      var since = sides ? " since " + mmdd(sides.u.d) : "";
      if (t.id === "open") {
        var now = P.today || P.complete[P.complete.length - 1];
        var openNow = now ? now.open : null, oldest = now ? now.oldest : null;
        o.value = openNow === null || openNow === undefined ? "—" : String(openNow);
        o.unit = oldest ? oldest + " d oldest" : "";
        o.note = "now" + (oldest && now ? " · oldest from " + longDay(addDays(now.d, -oldest)) : "");
        var atU = sides && P.byDay[sides.u.d] ? P.byDay[sides.u.d].open : null;   // now against the upgrade's own day
        o.change = sides ? change(atU, openNow, "lower") : null;
        if (o.change) { o.change.tone = o.change.text === "no change" ? "flat" : o.change.tone; o.change.text += since; }
        return o;
      }
      var v = value(t.id, set);
      o.value = t.id === "dist" ? fmt(v, "int") : t.id === "words" ? fmt(v, "k") : t.id === "toA" ? fmt(v, "dec1") : fmt(v, "pct");
      if (t.id === "handsShare") { var k = asksOf(W.days); o.unit = "of " + (k[0] + k[1] + k[2] + k[3]) + " asks"; }
      else o.unit = t.unit;
      o.note = on;
      if (sides) {
        o.change = change(value(t.id, sides.before), value(t.id, sides.after), t.better);
        o.change.text += since;
      }
      return o;
    });
  }
  function headlineText(P) {
    var s = changeSides(P);
    if (!s) return "Values are for the window; sparklines show the last 14 days, working days only.";
    var n = s.after.wd.length;
    return "Values are for the window; sparklines show the last 14 days, working days only. Change compares the " + n +
      (n === 1 ? " working day" : " working days") + " since the last upgrade in force (" + mmdd(s.u.d) + ", " +
      s.u.short.toLowerCase() + ") with the " + s.before.wd.length + " before it.";
  }

  // ---------------------------------------------------------------- the daily panel (§4.2-4.4)
  // cols: the window's days plus today, one column each; x of column i is its centre, as a fraction of the width.
  function columns(P, W) {
    var cols = W.days.slice();
    if (P.today && P.today.d > W.to) cols.push(P.today);
    return cols;
  }
  function xOf(cols, d) {
    var i = -1;
    for (var k = 0; k < cols.length; k++) if (cols[k].d === d) i = k;
    return i < 0 ? null : (i + 0.5) / cols.length;
  }
  // The upgrades whose day is a column, with their badge row (a badge staggers to row 2 when it would touch the previous
  // one in row 1; minGap is the badge width as a fraction).
  function badges(P, cols, minGap) {
    var out = [], last = [-1, -1];
    P.ups.forEach(function (u) {
      var x = xOf(cols, u.d);
      if (x === null) return;
      var row = x - last[0] >= minGap ? 0 : 1;
      last[row] = x;
      out.push({ u: u, x: x, row: row, cls: u.proposed ? "prop" : u.kind === "baseline" ? "base" : u.kind === "other" ? "other" : "" });
    });
    return out;
  }
  // §4.3: for each stretch between mail or baseline markers (proposed included), the average letter files per working
  // day. A stretch with no working day gets none.
  function stretches(P, cols) {
    if (!cols.length) return [];
    var cuts = P.ups.filter(function (u) { return u.cuts && u.d > cols[0].d && u.d <= cols[cols.length - 1].d; }).map(function (u) { return u.d; });
    var bounds = [cols[0].d].concat(cuts), out = [];
    bounds.forEach(function (a, i) {
      var b = i + 1 < bounds.length ? bounds[i + 1] : null;
      var span = cols.filter(function (r) { return r.d >= a && (b === null || r.d < b); });
      var wd = span.filter(function (r) { return r.wd && !r.today; });
      if (!span.length) return;
      var x0 = i === 0 ? 0 : xOf(cols, a), x1 = b === null ? 1 : xOf(cols, b);
      if (!wd.length) return;
      var avg = sum(wd, function (r) { return r.files; }) / wd.length;
      out.push({ from: a, to: b, x0: x0, x1: x1, avg: avg, text: Math.round(avg) + "/day" });
    });
    return out;
  }
  // Freeze bands: runs of days with frz.
  function freezes(cols) {
    var out = [], cur = null;
    cols.forEach(function (r, i) {
      if (r.frz) { if (cur && cur.i1 === i - 1) cur.i1 = i; else { cur = { i0: i, i1: i }; out.push(cur); } }
    });
    return out.map(function (f) { return { x0: f.i0 / cols.length, x1: (f.i1 + 1) / cols.length }; });
  }
  // Day status words for the tooltips.
  function status(r) { return r.today ? "today so far" : r.frz ? "freeze" : r.wd ? "working day" : "under 20 files"; }
  // The shared axis: Mondays, the first day and today (every day when the window is 10 days or shorter); a first-day
  // label closer than 3 columns to a Monday label is left out.
  function axis(cols) {
    var every = cols.length <= 11, out = [];
    cols.forEach(function (r, i) {
      var mon = dowOf(r.d) === "Mon", x = (i + 0.5) / cols.length;
      if (r.today) out.push({ x: x, a: "today", b: mmdd(r.d), now: true });
      else if (every || mon) out.push({ x: x, a: dowOf(r.d), b: mmdd(r.d), nw: !r.wd });
      else if (i === 0) {
        var nextMon = cols.findIndex(function (c) { return dowOf(c.d) === "Mon"; });
        if (nextMon === -1 || nextMon > 3) out.push({ x: x, a: dowOf(r.d), b: mmdd(r.d), nw: !r.wd });
      }
    });
    return out;
  }
  // A line chart's points: working days are joined, other days are hollow squares at their value, today is hollow.
  function series(cols, f, top) {
    var pts = cols.map(function (r, i) {
      var v = f(r);
      var m = v === null || v === undefined ? null : SCALE.mark(v, top);      // v17.11 (K2): over the top, at the edge
      return { i: i, x: (i + 0.5) / cols.length, y: m === null ? null : 1 - m.y, over: !!(m && m.over),
        label: m ? m.label : null, kind: r.today ? "td" : r.wd ? "wd" : "nw", v: v };
    });
    var line = pts.filter(function (p) { return p.kind === "wd" && p.y !== null; });
    return { pts: pts, d: line.length ? line.map(function (p, k) { return (k ? "L" : "M") + r3(p.x * 1000) + " " + r3(p.y * 100); }).join(" ") : "" };
  }
  function r3(x) { return Math.round(x * 1000) / 1000; }
  // v17.11 (K2): one outlier does not set the scale (scale-logic.js); full: the chart's "full scale" switch
  // #32's follow-up 1: a chart that pools series judges each day by its highest value, so one far day is one outlier
  function chartScale(cols, fs, full) {
    var vs = [];
    cols.forEach(function (r) {
      var day = null;
      fs.forEach(function (f) { var v = f(r); if (typeof v === "number" && (day === null || v > day)) day = v; });
      if (day !== null) vs.push(day);
    });
    return SCALE.ceiling(vs, niceTop, full);
  }
  function chartTop(cols, fs, full) { return chartScale(cols, fs, full).top; }
  var KIND_WORDS = ["hands", "decision", "awareness", "no ask line"];
  // §4.3 Sent by: each group's share of letter files on working days, nudged-apart label positions (fractions of height).
  function senders(P, W, cols, top) {
    var files = sum(W.wd, function (r) { return r.files; });
    var out = GROUPS.map(function (g, i) {
      var tot = sum(W.wd, function (r) { return (r.snd || [])[i] || 0; });
      var last = null;
      cols.forEach(function (r) { if (r.wd && !r.today) last = (r.snd || [])[i] || 0; });
      return { g: g, i: i, short: SHORT[g], share: files ? tot / files : 0, shareText: files ? Math.round(tot / files * 100) + "%" : "—",
        y: last === null ? 1 : 1 - Math.min(1, last / top) };
    });
    var order = out.slice().sort(function (a, b) { return a.y - b.y || a.i - b.i; }), GAP = 0.085;
    for (var k = 1; k < order.length; k++) if (order[k].y - order[k - 1].y < GAP) order[k].y = order[k - 1].y + GAP;
    var over = order[order.length - 1].y - 1;
    if (over > 0) for (var j = order.length - 1; j >= 0; j--) { order[j].y -= over; if (j && order[j].y - order[j - 1].y >= GAP) break; }
    return out;
  }
  function inbox(P, W) {
    var k = asksOf(W.days), tot = sum(W.days, function (r) { return r.toA; });
    var mailDays = W.days.filter(function (r) { return r.toA > 0; });
    return { total: tot, kinds: k, toA: value("toA", setOf(P, W.days, false)),
      wA: ratio(sum(mailDays, function (r) { return r.wA; }), mailDays.length),
      key: [["tot", "all letters to " + OWNER.name, tot], ["hands", "hands", k[0]], ["dec", "decision", k[1]], ["aw", "awareness", k[2]], ["none", "no ask line", k[3]]] };
  }
  function openRow(cols) {
    return cols.map(function (r) {
      var none = r.open === null || r.open === undefined;
      return { x: null, text: none ? "·" : String(r.open), amber: !none && r.oldest >= 4 };
    });
  }

  // ---------------------------------------------------------------- routing and conventions (§4.6, §4.7)
  function routing(P, W) {
    var m = mxSum(W.days), max = 0;
    m.forEach(function (v) { if (v > max) max = v; });
    var cells = m.map(function (v, i) {
      var r = Math.floor(i / 7), c = i % 7;
      var f = max ? v / max : 0;   // a 4-step ramp relative to the window's largest cell
      return { v: v, text: v ? thousands(v) : "·", level: !v ? 0 : f >= 0.6 ? 4 : f >= 0.35 ? 3 : f >= 0.15 ? 2 : 1,
        out: FLEET.indexOf(r) !== -1 && FLEET.indexOf(c) !== -1 };
    });
    var s = setOf(P, W.days, false), btw = between(m);
    return { cells: cells, between: btw, orch: value("orch", s), plan: value("plan", s), t2t: value("t2t", s), insp: value("insp", s) };
  }
  // §4.6: every design session found (anything not on the roster and not the owner), NEW when its first letter falls in
  // the window.
  function sessions(P, W) {
    var first = {}, last = {}, rows = {};
    P.days.forEach(function (r) {
      Object.keys(r.ds || {}).forEach(function (n) {
        var v = r.ds[n] || [0, 0];
        if ((v[0] || 0) + (v[1] || 0) > 0) { if (!first[n]) first[n] = r.d; last[n] = r; }
      });
    });
    W.days.forEach(function (r) {
      Object.keys(r.ds || {}).forEach(function (n) {
        var o = rows[n] || (rows[n] = { name: n, from: 0, to: 0 });
        o.from += (r.ds[n] || [0, 0])[0] || 0; o.to += (r.ds[n] || [0, 0])[1] || 0;
      });
    });
    var list = Object.keys(rows).map(function (n) { return rows[n]; }).filter(function (o) { return o.from + o.to > 0; })
      .sort(function (a, b) { return (b.from + b.to) - (a.from + a.to) || (a.name < b.name ? -1 : 1); });
    list.forEach(function (o) {
      // NEW: its first letter falls inside the window and after the record starts (in All, nothing is new by default)
      o.isNew = !!first[o.name] && first[o.name] >= W.from && first[o.name] > P.days[0].d;
      var l = last[o.name];
      o.lastText = !l ? "—" : l.today ? "today" : mmdd(l.d);
    });
    var files = sum(W.days, function (r) { return r.files; });
    var tot = { from: sum(list, function (o) { return o.from; }), to: sum(list, function (o) { return o.to; }) };
    var designFiles = tot.from + tot.to;       // letters from a session plus letters to one
    return { rows: list, total: tot,
      head: list.length + (list.length === 1 ? " session" : " sessions") + " · " + thousands(designFiles) + " letter files, " +
        (files ? Math.round(designFiles / files * 100) : 0) + "% of all mail · any mailbox not on the roster and not " + OWNER.mailbox };
  }
  function conventions(P, W) {
    var s = setOf(P, W.days, false), wos = woIn(P, W.from, W.to), filesWd = sum(W.wd, function (r) { return r.files; });
    return [
      { id: "taskFile", name: "Task ID in filename", v: value("taskFile", s), text: fmt(value("taskFile", s), "pct"), ctx: "of " + thousands(filesWd) + " letter files on working days" },
      { id: "woFile", name: "WO in filename", v: value("woFile", s), text: fmt(value("woFile", s), "pct"), ctx: "of " + thousands(filesWd) + " letter files on working days" },
      { id: "perWO", name: "Letters per work order", v: null, text: fmt(value("perWO", s), "int"), ctx: "median of " + wos.length + " work orders opened in this window" },
      { id: "sameDay", name: "Same-day close", v: value("sameDay", s), text: fmt(value("sameDay", s), "pct"), ctx: "orders whose first and last letters share a date" },
      { id: "copy", name: "Copy share", v: value("copy", s), text: fmt(value("copy", s), "pct"), ctx: "1 − distinct letters ÷ letter files" },
      { id: "ack", name: "Acknowledgements", v: value("ack", s), text: fmt(value("ack", s), "pct1"), ctx: "slugs like received, noted, thanks, logged" },
      { id: "badStem", name: "Stem from the wrong sender", v: value("badStem", s), text: fmt(value("badStem", s), "int"),
        // each offending letter by its name's parts, in the window (the owner, 18:42)
        letters: (P.stemLetters || []).filter(function (l) { return l.d >= W.from && l.d <= W.to; }),
        ctx: (W.days.some(function (r) { return typeof r.stems === "number"; })
          ? "of " + thousands(sum(W.days, function (r) { return r.stems || 0; })) + " work packages, inspections and vault updates"
          : "no record in this window") + " · a work package from the orchestrator only, an inspection from the orchestrator or the owner, a vault update to the vault only" },
      { id: "badFormat", name: "Letters in the wrong format", v: value("badFormat", s), text: fmt(value("badFormat", s), "int"),
        letters: (P.formatLetters || []).filter(function (l) { return l.d >= W.from && l.d <= W.to; }),
        ctx: "a header other than the protocol's **From:** block, such as YAML front matter, by sender" }
    ];
  }

  // ---------------------------------------------------------------- upgrades (§4.8)
  function neighbours(P, u) {
    var prev = null, next = null;
    P.ups.forEach(function (x) {
      if (!x.cuts || x === u) return;
      if (x.d < u.d) prev = x;
      else if (x.d > u.d && !next) next = x;
    });
    return { prev: prev, next: next };
  }
  // Up to 4 working days each side; the upgrade's own day belongs to after; a side stops at the neighbouring mail or
  // baseline marker (that marker's own day belongs to the side after it).
  function comparison(P, u) {
    var nb = neighbours(P, u), wd = P.complete.filter(function (r) { return r.wd; });
    var before = wd.filter(function (r) { return r.d < u.d && (!nb.prev || r.d >= nb.prev.d); });
    var cutB = before.length < BEFORE_WD && !!nb.prev && wd.some(function (r) { return r.d < nb.prev.d; });
    before = before.slice(-BEFORE_WD);
    var after = u.proposed ? [] : wd.filter(function (r) { return r.d >= u.d && (!nb.next || r.d < nb.next.d); });
    var cutA = !u.proposed && after.length < BEFORE_WD && !!nb.next;
    after = after.slice(0, BEFORE_WD);
    return { before: before, after: after, cutB: cutB ? nb.prev : null, cutA: cutA ? nb.next : null };
  }
  function sideText(days, cut, word) {
    if (!days.length) return "none";
    return days.map(function (r) { return mmdd(r.d); }).join(", ") + " · " + days.length + (days.length === 1 ? " working day" : " working days") +
      (cut ? " (" + word + " marker " + mmdd(cut.d) + ")" : "");
  }
  function movesText(u) {
    if (u.kind === "baseline") return "sets a new baseline; bounds its neighbours' windows";
    if (u.kind === "other") return "not drawn into comparisons";
    return "should move: " + u.moves.map(function (m) { return METRICS[m].label.toLowerCase(); }).join(" · ");
  }
  function tagOf(u) {
    if (u.proposed) return { text: "proposed", cls: "prop" };
    if (u.kind === "baseline") return { text: "new baseline", cls: "" };
    if (u.kind === "other") return { text: (u.note || "not mail"), cls: "" };
    return null;
  }
  function defaultSelection(P) {
    var pick = null;
    P.ups.forEach(function (u) {
      if (!inForce(u) || u.kind !== "mail" || !u.moves.length) return;
      if (comparison(P, u).after.length >= 1) pick = u;
    });
    return pick;
  }
  function card(P, u) {
    var c = comparison(P, u), out = { u: u, kicker: "v" + u.v + " · " + mmdd(u.d) + " · " + (u.proposed ? "proposed" : u.kind === "baseline" ? "new baseline" : u.kind === "other" ? (u.note || "not mail") : "factory upgrade"),
      title: u.name, rows: [], note: null, state: "normal" };
    if (u.kind === "baseline") { out.state = "baseline"; out.note = "Sets a new baseline, so it has nothing to move. The windows of the upgrades either side stop here."; }
    else if (u.kind === "other") { out.state = "other"; out.note = "Marked on the timeline for context (" + (u.note || "not mail") + "). It moves no mail metric, so it is not compared and does not cut the windows of the upgrades either side."; }
    out.before = c.before; out.after = c.after;
    out.beforeText = sideText(c.before, c.cutB, "previous");
    out.afterText = u.proposed ? "starts when it is in force" : sideText(c.after, c.cutA, "next");
    if (out.state === "normal") {
      var bs = setOf(P, rangeDays(P, c.before), true), as = setOf(P, rangeDays(P, c.after), true);
      bs.wos = woSide(P, c.before); as.wos = woSide(P, c.after);
      out.rows = u.moves.map(function (id) {
        var M = METRICS[id], b = c.before.length ? value(id, bs) : null, a = c.after.length ? value(id, as) : null;
        var ch = u.proposed ? { text: "waiting", tone: "flat" } : change(b, a, M.better);
        return { id: id, label: M.label, before: fmt(b, M.fmt), after: u.proposed ? "—" : fmt(a, M.fmt), change: ch.text, tone: ch.tone };
      });
      if (u.proposed) { out.state = "proposed"; out.note = "Proposed, awaiting charters. The after side fills in from the first working day once it is in force."; }
      else if (!c.after.length) { out.state = "noday"; out.note = "No working day between this and the next marker, so there is nothing to compare yet."; }
      else if (c.after.length < 3 || c.before.length < 3) {
        out.state = "thin";
        var side = c.after.length < 3 ? "after" : "before", n = side === "after" ? c.after.length : c.before.length;
        out.note = "Thin: the " + side + " side rests on " + n + (n === 1 ? " working day" : " working days") + ". Read the change as a hint, not a result.";
      }
    }
    return out;
  }
  // The day records a side covers, for metrics over every day of it (only working days are on a side, so this is them).
  function rangeDays(P, wdDays) { return wdDays.slice(); }
  function woSide(P, wdDays) {
    var set = {};
    wdDays.forEach(function (r) { set[r.d] = true; });
    return P.wos.filter(function (w) { return set[w.a]; });
  }

  // The labels that name the owner, as written ("{owner}"), so configure can name them again.
  var NAMED = [];
  [METRICS.toA, METRICS.wA].forEach(function (m) { NAMED.push([m, "label", m.label]); });
  TILES.forEach(function (t) { if (t.key.indexOf("{owner}") !== -1) NAMED.push([t, "key", t.key]); });
  function nameOwner() { NAMED.forEach(function (n) { n[0][n[1]] = n[2].replace("{owner}", OWNER.name); }); }
  nameOwner();

  // factory: the snapshot's `factory` block ({owner: {mailbox, name}}). GROUPS and SHORT change in place.
  function configure(factory) {
    var o = factory && factory.owner;
    if (!o || typeof o.mailbox !== "string" || !o.mailbox) return;
    delete SHORT[GROUPS[GROUPS.length - 1]];
    OWNER.mailbox = o.mailbox;
    OWNER.name = typeof o.name === "string" && o.name ? o.name : o.mailbox.charAt(0).toUpperCase() + o.mailbox.slice(1);
    GROUPS[GROUPS.length - 1] = o.mailbox;
    SHORT[o.mailbox] = o.mailbox;
    nameOwner();
  }
  function owner() { return { mailbox: OWNER.mailbox, name: OWNER.name }; }

  var api = { KIND_LABEL: KIND_LABEL, floorLines: floorLines, loopLines: loopLines, signals: signals, layoutSignals: layoutSignals, fold: fold, listBox: listBox, groupLetters: groupLetters, FOLD_ROWS: FOLD_ROWS, compactionLines: compactionLines, idleLine: idleLine, meterLines: meterLines, configure: configure, owner: owner, GROUPS: GROUPS, SHORT: SHORT, METRICS: METRICS, WINDOW_KEYS: WINDOW_KEYS, KIND_WORDS: KIND_WORDS,
    prepare: prepare, windowOf: windowOf, windowLabel: windowLabel, setOf: setOf, value: value, fmt: fmt, change: change,
    niceTop: niceTop, scaleText: scaleText, tiles: tiles, headlineText: headlineText, sparkline: sparkline, columns: columns,
    xOf: xOf, badges: badges, stretches: stretches, freezes: freezes, status: status, axis: axis, series: series,
    chartTop: chartTop, chartScale: chartScale, senders: senders, inbox: inbox, openRow: openRow, routing: routing, sessions: sessions,
    conventions: conventions, comparison: comparison, card: card, movesText: movesText, tagOf: tagOf,
    defaultSelection: defaultSelection, inForce: inForce, sinceUpgrade: sinceUpgrade, longDay: longDay, mmdd: mmdd,
    addDays: addDays, kfmt: kfmt, thousands: thousands, medianLetter: medianLetter, asksOf: asksOf, mxSum: mxSum,
    watchLines: watchLines, heldLines: heldLines };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else window.HealthLogic = api;
})();
