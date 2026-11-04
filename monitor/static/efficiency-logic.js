// The Efficiency screen (v15, K5): pure functions over the /api/efficiency document, and the screen's state (the agents'
// table's sort and the trades opened). No DOM. Browser: window.EfficiencyLogic; node: module.exports.
(function () {
  "use strict";
  // The activities in a fixed order, so a day's bar reads the same way every day; rework apart, in the danger colour.
  var ACTIVITIES = ["code", "tests", "review", "orientation", "spec", "mail", "setup", "startup", "other", "rework"];
  var COLUMNS = ["agent", "model", "done", "per_req", "rework", "mistakes", "overhead"];

  function k(n) {
    if (n === null || n === undefined || !isFinite(n)) return "—";
    var a = Math.abs(n);
    if (a >= 1e6) return trim((n / 1e6).toFixed(2)) + "M";
    if (a >= 1e3) return trim((n / 1e3).toFixed(1)) + "k";
    return String(Math.round(n));
  }
  function trim(s) { return s.indexOf(".") === -1 ? s : s.replace(/0+$/, "").replace(/\.$/, ""); }
  function pct(x) { return x === null || x === undefined ? "—" : trim((x * 100).toFixed(1)) + "%"; }
  function sig(x) { return x === 0 ? "0" : String(Number(x.toPrecision(2))); }
  function minus(s) { return s.replace("-", "−"); }

  // ---------------------------------------------------------------- 1. the headline
  function headline(doc) {
    var h = (doc && doc.headline) || {}, t = h.this || {}, f = (doc && doc.fit) || {};
    var change = h.change === null || h.change === undefined ? (t.per_req == null ? "no requirement proven yet this week" : "nothing to compare with last week")
      : (h.change < 0 ? "▼ " : "▲ +") + minus(Math.round(h.change * 100) + "%") + " from last week";
    var shown = t.share ? sig(t.share.pct) : "", places = shown.indexOf(".") === -1 ? 0 : shown.length - shown.indexOf(".") - 1;
    // the error bar to the same places as the figure it qualifies
    var share = t.share ? "≈ " + shown + "% of the week" + (t.share.err != null ? " ± " + t.share.err.toFixed(places) : "") +
      " (r² " + t.share.r2.toFixed(2) + ", " + t.share.n + " readings)"
      : "share of the week: " + (f.reason || "no requirement to price yet");
    return { value: k(t.per_req), unit: "weighted tokens per requirement proven", change: change,
      tone: h.change == null ? "flat" : h.change <= 0 ? "good" : "bad", share: share,
      perTask: k(t.per_task) + " per task done", last: k((h.last || {}).per_req) + " last week" };
  }

  // ---------------------------------------------------------------- 2. where the tokens went
  function bars(doc) {
    return ((doc && doc.days) || []).map(function (d) {
      var total = 0;
      Object.keys(d.by).forEach(function (a) { total += d.by[a]; });
      var parts = ACTIVITIES.filter(function (a) { return d.by[a] > 0; }).map(function (a) {
        return { activity: a, share: total ? d.by[a] / total : 0, weighted: d.by[a], cls: "a-" + a + (a === "rework" ? " danger" : "") };
      });
      return { day: d.day, total: total, parts: parts };
    });
  }

  // ---------------------------------------------------------------- 3. the agents
  function initial() { return { sort: "weighted", dir: -1, open: {} }; }
  function sortBy(s, key) {
    var same = s.sort === key;
    return { sort: key, dir: same ? -s.dir : (key === "agent" || key === "model" ? 1 : -1), open: s.open };
  }
  function toggle(s, agent) {
    var open = {};
    Object.keys(s.open).forEach(function (a) { open[a] = s.open[a]; });
    open[agent] = !open[agent];
    return { sort: s.sort, dir: s.dir, open: open };
  }
  function mistakesText(m) {
    var keys = Object.keys(m || {});
    return keys.length ? keys.map(function (x) { return x + " " + m[x]; }).join(" · ") : "";
  }
  function value(a, key) {
    if (key === "agent") return a.agent;
    if (key === "model") return a.model || "";
    if (key === "done") return a.proven;
    if (key === "rework") return a.rework_share;
    if (key === "mistakes") return a.mistakes_per_10;
    if (key === "overhead") return a.overhead_share;
    return a[key];
  }
  function rows(doc, s) {
    var list = ((doc && doc.agents) || []).slice();
    list.sort(function (a, b) {
      var x = value(a, s.sort), y = value(b, s.sort);
      if (x == null && y == null) return a.agent < b.agent ? -1 : 1;
      if (x == null) return 1;                       // no figure sorts last, either way
      if (y == null) return -1;
      if (x < y) return -s.dir;
      if (x > y) return s.dir;
      return a.agent < b.agent ? -1 : 1;
    });
    var out = [];
    list.forEach(function (a) {
      var open = !!s.open[a.agent] && (a.subs || []).length > 0;
      out.push({ name: a.agent, sub: false, canOpen: (a.subs || []).length > 0, open: open, model: a.model || "—",
        done: a.tasks + (a.tasks === 1 ? " task" : " tasks") + " · " + a.proven + (a.proven === 1 ? " requirement" : " requirements"),
        perReq: k(a.per_req), perReqTitle: k(a.per_task) + " per task", rework: pct(a.rework_share),
        mistakes: a.mistakes_per_10 == null ? "—" : trim(a.mistakes_per_10.toFixed(1)) + " per 10 tasks", mistakesTitle: mistakesText(a.mistakes),
        overhead: pct(a.overhead_share), spark: (a.weeks || []).map(function (w) { return w.per_req; }) });
      if (open) {
        a.subs.forEach(function (sb) {
          out.push({ name: sb.sub, sub: true, parent: a.agent, canOpen: false, open: false, model: sb.model || "—",
            done: "", perReq: k(sb.per_req), perReqTitle: "", rework: pct((sb.activities || {}).rework / sb.weighted || 0),
            mistakes: mistakesText(sb.mistakes) || "—", mistakesTitle: "", overhead: "",
            mix: ACTIVITIES.filter(function (x) { return (sb.activities || {})[x] > 0; }).map(function (x) {
              return { activity: x, share: sb.activities[x] / (sb.weighted || 1) };
            }), spark: [] });
        });
      }
    });
    return out;
  }

  // ---------------------------------------------------------------- 4. model changes and trials
  function models(doc) {
    var changes = ((doc && doc.models) || []).map(function (c) {
      var b = c.before || {}, a = c.after || {};
      var n = function (x) { return x == null ? "—" : trim(Number(x).toFixed(1)); };
      return { title: c.agent + (c.sub ? "." + c.sub : "") + " · " + c.from + " → " + c.to + " · " + c.day,
        verdict: c.verdict, rows: [["tokens per requirement", k(b.per_req), k(a.per_req)],
          ["rework share", pct(b.rework_share), pct(a.rework_share)], ["mistakes per 10 tasks", n(b.mistakes_per_10), n(a.mistakes_per_10)]] };
    });
    var trials = ((doc && doc.trials) || []).map(function (t) {
      return t.agent + (t.sub ? "." + t.sub : "") + " on " + t.during + " (its own " + t.before + ")";
    });
    return { changes: changes, trials: trials };
  }

  // ---------------------------------------------------------------- 5. startup, 6. outside the fleet
  function startup(doc) {
    return ((doc && doc.startup) || []).map(function (s) {
      return { agent: s.agent, text: k(s.per_start) + " per start · " + s.starts + (s.starts === 1 ? " start" : " starts") };
    });
  }
  function residual(doc) {
    return ((doc && doc.residual) || []).map(function (r) {
      return { week: r.week, text: r.over ? "0 (the fit gives the fleet more than the meter read)" : trim(r.pct.toFixed(2)) + " points" };
    });
  }
  function footer(doc) { return "Weights: " + ((doc && doc.weights) || "—"); }
  function approximate(doc) { return ((doc && doc.approximate) || []).slice(); }

  var api = { ACTIVITIES: ACTIVITIES, COLUMNS: COLUMNS, k: k, pct: pct, headline: headline, bars: bars, initial: initial,
    sortBy: sortBy, toggle: toggle, rows: rows, models: models, startup: startup, residual: residual, footer: footer,
    approximate: approximate };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else window.EfficiencyLogic = api;
})();
