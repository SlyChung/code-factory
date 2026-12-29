"""tracker.py -- v2.0.0 (part 5, K1): the owner's tracker, whichever one it is. Standard library only.

The kit names no tracker. factory.toml's [tracker] says where one is and which of its tools does each of six things:
post a line of progress, put up a notice, take one down, list the deliveries waiting, fetch one's document, close one.
bin/trackermcp.py speaks to it; nothing else in the kit knows how. Code talks to the tracker, never an agent: the key
is in a file the owner writes from his own shell (`factory tracker key`), which the read hook refuses every agent.

What is to be posted is kept in <tools_dir>/tracker/posts.json, one entry a key, and sent from there by a pass of the
watcher's that runs beside it (a slow tracker holds nothing up). The rules:
  one notice a key, updated and never repeated; a new line of progress takes the place of one still waiting;
  the entry says `sent` before the call is made, so a post whose answer never came is known: it is looked for where the
  settings say how (find), and otherwise never sent again: the owner is told it may be up;
  a notice waiting past tracker.mail_after_minutes goes to the owner's own mailbox and is not posted as well;
  with no tracker set every notice goes there at once. Nothing else in the factory waits on any of it.
Everything passes bin/outgoing.py's reading first: a text it refuses stays in the factory, in the owner's mailbox.

`factory tracker key | check | status`: the owner's. `python3 bin/tracker.py pass`: the watcher's.
"""
import contextlib
import datetime
import fcntl
import hashlib
import json
import os
import re
import subprocess
import sys
import time

BIN = os.path.dirname(os.path.realpath(__file__))
for _p in (BIN, os.path.join(os.path.dirname(BIN), "hooks")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import trackermcp  # noqa: E402
from trackermcp import Down, Lost, Refused, Trouble  # noqa: E402

FOLDER = "tracker"                       # under <tools_dir>
RETRY = 5 * 60                           # seconds between two tries of a tracker that is down, or of a post refused
LOOK_AFTER = 10 * 60                     # ... before a post whose answer was lost is looked for: it may still be landing
REFUSALS = 5                             # a notice that cannot be taken down is let go after this many
KEPT = 14 * 86400                        # a line of progress sent is remembered this long
PLACE_RE = re.compile(r"\{([a-z_]+)\}")


# ---------------------------------------------------------------- the settings, as used

def is_set(config):
    return bool(config.tracker.get("adapter"))


def folder(config):
    return os.path.join(config.at_root(config.layout["tools_dir"]), FOLDER)


def posts_path(config):
    return os.path.join(folder(config), "posts.json")


def key_of(config):
    """The key the owner put in. Down when there is none that can be read."""
    try:
        with open(config.at_root(config.tracker["key_file"]), encoding="utf-8") as h:
            key = h.read(65536).strip()
    except (OSError, UnicodeError) as problem:
        raise Down("the tracker's key cannot be read (%s): `factory tracker key` puts one in" % type(problem).__name__) from None
    if not usable(key):
        raise Down("the tracker's key file holds no key: `factory tracker key` puts one in")
    return key


def usable(key):
    return bool(key) and key.isascii() and key.isprintable() and " " not in key


def client(config):
    t, key = config.tracker, key_of(config)
    header = (t["key_header"], t["key_value"].replace("{key}", key)) if t["key_header"] else None
    return trackermcp.Client(t["url"].replace("{key}", key), header, key, t["timeout_seconds"])


def fill(args, values):
    """The settings' args with each {name} put in: a text that is only {name} becomes the value itself."""
    if isinstance(args, dict):
        return {k: fill(v, values) for k, v in args.items()}
    if isinstance(args, list):
        return [fill(v, values) for v in args]
    if not isinstance(args, str):
        return args
    whole = PLACE_RE.fullmatch(args)
    if whole and whole.group(1) in values:
        return values[whole.group(1)]
    return PLACE_RE.sub(lambda m: str(values.get(m.group(1), m.group())), args)


NOTHING = object()


def pick(answer, path):
    """What the answer holds at a dotted path (tasks.0.id): NOTHING for a list too short or a null on the way, the ways
    a tracker says there is none; Refused for any other shape, which is not an answer to this question."""
    at = answer
    for part in path.split("."):
        if at is None:
            return NOTHING
        if isinstance(at, list) and part.isdigit():
            if int(part) >= len(at):
                return NOTHING
            at = at[int(part)]
        elif isinstance(at, dict) and part in at:
            at = at[part]
        else:
            raise Refused("the tracker's answer has no %s" % path)
    return NOTHING if at is None else at


def places(args):
    """The {names} used anywhere in the settings' args."""
    if isinstance(args, dict):
        return set().union(*map(places, args.values())) if args else set()
    if isinstance(args, list):
        return set().union(*map(places, args)) if args else set()
    return set(PLACE_RE.findall(args)) if isinstance(args, str) else set()


def ask(config, session, op, values):
    """One of the settings' operations -> the tracker's answer."""
    return session.call(op["tool"], fill(op["args"], values))


def token(key):
    """{key} as the tracker is given it: a word of its own, so that looking for one notice never finds another's."""
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:12]


def place(config):
    """Which tracker this is: what is up on one is nothing to another."""
    return hashlib.sha256(config.tracker["url"].encode("utf-8")).hexdigest()[:12] if is_set(config) else None


# ---------------------------------------------------------------- the record

@contextlib.contextmanager
def record(config):
    """What is to be posted and what is up, read and written back under a lock held for no longer than that."""
    path = posts_path(config)
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    with open(path + ".lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        got = read(path)
        before = json.dumps(got, sort_keys=True)
        yield got
        if json.dumps(got, sort_keys=True) != before:
            tmp = path + ".tmp"
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as h:
                json.dump(got, h, indent=1, sort_keys=True)
                h.write("\n")
                h.flush()
                os.fsync(h.fileno())
            os.replace(tmp, path)


def read(path):
    """The record; {"posts": {}} when there is none yet. One that cannot be read raises ValueError: read as empty, every
    notice would go up a second time."""
    try:
        with open(path, encoding="utf-8") as h:
            got = json.load(h)
    except FileNotFoundError:
        return {"posts": {}}
    if not isinstance(got, dict) or not isinstance(got.get("posts"), dict):
        raise ValueError("%s is not the tracker's record" % path)
    return got


@contextlib.contextmanager
def sender(config, wait=0):
    """One sender at a time -> True, or False when another is at it after `wait` seconds."""
    os.makedirs(folder(config), mode=0o700, exist_ok=True)
    with open(os.path.join(folder(config), "send.lock"), "a") as lock:
        until = time.monotonic() + wait
        while True:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= until:
                    yield False
                    return
                time.sleep(0.1)
        yield True


def digest(post):
    return hashlib.sha256(("%s\0%s" % (post.get("title") or "", post["text"])).encode("utf-8")).hexdigest()[:16]


def want_notice(config, key, title, text, now=None):
    """A notice wanted on the owner's tracker: put up at the next pass, or changed there when the key's is up already."""
    now = time.time() if now is None else now
    with record(config) as r:
        old = r["posts"].get(key) or {"op": "notice", "since": now}
        old.pop("own", None)
        if old.get("down"):                       # taken down, or on its way: wanted again
            old.update(since=now, mailed=None)
        new = digest({"title": title, "text": text})
        if "text" in old and (old.get("up") or {}).get("digest") == digest(old) != new:
            old["since"] = now                    # what is up is right no longer: its change starts to wait now
        old.update(title=title, text=text, down=False)
        r["posts"][key] = old


def want_progress(config, key, text, now=None):
    """A line of progress: once a key, ever; one still waiting gives way to it."""
    now = time.time() if now is None else now
    with record(config) as r:
        if key in r["posts"]:
            return
        for k in [k for k, p in r["posts"].items() if p["op"] == "progress" and not p.get("done") and not p.get("sent")]:
            del r["posts"][k]
        r["posts"][key] = {"op": "progress", "since": now, "text": text}


def settled(config, key, now=None):
    """What the notice asked is settled, however it was: it comes down at the next pass, or never goes up."""
    with record(config) as r:
        post = r["posts"].get(key)
        if post is None or post["op"] == "progress":
            return
        if post.get("up") or post.get("sent"):
            post["down"] = True
        else:
            del r["posts"][key]


# ---------------------------------------------------------------- what is to be done now

def _stuck(config, post):
    """A post whose answer was lost, with no way set to look for it."""
    return bool(post.get("sent")) and not _op(config, post).get("find")


def _op(config, post):
    return (config.tracker.get({"kit": "kit"}.get(post.get("to"), post["op"])) or {}) if is_set(config) else {}


def _next(config, post, now):
    """What this entry needs of the tracker: "look", "down", "up" or None."""
    if post.get("done") or post.get("to") == "kit":
        return None
    if post.get("sent"):
        if post["op"] == "progress":
            return "done"                         # a line lost is not worth a second try, and is never posted twice
        if not _op(config, post).get("find"):
            return "drop" if post.get("down") and post.get("mailed") else None
        return "look" if now - max(post["sent"], post.get("tried") or 0) >= LOOK_AFTER else None
    if now - (post.get("tried") or 0) < RETRY:
        return None
    up = post.get("up")
    if post.get("down"):
        return "down" if up else "drop"
    if post.get("held") == digest(post) or up and up["digest"] == digest(post):
        return None
    if not up and (post.get("own") or post.get("mailed") == digest(post)):
        return None
    return "up"


def _to_mail(config, post, now):
    """Whether this notice goes to the owner's mailbox now."""
    if post["op"] != "notice" or post.get("own") or post.get("mailed") == digest(post):
        return False
    if post.get("held") == digest(post) or _stuck(config, post):
        return True
    if post.get("down") or (post.get("up") or {}).get("digest") == digest(post):
        return False
    return not is_set(config) or now - post["since"] >= config.tracker["mail_after_minutes"] * 60


def due(config, now, r=None):
    """Whether a pass has anything to do."""
    r = read(posts_path(config)) if r is None else r
    posts = r["posts"].values()
    if any(_to_mail(config, p, now) for p in posts) or bool(r.get("unset")) == is_set(config):
        return True
    waits = now - (r.get("down") or {}).get("last", 0) < RETRY
    return is_set(config) and not waits and any(_next(config, p, now) for p in posts)


# ---------------------------------------------------------------- the pass

class Stop(Exception):
    """The tracker is down: the rest of the pass waits."""


def _answered(config, now):
    with record(config) as r:
        r.pop("down", None)


def _silent(config, now, problem):
    with record(config) as r:
        r["down"] = {"since": (r.get("down") or {}).get("since", now), "why": str(problem), "last": now}


def _change(config, key, **fields):
    """An entry's fields, written while its text may have changed under the call; None takes a field away."""
    with record(config) as r:
        post = r["posts"].get(key)
        if post is None:
            return
        for name, value in fields.items():
            if value is None:
                post.pop(name, None)
            else:
                post[name] = value


def _refused(config, key, post, now, problem):
    _change(config, key, tried=now, why=str(problem), refusals=(post.get("refusals") or 0) + 1)


def _claim(config, key, post, now):
    """The record says `sent`, before the call is made -> True; False when what is wanted changed meanwhile: the next
    pass sees to it."""
    with record(config) as r:
        live = r["posts"].get(key)
        if live is None or live.get("down") or live.get("sent") or digest(live) != digest(post):
            return False
        live.update(sent=now, sent_digest=digest(post))
        live.pop("why", None)
        return True


def _put_up(config, session, key, post, now):
    """Post one entry. True when it is up."""
    import outgoing
    said = "%s\n%s" % (post.get("title") or "", post["text"])
    why = outgoing.refusal(config, said)
    if why:
        _change(config, key, held=digest(post), why="it holds %s, and stays in the factory" % why)
        return False
    if not _claim(config, key, post, now):
        return False
    op, values = _op(config, post), {"key": token(key), "title": post.get("title") or "", "text": post["text"]}
    try:
        answer = ask(config, session, op, values)
    except Lost as problem:
        _change(config, key, why=str(problem))
        raise
    except Trouble as problem:
        _change(config, key, sent=None, sent_digest=None)
        if isinstance(problem, Refused):
            _refused(config, key, post, now, problem)
        raise
    if post["op"] == "progress":
        _change(config, key, sent=None, sent_digest=None, done=now)
        return True
    ref = None
    if op.get("id"):
        try:
            ref = pick(answer, op["id"])
        except Refused:
            pass
        ref = ref if isinstance(ref, (str, int)) and not isinstance(ref, bool) else None
    if ref is None and "id" in places(config.tracker["takedown"]["args"]) and post.get("to") != "kit":
        problem = Lost("the tracker took the notice and did not say which it is")
        _change(config, key, why=str(problem))      # as a lost answer: looked for, or the owner is told
        raise Refused(str(problem))
    _change(config, key, up={"id": ref, "digest": digest(post)}, sent=None, sent_digest=None, refusals=None, why=None,
            tried=None)
    return True


def _take_down(config, session, key, post, now):
    """True when it is down (a notice the tracker will not take down is let go after REFUSALS)."""
    try:
        ask(config, session, config.tracker["takedown"], {"id": post["up"]["id"], "key": token(key)})
    except (Refused, Lost) as problem:            # asked again later, as it does no harm twice
        if problem.status is None and isinstance(problem, Lost):
            _change(config, key, tried=now, why=str(problem))
            raise                                 # no answer at all: the tracker is down, and this one waits its turn
        _refused(config, key, post, now, problem)
        if (post.get("refusals") or 0) + 1 < REFUSALS:
            raise Refused(str(problem)) from None
    _change(config, key, up=None, refusals=None, tried=None, why=None)
    return True


def _look(config, session, key, post, now):
    """A post whose answer was lost: on the tracker, or not."""
    find = _op(config, post)["find"]
    _change(config, key, tried=now)
    ref = pick(ask(config, session, find, {"key": token(key)}), find["id"])
    if ref is NOTHING:
        _change(config, key, sent=None, sent_digest=None, tried=None, why=None)
    else:
        _change(config, key, up={"id": ref, "digest": post.get("sent_digest")}, sent=None, sent_digest=None, tried=None,
                why=None)


def _entry(config, key):
    return read(posts_path(config))["posts"].get(key)


def _work(config, session, key, now):
    """One entry brought to what is wanted of it. -> a line, or None."""
    post = _entry(config, key)
    todo = _next(config, post, now) if post else None
    if todo == "look":
        _look(config, session, key, post, now)
        post = _entry(config, key)
        todo = _next(config, post, now) if post else None
    if todo == "done":
        _change(config, key, sent=None, sent_digest=None, done=now)
        return "%s: sent, and no answer came" % key
    if todo == "drop":
        with record(config) as r:
            r["posts"].pop(key, None)
        return "%s: let go" % key if post.get("sent") else None
    if todo == "down" or todo == "up" and post.get("up"):
        _take_down(config, session, key, post, now)
        post = _entry(config, key)
        todo = _next(config, post, now) if post else None
        if todo in (None, "drop"):
            if todo:
                with record(config) as r:
                    r["posts"].pop(key, None)
            return "%s: taken down" % key
    if todo == "up" and _put_up(config, session, key, post, now):
        return "%s: up" % key
    return None


def _why_mailed(config, post):
    if post.get("held") == digest(post):
        return "It was not posted to the tracker: %s." % post["why"]
    if post.get("sent"):
        return ("It was sent to the tracker and no answer came, so it may be up there too: it is not sent again, and "
                "if it is there it is yours to take down.")
    if not is_set(config):
        return "No tracker is set (factory.toml's [tracker])."
    return "The tracker has not taken it%s." % (": %s" % post["why"] if post.get("why") else "")


def _mail(config, now, write=None):
    """The notices whose time has come, in one letter to the owner's mailbox. -> [(what, a line)]"""
    with record(config) as r:
        keys = [k for k, p in sorted(r["posts"].items(), key=lambda kp: (kp[1]["since"], kp[0])) if _to_mail(config, p, now)]
        if not keys:
            return []
        down = r.get("down") or {}
        parts = ["## %s\n\n%s\n\n%s" % (r["posts"][k]["title"], r["posts"][k]["text"], _why_mailed(config, r["posts"][k]))
                 for k in keys]
        if down and is_set(config):
            parts.insert(0, "The tracker has not answered since %s: %s." % (_when(config, down["since"]), down["why"]))
        import fleetwatch
        (write or fleetwatch.write_report)(
            config, config.owner_mailbox, "notices", "%d notice%s that would be on your tracker" % (
                len(keys), "" if len(keys) == 1 else "s"), "\n\n".join(parts) + "\n", len(keys), now, ceiling=False,
            kind="tracker_report")
        for k in keys:
            r["posts"][k]["mailed"] = digest(r["posts"][k])
            if r["posts"][k].get("down") and r["posts"][k].get("sent"):
                del r["posts"][k]                 # settled, and the owner told where to look
    return [("tracker", "%d notices in the owner's mailbox" % len(keys))]


def zone(config):
    from zoneinfo import ZoneInfo
    return ZoneInfo(config.timezone)


def _when(config, t):
    return datetime.datetime.fromtimestamp(t, zone(config)).strftime("%Y-%m-%d %H:%M")


def _moved(config, r):
    """Another tracker than the one the record is of: nothing is up there, and no id of the old one's means anything."""
    here = place(config)
    if here is None or r.get("place") == here:
        return
    if r.get("place"):
        for k, p in list(r["posts"].items()):
            if p.get("down"):
                del r["posts"][k]
            else:
                for name in ("up", "sent", "sent_digest", "tried", "refusals", "why"):
                    p.pop(name, None)
        r.pop("down", None)
    r["place"] = here


def broke(config, problem, now=None):
    """A pass that died: for Health, until one runs through."""
    with record(config) as r:
        r["broke"] = {"since": (r.get("broke") or {}).get("since", time.time() if now is None else now),
                      "why": type(problem).__name__}


def flush(config, now=None, open_client=client):
    """One pass: what is wanted, done; what waited too long, mailed. -> [(what, a line)]"""
    now = time.time() if now is None else now
    out = []
    with sender(config) as mine:
        if not mine:
            return out
        with record(config) as r:
            _moved(config, r)
            if is_set(config):
                r.pop("unset", None)
            else:
                r.setdefault("unset", now)
                r.pop("down", None)
            for k in [k for k, p in r["posts"].items() if now - (p.get("done") or p["since"]) > KEPT and (
                    p.get("done") or p.get("own") and not p.get("up") and not p.get("sent"))]:
                del r["posts"][k]
            keys = [k for k, p in sorted(r["posts"].items(), key=lambda kp: (kp[1].get("tried") or 0, kp[1]["since"], kp[0]))
                    if _next(config, p, now)]     # one that failed goes after the rest
            waits = now - (r.get("down") or {}).get("last", 0) < RETRY
        if is_set(config) and keys and not waits:
            out += _send(config, keys, now, open_client)
        out += _mail(config, now)
        with record(config) as r:
            r.pop("broke", None)                  # it ran through
        return out


def _send(config, keys, now, open_client):
    out, session = [], None
    try:
        session = open_client(config)
        session.open()
        _answered(config, now)
        for key in keys:
            session.until = session.clock() + config.tracker["timeout_seconds"]
            try:
                line = _work(config, session, key, now)
            except Refused as problem:
                line = "%s: %s" % (key, problem)
            except (Down, Lost):
                raise
            except Exception as problem:          # the kit's own fault with this one: said, and no other waits on it
                _refused(config, key, _entry(config, key) or {}, now, "the kit failed on it (%s)" % type(problem).__name__)
                line = "%s: failed: %s" % (key, type(problem).__name__)
            if line:
                out.append(("tracker", line))
    except (Down, Lost, Refused) as problem:
        _silent(config, now, problem)
        out.append(("tracker", "not: %s" % problem))
    finally:
        if session is not None:
            session.close()
    return out


def notice(config, key, title, text, to="owner", now=None):
    """Put one notice up now, for a caller that waits and does its own telling when it cannot (never mailed by the pass).
    -> True when it is up, False when it is not or when that is not known. Never raises; takes up to
    tracker.timeout_seconds. The same key again: changed when the text has (the owner's), never repeated; one whose
    answer was lost is looked for where the settings say how, and is not sent again otherwise (lost() says so).
    to="kit": the table [tracker.kit], another place of the same tracker; without one, False."""
    now = time.time() if now is None else now
    try:
        if not is_set(config) or to not in ("owner", "kit") or to == "kit" and not config.tracker.get("kit"):
            return False
        with sender(config, wait=config.tracker["timeout_seconds"]) as mine:
            if not mine:
                return False
            with record(config) as r:
                _moved(config, r)
                post = r["posts"].setdefault(key, {"op": "notice", "since": now})
                post.update(title=title, text=text, down=False, own=True, to=to)
                post = dict(post)
            up = post.get("up")
            if up and (to == "kit" or up["digest"] == digest(post)):
                return True
            if post.get("sent") and (not _op(config, post).get("find") or now - post["sent"] < LOOK_AFTER):
                return False                      # not known, or it may still be landing
            with client(config) as session:
                if post.get("sent"):
                    _look(config, session, key, post, now)
                    post = _entry(config, key)
                    if post.get("up") and (to == "kit" or post["up"]["digest"] == digest(post)):
                        return True
                if post.get("up"):
                    _take_down(config, session, key, post, now)
                return _put_up(config, session, key, _entry(config, key), now)
    except Exception:
        return False


def lost(config, key):
    """Whether this notice was sent and no answer came: it may be up."""
    try:
        return bool((_entry(config, key) or {}).get("sent"))
    except (OSError, ValueError):
        return False


# ---------------------------------------------------------------- Health

def health_at(path, set_now, tz=None):
    """What Health says: {tone, text, since} from the record, or None when there is nothing to say."""
    try:
        r = read(path)
    except (OSError, ValueError) as problem:
        return {"tone": "red", "since": None, "text": "the tracker's record cannot be read (%s): nothing is posted"
                % type(problem).__name__}

    def at(t):
        return datetime.datetime.fromtimestamp(t, tz)
    if r.get("broke"):
        return {"tone": "red", "since": at(r["broke"]["since"]).replace(microsecond=0).isoformat(), "text":
                "the tracker's pass fails since %s (%s): nothing is posted"
                % (at(r["broke"]["since"]).strftime("%Y-%m-%d %H:%M"), r["broke"]["why"])}
    if not set_now:
        if not r.get("unset"):
            return None
        return {"tone": "", "since": at(r["unset"]).replace(microsecond=0).isoformat(), "text":
                "no tracker is set since %s: notices go to the owner's mailbox" % at(r["unset"]).strftime("%Y-%m-%d %H:%M")}
    down, posts = r.get("down"), r["posts"].values()
    if down:
        return {"tone": "red", "since": at(down["since"]).replace(microsecond=0).isoformat(), "text":
                "the tracker: no answer since %s (%s); notices go to the owner's mailbox"
                % (at(down["since"]).strftime("%Y-%m-%d %H:%M"), down["why"])}
    refused = [p for p in posts if p.get("refusals")]
    if refused:
        return {"tone": "red", "since": None, "text": "the tracker refuses %d post%s: %s" % (
            len(refused), "" if len(refused) == 1 else "s", refused[0].get("why"))}
    return {"tone": "green", "since": None, "text": "the tracker: %d notice%s up" % (
        sum(1 for p in posts if p.get("up")), "" if sum(1 for p in posts if p.get("up")) == 1 else "s")}


# ---------------------------------------------------------------- the watcher's side

RUNNING = []                             # the pass this watcher started last


def start_pass(config, now):
    """The watcher's: a pass started beside it when there is something to do, never waited for. -> [(what, a line)]"""
    if RUNNING and RUNNING[0].poll() is None or not due(config, now):
        return []
    with sender(config) as free:
        if not free:                              # the last one is still at it
            return []
    env = dict(os.environ, FACTORY_TOML=config.path)
    RUNNING[:] = [subprocess.Popen([sys.executable, os.path.join(BIN, "tracker.py"), "pass"], env=env, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)]
    return []


# ---------------------------------------------------------------- the owner's commands

USAGE = "usage: factory tracker key | factory tracker check | factory tracker status"
OPS = ("progress", "notice", "takedown", "deliveries", "fetch", "close", "refuse", "kit")


def put_key(config, key):
    """Write the key whole, for the owner's eyes only."""
    path = config.at_root(config.tracker["key_file"])
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    tmp = "%s.%d.tmp" % (path, os.getpid())
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
        with os.fdopen(fd, "w", encoding="ascii") as h:
            h.write(key + "\n")
        os.replace(tmp, path)
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(tmp)
    return path


def misfits(schema, args):
    """What a tool's schema says of the args set: required ones missing, and ones it does not take."""
    given, wants = set(args), set(schema.get("required") or ())
    out = ["it needs %s" % ", ".join(sorted(wants - given))] if wants - given else []
    known = schema.get("properties")
    if isinstance(known, dict) and known and schema.get("additionalProperties") is not True and given - set(known):
        out.append("it takes no %s" % ", ".join(sorted(given - set(known))))
    return out


def check(config, out):
    """Open the tracker, read its tools, compare each operation set. Posts nothing. -> exit code."""
    if not is_set(config):
        print("no tracker is set (factory.toml's [tracker], docs/tracker.md): notices go to the owner's mailbox", file=out)
        return 1
    try:
        with client(config) as session:
            tools, bad = session.tools(), 0
            print("the tracker answers (MCP %s), %d tools" % (session.version, len(tools)), file=out)
            for name in OPS:
                op = config.tracker.get(name)
                for label, one in ((name, op), (name + ".find", (op or {}).get("find"))):
                    if not one:
                        continue
                    wrong = ["the tracker has no such tool"] if one["tool"] not in tools else misfits(tools[one["tool"]], one["args"])
                    bad += bool(wrong)
                    print("%s  %s: %s%s" % ("FAIL" if wrong else "ok  ", label, one["tool"],
                                            ": " + "; ".join(wrong) if wrong else ""), file=out)
            if config.tracker.get("deliveries") and config.tracker["deliveries"]["tool"] in tools:
                try:
                    print("ok    deliveries waiting: %d" % len(deliveries(config, session)), file=out)
                except Refused as problem:
                    bad += 1
                    print("FAIL  deliveries: %s" % problem, file=out)
            return 1 if bad else 0
    except Trouble as problem:
        print("FAIL  %s" % problem, file=out)
        return 1


def deliveries(config, session):
    """The deliveries waiting: [{id, title, by}], as the tracker lists them."""
    op = config.tracker["deliveries"]
    rows = pick(ask(config, session, op, {}), op["list"])
    if rows is NOTHING:
        return []
    if not isinstance(rows, list):
        raise Refused("the tracker's %s is no list" % op["list"])
    out = []
    for row in rows:
        got = {"id": pick(row, op["id"]), "title": None, "by": None}
        if got["id"] is NOTHING:
            raise Refused("a delivery with no id")
        for name in ("title", "by"):
            try:
                said = pick(row, op[name]) if op.get(name) else NOTHING
            except Refused:
                said = NOTHING                    # who posted it is not known, and it is treated so
            got[name] = None if said is NOTHING else str(said)
        out.append(got)
    return out


def fetch(config, session, ref):
    """One delivery's document, whole: its bytes."""
    op = config.tracker["fetch"]
    got = pick(ask(config, session, op, {"id": ref}), op["document"])
    if not isinstance(got, str):
        raise Refused("the delivery holds no document")
    return got.encode("utf-8")


def close(config, session, ref, line):
    """The delivery's task closed, with one line."""
    import outgoing
    why = outgoing.refusal(config, line)
    if why:
        raise Refused("the line that closes it holds %s, and stays in the factory" % why)
    return ask(config, session, config.tracker["close"], {"id": ref, "line": line})


def status(config, out):
    got = health_at(posts_path(config), is_set(config), zone(config))
    print(got["text"] if got else "no tracker is set: notices go to the owner's mailbox", file=out)
    for key, p in sorted(read(posts_path(config))["posts"].items()):
        if p["op"] == "notice":
            print("  %s: %s" % (key, "sent, and no answer came" if p.get("sent") else "up" if p.get("up") else
                                "in the owner's mailbox" if p.get("mailed") else "waiting"), file=out)
    return 0


def main(argv, out=None, err=None, ask_key=None):
    import factory_config
    import fleetlib
    out, err = out or sys.stdout, err or sys.stderr
    if argv not in (["key"], ["check"], ["status"], ["pass"]):
        print(USAGE, file=err)
        return 2
    if argv != ["pass"]:
        try:
            caller = fleetlib.claude_ancestor()
        except fleetlib.AncestryUnknown as problem:
            caller = "this command's parents cannot be read (%s)" % problem
        if caller:
            print("factory tracker: refused: Claude Code is among this command's callers (%s): the tracker's key is the "
                  "owner's, used and put in from his own shell" % caller, file=err)
            return 2
    try:
        config = factory_config.load()
    except (factory_config.ConfigError, ValueError, KeyError, TypeError) as problem:
        print("factory tracker: cannot read the factory's settings: %s" % problem, file=err)
        return 2
    try:
        if argv == ["pass"]:
            try:
                for _, line in flush(config):
                    print(line, file=out)
                return 0
            except Exception as problem:
                broke(config, problem)
                raise
        if argv == ["check"]:
            return check(config, out)
        if argv == ["status"]:
            return status(config, out)
        if ask_key is None:
            import getpass
            ask_key = getpass.getpass if sys.stdin.isatty() else lambda prompt: sys.stdin.readline()
        key = ask_key("The tracker's key (not shown): ").strip()
        if not usable(key):
            print("factory tracker key: no key given, or one with a space or a character no header carries; nothing "
                  "changed", file=err)
            return 2
        print("The tracker's key is in %s (mode 600); factory tracker check tries it." % put_key(config, key), file=out)
        return 0
    except (OSError, ValueError) as problem:
        print("factory tracker: %s" % (problem if isinstance(problem, ValueError) else type(problem).__name__), file=err)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
