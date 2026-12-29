// The Board screen (v11). Reads GET /api/board and draws the current phase: its goal, its bar, and its tasks in rank
// order with what holds each one. v19.5 (K2): it reads GET /api/work too, and draws three views by a switch, By goal,
// By agent and Unplanned, all from that one document (static/work-logic.js); the run requests, the sign-off banner,
// the handled list and the sources stay where they were. With no record to read it draws the v11 rows as before. createElement only (no markup strings). A reading screen: nothing animates. app.js
// calls FleetBoard.show(ctx, id) when the view opens (id: a task to open, from #/board/<id>) and FleetBoard.tick(ctx)
// once a second while it is shown; ctx.subjectOf(mailId) gives a letter's subject as Mail shows it.
(function () {
  "use strict";
  var B = window.BoardLogic;
  var W = window.WorkLogic;
  var VIEW_KEY = "fleet.boardView";
  function remembered() { try { return localStorage.getItem(VIEW_KEY); } catch (e) { return null; } }
  function remember(v) { try { localStorage.setItem(VIEW_KEY, v); } catch (e) { /* storage unavailable */ } }
  var RELOAD_MS = 60000;          // the collector rebuilds the board at most every 10 s; the page reads it each minute

  function el(tag, cls, text) { var n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; }
  function append(p, kids) { kids.forEach(function (k) { if (k) p.appendChild(typeof k === "string" ? document.createTextNode(k) : k); }); return p; }
  function clear(n) { while (n.children.length) n.removeChild(n.children[n.children.length - 1]); n.textContent = ""; }
  function link(href, cls, text) { var a = el("a", cls, text); a.setAttribute("href", href); return a; }

  var S = { qOpen: false, gOpen: {}, doc: null, state: "idle", error: null, readAt: null, seq: 0, open: {}, fresh: true, want: null, ctx: null,
    answers: null, drafts: {}, notes: {}, sending: {}, held: false, runs: {}, work: null, workState: "idle", workError: null, workSeq: 0, view: null, linkView: null };   // runs: request id -> {state: "loading" | "ok" | "fail", doc, error}: the requests opened on the panel

  // ---------------------------------------------------------------- data
  // v19.5 (K2): the one document of work the three views read
  function fetchWork() {
    var seq = ++S.workSeq;
    if (!S.work) S.workState = "loading";
    fetch("/api/work", { cache: "no-store" }).then(function (r) {
      return r.json().then(function (j) { return j; }, function () { return null; }).then(function (j) {
        if (!r.ok) throw new Error((j && j.error) || "status " + r.status);
        return j;
      });
    }).then(function (w) {
      if (seq !== S.workSeq) return;
      if (!w || !Array.isArray(w.phases) || !Array.isArray(w.orders)) throw new Error("bad work document");
      S.work = w; S.workState = "ok"; S.workError = null;
      render();
    }).catch(function (e) {
      if (seq !== S.workSeq) return;
      S.workState = "fail"; S.workError = (e && e.message) || "unavailable";
      render();
    });
  }

  // v2.0.0 (part 5, K3): what waits for his answer. His unsent words are kept through a refresh, and through a new sign-in in
  // this tab (sessionStorage); a page he is typing on is not drawn again under him.
  var DRAFTS = "fleet.answers";
  function keepDrafts() { try { sessionStorage.setItem(DRAFTS, JSON.stringify(S.drafts)); } catch (e) { /* storage unavailable */ } }
  try { S.drafts = JSON.parse(sessionStorage.getItem(DRAFTS)) || {}; } catch (e) { S.drafts = {}; }

  // an item that left the list, or was raised to him again, takes his words and what was said of them with it
  function forget(a) {
    var since = {};
    a.items.forEach(function (it) { since[it.kind + ":" + it.id] = it.since || 0; });
    Object.keys(S.notes).forEach(function (k) {
      var said = S.notes[k];
      if (S.sending[k]) return;
      var first = said.fresh, lost = said.unknown;     // the first read after the send
      said.fresh = said.unknown = false;
      if (lost) {
        said.text = W.answerFound(said.since === since[k], said.words);
        if (!(k in since)) said.bad = false;
      }
      if (first && said.bad && k in since && said.since !== since[k]) {      // raised to him again meanwhile: told on its new card
        if (!lost) said.text += " You wrote: " + said.words;
        said.since = since[k];
      }
    });
    Object.keys(S.drafts).forEach(function (k) { if (!S.sending[k] && S.drafts[k].since !== since[k]) delete S.drafts[k]; });
    Object.keys(S.notes).forEach(function (k) { if (k in since && !S.sending[k] && S.notes[k].since !== since[k]) delete S.notes[k]; });
    keepDrafts();
  }

  function fetchAnswers() {
    var seq = S.answersSeq = (S.answersSeq || 0) + 1;
    fetch("/api/answers", { cache: "no-store" }).then(function (r) {
      return r.ok ? r.json() : r.json().then(function (j) { throw new Error((j && j.error) || "HTTP " + r.status); }, function () { throw new Error("HTTP " + r.status); });
    }).then(function (a) {
      if (seq !== S.answersSeq || !a || !Array.isArray(a.items)) return;         // an older read, back late
      S.answers = a;
      S.answersError = null;
      forget(a);
      render();
    }).catch(function (e) { if (seq !== S.answersSeq) return; S.answersError = (e && e.message) || "no connection"; render(); });     // the last list stays, said to be old
  }

  function sendAnswer(it, text) {
    if (S.sending[it.key] || !text.trim()) return;
    var req = W.answerRequest(it, text);
    S.sending[it.key] = true;
    S.notes[it.key] = { text: "Sending\u2026", bad: false, since: it.since };
    render(it.key);
    fetch(req.url, { method: req.method, headers: { "Content-Type": "application/json" }, body: req.body })
      .then(function (r) { return r.json().then(function (j) { return { s: r.status, j: j }; }, function () { return { s: r.status, j: null }; }); })
      .then(function (res) {
        var got = W.answerResult(res.s, res.j);
        got.since = it.since;
        got.words = text;
        got.fresh = true;
        S.notes[it.key] = got;
        if (got.settled) { delete S.drafts[it.key]; keepDrafts(); }
      }, function () { S.notes[it.key] = Object.assign(W.answerResult(0, null), { since: it.since, words: text, fresh: true }); })
      .then(function () { S.sending[it.key] = false; render(it.key); fetchAnswers(); fetchWork(); });
  }

  // the answer card he is in: his cursor, or the button he tabbed to; the page under it is not drawn again meanwhile
  function cardInHand() {
    for (var n = document.activeElement; n; n = n.parentNode) if (n.answerKey) return n.answerKey;
    return null;
  }
  function settle() { window.setTimeout(function () { if (S.held && !S.pressed) render(); }, 200); }     // after a click lands
  ["pointerup", "pointercancel"].forEach(function (t) { window.addEventListener(t, function () { if (S.pressed) { S.pressed = false; settle(); } }); });

  function answersPanel(doc) {
    var v = W.answersView(doc), here = {};
    v.items.forEach(function (it) { here[it.key] = true; });
    var gone = Object.keys(S.notes).filter(function (k) { return !here[k]; });
    if (!v.items.length && !gone.length && !S.answersError) return null;
    var n = el("section", "wk-you wk-ask" + (v.items.length ? " some" : ""));
    n.setAttribute("aria-label", "Questions for you");
    n.appendChild(el("h3", "wk-th", v.title));
    if (S.answersError) n.appendChild(el("p", "bd-note bad", "Questions could not be read: " + S.answersError + (S.answers ? ". These are from the last read." : "")));
    if (v.off) n.appendChild(el("p", "bd-note", v.off));
    gone.forEach(function (k) {                    // answered, or settled elsewhere: said until the next visit
      n.appendChild(el("p", "bd-note" + (S.notes[k].bad ? " bad" : ""), k.slice(k.indexOf(":") + 1) + ": " + S.notes[k].text));
    });
    v.items.forEach(function (it) { n.appendChild(answerCard(it, v)); });
    return n;
  }

  function answerCard(it, v) {
    var card = el("article", "wk-q");
    card.setAttribute("aria-label", it.id);
    append(card, [append(el("p", "wk-q-h"), [el("span", "bd-id", it.id), " \u00b7 " + it.head + (it.age ? " \u00b7 " + it.age : "")]),
      el("p", "wk-q-t", it.text), it.why ? el("p", "bd-note", it.why) : null, el("p", "bd-note", it.holds)]);
    if (!v.enabled) return append(card, [el("code", "wk-act", it.hand)]);
    var busy = !!S.sending[it.key];
    var box = el("textarea", "reply-body wk-q-own");
    box.value = S.drafts[it.key] && S.drafts[it.key].since === it.since ? S.drafts[it.key].text : "";     // words for this raising alone
    box.maxLength = v.max;
    box.setAttribute("aria-label", "Your answer to " + it.id);
    box.setAttribute("placeholder", it.choices.length ? "Pick one above, or write your own" : "Your answer");
    var send = el("button", "wk-q-send", busy ? "Sending\u2026" : "Send this answer");
    send.type = "button";
    send.disabled = busy || !box.value.trim();
    var picks = el("div", "wk-q-picks");
    it.choices.forEach(function (c) {
      var b = el("button", "wk-q-pick", c.text + (c.mark ? " (" + c.mark + ")" : ""));
      b.type = "button";
      b.disabled = busy;
      b.addEventListener("click", function () { box.value = c.text; S.drafts[it.key] = { text: c.text, since: it.since }; keepDrafts(); send.disabled = false; });
      picks.appendChild(b);
    });
    box.addEventListener("input", function () { S.drafts[it.key] = { text: box.value, since: it.since }; keepDrafts(); send.disabled = !box.value.trim(); });
    card.answerKey = it.key;
    card.addEventListener("focusout", settle);
    card.addEventListener("pointerdown", function (e) { if (!e || !e.button) S.pressed = true; });
    send.addEventListener("click", function () { sendAnswer(it, box.value); });
    append(card, [it.choices.length ? picks : null, box, append(el("div", "reply-row"), [send,
      S.notes[it.key] ? el("span", "note" + (S.notes[it.key].bad ? " bad" : ""), S.notes[it.key].text) : null])]);
    return card;
  }

  function fetchDoc() {
    if (typeof fetch !== "function") return;
    if (W) fetchAnswers();
    if (W) fetchWork();
    var seq = ++S.seq;
    S.readAt = S.ctx ? S.ctx.mono() : 0;
    if (!S.doc) S.state = "loading";
    fetch("/api/board", { cache: "no-store" }).then(function (r) {
      return r.json().then(function (j) { return j; }, function () { return null; }).then(function (j) {
        if (!r.ok) throw new Error((j && j.error) || "status " + r.status);
        return j;
      });
    }).then(function (d) {
      if (seq !== S.seq) return;
      if (!d || !Array.isArray(d.tasks)) throw new Error("bad board document");
      S.doc = d; S.state = "ok"; S.error = null;
      if (S.ctx && d.snapshot) S.ctx.latest = d.snapshot;     // v16.6: the newest build either screen has heard of
      if (S.fresh && d.tasks.length && !S.want) S.open[d.tasks[0].id] = true;   // a fresh visit opens the first row
      S.fresh = false;
      render();
    }).catch(function (e) {
      if (seq !== S.seq) return;
      S.state = "fail"; S.error = (e && e.message) || "unavailable";
      render();
    });
    render();
  }

  // v16.6 (K1): this screen's copy is older than the build the Board, the Roadmap or the collector's event last named
  function behind(ctx) { return !!(S.doc && ctx && ctx.latest && S.doc.snapshot !== ctx.latest); }

  function body() { return document.getElementById("body-board"); }
  function viewShown() { var v = document.getElementById("view-board"); return !!v && !v.hidden; }
  function subjectOf(id) { return S.ctx && S.ctx.subjectOf ? S.ctx.subjectOf(id) : null; }

  // ---------------------------------------------------------------- drawing
  function render(sent) {                    // sent: the card whose answer went, drawn though he is still in it
    var b = body();
    if (!b) return;
    var held = cardInHand();
    if (S.pressed || (held && held !== sent)) { S.held = true; return; }     // a button pressed is not always focused (Safari)
    S.held = false;
    clear(b);
    if (S.state === "fail" && !S.doc && !S.work) { b.appendChild(el("p", "bd-note bad", "Board unavailable: " + S.error)); return; }
    if (!S.doc && !S.work) { b.appendChild(el("p", "bd-note", "Reading the board…")); return; }
    var d = S.doc || { tasks: [], sources: {} }, day = B.today(d);
    var wrap = el("div", "bd");
    var views = !!(S.work && W);
    if (!views) wrap.appendChild(bar(d));
    if (d.goal && d.goal.signoff) wrap.appendChild(banner(d.goal, day));
    if (views) wrap.appendChild(ownerPanel(S.work));         // the review of #47 (screens 6): what needs you, first
    var asked = W && (S.answers || S.answersError) ? answersPanel(S.answers) : null;       // v2.0.0 (part 5, K3)
    if (asked) wrap.appendChild(asked);
    if (d.queue && d.queue.length) wrap.appendChild(queuePanel(d, day));
    if (views) {
      wrap.appendChild(workViews(S.work));
    } else {
      if (W && S.workState === "fail") wrap.appendChild(el("p", "bd-note", "The board's record could not be read (" + S.workError +
        "): the tasks below are the vault's notes, as before v19.5."));
      if (d.goal) wrap.appendChild(goalCard(d.goal, day));
      else wrap.appendChild(el("p", "bd-note", "No phase is under way: every goal is accomplished or still planned."));
    }
    if (!views && d.tasks.length) {
      wrap.appendChild(append(el("div", "bd-head"), [el("span", null, "Task"), el("span", null, "State"),
        el("span", null, "What's holding it up"), el("span", null, "Work orders")]));
      var rows = el("div", "bd-rows");
      d.tasks.forEach(function (t) { rows.appendChild(row(t, day)); });
      wrap.appendChild(rows);
    }
    if (d.broken_elsewhere && d.broken_elsewhere.length) wrap.appendChild(olderBreaks(d.broken_elsewhere));
    if (d.handled && d.handled.length) wrap.appendChild(handledList(d.handled));      // v17.11 (K7): always at the foot
    var numbers = B.runNumberLines(d);                   // v18.4 (K11, A4): whether fewer trips worked, under the handled
    if (numbers.length) {
      var box = el("div", "rq-handled rq-numbers");
      box.appendChild(el("p", "rq-hk", "Run requests: the numbers"));
      numbers.forEach(function (t) { box.appendChild(el("p", "rq-after", t)); });
      wrap.appendChild(box);
    }
    if (S.doc) wrap.appendChild(sources(d));
    var kn = window.FleetLogic ? window.FleetLogic.keptNote(S.doc || S.work) : "";
    if (kn) wrap.appendChild(el("p", "bd-note", kn));
    if (S.state === "fail") wrap.appendChild(el("p", "bd-note bad", "Refresh failed: " + S.error + " (showing the last board read)"));
    b.appendChild(wrap);
    // the review of #47 (screens 7): a task asked for by the hash waits for the record's view, which draws its row; the
    // second review (screens 3): and for /api/board's part, which draws below it and moves it, then for the layout
    if (S.want && !(W && !S.work && (S.workState === "loading" || S.workState === "idle")) && (S.doc || S.state === "fail")) {
      var want = S.want;
      S.want = null;
      afterLayout(function () {
        var target = document.getElementById("task-" + want);
        if (target && target.scrollIntoView) target.scrollIntoView({ block: "center" });
      });
    }
  }

  function afterLayout(f) {          // two frames: the one that lays the page out, then the one after it
    if (typeof window.requestAnimationFrame === "function") window.requestAnimationFrame(function () { window.requestAnimationFrame(f); });
    else window.setTimeout(f, 0);
  }

  // ---------------------------------------------------------------- v19.5 (K2): the three views
  function workViews(w) {
    var key = W.viewKey(S.linkView || S.view || remembered());     // a task in the hash: By goal, which shows it
    var n = el("div", "wk-views-root");
    var ctl = el("div", "seg-ctl wk-views");
    ctl.setAttribute("role", "group");
    ctl.setAttribute("aria-label", "Board view");
    W.VIEWS.forEach(function (v) {
      var btn = el("button", v.key === key ? "on" : null, v.label);
      btn.type = "button";
      btn.setAttribute("aria-pressed", v.key === key ? "true" : "false");
      btn.addEventListener("click", function () { S.view = v.key; S.linkView = null; remember(v.key); render(); });
      ctl.appendChild(btn);
    });
    n.appendChild(append(el("div", "wk-bar"), [ctl, el("span", "wk-asof", "from the board's record · " + String(w.now || "").replace("T", " ").slice(0, 16))]));
    n.appendChild(key === "agent" ? byAgent(w) : key === "unplanned" ? unplannedView(w) : byGoal(w));
    return n;
  }

  // the review of #47 (screens 6): each run request, question and stuck order of the owner's, linked to its task
  function ownerPanel(w) {
    var v = W.ownerView(w, S.answers && S.answersError ? { enabled: S.answers.enabled } : S.answers);
    var n = el("section", "wk-you" + (v.items.length ? " some" : ""));
    n.setAttribute("aria-label", "What needs you");
    n.appendChild(el("h3", "wk-th", v.title));
    if (v.empty) { n.appendChild(el("p", "bd-note", v.empty)); n.appendChild(el("p", "bd-note wk-counts", v.counts)); return n; }
    var ul = el("ul", "wk-you-l");
    v.items.forEach(function (it) {
      ul.appendChild(append(el("li", "tone-" + it.tone), [link(it.href, "bd-id", it.order + (it.task ? " · " + it.task : "")), " · ",
        el("span", null, it.what), it.age ? " · " + it.age : "", " · ", el("code", "wk-act", it.action)]));
    });
    n.appendChild(ul);
    n.appendChild(el("p", "bd-note wk-counts", v.counts));
    return n;
  }

  function line(parts, cls) {
    var p = el("p", cls || "bd-summary");
    parts.forEach(function (part, i) {
      if (i) p.appendChild(document.createTextNode(" · "));
      p.appendChild(el("span", "tone-" + part.tone, part.text));
    });
    return p;
  }

  function workBar(segs, label) {
    var track = el("div", "bd-track");
    track.setAttribute("role", "img");
    track.setAttribute("aria-label", label);
    segs.forEach(function (s) {
      var seg = el("span", "bd-seg " + s.cls);
      seg.style.flexGrow = String(s.n);
      seg.setAttribute("title", s.label);
      track.appendChild(seg);
    });
    return track;
  }

  function byGoal(w) {
    var v = W.goalView(w, subjectOf);
    var n = el("div", "wk-goal");
    if (v.line) n.appendChild(append(el("div", "bd-bar"), [line(v.line), !v.lists ? null :          // v22.3 (K8)
      append(el("div", "bd-lists"), [el("p", "bd-listline", v.lists)].concat(v.listsNow.map(function (x) {
        return el("p", "bd-under tone-" + x.tone, x.text); })))]));
    if (v.counts) n.appendChild(el("p", "bd-note wk-counts", v.counts));
    if (v.empty) { n.appendChild(el("p", "bd-note", v.empty)); return n; }
    v.goals.forEach(function (g) {
      var card = el("section", "bd-goal wk-card tone-" + g.tone);       // the review of #47 (screens 5)
      card.setAttribute("aria-label", g.id);
      var labels = W.segmentsText(g.segments);
      append(card, [append(el("div", "bd-goal-h"), [el("span", "bd-id", g.id), el("h3", "bd-goal-t", g.title),
        el("span", "bd-goal-m", g.state + " · " + g.counts)]),
        append(el("div", "bd-barrow"), [workBar(g.segments, "orders by status: " + (labels || "none")), el("span", "bd-pct", g.proven)]),
        g.lists ? el("p", "bd-under bd-listline", g.lists) : null,
        el("p", "bd-under", labels ? "Orders: " + labels : "No work orders yet.")]);
      n.appendChild(card);
      var rows = el("div", "bd-rows");
      g.tasks.forEach(function (t) { rows.appendChild(workRow(t)); });
      n.appendChild(rows);
    });
    return n;
  }

  function workRow(t) {
    var open = !!S.open[t.id];
    var old = S.doc && (S.doc.tasks || []).filter(function (x) { return x.id === t.id; })[0];
    var n = el("article", "bd-row wk-row tone-" + t.hold.tone + (open ? " open" : ""));
    n.setAttribute("id", "task-" + t.id);
    var x = el("button", "bd-x", open ? "▾" : "▸");
    x.type = "button";
    x.disabled = !old;
    x.setAttribute("aria-expanded", open ? "true" : "false");
    x.setAttribute("aria-label", (open ? "Hide " : "Show ") + t.id + "'s requirements");
    x.addEventListener("click", function () { S.open[t.id] = !S.open[t.id]; render(); });
    var task = append(el("div", "bd-task"), [x, el("span", "bd-id", t.id), el("span", "bd-title", t.title)]);
    var state = el("div", "bd-state st-" + String(t.state || "").replace(" ", "-"), t.state || "");
    if (t.onList) state.appendChild(el("span", "wk-onlist", t.onList));       // v22.3 (K8)
    var holds = el("div", "bd-holds");
    holds.appendChild(holdNode({ tone: t.hold.tone, kicker: t.hold.kicker, text: t.hold.text, sub: t.hold.sub,
      href: t.hold.letter ? "#/mail/" + encodeURIComponent(t.hold.letter) : null }));
    var orders = el("div", "bd-orders");
    if (t.noOrders) orders.appendChild(el("div", "bd-order wk-none", t.noOrders));
    t.orders.forEach(function (o) {
      orders.appendChild(el("div", "bd-order wk-order st-" + o.status, (o.joined ? "↳ " : "") + o.text + (o.free ? " · free" : "")));
    });
    append(n, [task, state, holds, orders]);
    if (open && old) n.appendChild(more(old));
    return n;
  }

  function byAgent(w) {
    var v = W.agentView(w);
    var n = el("div", "wk-agents");
    v.agents.forEach(function (a) {
      var card = el("section", "wk-agent");
      card.setAttribute("aria-label", a.name);
      append(card, [append(el("div", "bd-goal-h"), [el("h3", "bd-goal-t", a.name), el("span", "bd-goal-m", a.head)])]);
      if (a.empty) card.appendChild(el("p", "bd-note", a.empty));
      else {
        var ol = el("ol", "wk-jobs");
        a.jobs.forEach(function (j) {
          ol.appendChild(append(el("li", "tone-" + j.tone), [el("span", "bd-id", j.order), " ", el("span", "wk-st", j.status), " · ",
            el("span", null, j.task), j.waits ? " · " : null, j.waits ? el("span", "wk-wait", j.waits) : null]));
        });
        card.appendChild(ol);
      }
      n.appendChild(card);
    });
    n.appendChild(el("p", "wk-week", v.week));
    return n;
  }

  function gapTable(t) {
    var sec = el("section", "wk-table tone-" + t.tone);
    sec.appendChild(el("h3", "wk-th", t.title + " · " + (t.rows.length + (t.tasks ? t.tasks.length : 0))));
    if (!t.rows.length && !(t.tasks && t.tasks.length)) { sec.appendChild(el("p", "bd-note", t.none)); return sec; }
    if (t.rows.length) {
      var heads = ["Gap", "Level", "Where in the spec", "What is missing", "Kind", "Holds up", "Open for"].concat(t.key === "you" ? ["Why it came"] : []);
      var table = el("table", "wk-gaps");
      table.appendChild(append(el("thead"), [append(el("tr"), heads.map(function (h) { return el("th", null, h); }))]));
      var tb = el("tbody");
      t.rows.forEach(function (r) {
        var cells = [r.gap, r.level, r.where, r.missing, r.kind, r.holds, r.age].concat(t.key === "you" ? [r.why] : []);
        tb.appendChild(append(el("tr"), cells.map(function (c, i) { return el("td", i === 0 ? "bd-id" : null, c); })));
      });
      table.appendChild(tb);
      sec.appendChild(table);
    }
    if (t.tasks && t.tasks.length) {
      var tt = el("table", "wk-gaps");
      tt.appendChild(append(el("thead"), [append(el("tr"), ["Task with no orders", "Phase", "When the planner writes them", "Found so far"]
        .map(function (h) { return el("th", null, h); }))]));
      var tbody = el("tbody");
      t.tasks.forEach(function (r) {
        tbody.appendChild(append(el("tr"), [append(el("td"), [el("span", "bd-id", r.task), " ", r.title]), el("td", null, r.phase),
          el("td", null, r.when), el("td", null, r.found)]));
      });
      tt.appendChild(tbody);
      sec.appendChild(tt);
    }
    return sec;
  }

  function unplannedView(w) {
    var v = W.unplannedView(w);
    var n = el("div", "wk-unplanned");
    n.appendChild(append(el("div", "bd-bar"), [el("p", "bd-summary", v.counts.join(" · "))]));
    if (v.empty) { n.appendChild(el("p", "bd-note", v.empty)); return n; }
    v.tables.forEach(function (t) { n.appendChild(gapTable(t)); });
    if (v.found) {                                     // the review of #47 (screens 9): tiles, not one muted line
      var box = el("section", "wk-found");
      box.setAttribute("aria-label", v.found.title);
      box.appendChild(el("h3", "wk-th", v.found.title));
      box.appendChild(append(el("div", "wk-tiles"), v.found.tiles.map(function (t) {
        return append(el("div", "wk-tile" + (t.n ? "" : " none")), [el("b", "wk-tn", String(t.n)), el("span", "wk-tt", t.text)]);
      })));
      n.appendChild(box);
    }
    return n;
  }

  function bar(d) {
    var n = el("div", "bd-bar");
    var line = el("p", "bd-summary");
    B.summary(d).forEach(function (part, i) {
      if (i) line.appendChild(document.createTextNode(" · "));
      var span = el("span", "tone-" + part.tone, part.text);
      if (part.agents && part.agents.length) {           // v16.6: the agents a kind of stuck names, each to its lane
        span.appendChild(document.createTextNode(" ("));
        part.agents.forEach(function (a, j) {
          if (j) span.appendChild(document.createTextNode(", "));
          span.appendChild(link(B.laneHref(a), "bd-lane", a));
        });
        span.appendChild(document.createTextNode(")"));
      }
      line.appendChild(span);
    });
    return append(n, [line, barKey()]);
  }

  function barKey() {               // v16.6: one key for both screens, saying what each segment counts
    var key = el("p", "bd-key");
    B.legend().forEach(function (k) {
      var sw = el("span", "bd-sw " + k.cls); sw.setAttribute("aria-hidden", "true");
      key.appendChild(append(el("span", "bd-ki"), [sw, k.text]));
    });
    return key;
  }

  function banner(g, day) {
    var box = B.holdBox({ kind: "you", source: "signoff", mail_id: g.signoff.mail_id }, day, subjectOf);
    var n = el("div", "bd-banner");
    n.setAttribute("role", "status");
    append(n, [el("p", "bd-banner-k", box.kicker),
      box.href ? link(box.href, "bd-banner-t", box.text) : el("p", "bd-banner-t", box.text),
      el("p", "bd-banner-r", B.signoffLine(g)),          // what the inspector reported (review of #2, item 7)
      (function () { var b = B.bannerBreaks(g); return b ? link(b.href, "bd-banner-b", b.text) : null; })(),
      el("p", "bd-banner-s", g.id + " · " + g.title)]);
    return n;
  }

  function progressBar(p, firstHold) {
    var track = el("div", "bd-track");
    track.setAttribute("role", "img");
    track.setAttribute("aria-label", B.barLine(p));
    B.segments(p, firstHold).forEach(function (s) {
      if (!s.n) return;
      var seg = el("span", "bd-seg " + s.cls);
      seg.style.flexGrow = String(s.n);
      track.appendChild(seg);
    });
    return track;
  }

  function goalCard(g, day) {
    var tone = g.signoff ? "you" : g.first_hold ? (B.KINDS[g.first_hold.kind] || B.KINDS.agent).tone : "moving";
    var n = el("section", "bd-goal tone-" + tone);
    n.setAttribute("aria-label", "The current phase");
    var head = append(el("div", "bd-goal-h"), [el("span", "bd-id", g.id), el("h3", "bd-goal-t", g.title),
      el("span", "bd-goal-m", "target " + B.target(g.target) + (g.started ? " · working since " + g.started : ""))]);
    var w = B.week(g.week);
    var pctCls = "bd-pct" + (tone === "you" || tone === "stuck" ? " tone-" + tone : "");
    var barRow = append(el("div", "bd-barrow"), [progressBar(g.progress, g.first_hold), el("span", pctCls, B.pct(g.progress.pct))]);
    var under = append(el("p", "bd-under"), [B.barLine(g.progress) + " · ", el("span", "tone-" + w.tone, w.text)]);
    append(n, [head, barRow, under]);
    if (B.timeText(g)) n.appendChild(el("p", "bd-under bd-time", B.timeText(g)));       // v18.5 (K7)
    if (g.requirements && g.requirements.length) {
      var reqs = el("ul", "bd-greqs");
      reqs.setAttribute("aria-label", "The phase's own requirements");
      g.requirements.forEach(function (r) {
        reqs.appendChild(append(el("li"), [el("span", "bd-id", r.id), " ", el("span", "bd-res tone-" + B.resultTone(r), B.resultLabel(r))]));
      });
      n.appendChild(reqs);
    }
    if (g.broken && g.broken.length) {
      n.appendChild(el("p", "bd-broken-line", "Broken after done: " + g.broken.join(", ")));
    }
    return n;
  }

  function holdNode(box) {
    var n = el(box.href ? "a" : "div", "bd-hold tone-" + box.tone);
    if (box.href) n.setAttribute("href", box.href);
    return append(n, [el("span", "bd-hk", box.kicker), el("span", "bd-ht", box.text), el("span", "bd-hs", box.sub),
      box.letter ? el("span", "bd-hl", box.letter) : null]);
  }

  function row(t, day) {
    var open = !!S.open[t.id];
    var n = el("article", "bd-row tone-" + B.rowTone(t) + (open ? " open" : ""));
    n.setAttribute("id", "task-" + t.id);
    var x = el("button", "bd-x", open ? "▾" : "▸");
    x.type = "button";
    x.setAttribute("aria-expanded", open ? "true" : "false");
    x.setAttribute("aria-label", (open ? "Hide " : "Show ") + t.id + "'s requirements");
    x.addEventListener("click", function () { S.open[t.id] = !S.open[t.id]; render(); });
    var task = append(el("div", "bd-task"), [x, el("span", "bd-id", t.id), el("span", "bd-title", t.title),
      t.type === "chore" ? el("span", "bd-chore", "CHORE") : null, t.component ? el("span", "bd-comp", t.component) : null,
      B.carriedText(t) ? el("span", "bd-chore bd-carried", B.carriedText(t)) : null,       // v18.5 (K6)
      B.provisionalText(t) ? el("span", "bd-chore bd-provisional", B.provisionalText(t)) : null]);   // v18.5 (K1)
    var state = el("div", "bd-state st-" + t.state.replace(" ", "-"), B.STATE_LABEL[t.state] || t.state);
    var holds = el("div", "bd-holds");
    (t.broken || []).forEach(function (rid) {
      holds.appendChild(holdNode({ tone: "stuck", kicker: "BROKEN AFTER DONE", text: rid + " fails", sub: "until it passes again" }));
    });
    t.holds.forEach(function (h) { holds.appendChild(holdNode(B.holdBox(h, day, subjectOf))); });
    if (!holds.children.length) {
      holds.appendChild(el("span", "bd-nothing", t.state === "done" ? "DONE" : t.state === "claimed" || t.state === "proposed done"
        ? "NOTHING HOLDING IT" : "NOT STARTED"));
    }
    var orders = el("div", "bd-orders");                       // v18.2 (K4): each order, its stage, whom it waits on
    B.orderLines(t).forEach(function (line) { orders.appendChild(el("div", "bd-order", line)); });
    if (B.timeText(t)) orders.appendChild(el("div", "bd-order bd-time", B.timeText(t)));    // v18.5 (K7)
    append(n, [task, state, holds, orders]);
    if (open) n.appendChild(more(t));
    return n;
  }

  function more(t) {
    var n = el("div", "bd-more");
    var reqs = el("ul", "bd-reqs");
    reqs.setAttribute("aria-label", t.id + "'s requirements");
    t.requirements.forEach(function (r) {
      reqs.appendChild(append(el("li"), [el("span", "bd-id", r.id), el("span", "bd-rt", r.text),
        el("span", "bd-res tone-" + B.resultTone(r), B.resultLabel(r)), el("span", "bd-commit", r.commit || "")]));
    });
    n.appendChild(reqs);
    if (t.builds.length) {
      var builds = el("p", "bd-builds", "Builds: ");
      t.builds.forEach(function (b, i) {
        if (i) builds.appendChild(document.createTextNode(" · "));
        builds.appendChild(append(el("span"), [b.page + " › " + b.block + " ", el("span", "bd-sec st-" + (b.state || "unknown"), b.state || "not found")]));
      });
      n.appendChild(builds);
    }
    if (t.replaces.length) n.appendChild(el("p", "bd-replaces", "Replaces: " + t.replaces.join(", ")));
    return n;
  }

  // ---------------------------------------------------------------- the run queue (W4)
  // The requests waiting for the owner, above the phase. Opening one reads GET /api/runs/<id> and shows it as
  // `factory run <id>` does, every unusual character written out; the page offers the two commands to copy and
  // changes nothing itself: the owner runs or denies a request at a terminal, where root can ask for a password.
  function queuePanel(d, day) {
    // v17.11 (K7): one summary line until opened; opened, one line a request, a batch or a sequence one row that opens
    // in run order; of the handled, only the last day's failures, denials and refusals, the rest a count
    var n = el("section", "rq");
    n.setAttribute("aria-label", "Run requests waiting");
    var head = el("button", "rq-k rq-sum", B.queueSummary(d));
    head.type = "button";
    head.setAttribute("aria-expanded", S.qOpen ? "true" : "false");
    head.addEventListener("click", function () { S.qOpen = !S.qOpen; render(); });
    n.appendChild(head);
    var badge = B.queueBadge(d);                         // v18.4 (K10): shown whether a notice command is set or not
    if (badge) n.appendChild(el("p", "rq-badge", badge));
    B.standingLines(d).forEach(function (t) { n.appendChild(el("p", "rq-after rq-standing", t)); });   // v18.4 (K1.7)
    if (!S.qOpen) return n;
    n.appendChild(el("p", "rq-note", "Run or deny each at your terminal: nothing on this page runs or changes anything."));
    B.queueGroups(d.queue).forEach(function (g) {
      if (g.kind === "single") { n.appendChild(requestRowNode(g.members[0], d)); return; }
      var open = !!S.gOpen[g.title];
      var gb = el("button", "rq-group", g.title);
      gb.type = "button";
      gb.setAttribute("aria-expanded", open ? "true" : "false");
      gb.addEventListener("click", function () { S.gOpen[g.title] = !S.gOpen[g.title]; render(); });
      var box = append(el("div", "rq-grp"), [gb]);
      if (open) g.members.forEach(function (q) { box.appendChild(requestRowNode(q, d)); });
      n.appendChild(box);
    });
    var top = B.handledTop(d.handled, d.now);
    if (top.shown.length || top.more) {
      var hd = el("div", "rq-handled");
      if (top.shown.length) hd.appendChild(el("p", "rq-hk", "Failed, denied or refused in the last day"));
      top.shown.forEach(function (x) { hd.appendChild(handledItem(x)); });
      if (top.more) {
        var more = el("button", "rq-more", top.more);
        more.type = "button";
        more.addEventListener("click", function () { var t = document.getElementById("bd-handled"); if (t && t.scrollIntoView) t.scrollIntoView(); });
        hd.appendChild(more);
      }
      n.appendChild(hd);
    }
    return n;
  }
  // One request's one line: its number, task, requester, ROOT or the user, its age, the purpose cut at 60; held marked.
  // The whole purpose, the test line and the file are behind "Show the request", as before.
  function requestRowNode(q, d) {
    var r = B.requestLine(q, d.now);
    var row = el("div", "rq-row");
    var p = el("span", "rq-p", r.purpose);
    if (r.whole !== r.purpose) p.title = r.whole;
    var line = append(el("p", "rq-line"), [r.held ? el("span", "rq-held", "HELD") : null, el("span", "rq-n", r.number),
      el("span", "bd-id", r.task), el("span", "rq-from", r.from), q.root ? el("span", "rq-root", "ROOT") : el("span", "rq-user", r.who),
      el("span", "rq-age", r.age), p]);
    // #32's follow-up 2: the control ends the request's line, a flex item; it goes under only when the line wraps
    var st = S.runs[r.id];
    var btn = el("button", "rq-open", st ? "Hide the request" : "Show the request");
    btn.type = "button";
    btn.setAttribute("aria-expanded", st ? "true" : "false");
    btn.addEventListener("click", function () { if (S.runs[r.id]) { delete S.runs[r.id]; render(); } else openRun(r.id); });
    line.appendChild(btn);
    row.appendChild(line);
    if (r.after) row.appendChild(el("p", r.held ? "rq-after rq-after-held" : "rq-after", r.held || r.after));
    if (r.holds) row.appendChild(el("p", "rq-after rq-holds", r.holds));      // v18.4 (K9): what it holds up
    if (st) {
      row.appendChild(el("p", "rq-whole", r.whole));
      if (r.test) row.appendChild(el("p", "rq-test", r.test));
      row.appendChild(runView(r.id, st));
    }
    return row;
  }
  function handledItem(x) {
    return append(el("li"), [x.number ? el("span", "rq-n", B.numberLabel(x)) : null, el("span", "bd-id", x.task || ""),
      el("span", "rq-from", x.from), el("span", "rq-v", x.verdict || "no verdict"), el("span", "rq-age", x.date)]);
  }

  // The requests handled in the last 7 days, with their verdicts: in the panel while something waits, else under the
  // tasks (review of #2: they no longer vanish with the panel).
  function handledList(handled) {
    var h = el("div", "rq-handled");
    h.id = "bd-handled";                                 // v17.11 (K7): the full list, at the foot of the Board
    h.appendChild(el("p", "rq-hk", "Handled in the last 7 days"));
    var ul = el("ul");
    handled.forEach(function (x) { ul.appendChild(handledItem(x)); });
    h.appendChild(ul);
    return h;
  }

  // A requirement broken after its task was done, in a phase other than the one on screen (review of #2, item 8).
  function olderBreaks(list) {
    var n = el("section", "bd-older");
    n.setAttribute("aria-label", "Broken after done in earlier phases");
    n.appendChild(el("p", "bd-older-k", "Broken after done in earlier phases"));
    var ul = el("ul");
    list.forEach(function (b) {
      ul.appendChild(append(el("li"), [el("span", "bd-id", b.requirements.join(", ")), " · " + b.task + " · " + b.goal]));
    });
    n.appendChild(ul);
    n.appendChild(link("#/roadmap", "bd-older-go", "See them on the Roadmap →"));
    return n;
  }

  function openRun(id) {
    S.runs[id] = { state: "loading" };
    render();
    if (typeof fetch !== "function") return;
    fetch("/api/runs/" + encodeURIComponent(id), { cache: "no-store" }).then(function (r) {
      return r.json().then(function (j) { return j; }, function () { return null; }).then(function (j) {
        if (!r.ok) throw new Error((j && j.error) || "status " + r.status);
        return j;
      });
    }).then(function (doc) {
      if (!S.runs[id]) return;
      if (!doc || typeof doc.text !== "string") throw new Error("bad run request document");
      S.runs[id] = { state: "ok", doc: doc };
      render();
    }).catch(function (e) {
      if (!S.runs[id]) return;
      S.runs[id] = { state: "fail", error: (e && e.message) || "unavailable" };
      render();
    });
  }

  function copyButton(text) {
    var b = el("button", "rq-copy", "Copy");
    b.type = "button";
    b.setAttribute("aria-label", "Copy: " + text);
    b.addEventListener("click", function () {
      var clip = typeof navigator !== "undefined" && navigator && navigator.clipboard;
      if (!clip || typeof clip.writeText !== "function") { b.textContent = "Copy by hand"; return; }
      clip.writeText(text).then(function () { b.textContent = "Copied"; }, function () { b.textContent = "Copy by hand"; });
    });
    return b;
  }

  function runView(id, st) {
    var n = el("div", "rq-req");
    if (st.state === "loading") { n.appendChild(el("p", "rq-note", "Reading the request…")); return n; }
    if (st.state === "fail") { n.appendChild(el("p", "rq-bad", "Could not read the request: " + st.error)); return n; }
    var doc = st.doc, shown = B.visible(doc.text.replace(/\n+$/, ""), doc.names);
    n.appendChild(el("p", "rq-fp", "run request " + B.visible(doc.id, doc.names)[0] + ", fingerprint " + doc.fingerprint));
    n.appendChild(el("pre", "rq-text", shown[0]));
    if (shown[1]) {
      n.appendChild(el("p", "rq-warn", "WARNING: " + shown[1] + (shown[1] === 1 ? " character that is" : " characters that are") +
        " not plain printable ASCII, written out above by code point."));
    }
    if (doc.sudo) n.appendChild(el("p", "rq-warn", "WARNING: the block runs sudo itself. Your cached sudo login is dropped first (sudo -k), so it asks."));
    [doc.commands.run, doc.commands.deny].forEach(function (c) {
      n.appendChild(append(el("p", "rq-cmd"), [el("code", null, B.visible(c, doc.names)[0]), copyButton(c)]));
    });
    return n;
  }

  function sources(d) {
    var s = (d.sources && d.sources.board) || {};
    var n = el("div", "bd-src");
    var parts = ["From the vault's board, spec, conformance and decisions, the run queue and the letters' names. Never a letter's text."];
    if (s.missing && s.missing.length) parts.push(" Missing: " + s.missing.join(", ") + ".");
    n.appendChild(el("p", null, parts.join("")));
    if (s.named && s.named.length) {
      var det = el("details", "bd-named");
      det.appendChild(el("summary", null, s.named.length + (s.named.length === 1 ? " note" : " notes") + " not read as their format says"));
      var ul = el("ul");
      s.named.forEach(function (p) { ul.appendChild(el("li", null, p.note + ": " + p.why)); });
      det.appendChild(ul);
      n.appendChild(det);
    }
    return n;
  }

  window.FleetBoard = {
    show: function (ctx, id) {
      S.ctx = ctx;
      if (id === ":unplanned") {                  // the second review of #47 (screens 1): a gap with the owner
        S.linkView = "unplanned";
      } else {
        if (id) { S.open[id] = true; S.want = id; }
        S.linkView = id ? "goal" : null;          // the review of #47 (screens 7); the remembered view is left as it is
      }
      if (!S.doc || S.state === "fail" || !S.readAt || ctx.mono() - S.readAt >= RELOAD_MS || behind(ctx)) fetchDoc(); else render();
    },
    // v16.6 (K1): the collector's `board` event, or the other screen's read, named a newer build: read it now if shown
    changed: function (ctx) {
      S.ctx = ctx;
      if (viewShown() && behind(ctx)) fetchDoc();
    },
    tick: function (ctx) {
      S.ctx = ctx;
      if (viewShown() && S.readAt !== null && ctx.mono() - S.readAt >= RELOAD_MS) fetchDoc();
    },
    hide: function () {                         // what he answered is said until he leaves the screen
      Object.keys(S.notes).forEach(function (k) { if (!S.sending[k]) delete S.notes[k]; });
    },
    redraw: function () { if (S.doc && viewShown()) render(); },
    // shared with the Roadmap screen, so the current phase's bar and hold read the same on both
    parts: { progressBar: progressBar, holdNode: holdNode, barKey: barKey }
  };
})();
