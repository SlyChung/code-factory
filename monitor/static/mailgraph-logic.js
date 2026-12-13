// v17.5 (K3): "Mail between agents", the Mail screen's graph: every agent a node, a link wherever mail is open between
// two of them. Pure functions over the snapshot's `factory` block and `mail_edges` (the collector's, counts and times
// only), and the layout as a small force simulation that is a pure function of its inputs and a step count. No DOM, no
// clock, no randomness. Browser: window.MailGraph; node: module.exports.
(function () {
  "use strict";
  var HALT = typeof module !== "undefined" && module.exports ? require("./halt-logic.js") : window.HaltLogic;   // V20 (H5)
  var CORE = ["vault", "orchestrator", "inspector"];        // near the middle when the graph opens
  var VIEW_KEY = "fleet.mail.view", PLACES_KEY = "fleet.mail.places";
  var LIST_BELOW = 720;                                     // px: under this the panel shows the list
  var R = 22;                                               // a node's radius, px (the owner's 26)
  var WIDTH = { base: 1.5, per: 1, cap: 7 };
  var LABEL = 22;                                           // px under a node for its name                // a link's stroke: 1.5 px for one letter, +1 a letter, to 7

  function ms(iso) { var t = Date.parse(iso); return isNaN(t) ? null : t; }
  function num(v, d) { return typeof v === "number" && isFinite(v) ? v : d; }

  // "37 m", "4 h", "2 d": the strip's and the list's ages (whole units, never rounded up)
  function age(sec) {
    sec = Math.max(0, Math.floor(sec));
    if (sec < 3600) return Math.max(1, Math.floor(sec / 60)) + " m";
    if (sec < 86400) return Math.floor(sec / 3600) + " h";
    return Math.floor(sec / 86400) + " d";
  }
  function plural(n, one) { return n + " " + one + (n === 1 ? "" : "s"); }
  function linkWidth(count) { return Math.min(WIDTH.cap, WIDTH.base + WIDTH.per * Math.max(0, count - 1)); }

  // ---------------------------------------------------------------- nodes and links
  // snap: {factory: {owner, roster, outside, mailboxes, waiting_stale_days, mail_old_hours}, mail_edges}. opts.all: the
  // letters older than waiting_stale_days too. -> {nodes, links, edges (= links, for the trace), hidden, owner}.
  function graph(snap, nowMs, opts) {
    var f = (snap && snap.factory) || {}, owner = (f.owner && f.owner.mailbox) || "owner";
    var staleSec = num(f.waiting_stale_days, 7) * 86400, oldSec = num(f.mail_old_hours, 24) * 3600;
    var roster = (Array.isArray(f.roster) ? f.roster : []).filter(function (r) { return r && typeof r.name === "string"; });
    var kinds = {}, order = [];
    roster.forEach(function (r) { kinds[r.name] = r.kind || "agent"; order.push(r.name); });
    (Array.isArray(f.outside) ? f.outside : []).forEach(function (o) {
      if (o && typeof o.name === "string" && kinds[o.name] === undefined) { kinds[o.name] = o.kind || "agent"; order.push(o.name); }
    });
    var hidden = { links: 0, letters: 0, days: num(f.waiting_stale_days, 7) };
    var links = [];
    ((snap && snap.mail_edges) || []).forEach(function (e) {
      if (!e || typeof e.from !== "string" || typeof e.to !== "string" || !(e.count > 0)) return;
      var letters = Array.isArray(e.letters) ? e.letters : [];
      var count = e.count, unread = e.unread, read = e.read, oldest = ms(e.oldest), oldestUnread = ms(e.oldest_unread);
      if (!(opts && opts.all) && letters.length) {
        var fresh = letters.filter(function (x) { var t = ms(x.t); return t !== null && (nowMs - t) / 1000 <= staleSec; });
        var gone = letters.length - fresh.length;
        if (gone) {
          hidden.letters += gone;
          count -= gone;
          if (typeof unread === "number") {
            var goneUnread = letters.filter(function (x) { return fresh.indexOf(x) === -1 && x.unread; }).length;
            unread -= goneUnread; read -= gone - goneUnread;
          }
          oldest = fresh.length ? ms(fresh[0].t) : null;
          var fu = fresh.filter(function (x) { return x.unread; })[0];
          oldestUnread = fu ? ms(fu.t) : null;
        }
        if (count <= 0) { hidden.links += 1; return; }
      }
      var ageSec = oldest === null ? 0 : Math.max(0, (nowMs - oldest) / 1000);
      // V20 (H5): red on the time waited, halted time left out (the age shown stays the letter's own); a letter
      // waiting on the owner on its own age, halt or not: the owner was not halted (H-12 of the halt review)
      var waitSec = oldest === null || !HALT || e.to === owner ? ageSec : HALT.waited(snap.halt, oldest, nowMs) / 1000;
      links.push({ key: e.from + ">" + e.to, from: e.from, to: e.to, count: count, owed: num(e.owed, 0),
        unread: typeof unread === "number" ? unread : null, read: typeof read === "number" ? read : null,
        ageSec: ageSec, unreadSec: oldestUnread === null ? null : Math.max(0, (nowMs - oldestUnread) / 1000),
        width: linkWidth(count), red: waitSec > oldSec, loop: false, bow: 0 });
    });
    var byKey = {};
    links.forEach(function (l) { byKey[l.key] = l; });
    links.forEach(function (l) { if (byKey[l.to + ">" + l.from]) l.bow = 1; });   // both ways: two links, bowed apart
    // a loop (as find_loops): an agent -> agent link whose recipient reaches its sender back through agent links
    var agentLinks = links.filter(function (l) { return kinds[l.from] !== undefined && kinds[l.to] !== undefined; });
    var next = {};
    agentLinks.forEach(function (l) { (next[l.from] = next[l.from] || []).push(l.to); });
    function reaches(a, b) {
      var seen = {}, todo = [a];
      while (todo.length) {
        var x = todo.pop();
        if (x === b) return true;
        if (seen[x]) continue;
        seen[x] = true;
        (next[x] || []).forEach(function (y) { todo.push(y); });
      }
      return false;
    }
    agentLinks.forEach(function (l) { if (reaches(l.to, l.from)) { l.loop = true; l.red = true; } });
    var linked = {};
    links.forEach(function (l) { linked[l.from] = true; linked[l.to] = true; });
    var nodes = [{ id: owner, kind: "you", title: "you" }];
    order.forEach(function (id) { if (id !== owner) nodes.push({ id: id, kind: "agent", title: kinds[id] }); });
    var sessions = Object.keys(linked).filter(function (id) { return id !== owner && kinds[id] === undefined; }).sort();
    sessions.forEach(function (id) { nodes.push({ id: id, kind: "session", title: "design session" }); });
    nodes.forEach(function (n) {
      n.linked = !!linked[n.id];
      n.dim = !n.linked;
      n.r = n.kind === "you" ? R + 4 : R;
      n.accent = n.kind === "you" && links.some(function (l) { return l.to === owner; });
      n.core = CORE.indexOf(n.id) !== -1;
    });
    links.sort(function (a, b) { return b.ageSec - a.ageSec || (a.key < b.key ? -1 : 1); });
    return { nodes: nodes, links: links, edges: links, hidden: hidden, owner: owner };
  }

  // a link's travelling dot: while it holds an unread letter, and never under reduced motion
  function dot(link, reduced) { return !reduced && typeof link.unread === "number" && link.unread > 0; }

  // ---------------------------------------------------------------- layout: settle, then drift
  // The panel's height for n nodes: at least 440 px, growing with the graph.
  function height(n) { return Math.max(440, Math.round(110 * Math.sqrt(Math.max(1, n)))); }

  // Starting places, fixed by the roster's order: the core three near the middle, everyone else on a ring in order.
  function initialPlaces(nodes, w, h) {
    var cx = w / 2, cy = h / 2, ring = Math.min(w, h) * 0.4, inner = Math.min(w, h) * 0.12, out = {};
    var core = nodes.filter(function (n) { return n.core; }), rest = nodes.filter(function (n) { return !n.core; });
    core.forEach(function (n, i) {
      var a = -Math.PI / 2 + i * 2 * Math.PI / Math.max(1, core.length);
      out[n.id] = { x: cx + inner * Math.cos(a), y: cy + inner * Math.sin(a) };
    });
    rest.forEach(function (n, i) {
      var a = -Math.PI / 2 + (i + 0.5) * 2 * Math.PI / Math.max(1, rest.length);
      out[n.id] = { x: cx + ring * Math.cos(a), y: cy + ring * 0.85 * Math.sin(a) };
    });
    return out;
  }

  // state: {w, h, nodes: [{id, x, y, vx, vy, r, linked, pinned}], links: [{from, to}]}. pinned: {id: {x, y}} for the
  // nodes the owner dragged (they stay put); prev: {id: {x, y}} to start from (a wake), else the starting places.
  function start(g, w, h, pinned, prev) {
    var init = initialPlaces(g.nodes, w, h), pin = pinned || {};
    return { w: w, h: h, steps: 0, settled: false, links: g.links.map(function (l) { return { from: l.from, to: l.to }; }),
      nodes: g.nodes.map(function (n) {
        var p = pin[n.id] || (prev && prev[n.id]) || init[n.id];
        return { id: n.id, x: p.x, y: p.y, vx: 0, vy: 0, r: n.r || R, linked: !!n.linked, pinned: !!pin[n.id] };
      }) };
  }
  var FORCE = { repel: 9000, spring: 0.02, rest: 150, ring: 0.03, center: 0.004, damp: 0.82, gap: 10, maxV: 30,
    settle: 0.02 };
  // One step. -> the state's energy after it (the sum of the squared speeds).
  function step(s) {
    var N = s.nodes, at = {}, cx = s.w / 2, cy = s.h / 2, ringR = Math.min(s.w, s.h) * 0.42;
    N.forEach(function (n, i) { at[n.id] = i; n.fx = 0; n.fy = 0; });
    for (var i = 0; i < N.length; i++) {
      for (var j = i + 1; j < N.length; j++) {
        var a = N[i], b = N[j], dx = b.x - a.x, dy = b.y - a.y, d2 = dx * dx + dy * dy;
        if (d2 < 1) { dx = (j - i) * 0.5; dy = (i + j) % 2 ? 0.5 : -0.5; d2 = dx * dx + dy * dy; }
        var d = Math.sqrt(d2), f = FORCE.repel / d2;
        a.fx -= f * dx / d; a.fy -= f * dy / d; b.fx += f * dx / d; b.fy += f * dy / d;
      }
    }
    s.links.forEach(function (l) {
      var a = N[at[l.from]], b = N[at[l.to]];
      if (!a || !b || a === b) return;
      var dx = b.x - a.x, dy = b.y - a.y, d = Math.max(1, Math.sqrt(dx * dx + dy * dy)), f = FORCE.spring * (d - FORCE.rest);
      a.fx += f * dx / d; a.fy += f * dy / d; b.fx -= f * dx / d; b.fy -= f * dy / d;
    });
    N.forEach(function (n) {
      var dx = n.x - cx, dy = n.y - cy, d = Math.max(1, Math.sqrt(dx * dx + dy * dy));
      if (n.linked) { n.fx -= FORCE.center * dx; n.fy -= FORCE.center * dy; }
      else { var f = FORCE.ring * (ringR - d); n.fx += f * dx / d; n.fy += f * dy / d; }   // the unlinked rest outside
    });
    N.forEach(function (n) {
      n.ox = n.x; n.oy = n.y;
      if (n.pinned) { n.vx = 0; n.vy = 0; return; }
      n.vx = Math.max(-FORCE.maxV, Math.min(FORCE.maxV, (n.vx + n.fx) * FORCE.damp));
      n.vy = Math.max(-FORCE.maxV, Math.min(FORCE.maxV, (n.vy + n.fy) * FORCE.damp));
      n.x += n.vx; n.y += n.vy;
    });
    collide(s);
    var energy = 0;          // the speed a node really moved at: a wall or a neighbour that holds it takes its speed away
    N.forEach(function (n) {
      n.vx = n.x - n.ox; n.vy = n.y - n.oy;
      energy += n.vx * n.vx + n.vy * n.vy;
    });
    s.steps += 1;
    s.settled = energy / Math.max(1, N.length) < FORCE.settle;
    return energy;
  }
  // no two nodes overlap and none leaves the box: pushed apart, then held inside
  function collide(s) {
    var N = s.nodes;
    for (var pass = 0; pass < 3; pass++) {
      for (var i = 0; i < N.length; i++) {
        for (var j = i + 1; j < N.length; j++) {
          var a = N[i], b = N[j], dx = b.x - a.x, dy = b.y - a.y, d = Math.sqrt(dx * dx + dy * dy), min = a.r + b.r + FORCE.gap;
          if (d >= min) continue;
          if (d < 0.01) { dx = 1; dy = (i + j) % 2 ? 1 : -1; d = Math.SQRT2; }
          var push = (min - d) / 2, ux = dx / d, uy = dy / d;
          var wa = a.pinned ? 0 : b.pinned ? 2 : 1, wb = b.pinned ? 0 : a.pinned ? 2 : 1;
          a.x -= ux * push * wa; a.y -= uy * push * wa; b.x += ux * push * wb; b.y += uy * push * wb;
        }
      }
      N.forEach(function (n) {
        n.x = Math.max(n.r, Math.min(s.w - n.r, n.x));
        n.y = Math.max(n.r, Math.min(s.h - n.r - LABEL, n.y));   // its name sits under it
      });
    }
  }
  // Steps until it settles, at most maxSteps. -> the steps it took.
  function settle(s, maxSteps) {
    var n = 0, most = maxSteps || 600;
    s.settled = false;
    while (!s.settled && n < most) { step(s); n += 1; }
    return n;
  }
  function places(s) {
    var out = {};
    s.nodes.forEach(function (n) { out[n.id] = { x: Math.round(n.x * 10) / 10, y: Math.round(n.y * 10) / 10 }; });
    return out;
  }
  // After it settles, only a slow drift of a few pixels: per node, at t seconds, an offset of at most 3 px, from its
  // place in the order (no randomness); nothing under reduced motion, and nothing for a node the owner placed.
  var DRIFT = 3;
  function drift(s, tSec, reduced) {
    var out = {};
    s.nodes.forEach(function (n, i) {
      if (reduced || n.pinned) { out[n.id] = { dx: 0, dy: 0 }; return; }
      var p = i * 1.7, q = i * 2.3;
      out[n.id] = { dx: DRIFT * Math.sin(tSec / 7 + p), dy: DRIFT * Math.cos(tSec / 9 + q) };
    });
    return out;
  }
  // What the layout depends on: the links and their counts. A change wakes the simulation.
  function signature(g) {
    return g.links.map(function (l) { return l.key + ":" + l.count; }).sort().join("|") + "#" +
      g.nodes.map(function (n) { return n.id; }).join(",");
  }
  function wakes(prevSig, g) { return prevSig !== signature(g); }

  // A link's path between two placed nodes: a straight line, or bowed to one side when mail goes both ways, its ends at
  // the nodes' rims. -> {d, x1, y1, cx, cy, x2, y2, mx, my (where its count sits)}.
  function linkPath(a, b, bow, ra, rb) {
    var dx = b.x - a.x, dy = b.y - a.y, d = Math.max(1, Math.sqrt(dx * dx + dy * dy)), ux = dx / d, uy = dy / d;
    var off = bow ? Math.min(40, d * 0.18) : 0;
    var cx = (a.x + b.x) / 2 - uy * off, cy = (a.y + b.y) / 2 + ux * off;
    var x1 = a.x + ux * (ra || R), y1 = a.y + uy * (ra || R), x2 = b.x - ux * ((rb || R) + 4), y2 = b.y - uy * ((rb || R) + 4);
    var r1 = function (v) { return Math.round(v * 10) / 10; };
    return { d: "M" + r1(x1) + " " + r1(y1) + " Q" + r1(cx) + " " + r1(cy) + " " + r1(x2) + " " + r1(y2),
      x1: x1, y1: y1, cx: cx, cy: cy, x2: x2, y2: y2, mx: 0.25 * x1 + 0.5 * cx + 0.25 * x2, my: 0.25 * y1 + 0.5 * cy + 0.25 * y2 };
  }
  // The review of #26 (item 5): where a link's count sits: beside the middle of its path, half the link's width plus
  // COUNT_GAP px off it, on the side away from its bow, so neither the stroke nor the travelling dot covers it.
  var COUNT_GAP = 7;
  function countAt(p, width) {
    var mid = along(p, 0.5), dx = p.x2 - p.x1, dy = p.y2 - p.y1, d = Math.max(1, Math.sqrt(dx * dx + dy * dy));
    var off = (width || 0) / 2 + COUNT_GAP;
    return { x: mid.x + dy / d * off, y: mid.y - dx / d * off };
  }
  // the dot's place at u (0..1) along a link's path
  function along(p, u) {
    var v = 1 - u;
    return { x: v * v * p.x1 + 2 * v * u * p.cx + u * u * p.x2, y: v * v * p.y1 + 2 * v * u * p.cy + u * u * p.y2 };
  }

  // ---------------------------------------------------------------- words
  function linkWords(l) {
    if (typeof l.unread !== "number") return "oldest " + age(l.ageSec);
    if (l.unread && l.read) return l.unread + " unread, " + l.read + " read, oldest " + age(l.ageSec);
    if (l.unread) return "unread " + age(l.unread === l.count ? l.ageSec : l.unreadSec);
    return "read, oldest " + age(l.ageSec);
  }
  // The strip under the graph, for what is traced (or everything): per sender, its links' counts and ages.
  // "orchestrator: 9 to pipeworks (2 unread, 7 read, oldest 37 m) · 1 to sandpit (unread 2 m)". A link into the owner's
  // mailbox links to Mail. Counts and times only. -> [{from, parts: [{text, href}]}]
  function strip(g, target) {
    var shown = g.links.filter(function (l) {
      if (!target) return true;
      if (target.edge) return l.key === target.edge;
      return l.from === target.node || l.to === target.node;
    });
    var by = {}, order = [];
    shown.slice().sort(function (a, b) { return b.count - a.count || b.ageSec - a.ageSec; }).forEach(function (l) {
      if (!by[l.from]) { by[l.from] = []; order.push(l.from); }
      by[l.from].push({ text: l.count + " to " + l.to + " (" + linkWords(l) + ")", href: l.to === g.owner ? "#/mail" : null });
    });
    return order.map(function (f) { return { from: f, parts: by[f] }; });
  }
  function stripText(g, target) {
    return strip(g, target).map(function (r) { return r.from + ": " + r.parts.map(function (p) { return p.text; }).join(" · "); }).join("  ·  ");
  }
  // The list: one row per link, the oldest first (from, to, count, state, age).
  function listRows(g) {
    return g.links.slice().sort(function (a, b) { return b.ageSec - a.ageSec || (a.key < b.key ? -1 : 1); }).map(function (l) {
      var state = typeof l.unread !== "number" ? "open" : l.unread && l.read ? l.unread + " unread · " + l.read + " read"
        : l.unread ? "unread" : "read";
      return { key: l.key, from: l.from, to: l.to, count: l.count, state: state + (l.loop ? " · loop" : ""), age: age(l.ageSec),
        red: l.red, loop: l.loop, href: l.to === g.owner ? "#/mail" : null };
    });
  }
  function head(g) {
    var letters = g.links.reduce(function (n, l) { return n + l.count; }, 0);
    if (!g.links.length) return "No mail open between agents.";
    return plural(g.links.length, "link") + " · " + plural(letters, "letter") + " open";
  }

  // ---------------------------------------------------------------- what this browser remembers
  // graph | list: under 720 px always the list; on a desktop the switch's choice, remembered per browser.
  function view(saved, widthPx) { return widthPx < LIST_BELOW ? "list" : saved === "list" ? "list" : "graph"; }
  function loadView(storage) { try { var v = storage && storage.getItem(VIEW_KEY); return v === "list" || v === "graph" ? v : null; } catch (e) { return null; } }
  function saveView(storage, v) { try { if (storage) storage.setItem(VIEW_KEY, v); } catch (e) { /* not kept */ } }
  // the places the owner dragged nodes to, {id: {x, y}}; "reset layout" forgets them
  function loadPlaces(storage) {
    try {
      var o = JSON.parse((storage && storage.getItem(PLACES_KEY)) || "{}"), out = {};
      Object.keys(o || {}).forEach(function (k) {
        if (o[k] && isFinite(o[k].x) && isFinite(o[k].y)) out[k] = { x: +o[k].x, y: +o[k].y };
      });
      return out;
    } catch (e) { return {}; }
  }
  function savePlace(storage, places, id, xy) {
    var next = {};
    Object.keys(places || {}).forEach(function (k) { next[k] = places[k]; });
    next[id] = { x: Math.round(xy.x), y: Math.round(xy.y) };
    try { if (storage) storage.setItem(PLACES_KEY, JSON.stringify(next)); } catch (e) { /* kept for this page only */ }
    return next;
  }
  function resetPlaces(storage) { try { if (storage) storage.removeItem(PLACES_KEY); } catch (e) { /* nothing kept */ } return {}; }

  var api = { graph: graph, dot: dot, linkWidth: linkWidth, WIDTH: WIDTH, height: height, initialPlaces: initialPlaces,
    start: start, step: step, settle: settle, places: places, drift: drift, DRIFT: DRIFT, signature: signature, wakes: wakes,
    linkPath: linkPath, along: along, countAt: countAt, COUNT_GAP: COUNT_GAP, strip: strip, stripText: stripText, listRows: listRows, head: head, age: age,
    view: view, loadView: loadView, saveView: saveView, loadPlaces: loadPlaces, savePlace: savePlace, resetPlaces: resetPlaces,
    VIEW_KEY: VIEW_KEY, PLACES_KEY: PLACES_KEY, LIST_BELOW: LIST_BELOW, R: R };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else window.MailGraph = api;
})();
