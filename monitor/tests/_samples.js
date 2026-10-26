// The toy factory the page tests run against, and the design samples translated into it (as tests/_samples.py).
//
// The samples in design/ are read-only and were drawn for a real factory. Tests never name that factory's agents or
// owner: the names are read from the samples' own structure and mapped, position for position, onto the toy
// factory's: the roster (the sample snapshot's top-level agents, in order), the owner (the mail health sample's last
// routing group), the design sessions (every claude_<name> across design/, sorted) and old names (<stem>_agent ->
// <toy stem>_prior). translate() applies the map to text and to decoded JSON (keys and strings).
const fs = require("node:fs");
const path = require("node:path");

const DESIGN = path.join(__dirname, "..", "design");
const TOY_ROSTER = [["vault", "core"], ["orchestrator", "core"], ["inspector", "core"], ["pipeworks", "trade"],
  ["parcels", "trade"], ["dragline", "daemon"], ["sandpit", "daemon"], ["trove", "memory"], ["graph", "memory"]];
const TOY_OWNER = "amelia";
const TOY_OWNER_NAME = "Amelia";
const TOY_SESSIONS = ["claude_alpha", "claude_beta", "claude_gamma", "claude_sigma"];
const SESSION_RE = /(?<![A-Za-z0-9_])claude_[a-z][a-z0-9_]*[a-z0-9]/g;

const raw = (...parts) => JSON.parse(fs.readFileSync(path.join(DESIGN, ...parts), "utf8"));

function walk(dir, out) {
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name);
    if (e.isDirectory()) walk(p, out);
    else out.push(p);
  }
  return out;
}

let names = null;
// {roster, owner, sessions} as the samples have them.
function sampleNames() {
  if (names) return names;
  const roster = raw("fleet-monitor-handoff", "sample-snapshot.json").agents
    .filter((a) => a.kind !== "subagent").map((a) => a.name);
  const groups = raw("fleet-monitor-mail-health", "sample-mail-health.json").groups;
  const sessions = new Set();
  for (const p of walk(DESIGN, [])) {
    (path.relative(DESIGN, p).match(SESSION_RE) || []).forEach((s) => sessions.add(s));
    if (/\.(json|md)$/.test(p)) (fs.readFileSync(p, "utf8").match(SESSION_RE) || []).forEach((s) => sessions.add(s));
  }
  names = { roster, owner: groups[groups.length - 1], sessions: [...sessions].sort() };
  return names;
}

let map = null;
// [[RegExp, replacement]] from the samples' names to the toy factory's, longest first.
function nameMap() {
  if (map) return map;
  const { roster, owner, sessions } = sampleNames();
  if (roster.length !== TOY_ROSTER.length || sessions.length > TOY_SESSIONS.length) {
    throw new Error("the samples' roster or design sessions do not fit the toy factory");
  }
  const pairs = sessions.map((s, i) => [s, TOY_SESSIONS[i]]);
  roster.forEach((old, i) => {
    pairs.push([old + "_agent", TOY_ROSTER[i][0] + "_prior"]);
    if (old !== TOY_ROSTER[i][0]) pairs.push([old, TOY_ROSTER[i][0]]);
  });
  pairs.push([owner, TOY_OWNER], [owner.charAt(0).toUpperCase() + owner.slice(1), TOY_OWNER_NAME]);
  pairs.sort((a, b) => b[0].length - a[0].length);
  const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  map = pairs.map(([old, nw]) => [new RegExp("(?<![A-Za-z0-9])" + esc(old) + "(?![A-Za-z0-9])", "g"), nw]);
  return map;
}

// Text, or decoded JSON (object keys and strings), with the samples' names replaced by the toy factory's.
function translate(v) {
  if (typeof v === "string") return nameMap().reduce((s, [re, nw]) => s.replace(re, nw), v);
  if (Array.isArray(v)) return v.map(translate);
  if (v && typeof v === "object") {
    const o = {};
    for (const k of Object.keys(v)) o[translate(k)] = translate(v[k]);
    return o;
  }
  return v;
}

// A design sample (path parts under design/), decoded and translated.
const load = (...parts) => translate(raw(...parts));
// A design text file (reference HTML, CSS), translated.
const text = (...parts) => translate(fs.readFileSync(path.join(DESIGN, ...parts), "utf8"));

// The toy factory as the collector's snapshot `factory` block.
function factory() {
  return { name: "Toyworks", title: "FLEET", owner: { name: TOY_OWNER_NAME, mailbox: TOY_OWNER },
    roster: TOY_ROSTER.map(([name, kind]) => ({ name, kind })) };
}

module.exports = { TOY_ROSTER, TOY_OWNER, TOY_OWNER_NAME, TOY_SESSIONS, sampleNames, translate, load, text, factory };
