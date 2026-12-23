// v21.7: the Places screen. Reads GET /api/places and draws, from the top: five counts, where every place is (the pool,
// each trade, the inspector), and the history over 24 hours or 14 days. Read-only; createElement only. app.js calls
// FleetPlaces.show(ctx) when the view opens and tick(ctx) once a second. places-logic.js words it.
(function () {
  "use strict";
  var P = window.PlacesLogic, L = window.FleetLogic;
  var RELOAD_MS = 15000, KEY_RANGE = "fleet.places.range";
  var S = { doc: null, error: null, readAt: null, seq: 0, ctx: null, range: "24h", drawn: null };
  try { if (window.localStorage.getItem(KEY_RANGE) === "14d") S.range = "14d"; } catch (e) { /* no storage: 24 hours */ }

  function el(tag, cls, text) { var n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; }
  function append(p, kids) { kids.forEach(function (k) { if (k) p.appendChild(k); }); return p; }
  function clear(n) { while (n.firstChild) n.removeChild(n.firstChild); }
  function label(n, text) { n.setAttribute("aria-label", text); n.title = text; return n; }
  function mark(m) { return m ? label(el("span", "pl-mark", String(m)), "lent place " + m) : null; }

  function tile(t, tone) {
    return append(el("div", "pl-tile" + (t.stripe ? " stripe-stale-soft" : "")),
      [el("span", "pl-lbl" + (tone ? " pl-good" : ""), t.label), el("span", "pl-num", String(t.n)), el("span", "pl-mut", t.note)]);
  }
  function panel(title, note, kids) {
    return append(el("div", "pl-pn"), [append(el("div", "pl-pn-h"), [el("h4", "pl-cap", title), el("span", "pl-mut", note)])].concat(kids));
  }
  function squares(list) {
    return append(el("ul", "pl-sqs"), list.map(function (s) {
      return label(el("li", "pl-sq is-" + s.state + (s.stripe ? " stripe" : "")), P.squareWord(s));
    }));
  }
  function poolNode(d) {
    var off = !d.ceiling && !d.pool.length;
    return append(el("div", "pl-col"), [
      panel("Extra pool", off ? "off" : d.pool.length + " of " + (d.ceiling || 0), [append(el("div", "pl-pn-b"), off
        ? [el("span", "pl-mut", "Extra places are off: board.extra_places_max is not set.")]
        : [squares(d.pool), el("span", "pl-mut", P.tally(d.pool)), d.next ? el("span", "pl-mut", d.next) : null])]),
      panel("Own places", String(d.own.length), [append(el("div", "pl-pn-b"), [squares(d.own), el("span", "pl-mut", P.tally(d.own))])])]);
  }
  function rowNode(d, r) {
    var v = P.row(d, r), a = el("a", "pl-order", v.order);
    a.setAttribute("href", v.href);
    return append(el("div", "pl-row is-" + v.cls), [el("span", "pl-lbl", v.place), a,
      append(el("span", "pl-what"), [el("span", null, v.repo), el("span", "pl-mut", v.detail)]),
      append(el("span", "pl-lbl pl-state"), [mark(v.mark), el("span", null, v.state)])]);
  }
  function tradesNode(d) {
    var out = d.trades.map(function (t) {
      return panel(t.agent, P.tradeHead(t), t.rows.map(function (r) { return rowNode(d, r); }).concat(
        t.more ? [el("p", "pl-mut pl-more", "and " + t.more + " more waiting")] : []));
    });
    if (d.folded.agents.length) out.push(append(el("div", "pl-fold"), [el("b", "pl-cap", d.folded.agents.join(" · ")),
      el("span", "pl-mut", P.foldNote(d))]));
    return append(el("div", "pl-col"), out);
  }
  function slotNode(s) {
    return append(el("div", "pl-slot" + (s.free ? "" : " lent")), [s.free ? el("b", null, s.title)
      : append(el("span"), [mark(s.mark), el("strong", null, s.title)]), el("span", "pl-mut", s.detail)]);
  }
  function inspectorNode(d) {
    var i = d.inspector, q = P.queue(d);
    return append(el("div", "pl-col"), [panel(i.names.join(", ") || "Inspector", "ruling " + i.ruling + " of " + i.limit, [
      append(el("div", "pl-pn-b"), P.slots(d).map(slotNode).concat([el("span", "pl-mut", P.queueNote(d))], q.map(function (s) {
        return append(el("div"), [append(el("span"), [mark(s.mark), el("strong", null, s.title)]), el("div", "pl-mut", s.detail)]);
      })))])]);
  }
  function arrow(on) { var n = el("div", "pl-arrow" + (on ? " on" : ""), "→"); n.setAttribute("aria-hidden", "true"); return n; }
  function head(title, note, more) {
    return append(el("div", "pl-sec-h"), [el("h3", "pl-cap", title), note ? el("span", "pl-mut", note) : null, more]);
  }

  function focusRange(b) {
    if (b && b.querySelectorAll) Array.prototype.forEach.call(b.querySelectorAll(".seg-ctl .on"), function (n) { n.focus({ preventScroll: true }); });
  }
  function rangeNode() {
    var g = el("div", "seg-ctl");
    g.setAttribute("role", "group");
    g.setAttribute("aria-label", "History range");
    P.RANGES.forEach(function (r) {
      var b = el("button", S.range === r[0] ? "on" : null, r[1]);
      b.setAttribute("type", "button");
      b.setAttribute("aria-pressed", S.range === r[0] ? "true" : "false");
      b.addEventListener("click", function () {
        S.range = r[0];
        try { window.localStorage.setItem(KEY_RANGE, r[0]); } catch (e) { /* kept for this visit */ }
        render(true);
        focusRange(body());
      });
      g.appendChild(b);
    });
    return g;
  }
  function hatch(share) {                      // the hatch over a column's bars, for its halted share
    if (!share) return null;
    var n = el("div", "pl-halt");
    n.style.width = (Math.round(Math.min(1, share) * 10000) / 100) + "%";
    return n;
  }
  function historyNode(d) {
    var HL = window.HaltLogic, halt = HL && S.ctx && S.ctx.halt ? S.ctx.halt() : null;       // V20 (H5): the owner's halt
    var h = P.history(d, S.range, halt ? function (a, b) { return HL.overlap(halt, a, b, d.now * 1000); } : null), name = P.RANGES.filter(function (r) { return r[0] === S.range; })[0][2];
    var y = append(el("div", "pl-y"), [h.top, 0].map(function (v) {
      var t = el("span", null, String(v)); t.style.bottom = (v ? 100 : 0) + "%"; return t; }));
    y.setAttribute("aria-hidden", "true");
    var cols = append(el("div", "pl-cols" + (h.unit === "day" ? " days" : "")), h.columns.map(function (c) {
      return append(el("div", "pl-c" + (c.none ? " none" : "") + (c.release ? " release" : "")), [
        append(label(el("div", "pl-stack"), c.title), c.bars.map(function (b) {
          var n = el("div", "pl-b is-" + b.state); n.style.height = b.pct.toFixed(2) + "%"; return n; }).concat([hatch(c.halted)])),
        el("span", "pl-x", c.label)]);
    }));
    cols.setAttribute("role", "group");
    cols.setAttribute("aria-label", h.note);
    h.columns.forEach(function (c, k) { cols.children[k].children[0].setAttribute("role", "img"); });
    var key = append(el("div", "pl-key"), P.STATES.map(function (s) {
      return append(el("span", "pl-mut"), [el("span", "pl-sw pl-b is-" + s), el("span", null, P.PAST_WORD[s])]);
    }).concat(h.missing ? [append(el("span", "pl-mut"), [el("span", "pl-sw none"), el("span", null, "not measured")])] : [])
      .concat(h.halted ? [append(el("span", "lg-halt-key pl-mut"), [el("i", "lg-halt"), el("span", null, HL.KEY)])] : []));
    return append(el("section", "pl-sec"), [head(name, h.note, rangeNode()),
      append(el("div", "pl-pn pl-hist"), [append(el("div", "pl-plot"), [y, cols]), key, el("p", "pl-mut", h.events)]),
      append(el("div", "pl-tiles pl-totals"), h.totals.map(function (t) { return tile(t); }))]);
  }

  function body() { return document.getElementById("body-places"); }
  function render(force) {
    var b = body();
    if (!b) return;
    var kept = S.doc && L && L.keptNote ? L.keptNote(S.doc, S.ctx ? S.ctx.now() : null) : "";
    var sign = JSON.stringify([S.doc, S.error, S.range, kept, S.ctx && S.ctx.halt ? S.ctx.halt() : null]);
    if (!force && sign === S.drawn) return;          // the same screen: focus and scroll stay
    S.drawn = sign;
    var at = document.activeElement, was = at && at.className === "pl-order" ? at.textContent : null;
    var onRange = !!at && !was && b.querySelectorAll && Array.prototype.indexOf.call(b.querySelectorAll(".seg-ctl button"), at) !== -1;
    clear(b);
    if (!S.doc) { b.appendChild(el("p", "pl-mut", S.error ? "Places unavailable: " + S.error : "Reading the places…")); return; }
    var d = S.doc, still = P.status(d), tones = { working: 1, lent: 1 };
    append(b, [
      S.error ? el("p", "pl-bad", "Not read again since " + P.clock(d, d.now) + ": " + S.error) : null,
      still ? el("p", still.bad ? "pl-bad" : null, still.text) : null,
      append(el("div", "pl-tiles"), P.counts(d).map(function (t) { return tile(t, tones[t.key]); })),
      append(el("section", "pl-sec"), [head("Where every place is", d.why || (d.ceiling ? null : "Each trade has its own place; extra places are off")),
        append(el("div", "pl-flow"), [poolNode(d), arrow(false), tradesNode(d), arrow(d.counts.lent > 0), inspectorNode(d)]),
        el("p", "pl-mut", "As read at " + (d.now_iso || "").slice(11, 19) + "." + (kept ? " " + kept : ""))]),
      historyNode(d)]);
    if (was && b.querySelectorAll) Array.prototype.forEach.call(b.querySelectorAll(".pl-order"), function (n) {
      if (n.textContent === was) n.focus({ preventScroll: true }); });
    if (onRange) focusRange(b);
  }

  function fetchDoc() {
    if (typeof fetch !== "function") return;
    var seq = ++S.seq;
    S.readAt = S.ctx ? S.ctx.mono() : 0;
    fetch("/api/places", { cache: "no-store" }).then(function (r) {
      return r.json().then(function (j) { return j; }, function () { return null; }).then(function (j) {
        if (!r.ok) throw new Error((j && j.error) || "status " + r.status);
        return j;
      });
    }).then(function (d) {
      if (seq !== S.seq) return;
      if (!d || !d.counts || !d.ranges) throw new Error("bad places document");
      S.doc = d; S.error = null;
      render();
    }).catch(function (e) {
      if (seq !== S.seq) return;
      S.error = (e && e.message) || "unavailable";
      render();
    });
  }
  function show(ctx) {
    S.ctx = ctx;
    if (S.readAt === null || ctx.mono() - S.readAt > RELOAD_MS) fetchDoc();
    render();
  }
  function hide() { /* nothing runs while hidden */ }
  function tick(ctx) { S.ctx = ctx; if (S.readAt === null || ctx.mono() - S.readAt > RELOAD_MS) fetchDoc(); }

  window.FleetPlaces = { show: show, hide: hide, tick: tick };
})();
