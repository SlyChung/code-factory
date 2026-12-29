"""The factory's MCP server (the mailroom until v18.7): a remote MCP server for a factory's file-based mail.

Gives a claude.ai session (or anything else that speaks MCP) the factory's correspondence, following the protocol in
mail/PROTOCOL.md, its vault and listed folders read-only, and (v18.7) the dashboard's figures as small tools:

  * a letter is YYYY-MM-DD-<sender>[-<t212 or wo27>]-<slug>.md with the bold header block (hooks/mailnames.py)
  * <sender> is always the signer's own name; the server builds the name itself
  * nothing is ever edited, overwritten or deleted
  * moving a letter into your OWN handled/ is the only change a recipient makes
  * a package (folder) travels with its cover letter of the same name
  * every letter is followed by the kit's poke, held while the usage gate is shut

Settings: FACTORY_TOML, the factory's own server: [mcp] in its factory.toml (`factory up` starts it). The old settings
          file (MAILROOM_CONFIG, default ./mailroom.json) is still read this release, with a line: its projects are
          {"factory": "<path to factory.toml>"} or the explicit form {"root", "senders", "poke", "vault",
          "vault_exclude"}, each with "file_roots" optional.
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
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional, Union
from zoneinfo import ZoneInfo

import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))     # the writer beside it (letterfile.py)
import letterfile  # noqa: E402  the one writer of a letter, shared with the monitor's Reply (v17.1, K5)

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings

# ---------------------------------------------------------------- protocol

ASKING_FOR_STEMS = (
    "a fix in your repo",
    "a decision",
    "awareness, no action",
    "a reply",
    "a vault update",
    "a work package",
    "an inspection",
    "a rules edit",
    "a fix in the kit",
    "an emergency",
)
# Stems this connector never sends: retired stems (v19.2): work and inspections are board orders.
FORBIDDEN_STEMS = ("a work package", "an inspection")
# v14: a stale rule and a fault in the kit go to the millwright's mailbox only (K2); an emergency is the vault's one letter
# to the owner outside its daily digest, and the vault's only other letter to the owner on a day (K3)
ISSUES_ONLY = ("a rules edit", "a fix in the kit")
ISSUES = "issues"
EMERGENCY = "an emergency"

NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_]*$")
# A letter's name: the kit's own rules, hooks/mailnames.py, the one copy (v18.7, K1.4): the task's
# or the work order's number after the sender, then a slug.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "hooks"))
import mailnames  # noqa: E402
import names  # noqa: E402
MAX_BODY = 64 * 1024        # "No large output. Link to a path instead."
MAX_READ = 256 * 1024
HEADER_LINES = 8            # what the Stop hook quotes; enough to triage


@dataclass
class Project:
    name: str
    root: Path
    senders: list[str]                       # glob patterns: mailboxes this connector may sign as / handle
    poke_map: dict[str, str] = field(default_factory=dict)   # mailbox -> tmux target
    no_poke: list[str] = field(default_factory=list)          # glob patterns: never poke (claude.ai sessions, the owner)
    vault: Optional[Path] = None             # read-only; None = no vault tools for this project
    vault_exclude: list[str] = field(default_factory=list)  # glob patterns on vault-relative paths
    file_roots: dict[str, Path] = field(default_factory=dict)  # name -> folder the files_* tools read; none unless listed
    queue: str = "runs"                      # the run-request queue's folder (layout.runs): not a mailbox, never written here
    vault_stem: str = "vault"                # the vault: its letters to the owner are one a day, but an emergency (v14)
    owner: Optional[str] = None              # the owner's mailbox; None in an explicit project that names none
    old_names: dict[str, str] = field(default_factory=dict)  # v17.3 (K4): an agent's old name -> the mailbox to use
    factory: Optional[str] = None            # v18.7 (K1.4): its factory.toml; its pokes are the kit's (the usage gate's)
    figures: Optional[str] = None            # v18.7 (K3): <tools_dir>/monitor/figures.json, the collector's

    def may_act_as(self, mailbox: str) -> bool:
        return any(fnmatch.fnmatchcase(mailbox, p) for p in self.senders)

    def skips_poke(self, mailbox: str) -> bool:
        return any(fnmatch.fnmatchcase(mailbox, p) for p in self.no_poke)


@dataclass
class Config:
    host: str
    port: int
    public_hosts: list[str]
    timezone: str
    projects: dict[str, Project]
    tmux_bin: str = "tmux"
    record: Optional[str] = None            # v18.7 (K1.5): <tools_dir>/mcp/calls.jsonl, a factory's own server only


KIT = Path(__file__).resolve().parent.parent


def from_factory(name: str, toml_path: str) -> tuple[dict, str]:
    """A project entry in the explicit form, read from a factory's factory.toml; and that factory's timezone.
    The settings: layout.correspondence (root), layout.vault, [mcp] senders / poke_skip / vault_exclude, and
    every agent with poke = false added to the skip list. An agent's mailbox is poked at its tmux session,
    launcher.session_prefix + its name, so two factories' agents of one name are never confused."""
    import sys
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
    # v17.6 (K5): a mailbox resolves to the session of the agent that owns it (config.mailbox() read backwards), so
    # `issues` reaches the millwright's session; a mailbox no agent owns has no entry (and a design session's is skipped)
    quiet = [config.mailbox(stem) for stem, a in config.agents.items() if not a["poke"]]
    pokes = {config.mailbox(stem): config.session(stem) for stem in config.agents}
    return {
        "root": config.correspondence,
        "senders": list(m["senders"]),
        "poke": {"skip": list(m["poke_skip"]) + quiet, "map": pokes},
        "vault_stem": config.vault_stem,
        "owner": config.owner_mailbox,
        "vault": config.vault_dir,
        "vault_exclude": list(m["vault_exclude"]),
        "queue": config.layout["runs"],
        "old_names": config.old_names(),
        "factory_toml": str(Path(toml_path).expanduser()),
        "figures": config.at_root(os.path.join(config.layout["tools_dir"], "monitor", "figures.json")),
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
        if "senders" not in p:
            raise SystemExit(f"project {name}: no senders (the mailboxes this connector may sign as)")
        root = Path(p["root"]).expanduser().resolve()
        if not root.is_dir():
            raise SystemExit(f"project {name}: root {root} is not a directory")
        poke = p.get("poke", {})
        vault = None
        if p.get("vault"):
            vault = Path(p["vault"]).expanduser().resolve()
            if not vault.is_dir():
                raise SystemExit(f"project {name}: vault {vault} is not a directory")
        projects[name] = Project(
            name=name,
            root=root,
            senders=list(p["senders"]),
            poke_map=dict(poke.get("map", {})),
            no_poke=list(poke.get("skip", p["senders"])),
            vault=vault,
            vault_exclude=list(p.get("vault_exclude", [])),
            queue=str(p.get("queue", "runs")),
            vault_stem=str(p.get("vault_stem", "vault")),
            owner=p.get("owner"),
            file_roots=file_roots,
            old_names={str(k): str(v) for k, v in (p.get("old_names") or {}).items()},
            factory=p.get("factory_toml"),
            figures=p.get("figures"),
        )
    return Config(
        host=raw.get("host", "127.0.0.1"),
        port=int(raw.get("port", 8765)),
        public_hosts=list(raw.get("public_hosts", [])),
        timezone=raw.get("timezone", zones[0] if zones else "UTC"),
        projects=projects,
        tmux_bin=raw.get("tmux_bin", "tmux"),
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


# the review of #40, item 8: a factory's settings are read again when its factory.toml changes, so a name
# `factory mailbox new` adds to [mcp] senders may sign without a restart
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
    return p


def _inside(base: Path, target: Path) -> Path:
    """Resolve target and refuse anything that escapes base (symlinks included)."""
    real = target.resolve()
    base_real = base.resolve()
    if real != base_real and base_real not in real.parents:
        raise MailError("path escapes the allowed folder")
    return real


def _mailboxes(p: Project) -> list[str]:
    """`ls` is the authority (README, Layout). Underscore and dot dirs, and the run-request queue, are not mailboxes."""
    return sorted(
        d.name for d in p.root.iterdir()
        if d.is_dir() and not d.name.startswith(("_", ".")) and NAME_RE.match(d.name) and d.name != p.queue
    )


def _mailbox_dir(p: Project, mailbox: str) -> Path:
    if not NAME_RE.match(mailbox):
        raise MailError(f"bad mailbox name {mailbox!r}")
    if mailbox == p.queue:
        raise MailError(f"{mailbox}/ is the run-request queue, not a mailbox: only a trade or the inspector files a "
                        "run request, and never through the MCP server")
    d = p.root / mailbox
    if not d.is_dir():
        raise MailError(f"no mailbox {mailbox!r} in project {p.name}; ls shows: {_mailboxes(p)}")
    return _inside(p.root, d)


_slugify = letterfile.slugify


def _one_line(text: str, limit: int = 200) -> str:
    """For header fields and pokes: no newlines, no control characters."""
    t = re.sub(r"[\x00-\x1f\x7f]+", " ", text).strip()
    return t[:limit]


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


def _kit_poke(p: Project, mailbox: str, text: str) -> str:
    """v18.7 (K1.4): a factory project's poke is the kit's own (bin/fleetagent.poke), so the usage gate holds it as it
    holds every other poke: while the gate is shut the letter is filed and the poke waits for the watcher."""
    kit_bin = str(KIT / "bin")
    if kit_bin not in sys.path:
        sys.path.insert(0, kit_bin)
    import factory_config
    import fleetagent
    import fleetwatch
    import halt
    config = _FACTORIES.get(p.factory)
    if config is None:
        config = _FACTORIES[p.factory] = factory_config.load(p.factory)
    stems = [stem for stem in config.agents if config.mailbox(stem) == mailbox]
    if not stems:
        return "not poked: no agent reads the mailbox %s" % mailbox
    refused = halt.door(config)       # V20, the halt (H2): the letter is filed; nothing is typed until the resume
    if refused:
        return "POKE OWED: " + refused
    if fleetwatch.gate_is_shut(config):
        return "POKE OWED: the usage gate is shut; the watcher pokes about waiting mail once it opens"
    said = fleetagent.poke(config, stems[0], None, None, line=text)
    return "POKE OWED: " + said if said.startswith("poke owed") else said


def _poke(p: Project, mailbox: str, text: str) -> str:
    if p.skips_poke(mailbox):
        return "not poked: this mailbox is read by a person or a claude.ai session, not a tmux agent"
    if p.factory:
        return _kit_poke(p, mailbox, text)
    # the explicit project form keeps its own poke this release
    target = p.poke_map.get(mailbox, mailbox)
    tmux = CONFIG.tmux_bin
    try:
        has = subprocess.run([tmux, "has-session", "-t", f"={target.split(':')[0]}"],
                             capture_output=True, timeout=5)
        if has.returncode != 0:
            return f"POKE OWED: no tmux session {target!r} is running; poke when it next starts"
        sys.path[:0] = [p for p in (str(KIT / "bin"),) if p not in sys.path]
        import typist     # v20.3 (K1): the kit's one sender: text, a pause, Enter, the box read back
        outcome, detail = typist.line(tmux, target, target.split(":")[0], text, pause=0.5, tries=3)
        if outcome != typist.SUBMITTED:
            return f"POKE OWED: the line did not go in ({outcome}); poke {target!r} by hand"
        return f"poked tmux:{target}"
    except (OSError, subprocess.SubprocessError) as e:
        return f"POKE OWED: tmux failed ({e.__class__.__name__}); poke {target!r} by hand"


# ---------------------------------------------------------------- server

INSTRUCTIONS = """\
The factory's MCP server: a factory's mail, its vault and listed folders read-only, its figures, and tools for a
design session. Every tool takes `project` (call list_projects). Call status first: where things stand, in under 2 KB.
Mail, by the factory's protocol (mail/PROTOCOL.md):
- Sign as YOUR OWN name (`sender`), one [mcp] senders allows. Never as another agent. A new name gets a mailbox from
  the owner (`factory mailbox new`); no tool makes one.
- `asking_for` must begin with one of: a fix in your repo | a decision |
  awareness, no action | a reply | a vault update (to vault only).
  Work packages and inspections are never sent from here.
- Say what you want the reader to do near the top; anchor claims with path:line.
- A reply goes in the ORIGINAL SENDER's mailbox, with in_reply_to = mailbox/filename.
- Letters are never edited or deleted. A correction is a new letter.
- handled() moves a letter from YOUR inbox to your handled/ ONLY after you have acted on it.
  Reply first if a reply was asked for. Never file a letter just to empty the inbox.
- No secrets, credentials or personal data in letters.
Read beyond your own mail only what your work needs. This is a rule, not a check: nothing here asks who you are.
Vault and files: read-only, live; lists and searches answer 20 at a time (offset pages, count_only gives the total).
Only the vault agent changes the vault; if a page is wrong, write to vault, or send a ruling or a package (rule,
propose), which the vault applies as written. Secrets, keys and .git are never served.
The unplanned board (unplanned): every open gap, who has it and since when, and the kit's coverage rows.
Figures (status, usage, efficiency, agents, mail_flow, tasks, orders, runs, times): small answers from the figures
the dashboard shows; each says when it was taken, and when it is cut, which filter narrows it.
"""

mcp = MCPServer("factory", instructions=INSTRUCTIONS, version="0.1.0")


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
    """List the factories this server serves, and which mailboxes this connector may sign as."""
    return {
        name: {"senders_allowed": p.senders, "mailboxes": _mailboxes(p), "file_roots": sorted(p.file_roots)}
        for name, p in CONFIG.projects.items()
    }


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


@tool()
def send_letter(
    project: str,
    sender: str,
    to: Union[str, list[str]],
    subject: str,
    asking_for: str,
    body: str,
    component: Optional[str] = None,
    in_reply_to: Optional[str] = None,
    wo: Optional[int] = None,
    slug: Optional[str] = None,
    poke: bool = True,
    task: Optional[str] = None,
) -> dict:
    """File a letter in one or more inboxes, then poke each recipient.

    sender:      your own session name (must have a mailbox, e.g. claude_design).
    to:          a mailbox, or a list (one letter filed in each, e.g. ["planner", "vault"]).
                 A trade's components are addressed through the trade; name the part in `component`.
    asking_for:  begins with a README stem, prose may follow ("a reply, by Friday").
    in_reply_to: mailbox/filename of the letter you are answering.
    task:        the board's task the letter is about (t212, or its full name); its number goes in the filename after the
                 sender, its name in a Task: line, so a hold on the board traces to this file. A goal's name works too.
    wo:          the work order's number (27): it goes in the filename in the task's place, for the order says its task.
    slug:        optional filename slug; otherwise built from the subject.
    body:        markdown, no header block (the server writes it). Keep it short; link paths.
    """
    p = _project(project)

    # --- who is signing
    if not NAME_RE.match(sender) or not p.may_act_as(sender):
        raise MailError(f"{sender!r} is not a name this connector may sign as; allowed: {p.senders}")
    _mailbox_dir(p, sender)   # replies come back here, so it must exist

    # --- recipients
    recipients = [to] if isinstance(to, str) else list(to)
    recipients = list(dict.fromkeys(r.strip() for r in recipients if r.strip()))
    if not recipients:
        raise MailError("no recipient")
    for r in recipients:
        if r == "everybody":
            raise MailError("everybody/ holds edit-in-place broadcasts, not letters; not sent from here")
        if r in p.old_names:                     # v17.3 (K4): nothing delivers an old name's folder
            raise MailError(f"{r!r} is an old name: nothing delivers its folder; send to {p.old_names[r]!r} instead")
        _mailbox_dir(p, r)

    # --- fields
    subject = _one_line(subject)
    asking_for = _one_line(asking_for, 300)
    if not subject:
        raise MailError("subject is required")
    stem = next((s for s in ASKING_FOR_STEMS if asking_for.lower().startswith(s)), None)
    if stem is None:
        raise MailError(f"asking_for must begin with one of: {list(ASKING_FOR_STEMS)}")
    if stem in FORBIDDEN_STEMS:
        raise MailError(f"'{stem}' is never sent from a design session; send the goal to vault instead")
    if stem == "a vault update" and recipients != ["vault"]:
        raise MailError("'a vault update' goes to vault only")
    if stem in ISSUES_ONLY and recipients != [ISSUES]:
        raise MailError(f"'{stem}' goes to {ISSUES} only, the millwright's mailbox")
    if stem == EMERGENCY and (sender != p.vault_stem or recipients != [p.owner]):
        raise MailError("'an emergency' is the vault's alone, to the owner; a design session's goes to the vault")
    if sender == p.vault_stem and p.owner in recipients and stem != EMERGENCY:
        today = datetime.now(TZ).strftime("%Y-%m-%d")
        box = p.root / p.owner
        prefix = f"{today}-{sender}-"
        sent = [n for d in (box, box / "handled") if d.is_dir() for n in os.listdir(d) if n.startswith(prefix) and n.endswith(".md")]
        if sent:
            raise MailError(f"the vault sends the owner one letter a day, its digest ({sent[0]}), unless it asks 'an emergency'")
    if len(body.encode()) > MAX_BODY:
        raise MailError(f"body over {MAX_BODY // 1024} KB; put large output in a repo and link the path")
    if in_reply_to:
        in_reply_to = _one_line(in_reply_to, 300)
        _inside(p.root, p.root / in_reply_to)
    if component:
        component = _one_line(component, 80)
    if task is not None and names.kind_of(task) not in ("tasks", "goals"):
        raise MailError(f"task {task!r} is not a task or a goal of the board (like t212, p3-t212-work_room or p3-clock)")
    if task is not None:
        task = _named_now(p, task)
    if wo is not None and (isinstance(wo, bool) or not isinstance(wo, int) or wo < 1):
        raise MailError(f"wo {wo!r} is not a work-order number")

    # --- file it: letterfile.write names it (hooks/mailnames.py), exclusive create, never overwrites (v17.1, K5: the one writer, which the monitor's Reply uses too)
    try:
        written = letterfile.write(str(p.root), sender, recipients, subject, asking_for, body, datetime.now(TZ),
                                   component=component, in_reply_to=in_reply_to, task=task, wo=wo, slug=slug)
    except letterfile.WriteError as e:
        raise MailError(str(e))
    filed = []
    for r, name in written:
        entry = {"mailbox": r, "file": f"{r}/{name}"}
        if poke:
            # the path only: every part of it is the server's own (folder, mailbox name, slug), so nothing the caller
            # wrote is typed into a terminal; the subject stays in the letter
            entry["poke"] = _poke(p, r, f"New mail: {p.root / r / name}")
        else:
            entry["poke"] = "POKE OWED: poke=False was passed"
        filed.append(entry)

    return {"filed": filed, "name": written[0][1]}


@tool()
def handled(project: str, mailbox: str, letter: str) -> dict:
    """Move a letter you have ACTED ON from your inbox to your own handled/ folder.

    mailbox: your own mailbox (the one you sign as). Only your own inbox can be handled.
    letter:  the filename at the mailbox root. If a package folder of the same name sits beside
             it, the folder moves with it. Never edits, never overwrites. Reply first if one was asked.
    """
    p = _project(project)
    if not p.may_act_as(mailbox):
        raise MailError(f"you may only handle your own inbox; this connector acts as {p.senders}")
    d = _mailbox_dir(p, mailbox)

    letter = letter.strip().rstrip("/")
    if "/" in letter or "\\" in letter:
        raise MailError("give the filename at the mailbox root, not a path")
    if not letter.endswith(".md"):
        letter += ".md"
    if letter == "README.md":
        raise MailError("README.md is not a letter")
    src = _inside(d, d / letter)
    if not src.is_file():
        raise MailError(f"{mailbox}/{letter} is not outstanding (already handled, or misspelt)")

    hd = d / "handled"
    hd.mkdir(exist_ok=True)          # every inbox has a handled/ (README, Layout)
    moves = [(src, hd / letter)]
    pkg = d / src.stem
    if pkg.is_dir():
        moves.append((_inside(d, pkg), hd / src.stem))

    clash = [str(dst.relative_to(p.root)) for _, dst in moves if dst.exists()]
    if clash:
        raise MailError(f"already present in handled/, nothing moved: {clash}")

    done = []
    for s_, dst in moves:
        os.rename(s_, dst)           # same filesystem: atomic, no copy
        done.append(f"{mailbox}/handled/{dst.name}{'/' if dst.is_dir() else ''}")
    return {"moved": done}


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
    return any(fnmatch.fnmatchcase(r, g) for g in p.vault_exclude)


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


def _not_found(path: str) -> MailError:
    return MailError(f"no such file or folder: {path!r}")


def _file_root(p: Project, root: str) -> Path:
    base = p.file_roots.get(root)
    if base is None:
        raise MailError(f"project {p.name} serves no file root {root!r}; listed: {sorted(p.file_roots)}")
    return base


def _served(base: Path, path: str) -> Path:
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
    if _never(real.relative_to(base).parts) or not real.exists():
        raise _not_found(path)
    return real


def _binary(f: Path) -> bool:
    with open(f, "rb") as h:
        return b"\x00" in h.read(8192)


def _walk(base: Path, under: Path, depth: int = 0):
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
            if (real != base and base not in real.parents) or _never(real.relative_to(base).parts) or not real.exists():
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
    folder = _served(base, path)
    if not folder.is_dir():
        raise MailError(f"not a folder: {path!r}; read it with files_read")
    out = []
    for f, real, is_dir in _walk(base, folder, max(1, min(depth, 4))):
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
    f = _served(base, path)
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
    under = _served(base, path)
    try:
        pat = re.compile(query if regex else re.escape(query), re.IGNORECASE)
    except re.error as e:
        raise MailError(f"bad regex: {e}")
    hits, files_hit = [], set()
    found = [(under, under, False)] if under.is_file() else _walk(base, under)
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
           stage: Optional[str] = None, trade: Optional[str] = None) -> dict:
    return _figures(project, "orders", status=status, agent=agent, held=held, stage=stage, trade=trade)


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


def _poked(project: str, sent: dict) -> dict:
    """A letter a design tool filed is poked as any letter is (the kit's poke, held while the gate is shut)."""
    p = _project(project)
    box, name = sent["file"].split("/", 1)
    return dict(sent, poke=_poke(p, box, f"New mail: {p.root / box / name}"))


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
    """The phase as rows: each task, what it waits for, its rank, its component and trade; the goal's `## Operations`.
    Read-only."""
    return _design(project, design_tools.plan, _named_now(_project(project), goal))


@tool()
def questions(project: str, sender: str, goal: Optional[str] = None, offset: int = 0) -> dict:
    """Every open question in the vault you (sender) have not yet ruled on, of one goal when named, 20 at a time
    (offset pages; total says how many), each as one packet (the question, its options, the vault's default, what it
    touches, what undoing it costs); the provisional decisions you are to confirm; and the gaps escalated to the owner
    (escalated: what is missing, what it holds), which a ruling settles. At most 4 KB an answer."""
    return _design(project, design_tools.questions, sender, goal=_named_now(_project(project), goal), offset=offset)


@tool()
def rule(project: str, sender: str, question: Optional[str] = None, confirm: Optional[list[str]] = None,
         overturn: Optional[str] = None, answer: Optional[str] = None) -> dict:
    """Answer one question (question + answer), confirm a list of provisional decisions (confirm), or overturn one
    with a ruling (overturn + answer): one letter to the vault in the form it applies as written."""
    return _poked(project, _design(project, design_tools.rule, sender, question=question, confirm=confirm,
                                   overturn=overturn, answer=answer))


@tool()
def propose(project: str, sender: str, subject: str, cover: str, changes: Optional[list[dict]] = None,
            sections: Optional[list[dict]] = None) -> dict:
    """Changes to vault pages as one package with its cover letter, to the vault: changes is [{page, text}], each a
    page's whole new text. It arrives whole or not at all; the vault applies it. A spec page that exists changes by a
    change order instead: sections is [{page, block, new, heading, added, changed: [{old, new}], removed,
    prose: [{old, new}]}], each requirement a list item ending in its ID (method/change-orders.md)."""
    return _poked(project, _design(project, design_tools.propose, sender, subject, cover, changes, sections=sections))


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
