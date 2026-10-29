#!/usr/bin/env python3
"""
hook.py -- the factory's read hook: the vault reads no code, and a trade reads no overlay but its own (V5).

stdin JSON: tool_name, tool_input, cwd. exit 0 allow, exit 2 refuse (reason on stderr); every failure is exit 2.
The dispatcher runs it after the write fence has allowed a Read, Grep, Glob, LS or Bash call; it judges nothing else.

- **The vault** never reads a repository in any trade's crew (each trade's dir and also_dirs): not a file in one, not a
  search or a listing that reaches into one, not a command run inside one. Its Bash is an allowed list: every command
  the text runs is one of VAULT_COMMANDS, with no assignment before it and no run-time value in it, git only with the
  subcommands in GIT_SUBCOMMANDS and none of the options that run or redirect it, and nothing that follows links.
  What a script would open cannot be seen, so the vault runs none (OPEN Q9's default).
- **A trade** never reads another agent's overlay (<roots>/<stem>.md for any stem but its own), nor searches a folder
  that holds one. Its Bash is read as the write fence reads it: the paths the text names. A script it runs can still
  open an overlay; that part is a charter rule.
- **The orchestrator, the inspector and the millwright** read everything.

Usage: hook.py (--agent NAME | --managed [--strict]) [--config FACTORY_TOML] [--tmp-dir DIR]
"""
import argparse
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
HOOKS = os.path.dirname(HERE)
sys.path.insert(0, HOOKS)
import factory_config  # noqa: E402

RULES = {
    "FAIL_CLOSED": "the read hook could not decide (bad stdin, settings, import, or a bug): it refuses",
    "CODE_BLIND": "the vault reads no repository in any trade's crew: it learns what exists from the inspector and the trades",
    "VAULT_BASH": "the vault's Bash runs only the commands on its allowed list, with nothing computed at run time",
    "OVERLAY": "a trade reads its own overlay and no other agent's",
}
READ_TOOLS = ("Read", "Grep", "Glob", "LS", "Bash")
VAULT_COMMANDS = frozenset((
    "ls", "cat", "head", "tail", "wc", "grep", "egrep", "fgrep", "rg", "find", "sort", "uniq", "cut", "tr", "diff",
    "comm", "stat", "file", "du", "tree", "basename", "dirname", "realpath", "readlink", "pwd", "echo", "printf", "true",
    "false", "test", "date", "cd", "mkdir", "mv", "cp", "rm", "rmdir", "touch", "git"))
GIT_SUBCOMMANDS = frozenset((
    "status", "add", "commit", "log", "diff", "show", "mv", "rm", "restore", "reset", "ls-files", "grep", "blame",
    "rev-parse", "branch", "switch", "stash"))
GIT_SAFE_OPTIONS = ("--no-pager", "-P", "--literal-pathspecs", "--no-optional-locks")
# options that make a command follow links out of the folder it was pointed at, by command; a short letter also counts
# inside a cluster such as -rnR
FOLLOWS = {"grep": ("-R", "--dereference-recursive"), "egrep": ("-R", "--dereference-recursive"),
           "fgrep": ("-R", "--dereference-recursive"), "rg": ("-L", "--follow"), "find": ("-L", "-H", "-follow"),
           "tree": ("-l",), "cp": ("-L", "-H", "-s", "--dereference", "--symbolic-link"), "du": ("-L", "--dereference"),
           "ls": ("-L", "--dereference"), "stat": ("-L", "--dereference"), "wc": ("--files0-from",),
           "sort": ("--files0-from",)}
FIND_RUNS = ("-exec", "-execdir", "-ok", "-okdir")


class Refusal(Exception):
    def __init__(self, rule, why):
        Exception.__init__(self, why)
        self.rule, self.why = rule, why


def message(rule, lines, title="read hook"):
    return "\n".join(["REFUSED by the %s  [%s]" % (title, rule), "  Rule: %s" % RULES[rule]] + ["  " + l for l in lines])


def write_fence():
    """The write fence's hook module, beside this one in the same pinned hooks/: who a session is, and the pinned scanner."""
    path = os.path.join(HOOKS, "write_fence", "hook.py")
    spec = importlib.util.spec_from_file_location("write_fence_hook", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def under(path, base):
    return path == base or path.startswith(base.rstrip(os.sep) + os.sep)


def follows(name, args):
    flags = FOLLOWS.get(name, ())
    for arg in args:
        if arg in flags or any(arg.startswith(f + "=") for f in flags if f.startswith("--")):
            return arg
        if arg.startswith("-") and not arg.startswith("--") and name not in ("find",):
            letters = [f[1] for f in flags if len(f) == 2 and f.startswith("-")]
            if any(letter in arg[1:] for letter in letters):
                return arg
    return None


class Reader:
    def __init__(self, config, agent, cwd, home, tmp):
        if agent not in config.agents:
            raise ValueError("unknown agent %r (known: %s)" % (agent, ", ".join(sorted(config.agents))))
        self.config, self.agent, self.cwd, self.home, self.tmp = config, agent, cwd, home, tmp
        self.kind = config.agents[agent]["type"]
        self.crews = sorted({os.path.realpath(config.at_root(d)) for a in config.agents.values() if a["type"] == "trade"
                             for d in [a["dir"]] + a["also_dirs"]})
        self.roots = os.path.realpath(config.roots)
        self.others = sorted(os.path.join(self.roots, stem + ".md") for stem in config.agents if stem != agent)

    def resolve(self, raw, base=None):
        if not isinstance(raw, str) or not raw:
            raise Refusal("FAIL_CLOSED", "the call names no usable path (%r)" % (raw,))
        p = raw
        if p == "~" or p.startswith("~/"):
            p = os.path.join(self.home, p[2:])
        joined = os.path.join(base or self.cwd, p)
        return os.path.normpath(joined), os.path.realpath(joined)

    def judge_path(self, literal, real, recursive, content=True):
        """Raises Refusal when this agent may not read the path (recursive: a search or listing that descends into it)."""
        for path in (literal, real):
            if self.kind == "vault":
                for crew in self.crews:
                    if under(path, crew) or (recursive and under(crew, path)):
                        raise Refusal("CODE_BLIND", "%s %s %s, a repository in a trade's crew" % (
                            path, "is in" if under(path, crew) else "reaches into", crew))
            elif self.kind == "trade" and content:
                for other in self.others:
                    if path == other or (recursive and under(other, path) and os.path.exists(other)):
                        raise Refusal("OVERLAY", "%s %s %s, another agent's overlay; read your own, %s.md, or search a "
                                      "folder that holds none" % (path, "is" if path == other else "holds", other, self.agent))

    def judge_payload(self, payload, scanner):
        tool, inp = payload.get("tool_name"), payload.get("tool_input")
        if tool not in READ_TOOLS or self.kind not in ("vault", "trade"):
            return
        if not isinstance(inp, dict):
            raise Refusal("FAIL_CLOSED", "tool_input of a %s call is not an object" % tool)
        if tool == "Read":
            self.judge_path(*self.resolve(inp.get("file_path")), recursive=False)
        elif tool == "LS":
            self.judge_path(*self.resolve(inp.get("path")), recursive=False, content=False)
        elif tool == "Grep":
            literal, real = self.resolve(inp.get("path") or self.cwd)
            self.judge_path(literal, real, recursive=os.path.isdir(real))
        elif tool == "Glob":
            if self.kind != "vault":
                return  # a trade may see an overlay's name; only its text is refused
            pattern = inp.get("pattern")
            if not isinstance(pattern, str) or not pattern:
                raise Refusal("FAIL_CLOSED", "a Glob call carries no pattern")
            fixed = []
            for part in pattern.split("/"):
                if any(c in part for c in "*?[{"):
                    break
                fixed.append(part)
            base = "/".join(fixed) or ("/" if pattern.startswith("/") else ".")
            literal, real = self.resolve(base, os.path.join(self.cwd, inp["path"]) if isinstance(inp.get("path"), str) and inp["path"] else None)
            self.judge_path(literal, real, recursive=True, content=False)
        elif tool == "Bash":
            if not isinstance(inp.get("command"), str):
                raise Refusal("FAIL_CLOSED", "a Bash call carries no command text")
            self.judge_bash(inp["command"], scanner)

    def judge_bash(self, command, bs):
        try:
            scan = bs.scan_command(command, self.cwd, self.home, self.tmp)
        except bs.Unparsable as problem:
            if self.kind == "vault":
                raise Refusal("VAULT_BASH", "the command text could not be read (%s)" % problem)
            return
        if self.kind == "vault":
            for seen in scan.commands:
                self.judge_vault_command(seen)
            if scan.unresolved:
                raise Refusal("VAULT_BASH", "%s: %s" % (scan.unresolved[0].operation, scan.unresolved[0].note))
        for access in scan.accesses:
            content = access.operation in ("read", "search", "maybe_read")
            recursive = access.recursive or access.operation == "search"
            literal = os.path.normpath(access.path)
            self.judge_path(literal, os.path.realpath(literal), recursive, content)

    def judge_vault_command(self, seen):
        name, args = seen.name, seen.args
        if name not in VAULT_COMMANDS:
            raise Refusal("VAULT_BASH", "`%s` is not on the vault's allowed list (%s)" % (name, ", ".join(sorted(VAULT_COMMANDS))))
        if seen.assigned:
            raise Refusal("VAULT_BASH", "`%s` runs with a variable assigned before it" % name)
        if seen.expanded:
            raise Refusal("VAULT_BASH", "`%s` has a word or redirection computed at run time" % name)
        if seen.cwd is None:
            raise Refusal("VAULT_BASH", "`%s` runs in a directory the command text does not fix" % name)
        self.judge_path(os.path.normpath(seen.cwd), os.path.realpath(seen.cwd), recursive=False)
        flag = follows(name, args)
        if flag:
            raise Refusal("VAULT_BASH", "`%s %s` follows links out of the folder it was pointed at" % (name, flag))
        if name == "find":
            runs = [a for a in args if a in FIND_RUNS]
            if runs:
                raise Refusal("VAULT_BASH", "`find %s` runs a command on what it finds" % runs[0])
        if name == "git":
            self.judge_git(seen)

    def judge_git(self, seen):
        args, index = seen.args, 0
        while index < len(args) and args[index].startswith("-"):
            option = args[index]
            if option == "-C" and index + 1 < len(args):
                self.judge_path(*self.resolve(args[index + 1], seen.cwd), recursive=True)
                index += 2
                continue
            if option not in GIT_SAFE_OPTIONS:
                raise Refusal("VAULT_BASH", "`git %s` is an option the vault's git does not take (it can run or redirect git)" % option)
            index += 1
        sub = args[index] if index < len(args) else None
        if sub not in GIT_SUBCOMMANDS:
            raise Refusal("VAULT_BASH", "`git %s` is not a subcommand the vault's git runs (%s)" % (sub, ", ".join(sorted(GIT_SUBCOMMANDS))))
        rest = args[index + 1:]
        if any(a in ("--ext-diff", "--textconv") or a.startswith(("--exec", "--upload-pack", "--receive-pack")) for a in rest):
            raise Refusal("VAULT_BASH", "`git %s` with an option that runs a program" % sub)


def run(argv, stdin_text, environment):
    parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    parser.add_argument("--agent")
    parser.add_argument("--managed", action="store_true")
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--config")
    parser.add_argument("--kit")  # accepted as the write fence's call takes it; this hook reads nothing of the kit
    parser.add_argument("--tmp-dir")
    args, extra = parser.parse_known_args(argv)
    if extra:
        raise ValueError("unrecognised arguments: %s" % " ".join(extra))
    if args.managed == bool(args.agent):
        raise ValueError("give exactly one of --agent NAME or --managed")
    config = factory_config.load(args.config)
    title = "%s read hook" % config.name
    payload = json.loads(stdin_text)
    if not isinstance(payload, dict):
        raise ValueError("stdin JSON is not an object")
    if payload.get("tool_name") not in READ_TOOLS:
        return 0, ""
    fence = write_fence()
    agent = args.agent
    if args.managed:
        agent = fence.resolve_agent(config, environment, payload)
        if agent is None:
            return 0, ""  # no agent's session (strict or not): it reads as it always has
    cwd = payload.get("cwd") if isinstance(payload.get("cwd"), str) and payload.get("cwd") else os.getcwd()
    home = environment.get("HOME") or os.path.expanduser("~")
    reader = Reader(config, agent, cwd, home, os.path.realpath(args.tmp_dir or config.fence["system_temp"]))
    scanner = fence.load_bash_scan(os.path.join(HOOKS, "write_fence"), config) if payload.get("tool_name") == "Bash" else None
    try:
        reader.judge_payload(payload, scanner)
    except Refusal as r:
        if r.rule == "FAIL_CLOSED":
            return 2, message("FAIL_CLOSED", ["Why: %s" % r.why], title)
        return 2, message(r.rule, ["Agent: %s   Tool: %s" % (agent, payload.get("tool_name")), "Why: %s" % r.why], title)
    return 0, ""


def main():
    try:
        code, text = run(sys.argv[1:], sys.stdin.read(), os.environ)
    except BaseException as problem:  # fail closed on anything at all
        code, text = 2, message("FAIL_CLOSED", ["Why: the read hook itself failed: %s: %s" % (type(problem).__name__, problem)])
    if text:
        try:
            (sys.stdout if code == 0 else sys.stderr).write(text + "\n")
        except BaseException:
            pass
    sys.exit(code)


if __name__ == "__main__":
    main()
