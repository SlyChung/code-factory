"""fleetruns.py -- the run console: `factory runs`, `factory run <id>` and `factory deny <id> "<reason>"` (CO-09).

A trade or the inspector that needs a command it may not run (an install, CI, anything as root, a test that needs real
data) files a run request: one new file in the queue, <mail folder>/<layout.runs>/, named as a letter is
(hooks/mailnames.py), and never edited after. The owner reads it here and runs it or denies it. Nothing is ever typed
into a terminal for anyone, and what runs is exactly what the owner read.

A request is front matter and one command block, nothing else:

    ---
    task: clock-t2                  the board's task (the name carries it too)
    wo: 7                           the work order, or none (the name carries it when there is one)
    from: builders                  the sender: a trade or the inspector, and the name's sender
    purpose: one line: why
    cwd: /an/absolute/folder        one folder
    user: root                      one user; root and any other user than the owner's go through sudo
    changes: what it changes on the machine
    undo: how to undo it, or none
    output: /a/file/in/the/factory  optional: where the output is written too, a new file inside the factory
    notify: inspector               optional: an agent that gets the result letter too
    ---

    ```sh
    the lines that run, with bash -e: it stops at the first line that fails
    ```

`factory runs` lists the queue. `factory run <id>` refuses a request that is not exactly this shape; otherwise it shows the
file verbatim, every character that is not plain printable ASCII written out by its code point, with the file's
fingerprint, and asks. Before running it reads the file again and refuses if a byte changed. The output goes to the
terminal and to <run log folder>/runs/<id>.log; the result letter to the sender (and notify) carries the exit code and
the log's path, never the output, which may hold data. The request moves to the queue's handled/ unchanged, with its
verdict beside it as <id>.verdict.md. `factory deny` does the same with `denied: <reason>` and runs nothing.
"""
import datetime
import getpass
import hashlib
import os
import re
import subprocess
import sys
import unicodedata

BIN = os.path.dirname(os.path.abspath(__file__))

FIELDS = ("task", "wo", "from", "purpose", "cwd", "user", "changes", "undo")
OPTIONAL = ("output", "notify", "id")
USER_RE = re.compile(r"[a-z_][a-z0-9_-]{0,31}")
FENCE_RE = re.compile(r"^(```|~~~)[A-Za-z0-9_+-]*$")
SENDER_TYPES = ("trade", "inspector")


def lib():
    import fleetlib
    return fleetlib


class Invalid(Exception):
    """The request is not a run request the console will run."""


# ---------------------------------------------------------------- the queue

def queue(config):
    return os.path.join(config.correspondence, config.layout["runs"])


def path_of(config, rid):
    if not rid or "/" in rid or "\0" in rid or rid.startswith("."):
        lib().refuse("%r is not a run request's id (its file name without .md)" % rid)
    path = os.path.join(queue(config), rid + ".md")
    if not os.path.isfile(path):
        lib().refuse("no run request %s in %s" % (rid, queue(config)))
    return path


def parse(config, path):
    """-> the request's fields and its command block. Raises Invalid with the reason."""
    import mailnames
    name = os.path.basename(path)
    named = mailnames.parse(name)
    if named is None:
        raise Invalid("%s is not a run request's name (<date>-<sender>-<task>[-wo-<n>]-<slug>.md)" % name)
    with open(path, "rb") as handle:
        raw = handle.read()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise Invalid("the file is not UTF-8 text")
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        raise Invalid("it does not open with front matter (---)")
    try:
        close = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        raise Invalid("its front matter is never closed (---)")
    fields = {}
    for line in lines[1:close]:
        if not line.strip():
            continue
        key, sep, value = line.partition(":")
        key, value = key.strip(), value.strip()
        if not sep or not key:
            raise Invalid("front-matter line %r is not `key: value`" % line)
        if key not in FIELDS + OPTIONAL:
            raise Invalid("unknown field %s" % key)
        if key in fields:
            raise Invalid("more than one %s: one request has one of each; a second one is a second request" % key)
        fields[key] = value
    missing = [f for f in FIELDS if not fields.get(f)]
    if missing:
        raise Invalid("missing %s" % ", ".join(missing))
    body = [l for l in lines[close + 1:]]
    while body and not body[0].strip():
        body.pop(0)
    while body and not body[-1].strip():
        body.pop()
    if len(body) < 2 or not FENCE_RE.match(body[0].strip()) or body[-1].strip() != body[0].strip()[:3]:
        raise Invalid("the body must be one command block and nothing else")
    inner = body[1:-1]
    if any(FENCE_RE.match(l.strip()) for l in inner):
        raise Invalid("the body must be one command block and nothing else")
    block = "\n".join(inner).strip("\n")
    if not block.strip():
        raise Invalid("the command block is empty")
    # the name and the fields say the same
    if fields["from"] != named["sender"]:
        raise Invalid("from: %s, but the name's sender is %s" % (fields["from"], named["sender"]))
    sender = config.agents.get(fields["from"])
    if sender is None or sender["type"] not in SENDER_TYPES:
        raise Invalid("from: %s: only trades and the inspector file run requests" % fields["from"])
    if fields["task"] != named["task"]:
        raise Invalid("task: %s, but the name carries %s" % (fields["task"], named["task"]))
    wo = None if fields["wo"] == "none" else fields["wo"]
    if wo is not None and not re.fullmatch(r"[1-9][0-9]*", wo):
        raise Invalid("wo: %s is not a work-order number or none" % fields["wo"])
    if (int(wo) if wo else None) != named["wo"]:
        raise Invalid("wo: %s, but the name carries %s" % (fields["wo"], "wo-%d" % named["wo"] if named["wo"] else "none"))
    if fields.get("id") not in (None, name[:-3]):
        raise Invalid("id: %s is not the file's name" % fields["id"])
    if not os.path.isabs(fields["cwd"]) or "," in fields["cwd"]:
        raise Invalid("cwd: %s: a request runs in one absolute cwd" % fields["cwd"])
    if not os.path.isdir(fields["cwd"]):
        raise Invalid("cwd: %s is not a folder" % fields["cwd"])
    if not USER_RE.fullmatch(fields["user"]):
        raise Invalid("user: %s: a request runs as one user" % fields["user"])
    if "output" in fields:
        out = os.path.realpath(fields["output"]) if os.path.isabs(fields["output"]) else None
        if out is None or not (out == config.root or out.startswith(config.root.rstrip(os.sep) + os.sep)):
            raise Invalid("output: %s must be an absolute path inside the factory (%s)" % (fields["output"], config.root))
        if os.path.lexists(out):
            raise Invalid("output: %s already exists; the console never overwrites" % fields["output"])
        if not os.path.isdir(os.path.dirname(out)):
            raise Invalid("output: %s: its folder does not exist" % fields["output"])
    if "notify" in fields and fields["notify"] not in config.agents:
        raise Invalid("notify: %s is not an agent" % fields["notify"])
    return {"fields": fields, "block": block, "named": named, "raw": raw, "id": name[:-3]}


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

def file_result(config, req_or_sender, verdict, log=None, output=None):
    """The result letter to the sender (and to notify), poked with its path only. -> the lines to print."""
    import fleetagent
    import mailnames
    if isinstance(req_or_sender, dict):
        fields, named, rid = req_or_sender["fields"], req_or_sender["named"], req_or_sender["id"]
        to = [fields["from"]] + ([fields["notify"]] if fields.get("notify") and fields["notify"] != fields["from"] else [])
        task, wo, about = fields["task"], named["wo"], "run " + named["slug"]
    else:
        rid, to, task, wo = req_or_sender
        to, about = [to], "run request"
    today = datetime.date.today().isoformat()
    lines = ["**Request:** `%s`" % os.path.join(queue(config), config.layout["handled"], rid + ".md"),
             "**Verdict:** %s" % verdict]
    if log:
        lines.append("**Log:** `%s`" % log)
    if output:
        lines.append("**Output:** `%s`" % output)
    lines.append("")
    lines.append("The output is in the log, not in this letter: a letter carries no output, which may hold data. "
                 "Tell the orchestrator the hold has cleared.")
    printed = []
    for stem in to:
        box = os.path.join(config.correspondence, stem)
        os.makedirs(box, exist_ok=True)
        path = os.path.join(box, mailnames.build(today, config.owner_mailbox, about, task=task, wo=wo))
        header = ["**From:** %s" % config.owner_mailbox, "**To:** %s" % stem, "**Date:** %s" % today,
                  "**Subject:** run request %s: %s" % (rid, verdict.split("\n")[0][:120]),
                  "**Asking for:** awareness, no action"] + (["**Task:** %s" % task] if task else [])
        with open(path, "x", encoding="utf-8") as handle:
            handle.write("\n".join(header) + "\n\n" + "\n".join(lines) + "\n")
        printed.append("letter %s" % path)
        printed.append(fleetagent.poke(config, stem, None, path))
    return printed


def close(config, rid, verdict, print_fingerprint):
    """Move the request to the queue's handled/, unchanged, with <id>.verdict.md beside it."""
    handled = os.path.join(queue(config), config.layout["handled"])
    os.makedirs(handled, exist_ok=True)
    dest = os.path.join(handled, rid + ".md")
    if os.path.lexists(dest):
        raise lib().Failed("%s already exists; the request is left in the queue" % dest)
    os.rename(os.path.join(queue(config), rid + ".md"), dest)
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with open(os.path.join(handled, rid + ".verdict.md"), "x", encoding="utf-8") as handle:
        handle.write("**Verdict:** %s\n**When:** %s\n**By:** %s\n**Fingerprint:** %s\n"
                     % (verdict, stamp, config.owner_mailbox, print_fingerprint or "-"))
    return dest


# ---------------------------------------------------------------- the commands

def runs_body(argv, ctx):
    if argv:
        lib().refuse("usage: factory runs")
    config = lib().config()
    folder = queue(config)
    names = sorted(n for n in os.listdir(folder) if n.endswith(".md")) if os.path.isdir(folder) else []
    if not names:
        print("no run requests in %s" % folder)
        return
    for name in names:
        try:
            req = parse(config, os.path.join(folder, name))
        except Invalid as problem:
            print("%s  invalid: %s" % (name[:-3], problem))
            continue
        f = req["fields"]
        print("%s  %-14s %-12s %-4s %s" % (req["id"], f["task"], f["from"], "ROOT" if f["user"] == "root" else "", f["purpose"]))


def ask(question):
    try:
        answer = input(question + " [y/N] ")
    except EOFError:
        print()
        lib().refuse("no answer (run it in a terminal)")
    return answer.strip().lower() in ("y", "yes")


def run_body(argv, ctx):
    if len(argv) != 1:
        lib().refuse("usage: factory run <id>")
    config = lib().config()
    rid = argv[0]
    path = path_of(config, rid)
    try:
        req = parse(config, path)
    except Invalid as problem:
        lib().refuse("%s is not a request the console runs: %s. Deny it with a reason: factory deny %s \"<reason>\""
                     % (rid, problem, rid))
    f, shown_print = req["fields"], fingerprint(req["raw"])
    text, odd = visible(req["raw"].decode("utf-8"))
    print("run request %s, fingerprint %s\n" % (rid, shown_print))
    print(text.rstrip("\n"))
    print()
    if odd:
        print("WARNING: %d characters that are not plain printable ASCII, written out above by code point." % odd)
    print("It runs as %s in %s, with bash -e: it stops at the first line that fails.%s" % (
        f["user"], f["cwd"], " Root asks for your password here." if f["user"] == "root" else ""))
    sys.stdout.flush()
    if not ask("Run it?"):
        lib().refuse("not run: the request stays in the queue")
    with open(path, "rb") as handle:
        if fingerprint(handle.read()) != shown_print:
            lib().refuse("%s changed since it was shown (fingerprint %s); nothing ran. Read it again with factory run %s"
                         % (rid, shown_print, rid))
    owner = getpass.getuser()
    command = ["bash", "--noprofile", "--norc", "-e", "-c", req["block"]]
    if f["user"] != owner:
        command = ["sudo", "-u", f["user"], "--"] + command
    log_dir = os.path.join(os.path.dirname(lib().log_path()), "runs")
    os.makedirs(log_dir, exist_ok=True)
    log = os.path.join(log_dir, rid + ".log")
    with open(log, "x", encoding="utf-8") as handle:
        handle.write("run request %s, fingerprint %s, as %s in %s\n--- the block\n%s\n--- output\n"
                     % (rid, shown_print, f["user"], f["cwd"], req["block"]))
    captured = []
    with open(log, "a", encoding="utf-8") as handle:
        process = subprocess.Popen(command, cwd=f["cwd"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        for chunk in iter(lambda: process.stdout.readline(), b""):
            line = chunk.decode("utf-8", "replace")
            sys.stdout.write(line)
            sys.stdout.flush()
            handle.write(line)
            captured.append(line)
        code = process.wait()
        handle.write("--- exit %d\n" % code)
    print("exit %d; log %s" % (code, log))
    output = f.get("output")
    if output:
        with open(output, "x", encoding="utf-8") as handle:
            handle.write("".join(captured))
        print("output written to %s" % output)
    verdict = "ran, exit %d" % code
    close(config, rid, verdict, shown_print)
    for line in file_result(config, req, verdict, log=log, output=output):
        print(line)
    ctx.commit = shown_print


def deny_body(argv, ctx):
    if len(argv) != 2 or not argv[1].strip():
        lib().refuse('usage: factory deny <id> "<reason>"')
    config = lib().config()
    rid, reason = argv[0], " ".join(argv[1].split())
    path = path_of(config, rid)
    with open(path, "rb") as handle:
        raw = handle.read()
    try:
        req = parse(config, path)
    except Invalid:
        req = None
    verdict = "denied: %s" % reason
    close(config, rid, verdict, fingerprint(raw))
    if req is None:
        import mailnames
        named = mailnames.parse(rid + ".md")
        sender = named["sender"] if named else None
        if sender not in config.agents:
            print("the request's sender %s is no agent; no letter filed" % sender)
            return
        lines = file_result(config, (rid, sender, named["task"] if named else None, named["wo"] if named else None), verdict)
    else:
        lines = file_result(config, req, verdict)
    for line in lines:
        print(line)
