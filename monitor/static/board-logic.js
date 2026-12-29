// The Board screen (v11): pure functions over the GET /api/board document (collector/board_source.py).
// No DOM. Browser: window.BoardLogic; node: module.exports. The look is the 10-18 Projects screen's, for tasks.
(function () {
  "use strict";
  var DAY_MS = 86400000;
  var MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  var MONTH_NAMES = ["JANUARY", "FEBRUARY", "MARCH", "APRIL", "MAY", "JUNE", "JULY", "AUGUST", "SEPTEMBER", "OCTOBER", "NOVEMBER", "DECEMBER"];
  var DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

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

  // A letter hold's line: who sent it, its work order when its name carries one, its date and its age.
  function letterLine(h, day) {
    return "from " + (h.sender || "?") + (h.order ? " · " + h.order : "") + " · " + h.since + " · " + age(h.since, day);
  }

  // The sign-off banner's red line (the review of #2): the requirements broken after done in the phase on screen, so
  // the owner's biggest action never reads as all-clear. -> {text, href to the first one's task} or null.
  function bannerBreaks(goal) {
    var ids = (goal && goal.broken) || [];
    if (!ids.length) return null;
    var task = goal.broken_task;
    return { text: ids.length + (ids.length === 1 ? " requirement" : " requirements") + " broken in this phase: " + ids.join(", "),
      href: "#/board/" + encodeURIComponent(task) };
  }

  // One hold box: {tone, kicker, text, sub, href, letter?}. subjectOf(mailId) -> the letter's subject as Mail shows it, or null.
  function holdBox(h, day, subjectOf) {
    var k = KINDS[h.kind] || KINDS.agent;
    var box = { tone: k.tone, kicker: k.kicker, text: "", sub: "", href: null };
    if (h.kind === "you" && h.source === "letter") {
      // the owner, 18:42: every letter hold says which letter it is. The subject comes written out by the collector.
      box.text = h.subject || "(no subject)";
      box.sub = letterLine(h, day);
      box.letter = h.letter;
      box.href = "#/mail/" + encodeURIComponent(h.mail_id);
    } else if (h.kind === "you" && h.source === "run") {
      box.text = cut(h.text, CUT);                      // v17.11 (K7): cut as the panel's line is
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
      // a letter to an agent or a design session: Mail lists only the owner's mailbox, so its name, not a link
      box.text = h.subject || "(no subject)";
      box.sub = "to " + (h.design ? "design session " : "") + h.to + " · " + letterLine(h, day);
      box.letter = h.letter;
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

  // The bar's segments in order, as fractions of the whole. v16.6 (K1): stuck (the summary's stuck: a first hold on a
  // loop or a stale agent, whatever the task's state) is its own red segment; held is the held tasks not stuck, amber
  // when the goal's first hold is on you, grey otherwise, never red.
  function segments(progress, firstHold) {
    var total = progress && progress.total ? progress.total : 0;
    var heldTone = firstHold && firstHold.kind === "you" ? "you" : "other";
    return [
      { key: "done", n: total ? progress.done : 0, cls: "seg-done" },
      { key: "in_progress", n: total ? progress.in_progress : 0, cls: "seg-prog" },
      { key: "stuck", n: total ? progress.stuck || 0 : 0, cls: "seg-stuck tone-stuck" },
      { key: "held", n: total ? progress.held : 0, cls: "seg-held tone-" + heldTone },
      { key: "to_do", n: total ? progress.to_do : 0, cls: "seg-todo" }
    ].map(function (s) { return { key: s.key, n: s.n, cls: s.cls, frac: total ? s.n / total : 0 }; });
  }

  // "2 of 9 tasks done · 3 in progress · 2 held · 2 to do"; v16.6: "· 12 stuck" after in progress when there are any
  function barLine(p) {
    if (!p || !p.total) return "no tasks yet";
    return p.done + " of " + p.total + (p.total === 1 ? " task" : " tasks") + " done · " + p.in_progress + " in progress · " +
      (p.stuck ? p.stuck + " stuck · " : "") + p.held + " held · " + p.to_do + " to do";
  }

  // v16.6 (K1): the bar's key, one entry a segment, saying what each counts
  var LEGEND = [
    { key: "done", cls: "seg-done", text: "done" },
    { key: "in_progress", cls: "seg-prog", text: "in progress" },
    { key: "stuck", cls: "seg-stuck tone-stuck", text: "stuck: waiting on a stale agent or in a loop, whatever its state" },
    { key: "held", cls: "seg-held tone-you", text: "held, not stuck" },
    { key: "to_do", cls: "seg-todo", text: "to do" }];
  function legend() { return LEGEND.map(function (l) { return { key: l.key, cls: l.cls, text: l.text }; }); }
  function laneHref(agent) { return "#/lanes/" + encodeURIComponent(agent); }

  // The summary line's parts: [{text, tone, agents?}]. "phase 2 of 4 · 9 tasks · 2 waiting on you · 0 waiting on a stale
  // agent · 0 in a loop · 3 waiting on others · 2 moving", with "1 broken" in red when there is one. v16.6: the two kinds
  // of stuck apart, each with the agents it names (the page links them to their lanes).
  function summary(doc) {
    var s = doc.summary || {}, ph = doc.phase || {};
    var stale = s.stale !== undefined ? s.stale : (s.stuck || 0), loop = s.loop || 0;
    var out = [{ text: ph.index ? "phase " + ph.index + " of " + ph.of : "no phase under way", tone: "plain" },
      { text: (s.tasks || 0) + ((s.tasks || 0) === 1 ? " task" : " tasks"), tone: "plain" },
      { text: (s.you || 0) + " waiting on you", tone: s.you ? "you" : "muted" },
      { text: stale + " waiting on a stale agent", tone: stale ? "stuck" : "muted", agents: (s.stale_agents || []).slice() },
      { text: loop + " in a loop", tone: loop ? "stuck" : "muted", agents: (s.loop_agents || []).slice() },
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

  // ---------------------------------------------------------------- the run queue (W4)
  // The run console's visible() (bin/fleetruns.py), ported: every character that is not a newline or plain printable
  // ASCII is written as <U+XXXX NAME>, by code point (a character beyond the basic plane is one, not two halves).
  // names: {hex: name} from the collector (GET /api/runs/<id>), since a browser has no Unicode names; a character with
  // none is written <U+XXXX>, as the console writes one Python has no name for. -> [text, how many were written out].
  function visible(text, names) {
    var out = "", odd = 0;
    names = names || {};
    for (var i = 0; i < text.length; i++) {
      var cp = text.codePointAt(i);
      if (cp > 0xffff) i++;
      if (cp === 10 || (cp >= 32 && cp <= 126)) { out += String.fromCharCode(cp); continue; }
      odd++;
      var hex = cp.toString(16).toUpperCase();
      while (hex.length < 4) hex = "0" + hex;
      out += "<U+" + hex + (names[hex] ? " " + names[hex] : "") + ">";
    }
    return [out, odd];
  }

  // The sign-off banner's line (review of #2, item 7): what the inspector recorded for the phase's own requirements, in
  // the goal's conformance note. "3 of 3 requirements passing at abc1234" when every row was read at one commit.
  function signoffLine(goal) {
    var reqs = (goal && goal.requirements) || [];
    if (!reqs.length) return "no requirements of its own";
    var known = reqs.filter(function (r) { return r.result !== null && r.result !== undefined; });
    if (!known.length) return "no record from the inspector yet";
    var passing = reqs.filter(function (r) { return r.result === "passing"; }).length;
    var commits = {};
    known.forEach(function (r) { if (r.commit) commits[r.commit] = true; });
    var one = Object.keys(commits).length === 1 && known.length === reqs.length ? Object.keys(commits)[0] : null;
    return passing + " of " + reqs.length + " requirements passing" + (one ? " at " + one : "");
  }

  // A waiting request's row on the panel (its fields as the collector wrote them out).
  function requestRow(q, day) {
    var test = q.owner_test || q.output ? "owner-run test → " + q.output + (q.notify ? " · notify " + q.notify : "") : null;
    var r = { id: q.id, task: q.task, from: q.from, purpose: q.purpose, user: q.user, root: !!q.root, age: age(q.date, day), test: test };
    if (q.name) r.number = numberLabel(q);           // v16.5: the request's number, as it is said
    if (q.after) {                                     // v17.10 (K6): what it runs after, and what of that holds it
      r.after = "after " + q.after.join(", ");
      r.held = q.held && q.held.length ? "held: " + q.held.map(function (h) { return h.after + ", " + h.why; }).join("; ") : null;
    }
    return r;
  }
  // v17.10 (K6): the panel's head, held requests counted apart from waiting ones; as before when none is held.
  function queueHead(d) {
    var c = d.queue_counts, n = (d.queue || []).length;
    if (!c || !c.held) return "RUN REQUESTS WAITING · " + (c ? c.waiting : n);
    return "RUN REQUESTS WAITING · " + c.waiting + " · HELD · " + c.held;
  }
  // ---------------------------------------------------------------- v17.11 (K7): run requests in one line each
  var CUT = 60;                  // a request's purpose on its one line, cut at this many characters (one edit undoes)
  var HANDLED_HOURS = 24;        // a failed, denied or refused request stays on the panel this long
  function cut(s, n) { s = String(s || ""); return s.length > n ? s.slice(0, n - 1) + "\u2026" : s; }
  function nowSec(now) { var t = Date.parse(now || ""); return isNaN(t) ? null : t / 1000; }
  function agoText(t, now) {
    var n = nowSec(now);
    if (n === null || typeof t !== "number") return "";
    var h = Math.max(0, Math.floor((n - t) / 3600));
    return h >= 48 ? Math.floor(h / 24) + " d" : h + " h";
  }
  function isHeld(q) { return !!(q.held && q.held.length); }
  // "Run requests waiting · 4 (2 root) · oldest 3 h", and "· 1 held" when any is held (v17.10)
  function queueSummary(d) {
    var q = (d && d.queue) || [], root = q.filter(function (r) { return r.root; }).length;
    var held = q.filter(isHeld).length;
    var ts = q.map(function (r) { return r.t; }).filter(function (t) { return typeof t === "number"; });
    var oldest = ts.length ? Math.min.apply(null, ts) : null;
    return "Run requests waiting \u00b7 " + q.length + (root ? " (" + root + " root)" : "") +
      (oldest !== null ? " \u00b7 oldest " + agoText(oldest, d.now) : "") + (held ? " \u00b7 " + held + " held" : "");
  }
  // v18.5 (K1): a task built on a decision a design session has not yet confirmed
  function provisionalText(t) {
    var ds = (t && t.provisional) || [];
    return ds.length ? "ON A PROVISIONAL DECISION: " + ds.map(function (d) { return String(d).split(" ")[0]; }).join(", ") : null;
  }
  // v18.5 (K7): a task's (or a goal's) hours by what it waited on
  function timeText(x) {
    return x && x.time && x.time.text ? "TIME \u00b7 " + x.time.text : null;
  }
  // v18.5 (K6): a task carried from the goal before, shown under the goal that received it
  function carriedText(t) {
    return t && t.carried_from ? "CARRIED FROM " + t.carried_from : null;
  }
  // v18.4 (K1.7): one line a standing approval, the console's words in capitals' place
  function standingLines(d) {
    return ((d && d.standing) || []).map(function (r) {
      return "STANDING " + r.name + " \u00b7 today " + r.today + (typeof r.cap === "number" ? " of " + r.cap : "") +
        " \u00b7 in all " + r.total + " \u00b7 last " + (r.last || "never") + (r.suspended ? " \u00b7 SUSPENDED: " + r.suspended : "");
    });
  }
  // v18.4 (K11, A4): a line a week, a line a goal, a line a template, counts and times only
  function runNumberLines(d) {
    var n = d && d.run_numbers, out = [];
    if (!n) return out;
    function row(head, r) {
      return head + " \u00b7 filed " + r.filed + " \u00b7 clean " + r.clean + " \u00b7 failed " + r.failed + " \u00b7 denied " +
        r.denied + " \u00b7 refused at filing " + r.refused + " \u00b7 waited " + r.hours_waited + " h \u00b7 " + r.sittings +
        (r.sittings === 1 ? " sitting" : " sittings") + (r.per_sitting !== null && r.per_sitting !== undefined ? ", " +
        r.per_sitting + " a sitting" : "") + " \u00b7 by standing approval " + r.standing + " \u00b7 by rerun window " + r.rerun;
    }
    Object.keys(n.weeks || {}).sort().forEach(function (k) { out.push(row("WEEK " + k, n.weeks[k])); });
    Object.keys(n.goals || {}).sort().forEach(function (k) { out.push(row("GOAL " + k, n.goals[k])); });
    Object.keys(n.templates || {}).sort().forEach(function (k) {
      var t = n.templates[k], why = Object.keys(t.refused || {}).sort().map(function (b) { return b + " " + t.refused[b]; });
      out.push("TEMPLATE " + k + " \u00b7 runs " + t.runs + " \u00b7 suspended " + t.suspensions +
        (why.length ? " \u00b7 refused: " + why.join(", ") : ""));
    });
    return out;
  }
  // v18.4 (K10): "NEEDS YOU · 6 waiting · 1 over 4 h" at the crossing the owner's notice command is run at; null else
  function queueBadge(d) {
    var n = d && d.queue_notice;
    if (!n || !n.due) return null;
    return "NEEDS YOU \u00b7 " + n.waiting + " waiting" + (n.over ? " \u00b7 " + n.over + " over " + n.hours + " h" : "");
  }
  // One request's line: its number, task, requester, ROOT or the user, its age, the purpose cut at CUT; held or after.
  function requestLine(q, now) {
    var r = requestRow(q, String(now || "").slice(0, 10));
    return { id: q.id, number: r.number || q.id, task: q.task, from: q.from, who: q.root ? "ROOT" : "as " + q.user,
      age: typeof q.t === "number" ? agoText(q.t, now) : r.age, purpose: cut(q.purpose, CUT), whole: q.purpose,
      held: r.held || null, after: r.after || null, test: r.test, holds: holdsText(q.holds) };
  }
  // v18.4 (K9): "holds 2 tasks · 3 requests", once a request holds up more than its own task (the console's words)
  function holdsText(h) {
    if (!h || (!h.requests && h.tasks <= 1)) return null;
    return "holds " + h.tasks + " task" + (h.tasks === 1 ? "" : "s") + " \u00b7 " + h.requests + " request" +
      (h.requests === 1 ? "" : "s");
  }
  function labelOf(q) { return q.name || q.id; }
  // Requests in one batch (never `fix`, whose requests stand alone) or joined by after: are one row, in run order:
  // [{kind: single | batch | sequence, title, members}]. A sequence wholly in one batch stays that batch's row.
  function queueGroups(queue) {
    var q = queue || [], parent = q.map(function (_, i) { return i; }), at = {};
    q.forEach(function (r, i) { at[labelOf(r)] = i; at[r.id] = i; });
    function find(i) { while (parent[i] !== i) i = parent[i] = parent[parent[i]]; return i; }
    function join(a, b) { a = find(a); b = find(b); if (a !== b) parent[Math.max(a, b)] = Math.min(a, b); }
    var byBatch = {}, linked = {};
    q.forEach(function (r, i) {
      if (r.batch && r.batch !== "fix") { if (byBatch[r.batch] !== undefined) join(byBatch[r.batch], i); else byBatch[r.batch] = i; }
      (r.after || []).forEach(function (a) { if (at[a] !== undefined && at[a] !== i) { join(at[a], i); linked[i] = true; } });
    });
    var groups = [], seen = {};
    q.forEach(function (_, i) {
      var root = find(i);
      if (seen[root] !== undefined) return;
      seen[root] = groups.length;
      groups.push(q.map(function (_, j) { return j; }).filter(function (j) { return find(j) === root; }));
    });
    return groups.map(function (idx) {
      if (idx.length === 1) return { kind: "single", title: null, members: [q[idx[0]]] };
      // run order: a member after another comes later; else the queue's order
      var left = idx.slice(), order = [];
      while (left.length) {
        var next = left.filter(function (i) {
          return !(q[i].after || []).some(function (a) { return at[a] !== undefined && left.indexOf(at[a]) !== -1 && at[a] !== i; });
        })[0];
        if (next === undefined) next = left[0];             // a loop the console refuses: the queue's order
        order.push(next);
        left.splice(left.indexOf(next), 1);
      }
      var members = order.map(function (i) { return q[i]; });
      var batches = {};
      members.forEach(function (m) { batches[m.batch || ""] = true; });
      var one = Object.keys(batches);
      if (one.length === 1 && one[0] && one[0] !== "fix")
        return { kind: "batch", title: "BATCH " + one[0] + " \u00b7 " + members.length, members: members };
      return { kind: "sequence", title: "SEQUENCE " + members.map(labelOf).join(" \u2192 "), members: members };
    });
  }
  // Handled requests leave the top: the panel keeps those that failed, were denied or were refused in the last
  // HANDLED_HOURS; the rest are a count, the full list at the foot of the Board.
  function handledTop(handled, now) {
    var list = handled || [], n = nowSec(now), lo = n === null ? -Infinity : n - HANDLED_HOURS * 3600;
    var shown = list.filter(function (h) {
      return !/^ran, exit 0$/.test(h.verdict || "") && typeof h.t === "number" && h.t >= lo;
    });
    var more = list.length - shown.length;
    return { shown: shown, more: more > 0 ? more + " more handled this week" : null };
  }
  // v16.5: a request's name (p1-t4-run57) once the owner's readers have numbered it, "" until then.
  function numberLabel(x) { return (x && x.name) || ""; }

  // ---------------------------------------------------------------- the Roadmap screen (GET /api/roadmap)
  // "2026-09-28" -> "Mon 28 Sep"; "2026-09" -> "SEPTEMBER 2026" (a month header).
  function dayLabel(d) { var x = new Date(dms(d)); return DAYS[x.getUTCDay()] + " " + pad(x.getUTCDate()) + " " + MONTHS[x.getUTCMonth()]; }
  function monthHeader(d) { return MONTH_NAMES[+d.slice(5, 7) - 1] + " " + d.slice(0, 4); }

  // The three status toggles' counts: {accomplished, current, planned}.
  function placeCounts(doc) {
    var n = { accomplished: 0, current: 0, planned: 0 };
    (doc.goals || []).forEach(function (g) { n[g.place] = (n[g.place] || 0) + 1; });
    return n;
  }

  // v2.0.0 (K6): a kit release is vN.N.N, ordered by part: v2.0.0 < v2.0.1 < v2.1.0 < v2.10.0 (bin/fleetkit.py's number()).
  // A name that is no release sorts first.
  function releaseOrder(a, b) {
    var num = function (s) {
      var m = /^v(0|[1-9][0-9]{0,3})\.(0|[1-9][0-9]{0,3})\.(0|[1-9][0-9]{0,3})$/.exec(s || "");
      return m ? [+m[1], +m[2], +m[3]] : [-1];
    };
    var x = num(a), y = num(b);
    for (var i = 0; i < Math.max(x.length, y.length); i++) {
      if (i >= x.length) return -1;
      if (i >= y.length) return 1;
      if (x[i] !== y[i]) return x[i] - y[i];
    }
    return 0;
  }

  // v15 (K7): a planned or working goal's estimate, as the card reads it; none once accomplished
  function kfmt(n) {
    var a = Math.abs(n), t = function (s) { return s.indexOf(".") === -1 ? s : s.replace(/0+$/, "").replace(/\.$/, ""); };
    return a >= 1e6 ? t((n / 1e6).toFixed(2)) + "M" : a >= 1e3 ? t((n / 1e3).toFixed(1)) + "k" : String(Math.round(n));
  }
  var NO_FIGURE = "no figure yet (no requirement proven since the ledger began)";
  function estimateText(g) {
    var e = g && g.estimate;
    if (!e || g.place === "accomplished") return null;
    // v16.6 (K1): no rate, no estimate: never a product with 0
    if (e.text && /^no figure yet/.test(e.text)) return "estimate: " + e.text;
    if (!e.text && !e.per_req) return "estimate: " + NO_FIGURE;
    if (e.text) return "estimate \u00b7 " + e.text;
    var head = g.place === "current" ? "estimate for the " + e.n + " requirements left \u00b7 " + e.n
      : "estimate \u00b7 " + e.n + (e.n === 1 ? " requirement" : " requirements");
    var share = e.share_pct == null ? "" : " \u00b7 " + String(Number(e.share_pct.toPrecision(2))) + "% of a week";
    var weeks = e.weeks == null ? "" : " \u00b7 " + String(Number(e.weeks.toPrecision(2))) + " weeks at the recent rate";
    return head + " \u00d7 " + kfmt(e.per_req) + " = " + kfmt(e.tokens) + " (" + kfmt(e.range[0]) + "\u2013" + kfmt(e.range[1]) + ")" +
      share + weeks;
  }
  // v17.1 (K1): a goal's design gaps, from its Questions/<goal>/ notes: found in build per requirement, and in review.
  // Accomplished, it is the goal's design score, frozen. The hover lists the kinds, largest first. -> {text, title} or null.
  function designText(g) {
    var d = g && g.design;
    if (!d || (!d.build && !d.review && g.place === "planned")) return null;
    var extra = [];
    if (d.per_req !== null && d.per_req !== undefined) extra.push("per requirement: " + d.per_req.toFixed(2));
    if (d.backfilled) extra.push(d.backfilled + " backfilled");
    var text = (d.frozen ? "design score: gaps" : "design gaps") + " found in build: " + d.build +
      (extra.length ? " (" + extra.join(", ") + ")" : "") + " \u00b7 found in review: " + d.review;
    function kinds(list) { return list && list.length ? list.map(function (k) { return k[0] + " " + k[1]; }).join(" \u00b7 ") : "none"; }
    var title = "found in build: " + kinds(d.kinds) + "\nfound in review: " + kinds(d.review_kinds);
    if (d.late) title += "\n" + d.late + " filed after it was accomplished, not counted";
    return { text: text, title: title, href: "#/design?goal=" + encodeURIComponent(g.id) };   // v17.2: the Design screen
  }
  // v17.6 (K4): what waits on the owner: the goal's open owner steps ("waiting on you: N", each on hover) and the
  // requirements waiting on their run, counted apart (never as passing). null when nothing waits.
  function ownerText(g) {
    var steps = (g && g.owner_steps) || [], waiting = (g && g.waiting) || [], text = [], title = [];
    if (steps.length) {
      text.push("waiting on you: " + steps.length);
      steps.forEach(function (s) { title.push(s.what + " (" + s.id + ")"); });
    }
    if (waiting.length) {
      text.push(waiting.length + (waiting.length === 1 ? " requirement" : " requirements") + " waiting on your run");
      title.push("waiting on your run: " + waiting.join(", "));
    }
    return text.length ? { text: text.join(" \u00b7 "), title: title.join("\n") } : null;
  }
  // v14.2 (K2): "PHASE i OF n". When the current goal has a phase:, i is it and n the highest phase: on the line (as
  // written); else i is its place on the line and n the number of goals, as before. The collector's phase_of says the same.
  function phaseKey(p) {                       // 8, 8b, 9, 10 (hooks/names.py, phase_key)
    var m = /^([0-9]+)([a-z]?)$/.exec(String(p)) || [0, 0, ""];
    return Number(m[1]) * 100 + (m[2] ? m[2].charCodeAt(0) - 96 : 0);
  }
  function phaseOf(goals, ph) {
    if (!ph.phase) return { index: goals.indexOf(ph) + 1, of: goals.length };
    var top = ph.phase;
    goals.forEach(function (g) { if (g.phase && phaseKey(g.phase) > phaseKey(top)) top = g.phase; });
    return { index: ph.phase, of: top };
  }
  // A Roadmap card's heading: with phase:, "PHASE <n>" before the title and the ID small beside it; without, as before.
  function cardHead(g) {
    return { phase: g.phase ? "PHASE " + g.phase : null, title: g.title, id: g.id };
  }

  // The spine, oldest at the top, as a list of items:
  //   {type: "month", text}                 a month header among the accomplished
  //   {type: "goal", goal, place, date: [main, sub], marker: {kind, fill, tone}}
  //   {type: "upgrade", up, date: [main, ""]} a factory upgrade, by its day, among the accomplished
  //   {type: "now", main, text}               the purple Now line, always drawn
  //   {type: "empty", text}                   nothing shown under Now
  // show: {accomplished, current, planned} booleans (the toggles). Upgrades show with the accomplished.
  // v15.3 (K2): a badge's hover, the release installed and the point releases its walk carried
  function upTitle(u) {
    var c = u.carried || [];
    return u.short + " " + (u.name || u.short) + (c.length ? ", carrying " +
      c.map(function (x) { return x.release + " " + x.title; }).join("; ") : "");
  }

  function spine(doc, show) {
    show = show || { accomplished: true, current: true, planned: true };
    var day = today(doc), out = [], goals = doc.goals || [];
    if (show.accomplished) {
      var past = goals.filter(function (g) { return g.place === "accomplished"; }).map(function (g) { return { at: g.accomplished, goal: g }; })
        .concat((doc.upgrades || []).map(function (u) { return { at: u.d, up: u }; }));
      past.sort(function (a, b) {
        if (!a.at !== !b.at) return a.at ? -1 : 1;           // no date last
        if (a.at !== b.at) return a.at < b.at ? -1 : 1;
        if (a.up && b.up) return releaseOrder(a.up.short, b.up.short);   // one day's releases in release order (v14.2)
        return (a.up ? 1 : 0) - (b.up ? 1 : 0);
      });
      var month = null;
      past.forEach(function (p) {
        var m = p.at ? monthHeader(p.at) : "DATE UNKNOWN";
        if (m !== month) { out.push({ type: "month", text: m }); month = m; }
        if (p.up) out.push({ type: "upgrade", up: p.up, date: [dayLabel(p.up.d), ""], title: upTitle(p.up) });
        else out.push({ type: "goal", goal: p.goal, place: "accomplished", date: [p.at ? dayLabel(p.at) : "no date", "signed off"],
          marker: { kind: "filled", fill: 1, tone: "moving" } });
      });
    }
    var ph = doc.goals && doc.goals.filter(function (g) { return g.place === "current"; })[0];
    var at = ph ? phaseOf(goals, ph) : null;
    out.push({ type: "now", main: day ? dayLabel(day) : "", text: ph ? "NOW · PHASE " + at.index + " OF " + at.of : "NOW · NO PHASE UNDER WAY" });
    if (show.current && ph) {
      var tone = ph.signoff ? "you" : ph.first_hold ? (KINDS[ph.first_hold.kind] || KINDS.agent).tone : "moving";
      var n = days(ph.started, day);
      out.push({ type: "goal", goal: ph, place: "current", date: [ph.started ? "since " + dayLabel(ph.started) : "not started",
        n === null ? "" : n + (n === 1 ? " day" : " days")],
        marker: { kind: "fill", fill: ph.progress && ph.progress.pct !== null ? ph.progress.pct : 0, tone: tone } });
    } else {
      out.push({ type: "empty", text: ph ? "The current phase is hidden." : "Nothing in progress." });
    }
    if (show.planned) {
      goals.filter(function (g) { return g.place === "planned"; }).forEach(function (g) {
        out.push({ type: "goal", goal: g, place: "planned", date: [target(g.target), "target"], marker: { kind: "dashed", fill: 0, tone: "muted" } });
      });
    }
    return out;
  }

  // v18.2 (K4): an order's line on the Board: its number, its stage and whom it waits on, from the kit's record
  function orderLine(o) {
    return [o.order, o.stage, o.waits_on ? "waits on " + o.waits_on : null].filter(Boolean).join(" · ");
  }

  function orderLines(t) {
    return t.stages ? t.stages.map(orderLine) : (t.orders || []).slice();
  }

  var api = { provisionalText: provisionalText, timeText: timeText, carriedText: carriedText, orderLine: orderLine, orderLines: orderLines, KINDS: KINDS, bannerBreaks: bannerBreaks, letterLine: letterLine, visible: visible, requestRow: requestRow, queueSummary: queueSummary, queueBadge: queueBadge, standingLines: standingLines, runNumberLines: runNumberLines, requestLine: requestLine, queueGroups: queueGroups, handledTop: handledTop, cut: cut, CUT: CUT, HANDLED_HOURS: HANDLED_HOURS, queueHead: queueHead, numberLabel: numberLabel, signoffLine: signoffLine, dayLabel: dayLabel, monthHeader: monthHeader, placeCounts: placeCounts, spine: spine, cardHead: cardHead, phaseOf: phaseOf, estimateText: estimateText, designText: designText, ownerText: ownerText, legend: legend, laneHref: laneHref, NO_FIGURE: NO_FIGURE, STATE_LABEL: STATE_LABEL, today: today, days: days, age: age, target: target, pct: pct,
    week: week, senderOf: senderOf, holdBox: holdBox, rowTone: rowTone, segments: segments, barLine: barLine,
    summary: summary, resultLabel: resultLabel, resultTone: resultTone, moving: moving, pad: pad };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else window.BoardLogic = api;
})();
