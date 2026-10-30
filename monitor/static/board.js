// The Board screen (v11). Reads GET /api/board and draws the current phase: its goal, its bar, and its tasks in rank
// order with what holds each one. createElement only (no markup strings). A reading screen: nothing animates. app.js
// calls FleetBoard.show(ctx, id) when the view opens (id: a task to open, from #/board/<id>) and FleetBoard.tick(ctx)
// once a second while it is shown; ctx.subjectOf(mailId) gives a letter's subject as Mail shows it.
(function () {
  "use strict";
  var B = window.BoardLogic;
  var RELOAD_MS = 60000;          // the collector rebuilds the board at most every 10 s; the page reads it each minute

  function el(tag, cls, text) { var n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; }
  function append(p, kids) { kids.forEach(function (k) { if (k) p.appendChild(typeof k === "string" ? document.createTextNode(k) : k); }); return p; }
  function clear(n) { while (n.children.length) n.removeChild(n.children[n.children.length - 1]); n.textContent = ""; }
  function link(href, cls, text) { var a = el("a", cls, text); a.setAttribute("href", href); return a; }

  var S = { doc: null, state: "idle", error: null, readAt: null, seq: 0, open: {}, fresh: true, want: null, ctx: null };

  // ---------------------------------------------------------------- data
  function fetchDoc() {
    if (typeof fetch !== "function") return;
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

  function body() { return document.getElementById("body-board"); }
  function viewShown() { var v = document.getElementById("view-board"); return !!v && !v.hidden; }
  function subjectOf(id) { return S.ctx && S.ctx.subjectOf ? S.ctx.subjectOf(id) : null; }

  // ---------------------------------------------------------------- drawing
  function render() {
    var b = body();
    if (!b) return;
    clear(b);
    if (S.state === "fail" && !S.doc) { b.appendChild(el("p", "bd-note bad", "Board unavailable: " + S.error)); return; }
    if (!S.doc) { b.appendChild(el("p", "bd-note", "Reading the board…")); return; }
    var d = S.doc, day = B.today(d);
    var wrap = el("div", "bd");
    wrap.appendChild(bar(d));
    if (d.goal && d.goal.signoff) wrap.appendChild(banner(d.goal, day));
    if (d.goal) wrap.appendChild(goalCard(d.goal, day));
    else wrap.appendChild(el("p", "bd-note", "No phase is under way: every goal is accomplished or still planned."));
    if (d.tasks.length) {
      wrap.appendChild(append(el("div", "bd-head"), [el("span", null, "Task"), el("span", null, "State"),
        el("span", null, "What's holding it up"), el("span", null, "Work orders")]));
      var rows = el("div", "bd-rows");
      d.tasks.forEach(function (t) { rows.appendChild(row(t, day)); });
      wrap.appendChild(rows);
    }
    wrap.appendChild(sources(d));
    if (S.state === "fail") wrap.appendChild(el("p", "bd-note bad", "Refresh failed: " + S.error + " (showing the last board read)"));
    b.appendChild(wrap);
    if (S.want) {
      var target = document.getElementById("task-" + S.want);
      if (target && target.scrollIntoView) target.scrollIntoView({ block: "center" });
      S.want = null;
    }
  }

  function bar(d) {
    var n = el("div", "bd-bar");
    var line = el("p", "bd-summary");
    B.summary(d).forEach(function (part, i) {
      if (i) line.appendChild(document.createTextNode(" · "));
      line.appendChild(el("span", "tone-" + part.tone, part.text));
    });
    var key = el("p", "bd-key");
    [["seg-done", "done"], ["seg-prog", "in progress"], ["seg-held tone-you", "held on you"],
      ["seg-held tone-stuck", "held: loop or stale"], ["seg-held tone-other", "held on others"], ["seg-todo", "to do"]].forEach(function (k) {
      var sw = el("span", "bd-sw " + k[0]); sw.setAttribute("aria-hidden", "true");
      key.appendChild(append(el("span", "bd-ki"), [sw, k[1]]));
    });
    return append(n, [line, key]);
  }

  function banner(g, day) {
    var box = B.holdBox({ kind: "you", source: "signoff", mail_id: g.signoff.mail_id }, day, subjectOf);
    var n = el("div", "bd-banner");
    n.setAttribute("role", "status");
    append(n, [el("p", "bd-banner-k", box.kicker),
      box.href ? link(box.href, "bd-banner-t", box.text) : el("p", "bd-banner-t", box.text),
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
    return append(n, [el("span", "bd-hk", box.kicker), el("span", "bd-ht", box.text), el("span", "bd-hs", box.sub)]);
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
      t.type === "chore" ? el("span", "bd-chore", "CHORE") : null, t.component ? el("span", "bd-comp", t.component) : null]);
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
    var orders = el("div", "bd-orders", t.orders.length ? t.orders.join(" · ") : "");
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
      if (id) { S.open[id] = true; S.want = id; }
      if (!S.doc || S.state === "fail" || !S.readAt || ctx.mono() - S.readAt >= RELOAD_MS) fetchDoc(); else render();
    },
    tick: function (ctx) {
      S.ctx = ctx;
      if (viewShown() && S.readAt !== null && ctx.mono() - S.readAt >= RELOAD_MS) fetchDoc();
    },
    hide: function () {},
    redraw: function () { if (S.doc && viewShown()) render(); },
    // shared with the Roadmap screen, so the current phase's bar and hold read the same on both
    parts: { progressBar: progressBar, holdNode: holdNode }
  };
})();
