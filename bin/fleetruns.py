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
    output: clock-t2-results.txt    optional: a file name; the output is written there too, in <queue>/results/
    notify: inspector               optional: an agent that gets the result letter too
    ---

    ```sh
    the lines that run, with bash -e: it stops at the first line that fails
    ```

`factory runs` lists the queue. `factory run <id>` refuses a request that is not exactly this shape; otherwise it shows the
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
import hashlib
import os
import re
import shutil
import stat
import subprocess
import sys
import unicodedata

BIN = os.path.dirname(os.path.abspath(__file__))

FIELDS = ("task", "wo", "from", "purpose", "cwd", "user", "changes", "undo")
OPTIONAL = ("output", "notify", "id")
USER_RE = re.compile(r"[a-z_][a-z0-9_-]{0,31}")
FENCE_RE = re.compile(r"^(```|~~~)[A-Za-z0-9_+-]*$")
OUTPUT_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}")
RUN_PATH = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
SUDO_RE = re.compile(r"(^|[\s;&|(`$])sudo(\s|$)")
SENDER_TYPES = ("trade", "inspector")


def lib():
    import fleetlib
    return fleetlib


class Invalid(Exception):
    """The request is not a run request the console will run."""


# ---------------------------------------------------------------- the queue

def queue(config):
    return os.path.join(config.correspondence, config.layout["runs"])


def results_dir(config):
    """The console's own folder for named output: in the queue, where no agent writes (the fence's RUNS rule)."""
    return os.path.join(queue(config), "results")


def shown(text):
    """A field as the console prints or mails it: every character that is not plain printable ASCII written out."""
    return visible(str(text))[0]


def path_of(config, rid):
    if not rid or "/" in rid or "\0" in rid or rid.startswith("."):
        lib().refuse("%r is not a run request's id (its file name without .md)" % rid)
    path = os.path.join(queue(config), rid + ".md")
    if not os.path.isfile(path):
        lib().refuse("no run request %s in %s" % (rid, queue(config)))
    return path


MAX_REQUEST = 64 * 1024        # a request is a few hundred bytes; anything past this is refused unread (the review of #2)


def read_request(path):
    """A request file's bytes. Opened without following a link and without waiting, and only a regular file is read:
    a FIFO swapped in for a request would otherwise hold the console, or the monitor's poll, for good (review of #2).
    Raises Invalid for anything that is not a regular file, OSError when it cannot be opened."""
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise Invalid("%s is not a regular file" % os.path.basename(path))
        if st.st_size > MAX_REQUEST:
            raise Invalid("%s is larger than 64 KiB; a request is one short block" % os.path.basename(path))
        chunks, total = [], 0
        while total <= MAX_REQUEST:
            b = os.read(fd, 65536)
            if not b:
                break
            chunks.append(b)
            total += len(b)
        if total > MAX_REQUEST:      # it grew while being read
            raise Invalid("%s is larger than 64 KiB; a request is one short block" % os.path.basename(path))
        return b"".join(chunks)
    finally:
        os.close(fd)


def parse(config, path):
    """-> the request's fields and its command block. Raises Invalid with the reason."""
    import mailnames
    name = os.path.basename(path)
    named = mailnames.parse(name)
    if named is None:
        raise Invalid("%s is not a run request's name (<date>-<sender>-<task>[-wo-<n>]-<slug>.md)" % name)
    try:
        raw = read_request(path)
    except OSError:
        raise Invalid("%s cannot be read as a file" % name)
    if b"\0" in raw:
        raise Invalid("the file holds a NUL byte")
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
        if not OUTPUT_RE.fullmatch(fields["output"]):
            raise Invalid("output: %s must be a file name (letters, digits, . _ -): the console writes it in %s"
                          % (fields["output"], results_dir(config)))
        if os.path.lexists(os.path.join(results_dir(config), fields["output"])):
            raise Invalid("output: %s already exists in %s; the console never overwrites" % (fields["output"], results_dir(config)))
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
    lines = ["**Request:** `%s`" % shown(os.path.join(queue(config), config.layout["handled"], rid + ".md")),
             "**Verdict:** %s" % shown(verdict)]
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
        name = mailnames.build(today, config.owner_mailbox, about, task=task, wo=wo)
        path, n = os.path.join(box, name), 2
        while os.path.lexists(path):
            path, n = os.path.join(box, name[:-3] + "-%d.md" % n), n + 1
        header = ["**From:** %s" % config.owner_mailbox, "**To:** %s" % stem, "**Date:** %s" % today,
                  "**Subject:** run request %s: %s" % (shown(rid), shown(verdict.split("\n")[0][:120])),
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
    base, n = rid, 2
    while os.path.lexists(os.path.join(handled, base + ".md")) or os.path.lexists(os.path.join(handled, base + ".verdict.md")):
        base, n = "%s-%d" % (rid, n), n + 1
    dest = os.path.join(handled, base + ".md")
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with open(os.path.join(handled, base + ".verdict.md"), "x", encoding="utf-8") as handle:
        handle.write("**Verdict:** %s\n**When:** %s\n**By:** %s\n**Fingerprint:** %s\n"
                     % (shown(verdict), stamp, config.owner_mailbox, print_fingerprint or "-"))
    os.rename(os.path.join(queue(config), rid + ".md"), dest)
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
            print(shown("%s  invalid: %s" % (name[:-3], problem)))
            continue
        f = req["fields"]
        print(shown("%s  %-14s %-12s %-4s %s" % (req["id"], f["task"], f["from"], "ROOT" if f["user"] == "root" else "",
                                                f["purpose"])))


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
        lib().refuse(shown("%s is not a request the console runs: %s. Deny it with a reason: factory deny %s \"<reason>\""
                           % (rid, problem, rid)))
    f, shown_print = req["fields"], fingerprint(req["raw"])
    text, odd = visible(req["raw"].decode("utf-8"))
    print("run request %s, fingerprint %s\n" % (rid, shown_print))
    print(text.rstrip("\n"))
    print()
    if odd:
        print("WARNING: %d characters that are not plain printable ASCII, written out above by code point." % odd)
    owner = getpass.getuser()
    print(shown("It runs as %s in %s, with bash -e: it stops at the first line that fails; a bare environment, stdin "
                "from /dev/null.%s" % ("you (%s)" % owner if f["user"] == owner else f["user"], f["cwd"],
                                       " Root asks for your password here." if f["user"] == "root" else "")))
    runs_sudo = bool(SUDO_RE.search(req["block"]))
    if runs_sudo:
        print("WARNING: the block runs sudo itself. Your cached sudo login is dropped first (sudo -k), so it asks.")
    sys.stdout.flush()
    if not ask("Run it?"):
        lib().refuse("not run: the request stays in the queue")
    try:
        now_raw = read_request(path)
    except (Invalid, OSError):
        now_raw = None
    if now_raw is None or fingerprint(now_raw) != shown_print:
        lib().refuse("%s changed since it was shown (fingerprint %s); nothing ran. Read it again with factory run %s"
                     % (shown(rid), shown_print, shown(rid)))
    bash, sudo = shutil.which("bash") or "/bin/bash", shutil.which("sudo") or "/usr/bin/sudo"
    command = [bash, "--noprofile", "--norc", "-e", "-c", req["block"]]
    if f["user"] != owner:
        command = [sudo, "-u", f["user"], "--"] + command
    environment = {"PATH": RUN_PATH, "HOME": os.path.expanduser("~"), "USER": owner, "LOGNAME": owner, "LANG": "C.UTF-8"}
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
            lib().refuse("interrupted: the request stays in the queue; what ran so far is in %s" % log)
        handle.write("--- exit %d\n" % code)
    print("exit %d; log %s" % (code, log))
    output = None
    if f.get("output"):
        output = write_output(config, f["output"], "".join(captured))
        print("output written to %s" % output)
    verdict = "ran, exit %d" % code
    close(config, rid, verdict, shown_print)
    for line in file_result(config, req, verdict, log=log, output=output):
        print(line)
    ctx.commit = shown_print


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


def deny_body(argv, ctx):
    if len(argv) != 2 or not argv[1].strip():
        lib().refuse('usage: factory deny <id> "<reason>"')
    config = lib().config()
    rid, reason = argv[0], shown(" ".join(argv[1].split()))
    path = path_of(config, rid)
    try:
        raw = read_request(path)
    except (Invalid, OSError):
        lib().refuse("%s is not a regular file the console can read; nothing was denied" % shown(rid))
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
            print(shown("the request's sender %s is no agent; no letter filed" % sender))
            return
        lines = file_result(config, (rid, sender, named["task"] if named else None, named["wo"] if named else None), verdict)
    else:
        lines = file_result(config, req, verdict)
    for line in lines:
        print(line)
