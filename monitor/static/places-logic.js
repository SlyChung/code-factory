// v21.7: the Places screen's words and figures, from GET /api/places (bin/placelog.py). Nothing here touches the page.
// v2.0.0 (part 4): a place is one running subagent. Times are epoch seconds in the document; they are shown at the offset the
// factory's clock had then (offsets, or now_iso's from a collector without them), never the browser's.
(function () {
  "use strict";
  var STATES = ["own", "borrowed", "kept", "free"];
  var STATE_WORD = { own: "Own place", borrowed: "Borrowed", kept: "Kept", free: "Free" };
  var PAST_WORD = { own: "on an own place", borrowed: "borrowed", kept: "kept for one in line", free: "free" };
  var RANGES = [["24h", "24 h", "Last 24 hours"], ["14d", "14 d", "Last 14 days"]];

  function offsetOf(d, t) {                    // seconds east of UTC at that time
    var by = (d && d.offsets) || [], at = by.filter(function (o) { return o[0] <= t; }).pop() || by[0];
    if (at) return at[1];
    var m = /([+-])(\d\d):(\d\d)$/.exec((d && d.now_iso) || "");
    return m ? (m[1] === "-" ? -1 : 1) * (Number(m[2]) * 3600 + Number(m[3]) * 60) : 0;
  }
  function local(d, t) { return new Date((t + offsetOf(d, t)) * 1000).toISOString(); }
  function clock(d, t) {                       // 14:00; with its day when that is not today
    var at = local(d, t), today = local(d, d.now);
    return (at.slice(0, 10) === today.slice(0, 10) ? "" : at.slice(5, 10) + " ") + at.slice(11, 16);
  }
  function span(secs) {
    var m = Math.max(0, Math.floor(secs / 60));
    if (m < 120) return m + " min";
    if (m < 2880) return Math.floor(m / 60) + " h " + (m % 60) + " min";
    return Math.floor(m / 1440) + " days";
  }
  function n(k, one, many) { return k + " " + (k === 1 ? one : many || one + "s"); }

  // what one place costs in an hour, in points of the week (bin/supply.py); an estimated number of places says so
  function price(d) {
    return d.cost ? " · each costs " + d.cost.toFixed(3) + " points of the week an hour" : d.estimating ? " · an estimate until a week is measured" : "";
  }

  // the five counts, in order
  function counts(d) {
    var c = d.counts;
    if (c.running == null)                        // the count cannot be read: not known, never 0
      return [["open", "Places open", c.open, c.baseline + " of the rooms' own · at most " + d.most], ["own", "Running"], ["borrowed", "Lent"], ["kept", "Waiting"],
        ["free", "Free"]].map(function (t) { return { key: t[0], label: t[1], n: t[2] == null ? "–" : t[2], note: t[3] || "cannot be counted" }; });
    return [
      { key: "open", label: "Places open", n: c.open, note: c.baseline + " of the rooms' own · at most " + d.most + price(d) },
      { key: "own", label: "Running", n: c.running, note: c.running ? c.own + " on own places · " + c.borrowed + " borrowed" : "no subagent runs" },
      { key: "borrowed", label: "Lent", n: c.lent, note: "own places others run on" },
      { key: "kept", label: "Waiting", n: c.in_line,
        note: c.in_line ? "the longest " + span(d.now - c.waiting_since) + (c.kept ? " · " + n(c.kept, "place") + " kept" : "") : "nobody waits for a place" },
      { key: "free", label: "Free", n: c.free, note: d.holding ? "none starts in the pace's hold" : c.free ? "nobody needs them now" : "every one in use" }];
  }

  // the places as squares: one for each subagent that runs, by agent, then the kept and the free ones
  function squares(d) {
    var out = [];
    d.agents.forEach(function (a) {
      for (var k = 0; k < a.own; k++) out.push({ state: "own", agent: a.agent });
      for (k = 0; k < a.borrowed; k++) out.push({ state: "borrowed", agent: a.agent });
    });
    for (var k = 0; k < d.counts.kept; k++) out.push({ state: "kept" });
    for (k = 0; k < d.counts.free; k++) out.push({ state: "free" });
    return out;
  }
  function squareWord(s) { return STATE_WORD[s.state] + (s.agent ? ": " + s.agent : s.state === "kept" ? " for one in line" : ""); }
  function tally(d) {
    if (d.counts.running == null) return "who has them cannot be counted";
    return STATES.filter(function (k) { return d.counts[k]; }).map(function (k) { return d.counts[k] + " " + PAST_WORD[k]; }).join(" · ") || "none open";
  }

  function hrefOf(task) { return task ? "#/board/" + encodeURIComponent(task) : "#/board"; }
  function since(d, t) { return t == null ? "since: not measured" : clock(d, t) + " · " + span(d.now - t); }
  // one agent's rows: its running subagents, the orders it has in work with none, and what it waits with
  function rows(d, a) {
    return a.rows.map(function (r) {
      return { order: r.order || "no order named", href: hrefOf(r.task), what: r.type || "subagent",
        detail: (r.helper ? "a helper · " : "") + (r.repo ? r.repo + " · " : "") + since(d, r.since),
        state: r.waits ? "Waits on its helper" : "Runs", cls: r.waits ? "lends" : "runs" };
    }).concat(a.picked.map(function (o) {
      return { order: o.order, href: hrefOf(o.task), what: "no subagent runs", detail: a.own < a.baseline ? "its next has the agent's own place" : "its next asks for a place", state: "In work", cls: "waits" };
    }), a.waiting.map(function (w) {
      return { order: w.order || "no order named", href: hrefOf(w.task), what: "in line for a place", detail: since(d, w.since),
        state: w.told ? "Told: a place is free" : "Waits", cls: "waits" };
    }));
  }
  function agentHead(a) {
    return "own " + a.baseline + " · running on " + (a.own + a.borrowed) + (a.borrowed ? ", " + a.borrowed + " borrowed" : "");
  }
  function foldNote(d) { return n(d.folded.places, "own place") + " · nothing running, nobody waiting"; }
  function reports(d) {
    var r = d.reports;
    return r.ruling || r.queued ? "Ruling " + r.ruling + (r.queued ? " · " + n(r.queued, "report") + " queued: " + r.why : "") +
      (r.longest_since ? " · longest wait " + span(d.now - r.longest_since) : "") : "No report waits for a verdict";
  }

  // the history: a column an hour (or a day); one that was not measured has no figures, and is never drawn as zero.
  // over(fromMs, toMs): the milliseconds of it the owner's halt covers (HaltLogic.overlap), when the page has one
  function history(d, key, over) {
    var r = d.ranges[key], t = r.totals, top = 1, missing = 0;
    r.columns.forEach(function (c) {
      if (!c.places) { missing += 1; return; }
      top = Math.max(top, STATES.reduce(function (a, s) { return a + c.places[s]; }, 0));
    });
    top = Math.ceil(top);
    var every = r.unit === "hour" ? 3 : 2;
    var cols = r.columns.map(function (c, k) {
      var when = r.unit === "hour" ? c.at.slice(11, 16) : c.at.slice(5, 10);
      var next = r.columns[k + 1];
      var rel = r.events.filter(function (e) {
        return e.release && Date.parse(e.at) >= Date.parse(c.at) && (!next || Date.parse(e.at) < Date.parse(next.at));
      }).map(function (e) { return e.release; });
      var from = Date.parse(c.at), to = next ? Date.parse(next.at) : d.now * 1000, held = over && to > from ? over(from, to) : 0;
      return { halted: held / (to - from) || 0, label: k % every === 0 ? when : "", none: !c.places, release: rel.join(", ") || null,
        title: when + ": " + (c.places ? STATES.map(function (s) { return c.places[s] + " " + PAST_WORD[s]; }).join(", ") +
          (c.measured < 0.95 ? " (measured for " + Math.round(c.measured * 100) + "% of it)" : "") : "not measured") +
          (rel.length ? "; " + rel.join(", ") + " installed" : "") + (held ? "; halted by the owner " + span(held / 1000) : ""),
        bars: c.places ? STATES.filter(function (s) { return c.places[s] > 0; }).map(function (s) {
          return { state: s, pct: 100 * c.places[s] / top }; }) : [] };
    });
    var part = function (v, share) { return t.measured ? Math.round(v) + (share == null ? "" : " · " + share + "%") : "–"; };
    var unit = r.unit === "hour" ? "hour" : "day";
    return { top: top, columns: cols, halted: cols.some(function (c) { return c.halted > 0; }), unit: unit, missing: missing,
      note: "Places in each " + unit + (!missing ? "" : " · " + n(missing, unit) + " not measured" +
        (d.measured_since ? " · the record starts " + local(d, d.measured_since).slice(0, 10) + " " + local(d, d.measured_since).slice(11, 16)
          : " · the record starts at the watcher's next turn")),
      events: r.events.map(function (e) { return (unit === "day" || e.at.slice(0, 10) !== local(d, d.now).slice(0, 10) ? e.at.slice(5, 10) + " " : "") +
        e.at.slice(11, 16) + " " + e.text; }).join(" · ") || "No hold, no change of the places and no release in this time.",
      totals: [
        { label: "Place-hours open", n: part(t.open), note: "in " + (unit === "hour" ? "24 hours" : "14 days") },
        { label: "Running", n: part(t.own + t.borrowed, t.running_share), note: "place-hours with a subagent" },
        { label: "Borrowed", n: part(t.borrowed), note: "place-hours past an own place" },
        { label: "Subagents started", n: String(t.started), note: "each on a place" },
        { label: "Refused", n: String(t.refused), note: "starts with no place free" }] };
  }

  // why nothing moves, or null: a halt and a shut gate are the factory's own state, a silent watcher is a fault
  function status(d) {
    if (!d.most) return { bad: false, text: "Subagents are not counted here (places.most is 0): each agent has one order in work." };
    if (d.uncounted) return { bad: true, text: "The running subagents cannot be counted (" + d.uncounted + "): each agent has its own places and no more." };
    if (d.stopped === "halt") return { bad: false, text: "The factory is halted by the owner: no place moves, and nothing is measured until it resumes." };
    if (d.stopped === "gate") return { bad: false, text: "The usage gate is shut: no place moves, and nothing is measured until it opens." };
    if (d.stopped === "restart") return { bad: false, text: "The kit is starting the whole factory again: no place moves, and nothing is measured until it is up." };
    if (d.stopped === "resumed") return { bad: false, text: "The halt has ended: places move again from the watcher's next turn." };
    return d.turning ? null : { bad: true, text: "The watcher has not turned in the last 10 minutes, so each agent has its own places and none is lent." };
  }

  var api = { STATES: STATES, PAST_WORD: PAST_WORD, RANGES: RANGES, counts: counts, squares: squares, squareWord: squareWord, tally: tally, rows: rows,
    agentHead: agentHead, foldNote: foldNote, reports: reports, history: history, status: status, clock: clock, span: span };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else window.PlacesLogic = api;
})();
