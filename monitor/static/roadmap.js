// The Roadmap screen (v11). Reads GET /api/roadmap and draws the phases on one spine, oldest at the top: the accomplished
// ones by the day they were signed off (with the factory upgrades by their day), the purple Now line, the current phase,
// then the planned ones along after:. createElement only (no markup strings). A reading screen: nothing animates.
// app.js calls FleetRoadmap.show(ctx) when the view opens and FleetRoadmap.tick(ctx) once a second while it is shown.
(function () {
  "use strict";
  var B = window.BoardLogic;
  var RELOAD_MS = 60000;
  var KEY_SHOW = "fleet.roadmapShow";
  var PLACES = [["accomplished", "Accomplished"], ["current", "Working"], ["planned", "Planned"]];

  function el(tag, cls, text) { var n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; }
  function append(p, kids) { kids.forEach(function (k) { if (k) p.appendChild(typeof k === "string" ? document.createTextNode(k) : k); }); return p; }
  function clear(n) { while (n.children.length) n.removeChild(n.children[n.children.length - 1]); n.textContent = ""; }
  function store(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* storage unavailable */ } }
  function load(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  function parts() { return window.FleetBoard && window.FleetBoard.parts; }

  function initialShow() {
    var s = { accomplished: true, current: true, planned: true };
    var saved = load(KEY_SHOW);
    if (saved) saved.split(",").forEach(function (kv) { var p = kv.split(":"); if (p[0] in s) s[p[0]] = p[1] !== "0"; });
    return s;
  }
  var S = { doc: null, state: "idle", error: null, readAt: null, seq: 0, open: {}, show: initialShow(), ctx: null };

  function fetchDoc() {
    if (typeof fetch !== "function") return;
    var seq = ++S.seq;
    S.readAt = S.ctx ? S.ctx.mono() : 0;
    if (!S.doc) S.state = "loading";
    fetch("/api/roadmap", { cache: "no-store" }).then(function (r) {
      return r.json().then(function (j) { return j; }, function () { return null; }).then(function (j) {
        if (!r.ok) throw new Error((j && j.error) || "status " + r.status);
        return j;
      });
    }).then(function (d) {
      if (seq !== S.seq) return;
      if (!d || !Array.isArray(d.goals)) throw new Error("bad roadmap document");
      S.doc = d; S.state = "ok"; S.error = null;
      if (S.ctx && d.snapshot) S.ctx.latest = d.snapshot;     // v16.6: the newest build either screen has heard of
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

  function body() { return document.getElementById("body-roadmap"); }
  function viewShown() { var v = document.getElementById("view-roadmap"); return !!v && !v.hidden; }
  function subjectOf(id) { return S.ctx && S.ctx.subjectOf ? S.ctx.subjectOf(id) : null; }

  function render() {
    var b = body();
    if (!b) return;
    clear(b);
    if (S.state === "fail" && !S.doc) { b.appendChild(el("p", "rm-note bad", "Roadmap unavailable: " + S.error)); return; }
    if (!S.doc) { b.appendChild(el("p", "rm-note", "Reading the roadmap…")); return; }
    var wrap = el("div", "rm");
    wrap.appendChild(bar(S.doc));
    var spine = el("ol", "rm-spine");
    spine.setAttribute("aria-label", "Phases, oldest first");
    B.spine(S.doc, S.show).forEach(function (item) { spine.appendChild(node(item)); });
    wrap.appendChild(spine);
    if (S.state === "fail") wrap.appendChild(el("p", "rm-note bad", "Refresh failed: " + S.error + " (showing the last roadmap read)"));
    b.appendChild(wrap);
  }

  function bar(d) {
    var n = el("div", "rm-bar");
    var counts = B.placeCounts(d);
    var group = el("div", "rm-toggles");
    group.setAttribute("role", "group");
    group.setAttribute("aria-label", "Show");
    PLACES.forEach(function (p) {
      var btn = el("button", "rm-tg" + (S.show[p[0]] ? " on" : ""), p[1] + " " + counts[p[0]]);
      btn.type = "button";
      btn.setAttribute("aria-pressed", S.show[p[0]] ? "true" : "false");
      btn.addEventListener("click", function () {
        S.show[p[0]] = !S.show[p[0]];
        store(KEY_SHOW, PLACES.map(function (q) { return q[0] + ":" + (S.show[q[0]] ? 1 : 0); }).join(","));
        render();
      });
      group.appendChild(btn);
    });
    var note = el("p", "rm-legend", "Oldest first. Accomplished by the day it was signed off, the current phase at Now, planned along after:.");
    var P = parts();
    return append(n, [group, note, P && P.barKey ? P.barKey() : null]);     // v16.6: the bars' key, the Board's
  }

  function marker(m) {
    var n = el("span", "rm-mk mk-" + m.kind + " tone-" + m.tone);
    n.setAttribute("aria-hidden", "true");
    if (m.kind === "fill") {
      var f = el("i");
      f.style.height = Math.round(Math.max(0, Math.min(1, m.fill)) * 100) + "%";
      n.appendChild(f);
    }
    return n;
  }

  function dateCol(date) { return append(el("div", "rm-date"), [el("span", "rm-dm", date[0]), date[1] ? el("span", "rm-ds", date[1]) : null]); }

  function node(item) {
    if (item.type === "month") return el("li", "rm-month", item.text);
    if (item.type === "now") {
      return append(el("li", "rm-now"), [el("span", "rm-dm", item.main), el("span", "rm-now-l", item.text)]);
    }
    if (item.type === "empty") return el("li", "rm-empty", item.text);
    if (item.type === "upgrade") {
      var u = item.up;
      var li = el("li", "rm-item rm-up");
      if (item.title) li.title = item.title;          // v15.3: the point releases the install carried
      return append(li, [dateCol(item.date), marker({ kind: "badge", tone: "muted" }),
        append(el("div", "rm-card rm-upc"), [el("span", "rm-vb", u.short), el("span", "rm-ut", u.name || u.short),
          el("span", "rm-us", u.status === "proposed" ? "PROPOSED" : "FACTORY UPGRADE")])]);
    }
    return goalNode(item);
  }

  function goalNode(item) {
    var g = item.goal, open = !!S.open[g.id];
    var li = el("li", "rm-item rm-" + item.place + (open ? " open" : ""));
    li.setAttribute("id", "goal-" + g.id);
    var card = el("div", "rm-card" + (item.place === "current" ? " edge-" + item.marker.tone : ""));
    var x = el("button", "rm-x", open ? "▾" : "▸");
    x.type = "button";
    x.setAttribute("aria-expanded", open ? "true" : "false");
    x.setAttribute("aria-label", (open ? "Hide " : "Show ") + g.id + "'s spec coverage");
    x.addEventListener("click", function () { S.open[g.id] = !S.open[g.id]; render(); });
    var status = item.place === "accomplished" ? "ACCOMPLISHED" : item.place === "planned" ? "PLANNED"
      : g.signoff ? "READY FOR YOUR SIGN-OFF" : "WORKING";
    // v14.2 (K2): a goal with phase: reads PHASE <n> · <title>, its ID small and muted beside; one without, as before
    var h = B.cardHead(g);
    var named = h.phase ? [el("span", "rm-t", h.phase + " · " + h.title), el("span", "rm-id rm-id-side", h.id)]
      : [el("span", "rm-id", h.id), el("span", "rm-t", h.title)];
    var head = append(el("div", "rm-h"), [x].concat(named, [
      el("span", "rm-st st-" + item.place + (g.signoff ? " tone-you" : ""), status)]));
    var meta = el("p", "rm-meta", item.date[0] + (item.date[1] ? " · " + item.date[1] : ""));
    append(card, [head, meta]);
    var cost = B.estimateText(g);       // v15 (K7): what the phase will cost, read during its readiness review
    if (cost) card.appendChild(el("p", "rm-cost", cost));
    var gaps = B.designText(g);         // v17.1 (K1): design gaps found in build and in review; the kinds on hover
    if (gaps) {                         // v17.2 (K3): the line links to the Design screen at this goal
      var gl = el("a", "rm-cost rm-gaps", gaps.text);
      gl.setAttribute("href", gaps.href);
      gl.title = gaps.title;
      card.appendChild(append(el("p", "rm-gapsp"), [gl]));
    }
    var mine = B.ownerText(g);          // v17.6 (K4): owner steps open ("waiting on you: N", each on hover), runs waiting
    if (mine) {
      var ow = el("p", "rm-cost rm-owner tone-you", mine.text);
      ow.title = mine.title;
      card.appendChild(ow);
    }
    if (item.place === "planned" && g.after && g.after.length) card.appendChild(el("p", "rm-after", "after: " + g.after.join(", ")));
    if (item.place === "current" && parts()) {
      var P = parts(), day = B.today(S.doc);
      var left = append(el("div", "rm-prog"), [append(el("div", "bd-barrow"), [P.progressBar(g.progress, g.first_hold),
        el("span", "bd-pct" + (item.marker.tone === "you" || item.marker.tone === "stuck" ? " tone-" + item.marker.tone : ""), B.pct(g.progress.pct))]),
        el("p", "bd-under", B.barLine(g.progress))]);
      var right = el("div", "rm-hold");
      if (g.first_hold) right.appendChild(P.holdNode(B.holdBox(g.first_hold, day, subjectOf)));
      else right.appendChild(el("span", "bd-nothing tone-moving", "NOTHING HOLDING IT"));
      card.appendChild(append(el("div", "rm-cur"), [left, right]));
      var go = el("a", "rm-go", "Open in Board →");
      go.setAttribute("href", "#/board");
      card.appendChild(go);
    }
    if (open) card.appendChild(coverage(g));
    return append(li, [dateCol(item.date), marker(item.marker), card]);
  }

  function coverage(g) {
    var n = el("div", "rm-cov");
    if (!g.coverage || !g.coverage.length) { n.appendChild(el("p", "rm-cov-none", "No spec pages named yet.")); return n; }
    var ul = el("ul");
    ul.setAttribute("aria-label", g.id + "'s spec coverage");
    g.coverage.forEach(function (c) {
      ul.appendChild(append(el("li"), [el("span", "rm-page", c.page), c.found
        ? el("span", "rm-cc", c.built + " built · " + c.pending + " pending · " + c.planned + " planned")
        : el("span", "rm-cc bad", "page not found")]));
    });
    n.appendChild(ul);
    return n;
  }

  window.FleetRoadmap = {
    show: function (ctx) {
      S.ctx = ctx;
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
    hide: function () {},
    redraw: function () { if (S.doc && viewShown()) render(); }
  };
})();
