// The Design screen (v17.2, K3): pure functions over GET /api/design, which the collector builds from the vault's
// Questions/<goal>/ notes in the Roadmap's own pass. How well each phase was designed before it was built: gaps found in
// build per requirement, the catch rate (the review's share), the kinds that keep getting through, the current goal's
// open questions, and whether the next goal is ready. Counts, titles and paths only. No DOM. Browser:
// window.DesignLogic; node: module.exports.
(function () {
  "use strict";
  var DASH = "—";
  function num(x, d) { return x === null || x === undefined ? DASH : x.toFixed(d === undefined ? 2 : d); }

  function headline(doc) {
    var h = (doc && doc.headline) || {};
    if (!h.current && !h.last) return { text: "No phase under way yet.", change: "", tone: "flat" };
    var change = "";
    if (h.change !== null && h.change !== undefined && h.last) {
      change = (h.change <= 0 ? "▼ " : "▲ +") + Math.round(Math.abs(h.change) * 100) + "% against " + h.last.goal;
    }
    return { text: h.text, change: change, tone: h.change == null ? "flat" : h.change <= 0 ? "good" : "bad" };
  }

  function phaseRows(doc) {
    return ((doc && doc.phases) || []).map(function (r) {
      return { goal: r.goal, title: r.title || "", phase: r.phase || "", place: r.place, requirements: r.requirements == null ? DASH : String(r.requirements),
        review: String(r.review || 0), build: String(r.build || 0), perReq: num(r.per_req),
        catchRate: r.catch_rate == null || r.place === "planned" ? DASH : Math.round(r.catch_rate * 100) + "%",
        hunt: r.gap_hunt === null || r.gap_hunt === undefined ? DASH : r.gap_hunt ? "yes" : "no",
        state: r.frozen ? "final" : r.place === "planned" ? "planned" : "so far",
        backfilledText: r.backfilled ? r.backfilled + " backfilled" : "",
        href: "#/design?goal=" + encodeURIComponent(r.goal) };
    });
  }

  // a round top for an axis and its ticks, three or four steps (the Efficiency chart's rule, for per-requirement values)
  var STEPS = [1, 2, 2.5, 5];
  function axis(max) {
    var step = 1, n = 1;
    if (max > 0) {
      search: for (var e = Math.floor(Math.log10(max)) - 1; e < 20; e++) {
        for (var i = 0; i < STEPS.length; i++) {
          var s = STEPS[i] * Math.pow(10, e), m = Math.ceil(max / s - 1e-9);
          if (m <= 3) { step = s; n = Math.max(m, 2); break search; }
        }
      }
    }
    var ticks = [];
    for (var t = 0; t <= n; t++) ticks.push({ value: t * step, label: (t * step).toFixed(2), pct: t / n * 100 });
    return { top: step * n, ticks: ticks };
  }

  // build-found gaps per requirement over the phases (finished and current), a line per kind; the review of #23 (item
  // 3): an axis with values, and the first and last phase labelled
  function kindChart(doc) {
    var k = (doc && doc.kinds) || { order: [], phases: [] };
    var phases = k.phases || [], n = phases.length, max = 0;
    phases.forEach(function (p) { (k.order || []).forEach(function (kind) { max = Math.max(max, (p.per_req || {})[kind] || 0); }); });
    var ax = axis(max), top = max > 0 ? ax.top : 0;
    return { phases: phases.map(function (p) { return p.goal; }), top: top, ticks: ax.ticks, through: (k.through || []).slice(),
      labels: n ? { first: phases[0].goal, last: phases[n - 1].goal } : { first: "", last: "" },
      series: (k.order || []).map(function (kind) {
        return { kind: kind, through: (k.through || []).indexOf(kind) !== -1, points: phases.map(function (p, i) {
          var v = (p.per_req || {})[kind];
          return { goal: p.goal, value: v == null ? null : v, x: n ? (i + 0.5) / n * 100 : 50, y: top && v ? v / top * 100 : 0 };
        }) };
      }) };
  }
  // the selected phase: each kind's review and build counts, and the flag
  function kindTable(doc, goal) {
    var k = (doc && doc.kinds) || { order: [], phases: [] };
    var p = (k.phases || []).filter(function (x) { return x.goal === goal; })[0] || { build: {}, review: {} };
    return (k.order || []).map(function (kind) {
      return { kind: kind, review: p.review[kind] || 0, build: p.build[kind] || 0, through: (k.through || []).indexOf(kind) !== -1 };
    });
  }
  function throughText(doc) {
    var t = ((doc && doc.kinds) || {}).through || [];
    return t.length ? "keeps getting through: " + t.join(", ") + " — a step for method/gap-hunt.md (step 9)" : "";
  }

  function openRows(doc) {
    return ((doc && doc.open) || []).map(function (q) {
      return { title: q.title, kind: q.kind || "no kind", found: q.found ? "found in " + q.found : "found: not said",
        age: (q.age_days || 0) + " d", path: q.rel,
        tasks: (q.tasks || []).map(function (t) { return { id: t, href: "#/board/" + encodeURIComponent(t) }; }) };
    });
  }

  function nextView(doc) {
    var n = doc && doc.next;
    if (!n) return null;
    var r = n.review || {};
    var review = !r.exists ? "readiness review: not written" : "readiness review: written, " +
      (r.open_items ? r.open_items + (r.open_items === 1 ? " open item" : " open items") : "no open item") + ", " +
      (r.reviewed ? "signed off " + r.reviewed : "not signed off");
    var kinds = (n.kinds || []).map(function (k) { return k[0] + " " + k[1]; }).join(" · ");
    var owner = (n.owner_items || []).map(function (o) { return o.part + ": " + o.what; }).join(" · ");
    var ready = r.exists && !r.open_items && r.reviewed && n.gap_hunt;
    return { title: "Next: " + n.goal + (n.title ? " · " + n.title : ""), tone: ready ? "good" : "bad",
      lines: [review, "gap hunt: " + (n.gap_hunt ? "run" : "not run"), "gaps found so far: " + (kinds || "none"),
        "owner items: " + (owner || "none named")] };
  }

  function goalOf(route) { return (route && route.query && route.query.goal) || null; }

  // v18.5 (K2): the record of defaults against rulings, a row per goal and kind, goals then kinds in order
  function defaultsRows(doc) {
    var d = (doc && doc.defaults) || {}, out = [];
    Object.keys(d).sort().forEach(function (goal) {
      Object.keys(d[goal]).sort().forEach(function (kind) {
        var r = d[goal][kind];
        out.push({ goal: goal, kind: kind, made: r.made, confirmed: r.confirmed, overturned: r.overturned,
          median: r.median_hours === null || r.median_hours === undefined ? "-" : r.median_hours + " h" });
      });
    });
    return out;
  }
  var api = { defaultsRows: defaultsRows, headline: headline, phaseRows: phaseRows, kindChart: kindChart, kindTable: kindTable, throughText: throughText,
    openRows: openRows, nextView: nextView, goalOf: goalOf };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else window.DesignLogic = api;
})();
