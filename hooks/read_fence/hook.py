#!/usr/bin/env python3
"""
hook.py -- the factory's read hook: the vault reads no code, and a room reads no overlay but its own (V5).

stdin JSON: tool_name, tool_input, cwd. exit 0 allow, exit 2 refuse (reason on stderr); every failure is exit 2.
The dispatcher runs it after the write fence has allowed a Read, Grep, Glob, LS or Bash call; it judges nothing else.

- **The vault** never reads a repository in any room's crew (each room's dir and also_dirs): not a file in one, not a
  folder that holds one (a plain listing of its names excepted), not a command run inside one. Its Bash is an allow-list
  of commands and of their options (VAULT_OPTIONS, GIT_OPTIONS, the find tests): anything not listed is refused, so no
  option runs a program, follows a link or reads a file named in its value; no assignment, no run-time value. What a
  script would open cannot be seen, so the vault runs none (OPEN Q9's default). The one program it runs is the vault
  check (v12, the owner's call of 2026-10-31): `factory check vault [path ...] [--json]` (v19.3: `--ready` retired), as `factory` or the kit's
  own bin/factory, every path inside the vault (a relative one is the vault's, as the check reads it). And the
  commands its charter names (v19.4, C45): `factory board ...`, and `factory spec apply <change-order> [--dry-run]`,
  the change order a bare name or a path inside the mail folder.
- **A room** never reads another agent's overlay (<roots>/<stem>.md for any stem but its own), nor searches a folder
  that holds one, nor runs git against the vault's repository, whose history holds every overlay. A reading command
  given a word the hook cannot resolve is refused. Otherwise its Bash is read as the write fence reads it: the paths
  the text names. A script it runs can still open an overlay; that part is a charter rule.
- **The planner, the inspector and the millwright** read everything, but one file (v19.3: the planner in the
  orchestrator's place). v17.4 (K5): **the millwright**
  reads nothing under project.data_dir, no session transcript (~/.claude/projects/) and no file the MCP server never
  serves (hooks/never_served.py): not by a read tool, a search of a folder that holds one, or a command naming one, and
  an unparsable command naming one is refused. Letter bodies addressed to others, and what a script it runs opens, stay
  its charter's.
- **The inspector's own session** (v19.4, K2: a call with no agent_id, which the CLI gives every call made inside a
  subagent) reads no file in a room's crew, searches no folder that holds one, and runs no command in one or naming a
  path in one (INSPECTOR_OWN), but a listing (`ls`, LS, Glob), `git` that reads what changed and never the code
  (GIT_META, but `git log`'s flags that print a commit's content: PRINTS_CODE) and the kit's own `factory`; command text it cannot read that names a crew is refused. Its subagents read
  and run as before. What a script opens without naming it is not seen: its charter carries that part.
- **The desk** (v2.0.0, part 5) reads no file, searches no folder and runs one command, `factory desk jobs | notice |
  progress | idle`, as it stands: what it words comes from the kit, so no text in a document or a letter reaches it.
- **No agent** reads the monitor's remembered devices, <tools_dir>/monitor/devices.json (v16.4, OWNER_FILE), nor its
  front door's secret, monitor.front_door_secret_file (v21.1, K1; <tools_dir>/monitor/front-door.key by default): not by
  a read tool, not a search of a folder that holds it, not a command whose text names it.
- **No agent but its owner** reads an agent's handoff note, <agent dir>/.factory/handoff.md (v16.7, HANDOFF): not by a
  read tool, not a command whose text names it. A search of a folder that holds one is not refused: the note holds only
  its owner's in-flight reasoning, and refusing it would refuse every search of the project.
- **A letter's first read is recorded** (v16.8, K2): a Read, or a Bash command whose text names the file, of a letter at
  the top of the agent's own mailbox appends {agent, letter, first_read} to <tools_dir>/watch/reads.jsonl, once a
  letter. It records and allows: the decision is unchanged, and a record it cannot write is skipped. The record, and
  the watcher's pokes beside it, are owner files: no agent reads them (OWNER_FILE). A script that opens a letter
  without naming it is not seen.
- **No agent** reads the record of permission refusals or of sessions waiting at a prompt (v18.5, K4, OWNER_FILE):
  <tools_dir>/watch/permission-refusals.jsonl and at-prompt.json, written by hooks/permission_record/record.py.

Usage: hook.py (--agent NAME | --managed [--strict]) [--config FACTORY_TOML] [--tmp-dir DIR]
"""
import argparse
import fnmatch
import importlib.util
import json
import re
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
HOOKS = os.path.dirname(HERE)
sys.path.insert(0, HOOKS)
import factory_config  # noqa: E402
import never_served  # noqa: E402  (v17.4, K5: the MCP server's never-served names, one list)
import order_copies  # noqa: E402

RULES = {
    "FAIL_CLOSED": "the read hook could not decide (bad stdin, settings, import, or a bug): it refuses",
    "CODE_BLIND": "the vault reads no repository in any room's crew: it learns what exists from the inspector and the rooms",
    "VAULT_BASH": "the vault's Bash runs only the commands on its allowed list, with nothing computed at run time",
    "OVERLAY": "a room reads its own overlay and no other agent's",
    "OWNER_FILE": "the monitor's remembered devices (<tools_dir>/monitor/devices.json), its front door's secret (monitor.front_door_secret_file) and the watcher's records (<tools_dir>/watch/) are the owner's: no agent reads them",
    "MILLWRIGHT_READS": "the millwright reads nothing under project.data_dir, no session transcript (~/.claude/projects/) and no secret (the never-served names): its charter's limits, held by the hook (v17.4; fence.millwright_read_limits = false turns it off)",
    "HANDOFF": "an agent's handoff note (<agent dir>/.factory/handoff.md) is its own: no other agent reads it",
    "DESK": "the desk reads what `factory desk jobs` shows it and nothing else: no file, no folder, no other command (v2.0.0)",
    "INSPECTOR_OWN": "the inspector reads no repository's code or tests and runs nothing in one in its own session: its subagents do (v19.4)",
}
DESK_COMMANDS = ("jobs", "notice", "progress", "idle")
HANDOFF_NOTE = os.path.join(".factory", "handoff.md")     # v16.7 (K3), as bin/fleetfresh.py writes it
OWNER_FILES = ("monitor/devices.json", "watch/reads.jsonl", "watch/pokes.jsonl",      # below tools_dir (v16.4, v16.8)
               "watch/permission-refusals.jsonl", "watch/at-prompt.json",         # v18.5 (K4)
               "watch/status.json", "watch/status.txt",                           # v21.4 (K3)
               "watch/config-fault",                                              # v21.5 (K4)
               "watch/rooms.json", "watch/near-cap.jsonl",                        # v2.0.0 (part 4, K6)
               "mcp/calls.jsonl", "mcp/secret.env", "mcp/server.log",             # v18.7 (K1.5, K3)
               "monitor/figures.json",
               "monitor/front-door.key",                                         # v21.1 (K1), and wherever the setting puts it
               "tracker/tracker.key", "tracker/posts.json")                      # v2.0.0 (part 5, K1), the same
OWNER_LINES = re.compile(r"lines-\d{4}-\d\d-\d\d\.log")    # v21.4 (K5): the watcher's printed lines, one file a day, in watch/
# ... named, or their folder, in a text whose rest is worked out as it runs
NAMES_LINES = re.compile(r"(?<![\w-])lines-(?=\d{4}-|(?:20\d{0,2})?(?:[$*?`\[]|\{\d))")      # in the text with its quotes out
NAMES_WATCH = re.compile(r"/watch(?![\w.-])|(?<![\w.-])watch/|\b(?:cd|pushd)\s+[\"']?watch(?![\w.-])")
# v2.0.0: the folder of the tracker's key, where a text goes on from the tools folder: a path that begins there (`tracker/x`,
# `$D/tracker`), the word alone, or a text of its own put together with another
LEADS_TO_TRACKER = re.compile(r"(?<![\w./-])(?:\./+)*tracker/|(?:\$\{?\w+\}?|[+`)%])\s*/+tracker(?![\w.-])")
BARE_TRACKER = re.compile(r"(?<![\w./-])tracker(?![\w./-])")
JOINS_TRACKER = re.compile(r"[,+]\s*(['\"])/*tracker/*\1|(['\"])/*tracker/*\2\s*[,+]")
ENTERS = re.compile(r"(?<!\S)(?:cd|pushd|-C\S*|--directory|--chdir)(?![\w.-])")
CLOSED = ("the command names, or takes in, a folder of the tracker's, where its key is: it is the owner's, and no agent "
          "opens it")
LETTER_READERS = {"cat", "head", "tail", "less", "more", "bat", "sed", "awk", "grep", "nl", "view"}   # print a file
READS = os.path.join("watch", "reads.jsonl")      # v16.8 (K2): a letter's first read, by the agent whose mailbox holds it
READ_TOOLS = ("Read", "Grep", "Glob", "LS", "Bash")

# The vault's Bash, an allow-list of commands and of their options (the v10 review: a list of options to refuse does
# not fail closed). For each command: (short letters taking no value, short letters taking a value, long options taking
# no value, long options taking a value; a long option may be in both when its value is optional). Anything else is
# refused. None of these runs a program, follows a link, or reads a file named in an option's value.
_GREP = ("rnilLcvwxohHEFsqI", "eABCm",
         ("--recursive", "--line-number", "--ignore-case", "--files-with-matches", "--files-without-match", "--count",
          "--invert-match", "--word-regexp", "--line-regexp", "--only-matching", "--extended-regexp", "--fixed-strings",
          "--no-messages", "--quiet", "--color", "--colour", "--no-filename", "--with-filename"),
         ("--include", "--exclude", "--exclude-dir", "--regexp", "--after-context", "--before-context", "--context",
          "--max-count", "--color", "--colour"))
VAULT_OPTIONS = {
    "ls": ("aAlhRtrSd1Fi", "", ("--all", "--almost-all", "--human-readable", "--recursive", "--directory", "--classify"), ()),
    "cat": ("nbsAETv", "", ("--number", "--number-nonblank", "--squeeze-blank", "--show-all"), ()),
    "head": ("qv", "nc", ("--quiet", "--verbose"), ("--lines", "--bytes")),
    "tail": ("qv", "nc", ("--quiet", "--verbose"), ("--lines", "--bytes")),
    "wc": ("lwcmL", "", ("--lines", "--words", "--bytes", "--chars", "--max-line-length"), ()),
    "grep": _GREP, "egrep": _GREP, "fgrep": _GREP,
    "rg": ("nilcvwFsSuHoN", "egtABCm",
           ("--line-number", "--ignore-case", "--files-with-matches", "--count", "--invert-match", "--word-regexp",
            "--fixed-strings", "--case-sensitive", "--smart-case", "--hidden", "--no-ignore", "--files", "--no-heading",
            "--heading", "--with-filename", "--no-filename", "--only-matching", "--color"),
           ("--glob", "--iglob", "--type", "--regexp", "--after-context", "--before-context", "--context", "--max-count",
            "--color")),
    "sort": ("nrufhbVs", "kt", ("--numeric-sort", "--reverse", "--unique", "--ignore-case", "--human-numeric-sort",
                               "--version-sort", "--stable"), ("--key", "--field-separator")),
    "uniq": ("cdui", "fs", ("--count", "--repeated", "--unique", "--ignore-case"), ("--skip-fields", "--skip-chars")),
    "cut": ("s", "dfcb", ("--complement", "--only-delimited"), ("--delimiter", "--fields", "--characters", "--bytes")),
    "tr": ("dscC", "", (), ()),
    "diff": ("uqrNwbBiyac", "U", ("--brief", "--recursive", "--new-file", "--ignore-all-space", "--ignore-case",
                                  "--side-by-side", "--unified", "--text"), ("--unified",)),
    "comm": ("123", "", (), ()),
    "stat": ("t", "c", ("--terse",), ("--format", "--printf")),
    "file": ("bi", "", ("--brief", "--mime"), ()),
    "du": ("shacx", "d", ("--summarize", "--human-readable", "--all", "--total", "--one-file-system"), ("--max-depth",)),
    "tree": ("adfiF", "LIP", (), ()),
    "basename": ("a", "s", ("--multiple",), ("--suffix",)),
    "dirname": ("", "", (), ()),
    "realpath": ("emsq", "", ("--canonicalize-existing", "--canonicalize-missing", "--no-symlinks", "--quiet"),
                 ("--relative-to",)),
    "readlink": ("femnq", "", (), ()),
    "pwd": ("PL", "", (), ()),
    "echo": ("neE", "", (), ()),
    "printf": ("", "", (), ()),
    "true": ("", "", (), ()),
    "false": ("", "", (), ()),
    "date": ("uIR", "d", ("--utc", "--iso-8601", "--rfc-email"), ("--date",)),
    "cd": ("PL", "", (), ()),
    "mkdir": ("pv", "m", ("--parents", "--verbose"), ("--mode",)),
    "mv": ("vnfT", "", ("--verbose", "--no-clobber", "--force"), ()),
    "cp": ("rRvnpaT", "", ("--recursive", "--verbose", "--no-clobber", "--preserve", "--archive"), ()),
    "rm": ("rRfvd", "", ("--recursive", "--force", "--verbose", "--dir"), ()),
    "rmdir": ("pv", "", ("--parents", "--verbose", "--ignore-fail-on-non-empty"), ()),
    "touch": ("cam", "", ("--no-create",), ()),
}
NUMERIC_COUNT = ("head", "tail")  # -5 means five lines
VAULT_COMMANDS = frozenset(set(VAULT_OPTIONS) | {"test", "[", "find", "git"})
READY_GOAL = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")  # v14: a goal's board ID (`--misses <goal>`; `--ready` retired)
# find: its tests and actions, without a value and with one; never -exec, -ok, -fprint, -L, -H, -follow
FIND_PLAIN = frozenset(("-print", "-print0", "-empty", "-not", "!", "(", ")", "-o", "-a", "-and", "-or", "-prune",
                        "-delete", "-true", "-false", "-depth", "-xdev", "-P"))
FIND_VALUED = frozenset(("-name", "-iname", "-path", "-ipath", "-wholename", "-type", "-maxdepth", "-mindepth", "-mtime",
                         "-mmin", "-size", "-newer", "-perm", "-regex", "-iregex"))
# git: the options before the subcommand, then each subcommand's own (as VAULT_OPTIONS; -<number> is a count for log)
GIT_GLOBAL_PLAIN = ("--no-pager", "-P", "--literal-pathspecs", "--no-optional-locks")
GIT_OPTIONS = {
    "status": ("sbuz", "", ("--short", "--branch", "--porcelain", "--long", "--ignored", "--untracked-files"),
               ("--untracked-files", "--porcelain")),
    "add": ("Auvnf", "", ("--all", "--update", "--verbose", "--dry-run", "--force", "--intent-to-add"), ()),
    "commit": ("aqvs", "mF", ("--amend", "--no-edit", "--quiet", "--all", "--signoff", "--allow-empty"),
               ("--message", "--file")),
    "log": ("pq", "nSG", ("--stat", "--oneline", "--graph", "--decorate", "--all", "--follow", "--name-only",
                          "--name-status", "--patch", "--no-patch", "--reverse", "--first-parent", "--no-merges",
                          "--shortstat", "--numstat", "--abbrev-commit"),
            ("--format", "--pretty", "--since", "--until", "--after", "--before", "--author", "--grep", "--max-count")),
    "diff": ("Rw", "U", ("--stat", "--cached", "--staged", "--name-only", "--name-status", "--word-diff", "--shortstat",
                         "--numstat", "--color", "--no-color", "--patch", "--ignore-all-space"),
             ("--unified", "--word-diff", "--color", "--diff-filter")),
    "show": ("s", "", ("--stat", "--name-only", "--name-status", "--oneline", "--no-patch", "--patch", "--color",
                       "--no-color", "--abbrev-commit"), ("--format", "--pretty", "--color")),
    "mv": ("fnkv", "", ("--force", "--dry-run", "--verbose"), ()),
    "rm": ("rfnq", "", ("--cached", "--force", "--dry-run", "--quiet"), ()),
    "restore": ("SWq", "s", ("--staged", "--worktree", "--quiet"), ("--source",)),
    "reset": ("q", "", ("--soft", "--mixed", "--hard", "--quiet", "--keep", "--merge"), ()),
    "ls-files": ("cdmoisuz", "", ("--cached", "--deleted", "--modified", "--others", "--ignored", "--stage",
                                  "--exclude-standard", "--full-name"), ()),
    "grep": ("nilLcwvEFhIq", "eABC", ("--line-number", "--ignore-case", "--files-with-matches", "--count",
                                      "--word-regexp", "--invert-match", "--extended-regexp", "--fixed-strings",
                                      "--cached", "--untracked", "--no-color", "--color"),
             ("--regexp", "--after-context", "--before-context", "--context", "--color")),
    "blame": ("wsle", "L", ("--show-email",), ()),
    "rev-parse": ("q", "", ("--show-toplevel", "--abbrev-ref", "--verify", "--short", "--git-dir",
                            "--is-inside-work-tree", "--show-prefix", "--symbolic-full-name"), ("--short",)),
    "branch": ("avrdl", "", ("--list", "--all", "--verbose", "--show-current", "--delete", "--remotes", "--merged",
                             "--no-merged"), ()),
    "switch": ("q", "c", ("--quiet", "--detach"), ("--create",)),
    "stash": ("uq", "m", ("--include-untracked", "--quiet", "--keep-index"), ("--message",)),
}
GIT_SUBCOMMANDS = frozenset(GIT_OPTIONS)
GIT_FILE_VALUES = {"commit": ("-F", "--file")}  # options whose value is a file git reads: judged as a read
# grep, sed and awk: the options that take a value (the next word, unless it is attached), and those of them that give the
# pattern or the script; and grep's that print no line of a file
VALUED = {"grep": ("efABCmdD", {"regexp", "file", "after-context", "before-context", "context", "max-count", "directories",
                                "devices"}),
          "sed": ("efl", {"expression", "file", "line-length"}),
          "awk": ("vfF", {"assign", "field-separator", "file"})}
SCRIPT_GIVEN = {"grep": "ef", "sed": "ef", "awk": "f"}
NAMES_ONLY = {"files-with-matches", "files-without-match", "count", "quiet", "silent"}


RECURSES = {"recursive", "dereference-recursive"}


def file_operands(seen):
    """(the words of a reading command that may name a file, whether it prints lines of them, whether it is a grep that
    reads a whole folder, named or not): of grep, sed and awk, not an option's value, the pattern or the script;
    `grep -l`, `-c` and `-q` print none."""
    program = "grep" if seen.name in ("egrep", "fgrep") else seen.name
    if program not in VALUED:
        return [a for a in seen.args if a == "-" or not a.startswith("-")], True, False
    grep, (short, long), known = program == "grep", VALUED[program], VALUED[program][1] | NAMES_ONLY | RECURSES
    words, given, prints, recurses, args = [], False, True, False, iter(zip(seen.args, seen.worked_out))
    for a, worked_out in args:                     # a value worked out as it runs is not in the text: it may be attached
        if a == "--":
            words += [w for w, _ in args]
        elif a == "-" or not a.startswith("-"):
            words.append(a)
        elif a.startswith("--"):
            name, attached, value = a[2:].partition("=")               # shortened, as the programs take it
            name = name if name in known else next((n for n in sorted(known) if n.startswith(name)), name)
            given = given or name in ("regexp", "expression", "file")
            prints = prints and not (grep and name in NAMES_ONLY)
            if name in long and not attached and not worked_out:
                value = next(args, ("", False))[0]
            recurses = recurses or grep and (name in RECURSES or name == "directories" and value == "recurse")
        else:
            for i, letter in enumerate(a[1:], 2):
                if letter in short:
                    given = given or letter in SCRIPT_GIVEN[program]
                    value = a[i:]
                    if not value and not worked_out:
                        value = next(args, ("", False))[0]
                    recurses = recurses or grep and letter == "d" and value == "recurse"
                    break
                prints = prints and not (grep and letter in "lLcq")
                recurses = recurses or grep and letter in "rR"
    return words if given else words[1:], prints, recurses


# A room's reading commands: given a word the hook cannot resolve (a variable, a substitution), they are refused, since
# what they would open cannot be seen (the v10 review). Other commands with such words pass, as the write fence lets them.
ROOM_READERS = frozenset(("cat", "head", "tail", "less", "more", "grep", "egrep", "fgrep", "rg", "sed", "awk", "gawk",
                           "cut", "sort", "uniq", "wc", "diff", "cmp", "comm", "cp", "tac", "nl", "od", "xxd", "hexdump",
                           "strings", "base64", "file", "paste", "join", "fold", "fmt", "column", "bat", "view"))


def works_out(command):
    """v2.0.0 (part 5, K2): whether a shell would work out any of a command's text, or it holds what could hide that: outside
    quotes a variable, a file name pattern, a comment, or a backslash but the one of an apostrophe, \\'; in double quotes a $,
    a ` or a backslash; a quote that never closes."""
    n, quote = 0, None
    while n < len(command):
        c = command[n]
        if quote is None and c == "\\" and command[n + 1:n + 2] == "'":
            n += 1
        elif c in ("'", '"') and quote in (None, c):
            quote = None if quote else c
        elif quote is None and c in "*?[{~$`\\#" or quote == '"' and c in "$`\\":
            return True
        n += 1
    return quote is not None


class Unrecognised(Exception):
    """An option the allow-list does not hold."""


def check_options(name, args, spec, numeric=False):
    """Every option in args is one the spec allows. -> the operands, with each option's value left out. Raises
    Unrecognised. After `--` everything is an operand."""
    plain, valued, longs, long_valued = spec
    operands, i = [], 0
    while i < len(args):
        a = args[i]
        if a == "--":
            operands += args[i + 1:]
            break
        if a.startswith("--"):
            key, eq, _ = a.partition("=")
            if eq and key in long_valued:
                pass
            elif not eq and key in longs:
                pass
            elif not eq and key in long_valued:
                i += 1
            else:
                raise Unrecognised("%s %s" % (name, a))
        elif a.startswith("-") and len(a) > 1:
            if numeric and a[1:].isdigit():
                i += 1
                continue
            letters = a[1:]
            for j, letter in enumerate(letters):
                if letter in plain:
                    continue
                if letter in valued:
                    if j == len(letters) - 1:
                        i += 1
                    break
                raise Unrecognised("%s -%s" % (name, letter))
        else:
            operands.append(a)
        i += 1
    return operands


# v19.4 (K2): git that reads what changed in a crew, never its code: the inspector's own session may run these
GIT_META = ("log", "rev-parse", "rev-list", "merge-base", "status", "branch", "symbolic-ref", "describe", "shortlog")
# the second review of #46 (2): `git log` and `shortlog` take only the options known to print what changed, never a
# commit's content: an allow-list, judged after the subcommand (git's own `-c`, `-C` are git's). Any other option
# (`-p`, `--dd`, `--binary`, `--check`, one git adds later) has the command judged as any run in or naming a crew.
LOG_FLAGS = frozenset((
    "--oneline", "--stat", "--shortstat", "--numstat", "--name-only", "--name-status", "--summary", "--no-patch", "-s",
    "--all", "--branches", "--tags", "--remotes", "--first-parent", "--no-merges", "--merges", "--reverse", "--graph",
    "--decorate", "--no-decorate", "--abbrev-commit", "--no-abbrev-commit", "--topo-order", "--date-order",
    "--author-date-order", "--left-right", "--cherry-pick", "--cherry-mark", "--ancestry-path", "--boundary",
    "--relative-date", "--follow", "--no-color", "--color", "--pretty", "-i", "--regexp-ignore-case", "--all-match",
    "--invert-grep", "-F", "--fixed-strings", "-E", "--extended-regexp", "--basic-regexp", "--no-walk", "--count",
    "--no-renames", "--mailmap", "--no-mailmap"))
SHORTLOG_FLAGS = frozenset(("-s", "--summary", "-n", "--numbered", "-e", "--email", "-c", "--committer"))
LOG_VALUED = ("--author", "--committer", "--grep", "--since", "--until", "--after", "--before", "--max-count",
              "--skip", "--format", "--pretty", "--date", "--decorate", "--color", "--abbrev", "--stat", "--group",
              "--max-age", "--min-age", "--encoding")
LOG_TAKES_NEXT = ("--author", "--committer", "--grep", "--since", "--until", "--after", "--before", "--max-count",
                  "--skip", "-n", "-S", "-G", "--group")


def prints_code(sub, args):
    """Whether `git log` (or shortlog), its arguments after the subcommand, may print a commit's content: any option
    off the lists."""
    flags = LOG_FLAGS | (SHORTLOG_FLAGS if sub == "shortlog" else frozenset())
    takes = tuple(t for t in LOG_TAKES_NEXT if not (sub == "shortlog" and t == "-n"))
    i = 0
    while i < len(args):
        a = args[i]
        if not isinstance(a, str):
            return True
        if a == "--":
            return False                               # paths follow
        if not a.startswith("-") or a == "-":
            i += 1
            continue
        if a in flags or a.lstrip("-").isdigit() and a.startswith("-") and not a.startswith("--"):
            i += 1
            continue
        if a in takes:
            i += 2
            continue
        if a.startswith(tuple(v + "=" for v in LOG_VALUED)) or (
                a[:2] in ("-n", "-S", "-G") and len(a) > 2 and not a.startswith("--") and
                (a[:2] != "-n" or sub != "shortlog")):
            i += 1
            continue
        if sub == "shortlog" and not a.startswith("--") and len(a) > 2 and all(
                "-" + c in SHORTLOG_FLAGS for c in a[1:]):
            i += 1                                     # a cluster, `-sn`
            continue
        return True
    return False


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


class Reader:
    def __init__(self, config, agent, cwd, home, tmp, kit=None):
        if agent not in config.agents:
            raise ValueError("unknown agent %r (known: %s)" % (agent, ", ".join(sorted(config.agents))))
        self.config, self.agent, self.cwd, self.home, self.tmp = config, agent, cwd, home, tmp
        self.kind = config.agents[agent]["type"]
        self.crews = sorted({os.path.realpath(config.at_root(d)) for a in config.agents.values() if a["type"] == "room"
                             for d in [a["dir"]] + a["also_dirs"]}
                            | ({order_copies.top(config)} if getattr(config, "spaces", None) else set()))      # v2.0.0 (part 3): each order's copy
        self.roots = os.path.realpath(config.roots)
        self.vault = os.path.realpath(config.vault_dir)
        self.others = sorted(os.path.join(self.roots, stem + ".md") for stem in config.agents if stem != agent)
        tools = os.path.realpath(config.at_root(config.layout["tools_dir"]))
        self.owner_files = [os.path.join(tools, rel) for rel in OWNER_FILES]
        self.watch = os.path.join(tools, "watch")
        self.tools_names = {os.path.basename(tools), os.path.basename(os.path.normpath(config.at_root(
            config.layout["tools_dir"])))}
        door = (getattr(config, "monitor", None) or {}).get("front_door_secret_file")
        if door:                                       # v21.1 (K1): the front door's secret, wherever it is set
            door = os.path.realpath(config.at_root(door))
            if door not in self.owner_files:
                self.owner_files.append(door)
        self.tools, self.closed = tools, os.path.join(tools, "tracker")     # v2.0.0: closed whole, to every agent
        self.handoffs = sorted(os.path.join(os.path.realpath(config.at_root(a["dir"])), HANDOFF_NOTE)
                               for stem, a in config.agents.items() if stem != agent)
        self.inbox = os.path.realpath(os.path.join(config.correspondence, config.mailbox(agent)))
        self.mail = os.path.realpath(config.correspondence)   # where `factory spec apply` takes a change order from
        # v17.4 (K5): the millwright's limits, the owner's call (fence.millwright_read_limits, on by default)
        self.limits = self.kind == "millwright" and config.fence.get("millwright_read_limits", True)
        self.data = os.path.realpath(config.at_root(config.data_dir))
        self.transcripts = os.path.realpath(os.path.join(home, ".claude", "projects"))
        self.reads = os.path.join(tools, READS)
        self.opened = []                       # v16.8 (K2): the files this call reads, recorded once it is allowed
        self.own = True                        # v19.4 (K2): the agent's own session, until the call says a subagent
        self.exempt = set()                    # v19.4 (K2): paths named by a listing, git's GIT_META or `factory`
        # the vault check's two names: `factory` on the PATH (install.sh) and the kit's own bin/factory
        self.factory = {"factory"} | ({os.path.join(os.path.realpath(kit), "bin", "factory")} if kit else set())

    def resolve(self, raw, base=None):
        if not isinstance(raw, str) or not raw:
            raise Refusal("FAIL_CLOSED", "the call names no usable path (%r)" % (raw,))
        p = raw
        if p == "~" or p.startswith("~/"):
            p = os.path.join(self.home, p[2:])
        joined = os.path.join(base or self.cwd, p)
        return os.path.normpath(joined), os.path.realpath(joined)

    def holds_lines(self):
        """Whether the watcher's lines are there; a folder that cannot be listed counts as holding them."""
        try:
            return any(OWNER_LINES.fullmatch(n) for n in os.listdir(self.watch))
        except FileNotFoundError:
            return False
        except OSError:
            return True

    def judge_path(self, literal, real, recursive, content=True):
        """Raises Refusal when this agent may not read the path (recursive: a search or listing that descends into it)."""
        for path in (literal, real):
            if path in self.handoffs:                  # v16.7: another agent's handoff note
                raise Refusal("HANDOFF", "%s is another agent's handoff note" % path)
            if os.path.dirname(path) == self.watch and OWNER_LINES.fullmatch(os.path.basename(path)):     # v21.4 (K5)
                raise Refusal("OWNER_FILE", "%s is the watcher's own lines, an owner's record" % path)
            if content and recursive and (path == self.watch or under(self.watch, path)) and self.holds_lines():
                raise Refusal("OWNER_FILE", "%s holds the watcher's own lines, an owner's record" % path)
            if under(path, self.closed) or content and recursive and under(self.closed, path) and os.path.isdir(self.closed):
                raise Refusal("OWNER_FILE", "%s %s %s, where the tracker's key is: it is the owner's" % (
                    path, "is in" if under(path, self.closed) else "holds", self.closed))
            for owned in self.owner_files:             # v16.4: every agent, whatever its kind
                if path == owned or (content and recursive and under(owned, path) and os.path.exists(owned)):
                    raise Refusal("OWNER_FILE", "%s %s %s, an owner's record" % (
                        path, "is" if path == owned else "holds", owned))
            if self.limits:
                self.judge_millwright(path, recursive, content)
            if self.kind == "vault":
                # a path in a crew, or any read of a folder that holds one (a plain listing of its names excepted): a
                # command given a folder may read every file below it (diff -r, cp -r, du, git diff --no-index)
                for crew in self.crews:
                    if under(path, crew) or (under(crew, path) and (content or recursive)):
                        raise Refusal("CODE_BLIND", "%s %s %s, a repository in a room's crew" % (
                            path, "is in" if under(path, crew) else "holds", crew))
            elif self.kind == "inspector" and self.own and content and path not in self.exempt:
                self.judge_inspector(path, recursive)
            elif self.kind == "room" and content:
                for other in self.others:
                    if path == other or (recursive and under(other, path) and os.path.exists(other)):
                        raise Refusal("OVERLAY", "%s %s %s, another agent's overlay; read your own, %s.md, or search a "
                                      "folder that holds none" % (path, "is" if path == other else "holds", other, self.agent))

    LIMIT_WALK = 20000            # entries a search's folder is walked for a secret before the hook gives up (refuses)

    def judge_inspector(self, path, recursive):
        """v19.4 (K2): in its own session the inspector reads nothing in a crew, nor searches a folder holding one."""
        for crew in self.crews:
            if under(path, crew) or (recursive and under(crew, path)):
                raise Refusal("INSPECTOR_OWN", "%s %s %s, a repository in a room's crew: brief a subagent "
                              "(the order-inspector; a merge's test-runner; method/inspection.md) and rule from what it "
                              "returns" % (path, "is in" if under(path, crew) else "holds", crew))

    def judge_millwright(self, path, recursive, content):
        """v17.4 (K5): data_dir, the session transcripts and secrets, refused to the millwright."""
        why, search = None, False
        if under(path, self.data) or under(path, self.transcripts):
            why = "%s is under %s" % (path, self.data if under(path, self.data) else self.transcripts)
        elif never_served.secret_name(os.path.basename(path)):
            why = "%s is a secret by the never-served names" % path
        elif recursive and content:
            search = True
            for base in (self.data, self.transcripts):
                if under(base, path) and os.path.exists(base):
                    why = "%s holds %s" % (path, base)
            if why is None and os.path.isdir(path):
                seen = 0
                for top, dirs, files in os.walk(path):
                    dirs[:] = [d for d in dirs if d != ".git"]
                    seen += len(dirs) + len(files)
                    if seen > self.LIMIT_WALK:
                        why = "%s holds more than %d entries, too many to check for a secret" % (path, self.LIMIT_WALK)
                        break
                    hit = next((f for f in files if never_served.secret_name(f)), None)
                    if hit:
                        why = "%s holds %s, a secret by the never-served names" % (path, os.path.join(top, hit))
                        break
        if why and search:          # the review of #25 (item 5): a search refused says how to go on
            raise Refusal("MILLWRIGHT_READS", "%s. Do not search it whole: name the files you need, or search a folder "
                          "that holds no secret" % why)
        if why:
            raise Refusal("MILLWRIGHT_READS", "%s. Do not read it: report the fault as needing that read, in your "
                          "report's \"what you could not check\"" % why)

    def names_limited(self, command):
        """An unparsable command naming data_dir, the transcripts or a secret (fails closed)."""
        if self.data in command or "/.claude/projects" in command or ".claude/projects" in command:
            return True
        return any(never_served.secret_name(os.path.basename(w.strip("'\"<>;|&()"))) for w in command.split())

    def saw(self, scan, expand):
        """The files a Bash command's text names as read: recorded as opened once it is allowed. An operand counts only
        when a command that prints a file (cat, head, less ...) is given it, so `ls <letter>` and `grep -l` are no read."""
        shown, named = [], []                          # the operands of the commands that print, and of a grep that
        for seen in scan.commands:                     # names or counts its files
            if seen.name not in LETTER_READERS:
                continue
            words, prints, _ = file_operands(seen)
            into = shown if prints else named
            for a in words:
                try:
                    patterns = expand(a)
                except Exception:                      # a range too long to work out (Unparsable): it only records
                    continue
                into.extend(os.path.normpath(os.path.join(seen.cwd or self.cwd, os.path.expanduser(w))).split(os.sep)
                            for w in patterns)

        def among(path, operands):                     # folder by folder: a `*` crosses no `/`
            parts = os.path.normpath(path).split(os.sep)
            return any(len(o) == len(parts) and all(map(fnmatch.fnmatchcase, parts, o)) for o in operands)
        for access in scan.accesses:
            if access.recursive:
                continue
            if among(access.path, shown) if access.operation == "maybe_read" else access.operation == "read" and (
                    among(access.path, shown) or not among(access.path, named)):
                self.opened.append(os.path.realpath(os.path.normpath(access.path)))

    def record_reads(self, now=None):
        """v16.8 (K2): the letters at the top of the agent's own mailbox this allowed call opened, each appended once to
        <tools_dir>/watch/reads.jsonl as {agent, letter, first_read}. Records and decides nothing: any failure is
        skipped."""
        import time
        letters = sorted({os.path.basename(p) for p in self.opened
                          if os.path.dirname(p) == self.inbox and p.endswith(".md") and os.path.isfile(p)
                          and not os.path.basename(p).lower().startswith("readme")})
        if not letters:
            return
        try:
            import fcntl
            os.makedirs(os.path.dirname(self.reads), mode=0o700, exist_ok=True)
            fd = os.open(self.reads, os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "a+", encoding="utf-8") as handle:
                fcntl.flock(handle, fcntl.LOCK_EX)
                handle.seek(0)
                seen = set()
                for line in handle:
                    try:
                        r = json.loads(line)
                        seen.add((r.get("agent"), r.get("letter")))
                    except ValueError:
                        continue
                stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() if now is None else now))
                for name in letters:
                    if (self.agent, name) not in seen:
                        handle.write(json.dumps({"agent": self.agent, "letter": name, "first_read": stamp},
                                                sort_keys=True) + "\n")
        except (OSError, ValueError):
            return

    def judge_payload(self, payload, scanner):
        tool, inp = payload.get("tool_name"), payload.get("tool_input")
        sub = payload.get("agent_id")                 # v19.4 (K2): a name only inside a subagent; anything else is own
        self.own = not (isinstance(sub, str) and sub.strip())
        if tool not in READ_TOOLS:
            return
        if not isinstance(inp, dict):
            raise Refusal("FAIL_CLOSED", "tool_input of a %s call is not an object" % tool)
        if self.kind == "desk" and tool != "Bash":
            raise Refusal("DESK", "the desk opens no file and searches none: `factory desk jobs` shows it what there is to say")
        if tool == "Read":
            literal, real = self.resolve(inp.get("file_path"))
            self.judge_path(literal, real, recursive=False)
            self.opened.append(real)
        elif tool == "LS":
            self.judge_path(*self.resolve(inp.get("path")), recursive=False, content=False)
        elif tool == "Grep":
            literal, real = self.resolve(inp.get("path") or self.cwd)
            self.judge_path(literal, real, recursive=os.path.isdir(real))
        elif tool == "Glob":
            pattern = inp.get("pattern")
            base = inp.get("path") if isinstance(inp.get("path"), str) else ""
            if isinstance(pattern, str) and self.names_closed("%s %s" % (pattern, os.path.join(base, pattern))):
                raise Refusal("OWNER_FILE", CLOSED)
            if self.kind != "vault":       # a name in a listing is not the file's text
                return  # a room may see an overlay's name; only its text is refused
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
        if self.names_closed(command):
            raise Refusal("OWNER_FILE", CLOSED)
        try:
            scan = bs.scan_command(command, self.cwd, self.home, self.tmp)
        except bs.Unparsable as problem:
            if self.limits and self.names_limited(command):
                raise Refusal("MILLWRIGHT_READS", "the command text could not be read (%s) and names data_dir, a session "
                              "transcript or a secret. Do not read it: report the fault as needing that read" % problem)
            if self.kind == "vault":
                raise Refusal("VAULT_BASH", "the command text could not be read (%s)" % problem)
            if self.kind == "desk":
                raise Refusal("DESK", "the command text could not be read (%s)" % problem)
            if self.kind == "inspector" and self.own and any(c in command for c in self.crews):
                raise Refusal("INSPECTOR_OWN", "the command text could not be read (%s) and names a repository in a "
                              "room's crew: brief a subagent (test-runner, code-checker) instead" % problem)
            if any(os.path.basename(f) in command for f in self.owner_files) or self.near_watch(command):
                raise Refusal("OWNER_FILE", "the command names an owner's record (the monitor's devices or its front "
                              "door's secret) and its text could not be read (%s)" % problem)
            return
        if self.names_closed(command, [seen.cwd for seen in scan.commands]):
            raise Refusal("OWNER_FILE", CLOSED)
        if self.kind == "desk":
            for seen in scan.commands:
                self.judge_desk_command(seen)
            if works_out(command):
                raise Refusal("DESK", "the shell would work part of this out: write the text in single quotes, with no $, ` or \\, and an apostrophe as '\\''")
            # an unknown command's operands are "maybe_read": they are the words above, never opened
            if scan.unresolved or any(a.operation != "maybe_read" for a in scan.accesses) or not scan.commands:
                raise Refusal("DESK", "the desk runs `factory desk` alone: no redirection, no pipe to a file, nothing worked out")
            return
        if self.kind not in ("vault", "room"):    # v16.4: the planner, the inspector, the millwright: only that file
            if self.kind == "inspector" and self.own:
                self.judge_inspector_bash(scan)
            self.judge_worked_out(scan, command)
            for access in scan.accesses:
                literal = os.path.normpath(access.path)
                self.judge_path(literal, os.path.realpath(literal), access.recursive or access.operation == "search",
                                access.operation in ("read", "search", "maybe_read"))
            self.saw(scan, bs.brace_expand)
            return
        if self.kind == "vault":
            for seen in scan.commands:
                self.judge_vault_command(seen)
            if scan.unresolved:
                raise Refusal("VAULT_BASH", "%s: %s" % (scan.unresolved[0].operation, scan.unresolved[0].note))
        else:
            for seen in scan.commands:
                self.judge_room_command(seen)
            self.judge_worked_out(scan, command)
        for access in scan.accesses:
            content = access.operation in ("read", "search", "maybe_read")
            recursive = access.recursive or access.operation == "search"
            literal = os.path.normpath(access.path)
            self.judge_path(literal, os.path.realpath(literal), recursive, content)
        self.saw(scan, bs.brace_expand)

    def names_closed(self, command, cwds=()):
        """v2.0.0: whether a command's text names the tracker's folder (its key, its record) and the tools folder, however
        the two are joined, or runs in it, or has a pattern that takes it in. Asked only where there is such a folder."""
        if not os.path.isdir(self.closed):
            return False
        text = re.sub(r"[\"'\\]", "", command)
        cwds = {os.path.realpath(c) for c in (self.cwd, *cwds) if c}
        if any(under(c, self.closed) for c in cwds):
            return True
        inside = {c for c in cwds if under(c, self.tools)}
        tools = r"(?<![\w.-])(?:%s)(?![\w.-])" % "|".join(map(re.escape, sorted(self.tools_names)))
        for word in re.split(r"[\s=;|&()<>@,:]+", text):         # a path that leads there, from the tools folder or out of one in it
            m = re.search(tools + r"(/.*)", word)
            paths = [self.tools + m.group(1)] if m else [os.path.join(c, word) for c in inside] if word.startswith("../") else []
            if any(under(os.path.normpath(path), self.closed) for path in paths):
                return True
        if re.search(tools + r"/+(?:[^\s/`]*\$[\w{(]|`\w)", text) or re.search(tools + r"/+[^\s\w./-]", text) and BARE_TRACKER.search(text):
            return True                                          # `_tools/$d`, `echo tracker | xargs -I% cat _tools/%`
        # the tools folder itself, not one in it: the rest of the text may go on from there
        if self.tools in cwds or re.search(tools + r"/*(?![\w./-])", text):
            if LEADS_TO_TRACKER.search(text) or BARE_TRACKER.search(text) and (
                    ENTERS.search(text) or re.search(r"[$`]", text)) or JOINS_TRACKER.search(command):
                return True
        words = [w for w in re.split(r"[\s=;|&()<>@,]+", text) if re.search(r"[*?\[{]", w)]
        paths = [os.path.join(self.tools, m.group(1)) for w in words for m in re.finditer(tools + r"/+(.*)", w)]
        paths += [os.path.join(c, w) for w in words for c in inside]
        whole = self.closed.split(os.sep)
        for path in paths:
            parts = os.path.normpath(re.sub(r"\{[^}]*\}?", "*", path)).split(os.sep)
            parts = parts[:parts.index("**")] if "**" in parts else parts if len(parts) >= len(whole) else [""]
            if all(fnmatch.fnmatchcase(f, part) for f, part in zip(whole, parts)):
                return True
        return False

    def near_watch(self, command, cwds=()):
        """Whether a command's text names the watcher's own files: a `lines-` file by its day, or watch/ with the tools
        folder named, or run from in it. Another folder called watch is not it."""
        command = command.replace('"', "").replace("'", "")
        return bool(NAMES_LINES.search(command) or NAMES_WATCH.search(command) and (
            any(c and under(os.path.realpath(c), os.path.dirname(self.watch)) for c in (self.cwd, *cwds)) or
            any(re.search(r"(?<![\w.-])%s(?![\w.-])" % re.escape(name), command) for name in self.tools_names)))

    def judge_worked_out(self, scan, command):
        """v21.4 (K5): the watcher's files are named by their day, so a reading command given a word worked out as it runs,
        or run in a folder that is, is refused where the text names them (near_watch) or it runs in their folder. It
        closes the ordinary ways to such a file, not one built to pass: the CHANGELOG says what it does not see."""
        near = self.near_watch(command, [seen.cwd for seen in scan.commands])
        for seen in scan.commands:
            here = near or under(os.path.realpath(seen.cwd or self.cwd), self.watch)
            if seen.name not in ROOM_READERS or not here:
                continue
            words, _, recurses = file_operands(seen)
            if seen.expanded or seen.cwd is None and (words or recurses):
                raise Refusal("OWNER_FILE", "`%s`, in a command that names the folder of the watcher's own files, is given a "
                              "word or a folder the text does not fix, so what it opens cannot be checked; name the file"
                              % seen.name)

    def judge_inspector_bash(self, scan):
        """v19.4 (K2): the inspector's own session runs nothing in a crew and names no path in one, but a listing, git
        that reads what changed (GIT_META) and the kit's `factory`. The command's own accesses are judged after."""
        def paths(seen):
            return {os.path.normpath(os.path.join(seen.cwd, os.path.expanduser(a))) for a in seen.args
                    if isinstance(a, str) and not a.startswith("-")}

        for seen in scan.commands:
            if seen.cwd is None:                        # v20.3 (K4): a `cd` the text does not fix; refused by the
                relative = [a for a in seen.args if isinstance(a, str) and not a.startswith(("-", "/", "~"))]
                if seen.name in ("factory", "ls") and not (seen.name == "ls" and relative) and not seen.assignments:
                    continue                            # rule's own line, as the vault's judge, never a TypeError;
                                                        # the review of #53: a value set there is refused, fail closed
                raise Refusal("INSPECTOR_OWN", "`%s` runs in a directory the command text does not fix (a `cd` to a "
                              "variable, `cd -`, `popd`), so whether it is in a room's crew cannot be told: `cd` to a "
                              "literal path, or name one, and the hook can judge it" % (seen.name or "an assignment"))
            values = [w.split("=", 1)[1] for w in list(seen.assignments) + [a for a in seen.args if isinstance(a, str)
                      and (seen.name in ("export", "env", "declare", "typeset", "local", "readonly") or
                           a.startswith("--") and seen.name != "factory") and "=" in a]]
            crew = next((v for v in values if v and any(
                under(os.path.realpath(os.path.join(seen.cwd, os.path.expanduser(v))), c) for c in self.crews)), None)
            if crew:                                    # the second review of #46 (2): GIT_DIR=<crew>/.git, --git-dir=
                raise Refusal("INSPECTOR_OWN", "`%s` sets a value naming a repository in a room's crew (%s): brief a "
                              "subagent (test-runner runs tests, code-checker reads code; method/inspection.md)" % (
                                  seen.name or "an assignment", crew))
            if seen.name in ("factory", "ls"):
                self.exempt |= paths(seen)
                continue
            if seen.name == "git":
                at = next((i for i, a in enumerate(seen.args) if not a.startswith("-") and
                           (i == 0 or seen.args[i - 1] not in ("-C", "-c", "--git-dir", "--work-tree"))), None)
                sub = seen.args[at] if at is not None else None
                if sub in GIT_META and not (sub in ("log", "shortlog") and prints_code(sub, seen.args[at + 1:])) \
                        and not any(o == "--git-dir" or o.startswith("--git-dir=") or o == "--work-tree" or
                                    o.startswith("--work-tree=") for o in seen.args[:at]):
                    self.exempt |= paths(seen)
                    continue
            where = [c for c in self.crews if under(os.path.realpath(seen.cwd), c)]
            named = [a for a in seen.args if isinstance(a, str) and any(
                under(os.path.realpath(os.path.join(seen.cwd, os.path.expanduser(a))), c) or
                under(c, os.path.realpath(os.path.join(seen.cwd, os.path.expanduser(a)))) for c in self.crews)
                if a.startswith(("/", ".", "~")) or os.sep in a]
            if where or named:
                raise Refusal("INSPECTOR_OWN", "`%s` %s a repository in a room's crew (%s): brief a subagent "
                              "(test-runner runs tests, code-checker reads code; method/inspection.md)" % (
                                  seen.name, "runs in" if where else "names", (where or named)[0]))

    def judge_desk_command(self, seen):
        """v2.0.0 (part 5, K2): `factory desk ...`, whole as it is written."""
        if seen.word not in self.factory and seen.name not in self.factory or "/" in (seen.word or "") and seen.word not in self.factory:
            raise Refusal("DESK", "`%s`: the desk runs `factory desk` and nothing else" % (seen.word or seen.name or "an assignment"))
        if seen.args[:1] != ["desk"] or len(seen.args) < 2 or seen.args[1] not in DESK_COMMANDS:
            raise Refusal("DESK", "`factory %s`: the desk runs `factory desk %s`" % (" ".join(seen.args[:2]), "`, `factory desk ".join(DESK_COMMANDS)))
        if seen.assigned or seen.expanded:
            raise Refusal("DESK", "a word of the command is worked out as it runs: write the text in single quotes, with no $, ` or \\, and an apostrophe as '\\''")

    def judge_vault_command(self, seen):
        name, args = seen.name, seen.args
        if not name:
            raise Refusal("VAULT_BASH", "a variable assignment: nothing the vault runs is computed at run time")
        if "/" in seen.word and seen.word not in self.factory:
            raise Refusal("VAULT_BASH", "`%s` runs a program by its path: the vault runs its commands by name, so a copy "
                          "under an allowed name runs nothing else" % seen.word)
        if name not in VAULT_COMMANDS and name not in self.factory:
            raise Refusal("VAULT_BASH", "`%s` is not on the vault's allowed list (%s)" % (name, ", ".join(sorted(VAULT_COMMANDS))))
        if seen.assigned:
            raise Refusal("VAULT_BASH", "`%s` runs with a variable assigned before it" % name)
        if seen.expanded:
            raise Refusal("VAULT_BASH", "`%s` has a word or redirection computed at run time" % name)
        if seen.cwd is None:
            raise Refusal("VAULT_BASH", "`%s` runs in a directory the command text does not fix" % name)
        self.judge_path(os.path.normpath(seen.cwd), os.path.realpath(seen.cwd), recursive=False, content=False)
        try:
            if name in VAULT_OPTIONS:
                check_options(name, args, VAULT_OPTIONS[name], numeric=name in NUMERIC_COUNT)
            elif name == "find":
                self.judge_find(args)
            elif name == "git":
                self.judge_git(seen)
            elif name in self.factory:
                self.judge_vault_check(seen)
        except Unrecognised as option:
            raise Refusal("VAULT_BASH", "`%s` is not an option on the vault's allowed list: only listed options run, so "
                          "none runs a program, follows a link or reads a file named in its value" % option)

    def judge_vault_check(self, seen):
        """`factory check vault [path ...] [--json]`, `--misses <goal>` (v17.1) or `--provisional` alone (v20) (v19.3:
        `--ready` retired, refused as any unlisted option); every path inside the vault, and a goal a board ID. And the commands the vault's charter
        names (package 10, C45): `factory board ...`, which reads the board's record and no file it is given (its own
        [board.may] says which the vault may run), and `factory spec apply <change-order> [--dry-run]`, the change
        order a bare name or a path inside the mail folder. Nothing else of `factory`."""
        if seen.args[:1] == ["board"] and len(seen.args) > 1:
            return
        if seen.args[:1] == ["desk"] and seen.args[1:2] in (["jobs"], ["took"], ["refuse"]):       # v2.0.0 (part 5, K4)
            return
        if seen.args[:2] == ["spec", "apply"]:
            rest = [a for a in seen.args[2:] if a != "--dry-run"]
            if len(rest) != 1 or rest[0].startswith("-"):
                raise Refusal("VAULT_BASH", "`factory spec apply %s`: one change order, and --dry-run" % " ".join(
                    seen.args[2:]))
            name = rest[0]
            if "/" in name:
                literal, real = self.resolve(name, self.mail)
                if not under(real, self.mail) or not under(literal, self.mail):
                    raise Refusal("VAULT_BASH", "`factory spec apply %s`: a change order is in the mail folder" % name)
            return
        if seen.args[:2] != ["check", "vault"]:
            raise Refusal("VAULT_BASH", "`factory %s`: the vault runs `factory check vault`, `factory board`, "
                          "`factory desk took` or `refuse`, and `factory spec apply`, and no other factory command" % " ".join(seen.args[:2]))
        if seen.args[2:] == ["--provisional"]:   # the rulings of 2026-12-08 (evening), 8: working-with-the-owner.md
            return                               # tells the vault to run it; each design session's list, read-only
        if "--provisional" in seen.args[2:]:     # the rulings of 2026-12-10 (5): fleetcheck takes it alone
            raise Refusal("VAULT_BASH", "`factory check vault %s`: --provisional runs alone, with no --json, path or "
                          "other option" % " ".join(seen.args[2:]))
        rest = [a for a in seen.args[2:] if a != "--json"]
        if "--misses" in rest:                # v17.1 (K1): one goal's ## Misses, built from its notes
            if rest.count("--misses") != 1 or len(rest) != 2 or not READY_GOAL.fullmatch(rest[1 - rest.index("--misses")]):
                raise Refusal("VAULT_BASH", "`factory check vault %s`: --misses takes one goal's board ID and no path"
                              % " ".join(seen.args[2:]))
            return
        for a in seen.args[2:]:
            if a == "--json":
                continue
            if a.startswith("-"):
                raise Unrecognised("factory check vault %s" % a)
            literal, real = self.resolve(a, self.vault)
            if not under(real, self.vault) or not under(literal, self.vault):
                raise Refusal("VAULT_BASH", "`factory check vault %s`: the path is outside the vault" % a)
            self.judge_path(literal, real, recursive=True)

    @staticmethod
    def judge_find(args):
        i = 0
        while i < len(args):
            a = args[i]
            if a in FIND_VALUED:
                i += 2
                continue
            if a.startswith("-") or a in ("!", "(", ")"):
                if a not in FIND_PLAIN:
                    raise Unrecognised("find %s" % a)
            i += 1

    def judge_git(self, seen):
        args, index, base = seen.args, 0, seen.cwd
        while index < len(args) and args[index].startswith("-"):
            option = args[index]
            if option == "-C" and index + 1 < len(args):
                literal, real = self.resolve(args[index + 1], base)
                self.judge_path(literal, real, recursive=True)
                base = real
                index += 2
                continue
            if option not in GIT_GLOBAL_PLAIN:
                raise Unrecognised("git %s" % option)
            index += 1
        sub = args[index] if index < len(args) else None
        if sub not in GIT_SUBCOMMANDS:
            raise Refusal("VAULT_BASH", "`git %s` is not a subcommand the vault's git runs (%s)" % (sub, ", ".join(sorted(GIT_SUBCOMMANDS))))
        rest = args[index + 1:]
        check_options("git " + sub, rest, GIT_OPTIONS[sub], numeric=sub == "log")
        flags = GIT_FILE_VALUES.get(sub, ())
        for i, a in enumerate(rest):
            value = None
            if a in flags and i + 1 < len(rest):
                value = rest[i + 1]
            elif a.startswith("--") and a.partition("=")[0] in flags and "=" in a:
                value = a.partition("=")[2]
            elif len(a) > 2 and a[:2] in flags:
                value = a[2:]
            if value:
                literal, real = self.resolve(value, base)
                self.judge_path(literal, real, recursive=False)

    def judge_room_command(self, seen):
        """A room: no git against the vault's repository (its history holds every overlay), and no reading command given
        a word the hook cannot resolve."""
        if seen.name == "git":
            targets, args, i = [seen.cwd], seen.args, 0
            while i < len(args) and args[i].startswith("-"):
                a = args[i]
                if a == "-C" and i + 1 < len(args):
                    targets.append(os.path.join(targets[-1] or self.cwd, args[i + 1]))
                    i += 2
                    continue
                for flag in ("--git-dir", "--work-tree"):
                    if a.startswith(flag + "="):
                        targets.append(os.path.join(targets[0] or self.cwd, a.split("=", 1)[1]))
                    elif a == flag and i + 1 < len(args):
                        targets.append(os.path.join(targets[0] or self.cwd, args[i + 1]))
                        i += 1
                i += 1
            for assignment in seen.assignments:
                key, _, value = assignment.partition("=")
                if key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR"):
                    targets.append(os.path.join(seen.cwd or self.cwd, value))
            for target in targets:
                if target and under(os.path.realpath(target), self.vault):
                    raise Refusal("OVERLAY", "git in the vault's repository (%s) reads its history, every overlay in it "
                                  "included; read the vault's pages as files" % target)
        if seen.name in ROOM_READERS and seen.expanded:
            raise Refusal("OVERLAY", "`%s` is given a word the read hook cannot resolve (a variable or a substitution), so "
                          "what it would open cannot be checked; name the file" % seen.name)


def run(argv, stdin_text, environment):
    parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    parser.add_argument("--agent")
    parser.add_argument("--managed", action="store_true")
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--config")
    parser.add_argument("--kit")  # the kit's own bin/factory is the vault check's other name; nothing of the kit is read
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
    reader = Reader(config, agent, cwd, home, os.path.realpath(args.tmp_dir or config.fence["system_temp"]), args.kit)
    scanner = fence.load_bash_scan(os.path.join(HOOKS, "write_fence"), config) if payload.get("tool_name") == "Bash" else None
    try:
        reader.judge_payload(payload, scanner)
    except Refusal as r:
        if r.rule == "FAIL_CLOSED":
            return 2, message("FAIL_CLOSED", ["Why: %s" % r.why], title)
        return 2, message(r.rule, ["Agent: %s   Tool: %s" % (agent, payload.get("tool_name")), "Why: %s" % r.why], title)
    reader.record_reads()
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
