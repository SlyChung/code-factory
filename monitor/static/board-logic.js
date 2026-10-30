// The Board screen (v11): pure functions over the GET /api/board document (collector/board_source.py).
// No DOM. Browser: window.BoardLogic; node: module.exports. The look is the 10-18 Projects screen's, for tasks.
(function () {
  "use strict";
  var DAY_MS = 86400000;
  var MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

  // A hold's kind -> its tone (the colour class) and kicker. The tones are the monitor's: amber needs the owner, red
  // is stuck, grey waits on someone else, purple moves.
  var KINDS = {
    you: { tone: "you", kicker: "WAITING ON YOU" },
    loop: { tone: "stuck", kicker: "LOOP" },
    stale: { tone: "stuck", kicker: "STALE AGENT" },
    agent: { tone: "other", kicker: "WAITING ON" },
    blocked: { tone: "other", kicker: "BLOCKED BY A TASK" }
  };
  var STATE_LABEL = { planned: "planned", open: "open", claimed: "claimed", held: "held", "proposed done": "proposed done", done: "done" };
  var RESULT_LABEL = { passing: "passing", failing: "failing", pending: "pending", "owner run": "waiting on your run", replaced: "replaced" };

  function pad(n) { return (n < 10 ? "0" : "") + n; }
  function dms(d) { return Date.UTC(+d.slice(0, 4), +d.slice(5, 7) - 1, +d.slice(8, 10)); }
  // "2026-10-30T12:00:00-04:00" -> "2026-10-30": the collector's own local date, never the browser's.
  function today(doc) { return doc && typeof doc.now === "string" ? doc.now.slice(0, 10) : null; }
  function days(since, day) {
    if (!since || !day) return null;
    return Math.max(0, Math.round((dms(day) - dms(since)) / DAY_MS));
  }
  function age(since, day) {
    var n = days(since, day);
    return n === null ? "" : n === 0 ? "today" : n + " d";
  }
  // "2026-11" -> "Nov 2026"; "2026-11-20" -> "20 Nov 2026"; "later" -> "later".
  function target(t) {
    if (!t) return "no target";
    if (t === "later") return "later";
    var m = MONTHS[+t.slice(5, 7) - 1] + " " + t.slice(0, 4);
    return t.length > 7 ? +t.slice(8, 10) + " " + m : m;
  }
  function pct(p) { return p === null || p === undefined ? "–" : Math.round(p * 100) + "%"; }
  function week(w) {
    if (w === null || w === undefined) return { text: "no figure for this week", tone: "muted" };
    var n = Math.round(w * 100);
    if (n === 0) return { text: "no change this week", tone: "muted" };
    return { text: (n > 0 ? "+" : "−") + Math.abs(n) + "% this week", tone: n > 0 ? "good" : "muted" };
  }

  // The sender of a letter, from its Mail id (its file name without .md: <date>-<sender>-...).
  function senderOf(mailId) {
    var m = /^\d{4}-\d\d-\d\d-([a-z0-9][a-z0-9_]*)-/.exec(mailId || "");
    return m ? m[1] : null;
  }

  // One hold box: {tone, kicker, text, sub, href}. subjectOf(mailId) -> the letter's subject as Mail shows it, or null.
  function holdBox(h, day, subjectOf) {
    var k = KINDS[h.kind] || KINDS.agent;
    var box = { tone: k.tone, kicker: k.kicker, text: "", sub: "", href: null };
    if (h.kind === "you" && h.source === "letter") {
      var subj = subjectOf ? subjectOf(h.mail_id) : null;
      box.text = subj || "A letter waiting for your reply";
      box.sub = (senderOf(h.mail_id) || "letter") + " · " + age(h.since, day);
      box.href = "#/mail/" + encodeURIComponent(h.mail_id);
    } else if (h.kind === "you" && h.source === "run") {
      box.text = h.text;
      box.sub = "run request · " + age(h.since, day);
    } else if (h.kind === "you" && h.source === "signoff") {
      var s = h.mail_id && subjectOf ? subjectOf(h.mail_id) : null;
      box.kicker = "READY FOR YOUR SIGN-OFF";
      box.text = s || "The phase is ready for your sign-off";
      box.sub = "sign-off";
      box.href = h.mail_id ? "#/mail/" + encodeURIComponent(h.mail_id) : null;
    } else if (h.kind === "loop") {
      box.text = "Waiting on each other: " + (h.agents || []).join(", ");
      box.sub = "loop";
      box.href = "#/mail";
    } else if (h.kind === "stale") {
      box.text = h.agent + " has gone quiet";
      box.sub = h.agent + " · stale";
    } else if (h.kind === "agent") {
      box.text = h.design ? "A letter waiting on a design session" : "A letter waiting on " + h.to;
      box.sub = (h.design ? "design session " : "") + h.to + " · " + age(h.since, day);
    } else if (h.kind === "blocked") {
      box.text = "Waits for " + h.task;
      box.sub = h.task;
      box.href = "#/board/" + encodeURIComponent(h.task);
    }
    return box;
  }

  // A task row's edge: its first hold's tone; red when broken after done; purple while it moves; plain otherwise.
  function rowTone(t) {
    if (t.broken && t.broken.length) return "stuck";
    if (t.holds && t.holds.length) return (KINDS[t.holds[0].kind] || KINDS.agent).tone;
    if (t.state === "claimed" || t.state === "proposed done") return "moving";
    return "plain";
  }

  // The bar's four segments in order, as fractions of the whole, with the held segment's tone (the goal's first hold).
  function segments(progress, firstHold) {
    var total = progress && progress.total ? progress.total : 0;
    var heldTone = firstHold ? (KINDS[firstHold.kind] || KINDS.agent).tone : "other";
    return [
      { key: "done", n: total ? progress.done : 0, cls: "seg-done" },
      { key: "in_progress", n: total ? progress.in_progress : 0, cls: "seg-prog" },
      { key: "held", n: total ? progress.held : 0, cls: "seg-held tone-" + heldTone },
      { key: "to_do", n: total ? progress.to_do : 0, cls: "seg-todo" }
    ].map(function (s) { return { key: s.key, n: s.n, cls: s.cls, frac: total ? s.n / total : 0 }; });
  }

  // "2 of 9 tasks done · 3 in progress · 2 held · 2 to do"
  function barLine(p) {
    if (!p || !p.total) return "no tasks yet";
    return p.done + " of " + p.total + (p.total === 1 ? " task" : " tasks") + " done · " + p.in_progress + " in progress · " +
      p.held + " held · " + p.to_do + " to do";
  }

  // The summary line's parts: [{text, tone}]. "phase 2 of 4 · 9 tasks · 2 waiting on you · 0 stuck · 3 waiting on others
  // · 2 moving", with "1 broken" in red when there is one.
  function summary(doc) {
    var s = doc.summary || {}, ph = doc.phase || {};
    var out = [{ text: ph.index ? "phase " + ph.index + " of " + ph.of : "no phase under way", tone: "plain" },
      { text: (s.tasks || 0) + ((s.tasks || 0) === 1 ? " task" : " tasks"), tone: "plain" },
      { text: (s.you || 0) + " waiting on you", tone: s.you ? "you" : "muted" },
      { text: (s.stuck || 0) + " stuck", tone: s.stuck ? "stuck" : "muted" },
      { text: (s.others || 0) + " waiting on others", tone: "plain" },
      { text: (s.moving || 0) + " moving", tone: s.moving ? "moving" : "muted" }];
    if (s.broken) out.push({ text: s.broken + " broken", tone: "stuck" });
    return out;
  }

  function resultLabel(r) {
    if (r.result === null || r.result === undefined) return "no record yet";
    if (r.result === "replaced") return "replaced by " + (r.replaced_by || []).join(", ");
    return RESULT_LABEL[r.result] || r.result;
  }
  function resultTone(r) {
    return r.result === "passing" ? "good" : r.result === "failing" ? "stuck" : r.result === "owner run" ? "you" : "muted";
  }

  function moving(doc) {
    return (doc.tasks || []).filter(function (t) { return !t.holds.length && (t.state === "claimed" || t.state === "proposed done"); });
  }

  var api = { KINDS: KINDS, STATE_LABEL: STATE_LABEL, today: today, days: days, age: age, target: target, pct: pct,
    week: week, senderOf: senderOf, holdBox: holdBox, rowTone: rowTone, segments: segments, barLine: barLine,
    summary: summary, resultLabel: resultLabel, resultTone: resultTone, moving: moving, pad: pad };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else window.BoardLogic = api;
})();
