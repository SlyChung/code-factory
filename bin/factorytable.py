"""factorytable.py -- v17.7: `factory table make | install | check`, a spec table reaching a repository as a generated
file (method/generated-files.md). Standard library only.

    factory table make <page>#^<id> --into <package folder>    the orchestrator: the file, into an unsent package
    factory table install <file in the package> <destination>  a room: the file, byte for byte, into its repository
    factory table check <installed file>                       the inspector: untouched, from the spec, current

Exit codes as the vault check's: 0 done, 1 the table or the file is not what it should be, 2 refused (nothing changed).
"""
import datetime
import json
import os
import subprocess
import sys

BIN = os.path.dirname(os.path.realpath(__file__))
KIT = os.path.dirname(BIN)
for _p in (BIN, os.path.join(KIT, "hooks")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import spectables  # noqa: E402

FIELDS = ("table", "source_page", "source_version", "source_digest", "generated_at")
SPECS = "Specs"
RECORD = "generated-files.jsonl"
USAGE = """usage: factory table make <page>#^<id> --into <package folder>
       factory table install <file in the package> <destination>
       factory table check <installed file>"""


class Refused(Exception):
    """Exit 2: nothing changed."""


class Bad(Exception):
    """Exit 1: the table or the file is not what it should be."""


def config():
    import factory_config
    return factory_config.load()


def git(cwd, *args, check=True):
    r = subprocess.run(["git", "-C", cwd] + list(args), capture_output=True)
    if check and r.returncode != 0:
        raise Refused("git %s: %s" % (" ".join(args[:2]), r.stderr.decode("utf-8", "replace").strip() or "failed"))
    return r


def refused_page(rel, roots_dir):
    """True for a vault path `make` and `check` never read: outside Specs/, the agents' pages' folder, a never-served
    folder or name."""
    import never_served
    parts = rel.split("/")
    if parts[0] != SPECS or len(parts) < 2:
        return True
    if roots_dir in parts or any(p in never_served.NEVER_DIRS for p in parts[:-1]):
        return True
    return never_served.secret_name(parts[-1]) or never_served.secret_name(parts[-1][:-3] if parts[-1].endswith(".md") else parts[-1])


def page_at(cfg, version, title):
    """-> (the page's path in the vault, its text) at a commit, found by title under Specs/; Refused when there is none,
    or more than one, or the path is refused."""
    vault = cfg.vault_dir
    listed = git(vault, "ls-tree", "-r", "--name-only", version, "--", SPECS).stdout.decode("utf-8", "replace").split("\n")
    found = [p for p in listed if p.endswith("/" + title + ".md")]
    if not found:
        raise Refused("no spec page %r under %s/ at %s" % (title, SPECS, version[:12]))
    if len(found) > 1:
        raise Refused("%d spec pages are titled %r: %s" % (len(found), title, ", ".join(found)))
    rel = found[0]
    if refused_page(rel, cfg.layout["roots_dir"]):
        raise Refused("%s is not a page `factory table` reads" % rel)
    r = git(vault, "show", "%s:%s" % (version, rel), check=False)
    if r.returncode != 0:
        raise Bad("%s cannot be read at %s" % (rel, version[:12]))
    return rel, r.stdout.decode("utf-8")


def ref_of(text):
    """`The Tick Clock#^names-table` -> (title, block)."""
    page, sep, block = text.partition("#^")
    if not sep or not page.strip() or not block.strip():
        raise Refused("name the table as <page>#^<block-id>, as a task's tables: link does: %r" % text)
    return page.strip(), block.strip()


def table_of(lines, mark):
    try:
        header, rows = spectables.table_above(lines, mark)
    except spectables.NoTable:
        raise Bad("generates:: %s (line %d): no table directly above it" % (mark["name"], mark["line"]))
    except spectables.Unusable as e:
        raise Bad("the table generating %s: line %d: %s" % (mark["name"], e.line, e.why))
    return spectables.canonical(header, rows)


def package_folder(cfg, into):
    """The package folder `make` may write into: <mail>/<mailbox>/<letter-shaped name>/, whose cover letter
    (<name>.md beside it) does not exist yet."""
    import mailnames
    mail = os.path.realpath(cfg.correspondence)
    folder = os.path.realpath(into)
    box = os.path.dirname(folder)
    if os.path.dirname(box) != mail or not mailnames.parse(os.path.basename(folder) + ".md"):
        raise Refused("%s is not a package folder: make writes only into <mail folder>/<mailbox>/<YYYY-MM-DD-sender-slug>/"
                      % into)
    if not os.path.isdir(box):
        raise Refused("%s is not a package folder: no mailbox %s" % (into, os.path.basename(box)))
    if os.path.lexists(folder + ".md"):
        raise Refused("%s.md, its cover letter, exists: the package is sent and closed to everyone" % folder)
    if os.path.lexists(folder) and not os.path.isdir(folder):
        raise Refused("%s is not a package folder" % into)
    return folder


def make(argv):
    if len(argv) != 3 or argv[1] != "--into":
        raise Refused(USAGE)
    title, block = ref_of(argv[0])
    cfg = config()
    vault = cfg.vault_dir
    version = git(vault, "rev-parse", "HEAD").stdout.decode().strip()
    rel, text = page_at(cfg, version, title)
    if git(vault, "status", "--porcelain", "--", rel).stdout.strip():
        raise Refused("%s has uncommitted changes: commit it first, so the commit stamped holds what is read" % rel)
    lines = text.split("\n")
    mark = spectables.find(lines, block)
    if mark is None:
        raise Refused("%s has no generates:: mark ^%s" % (rel, block))
    if not spectables.name_ok(mark["name"]):
        raise Bad("generates:: %s (line %d): not a plain file name ending .json" % (mark["name"], mark["line"]))
    table = table_of(lines, mark)
    folder = package_folder(cfg, argv[2])
    path = os.path.join(folder, mark["name"])
    if os.path.lexists(path):
        raise Refused("%s is there already: make never writes over a file" % path)
    doc = {"table": table, "source_page": title, "source_version": version, "source_digest": spectables.digest(table),
           "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    os.makedirs(folder, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as h:
        h.write(json.dumps(doc, ensure_ascii=False, indent=2) + "\n")
    print("made %s: %d row%s from %s at %s, digest %s" % (path, len(table), "" if len(table) == 1 else "s", title,
                                                          version[:12], doc["source_digest"][:12]))
    return 0


def read_file(path):
    """-> the generated file's fields, its digest checked: Bad when it is no JSON object, lacks a field, or its table
    does not hash to its own source_digest."""
    try:
        with open(path, "rb") as h:
            raw = h.read()
        doc = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as e:
        raise Bad("%s is not a generated file: %s" % (path, e))
    if not isinstance(doc, dict):
        raise Bad("%s is not a generated file: not a JSON object" % path)
    missing = [f for f in FIELDS if f not in doc]
    if missing:
        raise Bad("%s lacks %s" % (path, ", ".join(missing)))
    if not isinstance(doc["table"], list) or not all(isinstance(r, dict) for r in doc["table"]):
        raise Bad("%s: table is not a list of rows" % path)
    if any(not isinstance(doc[f], str) for f in FIELDS[1:]):
        raise Bad("%s: a source field is not text" % path)
    if spectables.digest(doc["table"]) != doc["source_digest"]:
        raise Bad("%s: its table does not hash to its source_digest (the file was changed after it was made)" % path)
    return doc, raw


def delivered(cfg, src):
    """The file is in a delivered package: <mail>/<mailbox>/<package>/<file>, the package's cover letter beside it."""
    import mailnames
    mail = os.path.realpath(cfg.correspondence)
    real = os.path.realpath(src)
    folder = os.path.dirname(real)
    if os.path.dirname(os.path.dirname(folder)) != mail or not mailnames.parse(os.path.basename(folder) + ".md"):
        raise Refused("%s is not a file in a package (<mail folder>/<mailbox>/<YYYY-MM-DD-sender-slug>/<file>)" % src)
    if not os.path.isfile(folder + ".md"):
        raise Refused("%s.md, the package's cover letter, does not exist: the package is not delivered yet" % folder)
    if not os.path.isfile(real):
        raise Refused("%s is not a file" % src)
    return real


def same_bytes(path, raw):
    try:
        with open(path, "rb") as h:
            return h.read() == raw
    except OSError:
        return False


def main_tree(top):
    """The repository a work tree is of: the folder that holds its git folder, or itself."""
    got = subprocess.run(["git", "-C", top, "rev-parse", "--path-format=absolute", "--git-common-dir"], capture_output=True, text=True)
    common = os.path.realpath(got.stdout.strip()) if got.returncode == 0 else ""
    return os.path.dirname(common) if os.path.basename(common) == ".git" and os.path.isfile(os.path.join(top, ".git")) else top


def install(argv):
    if len(argv) != 2:
        raise Refused(USAGE)
    cfg = config()
    import generated_record
    src = delivered(cfg, argv[0])
    doc, raw = read_file(src)
    dest = os.path.realpath(argv[1])
    if os.path.isdir(dest):
        raise Refused("%s is a folder: name the file's path in the repository" % argv[1])
    parent = os.path.dirname(dest)
    while not os.path.lexists(parent):          # v2.0.0 (part 4, K1): a room makes no folder itself: one that is not there yet is made below
        parent = os.path.dirname(parent)
    r = subprocess.run(["git", "-C", parent, "rev-parse", "--show-toplevel"], capture_output=True, text=True) \
        if os.path.isdir(parent) else None
    if r is None or r.returncode != 0:
        raise Refused("%s is not in a repository: install copies into the caller's own repository" % argv[1])
    repository = os.path.realpath(r.stdout.strip())
    stands = os.path.join(main_tree(repository), os.path.relpath(dest, repository))      # v2.0.0 (part 3): dest's own place, where this is a copy
    try:
        installed = generated_record.current(cfg)
    except generated_record.Unreadable as e:
        raise Refused("the record of installed files cannot be read (%s): nothing is installed until the owner repairs it" % e)
    if os.path.lexists(dest) and not {dest, stands} & set(installed) and not same_bytes(dest, raw):
        raise Refused("%s exists and is not an installed generated file: install never writes over one" % dest)
    # the review of #28: the row first, then the file, so a failed record never leaves a file install then refuses;
    # a file already holding the source's bytes (left by an earlier failure, or placed by hand) is adopted
    generated_record.append(cfg, {
        "at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "repository": repository,
        "path": dest, "file": os.path.basename(src), "source_page": doc["source_page"],
        "source_version": doc["source_version"], "source_digest": doc["source_digest"]})
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = "%s.install-%d" % (dest, os.getpid())
    with open(tmp, "wb") as h:
        h.write(raw)
    os.replace(tmp, dest)
    print("installed %s (%s at %s, digest %s), recorded in %s" % (dest, doc["source_page"], doc["source_version"][:12],
                                                                  doc["source_digest"][:12], generated_record.path(cfg)))
    return 0


def marks_with(lines, digest):
    """-> the marks on a page whose table hashes to digest (any table the check cannot read is skipped)."""
    out = []
    for m in spectables.marks(lines):
        try:
            table = spectables.canonical(*spectables.table_above(lines, m))
        except (spectables.NoTable, spectables.Unusable):
            continue
        if spectables.digest(table) == digest:
            out.append(m)
    return out


def check(argv):
    """untouched, from the spec, current. The file names no mark (the brief's five fields), so the mark is the one on
    source_page, at source_version, whose table has the file's digest; current compares that mark's table today."""
    if len(argv) != 1:
        raise Refused(USAGE)
    cfg = config()
    path = argv[0]
    try:
        with open(path, "rb") as h:
            doc = json.loads(h.read().decode("utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as e:
        raise Bad("%s is not a generated file: %s" % (path, e))
    missing = [f for f in FIELDS if not isinstance(doc, dict) or f not in doc]
    if missing:
        raise Bad("%s is not a generated file: it lacks %s" % (path, ", ".join(missing)))
    untouched = isinstance(doc["table"], list) and spectables.digest(doc["table"]) == doc["source_digest"]
    vault = cfg.vault_dir
    version = str(doc["source_version"])
    if git(vault, "cat-file", "-e", version + "^{commit}", check=False).returncode != 0:
        print("untouched: %s" % ("yes" if untouched else "no: its table does not hash to its source_digest"))
        raise Bad("from the spec: no: the vault's repository does not hold %s" % version)
    rel, text = page_at(cfg, version, str(doc["source_page"]))
    found = marks_with(text.split("\n"), doc["source_digest"])
    head = git(vault, "rev-parse", "HEAD").stdout.decode().strip()
    lines = ["untouched: %s" % ("yes" if untouched else "no: its table does not hash to its source_digest"),
             "from the spec: %s" % ("yes: ^%s on %s at %s" % (found[0]["block"], rel, version[:12]) if found else
                                    "no: no marked table on %s at %s has the digest %s" % (rel, version[:12],
                                                                                         doc["source_digest"][:12]))]
    if found:
        try:
            _, today = page_at(cfg, head, str(doc["source_page"]))
            now = spectables.find(today.split("\n"), found[0]["block"])
            same = bool(now) and found[0]["block"] in [m["block"] for m in marks_with(today.split("\n"), doc["source_digest"])]
            lines.append("current: %s" % ("yes" if same else
                                          "no: the table at ^%s has changed since (the vault owes a task)" % found[0]["block"]
                                          if now else "no: the mark ^%s is gone from the page" % found[0]["block"]))
        except Refused as e:
            lines.append("current: no: %s" % e)
    else:
        lines.append("current: not known (no mark to compare)")
    ok, said = installed_answer(cfg, path, str(doc["source_digest"]))
    lines.append("installed: %s" % said)
    print("\n".join(lines))
    return 0 if untouched and found and ok is not False else 1


def installed_answer(cfg, path, digest):
    """The review of #28: the fourth answer. -> (True, "yes"), (False, why) or (None, "not asked: ...") for a file
    outside any repository. Matched by the repository and the path inside it, not by the absolute path: the inspector
    reads a throwaway clone (`git clone <repository>`), whose origin is the repository the record names."""
    import generated_record
    real = os.path.realpath(path)
    top = subprocess.run(["git", "-C", os.path.dirname(real), "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if top.returncode != 0:
        return None, "not asked: the file is outside any repository"
    top = os.path.realpath(top.stdout.strip())
    inside = os.path.relpath(real, top)
    names = {top, main_tree(top)}
    origin = subprocess.run(["git", "-C", top, "remote", "get-url", "origin"], capture_output=True, text=True)
    if origin.returncode == 0 and os.path.isdir(origin.stdout.strip()):
        names |= {os.path.realpath(origin.stdout.strip()), main_tree(os.path.realpath(origin.stdout.strip()))}
    try:
        current = generated_record.current(cfg)
    except generated_record.Unreadable as e:
        return False, "no: the record cannot be read (%s)" % e
    rows = [r for r in current.values() if {os.path.realpath(r["repository"]), main_tree(os.path.realpath(r["repository"]))} & names      # or in a copy of it
            and os.path.relpath(os.path.realpath(r["path"]), os.path.realpath(r["repository"])) == inside]
    install = "install it with `factory table install <file in the package> <destination>`"
    if not rows:
        return False, "no: the record holds no install of %s in %s; %s" % (inside, top, install)
    if any(r["source_digest"] == digest for r in rows):
        return True, "yes"
    return False, "no: the record's install of %s holds %s, not this file's %s; %s" % (
        inside, rows[-1]["source_digest"][:12], digest[:12], install)


COMMANDS = {"make": make, "install": install, "check": check}


def main(argv):
    if not argv or argv[0] not in COMMANDS:
        print(USAGE, file=sys.stderr)
        return 2
    try:
        return COMMANDS[argv[0]](argv[1:])
    except Refused as e:
        print("factory table %s: refused: %s" % (argv[0], e), file=sys.stderr)
        return 2
    except Bad as e:
        print("factory table %s: %s" % (argv[0], e), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
