"""fleetruns.py -- the run console: `factory runs`, `factory run <id>` and `factory deny <id> "<reason>"` (CO-09).

A trade or the inspector that needs a command it may not run (an install, CI, a rehearsal, the way back, anything as
root, a test that needs real data) files a run request: one new file in the queue, <mail folder>/<layout.runs>/, named
as a letter is (hooks/mailnames.py), and never edited after. The owner reads it here and runs it or denies it. Nothing is ever typed
into a terminal for anyone, and what runs is exactly what the owner read.

A request is front matter and one command block, nothing else:

    ---
    task: p1-t2-builders                  the board's task (the name carries it too); none for the millwright's
    wo: 7                           the work order, or none (the name carries it when there is one); none for the millwright's
    from: builders                  the sender: a trade, the inspector or the millwright, and the name's sender
    letter: <name>                  v15.2: the millwright's only, and required: the issues letter the job came from
    purpose: one line: why
    cwd: /an/absolute/folder        one folder
    user: root                      one user; root and any other user than the owner's go through sudo
    changes: what it changes on the machine
    undo: how to undo it, or none
    batch: p1-clock3-open            v14: <goal>-open, <goal>-close, or fix (a fault fix); the console groups by it
    kind: reinstall                 optional (v14): environment, install, reinstall, test or other
    check: <command>                a reinstall's: run first, as the block runs; non-zero, and nothing in it runs
    output: p1-t2-builders-results.txt    optional: a file name; the output is written there too, in <queue>/results/
    notify: inspector               optional: an agent that gets the result letter too
    ---

    ```sh
    the lines that run, with bash -e: it stops at the first line that fails
    ```

`factory runs` on a terminal opens the console you drive with the arrow keys (bin/fleetconsole.py, v13); with --list,
or off a terminal, it lists the queue. `factory run <id>` (any part of an id that names one request) refuses a request that is not exactly this shape; otherwise it shows the
file verbatim, every character that is not plain printable ASCII written out by its code point, with the file's
fingerprint, and asks. Before running it reads the file again and refuses if a byte changed. The block runs with a bare
environment, stdin from /dev/null, and sudo's cached login dropped first when the block runs sudo itself. The output
goes to the terminal and to <run log folder>/runs/<id>.<time>.log (0600, in a 0700 folder), and to the named output file
(0600, opened without following a link, in the console's own results folder); the result letter to the sender (and
notify) carries the exit code and the log's path, never the output, which may hold data. The request moves to the
queue's handled/ unchanged, its verdict written beside it first. `factory deny` does the same with `denied: <reason>`
and runs nothing. Every field the console prints, and the reason it mails, goes through visible() (the v10 review).
"""
import datetime
import getpass
import functools
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import time
import unicodedata

sys.path[:0] = [p for p in (os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "hooks"),) if p not in sys.path]
import mailnames  # noqa: E402
import names as naming  # noqa: E402
import runnumbers  # noqa: E402

BIN = os.path.dirname(os.path.abspath(__file__))

FIELDS = ("task", "wo", "from", "purpose", "cwd", "user", "changes", "undo", "batch")
OPTIONAL = ("output", "notify", "id", "kind", "check", "letter", "refiles", "after", "expect", "requirement")  # v18.5 (K3)   # v17.10 (K1): after   # v16.5: refiles, its predecessor's number   # v15.2 (K6): letter, the millwright's only
# v14 (K4): setup comes in two batches per goal, <goal>-open and <goal>-close; anything else is a fault fix, `fix`
BATCH_RE = re.compile(r"%s-(?:open|close)|fix" % naming.GOAL)
KINDS = ("environment", "install", "reinstall", "test", "other")
EXIT_REPORT_RE = re.compile(r"\$\?|\$\{\?\}")         # a line that reports the last exit code
OR_TRUE_RE = re.compile(r"\|\|\s*(?:true|:)\s*(?:#.*)?$")
USER_RE = re.compile(r"[a-z_][a-z0-9_-]{0,31}")
FENCE_RE = re.compile(r"^(```|~~~)[A-Za-z0-9_+-]*$")
OUTPUT_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}")
RUN_PATH = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
RUN_ENV = ("PATH", "HOME", "USER", "LOGNAME", "LANG")            # v18.4 (K3): all a block runs with; mail/README.md says so
USER_SERVICE_ENV = ("XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS")   # and a user-service command, these two besides
USER_SERVICE_RE = re.compile(r"\b(?:systemctl|journalctl)\b[^\n;&|]*\s--user\b")
SHELL_BUILTINS = frozenset((
    "cd", "echo", "printf", "export", "set", "unset", "test", "[", "[[", "true", "false", "exit", "source", ".",
    "read", "shift", "local", "declare", "typeset", "readonly", "eval", "exec", "wait", "trap", "return", "command",
    "type", "pushd", "popd", "dirs", "umask", "ulimit", "alias", "unalias", ":", "let", "break", "continue", "builtin",
    "hash", "getopts", "jobs", "kill", "times", "shopt", "caller", "mapfile", "readarray", "compgen", "complete",
    "disown", "fg", "bg", "enable", "help", "history", "logout", "suspend"))
SUDO_RE = re.compile(r"(^|[\s;&|(`$])sudo(\s|$)")
SENDER_TYPES = ("trade", "inspector", "millwright")
# v15.2 (K6): the millwright's request has no task or work order; it names its issues letter and is a fault fix
WRIGHT_OPTIONAL = ("task", "wo")


def lib():
    import fleetlib
    return fleetlib


class Invalid(Exception):
    """The request is not a run request the console will run. str() is the problem; .fix the sentence that says how to
    put it right (v16.3, K1): the corrected name where one can be built, else what to change, in words."""

    def __init__(self, problem, fix):
        super().__init__(problem)
        self.fix = fix

    def reason(self):
        """The denial's reason: "invalid: <problem>. <fix>"."""
        return "invalid: %s. %s" % (str(self).rstrip("."), self.fix)


TEMPLATE = "the request `factory board run` writes (method/the-loop.md)"    # v19.2 (K7): the template is retired


def refile(named, fields):
    """The fix for a name that disagrees with task: or wo:: the name the fields give, built with mailnames.build (the
    request's date, sender and slug as named); in words when the fields cannot make a name."""
    task = fields.get("task") or None
    wo = fields.get("wo", "none")
    try:
        wo = None if wo == "none" else int(wo) if wo.isdigit() else wo
        right = mailnames.build(named["date"], named["sender"], named["slug"], task=task, wo=wo)
    except (ValueError, TypeError):
        return "Make the name's task and work order the same as task: and wo:."
    return "Refile the same body as `%s`." % right


# ---------------------------------------------------------------- the queue

def queue(config):
    return os.path.join(config.correspondence, config.layout["runs"])


RUNNING = "running"
WITHDRAWN = "withdrawn"        # v16.8 (K6): a requester's own waiting requests, withdrawn (the fence's RUNS lane)


def withdrawn_dir(config):
    """<runs>/withdrawn/: a request its requester withdrew while it waited, with its `withdrawn: <reason>` line. Never
    waiting, never run or denied; listed among the verdicts."""
    return os.path.join(queue(config), WITHDRAWN)


def ensure_withdrawn(config):
    """v17.9 (K6): <runs>/withdrawn/ made when missing, so no agent ever has to (the fence refuses an agent's mkdir
    there): by `factory apply kit`, the console and the watcher. -> its path."""
    folder = withdrawn_dir(config)
    os.makedirs(folder, exist_ok=True)
    return folder


def withdrawn_reason(path):
    """The request's `withdrawn: <reason>` line, else "withdrawn" (moved, its line not yet appended)."""
    try:
        text = read_request(path).decode("utf-8", "replace")
    except (OSError, Invalid):
        return "withdrawn"
    return next((l.strip() for l in reversed(text.splitlines()) if l.startswith("withdrawn:")), "withdrawn")


def withdrawn_why(path):
    """The reason after `withdrawn:`, for a refusal: "superseded by run58"."""
    return withdrawn_reason(path).partition("withdrawn:")[2].strip() or "withdrawn by its requester"


def withdrawn_refusal(config, rid):
    """v17.9 (K5): "run57 is withdrawn (superseded by run58); nothing ran", when rid is in withdrawn/; else None."""
    gone = os.path.join(withdrawn_dir(config), rid + ".md")
    if not os.path.isfile(gone):
        return None
    return "%s is withdrawn (%s); nothing ran" % (shown(label_of(config, rid)), shown(withdrawn_why(gone)))


def running_dir(config):
    """Where a request waits while it runs or is denied: claimed by a rename, so one request runs once (the review of
    #4). In the queue, where no agent writes (the fence's RUNS rule). One a crash leaves here is listed, never rerun."""
    return os.path.join(queue(config), RUNNING)


def since(path):
    try:
        return datetime.datetime.fromtimestamp(os.lstat(path).st_mtime).strftime("%Y-%m-%d %H:%M")
    except OSError:
        return "?"


def claim(config, rid, path):
    """Take the request out of the queue into running/ by one rename, before it is read the second time. The one that
    loses gets ENOENT and nothing runs. -> the claimed path."""
    folder = running_dir(config)
    os.makedirs(folder, exist_ok=True)
    dest = os.path.join(folder, rid + ".md")
    if not os.path.lexists(path):
        lib().refuse(withdrawn_refusal(config, rid) or "%s is already being run or denied; nothing ran" % shown(rid))
    if os.path.lexists(dest):                 # in the queue again, and a copy left in running/
        lib().refuse("%s is in %s since %s: a run that stopped short left it there; move it back into the queue to run "
                     "it again. Nothing ran" % (shown(rid), folder, since(dest)))
    try:
        os.rename(path, dest)
    except FileNotFoundError:
        lib().refuse(withdrawn_refusal(config, rid) or "%s is already being run or denied; nothing ran" % shown(rid))
    return dest


def release(config, rid, claimed):
    """Put a claimed request back in the queue, nothing of it run (a changed file, an interrupt)."""
    back = os.path.join(queue(config), rid + ".md")
    if not os.path.lexists(back):
        os.rename(claimed, back)


def results_dir(config):
    """The console's own folder for named output: in the queue, where no agent writes (the fence's RUNS rule)."""
    return os.path.join(queue(config), "results")


def shown(text):
    """A field as the console prints or mails it: every character that is not plain printable ASCII written out."""
    return visible(str(text))[0]


def state_of(config, rid):
    """-> (state, verdict, letters) of a request: waiting, running, withdrawn (v16.8), or its verdict's (run, denied,
    refused)."""
    folder = queue(config)
    if os.path.isfile(os.path.join(folder, rid + ".md")):
        return "waiting", None, []
    if os.path.isfile(os.path.join(running_dir(config), rid + ".md")):
        return "running", None, []
    gone = os.path.join(withdrawn_dir(config), rid + ".md")
    if os.path.isfile(gone):
        return "withdrawn", withdrawn_reason(gone), []
    try:
        with open(os.path.join(folder, config.layout["handled"], rid + ".verdict.md"), encoding="utf-8") as h:
            text = h.read()
    except OSError:
        return None, None, []
    verdict = next((l[len("**Verdict:**"):].strip() for l in text.splitlines() if l.startswith("**Verdict:**")), "")
    letters = next((l[len("**Letters:**"):].split() for l in text.splitlines() if l.startswith("**Letters:**")), [])
    return ("run" if verdict.startswith("ran") else "denied" if verdict.startswith("denied") else "refused"), verdict, letters


def ended_at(config, rid):
    """When a request that ran ended (its verdict's `When`), in seconds; None where that cannot be read."""
    try:
        with open(os.path.join(queue(config), config.layout["handled"], rid + ".verdict.md"), encoding="utf-8") as h:
            m = re.search(r"^\*\*When:\*\* (\S+)Z$", h.read(), re.M)
        return datetime.datetime.fromisoformat(m.group(1)).replace(tzinfo=datetime.timezone.utc).timestamp() if m else None
    except (OSError, ValueError):
        return None


def resolve(config, part):
    """-> (the full id, its path) for a number (57 or run57, or the full name), an id, or any part of one that names exactly one
    request in the queue (v13). Several matches are refused with the matches listed. A bare number is a request's number
    and only that: never a part of an id (it would match dates and work orders)."""
    if not part or "/" in part or "\0" in part or part.startswith("."):
        lib().refuse("%s is not a run request's id (its file name without .md)" % shown(repr(part)))
    n = runnumbers.parse_number(part)
    if n is not None or part.isdigit():
        ids = {r: i for i, r in runnumbers.ensure(config).items()}
        rid = ids.get(n)
        if rid is None:
            lib().refuse("no request %s" % (runnumbers.label(n) or shown(part)))
        state, verdict, _ = state_of(config, rid)
        if state == "waiting":
            return rid, os.path.join(queue(config), rid + ".md")
        if state == "running":
            lib().refuse("%s (%s) is being run, or a run that stopped short left it in %s; nothing ran"
                         % (label_of(config, rid), shown(rid), running_dir(config)))
        if state == "withdrawn":
            lib().refuse(withdrawn_refusal(config, rid))
        lib().refuse("%s is %s (%s): %s; nothing ran" % (label_of(config, rid), state or "gone", shown(rid), shown(verdict or "no verdict")))
    folder = queue(config)
    if os.path.isfile(os.path.join(folder, part + ".md")):
        return part, os.path.join(folder, part + ".md")
    known = runnumbers.known(config)
    asked, kind = known.now(part), naming.kind_of(part)       # v2.0.0 (K2): a task's or an order's name, in either form

    def is_of(rid):
        if kind == "orders":
            return (mailnames.parse(rid + ".md") or {}).get("wo") == naming.number_in("orders", asked)
        return kind in ("tasks", "goals") and task_of(config, rid) == asked

    def those(rids):
        """Those with the part in their ID, else those of the task or the order it names; one the board has, the other way about."""
        ways = [lambda rid: part in rid, is_of]
        if kind and part in (naming.short(part), known.get(kind, part)) and (kind != "goals" or part in known.goals):
            ways.reverse()
        return next(filter(None, ([rid for rid in rids if way(rid)] for way in ways)), [])
    names = sorted(n[:-3] for n in os.listdir(folder) if n.endswith(".md")) if os.path.isdir(folder) else []
    found = those(names)
    if not found:
        held = running_dir(config)
        busy = sorted(n[:-3] for n in os.listdir(held) if n.endswith(".md")) if os.path.isdir(held) else []
        busy = those(busy)
        if busy:
            lib().refuse("%s is being run (in %s since %s), or a run that stopped short left it there; nothing ran"
                         % (shown(busy[0]), held, since(os.path.join(held, busy[0] + ".md"))))
        gone = withdrawn_dir(config)
        out = sorted(n[:-3] for n in os.listdir(gone) if n.endswith(".md")) if os.path.isdir(gone) else []
        out = those(out)
        if out:                                   # v16.8 (K6): withdrawn by its requester, never run or denied
            lib().refuse(withdrawn_refusal(config, out[0]))
        lib().refuse("no run request %s in %s" % (shown(part), folder))
    if len(found) > 1:
        lib().refuse(shown("%s names %d run requests; give more of the id:\n  %s" % (part, len(found), "\n  ".join(found))))
    return found[0], os.path.join(folder, found[0] + ".md")


MAX_REQUEST = 64 * 1024        # a request is a few hundred bytes; anything past this is refused unread (the review of #2)


def read_request(path):
    """A request file's bytes. Opened without following a link and without waiting, and only a regular file is read:
    a FIFO swapped in for a request would otherwise hold the console, or the monitor's poll, for good (review of #2).
    Raises Invalid for anything that is not a regular file, OSError when it cannot be opened."""
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise Invalid("%s is not a regular file" % os.path.basename(path), "File the request as a plain file, with the Write tool.")
        if st.st_size > MAX_REQUEST:
            raise Invalid("%s is larger than 64 KiB; a request is one short block" % os.path.basename(path),
                          "Cut it to one short command block; a long script belongs in a repository, run from the block.")
        chunks, total = [], 0
        while total <= MAX_REQUEST:
            b = os.read(fd, 65536)
            if not b:
                break
            chunks.append(b)
            total += len(b)
        if total > MAX_REQUEST:      # it grew while being read
            raise Invalid("%s is larger than 64 KiB; a request is one short block" % os.path.basename(path),
                          "Cut it to one short command block; a long script belongs in a repository, run from the block.")
        return b"".join(chunks)
    finally:
        os.close(fd)


def parse(config, path):
    """-> the request's fields and its command block. Raises Invalid with the reason."""
    name = os.path.basename(path)
    named = mailnames.parse(name)
    if named is None:
        return parse_bytes(config, name, b"")       # refused on its name, as before: the file is never read
    try:
        raw = read_request(path)
    except OSError:
        raise Invalid("%s cannot be read as a file" % name, "Refile it as a plain file the owner can read.")
    return parse_bytes(config, name, raw, named)


def parse_bytes(config, name, raw, named=None, writing=False):
    """parse on a request's bytes, as filed under name: the console's reading, and the write fence's on a Write's
    content before the file exists (v16.3, K1). Raises Invalid with the problem and its fix. writing (v17.10): the
    fence's reading, as the request is written, which also asks that what it runs after has not failed."""
    named = named or mailnames.parse(name)
    if named is None:
        raise Invalid("%s is not a run request's name (<date>-<sender>[-<t212 or wo27>]-<slug>.md)" % name,
                      "Refile it named %s, as mail/templates/run-request.md shows." % mailnames.SHAPE)
    if b"\0" in raw:
        raise Invalid("the file holds a NUL byte", "Write it again as plain text, with no NUL byte.")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise Invalid("the file is not UTF-8 text", "Write it again as UTF-8 text.")
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        raise Invalid("it does not open with front matter (---)", "Open the file with its fields between two --- lines, as %s shows." % TEMPLATE)
    try:
        close = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        raise Invalid("its front matter is never closed (---)", "Close the fields with a --- line before the command block.")
    fields = {}
    for line in lines[1:close]:
        if not line.strip():
            continue
        key, sep, value = line.partition(":")
        key, value = key.strip(), value.strip()
        if not sep or not key:
            raise Invalid("front-matter line %r is not `key: value`" % line, "Write each field on its own line as `key: value`.")
        if key not in FIELDS + OPTIONAL and key != "template" and not re.fullmatch(r"value\.b[0-9]+", key):
            raise Invalid("unknown field %s" % key, "Remove %s: the fields are those %s lists." % (key, TEMPLATE))
        if key in fields:
            raise Invalid("more than one %s: one request has one of each; a second one is a second request" % key,
                          "Keep one %s line, and file the second as a request of its own." % key)
        fields[key] = value
    templated = "template" in fields           # v18.4 (K1): a request by template; the kit builds its block
    if templated:
        import standing
        block = standing.fill(config, fields, lines[close + 1:])
    elif any(k.startswith("value.") for k in fields):
        raise Invalid("value.<blank>: belongs to a request by template", "Add template:, or remove the value lines.")
    wright = (config.agents.get(fields.get("from")) or {}).get("type") == "millwright"
    missing = [f for f in FIELDS if not fields.get(f) and not (wright and f in WRIGHT_OPTIONAL)]
    if wright and not fields.get("letter"):
        missing.append("letter: (the issues letter the job came from)")
    if missing:
        raise Invalid("missing %s" % ", ".join(missing), "Add %s, as %s shows." % (", ".join(missing), TEMPLATE))
    if not templated:
        block = request_block(lines[close + 1:])
    # the name and the fields say the same
    if fields["from"] != named["sender"]:
        raise Invalid("from: %s, but the name's sender is %s" % (fields["from"], named["sender"]),
                      "Set from: to %s, the name's sender, the agent that files it." % named["sender"])
    sender = config.agents.get(fields["from"])
    if sender is None or sender["type"] not in SENDER_TYPES:
        raise Invalid("from: %s: only trades, the inspector and the millwright file run requests" % fields["from"],
                      "Ask the trade that owns the work, or the inspector, to file it.")
    if wright:
        if fields["batch"] != "fix":
            raise Invalid("batch: %s: the millwright files batch: fix only" % fields["batch"], "Set batch: fix.")
        box = os.path.join(config.correspondence, config.mailbox(fields["from"]))
        if mailnames.parse(fields["letter"]) is None or not any(
                os.path.isfile(os.path.join(box, sub, fields["letter"])) for sub in ("", config.layout["handled"])):
            raise Invalid("letter: %s is not in %s, the millwright's inbox" % (fields["letter"], config.mailbox(fields["from"])),
                          "Set letter: to the file name of the %s letter the job came from." % config.mailbox(fields["from"]))
    elif "letter" in fields:
        raise Invalid("letter: belongs to the millwright's request; a trade's or the inspector's names its task",
                      "Remove letter: and name the task in task:.")
    wo = None if fields.get("wo", "none") == "none" else fields["wo"]
    number = int(wo) if re.fullmatch(r"[1-9][0-9]*", wo or "") else naming.number_in("orders", wo)
    if wo is not None and not number:
        raise Invalid("wo: %s is not a work order (its number, or its name) or none" % fields["wo"], "Set wo: to the work order, or to none.")
    if number != named["wo"]:
        raise Invalid("wo: %s, but the name carries %s" % (fields.get("wo", "none"), naming.beside("orders", named["wo"]) if named["wo"] else "none"),
                      refile(named, fields))
    if number:
        fields["wo"] = str(number)
    if fields.get("task") or not wright:                # v2.0.0 (K3): the name says the order alone where there is one
        said = fields.get("task") or ""
        if naming.kind_of(said) not in ("tasks", "goals"):
            raise Invalid("task: %s is no task's name" % said, "Set task: to the task the run is for, like p3-t212-work_room.")
        known = runnumbers.known(config)
        about = mailnames.about(name, known)
        fields["task"] = known.now(said)
        carried = about["task"] if about["task"] or number else about["goal"]
        if carried and naming.short(carried) != naming.short(fields["task"]) or not carried and not number:
            raise Invalid("task: %s, but the name carries %s" % (said, carried or "none"), refile(named, fields))
    if not BATCH_RE.fullmatch(fields["batch"]):
        raise Invalid("batch: %s is not <goal>-open, <goal>-close or fix" % fields["batch"],
                      "Set batch: to the goal's open or close batch (<goal>-open, <goal>-close), or fix.")
    if "kind" in fields and fields["kind"] not in KINDS:
        raise Invalid("kind: %s is not one of %s" % (fields["kind"], ", ".join(KINDS)), "Set kind: to one of %s, or remove it." % ", ".join(KINDS))
    if fields.get("kind") == "reinstall" and not fields.get("check"):
        raise Invalid("kind: reinstall carries a check: command, run first, that fails when the installer would make "
                      "anything new", "Add check: with a command that fails when the installer would make anything new.")
    if "check" in fields and fields.get("kind") != "reinstall":
        raise Invalid("check: belongs to a kind: reinstall request", "Remove check:, or set kind: reinstall.")
    last = [l for l in block.split("\n") if l.strip() and not l.strip().startswith("#")][-1].strip()
    if EXIT_REPORT_RE.search(last) and not re.fullmatch(r"exit\s+\"?\$(?:\?|\{\?\})\"?", last):
        raise Invalid("the block's last line reports $? (%s), which makes every run look green: let the block fail "
                      "instead" % last, "Drop the line that reports $?: the block's own exit is the verdict.")
    if fields.get("id") not in (None, name[:-3]):
        raise Invalid("id: %s is not the file's name" % fields["id"], "Set id: to %s, or remove it." % name[:-3])
    if not os.path.isabs(fields["cwd"]) or "," in fields["cwd"]:
        raise Invalid("cwd: %s: a request runs in one absolute cwd" % fields["cwd"], "Set cwd: to one absolute folder.")
    if not os.path.isdir(fields["cwd"]):
        raise Invalid("cwd: %s is not a folder" % fields["cwd"], "Set cwd: to a folder that exists on this machine.")
    if not USER_RE.fullmatch(fields["user"]):
        raise Invalid("user: %s: a request runs as one user" % fields["user"], "Set user: to one user's name.")
    if "output" in fields:
        if not OUTPUT_RE.fullmatch(fields["output"]):
            raise Invalid("output: %s must be a file name (letters, digits, . _ -): the console writes it in %s"
                          % (fields["output"], results_dir(config)), "Set output: to a plain file name, letters, digits, . _ and -.")
        if os.path.lexists(os.path.join(results_dir(config), fields["output"])):
            raise Invalid("output: %s already exists in %s; the console never overwrites" % (fields["output"], results_dir(config)),
                          "Choose an output: name that is not in %s yet." % results_dir(config))
    if "refiles" in fields:                   # v17.9 (K5): a number or a name, the sender's own request
        refiles_target(config, fields["refiles"], fields["from"], name[:-3])
    if "after" in fields:                     # v17.10 (K1): what it runs after
        after_targets(config, fields["after"], name[:-3], writing)
    if "requirement" in fields or "expect" in fields:     # v18.5 (K3): a proof says what proves it
        check_expect(fields)
    if "notify" in fields and fields["notify"] not in config.agents:
        raise Invalid("notify: %s is not an agent" % fields["notify"], "Set notify: to an agent's stem, or remove it.")
    if writing:                               # v18.4 (K3): a request that cannot run as written never reaches the owner
        preflight(block, fields["cwd"], "the block")
        if fields.get("check"):
            preflight(fields["check"], fields["cwd"], "check:")
    return {"fields": fields, "block": block, "named": named, "raw": raw, "id": name[:-3]}


REFUSED_LOG = os.path.join("watch", "runs-refused.jsonl")
BOUNDARIES = (("outside the template's roots", "roots"), ("session transcript", "transcript"),
              ("never served", "never served"), ("mailbox", "mailbox"), ("OVERLAY", "read hook"),
              ("HANDOFF", "read hook"), ("OWNER_FILE", "read hook"), ("CODE_BLIND", "read hook"),
              ("read hook cannot judge", "read hook"), ("is not one of its values", "list"),
              ("holds a character outside", "characters"), ("a name ", "name"), (" serves ", "agent"),
              ("does not resolve", "preflight"), ("not a folder", "preflight"))


def note_refused(config, sender, template, problem, t):
    """v18.4 (A4, K11): the write fence refused a request as it was filed: {t, from, template, boundary} in
    <tools_dir>/watch/runs-refused.jsonl, the boundary a word for which check refused it. Nothing of the request's text.
    A note that cannot be written is no refusal of its own."""
    boundary = next((b for needle, b in BOUNDARIES if needle in problem), "other")
    try:
        path = config.at_root(os.path.join(config.layout["tools_dir"], REFUSED_LOG))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a", encoding="utf-8") as h:
            h.write(json.dumps({"t": t, "from": sender, "template": template, "boundary": boundary}) + "\n")
    except OSError:
        pass


EXPECT_MISS = "expectation not met (ran, exit 0)"     # v18.5 (K3): never "ran, exit 0": a failure wherever one counts
REQUIREMENT_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}")


def check_expect(fields):
    """v18.5 (K3): `requirement:` names the requirement whose result the request reads, and such a proof carries
    `expect:`, a fixed string or a pattern written anchored (^...$) that compiles. Raises Invalid with the form."""
    req, want = fields.get("requirement"), fields.get("expect")
    if req is not None and not REQUIREMENT_RE.fullmatch(req):
        raise Invalid("requirement: %s is not a requirement's ID" % req, "Set requirement: to the requirement's ID "
                      "as the spec writes it (t7-r1).")
    if req is not None and not want:
        raise Invalid("requirement: %s: a request that reads a requirement's result is a proof, and carries expect:"
                      % req, "Add expect: with what the output must contain to prove %s, from the requirement's own "
                      "words: a fixed string (expect: 3 passed) or a line pattern (expect: ^12 passed in .*$)." % req)
    if want is not None:
        if not want.strip():
            raise Invalid("expect: is empty", "Give expect: the text the output must contain, or remove it.")
        if want.startswith("^") or want.endswith("$"):
            if not (want.startswith("^") and want.endswith("$")):
                raise Invalid("expect: %s: a pattern is anchored at both ends" % want,
                              "Write the pattern as ^...$, or give a fixed string with neither.")
            try:
                re.compile(want)
            except re.error as problem:
                raise Invalid("expect: %s is not a pattern (%s)" % (want, problem), "Fix the pattern, or give a "
                              "fixed string.")


EXPECT_SECONDS = 2          # the review of #39 (item 3): the most a pattern may take over a run's output

# The match runs in a child Python with no site, user or environment paths (-I), so the parent can stop it
_MATCH = ("import re, sys\n"
          "rx = re.compile(sys.argv[1])\n"
          "sys.exit(0 if any(rx.match(l) for l in sys.stdin.read().splitlines()) else 1)\n")


def expectation(want, output):
    """-> (met, why): the output holds want, a pattern (^...$) on any one line or else the fixed string anywhere. A
    pattern is matched in a child process with EXPECT_SECONDS to finish; one that does not finish, or that cannot be
    run, is a miss (fails closed), and why says so. A fixed string is looked for here."""
    if not (want.startswith("^") and want.endswith("$")):
        return (want in output, None if want in output else "the output does not hold %s" % want)
    import subprocess
    try:
        done = subprocess.run([sys.executable, "-I", "-c", _MATCH, want], input=output, text=True,
                              capture_output=True, timeout=EXPECT_SECONDS)
    except subprocess.TimeoutExpired:
        return (False, "the pattern %s did not finish within %d s over the output" % (want, EXPECT_SECONDS))
    except OSError as problem:
        return (False, "the pattern %s could not be matched (%s)" % (want, type(problem).__name__))
    if done.returncode == 0:
        return (True, None)
    if done.returncode == 1:
        return (False, "the output does not hold %s" % want)
    return (False, "the pattern %s could not be matched" % want)


def expectation_met(want, output):
    """True when the output holds want (expectation's verdict alone)."""
    return expectation(want, output)[0]


def request_block(lines):
    """The one fenced command block after the fields. Raises Invalid."""
    body = list(lines)
    while body and not body[0].strip():
        body.pop(0)
    while body and not body[-1].strip():
        body.pop()
    if len(body) < 2 or not FENCE_RE.match(body[0].strip()) or body[-1].strip() != body[0].strip()[:3]:
        raise Invalid("the body must be one command block and nothing else",
                      "Put the commands in one fenced block after the fields, and nothing else.")
    inner = body[1:-1]
    if any(FENCE_RE.match(l.strip()) for l in inner):
        raise Invalid("the body must be one command block and nothing else",
                      "Put the commands in one fenced block after the fields, and nothing else.")
    block = "\n".join(inner).strip("\n")
    if not block.strip():
        raise Invalid("the command block is empty", "Put the commands to run inside the block.")
    return block


# The review of #37 (item 3): commands that can provide no program for a later line to run. Up to the first command
# outside this set, a missing name or path is known not to run; after it, something earlier may have provided it.
PROVIDES_NOTHING = ("cd", "export", "set", "unset", "true", "false", ":", "pushd", "popd", "umask", "shopt", "readonly",
                    "local", "declare", "typeset", "ulimit", "wait", "trap")
PRESENCE_RE = re.compile(r"(?:\bcommand\s+-[vV]|\bwhich|\btype(?:\s+-[a-zA-Z]+)?|\bhash)\s+([\w.+/-]+)")


def preflight(text, cwd, where):
    """v18.4 (K3), as a request is filed, refusing only what cannot run (the review of #37, item 3). A command is judged
    only while nothing earlier in the text could have provided it (every command before it in PROVIDES_NOTHING), and a
    name the text tests for (command -v, which, type, hash) never is. Judged: a bare name resolves on the runner's own
    PATH (RUN_PATH); a path, absolute or relative to the command's own folder (the request's, after any cd), is a file
    that exists and can be run. A shell builtin and a function the text defines pass. What the scanner cannot follow
    (a command named at run time) passes, for the owner to read as before. Raises Invalid naming the command, with
    the fix."""
    scanner = os.path.join(os.path.dirname(BIN), "hooks", "write_fence")
    if scanner not in sys.path:
        sys.path.insert(0, scanner)
    try:
        import bash_scan
        scan = bash_scan.scan_command(text, cwd, os.path.expanduser("~"), "/tmp")
    except Exception:
        return
    defined = set(re.findall(r"(?m)(?:^|[;&|{\s])(?:function\s+)?([A-Za-z_][\w-]*)\s*\(\)", text))
    tested = {os.path.basename(m) for m in PRESENCE_RE.findall(text)} | set(PRESENCE_RE.findall(text))
    for c in scan.commands:
        name, word = c.name, (c.word or "")
        if not name:
            continue
        if name in PROVIDES_NOTHING:
            continue
        if name in SHELL_BUILTINS or name in defined or name in tested or word in tested \
                or not re.fullmatch(r"[\w.+/~-]+", word or name):
            return                                     # a builtin or a function may provide: judge no further
        if "/" in word:
            path = os.path.normpath(os.path.join(c.cwd or cwd, os.path.expanduser(word)))
            if os.path.isfile(path) and os.access(path, os.X_OK):
                return
            raise Invalid("%s runs %s, which is not a file that exists and can be run (%s)" % (where, word, path),
                          "Give a path that exists and can be run, absolute or from the request's folder; the block "
                          "runs with PATH=%s and nothing more." % RUN_PATH)
        if shutil.which(name, path=RUN_PATH):
            return
        raise Invalid("%s runs %s, which is not on the runner's PATH (%s)" % (where, name, RUN_PATH),
                      "Give %s's full path, as an absolute path that exists on this machine; the block runs with "
                      "PATH=%s and nothing more." % (name, RUN_PATH))


def run_environment(block, user, runtime_root="/run/user"):
    """v18.4 (K3): what a block runs with (RUN_ENV), and for a user-service command (systemctl --user, journalctl
    --user) run as a user whose runtime folder exists, that folder and its bus address (USER_SERVICE_ENV). Nothing
    else."""
    import getpass
    import pwd
    owner = getpass.getuser()
    env = {"PATH": RUN_PATH, "HOME": os.path.expanduser("~"), "USER": owner, "LOGNAME": owner, "LANG": "C.UTF-8"}
    if USER_SERVICE_RE.search(block):
        try:
            uid = pwd.getpwnam(user).pw_uid
        except KeyError:
            return env
        runtime = os.path.join(runtime_root, str(uid))
        if os.path.isdir(runtime):
            env["XDG_RUNTIME_DIR"] = runtime
            env["DBUS_SESSION_BUS_ADDRESS"] = "unix:path=%s/bus" % runtime
    return env


REFILES_FIX = ("Set refiles: to the number (run57) or the name of your own request this one replaces, or remove "
               "refiles:.")


def record_ids(config):
    """{number: id} from the numbers' record; {} when there is none yet; None when it cannot be read (the fence, run
    as an agent that may not read the owner's record: the console decides then)."""
    try:
        with open(runnumbers.path(config), encoding="utf-8") as h:
            records = runnumbers._records(h)
    except FileNotFoundError:
        return {}
    except OSError:
        return None
    out = {}
    for r in records:
        out.setdefault(r["n"], r["id"])
    return out


def refiles_target(config, value, sender, own_id):
    """v17.9 (K5): the request `refiles:` names, by its number (run57) or its name (with or without .md). It must be a
    request of sender's, not this one, and exist (waiting, running, withdrawn or handled). -> its id; None when a number
    cannot be looked up here (the fence without the record). Raises Invalid otherwise."""
    value = value.strip()
    if naming.number_in("runs", value) is not None:
        ids = record_ids(config)
        if ids is None:
            return None
        target = ids.get(runnumbers.parse_number(value))
        if target is None:
            raise Invalid("refiles: %s: no request %s" % (value, value), REFILES_FIX)
    else:
        target = value[:-3] if value.endswith(".md") else value
        if mailnames.parse(target + ".md") is None:
            raise Invalid("refiles: %s is not a request's number or name" % value, REFILES_FIX)
    if target == own_id:
        raise Invalid("refiles: %s is this request itself" % value, REFILES_FIX)
    named = mailnames.parse(target + ".md")
    if named is None or named["sender"] != sender:
        raise Invalid("refiles: %s is not a request of %s" % (value, sender), REFILES_FIX)
    if state_of(config, target)[0] is None:
        raise Invalid("refiles: %s: no request %s in the queue, running/, withdrawn/ or handled/" % (value, target),
                      REFILES_FIX)
    return target


AFTER_FIX = ("Set after: to the number (run57) or the name of each request this one runs after, one that is waiting, "
             "running or ran with exit 0 (or its replacement), never this one, or remove after:.")


def after_refs(value):
    """`after:`'s requests, as written: separated by commas or spaces."""
    return [v for v in re.split(r"[,\s]+", value or "") if v]


def ref_id(config, ref, ids=None):
    """A request named by number or by name -> its id; None for a number not in the record (or when the record cannot
    be read: ids None). Raises Invalid for something that is neither."""
    ref = ref.strip()
    if naming.number_in("runs", ref) is not None:
        ids = record_ids(config) if ids is None else ids
        return None if ids is None else ids.get(runnumbers.parse_number(ref), False) or False
    rid = ref[:-3] if ref.endswith(".md") else ref
    if mailnames.parse(rid + ".md") is None:
        raise Invalid("after: %s is not a request's number or name" % ref, AFTER_FIX)
    return rid


def header_fields(path):
    """Review of #31 (item 2): a request's fields, from its front matter only (never its command block): {} when the
    file has none or cannot be read. A reader's view, not a check: parse() is the check."""
    try:
        text = read_request(path).decode("utf-8", "replace")
    except (OSError, Invalid):
        return {}
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return {}
    out = {}
    for line in lines[1:]:
        if line.strip() == "---":
            return out
        key, sep, value = line.partition(":")
        if sep and key.strip() and key.strip() not in out:
            out[key.strip()] = value.strip()
    return {}                               # never closed: no fields


def request_files(config):
    """(id, path) of every request: the queue, running/, withdrawn/ and handled/ (never a verdict file)."""
    for folder in (queue(config), running_dir(config), withdrawn_dir(config),
                   os.path.join(queue(config), config.layout["handled"])):
        try:
            names = sorted(os.listdir(folder))
        except OSError:
            continue
        for name in names:
            if name.endswith(".md") and not name.endswith(".verdict.md") and not name.startswith("."):
                yield name[:-3], os.path.join(folder, name)


_REPLACEMENTS = {}


def replacements(config):
    """Review of #31 (item 1): {old id: [its replacements, newest first]}: a replacement is the same sender's request
    whose own `refiles:` names the old one, whatever the old one's state (withdrawn, run with an exit other than 0,
    refused by its check, denied). Read from the refiles: field, never from a withdrawn request's reason text. Kept
    while the four folders and the numbers' record are unchanged."""
    folders = (queue(config), running_dir(config), withdrawn_dir(config),
               os.path.join(queue(config), config.layout["handled"]), runnumbers.path(config))
    key = []
    for f in folders:
        try:
            key.append(os.stat(f).st_mtime_ns)
        except OSError:
            key.append(None)
    for rid, path in request_files(config):   # #31's follow-up 3: a refiles: line edited in place changes the key
        try:
            key.append((rid, os.stat(path).st_mtime_ns))
        except OSError:
            continue
    cached = _REPLACEMENTS.get(config.correspondence)
    if cached and cached[0] == key:
        return cached[1]
    ids = record_ids(config)
    numbers = runnumbers.numbers_by_id(config)
    out = {}
    for rid, path in request_files(config):
        ref = header_fields(path).get("refiles")
        if not ref:
            continue
        try:
            target = ref_id(config, ref, ids)
        except Invalid:
            continue
        mine, theirs = mailnames.parse(rid + ".md"), mailnames.parse((target or "") + ".md")
        if not target or target == rid or mine is None or theirs is None or mine["sender"] != theirs["sender"]:
            continue
        out.setdefault(target, []).append(rid)
    for olds in out.values():
        olds.sort(key=lambda r: (numbers.get(r) or 0, r), reverse=True)
    _REPLACEMENTS[config.correspondence] = (key, out)
    return out


def followed(config, rid, ids=None, seen=None):
    """v17.10 (K1), review of #31 (item 1): the request that stands for rid now. A request waiting, running or run with
    exit 0 stands for itself; one that failed, was refused, denied or withdrawn is followed to its newest replacement
    (replacements()), and on, while there is one."""
    seen = set() if seen is None else seen
    index = None
    while rid not in seen:
        seen.add(rid)
        state, verdict, _ = state_of(config, rid)
        if state in (None, "waiting", "running") or (state == "run" and re.match(r"ran, exit 0$", verdict or "")):
            return rid
        index = replacements(config) if index is None else index
        nxt = (index.get(rid) or [None])[0]
        if not nxt:
            return rid
        rid = nxt
    return rid


def request_file(config, rid):
    """The file of a request wherever it is: the queue, running/, withdrawn/ or handled/; None when there is none."""
    for folder in (queue(config), running_dir(config), withdrawn_dir(config),
                   os.path.join(queue(config), config.layout["handled"])):
        p = os.path.join(folder, rid + ".md")
        if os.path.isfile(p):
            return p
    return None


def after_ids(config, rid, ids=None):
    """The ids a request's own `after:` names, followed to replacements; [] when it names none or cannot be read."""
    p = request_file(config, rid)
    if p is None:
        return []
    out = []
    for ref in after_refs(header_fields(p).get("after", "")):     # review of #31 (item 2): the header's, only
        try:
            got = ref_id(config, ref, ids)
        except Invalid:
            continue
        if got:
            out.append(followed(config, got, ids))
    return out


def after_targets(config, value, own_id, writing=False):
    """v17.10 (K1): `after:`'s requests, checked: each exists, none is this one, and no chain of after: closes into a
    loop; as it is written (writing), each must also be waiting, running or run with exit 0. Each is followed to its
    replacement. -> their ids (a number the fence cannot look up is left to the console). Raises Invalid."""
    ids = record_ids(config)
    refs = after_refs(value)
    if not refs:
        raise Invalid("after: names no request", AFTER_FIX)
    out = []
    for ref in refs:
        rid = ref_id(config, ref, ids)
        if rid is None:
            continue                          # the fence, without the owner's record: the console decides
        if rid is False:
            raise Invalid("after: %s: no request %s" % (ref, ref), AFTER_FIX)
        if rid == own_id:
            raise Invalid("after: %s is this request itself" % ref, AFTER_FIX)
        if state_of(config, rid)[0] is None:
            raise Invalid("after: %s: no request %s in the queue, running/, withdrawn/ or handled/" % (ref, rid), AFTER_FIX)
        now = followed(config, rid, ids)
        if writing:
            state, why = after_state(config, now)
            if why is not None and state not in ("waiting", "running"):
                raise Invalid("after: %s %s" % (ref, why), AFTER_FIX)
        out.append(now)
    # a loop: from what it is after, the chains of after: come back to this request
    todo, seen = list(out), set()
    while todo:
        rid = todo.pop()
        if rid == own_id:
            raise Invalid("after: %s closes a loop: a request it runs after runs after it" % value, AFTER_FIX)
        if rid in seen:
            continue
        seen.add(rid)
        todo += after_ids(config, rid, ids)
    return out


def after_state(config, rid):
    """(state, why it holds): why is None when the request ran with exit 0 (nothing to wait for); else "which is
    waiting", "which is running", "which ran with exit 1", "which was denied", "which was withdrawn", ..."""
    state, verdict, _ = state_of(config, rid)
    if state == "run":
        m = re.match(r"ran, exit (-?\d+)", verdict or "")
        if m and m.group(1) == "0":
            return state, None
        return state, "which ran with exit %s" % (m.group(1) if m else "?")
    return state, {"waiting": "which is waiting", "running": "which is running", "denied": "which was denied",
                   "refused": "which was refused (its check failed)", "withdrawn": "which was withdrawn"}.get(
        state, "which is gone")


def held_by(config, req):
    """v17.10 (K2): what a request waits for: [(label, why)] for each request it is after that has not run with exit 0
    (a replaced one followed to its replacement). [] when it is free, or names nothing."""
    value = req["fields"].get("after")
    out = _unmerged(config, req.get("id"))
    if not value:
        return out
    ids = record_ids(config)
    for ref in after_refs(value):
        try:
            rid = ref_id(config, ref, ids)
        except Invalid:
            continue
        if not rid:
            continue
        now = followed(config, rid, ids)
        why = after_state(config, now)[1]
        if why is not None:
            out.append((label_of(config, now), why))
    return out


def _unmerged(config, rid):
    """v2.0.0 (part 3): the order a request proves a requirement of, confirmed and not merged yet: the space's folder does not hold its work. One withdrawn
    is followed to what replaced it; with nothing in its place the request is held, for the owner to withdraw."""
    import board
    if not rid or not board.exists(config.vault_dir):
        return []
    try:
        rec = board.load(config.vault_dir)
    except (board.Unreadable, OSError) as problem:
        return [("its order", "which cannot be read: %s" % problem)]
    of = rec.runs.get(rid) or {}
    orders = [rec.orders.get(board._stands_for(rec, oid)) or {} for oid in of.get("orders") or ()] if of.get("merged_first") else []
    return [(o["id"], "which is %s" % ("not merged yet" if o["status"] == "confirmed" else o["status"])) for o in orders if o and o["status"] != "done"]


def held_for_good(config, req):
    """v2.0.0 (part 5, K2): whether what a request runs after is over and did not run with exit 0: it stays held until someone acts."""
    order = _unmerged(config, req.get("id"))               # an order still on its way to its merge (part 3) is not over
    return any(why in ("which is withdrawn", "which is stuck") if (which, why) in order else why not in ("which is waiting", "which is running")
               for which, why in held_by(config, req))


def held_refusal(config, req, rid):
    """"run59 is held: it runs after run57, which is waiting; nothing ran", or None when it is free."""
    held = held_by(config, req)
    if not held:
        return None
    return "%s is held: it runs after %s; nothing ran" % (shown(label_of(config, rid)),
                                                         "; and after ".join("%s, %s" % (l, w) for l, w in held))


def one_look(fn):
    """For a reader of many requests: the board's names, asked for each, all come from one look at the record."""
    @functools.wraps(fn)
    def reader(config, *args, **kw):
        import vaultnotes
        with vaultnotes.one_look(config.vault_dir):
            return fn(config, *args, **kw)
    return reader


def label_of(config, rid, numbers=None):
    """What a request is called where one is shown: its full name (v2.0.0, K2), or its file's name while it has no number."""
    n = (numbers if numbers is not None else runnumbers.numbers_by_id(config)).get(rid)
    return runnumbers.name(n, rid, runnumbers.known(config)) or rid


def task_of(config, rid):
    """The task (or the goal) a request is for, as its file's name and the board say, else as its run on the record does (one filed
    from an order of no task); None when none does."""
    about = mailnames.about(rid + ".md", runnumbers.known(config)) or {}
    return about.get("task") or about.get("goal") or _run_on_record(config, rid)


def _run_on_record(config, rid):
    import board
    try:
        return board.run_for(board.load(config.vault_dir), rid) if board.exists(config.vault_dir) else None
    except (board.Unreadable, OSError):
        return None


def replaces_text(config, fields, rid, numbers=None):
    """The console's line for a request's refiles: "replaces run57 (withdrawn)" once its predecessor is withdrawn, else
    "refiles run57" (a label, as before v17.9). None without refiles."""
    if not fields.get("refiles"):
        return None
    try:
        target = refiles_target(config, fields["refiles"], fields["from"], rid)
    except Invalid:
        target = None
    if target is not None and state_of(config, target)[0] == "withdrawn":
        return "replaces %s (withdrawn)" % shown(label_of(config, target, numbers))
    return "refiles %s" % shown(fields["refiles"])


def supersede(config, listed=None, now=None, dry=False):
    """v17.9 (K5): each valid, settled request whose refiles: names its sender's own request still waiting withdraws
    it: the old one moves to <runs>/withdrawn/ with `withdrawn: superseded by <the new one>`. No denial, no letter, no
    poke; each logged as `factory withdraw (superseded)`. A running, run, denied or withdrawn predecessor is left alone;
    an invalid request replaces nothing. Oldest first, so a chain ends with the newest waiting. dry (v18, K1): what it
    would do, for `factory apply kit`'s plan; nothing moves and nothing is logged. -> [(old, new)]."""
    now = time.time() if now is None else now
    numbers = runnumbers.ensure(config)
    listed = entries(config) if listed is None else listed
    todo = sorted((e for e in listed if e["problem"] is None and not e["running"] and e.get("refiles")),
                  key=lambda e: (numbers.get(e["id"]) or float("inf"), e["id"]))
    done = []
    for e in todo:
        try:
            if now - os.lstat(e["path"]).st_mtime < AUTO_SETTLE_SECONDS:
                continue
            old = refiles_target(config, e["refiles"], e["from"], e["id"])
        except (OSError, Invalid):
            continue
        src = os.path.join(queue(config), "%s.md" % old) if old else None
        if not src or not os.path.isfile(src) or os.path.islink(src):
            continue                          # not waiting: a running, run, denied or withdrawn one is left alone
        if dry:
            if old not in [o for o, _ in done]:
                done.append((old, e["id"]))
            continue
        dest = os.path.join(ensure_withdrawn(config), "%s.md" % old)
        if os.path.lexists(dest):
            continue
        try:
            os.rename(src, dest)              # one rename: a run that claims it first wins, and this finds nothing
        except FileNotFoundError:
            continue
        with open(dest, "a+", encoding="utf-8") as h:
            h.seek(0)
            ends = h.read().endswith("\n")
            h.write(("" if ends else "\n") + "withdrawn: superseded by %s\n" % label_of(config, e["id"], numbers))
        try:
            lib().log_append("factory withdraw (superseded)", [old, e["id"]], e["fingerprint"], "ok")
        except OSError:
            pass
        done.append((old, e["id"]))
    return done


def fingerprint(raw):
    return hashlib.sha256(raw).hexdigest()[:16]


def visible(text):
    """-> (the text with every character that is not plain printable ASCII written as <U+XXXX NAME>, how many there were).
    Newlines stay newlines."""
    out, odd = [], 0
    for ch in text:
        if ch == "\n" or " " <= ch <= "~":
            out.append(ch)
        else:
            odd += 1
            name = unicodedata.name(ch, "")
            out.append("<U+%04X%s>" % (ord(ch), " " + name if name else ""))
    return "".join(out), odd


# ---------------------------------------------------------------- the result

def file_result(config, req_or_sender, verdict, log=None, output=None, ran_by=None):
    """The result letter to the sender (and to notify), poked with its path only. ran_by (v18.4): what ran it unasked,
    said in the letter. -> the lines to print."""
    import fleetagent
    if isinstance(req_or_sender, dict):
        fields, named, rid = req_or_sender["fields"], req_or_sender["named"], req_or_sender["id"]
        to = [fields["from"]] + ([fields["notify"]] if fields.get("notify") and fields["notify"] != fields["from"] else [])
        task, wo, about = fields.get("task"), named["wo"], "run " + named["slug"]
    else:
        rid, to, task, wo = req_or_sender
        to, about = [to], "run request"
    today, stamp = lib().letter_date(config)            # v16.8 (K7): the name keeps the day, the Date line the time
    number = runnumbers.numbers_by_id(config).get(rid)          # v16.5: the letter leads with it
    called = label_of(config, rid)
    tag = called + " " if number else ""
    lines = ["**Request:** %s`%s`" % (tag, shown(os.path.join(queue(config), config.layout["handled"], rid + ".md"))),
             "**Verdict:** %s" % shown(verdict)]
    if log:
        lines.append("**Log:** `%s`" % log)
    if output:
        lines.append("**Output:** `%s`" % output)
    if ran_by:                                # v18.4 (K2, K1): nobody read it this time; the owner allowed it before
        lines.append("")
        lines.append("This ran by %s, unasked: the owner allowed it before, and nobody read it this time." % shown(ran_by))
    ask, step = next_step(verdict, task)
    failed = not re.match(r"ran, exit 0$", verdict.split("\n")[0])
    held = held_after(config, rid) if failed else []
    own = [shown(label_of(config, d)) for d in held if (mailnames.parse(d + ".md") or {}).get("sender") in to[:1]]
    if own:                                   # review of #31 (item 3): the sender's own requests this one holds
        lines.append("")
        lines.append("Held by this: %s (yours). They run once a request that replaces %s with `refiles:` runs with exit 0."
                     % (", ".join(own), shown(label_of(config, rid))))
    lines.append("")
    lines.append("The output is in the log, not in this letter: a letter carries no output, which may hold data. " + step)
    printed = []
    boarded = form_filed(config, rid)
    import theloop
    for stem in to:
        listed = (config.agents.get(stem) or {}).get("type") in theloop.LIST_TYPES
        if boarded and listed and stem == to[0]:
            printed.append("no letter to %s: the board carries the result of %s, and the loop tells it"
                           % (stem, shown(rid)))   # the fourth review of #44 (7): K7, no status by mail
            continue
        box = os.path.join(config.correspondence, config.mailbox(stem))     # v15.2: the millwright's is issues
        os.makedirs(box, exist_ok=True)
        name = mailnames.build(today, lib().owner_sender(config), about, task=task, wo=wo)
        path, n = os.path.join(box, name), 2
        while os.path.lexists(path):
            path, n = os.path.join(box, name[:-3] + "-%d.md" % n), n + 1
        header = ["**From:** %s" % config.owner_mailbox, "**To:** %s" % stem, "**Date:** %s" % stamp,
                  "**Subject:** %s" % (("%s %s" % (called, short_verdict(verdict))) if number else
                                       "run request %s: %s" % (shown(rid), shown(verdict.split("\n")[0][:120]))),
                  "**Asking for:** %s" % ask] + (["**Task:** %s" % task] if task else [])
        with open(path, "x", encoding="utf-8") as handle:
            handle.write("\n".join(header) + "\n\n" + "\n".join(lines) + "\n")
        printed.append("letter %s" % path)
        if boarded and listed:      # the review of #45: one named to notify; the letter is a mail order on its list
            printed.append("%s is typed nothing: the letter is on its list, and the loop tells it" % stem)
        else:
            printed.append(fleetagent.poke(config, stem, None, path))
    if failed:
        printed += tell_dependents(config, rid, verdict, set(to), held=held)     # v17.10 (K4)
    return printed


def form_filed(config, rid):
    """The fourth review of #44 (7): whether the request was filed by the run form, `factory board run` (the board's
    record holds it as a run), so its result is the board's to carry: resolve_runs reads the verdict, the order is
    freed on the pass after and the loop tells its agent. Unreadable: False, and the letter is written as before."""
    try:
        import board
        return board.exists(config.vault_dir) and bool((board.load(config.vault_dir).runs.get(rid) or {}).get("request"))
    except Exception:
        return False


def held_after(config, rid):
    """Review of #31 (item 3): the waiting requests held by rid, directly or through a chain of after:, in the queue's
    name order."""
    folder = queue(config)
    names = sorted(n for n in os.listdir(folder) if n.endswith(".md")) if os.path.isdir(folder) else []
    deps = {n[:-3]: set(after_ids(config, n[:-3])) for n in names}
    held, reach, grew = set(), {rid}, True
    while grew:
        grew = False
        for dep, after in deps.items():
            if dep not in held and dep != rid and after & reach:
                held.add(dep)
                reach.add(dep)
                grew = True
    return [n[:-3] for n in names if n[:-3] in held]


HELD_TOLD = os.path.join("watch", "held-told.jsonl")    # review of #31 (item 5): each withdrawal told once


def tell_withdrawn(config, now=None):
    """Review of #31 (item 5): a request withdrawn with no replacement keeps what waits on it held, and no verdict is
    filed to say so: the senders of the requests it holds get the held letter once, from the watcher's runs pass. A
    record (<tools_dir>/watch/held-told.jsonl) keeps each withdrawal from being told again. -> [(id, lines printed)]."""
    record = config.at_root(os.path.join(config.layout["tools_dir"], HELD_TOLD))
    done = set()
    try:
        with open(record, encoding="utf-8") as h:
            for line in h:
                try:
                    done.add(json.loads(line).get("withdrawn"))
                except ValueError:
                    continue
    except OSError:
        pass
    folder = withdrawn_dir(config)
    try:
        names = sorted(n for n in os.listdir(folder) if n.endswith(".md"))
    except OSError:
        return []
    index, out = replacements(config), []
    clock = now if now is not None else time.time()
    for name in names:
        rid = name[:-3]
        if rid in done or index.get(rid):
            continue
        try:                                  # #31's follow-up 2: settled, as supersede waits, or its replacement may come
            if time.time() - os.lstat(os.path.join(folder, name)).st_mtime < AUTO_SETTLE_SECONDS:
                continue
        except OSError:
            continue
        held = held_after(config, rid)
        if not held:
            continue
        try:                                  # #31's follow-up 2: recorded first: a record that cannot be written sends nothing
            os.makedirs(os.path.dirname(record), exist_ok=True)
            with open(record, "a", encoding="utf-8") as h:
                h.write(json.dumps({"withdrawn": rid, "t": clock, "held": held}) + "\n")
        except OSError:
            continue
        printed = tell_dependents(config, rid, "withdrawn: " + withdrawn_why(os.path.join(folder, name)), set(), held=held)
        out.append((rid, printed))
    return out


def what_happened(verdict):
    first = verdict.split("\n")[0]
    return ("was denied" if first.startswith("denied") else "was withdrawn" if first.startswith("withdrawn")
            else "failed")


def held_ask(theirs, mine, wright):
    """#30's follow-up 2: the held letter's `Asking for:` names who reads the reply: the letter the job
    came from for the millwright's, else the orchestrator."""
    who = "a reply to the letter the job came from" if wright else "a reply to the orchestrator"
    one = len(theirs) == 1
    return "%s: whether %s %s for %s's replacement or %s withdrawn" % (
        who, ", ".join(theirs), "waits" if one else "wait", mine, "is" if one else "are")


def tell_dependents(config, rid, verdict, told, held=None):
    """v17.10 (K4), review of #31 (item 3): the request failed (an exit other than 0, a check that refused it), was
    denied or (item 5) withdrawn with no replacement: the sender of each waiting request held by it, directly or through
    a chain, gets one letter naming its held requests, the request they wait for and the verdict, asking for the next
    step. Never to a sender in told (the failed request's own, whose result letter names them); never for a withdrawn
    one. -> the lines to print."""
    import fleetagent
    numbers = runnumbers.numbers_by_id(config)
    mine = shown(label_of(config, rid, numbers))
    held = held_after(config, rid) if held is None else held
    by_sender = {}
    for dep in held:
        named = mailnames.parse(dep + ".md")
        if named is None or named["sender"] in told or named["sender"] not in config.agents:
            continue
        by_sender.setdefault(named["sender"], []).append((dep, named))
    today, stamp = lib().letter_date(config)
    happened, first = what_happened(verdict), shown(verdict.split("\n")[0][:200])
    printed = []
    for sender, deps in by_sender.items():
        theirs = [shown(label_of(config, d, numbers)) for d, _ in deps]
        task, wo = task_of(config, deps[0][0]), deps[0][1]["wo"]
        box = os.path.join(config.correspondence, config.mailbox(sender))
        os.makedirs(box, exist_ok=True)
        letter = mailnames.build(today, lib().owner_sender(config), "run held", task=task, wo=wo)
        path, n = os.path.join(box, letter), 2
        while os.path.lexists(path):
            path, n = os.path.join(box, letter[:-3] + "-%d.md" % n), n + 1
        header = ["**From:** %s" % config.owner_mailbox, "**To:** %s" % sender, "**Date:** %s" % stamp,
                  "**Subject:** %s held: %s %s" % (", ".join(theirs), mine, short_verdict(verdict)),
                  "**Asking for:** %s" % held_ask(theirs, mine, config.agents[sender].get("type") == "millwright")] + (["**Task:** %s" % task] if task else [])
        one = len(theirs) == 1
        body = ("%s %s after %s, directly or through a chain of `after:`, and %s %s: %s. %s cannot run again: %s "
                "held until a request that replaces %s with `refiles:` runs with exit 0. Wait for that, or withdraw "
                "what is no longer needed."
                % (", ".join(theirs), "runs" if one else "run", mine, mine, happened, first, mine,
                   "it stays" if one else "they stay", mine))
        with open(path, "x", encoding="utf-8") as handle:
            handle.write("\n".join(header) + "\n\n" + body + "\n")
        printed.append("letter %s" % path)
        printed.append(fleetagent.poke(config, sender, None, path))
    return printed


def next_step(verdict, task):
    """v17.9 (K7): -> (the letter's `Asking for:`, its last line): the next step, asked in the protocol's own stem (`a
    reply`), so the letter is never a notice and an owed poke reaches its reader. A run with a task: tell the
    orchestrator the hold has cleared; the millwright's run (no task): reply to the letter the job came from; a denial,
    or a run its check refused: a corrected request naming this one, or a letter saying it is no longer needed."""
    if not re.match(r"ran, exit 0$", verdict.split("\n")[0]):   # #31's follow-up 1: a non-zero exit as a denial
        # #30's follow-up 2: the asking line names who reads the reply
        return ("a reply by a corrected request with `refiles:`, or a letter to the orchestrator that it is no longer "
                "needed",
                "File a corrected request with `refiles:` naming this one (its number or its name), or write to the "
                "orchestrator that it is no longer needed.")
    if task:
        return "a reply to the orchestrator: the hold has cleared", "Tell the orchestrator the hold has cleared."
    return "a reply to the letter the job came from", "Reply to the letter the job came from."


def short_verdict(verdict):
    """A letter's subject after the number: "run: exit 0", "denied: <reason>"."""
    first = shown(verdict.split("\n")[0][:120])
    m = re.match(r"ran, exit (-?\d+)$", first)
    return "run: exit %s" % m.group(1) if m else first


def note_letters(dest, printed):
    """The result letters' names in the verdict file beside a closed request (v16.5: `factory runs show`)."""
    names = [os.path.basename(l[len("letter "):]) for l in printed if l.startswith("letter ")]
    if names:
        with open(dest[:-3] + ".verdict.md", "a", encoding="utf-8") as h:
            h.write("**Letters:** %s\n" % " ".join(names))


def close(config, rid, verdict, print_fingerprint, src=None, by=None):
    """Move the request (from src, its claimed copy in running/, or the queue) to the queue's handled/, unchanged,
    with <id>.verdict.md beside it."""
    handled = os.path.join(queue(config), config.layout["handled"])
    os.makedirs(handled, exist_ok=True)
    base, n = rid, 2
    while os.path.lexists(os.path.join(handled, base + ".md")) or os.path.lexists(os.path.join(handled, base + ".verdict.md")):
        base, n = "%s-%d" % (rid, n), n + 1
    dest = os.path.join(handled, base + ".md")
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    number = runnumbers.ensure(config).get(rid)
    with open(os.path.join(handled, base + ".verdict.md"), "x", encoding="utf-8") as handle:
        handle.write("**Verdict:** %s\n**When:** %s\n**By:** %s\n**Fingerprint:** %s\n"
                     % (shown(verdict), stamp, by or config.owner_mailbox, print_fingerprint or "-") +
                     ("**Number:** %s\n" % runnumbers.name(number, rid, runnumbers.known(config)) if number else ""))
    os.rename(src or os.path.join(queue(config), rid + ".md"), dest)
    return dest


# ---------------------------------------------------------------- the commands

@one_look
def entries(config, owner=None):
    """The queue in its order, one dict a request, for the list and the console (v13): its id and path, the fingerprint
    of its bytes, its fields when it is valid (task, from, user, sudo: the block calls sudo, purpose) or the problem
    when it is not, and the lines `factory run` shows for it (preview_lines), or for an invalid one its file written out."""
    folder = queue(config)
    names = sorted(n for n in os.listdir(folder) if n.endswith(".md")) if os.path.isdir(folder) else []
    numbers = runnumbers.ensure(config)           # v16.5: every request numbered at first sight
    out = []
    for name in names:
        path = os.path.join(folder, name)
        entry = {"id": name[:-3], "path": path, "problem": None, "fingerprint": None, "task": None, "from": None,
                 "user": None, "sudo": False, "purpose": None, "lines": [], "running": None, "batch": None,
                 "number": numbers.get(name[:-3]), "refiles": None, "held": None, "after": []}
        try:
            req = parse(config, path)
        except Invalid as problem:
            entry["problem"] = shown(str(problem))
            entry["reason"] = shown(problem.reason())          # v16.3 (K1): its denial, problem and fix
            try:
                raw = read_request(path)
            except (Invalid, OSError):
                raw = None
            if raw is not None:
                entry["fingerprint"] = fingerprint(raw)
                # its batch, read from the file as written, so a batch holding it never runs without it (v14)
                said = re.search(r"^batch:[ \t]*(\S+)[ \t]*$", raw.decode("utf-8", "replace"), re.MULTILINE)
                entry["batch"] = said.group(1) if said and BATCH_RE.fullmatch(said.group(1)) else None
                entry["lines"] = visible(raw.decode("utf-8", "replace"))[0].rstrip("\n").split("\n")
        else:
            f = req["fields"]
            entry["refiles"] = f.get("refiles")
            entry["replaces"] = replaces_text(config, f, name[:-3], numbers)     # v17.9 (K5)
            held = held_by(config, req)                                          # v17.10 (K2)
            entry["held"] = "after " + ", ".join(l for l, _ in held) if held else None
            entry["after"] = after_refs(f.get("after"))
            entry.update(fingerprint=fingerprint(req["raw"]), task=f.get("task") or f.get("letter"), user=f["user"], purpose=shown(f["purpose"]),
                         sudo=bool(SUDO_RE.search(req["block"])), batch=f["batch"],
                         lines=preview_lines(req, owner, label_of(config, name[:-3], numbers) if entry["number"] else "", entry["replaces"]))
            entry["from"] = f["from"]
            entry["block"] = req["block"]                                       # v18.4 (K4): the console's "alike"
        out.append(entry)
    for entry in out:                         # v17.10 (K3): what each runs after, for the console's sequences
        entry["after_ids"] = after_ids(config, entry["id"])
    held = holds_up(out)                      # v18.4 (K9): what each holds up, and the queue led by what unblocks most
    for entry in out:
        entry["holds"] = held[entry["id"]]
    out = unblock_order(out, held)
    held = running_dir(config)
    for name in sorted(n for n in os.listdir(held) if n.endswith(".md")) if os.path.isdir(held) else []:
        path, named = os.path.join(held, name), mailnames.about(name, runnumbers.known(config))
        out.append({"id": name[:-3], "path": path, "problem": None, "fingerprint": None,
                    "task": task_of(config, name[:-3]), "from": named["sender"] if named else None, "user": None,
                    "sudo": False, "purpose": None, "running": since(path), "batch": None, "number": numbers.get(name[:-3]), "refiles": None,
                    "lines": ["%s is being run, or a run that stopped short left it in %s; nothing runs it again from "
                              "here. Move it back into the queue to run it again." % (name[:-3], held)]})
    for entry in out:
        entry.setdefault("after_ids", after_ids(config, entry["id"]))
        entry["name"] = label_of(config, entry["id"], numbers) if entry["number"] else ""
    return out


def holds_up(items):
    """v18.4 (K9): what each waiting request holds up. items: [{id, task, after_ids}] in the queue's order. -> {id:
    {tasks, requests}}: the requests waiting after: it, followed to the end of every chain, and the distinct tasks of
    it and of those (a request with no task, the millwright's, holds none of its own)."""
    known = {i["id"] for i in items}
    behind = {i["id"]: set() for i in items}
    for i in items:
        for a in i.get("after_ids") or []:
            if a in known and a != i["id"]:
                behind[a].add(i["id"])
    task = {i["id"]: i.get("task") for i in items}
    out = {}
    for i in items:
        seen, todo = set(), list(behind[i["id"]])
        while todo:
            x = todo.pop()
            if x in seen or x == i["id"]:
                continue
            seen.add(x)
            todo += behind[x]
        tasks = {task[x] for x in seen | {i["id"]} if task[x]}
        out[i["id"]] = {"tasks": len(tasks), "requests": len(seen)}
    return out


def unblock_order(items, held=None):
    """v18.4 (K9): items ordered by what they hold up, tasks and requests together, most first; then by age (the
    queue's own order, oldest first). A request never comes after one waiting after it: what waits behind it is
    counted in its own number too."""
    held = held or holds_up(items)
    at = {i["id"]: n for n, i in enumerate(items)}
    return sorted(items, key=lambda i: (-(held[i["id"]]["tasks"] + held[i["id"]]["requests"]), at[i["id"]]))


def dependency_order(ids, after):
    """v17.10 (K3): ids in an order where each comes after everything it is after (among ids), the given order kept
    where nothing says otherwise. after: {id: [ids it is after]}. A loop (refused as written) keeps the given order."""
    left, done, out = list(ids), set(), []
    while left:
        ready = next((i for i in left if all(a in done or a not in ids for a in after.get(i, []))), None)
        if ready is None:                      # a loop: the rest as given
            out += left
            break
        left.remove(ready)
        done.add(ready)
        out.append(ready)
    return out


def chain_of(config, rid):
    """v17.10 (K3): the request and every waiting request it is after, transitively, in the order they run."""
    waiting, todo, seen = [], [rid], set()
    while todo:
        x = todo.pop()
        if x in seen:
            continue
        seen.add(x)
        if x == rid or state_of(config, x)[0] == "waiting":
            waiting.append(x)
            todo += after_ids(config, x)
    return dependency_order(sorted(waiting), {x: after_ids(config, x) for x in waiting})


def preview_lines(req, owner=None, called="", replaces=None):
    """What `factory run` shows before it asks: the number (v16.5), the id and fingerprint, the file verbatim through
    visible(), the warning for characters that are not plain printable ASCII, the line saying who it runs as and where,
    the sudo warning."""
    f, owner = req["fields"], owner or getpass.getuser()
    text, odd = visible(req["raw"].decode("utf-8"))
    lines = ["%srun request %s, fingerprint %s" % (called + "  " if called else "", req["id"], fingerprint(req["raw"])),
             ""] + text.rstrip("\n").split("\n") + [""]
    if f.get("template"):                     # v18.4 (K1): the block the kit builds from the template, as it runs
        lines += ["By standing approval %s, the block it builds:" % shown(f["template"])] + \
                 ["    " + l for l in visible(req["block"])[0].rstrip("\n").split("\n")] + [""]
    if f.get("refiles"):
        lines.append("It %s." % (replaces or "refiles %s" % shown(f["refiles"])))
    if odd:
        lines.append("WARNING: %d characters that are not plain printable ASCII, written out above by code point." % odd)
    lines.append(shown("It runs as %s in %s, with bash -e: it stops at the first line that fails; a bare environment, "
                       "stdin from /dev/null.%s" % ("you (%s)" % owner if f["user"] == owner else f["user"], f["cwd"],
                                                    " Root asks for your password here." if f["user"] == "root" else "")))
    if SUDO_RE.search(req["block"]):
        lines.append("WARNING: the block runs sudo itself. Your cached sudo login is dropped first (sudo -k), so it asks.")
    swallowed = [str(n) for n, l in enumerate(req["block"].split("\n"), 1) if OR_TRUE_RE.search(l)]
    if swallowed:
        lines.append("WARNING: %s %s end%s in `|| true`: a failure there is hidden, and the run goes on as if it passed."
                     % ("lines" if len(swallowed) > 1 else "line", ", ".join(swallowed), "" if len(swallowed) > 1 else "s"))
    if f.get("kind") == "reinstall":
        lines.append(shown("Its check runs first: %s. If it exits non-zero, nothing in the request runs." % f["check"]))
    return lines


RUN_STATES = ("waiting", "running", "run", "denied", "refused", "withdrawn")
RUNS_USAGE = ("usage: factory runs [--list] | factory runs list [--state waiting|running|run|denied|refused|withdrawn] [--batch B] "
              "| factory runs show <run|id>")


@one_look
def runs_list(config, argv):
    """v16.5: every numbered request, newest first: `<name>  <state>  <batch>  <id>`, filtered by --state and --batch."""
    want = {}
    rest = list(argv)
    while rest:
        key = rest.pop(0)
        if key not in ("--state", "--batch") or not rest or key in want:
            lib().refuse(RUNS_USAGE)
        want[key] = rest.pop(0)
    if want.get("--state") not in (None,) + RUN_STATES:
        lib().refuse("--state is one of %s" % ", ".join(RUN_STATES))
    numbers = runnumbers.ensure(config)
    batches = {r["id"]: r.get("batch") for r in runnumbers.read(config)}
    for rid, n in sorted(numbers.items(), key=lambda kv: -kv[1]):
        state = state_of(config, rid)[0] or "gone"
        batch = batches.get(rid) or "-"
        if want.get("--state") not in (None, state) or want.get("--batch") not in (None, batch):
            continue
        print(shown("%s  %-9s  %s  %s" % (label_of(config, rid, numbers), state, batch, rid)))


def runs_show(config, part):
    """v16.5: one request: its number, id, state, verdict and result letters, then the file as written."""
    n = runnumbers.parse_number(part)
    numbers = runnumbers.ensure(config)
    if n is not None:
        rid = {v: k for k, v in numbers.items()}.get(n)
        if rid is None:
            lib().refuse("no request %s" % runnumbers.label(n))
    else:
        rid = resolve(config, part)[0]
        n = numbers.get(rid)
    state, verdict, letters = state_of(config, rid)
    print(shown("%s  %s" % (label_of(config, rid, numbers), rid)) if n else shown(rid))
    print("state: %s" % (state or "gone"))
    if verdict:
        print(shown("verdict: %s" % verdict))
    for name in letters:
        print(shown("letter: %s" % name))
    where = {"waiting": queue(config), "running": running_dir(config), "withdrawn": withdrawn_dir(config)}.get(
        state, os.path.join(queue(config), config.layout["handled"]))
    try:
        raw = read_request(os.path.join(where, rid + ".md"))
    except (Invalid, OSError):
        return
    print("")
    print(visible(raw.decode("utf-8", "replace"))[0].rstrip("\n"))


def runs_body(argv, ctx):
    ensure_withdrawn(lib().config())          # v17.9 (K6): the console makes the folder when it is missing
    if argv[:1] == ["list"]:
        return runs_list(lib().config(), argv[1:])
    if argv[:1] == ["show"]:
        if len(argv) != 2:
            lib().refuse(RUNS_USAGE)
        return runs_show(lib().config(), argv[1])
    if argv not in ([], ["--list"]):
        lib().refuse(RUNS_USAGE)
    config = lib().config()
    if not argv and sys.stdin.isatty() and sys.stdout.isatty():
        import fleetconsole            # on a terminal: the console you drive with the arrow keys (v13)
        fleetconsole.main(config, ctx)
        return
    folder = queue(config)
    for rid, reason in auto_deny(config):         # v16.3 (K1): an invalid request never waits for the owner
        print(shown("denied automatically: %s: %s" % (rid, reason)))
    for old, new in supersede(config):            # v17.9 (K5): a waiting request its sender replaced is withdrawn
        print(shown("withdrawn: %s, superseded by %s" % (old, new)))
    listed = entries(config)
    import standing                           # v18.4 (K1.7): each standing approval, how often it ran, its last result
    for line in standing.lines(config, time.time()):
        print(shown(line))
    if not listed:
        print("no run requests in %s" % folder)
        return
    numbered = argv == ["--list"]          # v16.5: each row leads with its request's number, which commands take
    if not numbered:
        listed = [e for e in listed if not e["running"]]       # the plain list is v12's, unchanged
    for e in listed:
        lead = (e["name"] or "-") + "  " if numbered else ""
        if e["running"]:
            print(shown("%s%s  running since %s" % (lead, e["id"], e["running"])))
            continue
        if e["problem"] is not None:
            print(shown("%s%s  invalid: %s" % (lead, e["id"], e["problem"])))
            continue
        print(shown("%s%s  %-14s %-12s %-4s %s" % (lead, e["id"], e["task"], e["from"], "ROOT" if e["user"] == "root" else "",
                                                  e["purpose"])))


def ask(question):
    try:
        answer = input(question + " [y/N] ")
    except EOFError:
        print()
        lib().refuse("no answer (run it in a terminal)")
    return answer.strip().lower() in ("y", "yes")


def run_body(argv, ctx):
    if len(argv) == 2 and argv[1] == "--chain" or len(argv) == 2 and argv[0] == "--batch":
        return run_many(argv, ctx)            # v17.10 (K3)
    again = len(argv) == 2 and argv[1] == "--again"     # v18.4 (K2): and allow this exact block again for a while
    if again:
        argv = argv[:1]
    if len(argv) != 1:
        lib().refuse("usage: factory run <number|id> [--chain | --again]  |  factory run --batch <name>")
    config = lib().config()
    rid, path = resolve(config, argv[0])
    try:
        req = parse(config, path)
    except Invalid as problem:
        lib().refuse(shown("%s is not a request the console runs: %s. Deny it with a reason: factory deny %s \"<reason>\""
                           % (rid, problem, rid)))
    shown_print = fingerprint(req["raw"])
    held = held_refusal(config, req, rid)     # v17.10 (K2)
    if held:
        lib().refuse(held)
    print("\n".join(preview_lines(req, called=label_of(config, rid) if runnumbers.numbers_by_id(config).get(rid) else "",
                                   replaces=replaces_text(config, req["fields"], rid))))
    sys.stdout.flush()
    if not ask("Run it?"):
        lib().refuse("not run: the request stays in the queue")
    code = execute(config, req, path, shown_print)
    ctx.commit = shown_print
    import standing
    if again:
        print(shown(standing.offer(config, req, code)))
    if code == 0:                             # v18.4 (A1.6): a list grows by approval
        said = standing.offer_value(config, req, ask)
        if said:
            print(shown(said))


def run_many(argv, ctx):
    """v17.10 (K3): `factory run <id> --chain` (the request and everything it is after, in order) and `factory run
    --batch <name>` (a batch, in dependency order). Each request is shown and confirmed as `factory run` shows and
    confirms one; it stops at the first that fails, is refused or is not confirmed, and says what ran, what failed and
    what is now held."""
    config = lib().config()
    if argv[0] == "--batch":
        name = argv[1]
        listed = [e for e in entries(config) if e.get("batch") == name and not e["running"]]
        if not listed:
            lib().refuse("no waiting request in batch %s" % shown(name))
        order = dependency_order([e["id"] for e in listed], {e["id"]: e.get("after_ids", []) for e in listed})
        what = "batch %s" % name
    else:
        rid = resolve(config, argv[0])[0]
        order = chain_of(config, rid)
        what = "the chain to %s" % label_of(config, rid)
    ran, stopped, failed = 0, None, False
    for rid in order:
        try:
            run_body([rid], ctx)
        except lib().Refused as refusal:
            stopped = "%s: %s" % (rid, refusal)
            break
        except lib().Failed as failure:       # its check refused it: nothing of it ran
            stopped, failed = "%s: %s" % (rid, failure), True
            break
        ran += 1
        verdict = state_of(config, rid)[1] or ""
        if not verdict.startswith("ran, exit 0"):
            stopped, failed = "%s (%s)" % (rid, verdict), True
            break
    print(shown(closing_line(config, what, ran, len(order), stopped, order)))
    if stopped:                               # review of #31 (item 4): a stop before the end is not a success
        raise (lib().Failed if failed else lib().Refused)("%s stopped before the end, at %s" % (what, shown(stopped)))


def closing_line(config, what, ran, total, stopped, members):
    """v17.10 (K3): "<what>: ran 1 of 3; stopped at <id> (exit 1); now held: run58, run59"."""
    held = []
    for rid in members if config is not None else ():
        p = os.path.join(queue(config), rid + ".md")
        if not os.path.isfile(p):
            continue
        try:
            if held_by(config, parse(config, p)):
                held.append(label_of(config, rid))
        except Invalid:
            continue
    return ("%s: ran %d of %d" % (what, ran, total) + ("; stopped at %s" % stopped if stopped else "") +
            ("; now held: %s" % ", ".join(held) if held else ""))


def execute(config, req, path, shown_print, ran_by=None):
    """Run a request the owner was shown with fingerprint shown_print, as `factory run` and the console both do (v13: one
    way to run a request). The file is read again first and nothing runs if a byte changed. The block runs in the
    ordinary terminal, its output there and in the log; then the named output, the verdict, the move to handled/ and the
    result letter. Refuses (fleetlib.refuse) when the file changed or the run was interrupted. ran_by (v18.4): what runs
    it without the owner (a rerun window, a standing approval), written as the verdict's By: and said in the letter.
    -> the exit code."""
    f, rid = req["fields"], req["id"]
    held = held_refusal(config, req, rid)     # v17.10 (K2): nothing runs before what it is after
    if held:
        lib().refuse(held)
    claimed = claim(config, rid, path)        # one rename: a second run or a denial now finds nothing to take
    try:
        now_raw = read_request(claimed)
    except (Invalid, OSError):
        now_raw = None
    if now_raw is None or fingerprint(now_raw) != shown_print:
        release(config, rid, claimed)
        lib().refuse("%s changed since it was shown (fingerprint %s); nothing ran. Read it again with factory run %s"
                     % (shown(rid), shown_print, shown(rid)))
    owner = getpass.getuser()
    runs_sudo = bool(SUDO_RE.search(req["block"]))
    bash, sudo = shutil.which("bash") or "/bin/bash", shutil.which("sudo") or "/usr/bin/sudo"
    command = [bash, "--noprofile", "--norc", "-e", "-c", req["block"]]
    if f["user"] != owner:
        command = [sudo, "-u", f["user"], "--"] + command
    environment = run_environment(req["block"], f["user"])   # v18.4 (K3): written down in mail/README.md
    log_dir = os.path.join(os.path.dirname(lib().log_path()), "runs")
    os.makedirs(log_dir, mode=0o700, exist_ok=True)
    os.chmod(log_dir, 0o700)
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    log = os.path.join(log_dir, "%s.%s.log" % (rid, stamp))
    descriptor = os.open(log, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    captured = []
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write("run request %s, fingerprint %s, as %s in %s\n--- the block\n%s\n--- output\n"
                     % (rid, shown_print, f["user"], f["cwd"], req["block"]))
        handle.flush()
        if runs_sudo:
            subprocess.run([sudo, "-k"])
        if f.get("kind") == "reinstall":            # v14 (K4): a reinstall proves it makes nothing new, first
            check = command[:-1] + [f["check"]]
            handle.write("--- the check\n%s\n" % f["check"])
            handle.flush()
            try:
                done = subprocess.run(check, cwd=f["cwd"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                      stderr=subprocess.STDOUT, env=environment)
            except KeyboardInterrupt:
                handle.write("--- interrupted\n")
                release(config, rid, claimed)
                lib().refuse("interrupted: the request stays in the queue; nothing of it ran")
            out = done.stdout.decode("utf-8", "replace")
            sys.stdout.write(out)
            handle.write(out + "--- check exit %d\n" % done.returncode)
            if done.returncode != 0:
                handle.close()
                verdict = "not run: its check exited %d" % done.returncode
                dest = close(config, rid, verdict, shown_print, src=claimed, by=ran_by)
                printed = file_result(config, req, verdict, log=log, ran_by=ran_by)
                note_letters(dest, printed)
                for line in printed:
                    print(line)
                raise lib().Failed("%s: its check exited %d, so nothing in the request ran; log %s"
                                   % (shown(rid), done.returncode, log))
        process = None
        try:
            # inside the try: a Ctrl-C while the block starts is an interrupt like any other
            process = subprocess.Popen(command, cwd=f["cwd"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                       stderr=subprocess.STDOUT, env=environment)
            for chunk in iter(lambda: process.stdout.readline(), b""):
                line = chunk.decode("utf-8", "replace")
                sys.stdout.write(line)
                sys.stdout.flush()
                handle.write(line)
                captured.append(line)
            code = process.wait()
        except KeyboardInterrupt:
            if process is not None:
                process.terminate()
            handle.write("--- interrupted\n")
            release(config, rid, claimed)
            lib().refuse("interrupted: the request stays in the queue; what ran so far is in %s" % log)
        handle.write("--- exit %d\n" % code)
    print("exit %d; log %s" % (code, log))
    output = None
    if f.get("output"):
        output = write_output(config, f["output"], "".join(captured))
        print("output written to %s" % output)
    verdict = "ran, exit %d" % code
    met, why = expectation(f["expect"], "".join(captured)) if code == 0 and f.get("expect") else (True, None)
    if not met:
        verdict, code = EXPECT_MISS, 1        # v18.5 (K3): exit 0 without what it was run to show is no clean run
        print(shown("%s: %s" % (EXPECT_MISS, why)))
    dest = close(config, rid, verdict, shown_print, src=claimed, by=ran_by)
    printed = file_result(config, req, verdict, log=log, output=output, ran_by=ran_by)
    note_letters(dest, printed)
    for line in printed:
        print(line)
    return code


def write_output(config, name, text):
    """The named output, in the console's results folder: the folder made if missing and opened without following a link,
    the file created there, new, 0600, without following one either. -> its path."""
    folder = results_dir(config)
    if not os.path.lexists(folder):
        os.makedirs(folder, mode=0o700)
    directory = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        descriptor = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=directory)
    finally:
        os.close(directory)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write(text)
    return os.path.join(folder, name)


AUTO_SETTLE_SECONDS = 10      # a request untouched this long is not being written: only then is it denied on its own


def auto_deny(config, listed=None, now=None):
    """v16.3 (K1): every invalid request in the queue, settled, denied through deny with "invalid: <problem>. <fix>",
    its result letter filed as any denial's, each logged as `factory deny (auto)`. Never a valid request, never one
    being run. Off (runs.auto_deny_invalid = false): nothing. -> [(id, reason)] denied."""
    if not config.runs.get("auto_deny_invalid", True):
        return []
    now = time.time() if now is None else now
    done = []
    for e in entries(config) if listed is None else listed:
        if e["problem"] is None or e["running"] or not e.get("reason"):
            continue
        try:
            if now - os.lstat(e["path"]).st_mtime < AUTO_SETTLE_SECONDS:
                continue
        except OSError:
            continue
        try:
            deny(config, e["id"], e["path"], e["reason"], auto=True)
            status = "ok"
        except lib().Refused as refusal:          # run or denied elsewhere meanwhile
            status = "refused: %s" % refusal
        try:
            lib().log_append("factory deny (auto)", [e["id"], e["reason"]], e["fingerprint"], status)
        except OSError:
            pass
        if status == "ok":
            done.append((e["id"], e["reason"]))
    return done


def deny_body(argv, ctx):
    if len(argv) != 2 or not argv[1].strip():
        lib().refuse('usage: factory deny <number|id> "<reason>"')
    config = lib().config()
    rid, path = resolve(config, argv[0])
    for line in deny(config, rid, path, argv[1]):
        print(line)


def deny(config, rid, path, reason, auto=False):
    """Deny a request with a reason, as `factory deny` and the console both do (v13): the verdict `denied: <reason>`, the
    move to handled/, the letter to the sender. Nothing runs. -> the lines to print."""
    reason = shown(" ".join(reason.split()))
    try:
        mode = os.lstat(path).st_mode
    except FileNotFoundError:
        lib().refuse("%s is already being run or denied; nothing was denied" % shown(rid))
    if not stat.S_ISREG(mode):
        lib().refuse("%s is not a regular file the console can read; nothing was denied" % shown(rid))
    claimed = claim(config, rid, path)        # as execute does: no run can start on it, nor a second denial
    try:
        raw = read_request(claimed)
    except (Invalid, OSError):
        release(config, rid, claimed)
        lib().refuse("%s is not a regular file the console can read; nothing was denied" % shown(rid))
    try:
        req = parse(config, claimed)
    except Invalid:
        req = None
    verdict = "denied: %s" % reason
    dest = close(config, rid, verdict, fingerprint(raw), src=claimed, by="%s (auto)" % config.owner_mailbox if auto else None)
    if req is None:
        named = mailnames.parse(rid + ".md")
        sender = named["sender"] if named else None
        if sender not in config.agents:
            return [shown("the request's sender %s is no agent; no letter filed" % sender)]
        printed = file_result(config, (rid, sender, task_of(config, rid), named["wo"] if named else None), verdict)
    else:
        printed = file_result(config, req, verdict)
    note_letters(dest, printed)
    return printed
