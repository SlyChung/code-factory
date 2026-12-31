"""v2.0.0 (part 3, K1): the orders' own copies, as the write fence reads them. The kit makes them (bin/copies.py).

A space whose orders each work in a copy of their own is written, in its own folder, by the kit alone; a copy is written by the agent
whose order it is, while that order is picked. The board's record of the orders is <layout.vault>/Board/record/orders/, a file for each,
{"id", "agent", "status", "task", "copy": {"space", "name"}}. Standard library only: the pinned fence imports it.
"""
import glob
import json
import os
import re

import names as naming

# git's verbs that reach past the copy a command runs in: into the space's other branches, its settings, or another machine
GIT_PAST = ("worktree", "update-ref", "symbolic-ref", "push", "send-pack", "http-push", "svn", "p4", "remote", "submodule", "gc", "prune", "pack-refs", "filter-branch",
            "replace", "fast-import", "maintenance")


def past(verb, rest):
    """Whether a git command reaches past the copy it runs in."""
    if any(a.startswith("--ignore-o") for a in rest):                        # --ignore-other-worktrees: another copy's branch, or the space's
        return True
    if verb in ("checkout", "switch", "branch"):                             # a branch made anew, moved, renamed or taken away
        short = r"-[ad-zAD-Z0-9]*[BC].*" if verb != "branch" else r"-[A-Za-z]*[fmMcCdD][A-Za-z]*"      # -B and -C take a name, glued on too
        long = ("--force-",) if verb != "branch" else ("--forc", "--mo", "--cop", "--d")         # git takes any beginning only one of its own has
        return any(a.startswith(long) or re.fullmatch(short, a) for a in rest)
    if verb == "reflog" and rest[:1] in (["expire"], ["delete"], ["drop"], ["write"]):            # the stash is one of them
        return True
    if verb == "stash":                                                      # one for all the space's copies: another order's work is in it
        return rest[:1] not in (["list"], ["show"])
    if verb in ("fetch", "pull"):                                            # into a branch, the space's own too with -u
        words = [a for a in rest if not a.startswith("-")]
        return any(a.startswith("--update-h") or re.fullmatch(r"-[A-Za-z]*u[A-Za-z]*", a) for a in rest) or any(":" in w for w in words[1:])
    if verb == "remote":                                                     # its one option may stand before what it does, as in `remote -v add`
        rest = [a for a in rest if a not in ("-v", "--verbose")]
    if verb in ("worktree", "remote", "submodule") and (not rest or rest[0] in ("list", "show", "get-url", "status", "summary")
                                                        or verb == "submodule" and rest[0] == "update"):      # its own checkout of one
        return False
    if verb in ("subtree", "lfs"):
        return "push" in rest
    return verb in GIT_PAST


def on(config, name):
    """Whether a space's orders each work in a copy of their own (bin/copies.on)."""
    s = (getattr(config, "spaces", None) or {}).get(name)
    return bool(s) and (config.board["own_copies"] if s["own_copies"] is None else s["own_copies"])


def top(config):
    return os.path.realpath(config.at_root(config.layout["copies_dir"]))


def under(path, base):
    return path == base or path.startswith(base + os.sep)


def in_space(config, real):
    """Where a file of a copy is in its space's own folder, or None: it is in no copy."""
    if getattr(config, "layout", None) is None or not under(real, top(config)):
        return None
    parts = os.path.relpath(real, top(config)).split(os.sep)
    s = (getattr(config, "spaces", None) or {}).get(parts[0])
    return os.path.join(s["dir"], *parts[2:]) if s and len(parts) > 2 else None


def space_at(config, real):
    """The space whose own folder holds this real path, or None."""
    return next((n for n, s in (getattr(config, "spaces", None) or {}).items() if under(real, s["dir"])), None)


def _folder(config):
    return os.path.join(config.vault_dir, "Board", "record", "orders")


def _read(path):
    with open(path, encoding="utf-8") as h:
        got = json.load(h)
    if not isinstance(got, dict):
        raise ValueError("%s is no order" % path)
    return got


def order_of(config, space, name):
    """The order whose copy of a space has this name, or None. Raises ValueError when the record cannot be read (the fence fails closed)."""
    n, folder = naming.number_in("orders", name), _folder(config)
    try:
        for f in os.listdir(folder) if n is not None else ():
            if f.endswith(".json") and naming.number_in("orders", f[:-5]) == n:
                o = _read(os.path.join(folder, f))
                c = o.get("copy") or {}
                if (c.get("space"), c.get("name")) == (space, name):
                    return o
    except FileNotFoundError:
        return None
    except OSError as problem:
        raise ValueError("the board's record cannot be read: %s" % problem)
    return None


def works_in_place(config, space, agent):
    """Whether an agent has an order picked in a space that works in its own folder: one begun before copies were on."""
    folder = _folder(config)
    try:
        for f in os.listdir(folder):
            if f.endswith(".json"):
                o = _read(os.path.join(folder, f))
                if o.get("agent") == agent and o.get("status") == "picked" and o.get("task") and not o.get("copy"):
                    for at in glob.glob(os.path.join(glob.escape(os.path.dirname(folder)), "tasks", "*", glob.escape(o["task"]) + ".json")):
                        its = (_read(at).get("front") or {}).get("component")
                        if its == "owner":                                   # a chore of the owner's: its order names the space, or any of its room's is
                            its = o.get("repo") or (space if config.spaces[space].get("room") == agent else None)
                        if its == space:
                            return True
    except FileNotFoundError:
        return False
    except OSError as problem:
        raise ValueError("the board's record cannot be read: %s" % problem)
    return False


PENDING = "pending-requirements.txt"      # a space's list of requirements whose tests have no code yet (testing/factory_req.py)


def pins(config):
    return os.path.join(config.at_root(config.layout["tools_dir"]), "copies", "by-agent")


def pinned(config, sub, name):
    """The copy a subagent works in: the first it wrote to, kept in <tools_dir>/copies/by-agent/<its id>. name: the one it would write to now
    (`<order>#<phase>` for an order in two phases)."""
    folder = pins(config)
    at = os.path.join(folder, "".join(c for c in str(sub) if c.isalnum() or c in "-_")[:80] or "none")
    try:
        os.makedirs(folder, exist_ok=True)
        try:
            with open(at, "x", encoding="utf-8") as h:
                h.write(name)
            return name
        except FileExistsError:
            with open(at, encoding="utf-8") as h:
                return h.read().strip() or name
    except OSError as problem:
        raise ValueError("which copy this subagent works in cannot be kept: %s" % problem)
