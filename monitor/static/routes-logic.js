// Routes (v15.4, K2): who writes to whom, by factory release, on the Mail screen. Pure logic, no DOM: the panel's state
// (which period each side shows, what is read next), the shared colour scale, and each matrix's rows, cells and lines
// below. static/routes.js draws it; tests/routes.test.js tests this file in node.
(function (root) {
  "use strict";
  var LEVELS = 5;

  // The two sides' defaults: the left the version before the current one, the right current, since the last install.
  function defaults(periods) {
    var ids = (periods || []).map(function (p) { return p.id; });
    if (!ids.length) return { left: null, right: null };
    var right = ids.indexOf("current") >= 0 ? "current" : ids[ids.length - 1];
    var at = ids.indexOf(right);
    return { left: at > 0 ? ids[at - 1] : right, right: right };
  }

  function initial() {
    return { state: "idle", periods: [], left: null, right: null, docs: {}, errors: {}, asked: {} };
  }

  // action: {type: "doc", side, doc} | {type: "error", side, text} | {type: "pick", side, id}
  function reduce(s, a) {
    var n = { state: s.state, periods: s.periods, left: s.left, right: s.right, docs: Object.assign({}, s.docs),
      errors: Object.assign({}, s.errors), asked: Object.assign({}, s.asked) };
    if (a.type === "doc") {
      if (a.doc && a.doc.periods) {
        n.periods = a.doc.periods;
        if (n.left === null && n.right === null) {
          var d = defaults(n.periods);
          n.left = d.left; n.right = d.right;
        }
      }
      n.docs[a.side] = a.doc;
      n.asked[a.side] = a.doc ? a.doc.period : null;
      delete n.errors[a.side];
      // a side whose period this document is takes it too
      ["left", "right"].forEach(function (side) {
        if (side !== a.side && a.doc && n[side] === a.doc.period) { n.docs[side] = a.doc; n.asked[side] = a.doc.period; }
      });
    } else if (a.type === "error") {
      n.errors[a.side] = a.text;
      n.asked[a.side] = n[a.side];
    } else if (a.type === "pick") {
      n[a.side] = a.id;
      delete n.errors[a.side];
      if (!n.docs[a.side] || n.docs[a.side].period !== a.id) n.asked[a.side] = null;
      var other = a.side === "left" ? "right" : "left";
      if (n.docs[other] && n.docs[other].period === a.id) { n.docs[a.side] = n.docs[other]; n.asked[a.side] = a.id; }
    }
    n.state = wanted(n).length || !n.docs.left || !n.docs.right ? (n.periods.length ? "reading" : "idle") : "ready";
    if (!wanted(n).length && n.docs.left && n.docs.right) n.state = "ready";
    return n;
  }

  // The sides whose period has not been read yet (an error is not read again until the next pick)
  function wanted(s) {
    if (!s.periods.length) return [];
    return ["left", "right"].filter(function (side) {
      return s[side] !== null && s.asked[side] !== s[side];
    });
  }

  function query(id) { return "?period=" + encodeURIComponent(id); }

  // the value a cell is coloured by: letters per working day, or the raw count in a period with no whole working day
  function value(doc, c) { return doc.partial ? c.n : c.per_day; }

  // One scale shared by both matrices, so they compare by eye
  function scale(docs) {
    var max = 0;
    (docs || []).forEach(function (d) {
      if (!d) return;
      (d.cells || []).forEach(function (c) { var v = value(d, c); if (v && v > max) max = v; });
    });
    return max;
  }

  function plural(n, one, many) { return n + " " + (n === 1 ? one : many); }

  function hoursText(h) { return (Math.round(h * 10) / 10) + (h === 1 ? " hour" : " hours"); }

  function matrix(doc, max) {
    var by = {};
    (doc.cells || []).forEach(function (c) { by[c.from + "\u0000" + c.to] = c; });
    var cols = (doc.mailboxes || []).slice();
    var rows = (doc.senders || []).map(function (s) {
      return { sender: s, cells: cols.map(function (to) {
        var c = by[s + "\u0000" + to];
        if (!c) return { to: to, text: "", level: 0, title: s + " → " + to + ": none" };
        var v = value(doc, c);
        var level = v && max ? Math.min(LEVELS, Math.max(1, Math.ceil(v / max * LEVELS))) : 0;
        var title = s + " → " + to + ": " + plural(c.n, "letter", "letters") +
          (doc.partial ? "" : ", " + c.wd + " on " + plural(doc.working_days, "working day", "working days"));
        return { to: to, text: doc.partial ? String(c.n) : (v === null || v === undefined ? "" : v.toFixed(1)),
          level: level, title: title };
      }) };
    });
    var summary = [], now = doc.period === "current";
    if (!doc.total) summary.push("no letters " + (now ? "so far, " : "") + "in " + hoursText(doc.hours));
    else {
      summary.push(doc.partial ? plural(doc.total, "letter", "letters") + (now ? " so far," : "") + " in " + hoursText(doc.hours)
        : doc.per_working_day.toFixed(1) + " letters per working day (" + plural(doc.working_days, "working day", "working days") + ")");
      if (doc.owner_share !== null && doc.owner_share !== undefined) summary.push(Math.round(doc.owner_share * 100) + "% filed to " + doc.owner);
      if (doc.busiest) summary.push("busiest: " + doc.busiest.from + " → " + doc.busiest.to + ", " + doc.busiest.n);
    }
    return { cols: cols, rows: rows, partial: !!doc.partial,
      note: !doc.partial ? null : now ? "so far, " + hoursText(doc.hours) + ": raw counts, no whole working day yet"
        : hoursText(doc.hours) + ": raw counts, no whole working day",
      summary: summary };
  }

  // The dropdown: each period by its release; current with its own and the hours since the install
  function options(periods) {
    return (periods || []).map(function (p) {
      if (p.id === "current") {
        return { id: p.id, label: "current" + (p.release ? " (" + p.release + ")" : "") + " · since the install, " +
          Math.round(p.hours) + " h" };
      }
      return { id: p.id, label: p.id + " · " + Math.round(p.hours) + " h · " + plural(p.working_days, "working day", "working days") };
    });
  }

  var api = { defaults: defaults, initial: initial, reduce: reduce, wanted: wanted, query: query, scale: scale,
    matrix: matrix, options: options, LEVELS: LEVELS };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.RoutesLogic = api;
})(this);
