// v15 (K2): what a tool call was spent on, as one fixed category. Worked out inside the session from the tool and where
// it lands; only the category is sent (protocol v1.4 `tool.activity`). The folders come from FACTORY_ACTIVITY_PATHS,
// a JSON object `bin/factory-up` builds from factory.toml:
//   {type, dir, kit, mail, runs, vault, repos: [...], rules: [...]}   (absolute paths; `rules` = the agent's own
//   CLAUDE.md and its overlay; the kit's agents/ and method/ are rules too)
// Nothing here reads a file or keeps a path: a path is compared and dropped.
//
//   mail         reads and writes in the correspondence folder; SendMessage; a command naming the mail folder
//   spec         reads and writes in the vault; a command naming the vault
//   code         edits in a crew repository, outside its tests
//   tests        edits in a repository's tests; a command that runs a test runner
//   setup        writes (and reads) in the run-request queue; commands that build or check environments
//   orientation  reads of a crew repository's files (the collector moves a turn's orientation to code or tests when
//                an edit lands in the same turn)
//   other        anything else, counted
// review (the inspector's work, a trade's review subagent) and startup (until the first call that is not a read of
// the agent's own rules) depend on who calls and when: the controller decides them, from `rules` here.

const READS = new Set(['Read', 'Grep', 'Glob', 'LS', 'NotebookRead']);
const WRITES = new Set(['Write', 'Edit', 'MultiEdit', 'NotebookEdit']);
const MAIL_TOOLS = new Set(['SendMessage']);
// a command word at the start of the command or after a separator (;, &&, ||, |, a subshell's opening parenthesis)
const AT = '(?:^|[;&|(]\\s*)';
const TEST_CMD = new RegExp(AT + '(?:pytest|python[0-9.]*\\s+-m\\s+(?:pytest|unittest)|node\\s+--test|npm\\s+(?:run\\s+)?test|' +
  'npx\\s+(?:jest|vitest)|make\\s+(?:test|check)|go\\s+test|cargo\\s+test|tox)(?:\\s|$)');
const SETUP_CMD = new RegExp(AT + '(?:conda|mamba|micromamba|pip[0-9.]*\\s+install|python[0-9.]*\\s+-m\\s+(?:pip|venv)|' +
  'uv\\s+(?:venv|pip|sync)|npm\\s+(?:ci|install)|factory\\s+(?:check|verify|envs)|fleet-env-promote)(?:\\s|$)');
const TEST_DIRS = new Set(['tests', 'test', '__tests__']);
const TEST_FILE = /^(?:test_.*\.py|.*_test\.(?:py|go)|.*\.(?:test|spec)\.[cm]?[jt]sx?)$/;
const MAX_PATHS = 200;

const isAbs = (p) => typeof p === 'string' && p.length > 1 && p.length <= 4096 && p.startsWith('/');
function normalize(p) {
  const out = [];
  for (const seg of p.split('/')) {
    if (seg === '' || seg === '.') continue;
    if (seg === '..') out.pop(); else out.push(seg);
  }
  return '/' + out.join('/');
}
const under = (p, pre) => p === pre || p.startsWith(pre === '/' ? '/' : pre + '/');

/** FACTORY_ACTIVITY_PATHS -> a clean map, or null (not JSON, not an object, or a path that is not absolute). */
export function parseMap(text) {
  if (typeof text !== 'string' || !text || text.length > 65536) return null;
  let o;
  try { o = JSON.parse(text); } catch { return null; }
  if (!o || typeof o !== 'object' || Array.isArray(o)) return null;
  const one = (k) => (o[k] === undefined ? undefined : isAbs(o[k]) ? normalize(o[k]) : null);
  const many = (k) => (o[k] === undefined ? [] : Array.isArray(o[k]) && o[k].length <= MAX_PATHS && o[k].every(isAbs)
    ? o[k].map(normalize) : null);
  const m = { type: typeof o.type === 'string' && /^[a-z]{1,32}$/.test(o.type) ? o.type : undefined,
    dir: one('dir'), kit: one('kit'), mail: one('mail'), runs: one('runs'), vault: one('vault'), repos: many('repos'), rules: many('rules') };
  if (Object.values(m).some((v) => v === null)) return null;
  m.ruleDirs = m.kit ? [m.kit + '/agents', m.kit + '/method'] : [];
  return m;
}

function isTestPath(p, repo) {
  const segs = p.slice(repo.length + 1).split('/');
  return segs.slice(0, -1).some((s) => TEST_DIRS.has(s)) || TEST_FILE.test(segs[segs.length - 1] || '');
}

function ofPath(p, write, m) {
  if (m.runs && under(p, m.runs)) return 'setup';
  if (m.mail && under(p, m.mail)) return 'mail';
  if (m.vault && under(p, m.vault)) return 'spec';
  for (const r of m.repos) {
    if (under(p, r)) return write ? (isTestPath(p, r) ? 'tests' : 'code') : 'orientation';
  }
  // a read of a folder that holds a repository (a trade's own folder, Glob or Grep with no path)
  if (!write && m.repos.some((r) => under(r, p))) return 'orientation';
  return 'other';
}

function ofCommand(c, m) {
  if (TEST_CMD.test(c)) return 'tests';
  if (SETUP_CMD.test(c)) return 'setup';
  if (m && m.mail && c.includes(m.mail + '/')) return 'mail';
  if (m && m.vault && c.includes(m.vault + '/')) return 'spec';
  return 'other';
}

/**
 * x = {tool, path, command} (the call's tool name, the path it lands on if any, its command if a Bash call); m = a
 * parseMap result or null. -> {activity, rules}: `rules` is true for a read of the agent's own rules (its CLAUDE.md,
 * its overlay, the kit's charters and method pages), which the controller counts as startup at a session's start.
 */
export function classify(x, m) {
  const tool = x && x.tool;
  if (MAIL_TOOLS.has(tool)) return { activity: 'mail', rules: false };
  if (tool === 'Bash') return { activity: typeof x.command === 'string' ? ofCommand(x.command, m) : 'other', rules: false };
  const read = READS.has(tool), write = WRITES.has(tool);
  if (!m || !(read || write)) return { activity: 'other', rules: false };
  const raw = x.path === undefined && read && (tool === 'Grep' || tool === 'Glob' || tool === 'LS') ? m.dir : x.path;
  if (!isAbs(raw)) return { activity: 'other', rules: false };
  const p = normalize(raw);
  const rules = read && (m.rules.includes(p) || m.ruleDirs.some((d) => under(p, d)));
  return { activity: ofPath(p, write, m), rules };
}

// v17.9 (K3): did the call do something a wake-up is for? A file written outside handled/, a letter or message sent,
// a commit, merge or push. A read, a search, filing a letter (a move into handled/, the MCP server's `handled`) are
// nothing. The path and the command are compared and dropped: only true or false leaves here.
const SENDS = /(?:^|__)(?:send_letter|SendMessage)$/;
const COMMITS = new RegExp(AT + 'git(?:\\s+-C\\s+\\S+)?\\s+(?:commit|merge|push)(?:\\s|$)');
export function didSomething(x) {
  const tool = x && x.tool;
  if (typeof tool !== 'string') return false;
  if (MAIL_TOOLS.has(tool) || SENDS.test(tool)) return true;
  if (tool === 'Bash') return typeof x.command === 'string' && COMMITS.test(x.command);
  if (WRITES.has(tool)) return isAbs(x.path) && !normalize(x.path).split('/').includes('handled');
  return false;
}
