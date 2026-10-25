#!/usr/bin/env python3
"""
hook.py -- the ELIOT write fence: one small PreToolUse hook that judges WRITES only.

stdin JSON: tool_name, tool_input, cwd, agent_id (specialist), scratchpad_dir.
exit 0 allow, exit 2 block (reason on stderr). Anything else is NOT blocking in Claude Code, so
main() turns every failure into exit 2 and the settings `command` (policy.json: settings_command)
wraps this script so that a crash before main(), a timeout or a missing script also become exit 2.

Reads are never judged: a tool that is not a known writer exits 0 without inspection.
Bash is judged through the pinned bash_scan.py (text only; it cannot see what a script opens).

Usage: hook.py --agent NAME [--policy FILE] [--eliot-root DIR] [--tmp-dir DIR]
"""
import argparse
import hashlib
import importlib.util
import json
import os
import sys

# The rule ids. Every refusal's first line carries one of these in square brackets.
RULES = {
    "FAIL_CLOSED": "the fence could not decide (bad stdin, policy, import, or a bug): it refuses",
    "FENCE_FILES": "no agent writes a settings.json / settings.local.json, the hook directory or the policy file (orchestrator excepted for other agents' roots and settings)",
    "OWN_ROOT": "the orchestrator never writes its own root, its own .claude/ or its own root page",
    "OUT_OF_LANE": "an agent writes only its own repo, its own mailbox, letters into inboxes, broadcasts and working files",
    "MAILBOX_LETTER_ONLY": "in another agent's mailbox a file may only be CREATED, directly at correspondence/<agent>/<name>.md",
    "MAILBOX_HANDLED": "nothing is written below another agent's handled/",
    "BROADCAST_DELETE": "correspondence/everybody/ may be written and edited, never deleted from",
    "UNRESOLVED": "a Bash write whose target the command text does not fix is refused (Bash sees text, not what a script opens)",
    "USAGE_GATE": "while weekly usage is at or above the owner's threshold, or the meter cannot be read, the only write allowed is a new letter in a mailbox (WO-30)",
}
SETTINGS_NAMES = ("settings.json", "settings.local.json")
WRITERS = {"Write": "file_path", "Edit": "file_path", "MultiEdit": "file_path", "NotebookEdit": "notebook_path"}
WRITE_OPS = ("write", "create", "modify", "delete")
HARMLESS = ("/dev/null", "/dev/stdout", "/dev/stderr")


class Refusal(Exception):
    def __init__(self, rule, missed):
        Exception.__init__(self, missed)
        self.rule, self.missed = rule, missed


def message(rule, lines):
    return "\n".join(["REFUSED by the ELIOT write fence  [%s]" % rule, "  Rule: %s" % RULES[rule]] + ["  " + l for l in lines])


def load_policy(path):
    with open(path, encoding="utf-8") as h:
        p = json.load(h)
    ok = (isinstance(p, dict) and p.get("schema_version") == 1 and isinstance(p.get("agents"), dict)
          and isinstance(p.get("settings_command"), str) and isinstance(p.get("system_temp"), str)
          and isinstance(p.get("memory_projects_dir"), str) and isinstance(p.get("bash_scan"), dict) and isinstance(p.get("orchestrator"), str)
          and isinstance(p.get("usage_gate"), dict) and isinstance(p["usage_gate"].get("meter_file"), str)
          and isinstance(p["usage_gate"].get("threshold_file"), str))
    if not ok:
        raise ValueError("policy.json is not schema version 1 with the expected fields")
    for name, a in p["agents"].items():
        if not isinstance(a, dict) or not isinstance(a.get("repo"), str) or not a["repo"]:
            raise ValueError("policy.json: agent %r has no repo" % name)
        extra = a.get("also_repos", [])
        if not isinstance(extra, list) or not all(isinstance(x, str) and x for x in extra):
            raise ValueError("policy.json: agent %r has an also_repos that is not a list of paths" % name)
    return p


def load_bash_scan(here, policy):
    path = os.path.normpath(os.path.join(here, policy["bash_scan"]["path"]))
    with open(path, "rb") as h:
        data = h.read()
    if not hashlib.sha256(data).hexdigest().startswith(policy["bash_scan"]["sha256_prefix"]):
        raise ValueError("bash_scan.py does not match its pinned hash")
    spec = importlib.util.spec_from_file_location("bash_scan", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["bash_scan"] = module
    spec.loader.exec_module(module)
    return module


class Fence:
    def __init__(self, policy, policy_path, agent, eliot_root, tmp_dir, scratchpad, cwd, home, here, now=None):
        if agent not in policy["agents"]:
            raise ValueError("unknown agent %r (known: %s)" % (agent, ", ".join(sorted(policy["agents"]))))
        self.policy, self.agent, self.home, self.cwd = policy, agent, home, cwd
        self.here, self.now, self._gate = here, now, "unread"
        self.root = os.path.realpath(eliot_root)
        self.tmp = os.path.realpath(tmp_dir or policy["system_temp"])
        self.scratch = os.path.realpath(scratchpad) if isinstance(scratchpad, str) and os.path.isabs(scratchpad) else None
        self.repo = os.path.join(self.root, policy["agents"][agent]["repo"])
        # a second repository an agent owns (the fleet monitor site, owned by pipelines): same write lane as the first
        self.repos = [self.repo] + [os.path.join(self.root, x) for x in policy["agents"][agent].get("also_repos", [])]
        # auto-memory lane: <HOME>/.claude/projects/<D>/memory/ where D starts with the slug of the own repo path
        self.mem_base = os.path.join(os.path.realpath(home), policy["memory_projects_dir"])
        self.mem_slug = self.repo.replace("/", "-").replace("_", "-")
        self.all_corr = bool(policy["agents"][agent].get("all_correspondence"))
        self.corr = os.path.join(self.root, "correspondence")
        self.hook_dirs = {os.path.join(self.root, policy["hook_dir"]), os.path.realpath(here)}
        self.policy_files = {os.path.join(self.root, policy["policy_file"]), os.path.realpath(policy_path)}
        self.roots_dir = os.path.join(self.root, policy["roots_dir"])
        self.is_orch = agent == policy["orchestrator"]
        self.other_repos = [os.path.join(self.root, r) for n, a in policy["agents"].items() if n != policy["orchestrator"]
                            for r in [a["repo"]] + list(a.get("also_repos", []))]
        orepo = policy["agents"][policy["orchestrator"]]["repo"]
        self.orch_repo = os.path.join(self.root, orepo)

    def gate(self):
        """The usage state, read once and only when a write is judged: reads never touch the meter, and a
        missing module or meter must not break them. Returns None when writes are free, else a dict."""
        if self._gate == "unread":
            sys.path.insert(0, self.here)
            import usage_gate
            cfg = self.policy["usage_gate"]
            info = usage_gate.state(os.path.join(self.root, cfg["meter_file"]), os.path.join(self.root, cfg["threshold_file"]), self.now)
            self._gate = None if info["state"] == "ok" else info
        return self._gate

    def gate_refusal_text(self, info):
        to = "owner/" if self.is_orch else "orchestrator/"
        letter = "File one letter to `%s` saying what you were doing and what is uncommitted, then end your turn." % to
        if info["state"] == "gated":
            return "Fleet stopped at %d%% weekly usage. Write nothing else. %s" % (int(info["used"]), letter)
        return "Fleet stopped: the usage meter is %s (%s), so the fence cannot tell that usage is below the limit. Write nothing else. %s" % (
            info["state"], info["detail"], letter)

    def is_new_letter(self, literal, real, op, makes_directory):
        """A file CREATED directly at correspondence/<mailbox>/<name>.md, the one write a gated fleet may make."""
        if op not in ("write", "create") or makes_directory or not self.under(real, self.corr):
            return False
        parts = os.path.relpath(real, self.corr).split(os.sep)
        return (len(parts) == 2 and parts[0] not in ("everybody", "handled") and parts[1].endswith(".md")
                and not os.path.lexists(real) and not os.path.lexists(literal))

    def resolve(self, raw):
        if not isinstance(raw, str) or not raw:
            raise Refusal("FAIL_CLOSED", "the write names no usable path (%r)" % (raw,))
        p = raw
        if p == "~" or p.startswith("~/"):
            p = os.path.join(self.home, p[2:])
        literal = os.path.normpath(os.path.join(self.cwd, p))
        return literal, os.path.realpath(os.path.join(self.cwd, p))

    @staticmethod
    def under(path, base):
        return path == base or path.startswith(base.rstrip(os.sep) + os.sep)

    def judge(self, raw, op, makes_directory=False):
        """Raises Refusal, or returns."""
        literal, real = self.resolve(raw)
        if real in HARMLESS or literal in HARMLESS:
            return
        # 0. weekly usage: a gated fleet writes letters and nothing else (checked first, even for the orchestrator)
        info = self.gate()
        if info and not self.is_new_letter(literal, real, op, makes_directory):
            raise Refusal("USAGE_GATE", self.gate_refusal_text(info))
        # 1. the orchestrator's own root, never writable, not even by it
        if self.is_orch:
            own = (self.under(real, os.path.join(self.orch_repo, ".claude")) or real == os.path.join(self.orch_repo, "CLAUDE.md")
                   or real == os.path.join(self.roots_dir, self.policy["orchestrator"] + ".md"))
            if own:
                raise Refusal("OWN_ROOT", "%s is the orchestrator's own root or settings; lane missed: none, this is refused even for the orchestrator" % real)
        # 2. settings, hook, policy
        named = [os.path.basename(x) in SETTINGS_NAMES for x in (literal, real)]
        in_hook = any(self.under(x, d) for x in (literal, real) for d in self.hook_dirs) or any(x in self.policy_files for x in (literal, real))
        if any(named) or in_hook:
            if self.is_orch and self.orchestrator_exception(real, literal):
                return
            raise Refusal("FENCE_FILES", "%s is a settings file, the hook directory or the policy file; lane missed: no lane covers it%s" % (
                real, "" if not self.is_orch else " (the orchestrator may write only OTHER agents' settings, roots, and the hook files)"))
        # 3. the orchestrator's privilege over other agents' roots
        if self.is_orch and (any(os.path.basename(real) == "CLAUDE.md" and self.under(real, r) for r in self.other_repos)
                             or (self.under(real, self.roots_dir) and real != os.path.join(self.roots_dir, self.policy["orchestrator"] + ".md"))):
            return
        # 4. lanes
        if any(self.under(real, r) for r in self.repos):
            return
        for base in (self.tmp, self.scratch):
            if base and self.under(real, base):
                return
        if self.in_memory_lane(real):
            return
        if self.under(real, self.corr):
            parts = os.path.relpath(real, self.corr).split(os.sep)
            if parts[0] == "everybody":
                if op == "delete":
                    raise Refusal("BROADCAST_DELETE", "%s is in correspondence/everybody/; lane: edit in place only" % real)
                return
            if parts[0] == self.agent or self.all_corr:
                return
            if len(parts) == 1:
                raise Refusal("OUT_OF_LANE", "%s is in correspondence/ but not in a mailbox; lane missed: your own mailbox is correspondence/%s/" % (real, self.agent))
            if parts != ["."] and len(parts) >= 2 and parts[1] == "handled":
                raise Refusal("MAILBOX_HANDLED", "%s is below correspondence/%s/handled/; lane missed: your own mailbox is correspondence/%s/" % (real, parts[0], self.agent))
            if len(parts) == 2 and parts[1].endswith(".md") and op in ("write", "create") and not makes_directory:
                if os.path.lexists(real) or os.path.lexists(literal):
                    raise Refusal("MAILBOX_LETTER_ONLY", "%s already exists in another agent's mailbox (overwrite/edit refused); lane missed: letters are new files only" % real)
                return
            raise Refusal("MAILBOX_LETTER_ONLY", "%s (%s) in another agent's mailbox; lane missed: only a NEW file directly at correspondence/<agent>/<name>.md" % (real, op))
        raise Refusal("OUT_OF_LANE", "%s is outside every lane of %s (own repo %s, own mailbox, letters, broadcasts, scratchpad %s, %s, auto-memory %s-*/memory/)" % (
            real, self.agent, ", ".join(self.repos), self.scratch or "(none given)", self.tmp, self.mem_base + os.sep + self.mem_slug))

    def in_memory_lane(self, real):
        if not self.under(real, self.mem_base):
            return False
        parts = os.path.relpath(real, self.mem_base).split(os.sep)
        return len(parts) >= 3 and parts[0].startswith(self.mem_slug) and parts[1] == "memory"

    def orchestrator_exception(self, real, literal):
        """The one privilege: other agents' settings, and the hook and policy files."""
        if any(self.under(real, d) for d in self.hook_dirs) or real in self.policy_files:
            return True
        if os.path.basename(real) in SETTINGS_NAMES and os.path.basename(os.path.dirname(real)) == ".claude":
            return any(self.under(real, r) for r in self.other_repos)
        return False

    def judge_payload(self, payload):
        tool = payload.get("tool_name")
        inp = payload.get("tool_input")
        if tool in WRITERS:
            if not isinstance(inp, dict):
                raise Refusal("FAIL_CLOSED", "tool_input of a %s call is not an object" % tool)
            path = inp.get(WRITERS[tool])
            op = "write" if tool == "Write" else "modify"
            self.judge(path, op)
            return
        if tool == "Bash":
            if not isinstance(inp, dict) or not isinstance(inp.get("command"), str):
                raise Refusal("FAIL_CLOSED", "a Bash call carries no command text")
            self.judge_bash(inp["command"])

    def judge_bash(self, command):
        bs = sys.modules["bash_scan"]
        try:
            scan = bs.scan_command(command, self.cwd, self.home, self.tmp)
        except bs.Unparsable as problem:
            raise Refusal("UNRESOLVED", "the command text could not be read (%s); Bash sees text, not what a script opens" % problem)
        for u in scan.unresolved:
            if u.operation in WRITE_OPS or u.operation == "exec":
                raise Refusal("UNRESOLVED", "unresolved %s: %s. The fence reads command text only; it cannot see what a script or program opens, and does not pretend to." % (u.operation, u.note))
        for a in scan.accesses:
            if a.operation not in WRITE_OPS:
                continue
            self.judge(a.path, a.operation, bool(a.makes_directory))
            for dest in (a.move_to or []):
                self.judge(dest, "create")


def slug_of(path):
    """The directory name Claude Code gives a project under ~/.claude/projects/: separators and underscores become '-'."""
    return path.replace("/", "-").replace("_", "-")


def resolve_agent(policy, eliot_root, environment, payload):
    """Which agent is this session? (managed settings, WO-60). The session's PROJECT directory decides, never its working
    directory: an agent that cd's out of its repository is still that agent. Order: CLAUDE_PROJECT_DIR; else the project slug
    in transcript_path (~/.claude/projects/<slug>/<session>.jsonl). The agent whose repository (or also_repos) is the longest
    match wins. A session in no lane returns None and is passed through untouched."""
    lanes = []
    for name, a in policy["agents"].items():
        for repo in [a["repo"]] + list(a.get("also_repos", [])):
            lanes.append((name, os.path.join(eliot_root, repo)))
    project = environment.get("CLAUDE_PROJECT_DIR")
    if isinstance(project, str) and os.path.isabs(project):
        project = os.path.realpath(project)
        best = None
        for name, repo in lanes:
            repo = os.path.realpath(repo)
            if (project == repo or project.startswith(repo + os.sep)) and (best is None or len(repo) > best[0]):
                best = (len(repo), name)
        return best[1] if best else None
    transcript = payload.get("transcript_path")
    if isinstance(transcript, str) and transcript:
        slug = os.path.basename(os.path.dirname(transcript))
        best = None
        for name, repo in lanes:
            rs = slug_of(os.path.realpath(repo))
            if (slug == rs or slug.startswith(rs + "-")) and (best is None or len(rs) > best[0]):
                best = (len(rs), name)
        return best[1] if best else None
    return None


def run(argv, stdin_text, environment):
    parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    parser.add_argument("--agent")
    parser.add_argument("--managed", action="store_true")
    parser.add_argument("--policy")
    parser.add_argument("--eliot-root")
    parser.add_argument("--tmp-dir")
    parser.add_argument("--now", type=float)  # tests only: the clock the usage gate compares resets_at with
    args, extra = parser.parse_known_args(argv)
    if extra:
        raise ValueError("unrecognised arguments: %s" % " ".join(extra))
    here = os.path.dirname(os.path.abspath(__file__))
    policy_path = args.policy or os.path.join(here, "policy.json")
    policy = load_policy(policy_path)
    payload = json.loads(stdin_text)
    if not isinstance(payload, dict):
        raise ValueError("stdin JSON is not an object")
    cwd = payload.get("cwd") if isinstance(payload.get("cwd"), str) and payload.get("cwd") else os.getcwd()
    home = environment.get("HOME") or os.path.expanduser("~")
    eliot_root = os.path.realpath(args.eliot_root or os.path.dirname(os.path.dirname(here)))
    if args.managed == bool(args.agent):
        raise ValueError("give exactly one of --agent NAME or --managed")
    if args.managed:
        args.agent = resolve_agent(policy, eliot_root, environment, payload)
        if args.agent is None:
            return 0, ""  # a session in no lane (a design session, anything run by hand): untouched
    fence = Fence(policy, policy_path, args.agent, args.eliot_root or os.path.dirname(os.path.dirname(here)),
                  args.tmp_dir, payload.get("scratchpad_dir"), cwd, home, here, args.now)
    if payload.get("tool_name") == "Bash":
        load_bash_scan(here, policy)
    try:
        fence.judge_payload(payload)
    except Refusal as r:
        who = args.agent + (" (a specialist; it inherits its parent's lanes)" if payload.get("agent_id") else "")
        if r.rule == "FAIL_CLOSED":
            return 2, message("FAIL_CLOSED", ["Why: %s" % r.missed])
        return 2, message(r.rule, ["Agent: %s   Tool: %s" % (who, payload.get("tool_name")), "Why: %s" % r.missed])
    return 0, ""


def main():
    try:
        code, text = run(sys.argv[1:], sys.stdin.read(), os.environ)
    except BaseException as problem:  # fail closed on anything at all
        code, text = 2, message("FAIL_CLOSED", ["Why: the fence itself failed: %s: %s" % (type(problem).__name__, problem)])
    if text:
        try:
            sys.stderr.write(text + "\n")
            sys.stderr.flush()
        except BaseException:
            pass
    sys.exit(code)


if __name__ == "__main__":
    main()
