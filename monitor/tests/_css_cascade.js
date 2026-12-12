// The cascade of static/app.css for one element, without a browser (package 19, M-7). Enough of CSS for the page's
// own stylesheet: rules at the top level and inside @media and @supports (every one counted as if it applied, so a
// narrow screen's rule is checked too); selectors of tags, #ids and .classes joined by descendant and child
// combinators. A selector with anything else (an attribute, a pseudo-class, a sibling combinator) is taken not to
// match: those style states (hover, a theme, hidden), not the resting swatch the tests ask about.
// value(css, chain, prop) -> the winning declaration's value, by !important, then specificity, then order.
// chain: the element's ancestors and itself, outermost first, each { tag, id, classes }.
"use strict";

function topSplit(s, sep) {
  const out = [];
  let depth = 0, q = null, cur = "";
  for (const ch of s) {
    if (q) { if (ch === q) q = null; cur += ch; continue; }
    if (ch === "\"" || ch === "'") { q = ch; cur += ch; continue; }
    if (ch === "(" || ch === "[") depth++;
    if (ch === ")" || ch === "]") depth--;
    if (ch === sep && depth === 0) { out.push(cur); cur = ""; continue; }
    cur += ch;
  }
  out.push(cur);
  return out;
}

// [{ selector, decls: [[prop, value, important]], order }]
function rules(css) {
  const src = css.replace(/\/\*[\s\S]*?\*\//g, "");
  const out = [];
  function walk(s) {
    let i = 0;
    while (i < s.length) {
      const open = s.indexOf("{", i);
      if (open === -1) return;
      const head = s.slice(i, open).trim();
      let depth = 1, j = open + 1;
      while (j < s.length && depth) { if (s[j] === "{") depth++; else if (s[j] === "}") depth--; j++; }
      const inner = s.slice(open + 1, j - 1);
      if (head.startsWith("@")) {
        if (/^@(media|supports)\b/.test(head)) walk(inner);
      } else {
        const decls = topSplit(inner, ";").map((d) => d.trim()).filter(Boolean).map((d) => {
          const c = d.indexOf(":");
          let v = d.slice(c + 1).trim();
          const imp = /!important$/.test(v);
          if (imp) v = v.replace(/\s*!important$/, "");
          return [d.slice(0, c).trim().toLowerCase(), v, imp];
        });
        topSplit(head, ",").map((x) => x.trim()).filter(Boolean).forEach((sel) => out.push({ selector: sel, decls, order: out.length }));
      }
      i = j;
    }
  }
  walk(src);
  return out;
}

// a selector as compounds right to left: [{ tag, id, classes, other, comb }] where comb joins it to the one before
function parse(sel) {
  const parts = sel.replace(/\s*>\s*/g, " > ").replace(/\s*([+~])\s*/g, " $1 ").trim().split(/\s+/);
  const out = [];
  let comb = " ";
  for (const p of parts) {
    if (p === ">" || p === "+" || p === "~") { comb = p; continue; }
    const c = { tag: null, id: null, classes: [], other: false, comb };
    const re = /([#.]?)(-?[_a-zA-Z][\w-]*)|(\*)|(\[[^\]]*\]|::?[\w-]+(\([^)]*\))?)/g;
    let m, seen = 0;
    while ((m = re.exec(p))) {
      if (m.index !== seen) { c.other = true; break; }
      seen = re.lastIndex;
      if (m[3]) continue;
      if (m[4]) { c.other = true; continue; }
      if (m[1] === "#") c.id = m[2]; else if (m[1] === ".") c.classes.push(m[2]); else c.tag = m[2].toLowerCase();
    }
    if (seen !== p.length) c.other = true;
    out.push(c);
    comb = " ";
  }
  return out;
}

function specificity(compounds) {
  return compounds.reduce((s, c) => [s[0] + (c.id ? 1 : 0), s[1] + c.classes.length, s[2] + (c.tag ? 1 : 0)], [0, 0, 0]);
}

function fits(c, el) {
  if (c.other) return false;
  if (c.tag && c.tag !== el.tag) return false;
  if (c.id && c.id !== el.id) return false;
  return c.classes.every((k) => el.classes.includes(k));
}

function matches(compounds, chain) {
  function at(ci, ei) {                 // compound ci (from the right) on chain element ei
    if (!fits(compounds[ci], chain[ei])) return false;
    if (ci === 0) return true;
    const comb = compounds[ci].comb;
    if (comb === ">") return ei > 0 && at(ci - 1, ei - 1);
    if (comb === " ") { for (let k = ei - 1; k >= 0; k--) if (at(ci - 1, k)) return true; return false; }
    return false;                       // a sibling combinator: not modelled
  }
  return compounds.some((c) => c.comb === "+" || c.comb === "~") ? false : at(compounds.length - 1, chain.length - 1);
}

function value(css, chain, prop) {
  let best = null;
  for (const r of rules(css)) {
    const decl = r.decls.filter((d) => d[0] === prop).pop();
    if (!decl) continue;
    const comp = parse(r.selector);
    if (!matches(comp, chain)) continue;
    const key = [decl[2] ? 1 : 0].concat(specificity(comp), [r.order]);
    if (!best || cmp(key, best.key) > 0) best = { key, value: decl[1], selector: r.selector };
  }
  return best;
}
function cmp(a, b) { for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return a[i] - b[i]; return 0; }

module.exports = { rules, parse, matches, specificity, value };
