"""spaces.py -- the repositories of a factory, each a space: [spaces.<name>] in factory.toml says its room, its folder, its
branch, its test command, how many orders it takes at once and the paths in it that always count as strict (v2.0.0, part 2,
K1). hooks/factory_config.py reads and checks the table (Config.spaces); what depends on the folders themselves is here.

A task names a space (its `component`), and the space says which agent gets the order: the one whose room it is in. A
repository in a room's folder that no entry names takes no order, and `factory check` names it. Standard library only.
"""
import json
import os
import re


def is_repository(path):
    """Whether a folder is a repository of its own: its .git is a folder (linked)."""
    return os.path.isdir(os.path.join(path, ".git"))


def linked(path):
    """Whether a folder is part of a repository that is elsewhere, a linked worktree or a submodule: its .git is a file."""
    return os.path.isfile(os.path.join(path, ".git"))


def has_branch(path, branch):
    """Whether a repository has that branch, or is new and will: it is on it, with no commit yet."""
    import copies
    return copies.git(path, "show-ref", "--verify", "--quiet", "refs/heads/" + branch).returncode == 0 or \
        copies.git(path, "symbolic-ref", "--quiet", "HEAD").stdout.strip() == "refs/heads/" + branch


def found(config):
    """[(name, its settings)] for each space whose folder is a repository, as factory.toml lists them; never a link."""
    return [(n, s) for n, s in config.spaces.items() if is_repository(s["dir"]) and os.path.realpath(s["dir"]) == s["dir"]]


def name_of(config, path):
    """The name of the space whose folder this is, or None."""
    path = os.path.realpath(path)
    return next((n for n, s in config.spaces.items() if s["dir"] == path), None)


def room_of(config, name):
    """The agent that gets a space's orders, or None: no such space."""
    return (config.spaces.get(name) or {}).get("room")


def why_not(config, name):
    """Why a space takes no order, or None: it does."""
    s = config.spaces.get(name)
    if s is None:
        return "%s is no space of this factory: the owner adds it with `factory repo-new`, or writes [spaces.%s] for a repository " \
               "that is there" % (name, name)
    if os.path.realpath(s["dir"]) != s["dir"]:
        return "the folder of the space %s is a link, or in one, to %s: a space's repository is in its room's own folder (%s)" % (
            name, os.path.realpath(s["dir"]), s["dir"])
    if not os.path.isdir(s["dir"]):
        return "the folder of the space %s is missing: %s" % (name, s["dir"])
    if linked(s["dir"]):
        return "the folder of the space %s is part of another repository, a worktree or a submodule, and its merges would be that one's: " \
               "%s" % (name, s["dir"])
    if not is_repository(s["dir"]):
        return "the folder of the space %s is no git repository: %s" % (name, s["dir"])
    return None


def _in_a_space(config, front, who):
    """Whether a task's work is in a space: a trade's is, and that of an agent this factory has no more. Settings that name no
    spaces (a reader's own few) can tell of none."""
    if getattr(config, "spaces", None) is None:
        return False
    return who not in (None, config.owner_mailbox) and (front.get("component") not in ("vault", "owner")
                                and (config.agents.get(who) or {"type": "trade"})["type"] == "trade")


def holds(config, front, who, what):
    """Why an order (what: its name) of a task waits on its space, or None. front: the task's. The vault's work and the owner's are
    in none."""
    if front is None or not _in_a_space(config, front, who):
        return None
    name = front.get("component")
    if who not in config.agents:
        return "%s waits: %s is no agent of this factory: its task is given to another first" % (what, who)
    if not name:
        return "%s waits: its task names no space: it is given one first, component=<space>" % what
    why = why_not(config, name)
    if why:
        return "%s waits: %s" % (what, why)
    if room_of(config, name) != who:
        return "%s waits: %s is in %s's room now, not %s's: its task is given to %s first" % (
            what, name, room_of(config, name), who, room_of(config, name))
    return None


def to_put_right(config, front, who, tid):
    """What the planner does so that a task held by its space (holds) is held no more, or None: only the owner can. It gives a task
    that names no space one, and one whose space is in another room now to the agent there."""
    if front is None or not _in_a_space(config, front, who):
        return None
    name = front.get("component")
    if not name:
        return "it names no space: give it one first, `factory board set %s component=<space>`, with owner=<its room> too where " \
               "that is another agent's" % tid
    if why_not(config, name) is None and room_of(config, name) != who:
        return "its space, %s, is in %s's room now: `factory board set %s owner=%s` first" % (name, room_of(config, name), tid,
                                                                                             room_of(config, name))
    return None


def under(top, spaces=(), skip=lambda folder: False):
    """Each repository at any depth in a folder, itself among them, but the ones `spaces` lists. A repository's own folders are not
    looked in, nor a hidden one, a link, a linked worktree or a submodule; a repository that holds one of `spaces` is a room's folder kept in git, and no space."""
    out = []
    for folder, names, _ in os.walk(top):
        if skip(folder) or folder in spaces or linked(folder):
            names[:] = []
        elif is_repository(folder) and not any(d.startswith(folder + os.sep) for d in spaces):
            names[:] = []
            out.append(folder)
        else:
            names[:] = sorted(n for n in names if not n.startswith("."))
    return out


def unlisted(config):
    """[(repository, room)]: each repository in a room's folder that no [spaces.<name>] names; never the vault, nor what is another
    agent's."""
    mine = {s["dir"] for s in config.spaces.values()}
    vault = os.path.realpath(config.vault_dir)
    out = []
    for stem, a in config.agents.items():
        if a["type"] == "trade":
            for top in [a["dir"]] + a["also_dirs"]:
                out += [(repo, stem) for repo in under(os.path.realpath(config.at_root(top)), mine, lambda folder: (
                    folder == vault or config.agent_of(folder) != stem)) if (repo, stem) not in out]
    return out


PAGE = "CLAUDE.md"


def page(config, name, commit=None, copy=None):
    """v2.0.0 (part 2, K3): a space's page, its repository's CLAUDE.md, as it stands (in an order's copy, where one is given) or as a
    commit has it, or None: there is none.
    Without the import line of an agent whose folder the repository is: that is the agent's own."""
    import copies
    import importline
    folder = copy if copy and os.path.isdir(copy) else config.spaces[name]["dir"]
    if commit:
        r = copies.raw(folder, "cat-file", "blob", "%s:%s" % (commit, PAGE))
        text = r.stdout.decode("utf-8", "replace") if r.returncode == 0 else None
    else:
        try:
            with open(os.path.join(folder, PAGE), encoding="utf-8", errors="replace") as h:
                text = h.read()
        except OSError:
            text = None
    text = "\n".join(l for l in (text or "").split("\n") if not importline.is_import(l)).strip()
    return text or None


def check_page(config, name):
    """What `factory check` says of a space's page: [(rule, line)]."""
    text, most = page(config, name), config.board["page_words"]
    if text is None:
        return [("space.no-page", "spaces.%s has no page: write its repository's %s (what it does, what others rely on, what is "
                 "forbidden, how to test it, known traps)" % (name, PAGE))]
    out, n = [], len(text.split())
    if n > most:
        out.append(("space.page-long", "the page of spaces.%s is %d words, past board.page_words, %d: every subagent sent there "
                    "reads it" % (name, n, most)))
    import copies
    if copies.on(config, name) and page(config, name, commit="refs/heads/" + config.spaces[name]["branch"]) != text:
        out.append(("space.page-uncommitted", "the page of spaces.%s is not on its branch %s as it stands in %s, and every order's copy is "
                    "made from the branch: commit it there" % (name, config.spaces[name]["branch"], config.spaces[name]["dir"])))
    if re.search(r"(?:^|\s)_\(", text):
        out.append(("space.page-blank", "the page of spaces.%s still holds the template's blanks, _(...)_: write what they ask for, or "
                    "take them out" % name))
    return out


def check(config):
    """What `factory check` says of the spaces. -> [(rule, line)]"""
    out = [("space.unlisted", "%s is a repository in %s's folder that no [spaces.<name>] names: it takes no order until one does" % (
        repo, room)) for repo, room in unlisted(config)]
    for name, s in config.spaces.items():
        why = why_not(config, name)
        if why:
            out.append(("space.missing", "%s: it takes no order" % why))
            continue
        if not has_branch(s["dir"], s["branch"]):
            out.append(("space.no-branch", "%s has no branch %s, the one spaces.%s says its merges are watched on: set its `branch`" % (
                s["dir"], s["branch"], name)))
        if s["test"] is None:
            out.append(("space.no-test", "spaces.%s has no `test`: the command that runs its whole suite" % name))
        out += check_page(config, name)
    return out


def tasks_astray(config, rec):
    """[(rule, line)]: each task of the board not done whose agent and space do not go together: its space is gone from
    factory.toml, or is another's room now. A record's reader calls it, so a board is read once."""
    import names
    out = []
    for tid, task in sorted(rec.tasks.items(), key=lambda kv: names.sort_key(kv[0])):
        front = task.get("front") or {}
        space, who = front.get("component"), names.owner(tid)
        if front.get("state") == "done" or not _in_a_space(config, front, who):
            continue
        room = room_of(config, space)
        if room is None:
            out.append(("space.unknown", "%s names %s, which is no space: it takes no order" % (tid, space or "no space")))
        elif room != who:                                       # moved, or its agent is retired
            out.append(("space.moved", "%s is in %s, %s's room now: factory board set %s owner=%s" % (tid, space, room, tid, room)))
    return out


def table(name, room, folder=None, branch=None, test=None):
    """The text of a space's entry for factory.toml. folder: left out where it is the room's folder and the name."""
    lines = ["", "[spaces.%s]" % name, "room = %s" % json.dumps(room)]
    for key, value in (("dir", folder), ("branch", branch), ("test", test)):
        if value is not None:
            lines.append("%s = %s" % (key, json.dumps(value, ensure_ascii=False)))
    return "\n".join(lines) + "\n"


def as_name(folder):
    """A folder's last part made into a space's name, or None."""
    name = re.sub(r"[^a-z0-9_-]+", "-", os.path.basename(folder.rstrip(os.sep)).lower()).strip("-_")
    return name if re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", name) else None
