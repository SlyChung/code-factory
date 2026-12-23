// V20 (H5): the owner's halt on the dashboard, its pure logic (browser window.HaltLogic, node module.exports). No DOM,
// no clock of its own: every time comes from the halt block the collector serves (collector/halt_source.py block():
// {halted, since, why, now, unknown, spans: [{from, to (null while open), why, now}], days: {day: minutes},
// interrupted}, times in the factory's zone) or from the caller's synced clock.
//
// Ruling 9: Health gives ONE reason nothing moves, in this rank: halted, then the usage gate shut, then the pace hold.
// The other two still show below it, smaller, so a resume under a shut gate is no surprise.
// What it says wakes nobody: the dashboard only reads.
(function () {
  "use strict";
  var DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  var MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

  function ms(iso) { var t = Date.parse(iso || ""); return isNaN(t) ? null : t; }
  // "Thu 10 Dec 07:00": the ISO time's own wall clock (the factory's zone, as served), never the browser's
  function when(iso) {
    var s = String(iso || "");
    if (!/^\d{4}-\d\d-\d\dT\d\d:\d\d/.test(s)) return null;
    var y = +s.slice(0, 4), m = +s.slice(5, 7), d = +s.slice(8, 10);
    return DAYS[new Date(Date.UTC(y, m - 1, d)).getUTCDay()] + " " + s.slice(8, 10) + " " + MONTHS[m - 1] + " " + s.slice(11, 16);
  }
  function hm(iso) { var s = String(iso || ""); return s.length >= 16 ? s.slice(11, 16) : "—"; }
  function halted(h) { return !!(h && h.halted); }

  // The halt's line, Health's top and Lanes: "Halted by the owner since Thu 10 Dec 07:00: <why>"; null when not halted.
  // Fail closed: a record that cannot be read is a halt whose start is unknown, and says so; the collector then serves
  // the record file's own time as its start, as the kit takes it (H-9), and the line says whose time it is.
  function line(h) {
    if (!halted(h)) return null;
    if (h.unknown && h.since && when(h.since))
      return "Halted by the owner since " + when(h.since) + " (its record file's own time): the halt record cannot be read";
    if (h.unknown || !h.since) return "Halted by the owner, since a time its record does not say: the halt record cannot be read";
    return "Halted by the owner since " + (when(h.since) || h.since) + (h.now ? ", at once (--now)" : "") +
      (h.why ? ": " + h.why : "");
  }

  // The usage gate as the work document serves it ({shut, state, used, threshold, limit}); null when it is open
  function gateText(g) {
    if (!g || !g.shut) return null;
    if (g.state === "missing" || g.state === "malformed" || typeof g.used !== "number")
      return "The usage gate is shut: its meter cannot be read";
    return "The usage gate is shut: the " + (g.limit || "weekly") + " limit at " + (Math.round(g.used * 10) / 10) +
      "% used, the threshold " + g.threshold + "%";
  }

  // Ruling 9. -> {main: {kind, text}, also: [{kind, text}], note} or null when nothing holds the factory still. note:
  // under a halt, what a resume would still meet.
  function reason(h, gate, pace) {
    var all = [];
    var hl = line(h);
    if (hl) all.push({ kind: "halt", text: hl });
    var gt = gateText(gate);
    if (gt) all.push({ kind: "gate", text: gt });
    if (pace && pace.holding && pace.words) all.push({ kind: "pace", text: "Pace: " + pace.words +
      (pace.read ? " \u00b7 " + pace.read : "") });              // v21.6 (K2): when the week was read, and by what
    if (!all.length) return null;
    var also = all.slice(1);
    return { main: all[0], also: also,
      note: hl && also.length ? "Below the halt, and still there after it: a resume under them moves nothing until they lift." : null };
  }

  // Ruling 6: each interrupted session, its order, and whether its repository has uncommitted changes; names and
  // counts only
  function interruptedLines(h) {
    var got = h && h.interrupted;
    if (!got) return [];
    if (got.unreadable) return ["The record of interrupted sessions cannot be read"];
    var out = (got.sessions || []).map(function (s) {
      var u = s.uncommitted || 0;
      return "Interrupted by the halt at " + hm(s.at) + ": " + s.agent + (s.order ? " on " + s.order : ", no order picked") + ", " +
        (u ? u + " uncommitted change" + (u === 1 ? "" : "s") + " in its repository" : "nothing uncommitted");
    });
    if (got.skipped) out.push(got.skipped + " more interrupted session" + (got.skipped === 1 ? "" : "s") + " could not be read");
    return out;
  }

  // H-8 of the halt review: who is still working past the halt's grace, as the watcher named them (the block's
  // `working`, from its own "halt working" entries); a turn under way runs to its end, nothing interrupts it
  function workingLines(h) {
    var w = halted(h) && h.working;
    if (!w || !w.agents || !w.agents.length) return [];
    return ["Still working past the halt's grace, named by the watcher at " + hm(w.at) + ": " + w.agents.join(", ") +
      ". Each turn runs to its end; nothing interrupts it."];
  }

  // The spans in epoch ms, oldest first; the open one runs to nowMs. [{from, to, why, now, open}]
  function spans(h, nowMs) {
    return ((h && h.spans) || []).map(function (s) {
      var a = ms(s.from), b = s.to === null || s.to === undefined ? nowMs : ms(s.to);
      return a === null || b === null || b <= a ? null : { from: a, to: b, why: s.why || null, now: !!s.now, open: s.to == null };
    }).filter(Boolean);
  }
  function overlap(h, a, b, nowMs) {
    var total = 0;
    spans(h, nowMs).forEach(function (s) { var lo = Math.max(a, s.from), hi = Math.min(b, s.to); if (hi > lo) total += hi - lo; });
    return total;
  }
  // The time from since to now that was not halted: the dashboard's clocks read elapsed time through this one function
  function waited(h, sinceMs, nowMs) { return Math.max(0, (nowMs - sinceMs) - overlap(h, sinceMs, nowMs, nowMs)); }
  function inside(h, t, nowMs) { return spans(h, nowMs).some(function (s) { return s.from <= t && t < s.to; }); }
  // An alarm the dashboard holds: the factory is halted now, or the alarm started inside a halted span
  function held(h, sinceMs, nowMs) { return halted(h) || (sinceMs !== null && sinceMs !== undefined && inside(h, sinceMs, nowMs)); }

  // A time axis's halted spans over [fromMs, toMs): [{left, width} in percent, title, open], as installs and phases are
  // marked; and the halts and resumes in it as events: [{kind: "halt" | "resume", pct, text, title}]
  function bands(h, fromMs, toMs, nowMs) {
    var span = toMs - fromMs;
    if (!(span > 0)) return [];
    return spans(h, nowMs).filter(function (s) { return s.to > fromMs && s.from < toMs; }).map(function (s) {
      var a = Math.max(s.from, fromMs), b = Math.min(s.to, toMs);
      return { left: (a - fromMs) / span * 100, width: (b - a) / span * 100, open: s.open,
        title: "halted by the owner " + (s.open ? "since " : "from ") + stamp(s.from, h) + (s.open ? "" : " to " + stamp(s.to, h)) +
          (s.why ? ": " + s.why : "") + "; nothing moved and no alarm fired" };
    });
  }
  function events(h, fromMs, toMs, nowMs) {
    var span = toMs - fromMs, out = [];
    if (!(span > 0)) return out;
    spans(h, nowMs).forEach(function (s) {
      if (s.from >= fromMs && s.from < toMs) out.push({ kind: "halt", pct: (s.from - fromMs) / span * 100, text: "halted",
        title: "halted by the owner at " + stamp(s.from, h) + (s.why ? ": " + s.why : "") });
      if (!s.open && s.to >= fromMs && s.to < toMs) out.push({ kind: "resume", pct: (s.to - fromMs) / span * 100, text: "resumed",
        title: "resumed by the owner at " + stamp(s.to, h) });
    });
    return out;
  }
  // a span's ends as the served strings say them (the factory's wall clock)
  function stamp(t, h) {
    var hit = null;
    ((h && h.spans) || []).forEach(function (s) {
      if (ms(s.from) === t) hit = s.from;
      else if (s.to && ms(s.to) === t) hit = s.to;
    });
    return hit ? when(hit) : new Date(t).toISOString().slice(0, 16).replace("T", " ") + " UTC";
  }

  // A day's minutes halted (the factory's day, as served), and the words for a daily axis
  function dayMinutes(h, day) { return (h && h.days && h.days[day]) || 0; }
  function minutesText(m) {
    if (!m) return null;
    var hr = Math.floor(m / 60), mn = m % 60;
    return "halted " + (hr ? hr + " h" + (mn ? " " + mn + " min" : "") : mn + " min");
  }

  // H-10 of the halt review: the one legend key for the halted hatch, and a day's share halted (its minutes over the
  // day's, at most all of it), as a daily column or a table's day hatches it: the hatch over that share alone
  var KEY = "halted by the owner";
  function share(h, day) { return Math.min(1, dayMinutes(h, day) / 1440); }
  function shareSize(h, day) {
    var s = share(h, day);
    return s ? (Math.round(s * 10000) / 100) + "% 100%" : null;
  }

  var api = { KEY: KEY, share: share, shareSize: shareSize, line: line, gateText: gateText, reason: reason, interruptedLines: interruptedLines, workingLines: workingLines, spans: spans,
    overlap: overlap, waited: waited, inside: inside, held: held, bands: bands, events: events, dayMinutes: dayMinutes,
    minutesText: minutesText, when: when };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else window.HaltLogic = api;
})();
