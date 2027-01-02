"""The factory's MCP server (the mailroom until v18.7): a remote MCP server that reads a factory, and only reads it.

Gives a claude.ai session (or anything else that speaks MCP) the factory's mail, its vault and listed folders, and (v18.7)
the dashboard's figures and the board's state as small tools. v2.0.0 (part 5, K5): no tool writes a file, files or moves a
letter, or pokes anyone; tests/test_v2_0_0_mcp_reads.py lists every tool and proves it. A change is sent as a document, a
delivery on the owner's tracker (docs/tracker.md), or by the owner. The one file the server itself writes is its record of
calls, <tools_dir>/mcp/calls.jsonl.

Settings: FACTORY_TOML, the factory's own server: [mcp] in its factory.toml (`factory up` starts it). The old settings
          file (MAILROOM_CONFIG, default ./mailroom.json) is still read this release, with a line: its projects are
          {"factory": "<path to factory.toml>"} or the explicit form {"root", "vault", "vault_exclude"}, each with
          "file_roots" optional.
Secret:   FACTORY_MCP_SECRET (MAILROOM_SECRET still read, with a line), from the environment or [mcp] secret_file: the
          first URL path segment, /<secret>/mcp
Logs:     (V20) no access log, and <secret> in place of the value in all the server writes: nothing says the secret
"""

from __future__ import annotations

import fnmatch
import json
import logging
import os
import re
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))     # the tools beside it

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings

NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_]*$")
MAX_READ = 256 * 1024
HEADER_LINES = 8            # what the Stop hook quotes; enough to triage


@dataclass
class Project:
    name: str
    root: Path
    vault: Optional[Path] = None             # read-only; None = no vault tools for this project
    vault_exclude: list[str] = field(default_factory=list)  # glob patterns on vault-relative paths
    file_roots: dict[str, Path] = field(default_factory=dict)  # name -> folder the files_* tools read; none unless listed
    queue: str = "runs"                      # the run-request queue's folder (layout.runs): not a mailbox, never written here
    boxes: Optional[frozenset] = None        # v2.0.0 (part 5, K5): the factory's own mailboxes, the ones served; None:
    outside: list[str] = field(default_factory=list)   # every folder but these patterns' (an explicit project's old senders)
    owner: str = "owner"                     # his mailbox, served whatever a pattern says
    factory: Optional[str] = None            # v18.7 (K1.4): its factory.toml
    figures: Optional[str] = None            # v18.7 (K3): <tools_dir>/monitor/figures.json, the collector's
    private: Optional[Path] = None           # v2.0.0 (part 5, K4): <tools_dir>/tracker, which no agent reads, nor a chat here
    reach: object = None                     # v2.0.0 (part 6, K2): what is closed to its agents (hooks/reach.py), and to a chat here
    printed: list[Path] = field(default_factory=list)  # v2.0.0 (part 3): the orders' own copies, unmerged work, and the logs of what programs printed

    def serves(self, mailbox: str) -> bool:
        """v2.0.0 (part 5, K5): no outside mailbox is served, only the factory's own."""
        if self.boxes is not None:
            return mailbox in self.boxes
        return mailbox == self.owner or not any(fnmatch.fnmatchcase(mailbox, p) for p in self.outside)


@dataclass
class Config:
    host: str
    port: int
    public_hosts: list[str]
    timezone: str
    projects: dict[str, Project]
    record: Optional[str] = None            # v18.7 (K1.5): <tools_dir>/mcp/calls.jsonl, a factory's own server only


KIT = Path(__file__).resolve().parent.parent
PRINTED = ("merging", "versions", "pushing")     # the folders of <tools_dir> with logs of what a suite or a build printed


def from_factory(name: str, toml_path: str) -> tuple[dict, str]:
    """A project entry in the explicit form, read from a factory's factory.toml: layout.correspondence (root),
    layout.vault, [mcp] vault_exclude, and the mailboxes that are the factory's own; and that
    factory's timezone."""
    hooks = str(KIT / "hooks")
    if hooks not in sys.path:
        sys.path.insert(0, hooks)
    try:
        import factory_config
        config = factory_config.load(str(Path(toml_path).expanduser()))
    except ImportError as e:      # tomllib: Python 3.11+
        raise SystemExit(f"project {name}: reading factory.toml needs Python 3.11+ ({e})")
    except ValueError as e:       # factory_config.ConfigError
        raise SystemExit(f"project {name}: {e}")
    m = config.mcp
    RENAMED.extend(line for line in config.renamed if line not in RENAMED)     # v18.7 (K1.1): the old names, one line each
    return {
        "root": config.correspondence,
        "boxes": config.own_mailboxes(),
        "vault": config.vault_dir,
        "vault_exclude": list(m["vault_exclude"]),
        "queue": config.layout["runs"],
        "factory_toml": str(Path(toml_path).expanduser()),
        "figures": config.at_root(os.path.join(config.layout["tools_dir"], "monitor", "figures.json")),
        "private": os.path.join(config.at_root(config.layout["tools_dir"]), "tracker"),
        "printed": [config.at_root(config.layout["copies_dir"])] + [os.path.join(config.at_root(config.layout["tools_dir"]), n) for n in PRINTED],
    }, config.timezone


def load_config(path: str, raw: Optional[dict] = None) -> Config:
    raw = raw if raw is not None else json.loads(Path(path).read_text())
    projects = {}
    zones = []
    for name, p in raw["projects"].items():
        if not NAME_RE.match(name):
            raise SystemExit(f"bad project name {name!r}")
        file_roots = {}
        for root_name, folder in (p.get("file_roots") or {}).items():
            real = Path(folder).expanduser().resolve()
            if not NAME_RE.match(root_name) or not real.is_dir():
                raise SystemExit(f"project {name}: file root {root_name!r} must be a plain name and a folder ({real})")
            file_roots[root_name] = real
        if "factory" in p:
            if set(p) - {"factory", "file_roots"}:
                raise SystemExit(f"project {name}: a factory project takes its settings from factory.toml only")
            p, zone = from_factory(name, p["factory"])
            zones.append(zone)
        root = Path(p["root"]).expanduser().resolve()
        if not root.is_dir():
            raise SystemExit(f"project {name}: root {root} is not a directory")
        vault = None
        if p.get("vault"):
            vault = Path(p["vault"]).expanduser().resolve()
            if not vault.is_dir():
                raise SystemExit(f"project {name}: vault {vault} is not a directory")
        owner = p.get("owner", "owner")
        outside = [s for s in p.get("senders") or ["claude_*"] if NAME_RE.match(s[:1])]      # a bare wildcard names no session
        projects[name] = Project(
            name=name,
            root=root,
            vault=vault,
            vault_exclude=list(p.get("vault_exclude", [])),
            queue=str(p.get("queue", "runs")),
            boxes=frozenset(p["boxes"]) if p.get("boxes") else None,
            outside=outside, owner=owner,
            file_roots=file_roots,
            factory=p.get("factory_toml"),
            figures=p.get("figures"),
            private=Path(p["private"]).resolve() if p.get("private") else None,
            printed=[Path(d).resolve() for d in p.get("printed") or []],
        )
        gone = [] if p.get("boxes") else sorted(d.name for d in root.iterdir() if d.is_dir() and not projects[name].serves(d.name))
        if gone:                               # one may be the owner's mailbox under another name
            RENAMED.append(f"project {name}: the mailboxes its old `senders` name are served no more: {', '.join(gone)}; "
                           "if one is the owner's own, say so with `\"owner\": \"<mailbox>\"`")
    return Config(
        host=raw.get("host", "127.0.0.1"),
        port=int(raw.get("port", 8765)),
        public_hosts=list(raw.get("public_hosts", [])),
        timezone=raw.get("timezone", zones[0] if zones else "UTC"),
        projects=projects,
    )


# v18.7 (K1.1): the old names still read this release, each with one line naming the new one; main() prints them
RENAMED: list[str] = []
FACTORY = None          # the factory.toml this server runs for (factory_config.Config), in the factory's own form


def load_factory(toml: str) -> Config:
    """v18.7 (K1): the factory's own server, from its factory.toml: [mcp] (or the old [mailroom]) for its address and
    names, one project named [mcp] name (v19: the name its chats call it by; the factory's slug unless set)."""
    global FACTORY
    hooks = str(KIT / "hooks")
    if hooks not in sys.path:
        sys.path.insert(0, hooks)
    import factory_config
    try:
        config = factory_config.load(str(Path(toml).expanduser()))
    except ValueError as e:
        raise SystemExit(str(e))
    FACTORY = config
    m = config.mcp
    roots = {name: config.at_root(folder) for name, folder in m["file_roots"].items()}
    loaded = load_config("", {"host": m["host"], "port": m["port"], "public_hosts": list(m["public_hosts"]),
                              "projects": {m["name"]: {"factory": str(Path(toml).expanduser()), "file_roots": roots}}})
    loaded.record = os.path.join(config.at_root(config.layout["tools_dir"]), "mcp", "calls.jsonl")
    return loaded


def configure() -> Config:
    """FACTORY_TOML: the factory's own server (v18.7). Otherwise the old settings file, MAILROOM_CONFIG or
    ./mailroom.json, still read this release, with a line."""
    if os.environ.get("FACTORY_TOML"):
        return load_factory(os.environ["FACTORY_TOML"])
    path = os.environ.get("MAILROOM_CONFIG", "mailroom.json")
    RENAMED.append("the settings file %s (MAILROOM_CONFIG) is read for this release; a factory's own server takes its "
                   "settings from [mcp] in its factory.toml and is started by `factory up`" % path)
    return load_config(path)


SECRET_RE = re.compile(r"[A-Za-z0-9_-]{24,}")


def secret(env=None) -> tuple:
    """-> (the secret or None, lines): FACTORY_MCP_SECRET from the environment, else the old MAILROOM_SECRET (with a
    line), else either from the secret file ([mcp] secret_file, `NAME=value` lines; never committed, never served).
    24+ URL-safe characters, or None."""
    env = os.environ if env is None else env
    lines = []
    found = env.get("FACTORY_MCP_SECRET")
    if not found and env.get("MAILROOM_SECRET"):
        found = env["MAILROOM_SECRET"]
        lines.append("MAILROOM_SECRET is read for this release; its new name is FACTORY_MCP_SECRET")
    if not found and FACTORY is not None:
        try:
            with open(FACTORY.at_root(FACTORY.mcp["secret_file"]), encoding="utf-8") as h:
                values = dict(l.strip().split("=", 1) for l in h if "=" in l and not l.lstrip().startswith("#"))
        except OSError:
            values = {}
        found = values.get("FACTORY_MCP_SECRET")
        if not found and values.get("MAILROOM_SECRET"):
            found = values["MAILROOM_SECRET"]
            lines.append("MAILROOM_SECRET in the secret file is read for this release; its new name is FACTORY_MCP_SECRET")
    found = (found or "").strip()
    return (found if SECRET_RE.fullmatch(found) else None), lines


CONFIG = configure()
TZ = ZoneInfo(CONFIG.timezone)


class MailError(ToolError):
    """A refusal the caller should read and act on."""


# ---------------------------------------------------------------- helpers

def _mtime(path: Optional[str]) -> Optional[int]:
    try:
        return os.stat(path).st_mtime_ns if path else None
    except OSError:
        return None


# the review of #40, item 8: a factory's settings are read again when its factory.toml changes
_READ_AT = {name: _mtime(p.factory) for name, p in CONFIG.projects.items() if p.factory}


def _project(name: str) -> Project:
    p = CONFIG.projects.get(name)
    if p is None:
        raise MailError(f"unknown project {name!r}; known: {sorted(CONFIG.projects)}")
    if p.factory and _mtime(p.factory) != _READ_AT.get(name):
        entry = {"factory": p.factory, "file_roots": {k: str(v) for k, v in p.file_roots.items()}}
        try:
            fresh = load_config("", {"projects": {name: entry}}).projects[name]
        except SystemExit as e:          # fails closed: nothing is served from settings that no longer read
            raise MailError(f"project {name}: its factory.toml changed and cannot be read now ({e}); "
                            "nothing is served until it can")
        CONFIG.projects[name] = p = fresh
        _FACTORIES.pop(p.factory, None)
        _READ_AT[name] = _mtime(p.factory)
    if p.factory:                            # at each call: another factory may be installed, or change its settings, while this runs
        config = _FACTORY_CONFIG(p)
        import reach
        try:
            p.reach = reach.of(config, str(KIT))
        except Exception as e:               # what is closed cannot be told: _closed serves no file then
            p.reach = MailError(f"project {name}: what is closed to it cannot be told ({e}); no file is served until it can")
    return p


def _inside(base: Path, target: Path) -> Path:
    """Resolve target and refuse anything that escapes base (symlinks included)."""
    real = target.resolve()
    base_real = base.resolve()
    if real != base_real and base_real not in real.parents:
        raise MailError("path escapes the allowed folder")
    return real


def _mailboxes(p: Project) -> list[str]:
    """The factory's own mailboxes that are there. Underscore and dot dirs, and the run-request queue, are none."""
    return sorted(
        d.name for d in p.root.iterdir()
        if d.is_dir() and not d.name.startswith(("_", ".")) and NAME_RE.match(d.name) and d.name != p.queue
        and p.serves(d.name)
    )


def _mailbox_dir(p: Project, mailbox: str) -> Path:
    if not NAME_RE.match(mailbox):
        raise MailError(f"bad mailbox name {mailbox!r}")
    if mailbox == p.queue:
        raise MailError(f"{mailbox}/ is the run-request queue, not a mailbox")
    d = p.root / mailbox
    if not d.is_dir() or not p.serves(mailbox):
        raise MailError(f"no mailbox {mailbox!r} in project {p.name}; there are: {_mailboxes(p)}")
    return _inside(p.root, d)


def _head(path: Path, n: int = HEADER_LINES) -> list[str]:
    try:
        with path.open("r", encoding="utf-8", errors="replace") as f:
            out = []
            for line in f:
                line = line.rstrip("\n")
                if line.strip():
                    out.append(line[:300])
                if len(out) >= n:
                    break
            return out
    except OSError:
        return []


_FACTORIES: dict = {}


def _named_now(p: Project, name: str) -> str:
    """v2.0.0 (K2): a task's or a goal's name as the board has it now, whichever form it was given in."""
    kit_bin = str(KIT / "bin")
    if kit_bin not in sys.path:
        sys.path.insert(0, kit_bin)
    import board
    return board.names_now(str(p.vault)).now(name) if p.vault else name


# ---------------------------------------------------------------- server

INSTRUCTIONS = """\
{name}: this server reads one code factory, and only reads it. No tool here changes a file, files a letter or answers a
question. A change is sent as a document instead: a delivery on the owner's tracker, whole, saying what it is, which
the factory takes to its vault; with no tracker, give the document to the owner.
Every tool takes `project` (call list_projects). Call status first: where things stand, in under 2 KB.
Mail (list_mailboxes, list_mail, read_letter): the factory's own, by mail/PROTOCOL.md. Read only what your work needs.
Vault and files: live; lists and searches answer 20 at a time (offset pages, count_only gives the total). Secrets, keys
and .git are never served. If a page is wrong, say so in a document.
The board: goal, plan, unplanned (every open gap, who has it and since when, and the kit's coverage rows) and questions
(what is open, the decisions to confirm, the gaps the owner has). The owner answers on his dashboard, or in a document.
Figures (status, usage, efficiency, agents, mail_flow, tasks, orders, runs, times): small answers from the figures
the dashboard shows; each says when it was taken, and when it is cut, which filter narrows it.
"""


def server_name() -> str:
    """v2.0.0 (part 5, K5): the name a client shows, `<project> factory` from [project]; the old settings file, which may
    serve several, says each it serves."""
    names = [FACTORY.name] if FACTORY is not None else sorted(CONFIG.projects)
    return "%s factory" % ", ".join(names)


NAME = server_name()
INSTRUCTIONS = INSTRUCTIONS.format(name=NAME)
mcp = MCPServer(NAME, title=NAME, instructions=INSTRUCTIONS, version="0.2.0")


def tool():
    """mcp.tool(), and the call recorded (v18.7, K1.5): the tool and the time, and a file tool's root and path. Nothing
    a call asks for or gets back is kept. A record that cannot be written never stops the call."""
    import functools
    import inspect

    def wrap(f):
        sig = inspect.signature(f)

        @functools.wraps(f)
        def inner(*args, **kwargs):
            if CONFIG.record is not None:
                try:
                    kit_bin = str(KIT / "bin")
                    if kit_bin not in sys.path:
                        sys.path.insert(0, kit_bin)
                    import mcpcalls
                    bound = sig.bind_partial(*args, **kwargs).arguments
                    if f.__name__.startswith("files_"):
                        mcpcalls.record(CONFIG.record, f.__name__, root=bound.get("root"), rel=bound.get("path", ""))
                    else:
                        mcpcalls.record(CONFIG.record, f.__name__)
                except Exception:
                    pass
            return f(*args, **kwargs)
        return mcp.tool()(inner)
    return wrap


@tool()
def list_projects() -> dict:
    """List the factories this server serves: each one's mailboxes and file roots."""
    out = {}
    for name in list(CONFIG.projects):
        try:
            p = _project(name)                 # as its factory.toml says now
        except MailError as e:
            out[name] = {"refused": str(e)}
            continue
        out[name] = {"mailboxes": _mailboxes(p), "file_roots": sorted(p.file_roots)}
    return out


@tool()
def list_mailboxes(project: str) -> list[dict]:
    """Every mailbox in a factory with how many items are outstanding (sitting at its root)."""
    p = _project(project)
    out = []
    for m in _mailboxes(p):
        d = p.root / m
        letters = [f for f in d.iterdir() if f.is_file() and f.suffix == ".md" and f.name != "README.md"]
        out.append({"mailbox": m, "outstanding": len(letters)})
    return out


COUNT_CAP = 5000            # v18.7 (K3.7): the most a list or a search counts before it says it stopped
PAGE = 20                   # v18.7 (K3.7): a list or a search answers this many at a time unless asked


def _paged(out: dict, key: str, items: list, offset: int, limit: int, count_only: bool, capped: bool = False) -> dict:
    """v18.7 (K3.7): out with items paged under key: `total`, and `next_offset` (None on the last page); with
    count_only, the total alone. capped: the count stopped at COUNT_CAP (`total` is then at least that)."""
    out["total"] = len(items)
    if capped:
        out["total_capped"] = True
    if count_only:
        return out
    offset = max(0, offset)
    limit = max(1, min(limit, 200))
    out[key] = items[offset:offset + limit]
    out["next_offset"] = offset + limit if offset + limit < len(items) else None
    return out


@tool()
def list_mail(project: str, mailbox: str, include_handled: bool = False, limit: int = PAGE, offset: int = 0,
              count_only: bool = False) -> dict:
    """Outstanding letters in a mailbox (newest first), each with its first header lines for triage, 20 at a time:
    `offset` pages, `count_only` gives the total alone.

    A folder is a package; it has only arrived once its cover letter (same name + .md) sits beside it.
    Set include_handled to also list the newest items in handled/.
    """
    p = _project(project)
    d = _mailbox_dir(p, mailbox)
    page = (max(0, offset), max(1, min(limit, 200)))
    limit = COUNT_CAP

    def scan(dirpath: Path) -> list[dict]:
        items = []
        names = {e.name for e in dirpath.iterdir()}
        for e in sorted(dirpath.iterdir(), key=lambda x: x.name, reverse=True):
            if e.name in ("handled", "README.md") or e.name.startswith("."):
                continue
            if e.is_file() and e.suffix == ".md":
                item = {"name": e.name, "bytes": e.stat().st_size, "head": _head(e)}
                if e.stem in names and (dirpath / e.stem).is_dir():
                    item["package"] = e.stem + "/"
                items.append(item)
            elif e.is_dir() and (e.name + ".md") not in names:
                items.append({"name": e.name + "/", "package_without_cover_letter": True,
                              "note": "not yet arrived (no cover letter at the root); may still change"})
            if len(items) >= limit:
                break
        return items

    found = scan(d)
    result = _paged({"mailbox": mailbox}, "outstanding", found, page[0], page[1], count_only, len(found) >= COUNT_CAP)
    if include_handled and not count_only and (d / "handled").is_dir():
        result["handled"] = [{"name": i["name"]} for i in scan(d / "handled")[:page[1]]]
    return result


@tool()
def read_letter(project: str, mailbox: str, name: str) -> dict:
    """Read one letter (or a file inside a package) from any mailbox.

    `name` is relative to the mailbox, e.g. "2026-10-18-vault-which-repository.md",
    "handled/<file>.md", or "<package-folder>/<file>". A folder name lists its files instead.
    """
    p = _project(project)
    d = _mailbox_dir(p, mailbox)
    target = _inside(d, d / name)
    if target.is_dir():
        files = sorted(str(f.relative_to(d)) for f in target.rglob("*") if f.is_file())
        return {"folder": str(target.relative_to(d)), "files": files[:500]}
    if not target.is_file():
        raise MailError(f"no such letter: {mailbox}/{name}")
    data = target.read_bytes()
    if b"\x00" in data[:4096]:
        raise MailError("binary file; open it on the server instead")
    return {
        "path": f"{mailbox}/{target.relative_to(d)}",
        "truncated": len(data) > MAX_READ,
        "text": data[:MAX_READ].decode("utf-8", errors="replace"),
    }


# ---------------------------------------------------------------- vault (read-only)

TEXT_EXT = {".md", ".txt", ".json", ".jsonl", ".yaml", ".yml", ".csv", ".toml", ".canvas", ".base"}
MAX_SEARCH_FILE = 2 * 1024 * 1024


def _vault(p: Project) -> Path:
    if p.vault is None:
        raise MailError(f"project {p.name} has no vault configured")
    return p.vault


def _hidden(v: Path, f: Path, p: Project) -> bool:
    rel = f.relative_to(v)
    if any(part.startswith(".") for part in rel.parts):     # .obsidian, .git, .trash
        return True
    r = rel.as_posix()
    return any(fnmatch.fnmatchcase(r, g) for g in p.vault_exclude) or _closed(p, Path(os.path.realpath(f)))


def _vault_files(v: Path, p: Project, under: Path):
    for f in sorted(under.rglob("*")):
        if f.is_file() and f.suffix.lower() in TEXT_EXT and not _hidden(v, f, p):
            yield f


def _resolve_note(v: Path, p: Project, ref: str) -> Path:
    """A path relative to the vault, or an Obsidian note name ("Fleet Naming", "[[Fleet Naming]]")."""
    ref = ref.strip().strip("[]").split("|")[0].split("#")[0].strip()
    direct = v / ref
    for cand in (direct, direct.with_name(direct.name + ".md")):
        if cand.is_file():
            real = _inside(v, cand)
            if _hidden(v, real, p):
                raise MailError("that file is excluded")
            return real
    stem = Path(ref).name.lower()
    hits = [f for f in _vault_files(v, p, v) if f.stem.lower() == stem or f.name.lower() == stem]
    if len(hits) == 1:
        return hits[0]
    if not hits:
        raise MailError(f"no vault note {ref!r}; try vault_search")
    raise MailError(f"{ref!r} is ambiguous: {[str(h.relative_to(v)) for h in hits[:20]]}")


@tool()
def vault_list(project: str, path: str = "", depth: int = 2, limit: int = PAGE, offset: int = 0,
               count_only: bool = False) -> dict:
    """Browse a factory's vault (read-only, live from disk). `path` is a folder inside the vault;
    `depth` how many levels to show (1-4). Shows each note's size and last-modified time, 20 at a time: `offset`
    pages, `count_only` gives the total alone."""
    p = _project(project)
    v = _vault(p)
    base = _inside(v, v / path) if path else v
    if not base.is_dir():
        raise MailError(f"not a vault folder: {path!r}")
    depth = max(1, min(depth, 4))
    out = []
    for f in sorted(base.rglob("*")):
        rel = f.relative_to(base)
        if len(rel.parts) > depth or _hidden(v, f, p):
            continue
        if f.is_dir():
            out.append(rel.as_posix() + "/")
        elif f.suffix.lower() in TEXT_EXT:
            st = f.stat()
            out.append(f"{rel.as_posix()}  ({st.st_size} B, {datetime.fromtimestamp(st.st_mtime, TZ):%Y-%m-%d %H:%M})")
        if len(out) >= COUNT_CAP:
            break
    return _paged({"vault_folder": base.relative_to(v).as_posix() or "."}, "entries", out, offset, limit, count_only,
                  len(out) >= COUNT_CAP)


@tool()
def vault_read(project: str, note: str, start_line: int = 1, max_lines: int = 2000) -> dict:
    """Read one vault note, live. `note` is a vault-relative path ("03 Registers/shared/Moved Paths.md")
    or just a note name as Obsidian links it ("Moved Paths", "[[Fleet Naming]]")."""
    p = _project(project)
    v = _vault(p)
    f = _resolve_note(v, p, note)
    if f.suffix.lower() not in TEXT_EXT:
        raise MailError("not a text note")
    lines = f.read_text(encoding="utf-8", errors="replace").splitlines()
    start = max(1, start_line)
    chunk = lines[start - 1:start - 1 + max(1, min(max_lines, 5000))]
    text = "\n".join(chunk)
    if len(text.encode()) > MAX_READ:
        text = text.encode()[:MAX_READ].decode("utf-8", errors="ignore")
    st = f.stat()
    return {
        "path": f.relative_to(v).as_posix(),
        "modified": f"{datetime.fromtimestamp(st.st_mtime, TZ):%Y-%m-%d %H:%M}",
        "lines": f"{start}-{start + len(chunk) - 1} of {len(lines)}",
        "text": text,
    }


@tool()
def vault_search(project: str, query: str, path: str = "", regex: bool = False, limit: int = PAGE, offset: int = 0,
                 count_only: bool = False) -> dict:
    """Search the vault's text (case-insensitive), live. Returns path:line and the matching line, 20 at a time:
    `offset` pages, `count_only` gives the total alone. Note names also match. Use `path` to search one folder;
    `regex` for a regular expression."""
    p = _project(project)
    v = _vault(p)
    base = _inside(v, v / path) if path else v
    try:
        pat = re.compile(query if regex else re.escape(query), re.IGNORECASE)
    except re.error as e:
        raise MailError(f"bad regex: {e}")
    names, hits, files_hit = [], [], set()
    for f in _vault_files(v, p, base):
        rel = f.relative_to(v).as_posix()
        if pat.search(f.stem):
            names.append(rel)
        if f.stat().st_size > MAX_SEARCH_FILE or len(hits) >= COUNT_CAP:
            continue
        try:
            for i, line in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if pat.search(line):
                    hits.append(f"{rel}:{i}: {line.strip()[:240]}")
                    files_hit.add(rel)
                    if len(hits) >= COUNT_CAP:
                        break
        except OSError:
            continue
    out = {"files": len(files_hit)}
    if not count_only:
        out["note_names"] = names[:PAGE]
    return _paged(out, "matches", hits, offset, limit, count_only, len(hits) >= COUNT_CAP)


# ---------------------------------------------------------------- file roots (read-only)

# Never served by files_list / files_read / files_search, whatever the path: a folder of these names anywhere on the
# path, or a name matching these patterns. A refused path gets the same answer as a missing one.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "hooks"))   # v17.4 (K5): one list, the read hook's too
from never_served import NEVER_DIRS, NEVER_NAMES  # noqa: E402
MAX_FILE = 32 * 1024 * 1024   # files_read refuses anything larger; files_search skips above MAX_SEARCH_FILE


def _never(parts) -> bool:
    for part in parts:
        if part in NEVER_DIRS or any(fnmatch.fnmatchcase(part.lower(), g) for g in NEVER_NAMES):
            return True
    return False


def _closed(p: Project, real: Path) -> bool:
    """Whether it is closed to the project's own agents: in [reach] closed, or another factory's on this machine."""
    if isinstance(p.reach, MailError):
        raise p.reach
    return p.reach is not None and p.reach.holding(str(real)) is not None


def _private(real: Path) -> bool:
    """Whether it is in the orders' own copies or the logs of what programs printed (v2.0.0, part 3), or in a factory's tracker folder: its key, the notices, and the documents held for the owner's word. By the
    factory's settings; and where a project of the old form names none, by what is in the folder, or the name a factory gives it."""
    projects = CONFIG.projects.values()
    return any(d and (real == d or d in real.parents) for p in projects for d in (p.private, *p.printed)) or not all(p.private for p in projects) and any(
        d.name == "tracker" and any((d / n).exists() for n in ("tracker.key", "posts.json", "desk.json"))
        or d.name == "_copies" or d.name in PRINTED and d.parent.name == "_tools" for d in (real, *real.parents))


def _not_found(path: str) -> MailError:
    return MailError(f"no such file or folder: {path!r}")


def _file_root(p: Project, root: str) -> Path:
    base = p.file_roots.get(root)
    if base is None:
        raise MailError(f"project {p.name} serves no file root {root!r}; listed: {sorted(p.file_roots)}")
    if _closed(p, base):
        raise MailError(f"{root!r} is in a folder that is closed to the factory")
    if _private(base):
        raise MailError(f"{root!r} is the tracker's folder, or holds the orders' own copies or logs, which are never served")
    return base


def _served(p: Project, base: Path, path: str) -> Path:
    """The real path of `path` under the root, or a refusal. `..` is refused outright; a path that is never served, or
    whose real path (links followed) leaves the root or is never served, is answered as missing."""
    if not path or path in (".", "/"):
        return base
    if "\x00" in path or path.startswith(("/", "~")):
        raise MailError("give a path relative to the root")
    parts = [x for x in path.split("/") if x not in ("", ".")]
    if ".." in parts:
        raise MailError("`..` is refused")
    if _never(parts):
        raise _not_found(path)
    real = (base / "/".join(parts)).resolve()
    if real != base and base not in real.parents:
        raise _not_found(path)
    if _never(real.relative_to(base).parts) or _private(real) or _closed(p, real) or not real.exists():
        raise _not_found(path)
    return real


def _binary(f: Path) -> bool:
    with open(f, "rb") as h:
        return b"\x00" in h.read(8192)


def _walk(p: Project, base: Path, under: Path, depth: int = 0):
    """(path, real path, is folder) for everything served below `under`, `depth` levels at most (0: no limit). Never
    descends into a link; skips a link that leaves the root or lands on something never served."""
    for top, dirs, files in os.walk(under, followlinks=False):
        here = Path(top)
        level = len(here.relative_to(under).parts) + 1
        dirs[:] = sorted(d for d in dirs if not _never([d]))
        for name in sorted(dirs) + sorted(files):
            if _never([name]):
                continue
            f = here / name
            real = f.resolve()
            if (real != base and base not in real.parents) or _never(real.relative_to(base).parts) or _private(real) or _closed(
                    p, real) or not real.exists():
                if name in dirs:
                    dirs.remove(name)
                continue
            if f.is_symlink() and name in dirs:
                dirs.remove(name)
            if depth and level > depth:
                continue
            yield f, real, real.is_dir()
        if depth and level >= depth:
            dirs[:] = []


@tool()
def files_list(project: str, root: str, path: str = "", depth: int = 2, limit: int = PAGE, offset: int = 0,
               count_only: bool = False) -> dict:
    """Browse one of a project's file roots (read-only, live from disk). `root` is a name from the project's
    file_roots; `path` a folder inside it; `depth` how many levels to show (1-4). Shows each file's size and
    last-modified time, 20 at a time: `offset` pages, `count_only` gives the total alone."""
    p = _project(project)
    base = _file_root(p, root)
    folder = _served(p, base, path)
    if not folder.is_dir():
        raise MailError(f"not a folder: {path!r}; read it with files_read")
    out = []
    for f, real, is_dir in _walk(p, base, folder, max(1, min(depth, 4))):
        rel = f.relative_to(folder).as_posix()
        if is_dir:
            out.append(rel + "/")
        else:
            st = real.stat()
            out.append(f"{rel}  ({st.st_size} B, {datetime.fromtimestamp(st.st_mtime, TZ):%Y-%m-%d %H:%M})")
        if len(out) >= COUNT_CAP:
            break
    return _paged({"root": root, "folder": folder.relative_to(base).as_posix() or "."}, "entries", out, offset, limit,
                  count_only, len(out) >= COUNT_CAP)


@tool()
def files_read(project: str, root: str, path: str, start_line: int = 1, max_lines: int = 2000) -> dict:
    """Read one text file from a project's file root, live, in a window of lines (at most 256 KB of text).
    Binary files are refused."""
    p = _project(project)
    base = _file_root(p, root)
    f = _served(p, base, path)
    if f.is_dir():
        raise MailError(f"a folder: {path!r}; browse it with files_list")
    if not f.is_file():
        raise _not_found(path)
    if f.stat().st_size > MAX_FILE:
        raise MailError("file too large to read here; use files_search")
    if _binary(f):
        raise MailError("binary file; not served")
    lines = f.read_text(encoding="utf-8", errors="replace").splitlines()
    start = max(1, start_line)
    chunk = lines[start - 1:start - 1 + max(1, min(max_lines, 5000))]
    data = "\n".join(chunk).encode()
    st = f.stat()
    return {
        "root": root,
        "path": f.relative_to(base).as_posix(),
        "modified": f"{datetime.fromtimestamp(st.st_mtime, TZ):%Y-%m-%d %H:%M}",
        "lines": f"{start}-{start + len(chunk) - 1} of {len(lines)}",
        "truncated": len(data) > MAX_READ,
        "text": data[:MAX_READ].decode("utf-8", errors="ignore"),
    }


@tool()
def files_search(project: str, root: str, query: str, path: str = "", regex: bool = False, limit: int = PAGE,
                 offset: int = 0, count_only: bool = False) -> dict:
    """Search the text files of a project's file root (case-insensitive), live. Returns path:line and the matching
    line, 20 at a time: `offset` pages, `count_only` gives the total alone. Use `path` to search one folder; `regex`
    for a regular expression. Binary files are skipped."""
    p = _project(project)
    base = _file_root(p, root)
    under = _served(p, base, path)
    try:
        pat = re.compile(query if regex else re.escape(query), re.IGNORECASE)
    except re.error as e:
        raise MailError(f"bad regex: {e}")
    hits, files_hit = [], set()
    found = [(under, under, False)] if under.is_file() else _walk(p, base, under)
    for f, real, is_dir in found:
        if is_dir or not real.is_file() or len(hits) >= COUNT_CAP:
            continue
        try:
            if real.stat().st_size > MAX_SEARCH_FILE or _binary(real):
                continue
            rel = f.relative_to(base).as_posix()
            for i, line in enumerate(real.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if pat.search(line):
                    hits.append(f"{rel}:{i}: {line.strip()[:240]}")
                    files_hit.add(rel)
                    if len(hits) >= COUNT_CAP:
                        break
        except OSError:
            continue
    return _paged({"root": root, "files": len(files_hit)}, "matches", hits, offset, limit, count_only,
                  len(hits) >= COUNT_CAP)


# ---------------------------------------------------------------- run

# ---------------------------------------------------------------- v18.7 (K3): the factory's figures

import figures_tools  # noqa: E402  (beside this file; standard library only)


def _figures(project: str, name: str, **filters) -> dict:
    p = _project(project)
    if not p.figures:
        raise MailError(f"project {project} has no figures: they come with a factory's own server (factory up)")
    filters = {k: _named_now(p, v) if k in ("task", "goal", "order") else v for k, v in filters.items() if v is not None}
    try:
        return figures_tools.answer_from(p.figures, name, **filters)
    except ValueError as e:
        raise MailError(str(e))


def _described(name):
    def wrap(f):
        f.__doc__ = figures_tools.DESCRIPTIONS[name]
        return tool()(f)
    return wrap


@_described("status")
def status(project: str) -> dict:
    return _figures(project, "status")


@_described("usage")
def usage(project: str, group_by: str = "agent") -> dict:
    return _figures(project, "usage", group_by=group_by)


@_described("efficiency")
def efficiency(project: str, group_by: str = "agent") -> dict:
    return _figures(project, "efficiency", group_by=group_by)


@_described("agents")
def agents(project: str, agent: Optional[str] = None) -> dict:
    return _figures(project, "agents", agent=agent)


@_described("mail_flow")
def mail_flow(project: str, mailbox: Optional[str] = None) -> dict:
    return _figures(project, "mail_flow", mailbox=mailbox)


@_described("tasks")
def tasks(project: str, state: Optional[str] = None, goal: Optional[str] = None) -> dict:
    return _figures(project, "tasks", state=state, goal=goal)


@_described("orders")
def orders(project: str, status: Optional[str] = None, agent: Optional[str] = None, held: Optional[str] = None,
           stage: Optional[str] = None, room: Optional[str] = None) -> dict:
    return _figures(project, "orders", status=status, agent=agent, held=held, stage=stage, room=room)


@_described("gaps")
def gaps(project: str, level: Optional[str] = None, holder: Optional[str] = None) -> dict:
    return _figures(project, "gaps", level=level, holder=holder)


@_described("phases")
def phases(project: str) -> dict:
    return _figures(project, "phases")


@_described("order_cost")
def order_cost(project: str, order: Optional[str] = None) -> dict:
    return _figures(project, "order_cost", order=order)


@_described("resolution")
def resolution(project: str) -> dict:
    return _figures(project, "resolution")


@_described("runs")
def runs(project: str, state: Optional[str] = None) -> dict:
    return _figures(project, "runs", state=state)


@_described("times")
def times(project: str, kind: Optional[str] = None, task: Optional[str] = None, group_by: Optional[str] = None) -> dict:
    return _figures(project, "times", kind=kind, task=task, group_by=group_by)


@_described("series")
def series(project: str, figure: str = "usage", bucket: str = "day", period: Optional[str] = None,
           by: Optional[str] = None) -> dict:
    return _figures(project, "series", figure=figure, bucket=bucket, period=period, by=by)


# ---------------------------------------------------------------- v18.7 (K4): tools for a design session

import design_tools  # noqa: E402  (beside this file)


def _design(project: str, call, *args, **kwargs):
    p = _project(project)
    if not p.factory:
        raise MailError(f"project {project}: the design tools come with a factory's own server (factory up)")
    try:
        return call(_FACTORY_CONFIG(p), *args, **kwargs)
    except design_tools.Refused as e:
        raise MailError(str(e))


def _FACTORY_CONFIG(p: Project):
    hooks = str(KIT / "hooks")
    if hooks not in sys.path:
        sys.path.insert(0, hooks)
    import factory_config
    config = _FACTORIES.get(p.factory)
    if config is None:
        config = _FACTORIES[p.factory] = factory_config.load(p.factory)
    return config


@tool()
def goal(project: str, goal: str) -> dict:
    """One goal's state and, read from the unplanned board, what holds it from opening (the goals it comes after, its
    phase, the gaps at goal or task level); its open questions, its gaps by kind."""
    return _design(project, design_tools.goal, _named_now(_project(project), goal))


@tool()
def unplanned(project: str, phase: Optional[str] = None, closed: bool = False, offset: int = 0) -> dict:
    """The unplanned board: every open gap (closed: the closed ones, each with what closed it) and the kit's coverage
    rows, each with its level (scope, goal, task, order), phase, kind, what is missing, what it holds up, who has it
    (planner, vault or owner) and since when. 20 rows at a time (offset pages; total says how many), at most 4 KB."""
    return _design(project, design_tools.unplanned, phase=phase, closed=closed, offset=offset)


@tool()
def plan(project: str, goal: str) -> dict:
    """The phase as rows: each task, what it waits for, its rank, its component and room; the goal's `## Operations`.
    Read-only."""
    return _design(project, design_tools.plan, _named_now(_project(project), goal))


@tool()
def questions(project: str, goal: Optional[str] = None, offset: int = 0, only: Optional[str] = None) -> dict:
    """Every open question in the vault no answer is on its way for, of one goal when named, 20 at a time (offset pages;
    total says how many), each as one packet (the question, its options, the vault's default, what it touches, what
    undoing it costs); the provisional decisions to confirm, each with who is to; and the gaps escalated to the owner
    (escalated: what is missing, what it holds). At most 4 KB an answer: `more` names a list cut short, and only="provisional"
    or "escalated" gives that one alone, paged by offset."""
    return _design(project, design_tools.questions, goal=_named_now(_project(project), goal), offset=offset, only=only)


ACCESS_LOG = "uvicorn.access"        # the web server's access log: one line a request, with its path


class _NoAccessLog(logging.Filter):
    """V20 (K1): drops every record of the web server's access log, whose lines carry each request's path and so the
    secret, its first segment. A filter on the logger, because the web server applies its own logging configuration
    again inside mcp.run(): that turns a disabled logger back on and replaces its handlers, but keeps its filters."""

    def filter(self, record):
        return False


def no_access_log() -> None:
    logger = logging.getLogger(ACCESS_LOG)
    if not any(isinstance(f, _NoAccessLog) for f in logger.filters):
        logger.addFilter(_NoAccessLog())


class _Hidden:
    """V20 (K2): a stream that writes <secret> where the secret's value would be, so a path is written /<secret>/mcp."""

    def __init__(self, stream, value: str):
        self._stream, self._value = stream, value

    def write(self, text):
        self._stream.write(text.replace(self._value, "<secret>") if isinstance(text, str) else text)
        return len(text)

    def __getattr__(self, name):
        return getattr(self._stream, name)


def hide(value: str) -> None:
    """V20 (K2): sys.stdout and sys.stderr, and every logging handler already writing to either, write <secret> in
    place of the value from now on: an error, a traceback, and whatever the web server and the package log (the web
    server's logging configuration, applied inside mcp.run(), takes sys.stdout and sys.stderr as they are then)."""
    swapped = {}
    for name in ("stdout", "stderr"):
        stream = getattr(sys, name)
        if stream is not None and not isinstance(stream, _Hidden):
            swapped[id(stream)] = _Hidden(stream, value)
            setattr(sys, name, swapped[id(stream)])
    loggers = [logging.getLogger()] + [lg for lg in logging.Logger.manager.loggerDict.values()
                                        if isinstance(lg, logging.Logger)]
    for logger in loggers:
        for handler in logger.handlers:
            if isinstance(handler, logging.StreamHandler) and id(handler.stream) in swapped:
                handler.setStream(swapped[id(handler.stream)])


def main() -> None:
    key, lines = secret()
    if CONFIG.record is not None:            # v18.7 (K1.5): the start and the stop, for Health
        import atexit
        kit_bin = str(KIT / "bin")
        if kit_bin not in sys.path:
            sys.path.insert(0, kit_bin)
        import mcpcalls
        try:
            mcpcalls.event(CONFIG.record, "start")
            atexit.register(mcpcalls.event, CONFIG.record, "stop")
        except OSError:
            pass
    for line in RENAMED + lines:
        print(line, file=sys.stderr)
    if key is None:
        raise SystemExit("set FACTORY_MCP_SECRET to 24+ url-safe characters (openssl rand -hex 24), in the environment "
                         "or the secret file ([mcp] secret_file)")
    secret_value = key
    hide(secret_value)                      # V20 (K2): nothing written after this says the value
    no_access_log()                         # V20 (K1): before mcp.run(), whose web server logs each path
    allowed = [f"127.0.0.1:{CONFIG.port}", f"localhost:{CONFIG.port}", "127.0.0.1", "localhost"]
    allowed += CONFIG.public_hosts
    security = TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=allowed,
        allowed_origins=[f"https://{h}" for h in CONFIG.public_hosts] + ["https://claude.ai"],
    )
    mcp.run(
        transport="streamable-http",
        host=CONFIG.host,
        port=CONFIG.port,
        streamable_http_path=f"/{secret_value}/mcp",
        stateless_http=True,
        json_response=True,
        transport_security=security,
    )


if __name__ == "__main__":
    main()
