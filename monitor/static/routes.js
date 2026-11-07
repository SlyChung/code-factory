// Routes (v15.4, K2): a panel on the Mail screen, under the inbox: who writes to whom, sender by mailbox, under two
// factory releases side by side, each with a dropdown of periods. Reads GET /api/routes?period=<id>; the logic (state,
// shared scale, cells, the lines below) is static/routes-logic.js. createElement only (no markup strings); nothing
// animates. app.js calls FleetRoutes.mount(host) once, when the Mail screen is built.
(function () {
  "use strict";
  var R = window.RoutesLogic;
  var RELOAD_MS = 300000;

  function el(tag, cls, text) { var n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; }
  function append(p, kids) { kids.forEach(function (k) { if (k) p.appendChild(typeof k === "string" ? document.createTextNode(k) : k); }); return p; }
  function clear(n) { while (n.firstChild) n.removeChild(n.firstChild); }

  var S = { s: R.initial(), dom: null, timer: null };

  function read(side, id) {
    if (typeof fetch !== "function") return;
    S.s.asked[side] = id === null ? "current" : id;       // asked: not again until it answers
    fetch("/api/routes" + (id === null ? "" : R.query(id)), { cache: "no-store" }).then(function (r) {
      return r.json().then(function (body) { return { ok: r.ok, body: body }; });
    }).then(function (got) {
      S.s = got.ok ? R.reduce(S.s, { type: "doc", side: side, doc: got.body })
        : R.reduce(S.s, { type: "error", side: side, text: (got.body && got.body.error) || "the routes could not be read" });
      next();
    }, function () {
      S.s = R.reduce(S.s, { type: "error", side: side, text: "the routes could not be read" });
      next();
    });
  }

  function next() {
    R.wanted(S.s).forEach(function (side) { read(side, S.s[side]); });
    draw();
  }

  function side(name) {
    var box = el("div", "rt-side");
    var sel = el("select", "rt-sel");
    sel.setAttribute("aria-label", (name === "left" ? "Left" : "Right") + " period");
    sel.addEventListener("change", function () { S.s = R.reduce(S.s, { type: "pick", side: name, id: sel.value }); next(); });
    var note = el("p", "rt-note");
    var table = el("table", "rt-m");
    var sum = el("ul", "rt-sum");
    append(box, [sel, note, table, sum]);
    return { root: box, sel: sel, note: note, table: table, sum: sum };
  }

  function drawSide(d, name, max) {
    var doc = S.s.docs[name], err = S.s.errors[name];
    clear(d.sel);
    R.options(S.s.periods).forEach(function (o) {
      var opt = el("option", null, o.label);
      opt.value = o.id;
      if (o.id === S.s[name]) opt.selected = true;
      d.sel.appendChild(opt);
    });
    clear(d.table); clear(d.sum);
    d.note.textContent = err || (doc && doc.period === S.s[name] ? "" : "reading…");
    if (!doc || err || doc.period !== S.s[name]) return;
    var m = R.matrix(doc, max);
    d.note.textContent = m.note || "letters per working day; hover for the count";
    var head = el("tr");
    append(head, [el("th", "rt-corner", "from ↓ to →")].concat(m.cols.map(function (c) { return el("th", "rt-col", c); })));
    var thead = el("thead"); thead.appendChild(head);
    var tbody = el("tbody");
    m.rows.forEach(function (r) {
      var tr = el("tr");
      tr.appendChild(el("th", "rt-row", r.sender));
      r.cells.forEach(function (c) {
        var td = el("td", "rt-c l" + c.level, c.text);
        td.title = c.title;
        tr.appendChild(td);
      });
      tbody.appendChild(tr);
    });
    if (!m.rows.length) {
      var tr = el("tr"); tr.appendChild(el("td", "rt-empty", "no letters in this period")); tbody.appendChild(tr);
    }
    append(d.table, [thead, tbody]);
    m.summary.forEach(function (line) { d.sum.appendChild(el("li", null, line)); });
  }

  function draw() {
    if (!S.dom) return;
    var max = R.scale([S.s.docs.left, S.s.docs.right]);
    drawSide(S.dom.left, "left", max);
    drawSide(S.dom.right, "right", max);
  }

  function mount(host) {
    var sec = el("section", "routes");
    sec.setAttribute("aria-label", "Routes");
    var head = el("div", "rt-head");
    append(head, [el("h2", null, "Routes"), el("span", "rt-sub", "who writes to whom, under each factory version, on one scale")]);
    S.dom = { left: side("left"), right: side("right") };
    append(sec, [head, append(el("div", "rt-pair"), [S.dom.left.root, S.dom.right.root])]);
    host.appendChild(sec);
    S.s = R.initial();
    read("right", null);                                   // current, which names every period
    if (S.timer === null && typeof setInterval === "function") {
      S.timer = setInterval(function () {                  // a new install or a day's letters: read both again
        S.s = R.reduce(S.s, { type: "pick", side: "left", id: S.s.left });
        S.s.asked = {};
        next();
      }, RELOAD_MS);
    }
  }

  window.FleetRoutes = { mount: mount };
})();
