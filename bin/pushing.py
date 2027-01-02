"""pushing.py -- v2.0.0 (part 3, K3): what the kit merged goes to each space's remote.

After a merge, and whenever a space's branch or a version's tag (bin/projectversion.py) is ahead of what was pushed, the watcher begins
`pushing.py work <space>` for each space, through the root-owned helper (bin/fleet-push), which alone can read the key. A failed push stops
no work: it is tried again, after 5 minutes, then 10, up to an hour, and is red on Health once it has failed for board.push_red_hours. Before
a push, what no push has carried is scanned as a merge is (merging.scan), so what the owner committed there himself is looked at too; what
the scan finds is not pushed, and the vault and the owner are told the place and the kind.

    factory push                 each space's remote, what is pushed and what waits, and the key's last day
    factory push setup           the owner's: the helper, what it may push (spaces.<name>.remote) and its sudoers line, by sudo
    factory push key [--expires YYYY-MM-DD|never]     the owner's: the same, then the key, asked for and never shown

The key: a fine-grained personal access token of GitHub's, for the repositories chosen, with Contents (and Workflows, where a space has
any) read and write. GitHub's deploy keys are each for one repository; a token covers many, and lasts up to a year, so the owner says its last
day here. State: <tools_dir>/pushing/state.json. Standard library only.
"""
import contextlib
import datetime
import fcntl
import getpass
import hashlib
import json
import os
import re
import shlex
import stat
import subprocess
import sys
import time

BEGAN = time.time()             # before any file of the kit is read (restarts.read_whole)

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [p for p in (HERE, os.path.join(os.path.dirname(HERE), "hooks")) if p not in sys.path]
import copies  # noqa: E402

FIRST_RETRY, LAST_RETRY = 300, 3600
KEY_DAYS = 7                 # the key's last days, on Health
ROOT = 0, 0                  # its user and its group
MOST_TOLD = 50               # places named in one letter
RUNNING = []


def folder(config):
    return config.at_root(os.path.join(config.layout["tools_dir"], "pushing"))


def read_state(config):
    try:
        with open(os.path.join(folder(config), "state.json"), encoding="utf-8") as h:
            data = json.load(h)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def write_state(config, state):
    os.makedirs(folder(config), exist_ok=True)
    at = os.path.join(folder(config), "state.json")
    with open(at + ".tmp", "w", encoding="utf-8") as h:
        json.dump(state, h, indent=1, sort_keys=True)
    os.replace(at + ".tmp", at)


@contextlib.contextmanager
def changed(config):
    """The state, to be changed: written when it is left. Each space has a process of its own, and they share this file."""
    os.makedirs(folder(config), exist_ok=True)
    with open(os.path.join(folder(config), "state.lock"), "a") as h:
        fcntl.flock(h, fcntl.LOCK_EX)
        state = read_state(config)
        before = json.dumps(state, sort_keys=True)
        yield state
        if json.dumps(state, sort_keys=True) != before:
            write_state(config, state)


def _of(state, name):
    return state.setdefault("spaces", {}).setdefault(name, {})


@contextlib.contextmanager
def only_one(config, name):
    """Yields whether this space's push is ours: a slow one holds no other space's back."""
    os.makedirs(folder(config), exist_ok=True)
    with open(os.path.join(folder(config), "space-%s.lock" % name), "a") as h:
        try:
            fcntl.flock(h, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            yield False
            return
        yield True


# ---------------------------------------------------------------- what is root's

def push_dir(config):
    """Root's folder of this factory's pushes: the settings, the key, and a bare repository for each space."""
    import fleetkit
    return os.path.join(fleetkit.dispatch_dir(config), "push", folder_name(config.slug))


def folder_name(slug):
    return re.sub(r"[^A-Za-z0-9_-]+", "-", slug)


def sudoers_file(config):
    return os.path.join(config.ops["sudoers_dir"], "code-factory-fleet-push-" + folder_name(config.slug))


def places(config):
    """Where all that setup makes stands."""
    return [push_dir(config), config.ops["push_bin"], sudoers_file(config)]


def wanted(config):
    """What the helper is to go by, as factory.toml says now: {space: {dir, branch, remote}}. Only a space whose orders have copies: in
    any other the branch holds what nobody has confirmed yet."""
    return {n: {"dir": s["dir"], "branch": s["branch"], "remote": s["remote"]} for n, s in config.spaces.items() if s["remote"] and copies.on(config, n)}


def _kept_back(config):
    return [n for n, s in config.spaces.items() if s["remote"] and not copies.on(config, n)]


def _begun_there(config, names):
    """{space: an order begun in its own folder, before copies were on, that is not over}: what is on the branch may be half done, so it
    waits. One withdrawn is over when what replaces it is: that one puts right what it left there. One that ended with none (a punch-list order denied for good)
    holds nothing: what it left is the branch's since, and every order after it was built and tested on that (OPEN.md, Q46)."""
    if not names:
        return {}
    import board
    import places
    if not board.exists(config.vault_dir):              # not converted yet: no order was ever picked from it
        return {}
    rec, out = board.load(config.vault_dir), {}
    for o in rec.orders.values():
        if not o.get("picked_at") or o.get("copy") or not places.is_work(o):
            continue
        name = places.repo_of(rec, o)                  # None: it names no space, and may be in any of its room's
        held = [n for n in names if name == n or name is None and config.spaces[n]["room"] == o.get("agent")]
        if not held:
            continue
        seen = {o["id"]}
        while o.get("status") == "withdrawn" and o.get("replaced_by") in rec.orders and o["replaced_by"] not in seen:
            o = rec.orders[o["replaced_by"]]
            seen.add(o["id"])
        if o.get("status") not in ("done", "withdrawn"):
            out.update((n, o["id"]) for n in held)
    return out


def put_there(config):
    """What was last installed for the helper to go by: {"spaces", "key": {"put", "expires"} or None}, or {}."""
    try:
        with open(os.path.join(push_dir(config), "settings.json"), encoding="utf-8") as h:
            data = json.load(h)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def installed(config):
    """The same, or None: not set up."""
    return put_there(config) or None if os.path.exists(config.ops["push_bin"]) else None


def _host(remote):
    """The host the key is shown to, or None: a folder takes none."""
    return remote.split("/")[2] if remote.startswith("https://") else None


def _keyed(root, remote):
    """Whether what is installed can reach that remote: it is a folder, or there is a key for its host."""
    return _host(remote) in (None, (((root or {}).get("key")) or {}).get("host"))


def hosts(config):
    """The hosts the spaces' remotes take a key on: one may have it."""
    return sorted({_host(s["remote"]) for s in wanted(config).values()} - {None})


def keyless(config):
    """Those of them that what is installed has no key for."""
    return [h for h in hosts(config) if h != (((installed(config) or {}).get("key")) or {}).get("host")]


def helper_text(config):
    with open(os.path.join(HERE, "fleet-push"), encoding="utf-8") as h:
        text = h.read()
    at = push_dir(config)
    if text.count('PUSH_DIR = "@PUSH_DIR@"') != 1 or not re.match(r"/[A-Za-z0-9._/-]+\Z", at):
        _lib().refuse("the push helper cannot be filled in with %s" % at)
    return text.replace('PUSH_DIR = "@PUSH_DIR@"', 'PUSH_DIR = "%s"' % at)


def helper_due(config):
    """The helper's text where one is installed and is not this release's; else None. `factory apply kit` renews it."""
    import fleetkit
    now = fleetkit.installed_text(config.ops["push_bin"])
    text = helper_text(config) if now is not None else None
    return text if text != now else None


def _lib():
    import fleetlib
    return fleetlib


# ---------------------------------------------------------------- what is owed

def tags(config, repo, tip):
    """The versions' tags on what the branch holds: {its name: the object it is}."""
    got = copies.git(repo, "for-each-ref", "--format=%(refname:strip=2) %(objectname)", "--merged", tip, "refs/tags/v*")
    return {t: sha for t, sha in (line.split() for line in got.stdout.splitlines()) if re.match(r"v\d+\.\d+\.\d+\Z", t)}


def owed(config, state=None):
    """[(space, the branch's commit, its version tags, {name: object})] of each space the last push did not carry whole."""
    state, out = read_state(config) if state is None else state, []
    for name, s in wanted(config).items():
        tip = copies.commit(s["dir"], "refs/heads/" + s["branch"])               # None: it cannot be read, and the push says so
        mine, had = tags(config, s["dir"], tip) if tip else {}, (state.get("spaces") or {}).get(name) or {}
        if tip is None or had.get("remote") != s["remote"] or had.get("pushed") != tip or mine.items() - (had.get("tags") or {}).items():
            out.append((name, tip, mine))
    return out


def _wait(had):
    return min(LAST_RETRY, FIRST_RETRY * 2 ** max(0, (had.get("tries") or 1) - 1))


def set_up(config, root=None):
    """The spaces the helper can push now: what is installed says of each what factory.toml does, and there is a key where it takes one."""
    root = root or installed(config) or {}
    return [n for n, s in wanted(config).items() if (root.get("spaces") or {}).get(n) == s and _keyed(root, s["remote"])]


def _installed_at(config):
    """When the owner last changed what the helper goes by: a failure before that says nothing of a try since."""
    times = [0]
    for name in ("settings.json", "key.json"):
        with contextlib.suppress(OSError):
            times.append(os.stat(os.path.join(push_dir(config), name)).st_mtime)
    return max(times)


def due(config, now, state=None):
    state = read_state(config) if state is None else state
    out, ready, since = [], set_up(config), _installed_at(config)
    for name, tip, mine in owed(config, state):
        had = (state.get("spaces") or {}).get(name) or {}
        if name not in ready:
            continue
        # what the scan found is not looked for again at each commit: the whole history may be scanned each time
        if had.get("why") and (had.get("allows") == config.spaces[name]["scan_allows"] if had.get("found") else had.get("tip") == tip) and had.get("remote_tried") == config.spaces[name]["remote"] and \
                since <= (had.get("tried") or 0) and now - (had.get("ended") or had.get("tried") or 0) < _wait(had):
            continue
        out.append((name, tip, mine))
    begun = _begun_there(config, [n for n, _, _ in out])
    return [x for x in out if x[0] not in begun]


def pushed(config, name, at=None):
    """{space: the commit its remote has}: what of the spaces has left this machine, so none whose remote is a folder. Of `name`, the space that
    asks, it is what its own remote has, or `at`, which is scanned already."""
    had = (read_state(config).get("spaces") or {}).get(name) or {}
    own = at or (had.get("pushed") if had.get("remote") == config.spaces[name]["remote"] else None)
    return dict({n: had["pushed"] for n, had in (read_state(config).get("spaces") or {}).items()
            if had.get("pushed") and n in config.spaces and had.get("remote") == config.spaces[n]["remote"] and _host(had["remote"])}, **{name: own})


def _looked_for(config, name):
    """What a scan goes by, as one word: what the space allows, the factory's files of secrets as they are on the disk, and what this release
    looks for."""
    import merging
    import outgoing
    files = [merging.KEY_RE.pattern.decode(), merging.DATA_NAMES, repr(merging.DATA_STARTS), merging.MOST_BYTES]
    for path in sorted(outgoing.secret_files(config)):
        with contextlib.suppress(OSError):
            info = os.stat(path)
            files.append([path, info.st_mtime_ns, info.st_size])
    return hashlib.sha256(json.dumps([config.spaces[name]["scan_allows"], files]).encode()).hexdigest()


def _since(config, name, had):
    """The commit scanned last for that remote and found clean, or else the one pushed there last, where the branch still holds it; None: then
    all of it is scanned. What the repository says of
    `origin` is not asked: that may be old, and anything that runs in a copy can write it."""
    s = config.spaces[name]
    clean = had.get("clean") or {}
    for said in (clean.get("at") if clean.get("for") == s["remote"] and clean.get("under") == _looked_for(config, name) else None, had.get("pushed") if had.get("remote") == s["remote"] else None):
        sha = copies.commit(s["dir"], said) if said else None
        if sha and copies.git(s["dir"], "merge-base", "--is-ancestor", sha, "refs/heads/" + s["branch"]).returncode == 0:
            return sha
    return None


# ---------------------------------------------------------------- the push

def through_helper(config, name):
    """Run the helper for one space. -> (what it pushed, None) or (None, why not)"""
    env = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "LANG", "LC_ALL", "USER", "LOGNAME")}
    try:
        got = subprocess.run(["sudo", "-n", config.ops["push_bin"], name], stdin=subprocess.DEVNULL, capture_output=True, text=True, env=env,
                             errors="replace", cwd="/")
    except OSError as problem:
        return None, "the helper cannot be run: %s" % problem
    if got.returncode == 0:
        with contextlib.suppress(ValueError, IndexError):
            return json.loads(got.stdout.strip().splitlines()[-1]), None
    said = [line for line in got.stderr.splitlines() if line.strip()]
    return None, (said[-1] if said else "the helper ended with %d" % got.returncode).replace("fleet-push: ", "")[:400]


def not_carried(folder, tip):
    """Why no push takes a repository as it is, or None."""
    if copies.git(folder, "rev-parse", "--is-shallow-repository").stdout.strip() != "false":           # what is cut off would be scanned by nobody
        return "%s holds its history cut short, or git cannot say: `git -C %s fetch --unshallow`" % (folder, shlex.quote(folder))
    lfs = copies.git(folder, "grep", "-qE", r"(^|\s)filter=lfs(\s|$)", tip, "--", ".gitattributes", "*/.gitattributes")
    if lfs.returncode != 1:
        return "it keeps files in Git LFS, which the kit's push does not carry: push it yourself, and take its remote out" if lfs.returncode == 0 else \
            "git cannot read %s: %s" % (folder, lfs.stderr.strip()[-200:])
    return None


def push(config, name, tip, now):
    """Push one space, at the commit scanned here: what its branch gets meanwhile goes with the next. -> what became of it."""
    import halt
    import merging
    state = read_state(config)
    had = (state.get("spaces") or {}).get(name) or {}
    s = config.spaces[name]
    if tip is None:
        return _failed(config, name, tip, "its branch %s cannot be read in %s: `branch` in factory.toml is wrong, or git cannot open the folder" % (s["branch"], s["dir"]), now)
    why = not_carried(s["dir"], tip)
    if why:
        return _failed(config, name, tip, why, now)
    before, under = _since(config, name, had), _looked_for(config, name)          # as it is before the scan reads it
    mine = tags(config, s["dir"], tip)                 # before the helper reads them: one made meanwhile goes with the next push
    known = dict(had.get("tags") or {}) if had.get("remote") == s["remote"] else {}
    new = dict(mine.items() - known.items())
    if before != tip or new:
        try:
            found = [] if before == tip else merging.scan(config, name, s["dir"], before, tip, libraries=False, pushed=pushed(config, name, before))      # a submodule's own commits go with no push of the space's
            found += _in_tags(config, name, new, tip, pushed(config, name, tip))
        except (merging.Waits, copies.Refused) as problem:
            return _failed(config, name, tip, str(problem), now)
        found = [(merging._printable(place), kind) for place, kind in found]
        if found:
            why = "the scan found what must not leave this machine: " + "; ".join("%s: %s" % f for f in found[:5]) + (
                " and %d more" % (len(found) - 5) if len(found) > 5 else "")
            told, said = set(had.get("told") or []), ["%s: %s" % f for f in found]
            unsaid = [w for w in said if w not in told]
            if unsaid and _tell(config, name, unsaid):
                told |= set(unsaid[:MOST_TOLD])          # the rest are named in the next letter
            return _failed(config, name, tip, why, now, found=True, told=sorted(told))
    if before != tip:                                  # a push that fails now is tried again without another scan
        with changed(config) as state:
            _of(state, name)["clean"] = {"at": tip, "for": s["remote"], "under": under}
    if halt.door(config):                              # said while it was scanned: it stays owed, and nothing failed
        return "not pushed: the factory is halted"
    if (put_there(config).get("spaces") or {}).get(name) != wanted(config).get(name):         # the helper goes by that: it was not scanned for another remote
        return "not pushed: what it goes by was changed meanwhile, and the next try goes by that"
    why = _hand_over(s["dir"], tip, mine)
    done, why = (None, why) if why else through_helper(config, name)
    if done is not None and done["branch"] != tip:
        done, why = None, "the helper pushed %s, not what was scanned" % done["branch"][:12]
    if done is None:
        return _failed(config, name, tip, why, now)
    still = {k: had[k] for k in ("failing", "tip", "tries") if k in had} if done["elsewhere"] or done["refused"] else {}          # it goes on failing
    with changed(config) as state:
        state["spaces"][name] = {"remote": s["remote"], "pushed": done["branch"], "at": now, **still,
                                 "tags": {t: sha for t, sha in (known if done["refused"] else dict(known, **mine)).items() if t not in done["elsewhere"]}}
    if done["refused"]:
        return _failed(config, name, tip, "its branch is pushed, but its versions' tags are not: %s" % done["refused"], now)
    if done["elsewhere"]:
        return _failed(config, name, tip, "its branch is pushed, but its remote has %s on something else, and nothing is forced: delete the wrong one, "
                       "there or in %s" % (", ".join(done["elsewhere"]), s["dir"]), now)
    return "pushed %s%s" % (done["branch"][:12], " with " + ", ".join(done["tags"]) if done["tags"] else "")


def _hand_over(repo, tip, mine):
    """Say to the helper what was scanned, and nothing else: refs/push/scanned/branch, and a ref for each tag's object. -> why not, or None"""
    had = copies.git(repo, "for-each-ref", "--format=%(refname)", "refs/push/").stdout.split()
    want = dict({"refs/push/scanned/tags/" + t: sha for t, sha in mine.items()}, **{"refs/push/scanned/branch": tip})
    got = copies.git(repo, "update-ref", "--stdin", input="".join(["delete %s\n" % r for r in had if r not in want] + ["update %s %s\n" % w for w in want.items()]))
    return "git cannot write in %s: %s" % (repo, got.stderr.strip()[-200:]) if got.returncode else None


def _in_tags(config, name, mine, tip, pushed):
    """[(place, kind)] of each version tag with a message of its own that holds what must not leave: the tag is pushed whole."""
    import merging
    where, shapes, out = config.spaces[name]["dir"], merging.shapes_of(config, name, tip, pushed) if mine else None, []
    for tag, sha in sorted(mine.items()):
        if "tag/" + tag in config.spaces[name]["scan_allows"]:
            continue
        while sha:                                            # one with no message is no object of its own; one may stand on another
            kind = copies.git(where, "cat-file", "-t", sha)
            got = copies.raw(where, "cat-file", "tag", sha) if kind.stdout.strip() == "tag" else None
            if kind.returncode or got is not None and got.returncode:
                raise merging.Waits("git cannot read the tag %s in %s: %s" % (tag, where, (kind if got is None else got).stderr[-200:]))
            if got is None:
                break
            if shapes.search(got.stdout.partition(b"\n\n")[2]):
                out.append(("the message of the tag " + tag, "a key, or a value of one of the factory's secret files"))
                break
            sha = got.stdout.split(b"\n", 1)[0].decode().replace("object ", "")
    return out


def _failed(config, name, tip, why, now, found=False, **more):
    with changed(config) as state:
        had = _of(state, name)
        again = had.get("tip") == tip or had.get("found") and found
        had.update(more, why=why, found=found, tip=tip, allows=config.spaces[name]["scan_allows"], tried=now, remote_tried=config.spaces[name]["remote"],
                   tries=(had.get("tries") or 0) + 1 if again else 1, failing=had.get("failing") or now)
        for k in ("begun", "ended"):
            had.pop(k, None)
    return "not pushed: " + why


def _tell(config, name, found):
    """The vault's letter of what the scan found. -> whether it is written: one that is not is tried again with the push."""
    import fleetagent
    import fleetwatch
    import floor
    try:
        path = floor.send(config, config.vault_stem, "push-found.md", "push-found", None, None,
                          {"vault": config.vault_stem, "space": name, "found": "\n".join("- " + f for f in found[:MOST_TOLD]) + (
                              "\n- and %d more" % (len(found) - MOST_TOLD) if len(found) > MOST_TOLD else "")}, poke=lambda to, line: None)
    except Exception:
        return False
    with contextlib.suppress(Exception):               # under a shut gate no session is given a turn: the mail pass tells of it after
        if not fleetwatch.gate_is_shut(config, time.time()):
            fleetagent.poke(config, config.vault_stem, None, path)
    return True


def _settle(config, name, now):
    """Only with only_one's lock: a try that began and never said how it ended was killed, and has failed. A space that owes nothing now (its
    branch put back to what was pushed) has no failure to show, and one whose remote is another now, or gone, has none there yet."""
    had = (read_state(config).get("spaces") or {}).get(name) or {}
    if had.get("begun"):
        _failed(config, name, had["begun"]["tip"], "the last try ended before it could say how: see %s" % os.path.join(folder(config), "log"), had["begun"]["at"])
        with changed(config) as state:                 # when it ended nobody knows: the wait is from here
            _of(state, name)["ended"] = now
    state = read_state(config)
    had = (state.get("spaces") or {}).get(name) or {}
    if had.get("why") and (had.get("remote_tried") != config.spaces[name]["remote"] or name not in [n for n, _, _ in owed(config, state)]):
        with changed(config) as state:
            state["spaces"][name] = {k: v for k, v in _of(state, name).items() if k in ("remote", "pushed", "at", "tags")}


def work(config, now=None, clock=time.time, only=None):
    """Push each space that is due, or that one, one after another. -> [(space, what became of it)]"""
    import halt
    out = []
    for name in [only] if only else list(wanted(config)):
        with only_one(config, name) as mine:
            if not mine:
                continue
            at = clock() if now is None else now
            _settle(config, name, at)
            tip = next(([tip] for n, tip, _ in due(config, at) if n == name), None)
            if tip is None or halt.door(config):
                continue
            with changed(config) as state:
                _of(state, name)["begun"] = {"at": at, "tip": tip[0]}
            began = time.monotonic()
            try:
                out.append((name, push(config, name, tip[0], at)))
            except Exception as problem:             # one space's trouble keeps no other from its push, and Health has it
                out.append((name, _failed(config, name, tip[0], "%s: %s" % (type(problem).__name__, problem), at)))
            took = time.monotonic() - began
            with changed(config) as state:
                _of(state, name).pop("begun", None)
                if took > FIRST_RETRY / 5:             # a long try: the wait to the next is from its end
                    _of(state, name)["ended"] = at + took
    return out


def start_work(config, name):
    env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
    os.makedirs(folder(config), exist_ok=True)
    with open(os.path.join(folder(config), "log"), "a", encoding="utf-8") as log:
        RUNNING.append(subprocess.Popen([sys.executable, os.path.abspath(__file__), "work", name], stdin=subprocess.DEVNULL, stdout=log,
                                        stderr=subprocess.STDOUT, start_new_session=True, env=dict(env, FACTORY_TOML=config.path)))


# ---------------------------------------------------------------- the watcher's, and Health

def _in_use(config, root):
    """The key put in, where a space's remote is on its host; else None: how long one lasts that nothing uses matters to nobody."""
    key = (root or {}).get("key")
    return key if key and key.get("host") in {_host(s["remote"]) for s in wanted(config).values()} else None


def key_words(config, now, root=None):
    """(what Health says of the key, whether it is past), or None: it is good, or there is none to speak of."""
    key = _in_use(config, installed(config) if root is None else root)
    last = (key or {}).get("expires")
    if not last:
        return None
    left = (datetime.date.fromisoformat(last) - datetime.datetime.fromtimestamp(now, datetime.timezone.utc).date()).days
    if left <= 0:
        return "the key the pushes use ended on %s: `factory push key` with a new one" % last, True
    return ("the key the pushes use ends on %s, in %d day%s: `factory push key` with a new one" % (last, left, "" if left == 1 else "s"), False) \
        if left <= KEY_DAYS else None


def lines(config, now, state=None):
    """[(which, red, what)] for Health."""
    import halt
    state, out, want, root = read_state(config) if state is None else state, [], wanted(config), installed(config)
    out += [("kept " + n, False, "%s is not pushed: its orders work in its own folder (own_copies is off), so its branch holds what nobody has confirmed. "
             "Push it yourself, or take its remote out" % n) for n in _kept_back(config)]
    if not want:
        return out
    out += [("begun " + n, False, "%s is not pushed until %s is over: it began in the space's own folder, before orders had copies" % (n, o))
            for n, o in sorted(_begun_there(config, [n for n, _, _ in owed(config, state)]).items())]
    unset = [n for n, s in want.items() if ((root or {}).get("spaces") or {}).get(n) != s]
    if unset:
        out.append(("setup", False, "nothing of %s is pushed: the push helper does not go by what factory.toml says of it yet: the owner runs `factory push setup`" % (
            ", ".join(unset))))
    hosts = sorted({_host(s["remote"]) for s in want.values() if not _keyed(root, s["remote"])}) if root is not None else []
    if hosts:
        out.append(("no key", False, "nothing is pushed to %s: there is no key for it. The owner runs `factory push key`" % ", ".join(hosts)))
    key = key_words(config, now, root)
    if key:
        out.append(("key", key[1], key[0]))
    for name in want:
        had = (state.get("spaces") or {}).get(name) or {}
        if had.get("why"):
            hours = halt.elapsed(config, had["failing"], now) / 3600           # a halt stops the pushes too
            out.append(("space " + name, hours >= config.board["push_red_hours"] or bool(had.get("found")), "%s is not pushed to %s since %d hour%s: %s" % (
                name, config.spaces[name]["remote"], hours, "" if int(hours) == 1 else "s", had["why"])))
    return out


def stands(config, cause, now):
    return any(which == cause.get("of") and red == (cause["kind"] == "push red") for which, red, _ in lines(config, now))


def pushing_pass(config, now, start=None):
    """The watcher's: what is owed goes, by a process of its own, and Health has what does not. -> [(name, what)]"""
    import floor
    import halt
    import merging
    import repair
    import restarts
    RUNNING[:] = [p for p in RUNNING if p.poll() is None]
    for name in config.spaces:
        with only_one(config, name) as mine:
            if mine:
                _settle(config, name, now)
    state, out = read_state(config), []
    if not wanted(config) and not _kept_back(config):
        if not state.get("said") and os.path.exists(os.path.join(merging.folder(config), "merged.jsonl")):      # once: a factory works with none
            floor.find(config, "push", "no space has a remote (spaces.<name>.remote), so what is merged stays on this machine", now,
                       cause={"kind": "push once", "until": now + 86400})
            with changed(config) as state:
                state["said"] = now
        return out
    for which, red, what in lines(config, now, state):
        floor.find(config, "push " + which, what, now, cause={"kind": "push red" if red else "push", "of": which})
    restarts.tell_not_read(config, now)
    for name, _, _ in due(config, now, state) if not halt.door(config) and not repair.not_whole(config) else ():
        with only_one(config, name) as mine:
            pass
        if mine:
            (start or start_work)(config, name)
            out.append((name, "its push begun"))
    return out


# ---------------------------------------------------------------- the owner's commands

def _sudo(args, text=None):
    got = subprocess.run(["sudo"] + args, input=text, text=True) if text is not None else subprocess.run(["sudo"] + args)
    if got.returncode:
        raise _lib().Failed("sudo %s failed (exit %d)" % (args[0], got.returncode))


def _others_could_change(path):
    """The folder above that path that somebody but root could put another file in, or None. Whoever can may put his own there, for sudo to run."""
    above, look = set(), [os.path.normpath(path)]
    while look:                                       # as it is written, and where each link on the way leads
        at = os.path.dirname(look.pop())
        while at not in above:
            above.add(at)
            if os.path.islink(at):
                look.append(os.path.join(os.path.normpath(os.path.join(os.path.dirname(at), os.readlink(at))), "x"))
            with contextlib.suppress(FileNotFoundError):              # one not there yet is made by root
                info = os.stat(at)
                if info.st_uid not in (0, ROOT[0]) or not info.st_mode & stat.S_ISVTX and (
                        info.st_mode & 0o002 or info.st_mode & 0o020 and info.st_gid not in (0, ROOT[1])):
                    return at
            at = os.path.dirname(at)
    return None


def put(text, path, mode):
    """Install the text as root's file, over a pipe: a file of the owner's own, on the way, any agent could change before root reads it."""
    _sudo(["install", "-o", "root", "-g", "root", "-m", mode, "/dev/stdin", path], text)


def setup(config, key=None):
    """Install what is root's: the helper, its settings and its sudoers line, each where it differs. key: {"key", "expires", "put"}, or None."""
    import fleetkit
    at, want, had = push_dir(config), wanted(config), put_there(config)
    fleetkit.check_registry(fleetkit.read_registry(fleetkit.registry_path(config)), config)          # first: what goes below is not another factory's
    if not want and _kept_back(config):
        _lib().refuse(_no_remote(config) + "; what is installed stays as it is")
    if not want:
        return _taken_away(config)
    keyed = hosts(config)
    if len(keyed) > 1:
        _lib().refuse("the spaces' remotes are on %s: there is one key, and it is shown to one host only" % " and ".join(keyed))
    if key and not keyed:
        _lib().refuse("no space's remote takes a key: each is a folder, and `factory push setup` is enough")
    key = dict(key, host=keyed[0]) if key else None
    kept = had.get("key") if (had.get("key") or {}).get("host") in {_host(s["remote"]) for s in config.spaces.values() if s["remote"]} else None
    user = getpass.getuser()
    if user == "root":
        _lib().refuse("run it as the user the factory runs as, not as root")
    if not re.match(r"[A-Za-z_][A-Za-z0-9_.-]*\Z", user):
        _lib().refuse("the user's name %r cannot be written in a sudoers line" % user)
    for what, path in (("ops.push_bin", config.ops["push_bin"]), ("ops.dispatch_dir", at)):
        open_at = _others_could_change(path)
        if open_at:
            _lib().refuse("%s is %s, and %s is not root's alone: anyone who can write there could have root run his own program, or read the key. "
                          "Set it in a folder that only root can write in, or where this one is root's and a group may write in it, `sudo chmod g-w,o-w %s`" % (
                              what, config.ops[what[4:]], open_at, open_at))
    done = []
    _sudo(["install", "-d", "-o", "root", "-g", "root", "-m", "0755", os.path.dirname(at), at])
    text = helper_text(config)
    if fleetkit.installed_text(config.ops["push_bin"]) != text:
        put(text, config.ops["push_bin"], "0755")
        done.append("the helper %s" % config.ops["push_bin"])
    said = {"spaces": want, "key": {k: key[k] for k in ("put", "expires", "host")} if key else kept}
    if had.get("key") and not kept and not key:
        _sudo(["rm", "-f", "--", os.path.join(at, "key.json")])
        done.append("nothing for the key: no space's remote is on %s any more, so it is taken away" % had["key"].get("host"))
    if key:
        put(json.dumps(key), os.path.join(at, "key.json"), "0600")
        done.append("the key")
    if said != {k: had.get(k) for k in said} or not had:
        put(json.dumps(said, indent=1, sort_keys=True) + "\n", os.path.join(at, "settings.json"), "0644")
        done.append("what it pushes: " + ", ".join("%s to %s" % (n, s["remote"]) for n, s in want.items()))
    line = "%s ALL=(root) NOPASSWD: %s\n" % (user, config.ops["push_bin"])
    rule = sudoers_file(config)
    if subprocess.run(["sudo", "grep", "-qxF", line.strip(), rule], capture_output=True).returncode:
        if subprocess.run(["sudo", "visudo", "-cf", "-"], input=line, text=True, capture_output=True).returncode:      # before it is where sudo reads it
            raise _lib().Failed("sudo does not take the line %r, so it was not put in" % line.strip())
        put(line, rule, "0440")
        done.append("the sudoers line %s" % rule)
    return done


def _no_remote(config):
    off = _kept_back(config)
    return "%s is not pushed by the kit: its orders work in its own folder (own_copies is off)" % ", ".join(off) if off else \
        "no space has a remote: write spaces.<name>.remote in %s first" % config.path


def _taken_away(config):
    """No space has a remote any more: what is root's goes, the key first."""
    at = push_dir(config)
    if not os.path.lexists(at) and not os.path.lexists(config.ops["push_bin"]):
        _lib().refuse(_no_remote(config))
    _sudo(["rm", "-rf", "--", at, sudoers_file(config), config.ops["push_bin"]])         # his own eyes may not see into sudo's folder
    return ["nothing: no space has a remote, so the key, the helper and its sudoers line are taken away"]


def _last_day(said, today):
    if said == "never":
        return None
    try:
        day = datetime.date.fromisoformat(said)
    except ValueError:
        _lib().refuse("--expires is the key's last day, YYYY-MM-DD, or never")           # not what was typed: it may be the key, and refusals are logged
    if day <= today:
        _lib().refuse("a key that ends on %s is over" % said)
    return day.isoformat()


def show(config, now):
    state, want, root = read_state(config), wanted(config), installed(config)
    waits, off = {name for name, _, _ in owed(config, state)}, _kept_back(config)
    for name in config.spaces:
        had = (state.get("spaces") or {}).get(name) or {}
        done = had.get("pushed") if name in want and had.get("remote") == want[name]["remote"] else None
        print("%-20s %s" % (name, "not pushed by the kit: own_copies is off there" if name in off else "no remote: what is merged stays on this machine" if name not in want else "%s, %s%s" % (
            want[name]["remote"], "pushed at %s" % done[:12] if done else "nothing pushed yet",
            "" if name not in waits else "; NOT PUSHED since: " + had["why"] if had.get("why") else "; more waits for the next push")))
    for _, _, what in lines(config, now):
        print(what)
    if _in_use(config, root) and not key_words(config, now, root):
        print("the key: put in %s, %s" % (root["key"]["put"], "its last day %s" % root["key"]["expires"] if root["key"]["expires"] else "with no last day"))


USAGE = "usage: factory push [show] | setup | key [--expires YYYY-MM-DD|never]"


def log_args(argv):
    """What of a command the factory's log keeps: a key typed there by mistake is not in it."""
    known = ("show", "setup", "key", "--expires", "never")
    return [a if a in known or re.match(r"\d{4}-\d\d-\d\d\Z", a) else "(not kept)" for a in argv]


def body(argv, ctx):
    config, now = _lib().config(), time.time()
    if argv in ([], ["show"]):
        show(config, now)
    elif argv == ["setup"]:
        done = setup(config)
        print("\n".join("installed: " + d for d in done) or "nothing to change")
    elif argv[:1] == ["key"] and (len(argv) == 1 or len(argv) == 3 and argv[1] == "--expires"):
        if not wanted(config):
            _lib().refuse(_no_remote(config))
        today = datetime.datetime.fromtimestamp(now, datetime.timezone.utc).date()
        said = argv[2] if len(argv) == 3 else input("the key's last day (YYYY-MM-DD, or never): ").strip()
        last = _last_day(said, today)
        key = getpass.getpass("the key (not shown): ").strip()
        if not re.match(r"[\x21-\x7e]{20,}\Z", key):
            _lib().refuse("that is no key: a GitHub token is one word, %d characters or more" % 20)
        done = setup(config, {"key": key, "expires": last, "put": today.isoformat()})
        print("\n".join("installed: " + d for d in done))
        print("the watcher pushes at its next pass; `factory push` says how it went")
    else:
        _lib().refuse(USAGE)


def main(argv):
    import versions
    if len(argv) != 2 or argv[0] != "work":
        print("usage: pushing.py work <space>: the watcher begins it", file=sys.stderr)
        return 2
    why = versions.in_a_session()
    if why:
        print("pushing.py: refused: %s: the kit pushes" % why, file=sys.stderr)
        return 2
    config = _lib().config()
    if argv[1] not in wanted(config):
        return 0
    import restarts
    why = restarts.read_whole(config, "pushing", BEGAN)
    if why:
        print("pushing.py: not begun: %s; the watcher begins it again" % why, flush=True)
        return 0
    for name, what in work(config, only=argv[1]):
        print("%s %s: %s" % (time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), name, what), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
