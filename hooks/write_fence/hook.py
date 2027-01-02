#!/usr/bin/env python3
"""
hook.py -- the factory's write fence: one small PreToolUse hook that judges WRITES only.

stdin JSON: tool_name, tool_input, cwd, agent_id (a crew), scratchpad_dir.
exit 0 allow, exit 2 block (reason on stderr). Anything else is NOT blocking in Claude Code, so
main() turns every failure into exit 2 and the settings `command` (settings_command() below)
wraps this script so that a crash before main(), a timeout or a missing script also become exit 2.

Reads are never judged: a tool that is not a known writer exits 0 without inspection.
Bash is judged through the pinned bash_scan.py beside this file (text only; it cannot see what a
script opens). The lanes come from factory.toml: each [agents.<stem>] table's dir and also_dirs.

Usage: hook.py (--agent NAME | --managed [--strict]) [--config FACTORY_TOML] [--kit DIR] [--tmp-dir DIR]
       hook.py --print-command [--agent NAME] [--config FACTORY_TOML]

--managed finds the agent from the session's project directory; a session in no lane is let through, or with --strict
(the dispatcher's call, for a session under the factory's root) refused: it may read, never write. --kit names the kit
checkout a pinned copy of this fence came from; its hooks/ are protected as this file's own folder is.
"""
import argparse
import hashlib
import importlib.util
import json
import os
import re
import shlex
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "usage_gate"))
import factory_config  # noqa: E402
ISSUES = factory_config.ISSUES      # the millwright's mailbox (v14); its waiting/ is v17.4's middle state

# Package 21 (F-1): a commit's message given by a here-document; the git command on one line, the body up to its
# delimiter alone on a line. v20.1 (K6): after `<<-` the delimiter may be indented by tabs, as bash reads it
COMMIT_HEREDOC_RE = re.compile(
    r"\bgit\b[^\n;&|]*?\bcommit\b[^\n;&|]*?(?:-m|--message)[ =]\"\$\(cat <<(-)?(['\"]?)(\w+)\2\n(.*?)\n(?(1)\t*)\3\n\s*\)\""
    r"|\bgit\b[^\n;&|]*?\bcommit\b[^\n;&|]*?(?:-F|--file)[ =]-[ \t]*<<(-)?(['\"]?)(\w+)\6\n(.*?)\n(?(5)\t*)\7(?=\n|$)", re.S)
# v20.1 (K6), widened by its first review (finding 6): what can make the `cat` or the `git` that reads a message's body
# something else, anywhere in the command but the bodies: eval, source, the dot command, hash, enable, alias, a PATH
# assignment, or any function definition. With one of these in the text no message is exempt
NO_EXEMPTION_RE = re.compile(r"\b(?:eval|source|hash|enable|alias)\b"
                             r"|(?:^|[;&|(\n])[ \t]*\.[ \t]"
                             r"|\bPATH\s*\+?="
                             r"|\bfunction\s+[^\s(){};&|]+"
                             r"|[^\s(){};&|<>$\"']+\s*\(\s*\)", re.M)

# The kit's pin for bash_scan.py; fence.bash_scan_sha256_prefix overrides it.
BASH_SCAN_PIN = "e556410301f8cc32"

# The rule ids. Every refusal's first line carries one of these in square brackets.
# the review of #43 (item 1, and the second review's findings 3 and 7): a `factory` command reads CLAUDECODE to tell an
# agent from the owner; the fence reads the text with quotes, backslashes and line continuations inside words removed
OWNER_NAME = "CLAUDECODE"
# The first review of #48 (H-1): the halt module's writers, by name or by an import of the module, read in the text with
# its quotes and backslashes gone (Fence.owner_text); a search may name them as its pattern. The second review (package
# 19, M-3): the four writers only qualified by the module, or the two names nothing else has bare; the import only where
# the text reaches the kit's bin/ (Fence.reaches_kit_bin); a commit message or a log's search may name either
HALT_WRITERS_RE = re.compile(r"\bhalt\s*\.\s*(?:write|append_span|halt_factory|resume_factory)\b"
                             r"|\b(?:halt_factory|resume_factory)\b")
HALT_IMPORT_RE = re.compile(r"\bfrom\s+halt\s+import\b|\bimport\s+(?:[\w.]+(?:\s+as\s+\w+)?\s*,\s*)*halt\b"
                            r"|\b(?:import_module|__import__)\s*\(\s*halt\b")
# git's subcommands whose words are text, never run: a commit's message, a log's search (package 19, M-3)
GIT_TEXT_OPTIONS = {"commit": ("-m", "--message"), "log": ("--grep", "--grep-reflog", "-S", "-G"),
                    "rev-list": ("--grep", "--grep-reflog", "-S", "-G"), "whatchanged": ("--grep", "-S", "-G"),
                    "shortlog": ("--grep",)}
PREFIX_EXPANSION_RE = re.compile(r"\$\{!([A-Za-z0-9_]*)[@*]\}")
GREPS = ("grep", "egrep", "fgrep", "zgrep", "rg")    # may name it as a pattern: they run nothing (rg but --pre)
# v2.0.0 (part 2, K2): the options that take a value before pip's or conda's own verb
INSTALLERS = ("pip", "conda", "mamba", "micromamba", "conda-env", "uv", "uvx", "poetry", "pdm", "pipenv", "pipx", "pixi", "easy_install", "ensurepip", "piptools", "pip-sync")
INSTALLER_WRITES = {"install", "uninstall", "sync", "add", "remove", "create", "update", "upgrade", "rename", "inject", "runpip", "self", "develop",
                    "upgrade-all", "reinstall", "reinstall-all", "uninstall-all", "self-update", "upgrade-shared"}
INSTALLER_READS = {"list", "show", "info", "search", "freeze", "check", "help", "tree", "download", "wheel", "run", "activate", "deactivate",
                   "venv", "config", "index", "lock", "shell", "export", "build", "cache", "inspect", "hash", "debug", "tool"}
PIXI_WRITES = {"a", "i", "rm"}                             # pixi's short names for add, install and remove, `global`'s too
CONFIG_READS = ("--show", "--show-sources", "--get", "--describe", "--list", "--validate")       # what the kit's own pip and conda read too
INSTALLER_VALUES = ("-C", "--directory", "-p", "--project", "-n", "--name", "--prefix", "--cache-dir", "--config-file", "--cwd", "--log", "--proxy")
# the options a throwaway environment's own pip is called with: those with a value, and those without
PIP_VALUES = ("-r", "--requirement", "-c", "--constraint", "-e", "--editable", "-i", "--index-url", "--extra-index-url", "-f", "--find-links",
              "--no-binary", "--only-binary", "--progress-bar", "-t", "--target", "--python", "--proxy", "--timeout", "--retries", "--cache-dir")
PIP_PLAIN = ("-U", "--upgrade", "-q", "--quiet", "-v", "--verbose", "--pre", "--no-deps", "--no-cache-dir", "--no-input", "--no-index",
             "--no-build-isolation", "--force-reinstall", "--disable-pip-version-check", "--ignore-installed", "-I", "--dry-run", "-y", "--yes")
GIT_OPTIONS_WITH_VALUES = ("-C", "--git-dir", "--work-tree", "--namespace", "-c", "--config-env")
ENV_SWITCHERS = ("sudo", "su", "runuser", "doas")    # each starts its command in an environment of its own
# what starts a process outside the agent's session, so its parents are not the agent's (the second review of #43)
OUTSIDE_SESSION = ("at", "batch", "systemd-run", "screen")
TMUX_READS = {"list-sessions", "ls", "list-windows", "lsw", "list-panes", "lsp", "list-clients", "lsc", "list-buffers",
              "lsb", "list-commands", "lscm", "list-keys", "lsk", "has-session", "has", "show-options", "show",
              "show-window-options", "showw", "show-environment", "showenv", "show-buffer", "showb", "show-messages",
              "showmsgs", "capture-pane", "capturep", "display-message", "display", "info", "server-info"}

RULES = {
    "FAIL_CLOSED": "the fence could not decide (bad stdin, policy, import, or a bug): it refuses",
    "FENCE_FILES": "no agent writes a settings.json / settings.local.json, a subagent definition (.claude/agents/), a skill (.claude/skills/, v17.6), the hook directory, factory.toml or the update window (the millwright excepted for what an open update window lists; v17.5: the orchestrator has no exception)",
    "SUBAGENT_WRITES": "the read-only subagents (the scout, the vault's reader, the millwright's repair-reader, which files its one answer by `factory repair read`, and the planner's six: spec-reader, second-reader, diff-reader, task-drafter, code-scout, order-writer) write nothing: no Write or Edit, and no Bash command that writes; the hook input's agent_type names the subagent (v17.6; v19.3)",
    "OWN_ROOT": "the planner never writes its own root, its own .claude/ or its own root page",
    "REACH": "no agent reads, writes, searches or runs anything in a path [reach] closed names, or in another factory of this machine: its folder, its mail, its sessions, the ports of its monitor and its MCP server; held by the path as written and as its links lead, before anything else and in an update window too; what a program works out as it runs is past what the fence reads (`factory check reach` looks on the disk) (v2.0.0)",
    "OUT_OF_LANE": "an agent writes only its own repo, its own mailbox, letters into inboxes, broadcasts and working files",
    "MAILBOX_LETTER_ONLY": "in another agent's mailbox a file may only be CREATED, directly at <mail folder>/<agent>/<name>.md",
    "MAILBOX_HANDLED": "nothing is written below another agent's handled/",
    "MAILBOX_OLD_NAME": "nothing is written into a folder that is an agent's old name (its aliases, the millwright's stem): nothing delivers it; the refusal names the mailbox to use (v17.3)",
    "MAILBOX_NOBODYS": "nothing is written into a mail folder that is no mailbox of the factory's: no agent reads it, and no chat has one (v2.0.0)",
    "BROADCAST_DELETE": "the broadcast folder may be written and edited, never deleted from",
    "UNRESOLVED": "a Bash write whose target the command text does not fix is refused (Bash sees text, not what a script opens)",
    "NO_AGENT": "a session under a factory's root that is none of its agents writes nothing",
    "CONFORMANCE": "only the inspector writes the vault's conformance record (<vault>/Conformance/, its own repository)",
    "VAULT_GIT": "the vault never writes its repository's git hooks or config: what git runs there would read past the read hook",
    "HOOKS_PATH": "core.hooksPath is the factory's (`factory apply` sets it): no agent writes git config by any route (git config, git -c, GIT_CONFIG_*, GIT_DIR), edits a .git/config*, or deletes a crew repository's .git",
    "RUNS": "only a room or the inspector files a run request, as a NEW .md directly in <mail folder>/<layout.runs>/, and the millwright one with `batch: fix` naming its issues letter (`letter:`), by the Write tool (v15.2); nobody edits, moves or deletes one, but its requester withdraws its own waiting one (v16.8): a plain `mv` into <runs>/withdrawn/ under the same name, then one line `withdrawn: <reason>` appended by the Write or Edit tool",
    "USAGE_GATE": "while usage of any limit (the week's, the five hours') is at or above the owner's threshold, or the meter cannot be read, the only write allowed is a new letter in a mailbox",
    "READY": "in a vault not converted yet, the vault writes goal and task notes with the Write and Edit tools, never by a shell command, so the fence can read what a write changes (TASK_NOTE); the readiness gate this rule held retired in v19.3 (K9): a goal opens when it is planned, worked out by the kit",
    "ISSUES_WAITING": "issues/waiting/ holds the kit defects the millwright diagnosed and reported: only the millwright writes there, a letter moved from the top of issues under the same name or its own new report, never onto a letter there, never an edit (v17.4)",
    "GENERATED": "an installed generated file (method/generated-files.md) is closed to every agent: no edit, overwrite, move or delete, by any tool; the one way to replace it is `factory table install` with a newer file that verifies; the fence knows one by the kit's record and refuses when it cannot read it (v17.7)",
    "ROOT_BLOCK": "the \"This factory\" block on an agent's page is the kit's: no agent changes a line between its markers, or removes, moves or adds one, and a write the fence cannot apply to the page to compare is refused; a Bash write to a page holding the block is refused; the millwright's page is the kit's whole, written by no agent outside an update window that lists it (v17.4); no agent deletes or moves a page holding the block, or the millwright's page (the review of #25)",
    "ORDERS": "`factory order`, the work-order numbers the kit issues and the placing of an order it could not place, is the planner's (v19.3): every other agent is refused it; `factory floor` is the owner's (v18.2)",
    "HANDLED_MOVES": "nothing is created in a handled/ folder but by the move of a letter already in the mail folder, its name kept: a file there is trusted as a letter already judged (the third review of #35)",
    "HOUSEKEEPER": "a room's housekeeper writes only inside the repository of its room's open housekeeping run, before the run's deadline: never a test or a file that sets behaviour by its path (hooks/housekeeping_runs.py), no deletion, no git command but a read, no factory command but a read; no run open, or past its time, it writes nothing; what a linter it runs writes is the housekeeper's charter, the commit-msg hook and the room's review (v19.4)",
    "INSPECTOR_SUBAGENT": "the inspector's subagents (order-inspector, which returns a proposed verdict, v22.2; phase-checker, one item of a phase check, v22.3; test-inspector, test-runner and code-checker, which return findings) file no ruling: named in the hook input's agent_type, none runs a `factory` command but a read, commits, or writes outside the system temp folder and the scratchpad, where its throwaway copies are (the review of #46)",
    "WORKER_LANE": "under the vault, the hook input's agent_type decides what a subagent writes: the scribe the vault's pages (its shell the check and the commit of the vault's repository), the mail clerk a new letter signed as the vault and a letter's move to the vault's handled/, any other subagent of the vault nothing (v18.3)",
    "LETTER_KEPT": "a letter already in the mail folder is never written again, by any agent: no Write, Edit or shell write to it; a correction is a new letter (the review of #36)",
    "LETTER_MOVES": "only the vault moves a letter into another mailbox; any other agent's move of a letter leaves its mailbox only for that mailbox's handled/ (the millwright's: within issues) (the review of #36)",
    "LETTER_NAME": "a new letter is named <date>-<your stem>[-<t212 or wo27>]-<slug>.md (hooks/mailnames.py): a name of another shape, the first generation's included, says nothing the kit can read (v2.0.0, K3)",
    "LETTER_SENDER": "a letter's name says who wrote it: a new letter is named for the writer's own stem, never another agent's or the kit's (`factory`); a letter moved keeps its name (the review of #35)",
    "BOARD": "in a vault with a board record (Board/record/), the record and the goal and task notes it renders are the kit's: no agent writes, edits, moves or deletes them by any tool; every change is a `factory board` command, run by the agent type [board.may] names, and reading (jobs, show, v19.3's unplanned and v22.2's brief) is anyone's; READY and TASK_NOTE judge a vault not converted yet (v19.1)",
    "STATUS_LETTER": "no letter carries a status: a new letter written with the Write tool that carries an order's typed lines (Order, Stage, Commit, Verdict) or asks for a work package or an inspection is refused, naming the board command to use instead; a question or a blocked report written as a plain letter is the charter's rule, not this hook's (v19.2)",
    "TASK_NOTE": "the kit writes an existing task note's `state`, `orders`, `holds` and log as the work moves; the vault's write to the note leaves those four as they are, except `planned` to `open`, which stays the vault's where the kit cannot read it, and a `component: vault` chore, the vault's own; a note whose front matter the fence cannot read is refused (v18.2)",
    "OWNER_ONLY": "the rehearsal (`factory rehearsal`, or its file rehearsal.py), putting a factory together (`factory put-together`, or its file together.py: v2.0.0), the way back (way-back/back.py) and three of the repair's commands (`factory repair undo`, `scout`, `again`: v20.5, v2.0.0) are the owner's alone (the owner's rulings of 2026-12-05 on #48), and so is `factory versions`, which moves every room's libraries back (v2.0.0, part 2), and `factory push` with its helper `fleet-push-*` (part 3): a command that runs one, as its command word or by an interpreter (python, sh, bash, env and the like), is refused for every agent type; reading their text is not; each refuses a Claude Code caller itself too",
    "NO_TAG": "no agent makes, moves or deletes a git tag, in any repository: a version's tags are the kit's, made on the owner's signed close (v2.0.0, part 1, K7); listing them passes",
    "OWNER_SHELL": "an agent's command never drops or empties its own environment's CLAUDECODE, by which a `factory` command tells an agent from the owner: read with quotes, backslashes and line continuations inside words removed, a command text that names it anywhere but as the pattern of grep, rg or git grep (the third review of #43), or lists it by a prefix expansion (${!CLAUDE@}), or runs env -S, or runs a `factory` command beside one that drops the environment (env -i, -, --ignore-env*, -u, by any path; exec -c; unset or export -n of a name built at run time; sudo, su), is refused for every agent type; a program that clears its own environment is past what the fence reads, and the command itself refuses a caller with Claude Code among its parents (the review of #43 and its second review)",
    "COPIES": "where a space's orders each work in a copy of their own (board.own_copies), no agent writes the space's own folder: the kit brings each order's work into it once it is confirmed; a copy is written by the agent whose order it is, while the order is picked, and by a subagent only in the first one it wrote to; `git push`, `git worktree` and what else reaches past the copy into the space's repository is the kit's (v2.0.0, part 3, K1)",
    "INSTALLS": "no agent installs into an environment, or takes anything out of one (pip, conda, uv pip): a library, or another version of one, is an order the kit works, `factory board add version`; a pip called by its own path outside the factory's environments passes (v2.0.0, part 2)",
    "OUTSIDE_SESSION": "an agent starts no process outside its own session, whose parents would not be the agent's: tmux but its reads (ls, list-*, has-session, show-*, capture-pane, display without #()) and a send-keys with no target, to its own pane (the third review of #43); at, batch, systemd-run, crontab (but -l), screen (the second review of #43)",
    "KIT": "the installed kit (the checkout this fence came from, or --kit) is written by no agent, by any tool, in an update window or out of one: a repair the millwright files goes in by the kit's own process, once a second reader has passed it (v2.0.0); a program that writes the kit is past what the fence reads, and the charter carries that rule (v20.5)",
    "REPAIR": "`factory repair file`, `report`, `tell` and `restart` are the millwright's: every other agent is refused them; `read`, a second reader's answer on a repair, is run by the millwright's subagent repair-reader alone, named in the hook input's agent_type, and its agent_id, never by the session that filed it or a session started as it (`claude --agent`); `undo`, `scout` and `again` are the owner's alone, refused to every agent (OWNER_ONLY), and the command refuses a Claude Code caller itself; `show` and `status` only read (v20.5; v2.0.0)",
    "STEP": "`factory step`, the list by which a new factory is put together, is the millwright's: every other agent is refused it (v2.0.0)",
    "WINDOW_CHECK": "`factory window check`, the read-back of an open update window, is the millwright's: every other agent is refused it; `factory verify` stays the owner's (v18.1)",
    "RULES_UPKEEP": "the millwright writes a crew repository's CLAUDE.md below its first import line, with the Write and Edit tools, and adds no import line; the import line stays the update window's: an open window that lists the file lets the millwright change it whole, with the Write or Edit tool, never by a shell write (v18.1), and no other agent changes it at all",
    "OWNER_MAIL": "the vault writes the owner one letter a day, by the Write tool, in its own name and dated today; a second only when it asks `an emergency` or replies to a letter of theirs still in its mailbox",
    "HALT": "the halt's record (<tools_dir>/halt/: halt.json, spans.jsonl, interrupted.json) is the owner's, written and removed by `factory halt` and `factory resume` alone: no agent writes, edits, moves or deletes it, by any tool, the millwright in an update window included, nor runs either command, read in the command text (a program that writes the file itself is past what the fence reads; the command refuses a Claude Code caller itself); a halt changes nothing else this fence judges (V20, the halt addendum; the rulings of 2026-12-10 evening, 4)",
    "DESK": "the desk writes no file, by any tool: its words go out by `factory desk`, which the kit reads first (v2.0.0)",
    "DECISION_BY": "every decision note says who decided: the vault's Write of a new note in <vault>/Decisions/ carries `by:` in its front matter, and no Write or Edit removes it (a Bash write is not judged on its content: the vault's charter carries the rule)",
}
BOARD = ("Board/Goals", "Board/Tasks")   # v14: the board notes the fence reads (READY, TASK_NOTE)
EMERGENCY = "an emergency"
SETTINGS_NAMES = ("settings.json", "settings.local.json")
WRITERS = {"Write": "file_path", "Edit": "file_path", "MultiEdit": "file_path", "NotebookEdit": "notebook_path"}
WRITE_OPS = ("write", "create", "modify", "delete")
REPAIR_OWNER = ("undo", "scout", "again")            # v20.5, v2.0.0: the repair's commands that are the owner's alone
REPAIR_READS = ("show", "status")                    # ... and those that only read
PUSH_RE = re.compile(r"(?<![A-Za-z0-9_.-])(?:factory\s+push(?![A-Za-z0-9_-])|fleet-push-)")      # v2.0.0 (part 3, K3)
VERSIONS_RE = re.compile(r"(?<![A-Za-z0-9_.-])factory\s+versions(?![A-Za-z0-9_-])")
RUNNERS = re.compile(r"^(python[0-9.]*|pypy[0-9.]*|sh|bash|dash|zsh|ksh|env|exec|nohup|timeout|nice|sudo|su|xargs"
                     r"|uv|runuser|setsid|stdbuf|time)$")     # the rulings of 2026-12-05: what runs a script it is given
READ_ONLY_FACTORY = (["board", "jobs"], ["board", "show"], ["board", "unplanned"],   # v19.3 (K5); the review of #45
                     ["board", "before"],                                             # v2.0.0 (part 6, K3): an older factory's
                     ["board", "brief"], ["table", "check"],                          # v22.2 (K1): the order-inspector's
                     ["check", "vault"], ["repair", "show"], ["repair", "status"])      # v2.0.0: the repair-reader's
READ_ONLY_WHOLE = (["board", "sort"], ["board", "sort", "--all"])      # v2.0.0 (part 6, K4): these words and no more; with an item it settles one
REPAIR_READER = "repair-reader"      # v2.0.0 (part 6, K1): the second reader of a repair, which alone runs `factory repair read`


def reads_only(args):
    """`factory` with these arguments changes nothing: a read, or where an order's copy is and its tests (v2.0.0, part 3)."""
    return args[:2] in READ_ONLY_FACTORY or args in READ_ONLY_WHOLE or args[:1] == ["copy"] and args[1:2] != ["submodules"]


READ_ONLY_SUBAGENTS = ("scout", "reader", "second-reader",    # v17.6: named in the hook input's agent_type
                       # v19.3 (K5): the planner's, each returning what it found to the planner, which writes the board
                       "spec-reader", "diff-reader", "task-drafter", "code-scout", "order-writer",
                       REPAIR_READER,
                       "log-reader")                           # v19.4 (K5): a room's, reading one long output
# the review of #46 (3): the inspector's three, each returning findings to the inspector, which rules
# v22.2 (K1): the order-inspector inspects one report whole and returns a proposed verdict; the inspector files it
INSPECTOR_SUBAGENTS = ("test-inspector", "test-runner", "code-checker", "order-inspector", "phase-checker")
INSPECTOR_SUBAGENT_GIT = ("commit", "push", "tag", "notes", "update-ref", "am", "merge", "rebase", "cherry-pick", "revert")
# v19.4 (K5): the git a housekeeper may run, each reading only
# v2.0.0 (part 1, K7): `git tag` that only reads: options that make it a list or a check of names, and those that only shape a list
TAG_LISTS = re.compile(r"-(?=.*[lnv])[liv]*(?:n[0-9]*)?|--list|--verify|-h|--help|--(?:no-)?(?:contains|merged)(?:=.*)?|--points-at(?:=.*)?")
TAG_SHAPES = re.compile(r"-i|--ignore-case|--(?:sort|format)(?:=.*)?|--(?:no-)?(?:color|column)(?:=.*)?|--omit-empty", re.S)
# the options that stand for tags without naming one: (the verbs, the shortest git takes for it there, the option)
TAG_ALL = ((("update-ref", "send-pack"), "--s", "--stdin"), (("push", "send-pack"), "--m", "--mirror"),
           (("push", "fetch", "pull"), "--ta", "--tags"), (("push",), "--fol", "--follow-tags"),
           (("fetch", "pull"), "--prune-", "--prune-tags"))
HOUSEKEEPER_GIT = ("status", "diff", "log", "show", "ls-files", "grep", "blame", "rev-parse", "describe", "shortlog")
VAULT_WORKERS = ("scribe", "mail-clerk")                       # v18.3 (K2): the vault's two writing subagents
WITHDRAWN = "withdrawn"      # v16.8 (K6): <runs>/withdrawn/, a requester's own waiting requests, withdrawn


def request_fields(text):
    """A run request's front matter -> {field: value}, the first of each; None when it has none."""
    if not text.startswith("---\n"):
        return None
    fields = {}
    for line in text[4:].split("\n---", 1)[0].splitlines():
        key, sep, value = line.partition(":")
        if sep:
            fields.setdefault(key.strip(), value.strip())
    return fields
HARMLESS = ("/dev/null", "/dev/stdout", "/dev/stderr")
MAX_DELETE_WALK = 200000  # entries read below a folder being deleted, looking for settings files


class Refusal(Exception):
    def __init__(self, rule, missed):
        Exception.__init__(self, missed)
        self.rule, self.missed = rule, missed


BANNER = "write fence"  # until the config is read: a refusal that cannot read it still says what refused


def banner(config):
    return config.fence.get("banner") or "%s write fence" % config.name


def message(rule, lines, title=BANNER):
    return "\n".join(["REFUSED by the %s  [%s]" % (title, rule), "  Rule: %s" % RULES[rule]] + ["  " + l for l in lines])


def load_bash_scan(here, config):
    path = os.path.join(here, "bash_scan.py")
    with open(path, "rb") as h:
        data = h.read()
    pin = config.fence.get("bash_scan_sha256_prefix") or BASH_SCAN_PIN
    if not hashlib.sha256(data).hexdigest().startswith(pin):
        raise ValueError("bash_scan.py does not match its pinned hash")
    spec = importlib.util.spec_from_file_location("bash_scan", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["bash_scan"] = module
    spec.loader.exec_module(module)
    return module


def own_dirs(config, agent):
    """An agent's folders: its dir and its also_dirs, the same write lane (judge, 4)."""
    entry = config.agents[agent]
    return [config.at_root(entry["dir"])] + [config.at_root(x) for x in entry["also_dirs"]]


def window_file(config):
    """The update window: a file only the owner writes (fleet-apply kit), naming what the millwright may write."""
    return config.at_root(config.ops["update_window"])


def room_dirs(config):
    """Every room's dir and also_dirs: a crew repository is one of them, or a repository directly inside one."""
    return [os.path.realpath(config.at_root(d)) for a in config.agents.values() if a["type"] == "room"
            for d in [a["dir"]] + a["also_dirs"]]


def lane_text(config, agent):
    """v17.4 (K1): what judge() lets the millwright write, in words, for the block on its page: rendered from the
    settings the fence itself reads (own_dirs, its mailbox, window_file, room_dirs), never from prose kept beside it."""
    parts = ["your folder %s" % ", ".join("`%s`" % d for d in own_dirs(config, agent)),
             "your mailbox `%s/%s/`" % (config.correspondence, config.mailbox(agent))]
    if config.agents[agent]["type"] == "millwright":
        parts.append("while an update window is open, exactly the paths it lists (`%s`)" % window_file(config))
        parts.append("a crew repository's `CLAUDE.md` below its first import line, with the Write and Edit tools (the "
                     "repositories in %s)" % ", ".join("`%s`" % d for d in room_dirs(config)))
    return "; ".join(parts) + ". Nothing else"


def module_run(args):
    """[module, its words] of what follows `python`, where it runs a module (-m pip, -mpip, -Im pip); else []."""
    i = 0
    while i < len(args) and args[i].startswith("-") and args[i] != "-":
        if args[i].startswith("--"):
            i += 1
            continue
        for n, letter in enumerate(args[i][1:], 2):
            if letter == "m":
                return ([args[i][n:]] if args[i][n:] else []) + args[i + 1:]
            if letter == "c":
                return []
            if letter in "WX":                          # its value: the rest of the word, else the next
                i += not args[i][n:]
                break
        i += 1
    return []


class Fence:
    def __init__(self, config, agent, tmp_dir, scratchpad, cwd, home, here, now=None, kit=None):
        self.sub_id = None       # v2.0.0 (part 3): the subagent the call is from
        self.notes = []          # v17.9 (K8): what an allowed write tells the agent (hookSpecificOutput.additionalContext)
        if agent not in config.agents:
            raise ValueError("unknown agent %r (known: %s)" % (agent, ", ".join(sorted(config.agents))))
        self.config, self.agent, self.home, self.cwd = config, agent, home, cwd
        self.here, self.now, self._gate = here, now, "unread"
        self.root = config.root
        self.tmp = os.path.realpath(tmp_dir or config.fence["system_temp"])
        self.scratch = os.path.realpath(scratchpad) if isinstance(scratchpad, str) and os.path.isabs(scratchpad) else None
        entry = config.agents[agent]
        self.repo = config.at_root(entry["dir"])
        # further directories an agent owns (also_dirs): the same write lane as the first
        self.repos = own_dirs(config, agent)
        # the vault's conformance record: the inspector's lane inside the vault, and the one folder the vault never writes
        self.kind = entry["type"]
        self.conformance = os.path.join(config.vault_dir, "Conformance")
        if self.kind == "inspector":
            self.repos.append(self.conformance)
        self.vault_git = [os.path.join(config.vault_dir, ".git", "hooks"), os.path.join(config.vault_dir, ".git", "config")]
        # auto-memory lane: <HOME>/.claude/projects/<D>/memory/ where D starts with the slug of the own repo path
        self.mem_base = os.path.join(os.path.realpath(home), config.fence["memory_projects_dir"])
        self.mem_slug = self.repo.replace("/", "-").replace("_", "-")
        self.all_corr = entry["all_correspondence"]
        self.own_box = config.mailbox(agent)          # v14: the millwright's is issues
        self._upkeep = None                           # v14: a crew CLAUDE.md whose new text the fence has read and passed
        self.corr = config.correspondence
        self.broadcast, self.handled = config.layout["broadcast"], config.layout["handled"]
        self.runs = config.layout["runs"]
        # the hook directories (the installed one and this file's own): no agent writes them. (Before v17.5 this comment
        # said the orchestrator might; its exception never covered them: only a settings file under another agent's
        # repository, and the hook directory is in none)
        self.hook_dirs = {config.at_root(config.fence["hook_dir"]), os.path.realpath(here)}
        # protected from every agent, the orchestrator included: the kit's hooks (this fence's own folder, and the
        # checkout a pinned copy came from) and the factory's settings
        self.kit_hooks = [os.path.realpath(os.path.dirname(here))] + ([os.path.realpath(os.path.join(kit, "hooks"))] if kit else [])
        # the update window: a file only the owner writes (fleet-apply kit), naming what the millwright may write
        self.window_file = window_file(config)
        self.policy_files = {config.path, self.window_file}
        self._window = "unread"
        self.roots_dir = config.roots
        self.orchestrator = config.planner           # v19.3 (K10): the planner in the orchestrator's place
        self.is_orch = agent == config.planner
        self.orch_repo = config.at_root(config.agents[config.planner]["dir"]) if config.planner else None
        # v14: the kit checkout whose bin/ holds the vault check (READY): --kit for a pinned fence, else this fence's own
        self.kit = os.path.realpath(kit) if kit else os.path.dirname(os.path.dirname(os.path.realpath(here)))

    def gate(self):
        """The usage state, read once and only when a write is judged: reads never touch the meter, and a
        missing module or meter must not break them. Returns None when writes are free, else a dict."""
        if self._gate == "unread":
            import usage_gate
            g = self.config.gate
            info = usage_gate.state(self.config.at_root(g["meter_file"]), g["threshold"], self.now)
            self._gate = None if info["state"] == "ok" else info
        return self._gate

    def window_paths(self):
        """The paths an open update window lets this agent write, as a set of real paths; empty when no window is
        open for it. A window is open while now < expires_at. A missing, unreadable or malformed window file is a
        closed window: the fence then judges as it always does."""
        if self._window == "unread":
            self._window = set()
            if self.config.agents[self.agent]["type"] != "millwright":
                return self._window
            try:
                with open(self.window_file, encoding="utf-8") as handle:
                    window = json.load(handle)
                now = self.now if self.now is not None else time.time()
                expires = window["expires_at"]
                if (isinstance(window, dict) and window.get("agent") == self.agent and isinstance(window.get("paths"), list)
                        and isinstance(expires, (int, float)) and not isinstance(expires, bool) and now < expires):
                    self._window = {os.path.realpath(self.config.at_root(p)) for p in window["paths"] if isinstance(p, str) and p}
            except (OSError, ValueError, KeyError, TypeError):
                self._window = set()
        return self._window

    def gate_refusal_text(self, info):
        escalate = self.config.gate["escalate_to"]
        to = (self.config.owner_mailbox if self.agent == escalate or not escalate else escalate) + "/"
        letter = "File one letter to `%s` saying what you were doing and what is uncommitted, then end your turn." % to
        if info["state"] == "gated":       # the first review of #49 (gate 5): the limit that shut it, at its own reading
            limit = info.get("limit") or "seven_day"
            used = ((info.get("limits") or {}).get(limit) or {}).get("used_percentage", info.get("used"))
            used = "%d%%" % int(used) if isinstance(used, (int, float)) else "the threshold"
            if limit == "seven_day":
                return "Factory stopped at %s weekly usage. Write nothing else. %s" % (used, letter)
            # V20, the owner's decision on #49 (gate 2): a shut by a shorter limit is one letter, the watcher's
            return ("Factory stopped at %s of its %s limit, until that window resets. Write nothing else, and no "
                    "letter: the kit writes the owner once for this stop. End your turn; your work stays as it is."
                    % (used, limit))
        return "Factory stopped: the usage meter is %s (%s), so the fence cannot tell that usage is below the limit. Write nothing else. %s" % (
            info["state"], info["detail"], letter)

    def is_new_letter(self, literal, real, op, makes_directory):
        """A file CREATED directly at <mail folder>/<mailbox>/<name>.md, the one write a gated factory may make."""
        if op not in ("write", "create") or makes_directory or not self.under(real, self.corr):
            return False
        parts = os.path.relpath(real, self.corr).split(os.sep)
        return (len(parts) == 2 and parts[0] not in (self.broadcast, self.handled) and parts[1].endswith(".md")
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
        # V20, the halt (H1): the halt's record is the owner's, before the update window, so no window opens it
        if op in WRITE_OPS:
            record = self.halt_folder()
            if any(self.under(x, record) for x in (literal, real)) or (op == "delete" and self.under(record, real)):
                raise Refusal("HALT", "%s is the halt's record, the owner's: `factory halt` and `factory resume` alone write "
                              "it; lane missed: none" % real)
        if op in WRITE_OPS and getattr(self, "kind", None) == "desk":       # v2.0.0 (part 5, K2)
            raise Refusal("DESK", "%s: the desk writes no file; lane missed: `factory desk notice` and `progress`" % real)
        # 0. weekly usage: a gated factory writes letters and nothing else (checked first, even for the orchestrator)
        info = self.gate()
        if info and not self.is_new_letter(literal, real, op, makes_directory):
            raise Refusal("USAGE_GATE", self.gate_refusal_text(info))
        # 0b. an open update window: the millwright writes exactly the listed paths (a file, never a folder below it),
        # settings files included. factory.toml, the window file and the kit's hooks are never listable (fleetkit refuses
        # them), and are refused here even if a window lists them.
        protected = any(x in self.policy_files or self.under(x, k) for x in (literal, real) for k in self.kit_hooks + [self.kit])
        if not protected and op != "delete" and not makes_directory and real in self.window_paths():
            return
        # 0b''. v20.5: the installed kit is no agent's to write, by any tool, in a window or out of one; a repair goes in
        # by the kit's own process (bin/restarts.py), which no agent runs
        # (the kit's hooks stay FENCE_FILES, below)
        in_kit_hooks = any(self.under(x, k) for x in (literal, real) for k in self.kit_hooks)
        if op in WRITE_OPS and not in_kit_hooks and (any(self.under(x, self.kit) for x in (literal, real)) or (
                op == "delete" and self.under(self.kit, real))):
            raise Refusal("KIT", "%s is the installed kit, which no agent writes, in a window or out of one; lane missed: "
                          "a fix is filed (`factory repair file`), and the kit applies it once a second reader has passed "
                          "it" % real)
        # 0b'. v14: the millwright's rules upkeep, a crew repository's CLAUDE.md whose new text judge_upkeep has read
        if self.kind == "millwright" and op in ("write", "modify") and self._upkeep is not None and real == self._upkeep:
            return
        # 0c. deleting a folder deletes what it holds: each protected file or folder below it is judged as a delete of
        # its own first (a link is removed as itself, never followed)
        if op == "delete" and os.path.isdir(literal) and not os.path.islink(literal):
            for inner in self.protected_below(real):
                self.judge(inner, "delete")
        # 0c'. v19.1 (K3, K5): the board's record and the notes it renders are the kit's, written by `factory board` alone
        if op in WRITE_OPS and self.board_converted() and (
                any(self.board_path(x) for x in (literal, real)) or (op == "delete" and self.under(self.board_record(), real))):
            raise Refusal("BOARD", "%s is the board's record or a note the kit renders from it; lane missed: `factory board` "
                          "(factory board, with no command, lists them; board.may says whose each is)" % real)
        # 0d. the vault: never the conformance record, nor its repository's git hooks or config
        if self.kind == "vault":
            if any(self.under(x, self.conformance) for x in (literal, real)) or (op == "delete" and self.under(self.conformance, real)):
                raise Refusal("CONFORMANCE", "%s is the inspector's conformance record; lane missed: the vault writes the rest of %s"
                              % (real, self.config.vault_dir))
            if any(self.under(x, g) for x in (literal, real) for g in self.vault_git) or (
                    op == "delete" and any(self.under(g, real) for g in self.vault_git)):
                raise Refusal("VAULT_GIT", "%s is the vault repository's git hooks or config; lane missed: none, git itself "
                              "writes the rest of .git/" % real)
        # 0e. a repository's .git/config*: git writes it, never an agent by hand (core.hooksPath carries the merge trigger);
        # and a crew repository's .git is never deleted or moved away (a new one would have no hook path)
        if any(os.path.basename(x).startswith("config") and os.path.basename(os.path.dirname(x)) == ".git" for x in (literal, real)):
            raise Refusal("HOOKS_PATH", "%s is a repository's git config; lane missed: none, git writes it itself" % real)
        if op == "delete" and real in self.crew_gits():
            raise Refusal("HOOKS_PATH", "%s is a crew repository's .git, which holds the merge trigger's hook path; lane "
                          "missed: none, a crew repository is never removed by an agent" % real)
        # v2.0.0 (part 1, K7): nor a tag's own file, or the list git packs them in
        if any(re.search(r"/\.git/(?:refs/tags(?:/|$)|packed-refs$%s)" % ("|refs$" if op == "delete" else ""), x) for x in (literal, real)):
            raise Refusal("NO_TAG", "%s holds a repository's tags; lane missed: none, a tag is the kit's, made when the owner signs a "
                          "version of the project" % real)
        # 0f. v17.7 (K4): an installed generated file is closed to every agent
        self.judge_generated(literal, real, op)
        # 1. the orchestrator's own root, never writable, not even by it
        if self.is_orch:
            own_page = os.path.join(self.roots_dir, self.orchestrator + ".md")
            own = (self.under(real, os.path.join(self.orch_repo, ".claude")) or real == os.path.join(self.orch_repo, "CLAUDE.md")
                   or real == own_page)
            if own:
                raise Refusal("OWN_ROOT", "%s is the planner's own root or settings; lane missed: none, this is refused even for the planner" % real)
        # 2. settings, hook, factory settings
        named = [os.path.basename(x) in SETTINGS_NAMES or any((os.sep + ".claude" + os.sep + d + os.sep) in (x + os.sep)
                                                             for d in ("agents", "skills"))     # v17.6: skills too
                 for x in (literal, real)]
        in_hook = any(self.under(x, d) for x in (literal, real) for d in self.hook_dirs)
        protected = any(x in self.policy_files or self.under(x, k) for x in (literal, real) for k in self.kit_hooks)
        if any(named) or in_hook or protected:
            raise Refusal("FENCE_FILES", "%s is a settings file, the hook directory or factory.toml; lane missed: no lane covers it%s" % (
                real, self.where_it_goes(real)))
        # 2b. v2.0.0 (part 3, K1): an order's own copy, and the space's folder, which only the kit writes then
        if op in WRITE_OPS and self.judge_copies(literal, real, op):
            return
        # 3. lanes (v17.5: the orchestrator's privilege over other agents' settings, pages and rules is gone)
        if any(self.under(real, r) for r in self.repos):
            return
        for base in (self.tmp, self.scratch):
            if base and self.under(real, base):
                return
        if self.in_memory_lane(real):
            return
        if self.under(real, self.corr):
            parts = os.path.relpath(real, self.corr).split(os.sep)
            if parts[0] == self.runs:
                if real == getattr(self, "_withdrawal", None) and op in ("write", "modify") and not makes_directory:
                    return                            # v16.8 (K6): the requester's reason line, judged on its text
                import mailnames
                named = mailnames.parse(parts[-1])
                writer = self.kind in ("room", "inspector") or (self.kind == "millwright" and real == getattr(self, "_fix_request", None))
                if (writer and len(parts) == 2 and named is not None
                        and named["sender"] == self.agent
                        and op in ("write", "create") and not makes_directory
                        and not os.path.lexists(real) and not os.path.lexists(literal)):
                    return
                raise Refusal("RUNS", "%s (%s) in the run-request queue; lane missed: %s" % (
                    real, op, "a NEW .md directly at %s/%s/<date>-%s[-<t212 or wo27>]-<slug>.md" % (self.corr, self.runs, self.agent)
                    if self.kind in ("room", "inspector") else
                    "the millwright files one by the Write tool, `from:` its own name, `batch: fix` and `letter:` naming "
                    "the issues letter the job came from" if self.kind == "millwright" else
                    "only rooms, the inspector and the millwright file run requests"))
            old_box = self.config.old_names().get(parts[0])
            if old_box is not None and op != "delete":         # v17.3 (K4): an old name delivers nothing
                raise Refusal("MAILBOX_OLD_NAME", "%s is in %s/%s/, an old name of %s's mailbox: no hook, drain or poke "
                              "delivers it; lane missed: send it to %s/%s/<name>.md" % (real, self.corr, parts[0], old_box,
                                                                                        self.corr, old_box))
            # v2.0.0 (part 5, K5): a chat outside the factory has no mailbox, so a letter there reaches nobody
            if op in ("write", "create") and len(parts) >= 2 and parts[0] not in self.config.own_mailboxes():
                raise Refusal("MAILBOX_NOBODYS", "%s: %s is no mailbox of this factory's, and nobody reads it; lane missed: an "
                              "agent's mailbox, or the vault's, which tells the owner (its digest) what a chat of the owner's needs to "
                              "know" % (real, parts[0]))
            if op in ("write", "create") and self.config.agents.get(parts[0], {}).get("type") == "desk":       # K2
                raise Refusal("MAILBOX_NOBODYS", "%s: the desk reads no mail; lane missed: what the owner is to be asked is "
                              "`factory board ask`, a gap raised to the owner, or the vault's digest" % real)
            # v2.0.0 (part 5, K3): an Edit of a file that is not there makes it, and so do patch, ex and truncate
            if op == "modify" and not os.path.lexists(real):
                raise Refusal("MAILBOX_LETTER_ONLY", "%s is not there, and this would make it; lane missed: a new letter is made "
                              "whole, with the Write tool, which the fence reads" % real)
            # the third review of #35: a file in a handled/ folder is trusted as a letter already judged, so nothing is
            # created there but by the move of a letter already in the mail folder (its name kept)
            # (another agent's handled/ stays MAILBOX_HANDLED's: refused whatever the write)
            if (len(parts) == 3 and parts[1] == self.handled and op in ("write", "create") and not makes_directory
                    and (parts[0] == self.own_box or self.all_corr)
                    and not getattr(self, "_kept_name", False) and not os.path.lexists(real)):
                raise Refusal("HANDLED_MOVES", "%s would be a new file in %s/%s/%s/; lane missed: a letter reaches "
                              "handled/ only by its own move from the mailbox, its name kept (`mv %s/%s/<name>.md "
                              "%s/%s/%s/`)" % (real, self.corr, parts[0], self.handled, self.corr, parts[0],
                                                 self.corr, parts[0], self.handled))
            if (len(parts) == 2 and parts[1].endswith(".md") and op in ("write", "create") and not makes_directory
                    and parts[0] != self.config.owner_mailbox          # the owner's mailbox: OWNER_MAIL's own rule
                    and not getattr(self, "_kept_name", False) and not os.path.lexists(real)):
                self.judge_letter_name(real, parts[1], sent=parts[0] not in (self.own_box, self.broadcast))
            if parts[0] == ISSUES and len(parts) >= 2 and parts[1] == "waiting":     # v17.4 (K3)
                self.judge_waiting(real, literal, op, makes_directory, parts)
                return
            if parts[0] == self.broadcast:
                if op == "delete":
                    raise Refusal("BROADCAST_DELETE", "%s is in the broadcast folder; lane: edit in place only" % real)
                return
            # the review of #36: a letter already in the mail folder is never written again, by any agent (a forged
            # verdict needs no new file: an Edit, a `sed -i` or an append of a real letter would do)
            if (op in ("write", "modify") and not makes_directory and self.a_letter(raw) and parts[-1].endswith(".md")
                    and (os.path.lexists(real) or os.path.lexists(literal)) and not os.path.isdir(real)):
                raise Refusal("LETTER_KEPT", "%s is a letter already in the mail folder; lane missed: none, a letter is "
                              "never written again; a correction is a new letter of your own" % real)
            if parts[0] == self.own_box or self.all_corr:
                return
            if len(parts) == 1:
                raise Refusal("OUT_OF_LANE", "%s is in the mail folder but not in a mailbox; lane missed: your own mailbox is %s/%s/" % (real, self.corr, self.agent))
            if parts != ["."] and len(parts) >= 2 and parts[1] == self.handled:
                raise Refusal("MAILBOX_HANDLED", "%s is below %s/%s/%s/; lane missed: your own mailbox is %s/%s/" % (real, self.corr, parts[0], self.handled, self.corr, self.agent))
            if len(parts) == 2 and parts[1].endswith(".md") and op in ("write", "create") and not makes_directory:
                if os.path.lexists(real) or os.path.lexists(literal):
                    raise Refusal("MAILBOX_LETTER_ONLY", "%s already exists in another agent's mailbox (overwrite/edit refused); lane missed: letters are new files only" % real)
                return
            raise Refusal("MAILBOX_LETTER_ONLY", "%s (%s) in another agent's mailbox; lane missed: only a NEW file directly at %s/<agent>/<name>.md" % (real, op, self.corr))
        raise Refusal("OUT_OF_LANE", "%s is outside every lane of %s (own repo %s, own mailbox, letters, broadcasts, scratchpad %s, %s, auto-memory %s-*/memory/)%s" % (
            real, self.agent, ", ".join(self.repos), self.scratch or "(none given)", self.tmp, self.mem_base + os.sep + self.mem_slug,
            self.where_it_goes(real)))

    def a_letter(self, raw):
        """Whether raw is a letter already in the mail folder: directly in a mailbox, in its handled/, or waiting in
        issues/waiting/ (v17.4)."""
        try:
            real = self.resolve(raw)[1]
        except Refusal:
            return False
        if not self.under(real, self.corr):
            return False
        parts = os.path.relpath(real, self.corr).split(os.sep)
        return parts[0] != self.broadcast and (len(parts) == 2 or (len(parts) == 3 and (
            parts[1] == self.handled or (parts[0] == ISSUES and parts[1] == "waiting"))))

    STATUS_LINES = (("**Order:**", "factory board done <wo> --commit <sha> --test <requirement>=<test> ..."),
                    ("**Stage:**", "factory board done <wo> --commit <sha> --test <requirement>=<test> ..."),
                    ("**Commit:**", "factory board done <wo> --commit <sha> --test <requirement>=<test> ..."),
                    ("**Verdict:**", "factory board rule <wo> confirm, or deny --failed <requirement>[,...] "
                                     "\"<notes>\""))       # v19.4 (K3): a denial names the requirement that failed
    STATUS_ASKS = (("a work package", "factory board add order <task> <what-it-does>"),
                   ("an inspection", "factory board done <wo> ...: a done report puts the inspection on the "
                                     "inspector's list"))

    def judge_status_letter(self, inp, raw):
        """v19.2 (K7): a new letter in a mailbox (not the run queue) that carries a status is refused, naming the
        board command to use instead."""
        corr = getattr(self, "corr", None)
        text = inp.get("content") if isinstance(inp, dict) else None
        if not corr or not isinstance(raw, str) or not isinstance(text, str):
            return
        literal, real = self.resolve(raw)
        parent = os.path.dirname(real)
        if os.path.dirname(parent) != os.path.realpath(corr) or not real.endswith(".md"):
            return
        if os.path.basename(parent) == self.config.layout.get("runs", "runs"):
            return
        for line in text.splitlines():
            stripped = line.strip()
            for mark, command in self.STATUS_LINES:
                if stripped.startswith(mark):
                    raise Refusal("STATUS_LETTER", "%s carries a status (%s): an order's status is the board's; lane "
                                  "missed: %s" % (os.path.basename(real), mark.strip("*:"), command))
            if stripped.lower().startswith("**asking for:**"):
                asked = stripped[len("**asking for:**"):].strip().lower()
                for kind, command in self.STATUS_ASKS:
                    if asked.startswith(kind):
                        raise Refusal("STATUS_LETTER", "%s asks for %s: that is the board's, not a letter's; lane "
                                      "missed: %s" % (os.path.basename(real), kind, command))

    def judge_letter_name(self, real, name, sent=True):
        """The review of #35 (item 1): a letter's name says who wrote it, and the kit's floor pass acts on it so. A new
        letter whose name parses to a sender other than the writer's own stem (or one of its old names) is refused;
        `factory`, the kit's own, included. v2.0.0 (K3): a letter sent to
        another's mailbox under a name that is no letter's, the first generation's included, is refused with the right shape."""
        import mailnames
        why = mailnames.misshapen(name)
        if why and sent:
            raise Refusal("LETTER_NAME", "%s: %s; lane missed: the same letter under a name of that shape, like "
                          "<date>-%s-wo27-<slug>.md" % (real, why, self.agent))
        named = mailnames.parse(name)
        if named is None:
            return
        own = {self.agent} | set(self.config.agents.get(self.agent, {}).get("aliases") or [])
        if named["sender"] not in own:
            raise Refusal("LETTER_SENDER", "%s is named for %s, not for you (%s); lane missed: a letter you write carries "
                          "your own name, <date>-%s[-<t212 or wo27>]-<slug>.md" % (real, named["sender"], self.agent, self.agent))

    def judge_generated(self, literal, real, op):
        """v17.7 (K4): the kit's record names every installed generated file; none is written, moved or deleted but by
        `factory table install` over it (judge_bash marks that one write). When the record cannot be read, a write that
        could be one (a .json, a folder's delete) is refused: the fence does not guess."""
        import generated_record
        try:
            installed = {os.path.realpath(p) for p in generated_record.current(self.config)}
        except generated_record.Unreadable as problem:
            if real.endswith(".json") or literal.endswith(".json") or (op == "delete" and os.path.isdir(literal)):
                raise Refusal("GENERATED", "%s: the kit's record of installed generated files cannot be read (%s), so the "
                              "fence cannot tell whether this is one; lane missed: none until the owner repairs %s"
                              % (real, problem, generated_record.path(self.config)))
            return
        if not installed:
            return
        why = ("lane missed: none by hand; a change is a letter to the vault (the table is the spec's), and the one way "
               "to replace it is `factory table install` with a newer file that verifies")
        import order_copies                         # v2.0.0 (part 3): and it in an order's copy
        there = order_copies.in_space(self.config, real)
        if real in installed or literal in installed or there in installed:
            if op == "write" and getattr(self, "_installing", None) in (real, literal):
                return
            raise Refusal("GENERATED", "%s is an installed generated file (method/generated-files.md); %s" % (real, why))
        if op == "delete" and os.path.isdir(literal) and not os.path.islink(literal):
            inside = sorted(p for p in installed if self.under(p, real) or there and self.under(p, there))
            if inside:
                raise Refusal("GENERATED", "%s holds the installed generated file %s; %s" % (real, inside[0], why))

    def protected_below(self, folder):
        """Inside a folder being deleted: the hook folders and factory files it holds, and every settings file. Links are
        not followed, as rm -r does not follow them. A folder too large to read in time fails closed."""
        found = [p for p in list(self.hook_dirs) + self.kit_hooks + sorted(self.policy_files) + sorted(self.crew_gits())
                 if p != folder and self.under(p, folder) and os.path.lexists(p)]
        seen = 0
        for top, dirs, files in os.walk(folder):
            seen += len(dirs) + len(files)
            if seen > MAX_DELETE_WALK:
                raise Refusal("FAIL_CLOSED", "%s holds more than %d entries; the fence cannot check it for settings files in time"
                              % (folder, MAX_DELETE_WALK))
            found += [os.path.join(top, name) for name in files if name in SETTINGS_NAMES]
        return found

    def crew_gits(self):
        """The real paths of every crew repository's .git: a room's dir or also_dir when it is a repository, else each
        repository directly inside it, and every space's at any depth (v2.0.0: where `factory apply` puts the merge trigger)."""
        if getattr(self, "_crew_gits", None) is None:
            found = {os.path.join(s["dir"], ".git") for s in self.config.spaces.values()
                     if os.path.isdir(os.path.join(s["dir"], ".git"))}
            for folder in room_dirs(self.config):
                if os.path.isdir(os.path.join(folder, ".git")):
                    found.add(os.path.join(folder, ".git"))
                elif os.path.isdir(folder):
                    for name in os.listdir(folder):
                        if os.path.isdir(os.path.join(folder, name, ".git")):
                            found.add(os.path.realpath(os.path.join(folder, name, ".git")))
            self._crew_gits = found
        return self._crew_gits

    def in_memory_lane(self, real):
        if not self.under(real, self.mem_base):
            return False
        parts = os.path.relpath(real, self.mem_base).split(os.sep)
        return len(parts) >= 3 and parts[0].startswith(self.mem_slug) and parts[1] == "memory"

    def where_it_goes(self, real):
        """v17.5 (K1, K2): for the planner (v19.3), where a change it may not write goes instead; "" for anyone else."""
        if not self.is_orch:
            return ""
        name = os.path.basename(real)
        if name in SETTINGS_NAMES or (os.sep + ".claude" + os.sep) in real:
            return ("; a setting goes in a letter to the vault asking `a vault update`, for the owner's digest, naming "
                    "the agent and the factory.toml line: the owner changes it and runs factory apply settings")
        if self.under(real, os.path.realpath(self.roots_dir)):
            return "; an agent's page goes in a letter to the vault asking `a vault update`"
        if name == "CLAUDE.md":
            return "; a stale line of a repository's CLAUDE.md goes in a letter to issues asking `a rules edit`"
        return ""

    def judge_copies(self, literal, real, op):
        """COPIES. Whether the path is in a copy this agent may write; raises Refusal for one it may not, and for a space's own folder."""
        import order_copies as oc
        top = oc.top(self.config)
        try:
            for x in (literal, real):
                if not oc.under(x, top):
                    continue
                parts = os.path.relpath(x, top).split(os.sep)
                if self.kind != "room" or len(parts) < 2:
                    raise Refusal("COPIES", "%s is in the copies' folder, %s, which the kit makes and takes away; lane missed: %s" % (
                        x, top, "the copy of an order you have picked" if self.kind == "room" else "none, only the room whose order it is writes in one"))
                if self.housekeeping_copy(x):
                    if parts[2:] == [".git"] or (op == "delete" and len(parts) == 2):
                        raise Refusal("COPIES", "%s is a housekeeping run's copy itself, which the kit makes and takes away; lane missed: what is in it" % x)
                    continue
                o = oc.order_of(self.config, parts[0], parts[1])
                if o is None or o.get("agent") != self.agent or o.get("status") != "picked":
                    raise Refusal("COPIES", "%s is the copy of %s, which is %s; lane missed: the copy of an order you have picked (`factory copy "
                                  "<order>` names it)" % (os.path.join(top, *parts[:2]), parts[1], "no order of the board" if o is None else
                                                          "%s's" % o.get("agent") if o.get("agent") != self.agent else "%s, not picked" % o.get("status")))
                if parts[2:] == [".git"] or (op == "delete" and len(parts) == 2):
                    raise Refusal("COPIES", "%s is the copy itself, which the kit makes and takes away; lane missed: what is in it" % x)
                if self.sub_id:
                    now = parts[1] + ("#" + o["phase"] if o.get("phase") else "")
                    mine, _, half = oc.pinned(self.config, self.sub_id, now).partition("#")
                    if mine != parts[1]:
                        raise Refusal("COPIES", "this subagent works in the copy of %s, the first it wrote to, and %s is in that of %s; lane missed: "
                                      "one subagent, one order; return to your room" % (mine, x, parts[1]))
                    if half and o.get("phase") and half != o["phase"]:       # v2.0.0 (part 4, K1): an order in two phases
                        raise Refusal("COPIES", "this subagent wrote in %s while it was at its %s, and it is at its %s now: whoever wrote the tests does "
                                      "not write the code they test; lane missed: none, another subagent does this" % (parts[1], half, o["phase"]))
                elif not self._by_git and os.path.basename(x) != oc.PENDING:     # v2.0.0 (part 4, K1)
                    raise Refusal("COPIES", "%s: a room writes no code and no tests itself; lane missed: a subagent of yours writes it, and your own "
                                  "hand the pending list (%s) and the commit" % (x, oc.PENDING))
            if oc.under(real, top):
                return True
            space = oc.space_at(self.config, real)
            if space is not None and oc.on(self.config, space) and self.kind != "vault":
                own = os.path.relpath(real, self.config.spaces[space]["dir"]).split(os.sep)[0] == ".factory"      # an agent's own note, never committed
                if not own and not oc.works_in_place(self.config, space, self.agent) and not self.housekeeping_copy(real):
                    raise Refusal("COPIES", "%s is in the space %s's own folder, which only the kit writes: it brings each order's work in once it is "
                                  "confirmed; lane missed: the order's own copy, which its pick names (`factory copy <order>`)" % (real, space))
        except ValueError as problem:
            raise Refusal("FAIL_CLOSED", "whose copy this is cannot be told: %s" % problem)
        return False

    def housekeeping_copy(self, path):
        """Whether a path is where this room's open housekeeping run works. judge_housekeeper has judged the housekeeper itself."""
        import housekeeping_runs
        run = housekeeping_runs.open_run(self.config, self.agent) if self.kind == "room" else None
        return run is not None and self.under(path, run[0])

    def in_a_copy(self, oc, args, cwd):
        """Whether git with these arguments runs in an order's copy, or in a space whose orders have them. Where cannot be told: yes."""
        at, i = cwd, 0
        while i < len(args) and args[i].startswith("-"):
            if args[i].startswith(("--git-dir", "--work-tree")):
                return True
            if args[i] == "-C" and at is not None:
                at = None if i + 1 == len(args) or re.search(r"[$`*?]", args[i + 1]) else os.path.join(at, os.path.expanduser(args[i + 1]))
            i += 2 if args[i] in GIT_OPTIONS_WITH_VALUES else 1
        if at is None:
            return True
        real = os.path.realpath(at)
        space = oc.space_at(self.config, real)
        try:
            return oc.under(real, oc.top(self.config)) or space is not None and oc.on(self.config, space) and not oc.works_in_place(
                self.config, space, self.agent)
        except ValueError:
            return True

    def judge_git_past(self, scan):
        """COPIES: git from a room that reaches past the copy it runs in, where its spaces' orders have copies."""
        import order_copies as oc
        if self.kind != "room" or not any(s["room"] == self.agent and oc.on(self.config, n) for n, s in self.config.spaces.items()):
            return
        for a in scan.accesses:                       # an agent's notes stand in the space's own folder: a file of them it writes, git from there it does not
            if a.operation in ("modify", "delete") and a.note.startswith("git "):
                real = os.path.realpath(a.path)
                space = oc.space_at(self.config, real)
                if space is not None and oc.on(self.config, space) and oc.under(real, os.path.join(self.config.spaces[space]["dir"], ".factory")) \
                        and not oc.works_in_place(self.config, space, self.agent):
                    raise Refusal("COPIES", "git at %s writes in the space %s's own repository, which only the kit writes; lane missed: the order's "
                                  "own copy, which its pick names (`factory copy <order>`)" % (real, space))
        for c in scan.commands:
            verb = self.git_verb(list(c.args)) if c.name == "git" else None
            rest = list(c.args)[list(c.args).index(verb) + 1:] if verb else []
            if verb and oc.past(verb, rest) and self.in_a_copy(oc, list(c.args), c.cwd):
                raise Refusal("COPIES", "`git %s` reaches past an order's copy into its space's repository, or out of it; lane missed: none, the kit "
                              "makes the copies, merges each order once it is confirmed, and pushes" % " ".join([verb] + rest[:1]))

    def judge_payload(self, payload):
        tool = payload.get("tool_name")
        self.sub_id, self._by_git = payload.get("agent_id"), False
        inp = payload.get("tool_input")
        self.sub, self.answer = payload.get("agent_type"), None
        if not payload.get("agent_id") and self.sub == REPAIR_READER:
            self.sub = None                       # `claude --agent repair-reader`: a whole session of its own, no subagent
        self.judge_read_only_subagent(payload.get("agent_type"), tool, inp)
        self.judge_housekeeper(payload.get("agent_type"), tool, inp)
        self.judge_inspector_subagent(payload.get("agent_type"), tool, inp, payload.get("agent_id"))
        self.judge_vault_worker(payload.get("agent_type"), payload.get("agent_id"), tool, inp)
        if tool in WRITERS:
            if not isinstance(inp, dict):
                raise Refusal("FAIL_CLOSED", "tool_input of a %s call is not an object" % tool)
            path = inp.get(WRITERS[tool])
            op = "write" if tool == "Write" else "modify"
            if isinstance(path, str) and path and getattr(self, "roots_dir", None):
                self.judge_page(tool, inp, path)        # v17.4 (K1): the kit's block, and the millwright's page
            if getattr(self, "kind", None) == "millwright" and isinstance(path, str) and path:
                self.judge_upkeep(tool, inp, path)
                self.read_fix_request(tool, inp, path)
            if isinstance(path, str) and path:
                self.judge_withdrawal(tool, inp, path)
            self.judge(path, op)
            if (getattr(self, "kind", None) not in (None, "millwright") and getattr(self, "config", None) is not None
                    and isinstance(path, str) and path):
                self.judge_import_line(tool, inp, path)     # v18.1 (K1): in its lane, a crew's import line is still the window's
            if getattr(self, "kind", None) == "vault":
                self.judge_vault_content(tool, inp, path)
            if tool == "Write":
                self.judge_status_letter(inp, path)      # v19.2 (K7)
                self.judge_request(inp, path)
            return
        if tool == "Bash":
            if not isinstance(inp, dict) or not isinstance(inp.get("command"), str):
                raise Refusal("FAIL_CLOSED", "a Bash call carries no command text")
            self.judge_bash(inp["command"])
            if self.answer is not None:
                self.let_answer(self.answer)
        elif getattr(self, "kind", None) == "desk":          # v2.0.0 (part 5, K2): whatever tools a server or a setting gives it
            raise Refusal("DESK", "the desk has one tool, Bash, for its command; lane missed: `factory desk`")

    def scan_writes(self, inp):
        """(scan, the accesses that write, whether any unresolved access writes) for a Bash call's command text."""
        bs = sys.modules["bash_scan"]
        try:
            scan = bs.scan_command(inp["command"], self.cwd, self.home, self.tmp)
        except bs.Unparsable as problem:
            raise Refusal("UNRESOLVED", "the command text could not be read (%s); Bash sees text, not what a script opens" % problem)
        # the review of #27: a write to /dev/null, /dev/stdout or /dev/stderr writes nothing, as judge() holds it
        writes = [a for a in scan.accesses if a.operation in WRITE_OPS
                  and a.path not in HARMLESS and self.resolve(a.path)[1] not in HARMLESS]
        return scan, writes, any(u.operation in WRITE_OPS for u in scan.unresolved)

    def judge_vault_worker(self, sub, agent_id, tool, inp):
        """v18.3 (K2): under the vault, the hook input's agent_type decides what a subagent may write. Inside a subagent
        the input carries agent_id and agent_type (Claude Code's hooks documentation); a call that carries neither is
        the vault's own. The readers are judged as read-only; the scribe and the mail clerk each have one lane; any
        other subagent of the vault, named or not (a fork's name is not documented), writes nothing: fail closed."""
        if getattr(self, "kind", None) != "vault" or (not sub and not agent_id) or sub in READ_ONLY_SUBAGENTS:
            return
        if tool not in WRITERS and tool != "Bash":
            return
        if tool == "Bash" and (not isinstance(inp, dict) or not isinstance(inp.get("command"), str)):
            raise Refusal("FAIL_CLOSED", "a Bash call carries no command text")
        if sub == "scribe":
            return self.judge_scribe(tool, inp)
        if sub == "mail-clerk":
            return self.judge_mail_clerk(tool, inp)
        if tool in WRITERS:
            raise Refusal("WORKER_LANE", "%s is a subagent of the vault the fence does not name; lane missed: none, the "
                          "vault's writing goes to its scribe or its mail clerk" % (sub or "an unnamed subagent"))
        scan, writes, unresolved = self.scan_writes(inp)
        if writes or unresolved:
            raise Refusal("WORKER_LANE", "%s is a subagent of the vault the fence does not name, and the command writes; "
                          "lane missed: none" % (sub or "an unnamed subagent"))

    def judge_scribe(self, tool, inp):
        """The scribe: the vault's pages, where the vault itself may write (judged after this as the vault: TASK_NOTE
        and the rest), never the mail folder; its shell writes only by the commit of the vault's own repository, and
        runs no `factory` command but `factory check vault`."""
        vault = os.path.realpath(self.config.vault_dir)
        if tool in WRITERS:
            path = inp.get(WRITERS[tool]) if isinstance(inp, dict) else None
            real = self.resolve(path)[1]
            if not self.under(real, vault) or self.under(real, os.path.realpath(self.corr)):
                raise Refusal("WORKER_LANE", "%s is outside the vault's pages; lane missed: the scribe writes the pages its "
                              "brief names, inside %s, never the mail folder" % (real, vault))
            return
        scan, writes, unresolved = self.scan_writes(inp)
        for c in scan.commands:
            if c.name == "git":
                self.judge_scribe_git(list(c.args))
            if c.name == "factory" and list(c.args[:2]) != ["check", "vault"]:
                raise Refusal("WORKER_LANE", "`factory %s` is not the scribe's; lane missed: `factory check vault <paths>`"
                              % " ".join(c.args[:2]))
        for a in writes:
            if not (a.operation == "modify" and self.resolve(a.path)[1] == vault
                    and (a.note.startswith("git commit") or a.note.startswith("git add"))):
                raise Refusal("WORKER_LANE", "%s (%s): the scribe's shell writes only by the commit of the vault's "
                              "repository; lane missed: the Write or Edit tool for a page, `git -C <vault> commit -m "
                              "\"<message>\" -- <paths>` once the check passes" % (a.path, a.note or a.operation))
        if unresolved:
            raise Refusal("WORKER_LANE", "the command writes where the fence cannot read; lane missed: the scribe's shell is "
                          "the check and the commit")

    def judge_scribe_git(self, args):
        """The review of #36 (1): the scribe's commit is the one exception to "the room commits, never a subagent"
        because it names its paths. `git commit` carries `--` and at least one path, and no -a, --all or --amend;
        `git add` names paths, and no -A, --all, -u, --update or `.`."""
        i = 0
        while i < len(args) and args[i].startswith("-"):     # git's own options: -C <dir>, -c <k=v>, --git-dir=...
            i += 2 if args[i] in ("-C", "-c", "--git-dir", "--work-tree") else 1
        if i >= len(args) or args[i] not in ("commit", "add"):
            return
        verb, rest = args[i], args[i + 1:]
        lane = ("`git -C <vault> commit -m \"<message>\" -- <paths>`" if verb == "commit" else
                "`git -C <vault> add -- <paths>`")
        paths = rest[rest.index("--") + 1:] if "--" in rest else None
        options = rest[:rest.index("--")] if "--" in rest else rest
        if verb == "commit":
            bad = [o for o in options if o in ("--all", "--amend") or (re.match(r"^-[A-Za-z]+$", o) and "a" in o[1:]
                                                                         and not o.startswith("--"))]
            if bad or not paths:
                raise Refusal("WORKER_LANE", "the scribe's commit names its paths after `--`, with no -a, --all or "
                              "--amend%s; lane missed: %s" % (" (%s)" % " ".join(bad) if bad else "", lane))
        else:
            named = paths if paths is not None else [o for o in options if not o.startswith("-")]
            bad = [o for o in options if o in ("-A", "--all", "-u", "--update", "--no-ignore-removal")] + \
                  [p for p in (named or []) if p in (".", ":/", "*", "./")]
            if bad or not named:
                raise Refusal("WORKER_LANE", "the scribe's add names its paths, with no -A, --all, -u or `.`%s; lane "
                              "missed: %s" % (" (%s)" % " ".join(bad) if bad else "", lane))

    def judge_mail_clerk(self, tool, inp):
        """The mail clerk: a new letter directly in a mailbox, never the owner's (judged after this as the vault's own
        letter: LETTER_SENDER and the rest); a letter's move from the vault's mailbox to its handled/, name kept;
        no edit of a letter, no page, no `factory` command."""
        corr = os.path.realpath(self.corr)
        if tool in WRITERS:
            path = inp.get(WRITERS[tool]) if isinstance(inp, dict) else None
            literal, real = self.resolve(path)
            parts = os.path.relpath(real, corr).split(os.sep) if self.under(real, corr) else []
            if (tool != "Write" or len(parts) != 2 or not parts[1].endswith(".md") or parts[0] in (
                    self.config.owner_mailbox, self.broadcast) or os.path.lexists(real) or os.path.lexists(literal)):
                raise Refusal("WORKER_LANE", "%s (%s): the mail clerk places a new letter directly in a mailbox, never the "
                              "owner's, by the Write tool; it edits no letter and writes no page" % (real, tool))
            return
        scan, writes, unresolved = self.scan_writes(inp)
        if any(c.name == "factory" for c in scan.commands):
            raise Refusal("WORKER_LANE", "the mail clerk runs no `factory` command; lane missed: none")
        box = os.path.join(corr, self.own_box)
        handled = os.path.join(box, self.handled)
        for a in writes:
            real = self.resolve(a.path)[1]
            moved_out = (a.operation == "delete" and "removes its source" in a.note and os.path.dirname(real) == box)
            moved_in = (a.note.startswith("mv destination") and (real == handled or os.path.dirname(real) == handled))
            if not (moved_out or moved_in):
                raise Refusal("WORKER_LANE", "%s (%s): the mail clerk's shell only files a letter, `mv %s/<name>.md "
                              "%s/`; lane missed: the Write tool for a new letter" % (a.path, a.note or a.operation,
                                                                                    box, handled))
        if unresolved:
            raise Refusal("WORKER_LANE", "the command writes where the fence cannot read; lane missed: `mv` of a letter "
                          "to the vault's handled/")

    @staticmethod
    def git_verb(args):
        """git's subcommand, past its own options (-C <dir>, -c <k=v>, ...); None with none."""
        i = 0
        while i < len(args) and args[i].startswith("-"):
            i += 2 if args[i] in GIT_OPTIONS_WITH_VALUES else 1
        return args[i] if i < len(args) else None

    def judge_housekeeper(self, sub, tool, inp):
        """v19.4 (K5): a room's housekeeper, named by the hook input's agent_type, writes inside the repository of its
        room's open run (hooks/housekeeping_runs.py), before the run's deadline: never a path housekeeping never
        changes, no deletion, git and `factory` only to read. Then it is judged as its room, as any subagent is. A run
        the fence cannot read refuses (fails closed)."""
        if sub != "housekeeper" or getattr(self, "kind", None) != "room":
            return
        if tool not in WRITERS and tool != "Bash":
            return
        if tool == "Bash" and (not isinstance(inp, dict) or not isinstance(inp.get("command"), str)):
            raise Refusal("FAIL_CLOSED", "a Bash call carries no command text")
        import housekeeping_runs
        try:
            run = housekeeping_runs.open_run(self.config, self.agent)
        except ValueError as problem:
            raise Refusal("HOUSEKEEPER", "%s; lane missed: none until the record is whole" % problem)
        if tool == "Bash":
            scan, writes, unresolved = self.scan_writes(inp)
            for c in scan.commands:
                if c.name == "git":
                    verb = self.git_verb(list(c.args))
                    if verb is not None and verb not in HOUSEKEEPER_GIT:
                        raise Refusal("HOUSEKEEPER", "`git %s` is not the housekeeper's: it never commits or changes "
                                      "history; lane missed: git to read (%s), and it returns what it changed to its "
                                      "room, which commits" % (verb, ", ".join(HOUSEKEEPER_GIT)))
                if c.name == "factory" and c.args[:2] not in READ_ONLY_FACTORY and c.args not in READ_ONLY_WHOLE:
                    raise Refusal("HOUSEKEEPER", "`factory %s` is not the housekeeper's; lane missed: none, it returns "
                                  "to its room, which records the run" % " ".join(c.args[:2]))
            if unresolved:
                raise Refusal("HOUSEKEEPER", "the command writes where the fence cannot read; lane missed: a write it "
                              "names, inside the run's repository")
            targets = [(a.path, a.operation) for a in writes]
            # the review of #46 (5): a formatter or linter writes files no command names, so with no run open, or past
            # its time, the housekeeper's Bash is git and factory to read (checked above) and nothing else
            others = sorted({c.name for c in scan.commands if c.name not in ("git", "factory")})
            if others and (run is None or self.past(run)):
                raise Refusal("HOUSEKEEPER", "`%s`: %s; lane missed: git and factory to read, and return what you "
                              "changed to your room now" % (" ".join(others), self.no_run_words(run)))
        else:
            path = inp.get(WRITERS[tool]) if isinstance(inp, dict) else None
            targets = [(path, "write")]
        if not targets:
            return
        if run is None or self.past(run):
            raise Refusal("HOUSEKEEPER", "%s; lane missed: none, %s" % (
                self.no_run_words(run), "it writes only during the run `factory housekeep start` names" if run is None
                else "return what you changed to your room now"))
        repo, deadline = run
        for raw, op in targets:
            real = self.resolve(raw)[1]
            if not self.under(real, repo) or self.under(real, os.path.join(repo, ".git")):
                raise Refusal("HOUSEKEEPER", "%s is outside the housekeeping run's repository; lane missed: inside %s, "
                              "one repository a run" % (real, repo))
            if op == "delete":
                raise Refusal("HOUSEKEEPER", "%s: the housekeeper deletes nothing; lane missed: return it as a finding"
                              % real)
            if housekeeping_runs.never_changed(os.path.relpath(real, repo)):
                raise Refusal("HOUSEKEEPER", "%s is a test or a file that sets behaviour by its path, never "
                              "housekeeping's; lane missed: return it as a finding" % real)

    def judge_inspector_subagent(self, sub, tool, inp, agent_id=None):
        """The review of #46 (3): a subagent of the inspector's, named by the hook input's agent_type, runs no `factory`
        command but a read, no git that commits or moves history, and writes only in the system temp folder and the
        scratchpad (its throwaway copies, what a run leaves). Then it is judged as the inspector, as any subagent is."""
        if getattr(self, "kind", None) != "inspector":
            return
        if sub not in INSPECTOR_SUBAGENTS:
            if sub is not None or agent_id:        # v22.2 (K1): whatever subagent it is, none files a verdict
                self.no_verdict(sub or "a subagent", tool, inp)
            return
        if tool == "Bash":
            if not isinstance(inp, dict) or not isinstance(inp.get("command"), str):
                raise Refusal("FAIL_CLOSED", "a Bash call carries no command text")
            scan, writes, unresolved = self.scan_writes(inp)
            self.files_no_verdict(sub, scan)
            for c in scan.commands:
                if c.name == "git" and self.git_verb(list(c.args)) in INSPECTOR_SUBAGENT_GIT:
                    raise Refusal("INSPECTOR_SUBAGENT", "`git %s`: %s changes nothing; lane missed: none, it reports "
                                  "to the inspector" % (self.git_verb(list(c.args)), sub))
            if unresolved:
                raise Refusal("INSPECTOR_SUBAGENT", "the command writes where the fence cannot read; lane missed: a write "
                              "it names, in the system temp folder or the scratchpad")
            targets = [a.path for a in writes]
        elif tool in WRITERS:
            targets = [inp.get(WRITERS[tool]) if isinstance(inp, dict) else None]
        else:
            return
        for raw in targets:
            real = self.resolve(raw)[1] if isinstance(raw, str) and raw else None
            if real is None or not any(base and self.under(real, base) for base in (self.tmp, self.scratch)):
                raise Refusal("INSPECTOR_SUBAGENT", "%s: %s writes only in the system temp folder (%s) and the "
                              "scratchpad, where its throwaway copies are; lane missed: return it to the inspector" % (
                                  real or raw, sub, self.tmp))

    def no_verdict(self, sub, tool, inp):
        """v22.2 (K1): a subagent of the inspector's that is none of its own (a general-purpose one, or one the CLI does not
        name) runs no `factory` command but a read."""
        if tool != "Bash" or not isinstance(inp, dict) or not isinstance(inp.get("command"), str):
            return
        self.files_no_verdict(sub, self.scan_writes(inp)[0])

    def files_no_verdict(self, sub, scan):
        for c in scan.commands:
            if c.name == "factory" and reads_only(c.args):
                continue                                   # a read, by its name or by its path
            what = "factory " + " ".join(c.args[:2]) if c.name == "factory" else self.kit_by_path(c)
            if not what and ["board", "rule"] in [c.args[n:n + 2] for n in range(len(c.args))]:
                what = "board rule"                        # by whatever runs the kit's script (`uv run`, `python3 -m`)
            if what:
                raise Refusal("INSPECTOR_SUBAGENT", "`%s` is the inspector's own: %s files no ruling; lane missed: return "
                              "what you found, and the inspector files the verdict" % (what, sub))

    def past(self, run):
        return (self.now if self.now is not None else time.time()) > run[1]

    def no_run_words(self, run):
        if run is None:
            return "%s has no housekeeping run open" % self.agent
        return "the housekeeping run in %s is past housekeeping.minutes" % run[0]

    def kit_by_path(self, c):
        """The kit's own script a command runs by an interpreter or by path (`factory` by another name), or None."""
        runs = [c.word] if "/" in (c.word or "") else []
        if re.fullmatch(r"(?:python|pypy)[0-9.]*", c.name or ""):
            valued = sys.modules["bash_scan"].INTERPRETER_VALUED["python"]
            runs += [a for n, a in enumerate(c.args) if not a.startswith("-") and not (n and c.args[n - 1] in valued)][:1]
            if "-m" in c.args:
                runs.append(".")
        for r in runs:
            real = os.path.realpath(os.path.join(c.cwd or self.cwd or "/", r))
            if (real + os.sep).startswith(os.path.join(self.kit, "")):
                return real
        return None

    def let_answer(self, args):
        """v2.0.0 (part 6, K1): the second reader's `factory repair read` is let through once, by a note only this hook writes:
        the hook alone knows which subagent runs a command, so the command takes no answer without it (bin/repair.py's
        `readers_own`), by whatever words, script or alias it is called. A note that cannot be written: no answer."""
        folder = self.config.at_root(os.path.join(self.config.layout["tools_dir"], "repair", "answers"))
        pid = next((a for a in args[2:] if re.fullmatch(r"p\d+", a)), None)
        if pid is None:
            raise Refusal("REPAIR", "`factory repair read` names the repair, written out: factory repair read p1 --nothing; lane "
                          "missed: none")
        try:
            os.makedirs(folder, exist_ok=True)
            tmp = os.path.join(folder, ".%s.%d" % (pid, os.getpid()))
            with open(tmp, "w", encoding="utf-8") as h:
                json.dump({"t": time.time(), "nothing": "--nothing" in args}, h)
            os.replace(tmp, os.path.join(folder, pid + ".json"))
        except OSError as problem:
            raise Refusal("REPAIR", "the note that lets the reader answer cannot be written (%s); lane missed: none, say so to the "
                          "millwright" % problem.strerror)

    def judge_read_only_subagent(self, sub, tool, inp):
        """v17.6 (K1, K2): a read-only subagent writes nothing. The hook input names it (`agent_type`, inside a subagent);
        its lanes are its parent's otherwise, as a crew's are."""
        if sub not in READ_ONLY_SUBAGENTS:
            return
        if tool in WRITERS:
            raise Refusal("SUBAGENT_WRITES", "%s is a read-only subagent; lane missed: none, it reports what it found to its "
                          "parent, which writes" % sub)
        if tool != "Bash" or not isinstance(inp, dict) or not isinstance(inp.get("command"), str):
            return
        bs = sys.modules["bash_scan"]
        try:
            scan = bs.scan_command(inp["command"], self.cwd, self.home, self.tmp)
        except bs.Unparsable as problem:
            raise Refusal("UNRESOLVED", "the command text could not be read (%s); Bash sees text, not what a script opens" % problem)
        # v19.3 (K5): a `factory` command changes the factory's record whatever files it touches; reading the board is
        # anyone's
        # anyone's; the review of #45 (planner 12): and the unplanned board, and the vault's reader's `check vault`; and
        # the kit's own scripts, run by an interpreter or by path, are `factory` by another name
        for c in scan.commands:
            if c.name == "factory" and not reads_only(c.args) and not (
                    self.sub == REPAIR_READER and c.args[:2] == ["repair", "read"]):         # v2.0.0: its answer
                raise Refusal("SUBAGENT_WRITES", "%s is a read-only subagent and `factory %s` changes the factory; lane "
                              "missed: none, it reports to its parent, which runs it" % (sub, " ".join(c.args[:2])))
            if c.name == "factory" and c.args[:2] == ["repair", "read"] and getattr(self, "kind", None) == "millwright":
                self.answer = c.args              # its note is written once the whole command is let through (judge_payload)
            real = self.kit_by_path(c)
            if real:
                raise Refusal("SUBAGENT_WRITES", "%s is a read-only subagent and %s is the kit's own (`factory` by "
                              "another name); lane missed: `factory board jobs`, `show` or `unplanned` to read the "
                              "board, else it reports to its parent, which runs it" % (sub, real))
        # the review of #27: a write to /dev/null, /dev/stdout or /dev/stderr writes nothing, as judge() holds it
        writes = [a for a in scan.accesses if a.operation in WRITE_OPS
                  and a.path not in HARMLESS and self.resolve(a.path)[1] not in HARMLESS]
        if writes or any(u.operation in WRITE_OPS for u in scan.unresolved):
            raise Refusal("SUBAGENT_WRITES", "%s is a read-only subagent and the command writes; lane missed: none, it reads, "
                          "searches and runs, and reports to its parent" % sub)

    def judge_git_config(self, scan):
        """git config is the factory's: no git config write, no -c or --config-env, no GIT_CONFIG_*, GIT_DIR, GIT_WORK_TREE
        or GIT_COMMON_DIR in an assignment, env, export or declare (the v10 review: core.hooksPath has many routes)."""
        for seen in scan.commands:
            names = [a.partition("=")[0] for a in seen.assignments]
            if seen.name in ("env", "export", "declare", "typeset", "local", "readonly"):
                names += [a.partition("=")[0] for a in seen.args if not a.startswith("-")]
            for name in names:
                if name.startswith("GIT_CONFIG") or name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR"):
                    raise Refusal("HOOKS_PATH", "%s points git at other config or another repository; lane missed: none" % name)
            if seen.name != "git":
                continue
            args, i = seen.args, 0
            while i < len(args) and args[i].startswith("-"):
                a = args[i]
                if a == "-c" or (a.startswith("-c") and not a.startswith("--")) or a.startswith("--config-env"):
                    raise Refusal("HOOKS_PATH", "`git %s` sets git config for the command; lane missed: none" % a)
                i += 2 if a in ("-C", "--git-dir", "--work-tree", "--namespace") else 1
            if i < len(args) and args[i] == "config":
                rest = args[i + 1:]
                reads = ("--get", "--get-all", "--get-regexp", "--get-urlmatch", "--list", "-l", "get", "list")
                writes = ("--unset", "--unset-all", "--add", "--replace-all", "--rename-section", "--remove-section",
                          "--edit", "-e", "set", "unset", "rename-section", "remove-section", "edit")
                if not any(a in reads for a in rest) or any(a in writes for a in rest):
                    raise Refusal("HOOKS_PATH", "`git config %s` writes git config; lane missed: none, an agent reads git "
                                  "config (--get, --list) and never writes it" % " ".join(rest)[:60])

    @staticmethod
    def owner_text(command):
        """The command text with quotes, backslashes and line continuations removed, as the shell joins a word."""
        return re.sub(r"\\\n", "", command).replace("\\", "").replace("'", "").replace('"', "")

    def judge_owner_text(self, command, scan=None):
        """OWNER_SHELL on the text: the name, anywhere but as a search's pattern (search_words); a prefix expansion
        that lists it."""
        text = self.owner_text(command)
        searched = sum(a.count(OWNER_NAME) for c in (scan.commands if scan else []) for a in self.search_words(c))
        if text.count(OWNER_NAME) > searched:
            raise Refusal("OWNER_SHELL", "the command names CLAUDECODE, by which a `factory` command tells an agent from "
                          "the owner; lane missed: none, run the command as it stands, in your own session; to search for "
                          "the name, grep, rg or git grep may name it as its pattern, or spell it with a character class, as "
                          "`grep -rn 'CLAUDE[C]ODE' <path>`")
        for m in PREFIX_EXPANSION_RE.finditer(text):
            if OWNER_NAME.startswith(m.group(1)):
                raise Refusal("OWNER_SHELL", "`${!%s...}` lists the variables named %s..., CLAUDECODE among them; lane "
                              "missed: none, run the command as it stands, in your own session" % (m.group(1), m.group(1)))

    @staticmethod
    def search_words(c):
        """-> the words of a search that may name CLAUDECODE as its pattern: grep's, rg's and git grep's (the third
        review of #43, item 4), none where an option runs a program (rg --pre, git grep -O or --open-files-in-pager)."""
        args = list(c.args)
        if c.name == "git":
            i = 0
            while i < len(args) and args[i].startswith("-"):
                i += 2 if args[i] in GIT_OPTIONS_WITH_VALUES else 1
            if i >= len(args) or args[i] != "grep":
                return []
            args = args[i + 1:]
            return [] if Fence.git_grep_pager(args) else args
        if c.name not in GREPS:
            return []
        if c.name == "rg" and any(a == "--pre" or a.startswith("--pre=") for a in args):
            return []
        return args

    @staticmethod
    def git_grep_pager(args):
        """Whether git grep's words run a pager (-O, or --open-files-in-pager by any prefix git accepts, the fourth
        review of #44, finding 6). A short cluster is read letter by letter up to an option that takes a value (-e, -f,
        -A, -B, -C, -m: the rest of the word, or the next word, is that value, never an option); `--` ends the options."""
        valued = "efABCm"
        i = 0
        while i < len(args):
            a = args[i]
            if a == "--":
                return False
            if a.startswith("--"):
                opt = a[2:].split("=", 1)[0]
                if opt and "open-files-in-pager".startswith(opt):
                    return True
            elif a.startswith("-") and len(a) > 1:
                for k, ch in enumerate(a[1:]):
                    if ch == "O":
                        return True
                    if ch in valued:
                        if k == len(a) - 2:
                            i += 1                # its value is the next word
                        break
            i += 1
        return False

    @staticmethod
    def env_drops(args):
        """-> (drops, hidden) for env's words before its command: drops, a way it removes variables (-i, -, an abbreviation
        of --ignore-environment, -u, --unset); hidden, -S or --split-string, which hides its command in one word."""
        drops, hidden, i = [], False, 0
        while i < len(args):
            a = args[i]
            if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", a):
                i += 1
                continue
            if a == "-":
                drops.append("-")
            elif a == "--":
                break
            elif a.startswith("--"):
                opt, has_value = a[2:].split("=", 1)[0], "=" in a
                if opt and "ignore-environment".startswith(opt):
                    drops.append(a)
                elif opt and "unset".startswith(opt):
                    drops.append(a)
                    i += 0 if has_value else 1
                elif opt and "split-string".startswith(opt):
                    hidden = True
                elif opt and "chdir".startswith(opt) and not has_value:
                    i += 1
            elif a.startswith("-") and len(a) > 1:
                for j, ch in enumerate(a[1:]):
                    if ch == "i":
                        drops.append(a)
                    elif ch in "uCS":
                        hidden = hidden or ch == "S"
                        if ch == "u":
                            drops.append(a)
                        if j == len(a) - 2:
                            i += 1          # the value is the next word
                        break
            else:
                break
            i += 1
        return drops, hidden

    def halt_folder(self):
        return os.path.realpath(self.config.at_root(os.path.join(self.config.layout["tools_dir"], "halt")))

    def judge_halt_commands(self, scan):
        """HALT on the commands: `factory halt` and `factory resume` are the owner's alone."""
        for c in scan.commands:
            if c.name == "factory" and c.args[:1] in (["halt"], ["resume"]):
                raise Refusal("HALT", "`factory %s` is the owner's alone: it halts or resumes the whole factory; lane "
                              "missed: none, write to the owner" % c.args[0])

    @staticmethod
    def judge_versions(command):
        """OWNER_ONLY: `factory versions`, wherever a command's text has it, as the machine's settings refuse the older commands of
        the owner's. The command refuses a Claude Code caller itself, however it is run and wherever the session is."""
        if VERSIONS_RE.search(command):
            raise Refusal("OWNER_ONLY", "`factory versions` is the owner's alone: it moves every room's libraries back; "
                          "lane missed: none, another version is an order, `factory board add version`")
        if PUSH_RE.search(command):
            raise Refusal("OWNER_ONLY", "`factory push` and its helper, fleet-push-*, are the owner's alone: the kit pushes what it has merged; "
                          "lane missed: none")

    @staticmethod
    def writes_tag(verb, rest):
        """Whether a git command makes, moves or deletes a tag. An option of `git tag` not known to read counts as one that writes."""
        if verb == "tag":
            lists, words, value = False, False, False
            for a in rest:
                if value:
                    value = False
                elif TAG_LISTS.fullmatch(a):
                    lists = True
                elif a in ("--sort", "--format"):
                    value = True
                elif a.startswith("-") and not TAG_SHAPES.fullmatch(a):
                    return True
                elif not a.startswith("-"):
                    words = True
            return words and not lists
        if verb not in ("update-ref", "symbolic-ref", "push", "fetch", "pull", "send-pack", "fetch-pack"):
            return False
        for a in rest:                             # any word that names a tag, or that git takes for all of them
            if a.startswith("--"):
                if any(a.startswith(least) and whole.startswith(a) for verbs, least, whole in TAG_ALL if verb in verbs):
                    return True
                continue
            if a.startswith("-"):                  # letters in one word, up to the first that takes the rest for its value
                if verb in ("fetch", "pull") and set(re.split(r"[XsSojr]", a[1:])[0]) & {"t", "P"}:
                    return True
                continue
            for ref in a.lstrip("+").split(":"):
                bare = ref[1:] if ref[:1] == "v" else ref
                if ref == "tag" or ref.startswith(("refs/tags", "tags/")) or factory_config.naming.version_key(bare) is not None or (
                        "*" in ref and "refs/tags/".startswith(ref.partition("*")[0])):
                    return True
        return False

    def judge_tags(self, scan):
        """NO_TAG: `git tag` in any form but a list or a check of one, and a ref under refs/tags/ written another way."""
        for c in scan.commands:
            verb = self.git_verb(list(c.args)) if c.name == "git" else None
            if verb is not None and self.writes_tag(verb, list(c.args)[list(c.args).index(verb) + 1:]):
                raise Refusal("NO_TAG", "`git %s`: a tag is the kit's, made when the owner signs a version of the project; lane "
                              "missed: none, name the commit instead" % verb)

    def judge_owner_only(self, scan):
        """OWNER_ONLY: the rehearsal and the way back, run by their name or an interpreter, are the owner's alone."""
        for c in scan.commands:
            if c.name == "factory" and c.args[:1] == ["rehearsal"]:
                raise Refusal("OWNER_ONLY", "`factory rehearsal` is the owner's alone: it makes a rehearsal factory that "
                              "spends the account's usage; lane missed: none")
            if c.name == "factory" and c.args[:1] == ["put-together"]:
                raise Refusal("OWNER_ONLY", "`factory put-together` is the owner's alone: it makes a factory, with what needs root "
                              "and keys; lane missed: the millwright goes on with one by `factory step next`")
            if c.name == "factory" and c.args[:1] == ["repair"] and len(c.args) > 1 and c.args[1] in REPAIR_OWNER:
                raise Refusal("OWNER_ONLY", "`factory repair %s` is the owner's alone: no agent takes a repair "
                              "out, has a fault tried again, or files its own scout order; lane missed: none; a repair that "
                              "did not mend it is reported so (`factory repair report --not-fixed`)" % c.args[1])
            words = [c.word or c.name] + (list(c.args) if RUNNERS.match(c.name) else [])
            for w in words:
                if not w or w.startswith("-"):
                    continue
                path = os.path.normpath(os.path.join(c.cwd or self.cwd, w))
                kits = os.path.basename(path) == "together.py" and os.path.isfile(          # a kit's own, not a project's of that name
                    os.path.join(os.path.dirname(os.path.realpath(path)), "fleetkit.py"))
                if os.path.basename(path) == "rehearsal.py" or kits or os.path.basename(path) in ("merging.py", "pushing.py") and os.path.isfile(
                        os.path.join(os.path.dirname(path), "theloop.py")) or (
                        os.path.basename(path) == "back.py" and os.path.basename(os.path.dirname(path)) == "way-back"):
                    raise Refusal("OWNER_ONLY", "%s is the owner's alone (%s); lane missed: none" % (
                        path, "the merge, which the kit makes itself" if path.endswith("merging.py") else "the push, which the kit makes itself" if path.endswith("pushing.py") else "the rehearsal" if path.endswith("rehearsal.py") else
                        "what puts a factory together" if path.endswith("together.py") else
                        "the way back from an install, which takes letters and pages with it"))

    def judge_halt_text(self, command, scan=None):
        """HALT on the text (the first review of #48, H-1): the halt module imported, or its writers named, anywhere but
        as a search's pattern. The functions refuse an agent's session themselves; this refuses the attempt where the
        text shows it (a program that imports the module by a name built at run time is past what the fence reads).
        The second review (package 19, M-3): the writers qualified by the module, or halt_factory and resume_factory
        bare; the import only where the text reaches the kit's bin/; a commit message and a log's search exempt."""
        text = self.owner_text(command)
        exempt = [a for c in (scan.commands if scan else []) for a in self.halt_exempt_words(c)]
        exempt += [self.owner_text(body) for body in self.commit_message_bodies(command, scan)]   # package 21 (F-1)
        writers = len(HALT_WRITERS_RE.findall(text)) > sum(len(HALT_WRITERS_RE.findall(a)) for a in exempt)
        imports = len(HALT_IMPORT_RE.findall(text)) > sum(len(HALT_IMPORT_RE.findall(a)) for a in exempt)
        if writers or imports and self.reaches_kit_bin(text, scan):
            raise Refusal("HALT", "the command imports the kit's halt module or names its writers (halt.write, "
                          "halt.append_span, halt_factory, resume_factory): the halt's record is the owner's, written by "
                          "`factory halt` and `factory resume` alone; lane missed: none, write to the owner; `python3 "
                          "<kit>/bin/halt.py door` reads whether the factory is halted")

    @staticmethod
    def commit_message_bodies(command, scan=None):
        """Package 21 (F-1): the here-documents that are a commit's message, `git ... commit ... -m "$(cat <<EOF ...
        EOF)"` or `git ... commit ... -F - <<EOF ... EOF`, and that expand nothing: a quoted delimiter, or a body with no
        `$` and no backquote. Text, never run, as a plain `-m "..."` is. Any other shape is not exempt (fails closed).
        v20.1 (K6): `<<-` as `<<`. Its first review (finding 6): `git` must start a command (nothing before it but the
        start of the text or a `;`, `&`, `|`, `(` or newline, and blanks), the scan must show a git command whose words
        hold `commit`, and none is exempt when the text outside the bodies holds what NO_EXEMPTION_RE names."""
        if scan is not None and not any(c.name == "git" and "commit" in c.args for c in scan.commands):
            return []
        out, spans = [], []
        for m in COMMIT_HEREDOC_RE.finditer(command):
            g = 1 if m.group(3) is not None else 5
            first = max(command.rfind(ch, 0, m.start()) for ch in "\n;&|(") + 1
            if command[first:m.start()].strip():
                continue                  # git is not the command's first word: another program reads what follows
            quote, delim, body = m.group(g + 1, g + 2, g + 3)
            if any(line.lstrip("\t") == delim for line in body.split("\n")):
                continue                  # the here-document ends earlier than the match: what follows runs
            if quote or not re.search(r"[$`]", body):
                out.append(body)
                spans.append(m.span(g + 3))
        rest, at = [], 0
        for a, b in spans:
            rest.append(command[at:a])
            at = b
        rest.append(command[at:])
        return [] if NO_EXEMPTION_RE.search("\n".join(rest)) else out

    @staticmethod
    def halt_exempt_words(c):
        """-> the words that are text, never run, which may name the halt's writers or its import: a search's pattern
        (search_words), a commit's message, a log's search (GIT_TEXT_OPTIONS), glued or as the next word."""
        words = Fence.search_words(c)
        if c.name != "git":
            return words
        args = list(c.args)
        i = 0
        while i < len(args) and args[i].startswith("-"):
            i += 2 if args[i] in GIT_OPTIONS_WITH_VALUES else 1
        options = GIT_TEXT_OPTIONS.get(args[i] if i < len(args) else "")
        if not options:
            return words
        rest, out, j = args[i + 1:], [], 0
        while j < len(rest) and rest[j] != "--":
            a = rest[j]
            for o in options:
                if a == o and j + 1 < len(rest):
                    out.append(rest[j + 1])
                    j += 1
                    break
                if o.startswith("--") and a.startswith(o + "="):
                    out.append(a[len(o) + 1:])
                    break
                cluster = re.fullmatch(r"-[aeinopqsvz]*%s(.*)" % re.escape(o[1]), a) if not o.startswith("--") else None
                if cluster:
                    if cluster.group(1):
                        out.append(cluster.group(1))
                    elif j + 1 < len(rest):
                        out.append(rest[j + 1])
                        j += 1
                    break
            j += 1
        return words + out

    def reaches_kit_bin(self, text, scan):
        """Whether the command's text reaches the kit's bin/, where the halt module is (package 19, M-3): a directory
        the command or any part of it runs in is it, or one the text cannot fix (fails closed); a word of the text names
        it, absolute, from the home folder, or relative to any of those directories; or a word holds a run-time value
        beside `bin`."""
        kit_bin = os.path.join(self.kit, "bin")
        targets = {os.path.normpath(kit_bin), os.path.realpath(kit_bin)}
        cwds = [self.cwd] + [c.cwd for c in (scan.commands if scan else [])]
        if any(d is None for d in cwds):
            return True
        cwds = sorted(set(cwds))
        if any(os.path.realpath(d) in targets for d in cwds):
            return True
        for word in set(re.split(r"[\s;|&()<>=,:\[\]{}`]+", text)):
            word = word.rstrip("/")
            if not word or not ("bin" in word or re.fullmatch(r"[./]+", word) or word.startswith("~")):
                continue
            if "$" in word:
                return True
            if word.startswith("~"):
                word = self.home + word[1:]
            for d in cwds:
                full = os.path.normpath(os.path.join(d, word))
                if full in targets or os.path.realpath(full) in targets:
                    return True
        return False

    def judge_owner_commands(self, scan):
        """OWNER_SHELL on the commands: env -S always; a command that drops the environment beside a `factory` command."""
        drops = []
        for c in scan.commands:
            if c.name == "env":
                dropped, hidden = self.env_drops(c.args)
                if hidden:
                    raise Refusal("OWNER_SHELL", "`env -S` hides the command it runs in one word, which may drop CLAUDECODE; "
                                  "lane missed: none, run the command as it stands, in your own session")
                drops += ["env %s" % d for d in dropped]
            elif c.name == "exec":
                for a in c.args:
                    if not a.startswith("-") or a == "--":
                        break
                    if "c" in a[1:]:
                        drops.append("exec %s" % a)
            elif c.name == "unset" or (c.name in ("export", "declare", "typeset", "readonly", "local") and any(
                    a.startswith("-") and "n" in a or a.startswith("+") and "x" in a for a in c.args)):
                if c.expanded or any(a.startswith("CLAUDE") or any(g in a for g in "*?[") for a in c.args):
                    drops.append("%s of a name built at run time" % c.name)
            elif c.name in ENV_SWITCHERS:
                drops.append(c.name)
        if drops and any(c.name == "factory" or c.name.startswith(("factory-", "fleet-")) for c in scan.commands):
            raise Refusal("OWNER_SHELL", "the command runs `factory` beside %s, which drops the environment's CLAUDECODE, by "
                          "which a `factory` command tells an agent from the owner; lane missed: none, run the `factory` "
                          "command as it stands, in your own session" % ", ".join(sorted(set(drops))))

    def judge_outside_session(self, scan):
        """OUTSIDE_SESSION, for agents: nothing started outside the session (tmux but its reads, at, batch, ...)."""
        for c in scan.commands:
            if c.name in OUTSIDE_SESSION or (c.name == "crontab" and c.args != ["-l"]):
                raise Refusal("OUTSIDE_SESSION", "`%s` starts a process outside this session, whose parents are not this "
                              "agent's; lane missed: none, an agent runs its commands in its own session" % c.name)
            if c.name == "tmux":
                why = self.tmux_refusal(c)
                if why:
                    raise Refusal("OUTSIDE_SESSION", "`tmux %s`: %s; lane missed: tmux's reads (ls, list-windows, "
                                  "has-session, show-options, capture-pane, display), and send-keys with no target, "
                                  "to its own pane" % (" ".join(c.args)[:60], why))

    def judge_installs(self, scan, told=False):
        """INSTALLS (v2.0.0, part 2, K2), for agents: nothing goes into, or out of, an environment but by an order for a change of
        version. A pip called by its own path outside the factory's environments is a throwaway one's, and passes.
        told: the command's text sets pip something by a variable (PIP_PREFIX), which may be where it installs."""
        envs = os.path.realpath(os.path.expanduser(os.path.expandvars(self.config.ops["conda_envs_dir"])))

        def place(path, cwd):                        # None: the text does not fix it
            return None if not path or "$" in path or "`" in path else os.path.realpath(os.path.join(cwd or "/", os.path.expanduser(path)))

        def refuse(name, args):
            ask = ("ask for the change, `factory board add version <library>==<version> --why \"<why>\"`, and wait for it, `factory board wait "
                   "<wo> --on <that order>`") if self.kind in ("planner", "room") else "ask the planner for the change, by letter"
            raise Refusal("INSTALLS", "`%s %s`: no agent installs into an environment; lane missed: %s. To "
                          "try a library first, make a throwaway environment in your scratchpad and call its own pip by its path, with plain "
                          "options" % (name, " ".join(args)[:60], ask))

        def plain(args):                             # (where it says it installs, its options), or None: one of them may say more
            into, flags, i = [], set(), 0
            if any("$" in a or "`" in a for a in args):
                return None                                  # what a word becomes may be an option, or hold one
            while i < len(args):
                name, eq, value = args[i].partition("=")
                if name in PIP_VALUES:
                    if not eq:
                        i += 1
                        value = args[i] if i < len(args) else ""
                    if name in ("-t", "--target", "--python"):       # an environment's python is a link out of it: its folder says where
                        into.append(os.path.dirname(value) if name == "--python" and "/" in value else value)
                elif name.startswith("-") and name not in PIP_PLAIN:
                    return None                              # --prefix, -Ut, an option cut short, a value that looks like one
                else:
                    flags.add(name)
                i += 1
            return into, flags

        def throwaway(word, args, cwd):              # one that is shown to install in the agent's own scratch, by a pip there
            into = plain(args)[0]
            real = place(word, cwd) if "/" in word else None         # a link to another's pip is that one
            into = [place(p, cwd) for p in into] or [os.path.dirname(real)] if into or real else []
            return bool(into) and all(at and not self.under(at, envs) and any(
                self.under(at, own) for own in [self.tmp, self.scratch] + self.repos if own) for at in into)

        def judge(words, word, cwd):
            name, args = os.path.basename(words[0]), words[1:]
            if name == "parallel":                       # what it runs: each word on that may begin it
                for i in range(len(args)):
                    judge(args[i:], "", cwd)
                return
            if re.fullmatch(r"i?python[0-9.]*", name):
                if any(os.path.basename(a) == "setup.py" and {"install", "develop"} & set(args[i:]) for i, a in enumerate(args)):
                    refuse(name, args)
                file = next((i for i, a in enumerate(args) if not a.startswith("-")), None)
                args = module_run(args) or (args[file:] if file is not None else [])       # pip's own file, or a module
                if args:                                     # `-m pip` is the pip beside the python it is said to
                    judge(args, os.path.join(os.path.dirname(word), "pip") if "/" in word and args[0] == "pip" else "", cwd)
                return
            if re.fullmatch(r"pip[0-9.]*", name):
                name = "pip"
            if name not in INSTALLERS:
                return
            if name == "pixi" and "run" not in args and "r" in args:       # its short names: this one, and those below
                args = ["run" if i == args.index("r") else a for i, a in enumerate(args)]
            if name != "pip" and ("run" in args or name == "uvx"):       # what it runs: each word on that may begin it
                at = 0 if name == "uvx" else next((i for i, a in enumerate(args) if a == "run" and (
                    not i or args[i - 1] not in INSTALLER_VALUES)), len(args) - 1) + 1
                for i in range(at, len(args)):
                    if args[i] in ("bash", "sh", "dash", "zsh"):
                        bs = sys.modules["bash_scan"]
                        try:
                            self.judge_installs(bs.scan_command(shlex.join(args[i:]), cwd or self.cwd, self.home, self.tmp), told)
                        except bs.Unparsable:
                            raise Refusal("UNRESOLVED", "what `%s run` runs could not be read" % name)
                    judge(args[i:], "", cwd)
                args = args[:at]
            if {"--help", "-h"} & set(args) or next((a for a in args if not a.startswith("-")), "") == "help":
                return
            if name == "uv" and args[:1] == ["pip"] and plain(args) and plain(args)[0]:       # `uv pip` that says where
                name, args = "pip", args[1:]
            if name == "pip" and {"install", "uninstall"} & set(args) and plain(args) and (
                    "--dry-run" in plain(args)[1] or not told and throwaway(word, args, cwd)):
                return
            if "config" in args:
                after = args[args.index("config") + 1:]
                options = {a.partition("=")[0] for a in after if a.startswith("-")}
                verb = next((a for a in after if not a.startswith("-")), "list")
                if options - set(CONFIG_READS) - {"--json", "--global", "--user", "--site", "--help", "-h"} or not (
                        verb in ("list", "get", "debug") or options & set(CONFIG_READS)):
                    refuse(name, args)
            reads = next((i for i, a in enumerate(args) if a in INSTALLER_READS), len(args))
            unsaid = [a for i, a in enumerate(args[:reads]) if ("$" in a or re.search(r"\{.*(,|\.\.).*\}", a)) and not a.startswith("--") and (not i or args[i - 1] not in INSTALLER_VALUES)]
            short = name == "pixi" and [a for i, a in enumerate(args[:reads]) if a in PIXI_WRITES and (
                not i or args[i - 1] not in INSTALLER_VALUES + ("-e", "--environment", "-m", "--manifest-path"))]
            if name in ("easy_install", "ensurepip", "pip-sync") or INSTALLER_WRITES & set(args) or unsaid or short or (
                    name == "pipenv" and {"--rm", "--two", "--three", "--python"} & {a.partition("=")[0] for a in args}):
                refuse(name, args)
        for c in scan.commands:
            if c.name and not c.text:                        # `$`: a word the text does not say
                judge([c.name] + [a + "$" if i < len(c.worked_out) and c.worked_out[i] else a for i, a in enumerate(c.args)],
                      c.word or "", c.cwd)

    def tmux_refusal(self, c):
        """-> why a tmux command may start a process, or None for a read (or keys sent to the agent's own pane)."""
        args, i = list(c.args), 0
        while i < len(args) and args[i].startswith("-") and len(args[i]) > 1:
            if any(f in args[i] for f in "cfC"):
                return "%s runs commands of its own" % args[i]
            i += 2 if args[i][-1] in "LST" and len(args[i]) == 2 else 1
        rest = args[i:]
        if not rest:
            return "tmux with no command starts a new session"
        subs, cur = [], []
        for a in rest:
            if a == ";":
                subs.append(cur)
                cur = []
            elif a.endswith(";"):
                return "a command chained in one word"
            else:
                cur.append(a)
        subs.append(cur)
        own = self.config.session(self.agent)
        for sub in subs:
            if not sub:
                continue
            name, words = sub[0], sub[1:]
            if name in ("send-keys", "send"):
                # the third review of #43, item 5: a target, its own session's included, reaches any window of it (a
                # shell the owner opened there among them); only keys to the agent's own pane, with no target, pass
                if c.expanded or self.send_keys_targets(words):
                    return "send-keys with a target types into another window or session"
                continue
            if name not in TMUX_READS:
                return "`%s` may start a process" % name
            if name in ("display-message", "display") and any("#(" in w for w in words):
                return "#() runs a command"
        return None

    @staticmethod
    def send_keys_targets(words):
        """True when send-keys' options name a target (-t, alone, glued or in a cluster), read as tmux's getopt does:
        up to the first word that is not an option, or `--`; -N takes a count, glued or the next word."""
        i = 0
        while i < len(words):
            w = words[i]
            if w == "--" or not w.startswith("-") or len(w) < 2:
                return False
            flags = w[1:]
            if "t" in flags.split("N", 1)[0]:
                return True
            i += 2 if flags.endswith("N") and "N" not in flags[:-1] else 1
        return False

    def judge_bash(self, command):
        if "hookspath" in command.lower():
            raise Refusal("HOOKS_PATH", "the command names core.hooksPath, which carries the factory's merge trigger; lane "
                          "missed: none, no route to it is an agent's (git config, git -c, GIT_CONFIG_* or anything else)")
        bs = sys.modules["bash_scan"]
        self.judge_versions(command)
        try:
            scan = bs.scan_command(command, self.cwd, self.home, self.tmp)
        except bs.Unparsable as problem:
            self.judge_owner_text(command)
            self.judge_halt_text(command)
            raise Refusal("UNRESOLVED", "the command text could not be read (%s); Bash sees text, not what a script opens" % problem)
        self.judge_owner_text(command, scan)
        self.judge_halt_text(command, scan)
        self.judge_owner_commands(scan)
        self.judge_halt_commands(scan)
        if getattr(self, "kind", None) is not None:
            self.judge_outside_session(scan)
            self.judge_installs(scan, bool(re.search(r"\bPIP_\w", command)))
        self.judge_git_config(scan)
        for u in scan.unresolved:
            if u.operation in WRITE_OPS or u.operation == "exec":
                raise Refusal("UNRESOLVED", "unresolved %s: %s. The fence reads command text only; it cannot see what a script or program opens, and does not pretend to." % (u.operation, u.note))
        names = {seen.name for seen in scan.commands}
        if getattr(self, "kind", None) not in (None, "millwright") and any(       # v20.5: the millwright's repair
                c.name == "factory" and c.args[:1] == ["repair"] and (len(c.args) < 2 or c.args[1] not in REPAIR_READS
                                                                       + REPAIR_OWNER)     # those: OWNER_ONLY, above
                for c in scan.commands):
            raise Refusal("REPAIR", "`factory repair` files and reports a repair of the kit, or asks for a restart: the "
                          "millwright's; lane missed: report a kit fault to `issues`; `factory repair show` and `status` only read")
        if getattr(self, "kind", None) == "millwright" and self.sub != REPAIR_READER and any(      # v2.0.0 (part 6, K1)
                ["repair", "read"] == c.args[n:n + 2] for c in scan.commands for n in range(len(c.args))):
            raise Refusal("REPAIR", "`factory repair read` is a second reader's answer: the subagent repair-reader's alone, never "
                          "the session's that filed it; lane missed: send repair-reader with the repair's number")
        if getattr(self, "kind", None) not in (None, "millwright") and any(       # v2.0.0 (part 6, K2)
                c.name == "factory" and c.args[:1] == ["step"] for c in scan.commands):
            raise Refusal("STEP", "`factory step` goes on with putting the factory together: the millwright's; lane missed: none")
        if getattr(self, "kind", None) not in (None, "millwright") and any(       # v18.1 (K4): the millwright's read-back
                c.name == "factory" and c.args and c.args[0] == "window" for c in scan.commands):
            raise Refusal("WINDOW_CHECK", "`factory window check` is the millwright's read-back of an update window; "
                          "lane missed: none, the owner's `factory verify` reads an install back")
        for c in scan.commands:        # v19.1 (K3): `factory board`, by the agent type [board.may] names; reading is anyone's
            if getattr(self, "kind", None) is not None and c.name == "factory" and c.args and c.args[0] == "board":
                words = list(c.args[1:])
                if "-h" in words or "--help" in words:       # v21.11 (K4): the command's usage, and nothing done
                    continue
                name = ("add " + words[1]) if words[:1] == ["add"] and len(words) > 1 else (words[0] if words else "")
                allowed = list((getattr(self.config, "board", None) or {}).get("may", {}).get(self.kind, []))
                if name not in ("", "jobs", "show", "unplanned", "brief", "before") and name not in allowed and not (
                        name == "lists" and len(words) <= 2) and list(c.args) not in READ_ONLY_WHOLE:       # v19.3 (K3), v22.2 (K1); v22.3: `lists <phase>` only reads
                    raise Refusal("BOARD", "`factory board %s` is not the %s's (board.may); lane missed: %s" % (
                        name, self.kind, ", ".join("factory board " + a for a in allowed) or "factory board jobs and show"))
        if getattr(self, "kind", None) is not None:
            self.judge_owner_only(scan)
            self.judge_tags(scan)
            self.judge_git_past(scan)
        if getattr(self, "kind", None) not in (None, "planner") and any(     # v18.2 (K1): the kit's numbers; v19.3
                c.name == "factory" and c.args and c.args[0] == "order" for c in scan.commands):
            raise Refusal("ORDERS", "`factory order` is the planner's: it takes a work order's number from the kit; "
                          "lane missed: none")
        filed, filed_paths = self.filings(scan) if getattr(self, "kind", None) == "vault" else (set(), set())
        committed = self.upkeep_commit(scan) if getattr(self, "kind", None) == "millwright" else None
        withdrawn = self.withdrawals(scan)
        # the re-review of #35 (A): a move keeps a letter's name only when its source is a letter already in the mail
        # folder; a file from anywhere else moved in under a name is a new letter, and its name is judged
        moved_names = {os.path.basename(a.path.rstrip("/")) for a in scan.accesses
                       if ((a.operation == "read" and a.note == "mv source") or
                           (a.operation == "delete" and "removes its source" in a.note)) and self.a_letter(a.path)}
        for a in scan.accesses:
            if a.operation not in WRITE_OPS or id(a) in withdrawn:
                continue
            if getattr(self, "kind", None) == "millwright":
                literal, real = self.resolve(a.path)
                if real in self.crew_claude_mds() or literal in self.crew_claude_mds():
                    raise Refusal("RULES_UPKEEP", "%s is a crew repository's CLAUDE.md; lane missed: the Write or Edit tool, "
                                  "whose new text the fence can read" % real)
                # git's own writes in a crew repository: only for the commit of its rules edit, in its one form (v15.2)
                if a.operation == "modify" and "git" in names and real in self.crew_repos():
                    if committed == real:
                        continue
                    raise Refusal("RULES_UPKEEP", "%s is a crew repository; lane missed: commit the rules edit alone, as "
                                  "`git -C <repo> commit -m \"<message>\" -- CLAUDE.md`, the message plain text, nothing "
                                  "else in the command" % real)
            self.judge_page_bash(a.path, a.operation)
            for dest in (a.move_to or []):
                self.judge_page_bash(dest, "create")
            if a.move_to and getattr(self, "kind", None) != "vault":
                self.judge_letter_move(a)
            if getattr(self, "kind", None) == "millwright" and a.move_to:
                self.judge_waiting_moves(a)
            self._installing = self.resolve(a.path)[1] if a.note == bs.TABLE_INSTALL else None
            self._by_git = a.note.startswith("git ") or a.by_git or a.note == bs.TABLE_INSTALL
            # the review of #35 (item 1): a letter moved keeps the name it was written under; only a move that keeps
            # the file's own name is no new letter
            self._kept_name = a.note.startswith("mv destination") and os.path.basename(a.path) in moved_names
            try:
                self.judge(a.path, a.operation, bool(a.makes_directory))
            finally:
                self._by_git = False
                self._installing = None
                self._kept_name = False
            for dest in (a.move_to or []):
                self._kept_name = (os.path.basename(dest.rstrip("/")) == os.path.basename(a.path.rstrip("/"))
                                   and self.a_letter(a.path))
                try:
                    self.judge(dest, "create")
                finally:
                    self._kept_name = False
            if getattr(self, "kind", None) == "vault":
                if id(a) not in filed:
                    self.judge_vault_bash(a.path, a.operation)
                for d in (a.move_to or []):
                    if self.resolve(d)[1] not in filed_paths:
                        self.judge_vault_bash(d, "create")

    def judge_letter_move(self, a):
        """The review of #36: only the vault moves a letter into another mailbox (its re-delivery of a misfiled one).
        Any other agent's move of a letter leaves the mailbox it is in only for that mailbox's handled/; the
        millwright's moves into and out of issues/waiting/ stay inside issues."""
        if not self.a_letter(a.path):
            return
        corr = os.path.realpath(self.corr)
        src = self.resolve(a.path)[1]
        box = os.path.relpath(src, corr).split(os.sep)
        if box[0] == self.runs:
            return                                  # the run-request queue keeps its own rules (RUNS, withdrawals)
        for dest in a.move_to:
            real = self.resolve(dest)[1]
            landing = os.path.join(real, os.path.basename(src)) if os.path.isdir(real) or dest.endswith("/") else real
            parts = os.path.relpath(landing, corr).split(os.sep) if self.under(landing, corr) else None
            if parts is None:
                continue                            # out of the mail folder: the lanes judge it as before
            to_handled = len(parts) == 3 and parts[1] == self.handled
            in_issues = parts[0] == ISSUES == box[0] and len(parts) == 3 and parts[1] == "waiting"
            if parts[0] != box[0] or not (to_handled or in_issues):
                raise Refusal("LETTER_MOVES", "%s would move %s's letter to %s; lane missed: a letter leaves its mailbox "
                              "only for %s/%s/%s/ (`mv %s %s/%s/%s/`); only the vault re-delivers a letter to another "
                              "mailbox" % (src, box[0], landing, self.corr, box[0], self.handled, src, self.corr, box[0],
                                           self.handled))

    # ---------------------------------------------------------------- v17.4 (K3): issues/waiting/
    def judge_waiting(self, real, literal, op, makes_directory, parts):
        lane = ("the millwright moves a letter from the top of %s/%s/ into waiting/ under the same name, or files its own "
                "new report there" % (self.corr, ISSUES))
        if self.kind != "millwright":
            raise Refusal("ISSUES_WAITING", "%s is in issues/waiting/, the millwright's; lane missed: a letter to %s/%s/<name>.md"
                          % (real, self.corr, ISSUES))
        if op == "delete" or (makes_directory and len(parts) == 2):
            return                                  # a letter leaving waiting/ (to handled/, when a release closes it)
        if len(parts) == 2 and op in ("write", "create") and os.path.isdir(real):
            return                                  # `mv <letter> waiting/`: judge_waiting_moves checks the name it lands on
        if (op in ("write", "create") and not makes_directory and len(parts) == 3 and parts[2].endswith(".md")
                and not os.path.lexists(real) and not os.path.lexists(literal)):
            return
        raise Refusal("ISSUES_WAITING", "%s (%s): a letter in waiting/ is never overwritten or edited; lane missed: %s"
                      % (real, op, lane))

    def judge_waiting_moves(self, a):
        """A mv into issues/waiting/ keeps the letter's name (v17.4, K3)."""
        base = os.path.join(self.corr, ISSUES, "waiting")
        for dest in (a.move_to or []):
            real = self.resolve(dest)[1]
            if real == base:                        # into the folder: it lands under its own name, onto nothing
                landing = os.path.join(base, os.path.basename(self.resolve(a.path)[1]))
                if os.path.lexists(landing):
                    raise Refusal("ISSUES_WAITING", "%s is already in issues/waiting/; lane missed: a letter there is never "
                                  "overwritten" % landing)
                continue
            if self.under(real, base) and os.path.basename(real) != os.path.basename(self.resolve(a.path)[1]):
                raise Refusal("ISSUES_WAITING", "%s: a letter moved into issues/waiting/ keeps its name; lane missed: mv it "
                              "under the same name" % real)

    # ---------------------------------------------------------------- v17.4 (K1): the kit's block on every page
    def page_of(self, real):
        """-> "millwright" for a millwright's page, "page" for any other agent's page in the roots folder, else None."""
        if os.path.dirname(real) != os.path.realpath(self.roots_dir) or not real.endswith(".md"):
            return None
        stem = os.path.basename(real)[:-3]
        return "millwright" if self.config.agents.get(stem, {}).get("type") == "millwright" else "page"

    def judge_page(self, tool, inp, raw):
        """A page's block between its markers stays as the kit wrote it: no line changed, no marker removed, moved or
        added; a write the fence cannot apply to the page is refused. The millwright's page is the kit's whole: only the
        millwright, inside an update window that lists it (judge, 0b)."""
        literal, real = self.resolve(raw)
        kind = self.page_of(real)
        if kind is None:
            return
        if kind == "millwright":
            if real in self.window_paths():
                return
            raise Refusal("ROOT_BLOCK", "%s is the millwright's page, which the kit writes whole; lane missed: none, "
                          "`factory apply kit` and `factory apply settings` render it" % real)
        import overlay_block as ob
        try:
            with open(real, encoding="utf-8") as handle:
                before = handle.read()
        except FileNotFoundError:
            before = None
        except (OSError, UnicodeDecodeError):
            raise Refusal("ROOT_BLOCK", "%s cannot be read, so the fence cannot tell whether the write keeps the kit's "
                          "block; lane missed: none" % real)
        after = self.written_text(tool, inp, before)
        if after is None:
            raise Refusal("ROOT_BLOCK", "%s: the fence cannot apply this %s to the page, so it cannot tell whether it keeps "
                          "the kit's block; lane missed: write the page whole with the Write tool, the block as it is" % (real, tool))
        try:
            same = ob.block_of(before or "") == ob.block_of(after)
        except ob.Malformed:
            same = False
        if not same:
            raise Refusal("ROOT_BLOCK", "%s: the write changes the kit's \"This factory\" block, or a marker around it; "
                          "lane missed: the page's text outside the markers; a fact in the block is factory.toml's (factory "
                          "apply settings renders it)" % real)

    def judge_page_bash(self, raw, op):
        """A Bash write to a page holding the kit's block, or to the millwright's page: the fence cannot read what it
        puts there."""
        if op not in ("write", "create", "modify", "delete") or not getattr(self, "roots_dir", None):
            return
        literal, real = self.resolve(raw)
        roots = os.path.realpath(self.roots_dir)
        if op == "delete" and self.under(roots, real):     # the review of #25 (item 2): the pages' folder, or one holding it,
            try:                                           # deleted or moved whole
                names = sorted(n for n in os.listdir(roots) if n.endswith(".md"))
            except OSError:
                names = []
            for name in names:
                self.judge_page_bash(os.path.join(roots, name), op)
            return
        kind = self.page_of(real)
        if kind is None:
            return
        if kind == "page":
            import overlay_block as ob
            try:
                with open(real, encoding="utf-8") as handle:
                    if ob.find(handle.read()) is None:
                        return
            except FileNotFoundError:
                return
            except (OSError, UnicodeDecodeError, ob.Malformed):
                pass
        if op == "delete":          # the review of #25 (item 2): rm, a move away, git rm
            raise Refusal("ROOT_BLOCK", "%s is %s; no agent deletes or moves it (retiring an agent is the owner's "
                          "command); lane missed: none" % (real, "the millwright's page, which its CLAUDE.md imports"
                                                           if kind == "millwright" else "an agent's page holding the kit's block"))
        raise Refusal("ROOT_BLOCK", "%s is an agent's page holding the kit's block; lane missed: the Write or Edit tool, "
                      "whose new text the fence can read" % real)

    # ---------------------------------------------------------------- v14, K2: the millwright's rules upkeep
    def upkeep_commit(self, scan):
        """v15.2 (K3): the one command that commits the rules edit -> the crew repository it commits in, else None:
        `git -C <repo> commit -m "<message>" -- CLAUDE.md`, alone, the message fixed text, so the commit takes that
        file and nothing else staged (no -a, no other path, no cd, no substitution)."""
        seen = [c for c in scan.commands if c.name]
        if len(seen) != 1:
            return None
        c = seen[0]
        a = list(c.args)
        if c.name != "git" or c.assigned or c.expanded or len(a) != 7:
            return None
        if a[0] != "-C" or a[2] != "commit" or a[3] != "-m" or a[5] != "--" or a[6] != "CLAUDE.md" or not a[4].strip():
            return None
        repo = os.path.realpath(os.path.join(c.cwd or "/", a[1]))
        if repo not in self.crew_repos() or not os.path.isfile(os.path.join(repo, "CLAUDE.md")):
            return None
        return repo

    def crew_repos(self):
        return {os.path.dirname(g) for g in self.crew_gits()}

    def judge_request(self, inp, raw):
        """v16.3 (K1): a run request filed by the Write tool is judged by fleetruns' own validation, on the content and
        the name it is written under, so the room corrects it in the same turn. Fails closed: content that is not text,
        or a validation that cannot run, is refused."""
        if getattr(self, "corr", None) is None:          # a session in no agent's lane: the lanes already judged it
            return
        literal, real = self.resolve(raw)
        if os.path.dirname(real) != os.path.join(self.corr, self.runs):
            return
        text = inp.get("content")
        if not isinstance(text, str):
            raise Refusal("RUNS", "%s: the request's content is not text; lane missed: file it with the Write tool's "
                          "content" % real)
        sys.path[:0] = [p for p in (os.path.join(self.kit, "bin"),) if p not in sys.path]
        try:
            import fleetruns
            req = fleetruns.parse_bytes(self.config, os.path.basename(real), text.encode("utf-8"), writing=True)
        except Refusal:
            raise
        except Exception as problem:
            if type(problem).__name__ == "Invalid" and hasattr(problem, "reason"):
                said = re.search(r"^template:[ \t]*(\S+)", text, re.M)          # v18.4 (A4, K11): counted, never quoted
                fleetruns.note_refused(self.config, self.agent, said.group(1) if said else None, str(problem), time.time())
                raise Refusal("RUNS", "%s is %s; lane missed: %s" % (os.path.basename(real), problem.reason(), problem.fix))
            raise Refusal("RUNS", "the fence could not validate %s (%s: %s), so it is not filed; lane missed: none"
                          % (real, type(problem).__name__, problem))
        self.note_waiting(fleetruns, req, real)

    def note_waiting(self, fleetruns, req, real):
        """v17.9 (K8): a request for a task its sender already has waiting requests for is allowed (two requests for
        one task are normal), with a note naming them, so a replacement can say `refiles:`. The sender's own only; never
        the one its refiles: already names. A note that cannot be made is no refusal."""
        try:
            import mailnames
            import runnumbers
            task, mine, known = req["fields"].get("task"), req["fields"]["from"], runnumbers.known(self.config)
            if not task:
                return
            order = (mailnames.about(os.path.basename(real), known) or {}).get("order") or task
            folder = os.path.dirname(real)
            named_target = req["fields"].get("refiles")
            numbers = {i: n for n, i in (fleetruns.record_ids(self.config) or {}).items()}
            waiting = []
            for name in sorted(os.listdir(folder)):
                other = mailnames.about(name, known) if name.endswith(".md") else None
                if (other is None or os.path.join(folder, name) == real or other["sender"] != mine
                        or (other["task"] or other["goal"] or other["order"]) not in (task, order)):
                    continue
                rid = name[:-3]
                called = runnumbers.name(numbers.get(rid), rid, known)
                if named_target and (named_target.strip() in (rid, name) or runnumbers.parse_number(named_target) == numbers.get(rid, 0)):
                    continue
                waiting.append((called + " " + rid).strip())
        except Exception:
            return
        if waiting:
            self.notes.append("You already have %s waiting for %s: %s. Two requests for one task are allowed; if this "
                              "replaces one, add `refiles:` naming it (its number or its name), and the kit withdraws "
                              "the old one; if it must run after one, add `after:` naming it (v17.10)." % ("a request" if len(waiting) == 1 else "%d requests" % len(waiting),
                                                task, "; ".join(waiting)))

    # ---------------------------------------------------------------- v16.8, K6: a run request withdrawn
    def withdrawn_dir(self):
        return os.path.join(self.corr, self.runs, WITHDRAWN) if getattr(self, "corr", None) else None

    def requester(self, real):
        """The agent a request in the queue is filed by: the sender in its name, which must be its `from:` too; None when
        the two disagree, the file cannot be read, or it is no request."""
        import mailnames
        named = mailnames.parse(os.path.basename(real))
        try:
            with open(real, encoding="utf-8") as handle:
                text = handle.read(65536)
        except (OSError, UnicodeDecodeError):
            return None
        fields = request_fields(text)
        if named is None or fields is None or fields.get("from") != named["sender"]:
            return None
        return named["sender"]

    def withdrawals(self, scan):
        """v16.8 (K6): the accesses of a plain `mv` that withdraws the agent's own waiting request: its source directly in
        the queue, its one destination <runs>/withdrawn/<the same name>, onto nothing, the request's name and `from:`
        both the agent's, and no other write in the command reaching either path. -> the exempt accesses' ids (the
        source's delete and the destination's write); everything else stays judged."""
        out = set()
        box = self.withdrawn_dir()
        if box is None or getattr(self, "kind", None) not in ("room", "inspector", "millwright"):
            return out
        writes = {}
        for a in scan.accesses:
            if a.operation in WRITE_OPS:
                real = self.resolve(a.path)[1]
                writes[real] = writes.get(real, 0) + 1
        for a in scan.accesses:
            if a.operation != "delete" or "removes its source" not in a.note or not a.move_to or len(a.move_to) != 1:
                continue
            src = self.resolve(a.path)[1]
            dest = into = self.resolve(a.move_to[0])[1]
            if dest == box and os.path.isdir(box) and not os.path.islink(box):
                dest = os.path.join(box, os.path.basename(src))          # `mv <request> <runs>/withdrawn/`
            if (os.path.dirname(src) != os.path.join(self.corr, self.runs) or not src.endswith(".md")
                    or dest != os.path.join(box, os.path.basename(src)) or os.path.lexists(dest)
                    or not os.path.isfile(src) or os.path.islink(src) or self.requester(src) != self.agent
                    or writes.get(src) != 1 or writes.get(dest) != 1):
                continue
            pair = [b for b in scan.accesses if b.operation in WRITE_OPS and b.note.startswith("mv destination")
                    and self.resolve(b.path)[1] == dest]
            folder = [b for b in scan.accesses if into == box and b.operation in WRITE_OPS
                      and b.note == "mv destination" and self.resolve(b.path)[1] == box]
            if len(pair) == 1 and writes.get(box, 0) == len(folder) <= 1:
                out.update([id(a), id(pair[0])] + [id(b) for b in folder])
        return out

    def judge_withdrawal(self, tool, inp, raw):
        """v16.8 (K6): the one write in <runs>/withdrawn/: the requester appends `withdrawn: <reason>`, once, to its own
        request, by the Write or Edit tool, everything above the line unchanged. Passed, the write is in the RUNS lane
        (judge reads _withdrawal); anything else there is refused, with this lane named."""
        self._withdrawal = None
        box = self.withdrawn_dir()
        if box is None:
            return
        literal, real = self.resolve(raw)
        if os.path.dirname(real) != box:
            return
        lane = ("the requester appends one line, `withdrawn: <reason>`, to its own request moved here, by the Write or "
                "Edit tool, everything above it unchanged")
        if not os.path.isfile(real) or os.path.islink(real) or self.requester(real) != self.agent:
            raise Refusal("RUNS", "%s is not a request of yours withdrawn here; lane missed: %s" % (real, lane))
        try:
            with open(real, encoding="utf-8") as handle:
                before = handle.read()
        except (OSError, UnicodeDecodeError):
            raise Refusal("RUNS", "%s cannot be read, so the fence cannot tell what the write changes; lane missed: none"
                          % real)
        after = self.written_text(tool, inp, before)
        base = before if before.endswith("\n") else before + "\n"
        added = after[len(base):] if isinstance(after, str) and after.startswith(base) else None
        if (any(l.startswith("withdrawn:") for l in before.splitlines()) or added is None
                or re.fullmatch(r"withdrawn: *\S[^\n]*\n?", added) is None):
            raise Refusal("RUNS", "%s: the write is not one `withdrawn: <reason>` line appended to the request; lane "
                          "missed: %s" % (real, lane))
        self._withdrawal = real

    def crew_claude_mds(self):
        return {os.path.join(r, "CLAUDE.md") for r in self.crew_repos()}

    def read_fix_request(self, tool, inp, raw):
        """v15.2 (K6): a run request the millwright files, read from the Write tool's content: `from:` its own name,
        `batch: fix`, and `letter:` naming a letter. Only then may the RUNS lane take it (judge reads _fix_request)."""
        self._fix_request = None
        literal, real = self.resolve(raw)
        if os.path.dirname(real) != os.path.join(self.corr, self.runs) or tool != "Write":
            return
        text = inp.get("content")
        if not isinstance(text, str) or not text.startswith("---\n"):
            return
        front = text[4:].split("\n---", 1)[0]
        fields = {}
        for line in front.splitlines():
            key, sep, value = line.partition(":")
            if sep:
                fields.setdefault(key.strip(), value.strip())
        import mailnames
        letter = mailnames.parse(fields.get("letter", ""))
        if fields.get("from") == self.agent and fields.get("batch") == "fix" and letter is not None:
            self._fix_request = real

    def judge_upkeep(self, tool, inp, raw):
        """A crew repository's CLAUDE.md, written below its first import line and nothing else: every line up to and
        including the first import (a line starting with @) unchanged, no import added or removed below it, and no
        import in a file that had none. Passed, the write is in the millwright's lane (judge, 0b')."""
        literal, real = self.resolve(raw)
        if real not in self.crew_claude_mds():
            return
        if real in self.window_paths():         # v18.1 (K1): an open window lists it: the whole file is the window's
            return                              # change (judge, 0b), the import line included
        self.judge_import_line(tool, inp, raw, below_only=True)
        self._upkeep = real

    def judge_import_line(self, tool, inp, raw, below_only=False):
        """v14 (K2), v18.1 (K1): a crew repository's CLAUDE.md keeps every line up to and including its first import
        (a line starting with @) unchanged, adds or removes no import below it, and gains none if it had none: the
        import line is the update window's. For the millwright (below_only) the rest is its upkeep lane; for any other
        agent the lanes still judge where it may write at all."""
        literal, real = self.resolve(raw)
        import order_copies                         # v2.0.0 (part 3): an order's copy of it, which the kit merges
        if real not in self.crew_claude_mds() and order_copies.in_space(self.config, real) not in self.crew_claude_mds():
            return
        try:
            with open(real, encoding="utf-8") as handle:
                before = handle.read()
        except FileNotFoundError:
            if not below_only:
                return                          # no import line to keep: the lanes judge a new file, as before
            raise Refusal("RULES_UPKEEP", "%s does not exist; lane missed: an edit of a CLAUDE.md that is there, nothing new"
                          % real)
        except (OSError, UnicodeDecodeError):
            raise Refusal("RULES_UPKEEP", "%s cannot be read, so the fence cannot tell what the write changes; lane missed: "
                          "none" % real)
        after = self.written_text(tool, inp, before)
        if after is None:
            raise Refusal("RULES_UPKEEP", "%s: the fence cannot apply this %s to the file; lane missed: write it whole with "
                          "the Write tool, its import line kept" % (real, tool))
        old, new = before.split("\n"), after.split("\n")
        import importline                           # v18.1 (K2): one reading of an import line, the kit's
        first = next((i for i, l in enumerate(old) if importline.is_import(l)), None)
        if first is not None and new[:first + 1] != old[:first + 1]:
            raise Refusal("RULES_UPKEEP", "%s: the write changes the file at or above its import line; lane missed: below "
                          "line %d, the import line is the update window's" % (real, first + 1))
        if importline.imports(new) != importline.imports(old):     # the review of #34 (item 3): mid-line ones too
            raise Refusal("RULES_UPKEEP", "%s: the write adds or removes an import line; lane missed: references below the "
                          "import, never a rule imported" % real)

    # ---------------------------------------------------------------- v14, K3: the vault's gate and its letters
    def board_record(self):
        return os.path.join(os.path.realpath(self.config.vault_dir), "Board", "record")

    def board_converted(self):
        """v19.1: the vault has a board record (fails closed: the folder alone counts)."""
        return os.path.isdir(self.board_record())

    def board_path(self, path):
        """The record itself, anything in it, or a goal or task note the kit renders."""
        record = self.board_record()
        return path == record or self.under(path, record) or bool(self.board_note(path))

    def board_note(self, real):
        """-> "goal" or "task" for a note in the vault's Board/Goals or Board/Tasks, at any depth (v15.2: a task in its
        goal's folder, and anything deeper, so a note filed where the layout has no place is still gated), else None."""
        for kind, folder in zip(("goal", "task"), BOARD):
            base = os.path.join(self.config.vault_dir, folder)
            if real.startswith(base + os.sep) and real.endswith(".md"):
                return kind
        return None

    def filings(self, scan):
        """v15.2 (method/vault-layout.md): the destination accesses of the board notes a vault command files into a new
        folder by `git mv` or `mv`, same name and kind, onto no note: a move changes no state, so the gate has nothing
        to judge. Only the move's own destination is exempt, paired with a source in the same mv; any other write to
        that path in the command stays judged (the review of #9), and a path two writes reach is exempt for neither. A
        rename, a move from outside the board or over another note stays gated. -> (the exempt accesses' ids, their
        paths: a plain mv's source names the same destination in its move_to)."""
        groups, current, seen_dest = [], None, False
        for a in scan.accesses:
            source = (a.operation == "read" and a.note == "mv source") or (
                a.operation == "delete" and "removes its source" in a.note)
            dest = a.operation == "write" and a.note.startswith("mv destination")
            if source and (current is None or seen_dest):
                current, seen_dest = ([], []), False
                groups.append(current)
            if source and current is not None:
                current[0].append(a)
            elif dest and current is not None:
                current[1].append(a)
                seen_dest = True
            else:
                current, seen_dest = None, False
        writes = {}
        for a in scan.accesses:
            if a.operation in WRITE_OPS:
                real = self.resolve(a.path)[1]
                writes[real] = writes.get(real, 0) + 1
        out, paths = set(), set()
        for sources, dests in groups:
            moved = {}
            for a in sources:
                if a.operation == "delete":
                    real = self.resolve(a.path)[1]
                    kind = self.board_note(real)
                    if kind:
                        moved[os.path.basename(real)] = kind
            for a in dests:
                real = self.resolve(a.path)[1]
                kind = self.board_note(real)
                if kind and moved.get(os.path.basename(real)) == kind and not os.path.lexists(real) \
                        and writes.get(real) == 1:
                    out.add(id(a))
                    paths.add(real)
        return out, paths

    def owner_letter(self, real):
        box = os.path.join(self.corr, self.config.owner_mailbox)
        return os.path.dirname(real) == box and real.endswith(".md")

    def judge_vault_bash(self, raw, op):
        literal, real = self.resolve(raw)
        if op in ("write", "create", "modify") and not self.board_converted() and (
                self.board_note(real) or self.board_note(literal)):
            raise Refusal("READY", "%s is a board note; lane missed: the vault writes board notes with the Write and Edit "
                          "tools, which the fence can read" % real)
        if op in ("write", "create", "modify") and (self.owner_letter(real) or self.owner_letter(literal)):
            raise Refusal("OWNER_MAIL", "%s is a letter to the owner; lane missed: the vault files it with the Write tool, "
                          "so the fence can read its Asking for: line" % real)

    def judge_vault_content(self, tool, inp, raw):
        literal, real = self.resolve(raw)
        if self.owner_letter(real):
            self.judge_owner_letter(tool, inp, real)
        kind = self.board_note(real) if not self.board_converted() else None     # v19.1: BOARD judges a converted vault
        if kind == "task":            # v19.3 (K9): the readiness gate (judge_opening) retired: a goal opens when planned
            self.judge_task_note(tool, inp, real)
        if self.decision_note(real):
            self.judge_decision(tool, inp, real)

    # ---------------------------------------------------------------- v16.2, K1: who decided
    def decision_note(self, real):
        base = os.path.join(self.config.vault_dir, self.config.vault.get("decisions") or "Decisions")
        return real.startswith(os.path.realpath(base) + os.sep) and real.endswith(".md")

    @staticmethod
    def decided_by(text):
        """A decision note's `by:` as written, "" when it has none; None when its front matter does not open and close."""
        lines = (text or "").split("\n")
        if not lines or lines[0].strip() != "---":
            return None
        by = ""
        for line in lines[1:]:
            if line.strip() == "---":
                return by
            key, sep, value = line.partition(":")
            if sep and key.strip() == "by" and not line[:1].isspace():
                by = value.split(" #", 1)[0].strip().strip("\"'").strip()
        return None

    def judge_decision(self, tool, inp, real):
        """A new decision note says who decided; a write over one keeps it (method/working-with-the-owner.md)."""
        template = os.path.join(self.kit, "agents", "vault", "templates", "decision.md")
        try:
            with open(real, encoding="utf-8") as handle:
                before = handle.read()
        except FileNotFoundError:
            before = None
        except (OSError, UnicodeDecodeError):
            raise Refusal("DECISION_BY", "%s cannot be read, so the fence cannot tell whether the write keeps `by:`; lane "
                          "missed: none" % real)
        after = self.written_text(tool, inp, before)
        if after is None:
            raise Refusal("DECISION_BY", "%s: the fence cannot apply this %s to the note, so it cannot tell whether it keeps "
                          "`by:`; lane missed: write the note whole with the Write tool" % (real, tool))
        if self.decided_by(after):
            return
        if before is None:
            raise Refusal("DECISION_BY", "%s is a new decision note with no `by:` in its front matter; lane missed: write it "
                          "from %s, `by:` naming who decided (owner, vault, a design session or an agent; `by: vault` with "
                          "`by_default: true` where no one is named)" % (real, template))
        if self.decided_by(before):
            raise Refusal("DECISION_BY", "%s: the write removes the note's `by:`; lane missed: keep who decided, as %s "
                          "shows" % (real, template))

    def today(self):
        import datetime
        try:
            from zoneinfo import ZoneInfo
            zone = ZoneInfo(self.config.timezone)
        except Exception:
            raise Refusal("FAIL_CLOSED", "project.timezone %r is not a time zone" % self.config.timezone)
        now = self.now if self.now is not None else time.time()
        return datetime.datetime.fromtimestamp(now, zone).strftime("%Y-%m-%d")

    def judge_owner_letter(self, tool, inp, real):
        import mailnames
        name, today, stem = os.path.basename(real), self.today(), self.config.vault_stem
        named = mailnames.parse(name)
        if tool != "Write" or not isinstance(inp.get("content"), str):
            raise Refusal("OWNER_MAIL", "%s: lane missed: a new letter to the owner, with the Write tool" % real)
        if named is None or named["sender"] != stem or named["date"] != today:
            raise Refusal("OWNER_MAIL", "%s: lane missed: a letter to the owner named %s-%s-<slug>.md, today's and in the "
                          "vault's own name" % (real, today, stem))
        if mailnames.misshapen(name):                            # v2.0.0 (K3): an order it is about must be read from its name
            raise Refusal("OWNER_MAIL", "%s: lane missed: %s" % (real, mailnames.misshapen(name)))
        asking = next((l.split("**Asking for:**", 1)[1].strip() for l in inp["content"].splitlines()[:12]
                       if l.startswith("**Asking for:**")), "")
        if asking.lower().startswith(EMERGENCY):
            return
        box = os.path.dirname(real)
        sent = []
        for folder in (box, os.path.join(box, self.handled)):
            try:
                sent += sorted(n for n in os.listdir(folder) if n.startswith("%s-%s-" % (today, stem)) and n.endswith(".md"))
            except OSError:
                continue
        sent = [n for n in sent if n != name]
        # v2.0.0 (part 5, K3): a reply to a letter of the owner's still in the vault's mailbox (a change order refused, a
        # ruling that cannot be placed) is no second letter, one for each; and it does not take the digest's place. The first
        # to each of the owner's letters, whatever its day, is that reply; any other is a day's letter
        replied = {}
        for n in self.vault_letters(box, stem):
            his = self.owner_letter_answered(self.letter_text(box, n) or "", waiting=False) if n != name else None
            if his is not None:
                replied.setdefault(his, n)
        days = [n for n in sent if n not in replied.values()]
        theirs = self.owner_letter_answered(inp["content"])
        if theirs and theirs not in replied:
            return
        if theirs is None and self.owner_letter_answered(inp["content"], waiting=False) is None:
            sent = days                      # a reply to a letter filed already is the day's letter, after nothing else
        if sent:
            raise Refusal("OWNER_MAIL", "%s: the vault has written the owner today already (%s); lane missed: one letter a "
                          "day, its digest, and a second only when it asks `%s`, or is the one reply (`**In reply to:** %s/<file>`) "
                          "to a letter of theirs not filed yet" % (real, sent[0], EMERGENCY, self.own_box))

    def vault_letters(self, box, stem):
        """The names of the letters the vault ever sent the owner, the oldest day first."""
        import mailnames
        out = set()
        for folder in (box, os.path.join(box, self.handled)):
            try:
                out.update(n for n in os.listdir(folder) if n.endswith(".md") and (mailnames.parse(n) or {}).get("sender") == stem)
            except OSError:
                continue
        return sorted(out)

    def letter_text(self, box, name):
        for folder in (box, os.path.join(box, self.handled)):
            try:
                with open(os.path.join(folder, name), encoding="utf-8", errors="replace") as handle:
                    return handle.read()
            except OSError:
                continue
        return None

    def owner_letter_answered(self, content, waiting=True):
        """The owner's letter in the vault's mailbox that content's `In reply to:` header names, or None."""
        named = next((l.split("**In reply to:**", 1)[1].strip().strip("`") for l in content.splitlines()[:12]
                      if l.startswith("**In reply to:**")), "")
        parts = named.split("/")
        if len(parts) != 2 or parts[0] != self.own_box or not parts[1].endswith(".md") or parts[1].startswith("."):
            return None
        import mailnames
        his = ("owner", self.config.owner_mailbox.lower())
        if (mailnames.parse(parts[1]) or {}).get("sender") not in his:      # its name says who wrote it; From: alone does not
            return None
        box = os.path.join(self.corr, self.own_box)
        for folder in (box,) if waiting else (box, os.path.join(box, self.handled)):
            try:
                with open(os.path.join(folder, parts[1]), encoding="utf-8", errors="replace") as handle:
                    head = handle.read(4096).splitlines()[:12]
            except OSError:
                continue
            author = next((l.split("**From:**", 1)[1].strip().strip("`").lower() for l in head if l.startswith("**From:**")), "")
            if author in his:
                return parts[1]
        return None

    def judge_task_note(self, tool, inp, real):
        """v18.2 (K3.4): the kit writes an existing task note's `state`, `orders`, `holds` and log; the vault's write
        leaves them as they are. planned to open stays the vault's (OPEN.md: where the kit cannot read the row). A new
        note is the vault's to write; a write the fence cannot read is refused."""
        try:
            with open(real, encoding="utf-8") as handle:
                before = handle.read()
        except FileNotFoundError:
            return
        except (OSError, UnicodeDecodeError):
            raise Refusal("TASK_NOTE", "%s cannot be read, so the fence cannot tell whether the write keeps the parts the "
                          "kit writes; lane missed: none" % real)
        after = self.written_text(tool, inp, before)
        if after is None:
            raise Refusal("TASK_NOTE", "%s: the fence cannot apply this %s to the note; lane missed: write the note whole "
                          "with the Write tool" % (real, tool))
        old, new = self.kit_parts(before), self.kit_parts(after)
        if old is None or new is None:
            raise Refusal("TASK_NOTE", "%s: the fence cannot read the %s's front matter, so it cannot tell whether the write "
                          "keeps the parts the kit writes; lane missed: keep the note's front matter whole"
                          % (real, "note" if old is None else "write"))
        if old["component"] == "vault" and new["component"] == "vault":     # a chore: the vault claims and logs its own
            return
        changed = [k for k in old if k != "component" and old[k] != new[k]]
        if changed == ["state"] and old["state"] == "planned" and new["state"] == "open":
            return
        if changed:
            raise Refusal("TASK_NOTE", "%s: the write changes the task's %s, which the kit writes as the work moves "
                          "(method/spec-system.md); lane missed: none, the kit moves it" % (real, ", ".join(changed)))

    def kit_parts(self, text):
        """{state, orders, holds, log} of a task note as written, the log the text of its `## Log` section; None when
        its front matter cannot be read."""
        sys.path[:0] = [p for p in (os.path.join(self.kit, "bin"),) if p not in sys.path]
        try:
            import vaultnotes
        except Exception as problem:
            raise Refusal("TASK_NOTE", "the note reader could not load from %s (%s), so nothing changes a task note; lane "
                          "missed: none" % (self.kit, type(problem).__name__))
        try:
            props, _ = vaultnotes.front_matter(text or "")
        except Exception:
            return None
        log, inside = [], False
        for line in (text or "").split("\n"):
            if line.startswith("## "):
                inside = line.strip() == "## Log"
                continue
            if inside:
                log.append(line.rstrip())
        while log and not log[-1]:
            log.pop()
        return {"state": props.get("state"), "orders": props.get("orders"), "holds": props.get("holds"),
                "log": "\n".join(log), "component": props.get("component")}

    @staticmethod
    def written_text(tool, inp, before):
        """The note's text after a Write, an Edit or a MultiEdit; None when the fence cannot tell (an edit that would not
        apply, a NotebookEdit)."""
        if tool == "Write":
            return inp.get("content") if isinstance(inp.get("content"), str) else None
        edits = [inp] if tool == "Edit" else inp.get("edits") if tool == "MultiEdit" else None
        if before is None or not isinstance(edits, list):
            return None
        text = before
        for e in edits:
            old, new = (e.get("old_string"), e.get("new_string")) if isinstance(e, dict) else (None, None)
            if not isinstance(old, str) or not isinstance(new, str) or not old or old not in text:
                return None
            if e.get("replace_all"):
                text = text.replace(old, new)
            elif text.count(old) != 1:
                return None
            else:
                text = text.replace(old, new, 1)
        return text

    @staticmethod
    def board_state(text):
        """{state, goal} from a board note's front matter, as written; {} for none."""
        out = {}
        lines = (text or "").split("\n")
        if not lines or lines[0].strip() != "---":
            return out
        for line in lines[1:]:
            if line.strip() == "---":
                break
            key, sep, value = line.partition(":")
            if sep and key.strip() in ("state", "goal"):
                out[key.strip()] = value.strip().strip("\"'")
        return out


class NoAgent(Fence):
    """A session under a factory's root that is none of its agents (--managed --strict): every write is refused, reads
    pass as they always do. Bash is still read, so a command that only reads runs."""

    def __init__(self, config, cwd, home, tmp_dir):
        self.config, self.cwd, self.home = config, cwd, home
        self.tmp = os.path.realpath(tmp_dir or config.fence["system_temp"])

    def judge(self, raw, op, makes_directory=False):
        literal, real = self.resolve(raw)
        if real in HARMLESS or literal in HARMLESS:
            return
        raise Refusal("NO_AGENT", "this session's project directory is under %s, the root of %s, but in no agent's lane; "
                      "start it in an agent's directory, or outside the factory" % (self.config.root, self.config.name))


slug_of = factory_config.slug_of


def resolve_agent(config, environment, payload):
    """Which agent is this session? (managed settings). The session's PROJECT directory decides, never its working
    directory: an agent that cd's out of its repository is still that agent. Order: CLAUDE_PROJECT_DIR; else the project
    slug in transcript_path (~/.claude/projects/<slug>/<session>.jsonl). The agent whose dir (or also_dirs) is the longest
    match wins. A session in no lane returns None and is passed through untouched. One function decides it for the fence
    and for the commands an agent runs (factory_config.session_agent; the second review of #43)."""
    transcript = payload.get("transcript_path") if isinstance(payload, dict) else None
    return factory_config.session_agent(config, environment, cwd=None, transcript=transcript)


def settings_command(config, hook_path, agent=None, home=None):
    """The `command` a settings file (per agent, or managed with no agent) runs. The inner timeout and the wrapper turn
    a timeout, a missing interpreter or a crash into exit 2. The home directory is written as $HOME."""
    home = (home or os.path.expanduser("~")).rstrip(os.sep) + os.sep
    path = "$HOME/" + hook_path[len(home):] if hook_path.startswith(home) else hook_path
    who = "--agent %s" % agent if agent else "--managed"
    return ("sh -c 'timeout %d python3 %s %s; rc=$?; [ \"$rc\" -eq 0 ] && exit 0; [ \"$rc\" -eq 2 ] || echo \"REFUSED by the %s  "
            "[FAIL_CLOSED]: the hook did not run cleanly (status $rc: 124 timeout, 127 missing interpreter or script, else a crash)\" >&2; exit 2'"
            % (int(config.fence["timeout_seconds"]), path, who, banner(config)))


def judge_reach(config, payload, cwd, home, kit, tmp):
    """REACH (v2.0.0, part 6, K2): hooks/reach.py's answer, asked of every call before anything else is."""
    import reach
    scan = expand = None
    inp = payload.get("tool_input")
    if payload.get("tool_name") == "Bash" and isinstance(inp, dict) and isinstance(inp.get("command"), str):
        bs = sys.modules["bash_scan"]
        expand = bs.brace_expand

        def scan(text):
            for said in (text, inp["command"]):
                try:
                    return bs.scan_command(said, cwd, home, tmp)
                except bs.Unparsable:               # judged by its words alone; the fence refuses it itself below
                    pass
            return None
    why = reach.refusal(config, payload, cwd, home, kit, scan, expand)
    if why:
        raise Refusal("REACH", "%s; lane missed: none, it is out of every agent's reach. If the work needs it, say so in a letter "
                      "written with the Write tool" % why)


def run(argv, stdin_text, environment):
    parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    parser.add_argument("--agent")
    parser.add_argument("--managed", action="store_true")
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--config")
    parser.add_argument("--kit")
    parser.add_argument("--tmp-dir")
    parser.add_argument("--print-command", action="store_true")
    parser.add_argument("--now", type=float)  # tests only: the clock the usage gate compares resets_at with
    args, extra = parser.parse_known_args(argv)
    if extra:
        raise ValueError("unrecognised arguments: %s" % " ".join(extra))
    config = factory_config.load(args.config)
    if args.print_command:
        return 0, settings_command(config, os.path.join(HERE, "hook.py"), args.agent, environment.get("HOME"))
    payload = json.loads(stdin_text)
    if not isinstance(payload, dict):
        raise ValueError("stdin JSON is not an object")
    cwd = payload.get("cwd") if isinstance(payload.get("cwd"), str) and payload.get("cwd") else os.getcwd()
    home = environment.get("HOME") or os.path.expanduser("~")
    if args.managed == bool(args.agent):
        raise ValueError("give exactly one of --agent NAME or --managed")
    if args.strict and not args.managed:
        raise ValueError("--strict goes with --managed")
    if args.managed:
        args.agent = resolve_agent(config, environment, payload)
        if args.agent is None and not args.strict:
            return 0, ""  # a session in no lane (a design session, anything run by hand): untouched
    if args.agent is None:
        fence = NoAgent(config, cwd, home, args.tmp_dir)
    else:
        fence = Fence(config, args.agent, args.tmp_dir, payload.get("scratchpad_dir"), cwd, home, HERE, args.now, args.kit)
    if payload.get("tool_name") == "Bash":
        load_bash_scan(HERE, config)
    try:
        judge_reach(config, payload, cwd, home, args.kit or os.path.dirname(os.path.dirname(os.path.realpath(HERE))), fence.tmp)
        fence.judge_payload(payload)
    except Refusal as r:
        who = (args.agent or "none") + (" (a crew; it inherits its room's lanes)" if payload.get("agent_id") else "")
        if r.rule == "FAIL_CLOSED":
            return 2, message("FAIL_CLOSED", ["Why: %s" % r.missed], banner(config))
        return 2, message(r.rule, ["Agent: %s   Tool: %s" % (who, payload.get("tool_name")), "Why: %s" % r.missed], banner(config))
    notes = getattr(fence, "notes", [])
    if notes:                # v17.9 (K8): allowed, with a note the agent reads (the CLI's documented way, on PreToolUse)
        return 0, json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                                     "additionalContext": " ".join(notes)}})
    return 0, ""


def main():
    try:
        code, text = run(sys.argv[1:], sys.stdin.read() if "--print-command" not in sys.argv else "", os.environ)
    except BaseException as problem:  # fail closed on anything at all
        code, text = 2, message("FAIL_CLOSED", ["Why: the fence itself failed: %s: %s" % (type(problem).__name__, problem)])
    if text:
        stream = sys.stdout if code == 0 else sys.stderr
        try:
            stream.write(text + "\n")
            stream.flush()
        except BaseException:
            pass
    sys.exit(code)


if __name__ == "__main__":
    main()
