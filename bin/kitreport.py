"""kitreport.py -- v2.0.0 (part 6, K1): what the millwright's kit tells kit development, through the owner's tracker and
without the front desk, which may be what is down. Standard library only.

The kit is public, so a report holds counts, versions, `path:line` and a diff of the kit's own files, and nothing that
names the project or comes from its data. `refusal` says what in a text may not go: what the factory's own scan of
everything that leaves it refuses (bin/outgoing.py), and more, as anybody may read this one: the project's name, its
agents', its repositories', the owner's, the machine's, any address, and any path that is not the kit's. A word the public
kit itself uses names nobody, so it passes.

A report is kept first (<tools_dir>/repair/reports/<key>.json) and sent after, by the kit's worker (`send`), once: bin/tracker.py
posts one notice a key. With no tracker, or one that does not answer, it waits there, and `factory repair status` says so.
"""
import glob
import ipaddress
import json
import os
import re
import socket
import subprocess
import time
import urllib.parse

BIN = os.path.dirname(os.path.abspath(__file__))
# an install runs from its release's code in a temporary folder with no git (fleetkit.py's HANDOVER): the checkout, then, as there
KIT = (os.environ.get("FACTORY_KIT_HANDOVER") and os.environ.get("FACTORY_KIT_CHECKOUT")) or os.path.dirname(BIN)
AGAIN_SECONDS = 600            # a report the tracker did not take is tried again after this long, then twice as long, ...
AGAIN_MOST = 6 * 3600
DATA = (".json", ".jsonl", ".csv", ".tsv", ".md", ".txt", ".toml")
SHORTEST = 3                  # a name shorter than this says nothing by itself

# a string's own escape, whose letter would pass for the start of the word after it: "at\\n10.2.3.4"
ESCAPE = re.compile(r"\\+(?:x[0-9A-Fa-f]{2}|u[0-9A-Fa-f]{4}|[0-7]{1,3}|[abfnrtv])")
HARMLESS = r"(?:localhost|127\.0\.0\.1|(?:[\w-]+\.)*example(?:\.(?:com|org|net))?|[\w.-]*\.invalid)(?![\w-]|\.\w)"

SHAPES = (
    ("an e-mail address", re.compile(r"[\w.+-]+@(?!" + HARMLESS + r")[\w-]+\.[\w.-]+")),
    ("a network address", re.compile(r"\b(?!127\.0\.0\.1\b|0\.0\.0\.0\b)(?:\d{1,3}\.){3}\d{1,3}\b"
                                     r"|://(?!" + HARMLESS + r")\w", re.I)),
    ("a path outside the kit", re.compile(r"(?<![\w.-])/(?:home|Users|mnt|media|srv|Volumes)/[^\s/]|\b[A-Za-z]:\\+(?i:users)\\|\b[A-Z]:\\+[A-Za-z]{2}"
                                          r"|(?<![%\w\\])[a-z]:(?:\\\\+|\\[\w.-]+\\)[\w.-]{2}")),              # not "%s:\nfor" or \d:\d\d
    ("a path outside the kit", re.compile(r"(?<![\\\w])\\\\[A-Za-z0-9][\w.-]{2,}\\[\w$][\w.$-]+"          # \\host\share, and as code writes it: not \\npass\\n
                                          r"|(?<![\\\w])\\{4}[A-Za-z0-9][\w.-]{2,}\\{2}[\w$][\w.$-]+")),
)
# ... and these, but where the public kit itself writes the very same one
UNLESS_THE_KITS = (
    ("a goal's name", re.compile(r"(?<![^\W_])[A-Za-z][A-Za-z0-9]*(?:[-_][A-Za-z0-9]+)*[-_][gG][0-9]+(?![A-Za-z0-9])")),          # as a factory before v2.0.0 names one, which an intake speaks of
    ("a path outside the kit", re.compile(r"(?<!\w)~\w[\w.-]*/[\w./@+-]*|(?<![\w.])/root(?:/[\w./@+-]+|(?![\w-]))")),
    ("a path outside the kit", re.compile(r"(?:(?<=://)|(?<![\w./~$}*<>%)-]))(?:~|/[\w@+-][\w.@+-]*)(?:/[\w.@+-]+)*(?<![.])")),
    ("a path outside the kit", re.compile(r"(?<=[<>])/[\w@+-][\w.@+-]*(?:/[\w.@+-]+)+")),          # after a tag's sign one word says nothing: </div>
    ("a machine's name", re.compile(r"[\w.+-]+@[A-Za-z][\w.-]*\w|(?<![\w./-])(?:[a-z0-9-]+\.)+(?:com|net|org|io|dev|app|cloud|ai|co|us|uk|"
                                    r"de|eu|info|biz|internal|intranet|local|localdomain|lan|corp|home|arpa)(?![\w(-]|\.\w)", re.I)),
)
IPV6 = re.compile(r"(?<![\w:.])[0-9A-Fa-f:]*:[0-9A-Fa-f:]*:[0-9A-Fa-f:.]*")


def own_libraries(config):
    """The project's own libraries in use, built from a space and named as it likes, and those spaces, which the settings may name no more."""
    try:
        import versions
        own = versions.in_use(config)["own"]
    except Exception:
        try:
            own = versions.read_list(versions.list_path(config))["own"]
        except Exception as problem:
            raise CannotTell("the project's list of versions cannot be read (%s)" % type(problem).__name__) from None
    return list(own) + [str(space) for space in own.values()]


def on_the_board(config):
    """(a word, what it names) of the board's own files: agents and repositories the settings may name no more (`factory retire`), and libraries
    asked for, made or not. A file that cannot be read is passed over: it may be the very fault that a report tells."""
    record = os.path.join(glob.escape(config.vault_dir), "Board", "record")
    for path in [p for kind in ("orders", "tasks", "versions") for p in glob.glob(os.path.join(record, kind, "**", "*.json"), recursive=True)]:
        try:
            with open(path, encoding="utf-8") as h:
                item = json.load(h)
            change = item.get("change")
            for name in list(change["libraries"]) if change and change.get("space") else ():
                yield name, "a library of the project's own"
            yield (change or {}).get("space"), "a space's name"
            yield item.get("agent"), "an agent's name"
            yield os.path.basename(str(item.get("repo") or "")), "a repository's name"
            for repo in item.get("repositories") or ():         # a signed version's
                for folder in str(repo["path"]).split("/"):
                    yield folder, "a repository's name"
            yield str((item.get("front") or {}).get("component") or "").strip("[]"), "a repository's name"
        except (OSError, ValueError, AttributeError, KeyError, TypeError):
            continue


HOST = "the address of one of the project's servers"


def in_the_settings(value):
    """Every key and every text of factory.toml, a path's folders each by itself."""
    if isinstance(value, dict):
        for key, inside in value.items():
            yield key
            yield from in_the_settings(inside)
    elif isinstance(value, list):
        for inside in value:
            yield from in_the_settings(inside)
    elif isinstance(value, str):
        yield from (word for word in [value.strip()] + value.split("/") if re.search(r"[^\W\d]", word))


def gone(path):
    """Whether a file is not there any more, or was never named."""
    try:
        os.stat(path or "")
    except (FileNotFoundError, NotADirectoryError, TypeError):
        return True
    except OSError:
        pass
    return False


def another_s(config, add, out):
    """What names another factory of this machine: what is closed to this one is told by it (hooks/reach.py, bin/together.py)."""
    try:
        import reach
        there = reach.others(config)
    except Exception as problem:
        raise CannotTell("the machine's other factories cannot be read (%s)" % type(problem).__name__) from None
    what = "a name of another factory on this machine"
    for slug, entry in there:
        data = reach.settings_of(entry)
        if not data and not gone(entry.get("config")):       # its names are in there: perhaps it can be read by the next time
            raise CannotTell("the settings of another factory on this machine cannot be read")
        prefix, sessions = reach.session_names(slug, data)
        for word in [slug, os.path.basename(os.path.normpath(entry["root"])), prefix] + list(in_the_settings(data)):
            add(word, what)
        for s in sessions:                        # whole: the last word of most is a word of the kit's
            out.setdefault(s.lower(), what)


def names(config):
    """{a word that would name this factory: what it is}."""
    out = {}

    def add(value, what):
        for word in [str(value or "")] + re.split(r"[\W_]+", str(value or "")):
            word = re.sub(r"^[\W_]+|[\W_]+$", "", word)       # a prefix, store_: the word alone is what is looked for, here and in the kit
            if len(word) >= SHORTEST and not word.isdigit():
                out.setdefault(word.lower(), what)

    def folders(d, what):
        """Each folder on the way from the project's own: a path from there needs no / in front to be told by."""
        for word in os.path.relpath(config.at_root(d), config.root).split(os.sep):
            out.setdefault(word.lower(), what)
    types = {a["type"] for a in config.agents.values()}
    add(config.name, "the project's name")
    add(config.slug, "the project's name")
    add(config.mcp.get("name"), "a name the project goes by")         # FLEET, by itself: a word of the kit's
    add(config.monitor.get("title"), "a name the project goes by")
    add(os.path.basename(config.root), "the project's folder")
    add(config.owner, "the owner's name")
    add(config.owner_mailbox, "the owner's name")
    for stem, a in config.agents.items():
        if stem not in types:
            out.setdefault(stem.lower(), "an agent's name")
        for old in [a.get("mailbox")] + list(a.get("aliases") or []):
            add(old, "an agent's name")
        for d in [a["dir"]] + list(a.get("also_dirs") or []):
            folders(d, "a repository's name")
        if a["env"] not in ("", "-", "auto"):
            add(a["env"], "an environment of the project's own")
    for stem, a in config.retired.items():
        folders(a.get("dir") or stem, "a repository's name")
        for old in [stem, a.get("mailbox")] + list(a.get("aliases") or []):
            add(old, "an agent's name")
    add(config.naming["env_prefix"], "the project's name")
    add(config.launcher["session_prefix"], "the project's name")
    for name, s in config.spaces.items():         # v2.0.0 (part 2): a space's name is the project's own, and need not be its folder's
        out.setdefault(name.lower(), "a space's name")
        folders(s["dir"], "a space's name")
    for at in [urllib.parse.urlsplit(str(config.tracker.get("url") or "")).hostname, config.monitor.get("public_host")] + list(
            config.mcp.get("public_hosts") or ()):
        at = re.sub(r":(?:\d+|\*)$", "", str(at or "")).lower()
        if re.search(r"(?:^|\.)[a-z][\w-]*$", at):          # an address in numbers is one of SHAPES
            for host in (at, at.split(".", 1)[1]) if at.count(".") > 1 else (at,):         # and its domain, whatever it ends in
                out.setdefault(host, HOST)
    for name in own_libraries(config):
        out.setdefault(name.lower(), "a library of the project's own")
    for name, what in on_the_board(config):       # whole: a word of one, "export", says nothing by itself
        out.setdefault(str(name or "").lower(), what)
    frozen = os.path.join(config.correspondence, config.layout["frozen"])
    for box in os.listdir(frozen) if os.path.isdir(frozen) else ():      # of the agents retired
        out.setdefault(box.lower(), "an agent's name")
    try:
        import spaces
        for repo, _ in spaces.unlisted(config):       # the settings name none of these
            out.setdefault(os.path.basename(repo).lower(), "a repository's name")
    except Exception as problem:
        raise CannotTell("the repositories no space names cannot be looked up (%s)" % type(problem).__name__) from None
    try:
        import fleetkit
        for repo, _ in fleetkit.crew_repositories(config):
            out.setdefault(os.path.basename(repo).lower(), "a repository's name")
    except Exception:
        pass                                      # the settings name them above; a folder not there holds no more
    another_s(config, add, out)
    for word in in_the_settings(config.raw):      # whatever else is written there: a title, a folder served, what the tracker is asked with
        add(word, "a word of the project's settings")
    for word, what in ((os.path.basename(os.path.expanduser("~")), "a person's name"), (socket.gethostname(), "the machine's name")):
        out.setdefault(word.split(".")[0].lower(), what)
    return {w: what for w, what in out.items() if len(w) >= SHORTEST}


def inside_another(word, longer):
    """Of the text's words, in small letters, those that hold this one and more: PeltsImport, peltsdb."""
    word = re.sub(r"[\W_]+", "", word)
    return {w for w in longer if word in w and word != w}


class CannotTell(Exception):
    """The text could not be judged now: it does not go, and is judged again later."""


def says_it(word, text, exactly=False):
    """Whether the text names it, its words parted by whatever sign, or by none; exactly: as it is written."""
    parts = [re.escape(word)] if exactly else [re.escape(x) for x in re.split(r"[\s._-]+", word) if x]
    return bool(parts) and re.search(r"(?<![A-Za-z0-9])%s(?![A-Za-z0-9])" % r"[\s._-]*".join(parts), text, re.I) is not None


def ipv6(line):
    for m in IPV6.finditer(line):
        word = m.group(0).rstrip(".:")
        if re.search(r"[0-9A-Fa-f]{3}", word):    # a slice, [1::2], reads as one too
            try:
                ipaddress.IPv6Address(word)
                return True
            except ValueError:
                pass
    return False


def of_the_kit(word, kit=KIT):
    """Whether the release's own files, which are public, use the word already. Not the installed files, which a repair may
    have changed. Raises CannotTell when git cannot say."""
    r = subprocess.run(["git", "-C", kit, "grep", "-qwiF", "-e", word, "HEAD"], capture_output=True)
    if r.returncode not in (0, 1):
        raise CannotTell("git cannot say what the release holds")
    return r.returncode == 0


def release_text(rel, kit=KIT):
    """A file of the installed release's, as the release has it; "" when it has none or git cannot say."""
    r = subprocess.run(["git", "-C", kit, "show", "HEAD:" + rel], capture_output=True)
    return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else ""


def not_the_kits(lines, kit=KIT):
    """The lines, each line of a diff that the release's own file holds emptied, and the others without the diff's sign."""
    out, own, inside = [], (), False
    for ln in lines:
        named = re.match(r"^--- a/(\S+)$", ln.split("\t")[0])         # diff -u puts the time after a tab
        if named:
            own = set(release_text(named.group(1), kit).split("\n"))
        section = re.match(r"^@@ [-+,\d ]+ @@ ?(.*)$", ln)
        inside = bool(section) or inside and ln[:1] in ("+", "-", " ", "\\") and not named
        if section:                               # git's own words after the second @@: the start of a line above
            ln = "" if any(o.startswith(section.group(1)) for o in own) else section.group(1)
        elif ln[:1] in (" ", "-") and ln[1:] in own:
            ln = ""
        elif inside:
            ln = ln[1:]
        out.append(ln)
    return out


def no_code(lines, said):
    """What is said, without the lines of code in a diff's hunks, where arguments part by commas. A line there with none of code's own signs, as in a
    test's long string, may be somebody's data, and so may any in a file of DATA."""
    out, code = [], False
    for ln, words in zip(lines, said):
        if ln.startswith("+++ "):
            code = not ln.split("\t")[0].rstrip().endswith(DATA)         # diff -u puts the time after a tab
        elif code and ln[:1] not in ("+", "-", " ", "@", "\\", ""):       # past the diff
            code = False
        out.append("" if code and re.search(r"[()\[\]{}=]|,\s*$", words) else words)
    return out


def refusal(config, text, kit=KIT):
    """None when the text may go to the public kit; else one line saying what kind of thing is in it, and its line. The
    thing itself is said only where it is a name, which the writer needs to find it. In a diff, a line that stands in the
    release's own file, which is public, is not judged; any other is, whatever the diff says it is. Raises CannotTell."""
    if subprocess.run(["git", "-C", kit, "cat-file", "-e", "HEAD^{commit}"], capture_output=True).returncode:
        raise CannotTell("git cannot say what the release holds")
    lines = not_the_kits(text.split("\n"), kit)
    try:
        import closing
        import names as shapes                    # hooks/names.py: beside closing's, on its path
    except Exception as problem:                  # a fault in what it reads is the very one that is to be told
        raise CannotTell("the kit's own shapes of a secret cannot be loaded (%s)" % type(problem).__name__)
    try:
        import outgoing
    except Exception as problem:
        raise CannotTell("the factory's own scan of what leaves it cannot be loaded (%s)" % type(problem).__name__)
    # each line as it stands, and once more with its strings' escapes read as the signs between words that they are
    twice = [(n, form) for n, line in enumerate(lines, 1) for form in dict.fromkeys((line, ESCAPE.sub(" ", line)))]
    said = "\n".join(form for _, form in twice)
    if closing.SECRET_RE.search(said):
        return "it holds what looks like a password, a key or a token"
    try:
        why = outgoing.refusal(config, said, code=True)
    except Exception as problem:
        raise CannotTell("the factory's own scan of what leaves it failed (%s)" % type(problem).__name__)
    if isinstance(why, outgoing.Unread):          # perhaps not by the next time
        raise CannotTell(why)
    if why:
        return why
    if outgoing.rows("\n".join(no_code(text.split("\n"), lines))):
        return "it holds rows of data"
    for n, line in twice:
        for what, shape in SHAPES:
            if shape.search(line):
                return "line %d holds %s" % (n, what)
        if ipv6(line):
            return "line %d holds a network address" % n
        for what, shape in UNLESS_THE_KITS:
            for m in shape.finditer(line):
                if m.group(0) != "~" and not of_the_kit(m.group(0), kit):
                    return "line %d holds %s" % (n, what)
        for name in shapes.labelled(line):
            if not of_the_kit(name, kit):
                return "line %d holds the project's own name for a part of its work, %r" % (n, name)
    words = {w.lower() for w in re.findall(r"[^\W_]+", said)}
    known = sorted(names(config).items(), key=lambda known: (-len(known[0]), known))         # the whole name before one word of it
    for word, what in known:
        if says_it(word, said, what == HOST) and not of_the_kit(word, kit):
            return "it holds %s, %r" % (what, word)
    for word, what in known:
        own = what == "the project's name"        # another's is looked for in a longer word where the kit has no such word itself
        longer = inside_another(word, words) if own or what != HOST and len(word) > SHORTEST else ()
        longer = sorted(w for w in longer if not of_the_kit(w, kit)) if longer and (own or not of_the_kit(word, kit)) else ()
        if longer:
            return "it holds %s, in %r" % (what, longer[0])
    return None


def refusal_now(config, text, kit=KIT):
    """refusal, for the writer who can still reword it. None too while it cannot be told: the report is judged again as it
    goes, and what it reports waits for no scan."""
    try:
        return refusal(config, text, kit)
    except CannotTell:
        return None


# ---------------------------------------------------------------- the texts

def head(config, fault):
    return ["- **Fault:** %s" % fault, "- **Release:** %s" % getattr(config, "kit_release", None)]


def diff_block(diff):
    fence = "```"
    while fence in diff:
        fence += "`"
    return ["", "The diff, verbatim:", "", fence + "diff", diff.rstrip("\n"), fence]


def places_of(diff):
    """`path:line` of each place a diff changes, in the release's own lines."""
    import repair
    out = []
    for a, b, changes in repair.parse(diff):
        if changes and not repair.is_test(b or a):
            out.append("%s:%d" % (b or a, max(1, changes[0][0])))
    return out


def repair_text(config, p):
    return "\n".join(head(config, p["fault"]) + [
        "- **At:** %s" % ", ".join(places_of(p["diff_text"])),
        "- **Digest:** %s" % p["digest"],
        "- **Tests:** %s; without the fix exit %s, with it exit %s, the suites of what it touches exit %s" % (
            ", ".join(p["tests"]), p["before"]["exit"], p["after"]["exit"], (p.get("suites") or {}).get("exit")),
        "- **Second reader:** nothing wrong found",
        "- **Seen after:** %s" % p.get("seen")] + diff_block(p["diff_text"]))


def fault_text(config, fault, places, diff):
    return "\n".join(head(config, fault) + ["- **At:** %s" % ", ".join(places),
                                            "- **Repaired:** no: no repair may touch it"] + (diff_block(diff) if diff else []))


def restart_text(config, target, why, went):
    """target: an agent's type, never its name; monitor, watcher or factory."""
    return "\n".join(head(config, why) + ["- **Restarted:** %s" % target, "- **After it:** %s" % went])


# ---------------------------------------------------------------- kept, then sent

def folder(config):
    import repair
    return os.path.join(repair.folder(config), "reports")


def kept(config):
    """Every report there is, oldest first."""
    out = []
    try:
        names_ = sorted(n for n in os.listdir(folder(config)) if n.endswith(".json") and not n.startswith("."))
    except OSError:
        return []
    for n in names_:
        try:
            with open(os.path.join(folder(config), n), encoding="utf-8") as h:
                r = json.load(h)
            if isinstance(r, dict) and r.get("key"):
                out.append(r)
        except (OSError, ValueError):
            continue
    return sorted(out, key=lambda r: r.get("at") or 0)


def put(config, key, title, text, now=None):
    """Keep a report to be sent, once a key. A text that may not go is kept from going, and says why."""
    import repair
    path = os.path.join(folder(config), key + ".json")
    if os.path.exists(path):
        return
    try:
        why = refusal(config, title + "\n" + text)
        state = "held" if why else "waiting"
    except CannotTell as problem:                 # judged again as it goes
        why, state = str(problem), "waiting"
    repair.write_json(path, {"key": key, "title": title[:200], "text": text, "at": time.time() if now is None else now,
                             "state": state, "why": why})


def lost(config, key):
    try:
        import tracker
        return tracker.lost(config, key)
    except Exception:
        return False


def send(config, now=None, notice=None):
    """The reports waiting, to the tracker. Called by the worker, never inside a watcher's turn: a tracker may take a minute
    to answer. -> lines."""
    import repair
    now = time.time() if now is None else now
    if notice is None:
        try:
            import tracker
            notice = tracker.notice
        except (ImportError, AttributeError):
            return []                             # v2.0.0's part 5 brings it: the reports wait
    out = []
    for r in due(config, now):
        unsure = why = None
        try:
            why = refusal(config, r["title"] + "\n" + r["text"])      # judged again: the scan may know more than when it was kept
        except CannotTell as problem:
            unsure = str(problem)
        if why:
            r.update(state="held", why=why)
            repair.write_json(os.path.join(folder(config), r["key"] + ".json"), r)
            out.append("the report %s is kept back: %s" % (r["key"], why))
            continue
        r["tries"] = (r.get("tries") or 0) + 1
        r["why"] = unsure
        try:
            took = not unsure and notice(config, r["key"], r["title"], r["text"], to="kit") is True
        except Exception as problem:
            took, r["why"] = False, type(problem).__name__
        if not took and not unsure and lost(config, r["key"]):
            r["why"] = "it was sent, and no answer came: it may be there already"
        r.update({"state": "sent", "sent_at": now, "why": None} if took else {"next": now + min(
            AGAIN_MOST, AGAIN_SECONDS * 2 ** min(r["tries"] - 1, 10))})
        repair.write_json(os.path.join(folder(config), r["key"] + ".json"), r)
        out.append("the report %s %s" % (r["key"], "went to kit development" if took else "waits: " + (r["why"] or "the tracker did not take it")))
    return out


def due(config, now=None):
    now = time.time() if now is None else now
    return [r for r in kept(config) if r.get("state") == "waiting" and (r.get("next") or 0) <= now]


def status_lines(config):
    left = [r for r in kept(config) if r.get("state") != "sent"]
    waits = ["%s (%s)" % (r["key"], r.get("why") or "for the tracker") for r in left if r.get("state") == "waiting"]
    return (["reports to kit development that wait: %s" % ", ".join(waits)] if waits else []) + [
        "the report %s does not go to kit development: %s" % (r["key"], r.get("why")) for r in left if r.get("state") == "held"]
