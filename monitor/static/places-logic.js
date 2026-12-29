// v21.7: the Places screen's words and figures, from GET /api/places (bin/placelog.py). Nothing here touches the page.
// Times are epoch seconds in the document; they are shown at the offset the factory's clock had then
// (offsets, or now_iso's from a collector without them), never the browser's.
(function () {
  "use strict";
  var STATES = ["working", "lent", "could", "free"];
  var STATE_WORD = { working: "Working", lent: "Lent to inspector", could: "Could be filled",
    denied: "Denied, back in work", free: "Free" };
  var PAST_WORD = { working: "working", lent: "lent to the inspector", could: "could have been filled", free: "free, no work" };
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

  // why no place is matched to an order now, in a few words, or null: then none that could be filled is no lack of work
  function unmatched(d) {
    return d.stopped === "halt" ? "none while the factory is halted" : d.stopped === "gate" ? "none while the usage gate is shut"
      : d.stopped === "restart" ? "none while the kit starts the whole factory again" : d.stopped === "resumed" ? "from the watcher's next turn" : !d.turning ? "not known: the watcher has not turned"
      : d.behind ? "not known: the record has failed" : d.holding ? "picks wait for the hold to lift" : null;
  }

  // v22.2 (K2): the reports ruled on now, "of" a number only where one is written (cap); else every place holding one
  function ruled(i) { return "ruling " + i.ruling + (i.cap ? " of " + i.cap : ""); }

  // the five counts, in order
  function counts(d) {
    var c = d.counts, i = d.inspector, who = c.working_agents || [], why = c.could ? null : unmatched(d);
    var waits = d.trades.filter(function (t) { return t.rows.some(function (r) { return r.state === "waits"; }); });
    var idle = waits.some(function (t) { return !t.holds && !t.could; });     // its own place is free, and its orders wait
    return [
      { key: "open", label: "Places open", n: c.open,
        note: d.ceiling ? c.own + " own · " + c.extra + " extra, ceiling " + d.ceiling
          : c.own + " own" + (c.extra ? " · " + c.extra + " extra still held" : "") + " · extra places are off" },
      { key: "working", label: "Working", n: c.working,
        note: who.length ? who.slice(0, 3).join(", ") + (who.length > 3 ? " and " + (who.length - 3) + " more" : "") : "no order in work" },
      { key: "lent", label: "Lent to the inspector", n: c.lent, note: ruled(i) },
      { key: "could", label: "Could be filled now", n: c.could, stripe: !!c.could_stripe,
        note: why ? why : !c.could ? (waits.length ? "no order that waits can take one" : "no order waits for one") : c.could_since ? "oldest ready " + span(d.now - c.could_since) : "with work ready" },
      { key: "free", label: why || idle ? "Free" : "Free, no work", n: c.free,
        note: d.ceiling ? c.free_own + " own · " + c.free_extra + " extra" : c.free_own + " own" }];
  }

  // one place as the pool draws it, in words
  function squareWord(s) {
    return (STATE_WORD[s.state] || s.state) + (s.order ? ": " + s.order + ", " + s.agent : "");
  }
  function tally(list) {
    var by = {};
    list.forEach(function (s) { var k = s.state === "denied" ? "working" : s.state; by[k] = (by[k] || 0) + 1; });
    var words = { working: "working", lent: "lent", could: "could be filled", free: "free" };
    return STATES.filter(function (k) { return by[k]; }).map(function (k) { return by[k] + " " + words[k]; }).join(" · ") || "none open";
  }

  // one order's row
  function row(d, r) {
    var since = r.at == null ? null : clock(d, r.at) + " · " + span(d.now - r.at), detail;
    if (r.state === "waits") detail = r.detail;
    else if (r.state === "could") detail = (r.score ? r.score + " · " : "") + (r.at == null ? "" : "ready " + span(d.now - r.at));
    else if (r.state === "lent") detail = since ? "reported " + since : "reported: not measured";
    else if (r.state === "denied") detail = since ? "verdict " + since : "verdict: not measured";
    else detail = since ? "picked " + since : "picked: not measured";
    return { place: r.state === "waits" ? "Waits" : r.place === "own" ? "Own" : "Extra", order: r.order,
      href: r.task ? "#/board/" + encodeURIComponent(r.task) : "#/board", repo: r.repo || "repository not named", detail: detail,
      state: r.state === "waits" ? r.word : STATE_WORD[r.state], mark: r.mark || null,
      cls: r.state + (r.state === "could" && r.stripe ? " stripe-stale-soft" : "") };
  }
  function tradeHead(t) {
    return "holds " + n(t.holds, "place") + (t.could ? " · could fill " + t.could + " more" : "");
  }
  function foldNote(d) { return n(d.folded.free, "own place") + " free · no work"; }

  // the inspector's slots, the free ones too, then its queue
  function slots(d) {
    var i = d.inspector, out = i.slots.map(function (s) { return slot(d, s); });
    while (out.length < (i.cap || 1)) out.push({ free: true, title: "Free",
      detail: i.queue.length ? "the queued reports wait for their repository" : "no report waiting" });
    return out;
  }
  function slot(d, s) {
    var from = s.agent ? "from " + s.agent + " · " : "";
    return { free: false, mark: s.mark || null, title: s.order + " · " + (s.repo || "repository not named"),
      detail: from + (s.ruling != null ? "ruling " + span(d.now - s.ruling)
        : s.untracked ? (s.reported != null ? "reported " + span(d.now - s.reported) + " ago · " : "") + "ruling: not measured"
        : s.reported != null ? "reported " + span(d.now - s.reported) + " ago, not begun" : "ruling: not measured") };
  }
  function queue(d) {
    return d.inspector.queue.map(function (s) {
      return { mark: s.mark || null, title: s.order + " · " + (s.repo || "repository not named"),
        detail: (s.agent ? "from " + s.agent + " · " : "") + (s.reported != null ? "waiting " + span(d.now - s.reported) : "waiting: not measured") };
    });
  }
  function queueNote(d) {
    var i = d.inspector;
    return "Queued " + i.queue.length + (i.longest_since ? " · longest wait " + span(d.now - i.longest_since) : "") +
      (i.queue.length && i.why && i.ruling >= i.limit ? " · " + i.why : "");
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
        { label: "Place-hours open", n: part(t.open), note: "own and extra, " + (unit === "hour" ? "24 hours" : "14 days") },
        { label: "Working", n: part(t.working, t.working_share), note: "place-hours with an order in work" },
        { label: "Lent", n: part(t.lent, t.lent_share), note: "place-hours with the inspector" },
        { label: "Could have been filled", n: part(t.could), note: "place-hours lost with work ready" },
        { label: "Told to picked", n: t.tell_minutes == null ? "–" : Math.round(t.tell_minutes) + " min",
          note: t.picks ? "middle value, " + n(t.picks, "pick") : "no pick after a tell" }] };
  }

  // why nothing moves, or null: a halt and a shut gate are the factory's own state, a silent watcher is a fault
  function status(d) {
    if (d.stopped === "halt") return { bad: false, text: "The factory is halted by the owner: no place moves, and nothing is measured until it resumes." };
    if (d.stopped === "gate") return { bad: false, text: "The usage gate is shut: no place moves, and nothing is measured until it opens." };
    if (d.stopped === "restart") return { bad: false, text: "The kit is starting the whole factory again: no place moves, and nothing is measured until it is up." };
    if (d.stopped === "resumed") return { bad: false, text: "The halt has ended: places move again from the watcher's next turn." };
    if (d.turning && d.behind) return { bad: true, text: "The watcher turns, but its record of the places has failed since " + clock(d, d.behind) + ": what stands here is from then." };
    return d.turning ? null : { bad: true, text: "The watcher has not turned in the last 10 minutes, so no extra place is open and nothing is matched to one." };
  }

  var api = { STATES: STATES, PAST_WORD: PAST_WORD, RANGES: RANGES, counts: counts, squareWord: squareWord, tally: tally, row: row,
    tradeHead: tradeHead, foldNote: foldNote, slots: slots, ruled: ruled, queue: queue, queueNote: queueNote, history: history,
    status: status, clock: clock, span: span };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else window.PlacesLogic = api;
})();
