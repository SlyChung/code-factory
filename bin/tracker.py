"""tracker.py -- v2.0.0 (part 5, K1): the owner's tracker, whichever one it is. Standard library only.

The kit names no tracker. factory.toml's [tracker] says where one is and which of its tools does each of six things:
post a line of progress, put up a notice, take one down, list the deliveries waiting, fetch one's document, close one.
bin/trackermcp.py speaks to it; nothing else in the kit knows how. Code talks to the tracker, never an agent: the key
is in a file the owner writes from his own shell (`factory tracker key`), which the read hook refuses every agent.

What is to be posted is kept in <tools_dir>/tracker/posts.json, one entry a key, and sent from there by a pass of the
watcher's that runs beside it (a slow tracker holds nothing up). The rules:
  one notice a key, updated and never repeated; a new line of progress takes the place of one still waiting;
  the record has the post before the call is made, so one whose answer never came is known: it is looked for where the
  settings say how (find), and otherwise never sent again: the owner is told it may be up;
  a notice waiting past tracker.mail_after_minutes goes to the owner's own mailbox and is not posted as well;
  with no tracker set every notice goes there at once. Nothing else in the factory waits on any of it.
Everything passes bin/outgoing.py's reading first: a text it refuses stays in the factory, in the owner's mailbox.

`factory tracker key | check | status | afresh`: the owner's. `python3 bin/tracker.py pass`: the watcher's.
"""
import contextlib
import datetime
import fcntl
import glob
import hashlib
import json
import os
import re
import secrets
import subprocess
import sys
import time
from urllib.parse import quote

BIN = os.path.dirname(os.path.realpath(__file__))
for _p in (BIN, os.path.join(os.path.dirname(BIN), "hooks")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import trackermcp  # noqa: E402
from trackermcp import Down, Lost, Refused, Trouble  # noqa: E402

FOLDER = "tracker"                       # under <tools_dir>
RETRY = 5 * 60                           # seconds between two tries of a tracker that is down, or of a post refused
LOOK_AFTER = 10 * 60                     # ... before a post whose answer was lost is looked for: it may still be landing
LOOKS = 5 * 60                           # seconds between two looks at the deliveries waiting (bin/desk.py, K4)
REFUSALS = 5                             # a notice that cannot be taken down is let go after this many
BESIDE = 6                               # words the settings may put beside a line of progress, its reference with them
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
    return trackermcp.Client(t["url"].replace("{key}", quote(key, safe="")), header, key, t["timeout_seconds"])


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


def _opened(answer, path):
    """An answer that is a list comes wrapped, {"result": the list}, and one of a single row may come as that row alone: a
    path that begins with a number is into the list, and one that begins with `result` into either."""
    first = path.split(".")[0]
    if not isinstance(answer, dict) or not (first.isdigit() or first == "result" and "result" not in answer):
        return answer
    rows = answer["result"] if isinstance(answer.get("result"), list) and set(answer) <= {"result", "text"} else [answer]
    return rows if first.isdigit() else {"result": rows}


def pick(answer, path):
    """What the answer holds at a dotted path (tasks.0.id): NOTHING for a list too short or a null on the way, the ways
    a tracker says there is none; Refused for any other shape, which is not an answer to this question."""
    at = _opened(answer, path)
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


def place(config):
    """Which tracker this is: what is up on one is nothing to another."""
    return hashlib.sha256(config.tracker["url"].encode("utf-8")).hexdigest()[:12] if is_set(config) else None


# ---------------------------------------------------------------- the record
#
# {"posts": {key: entry}, "place": which tracker, "down"/"broke"/"unset": since when, "tell": what the owner's next letter adds}
#
# A notice's entry says what is wanted: its title and text, or `down` once it is settled. Its `cards` say what is on the
# tracker for it: one for each time it was posted, {token, digest of the text, t, up, id}. A card is written before the
# call that posts it, so one with no `up` is a post whose answer never came. Every step takes the cards towards what is
# wanted: one card of the text wanted, or none.
# A line of progress's entry is its text, and `done`, written before the call too: it is sent once or not at all.

def _save(path, got):
    tmp = path + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as h:
        json.dump(got, h, indent=1, sort_keys=True)
        h.write("\n")
        h.flush()
        os.fsync(h.fileno())
    os.replace(tmp, path)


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
            _save(path, got)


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


def _named(key, to):
    """A key on the record: the notices in the kit's own place, and the lines of progress, keep to themselves."""
    return {"kit": "kit ", "progress": "progress "}.get(to, "") + key


def _want(r, key, title, text, now, own=False, to="owner", same=False):
    """The entry of a notice wanted, its wait begun again when what it says is new since it last reached the owner. same: it
    asks what it asked, and he has it by letter if he had that."""
    post = r["posts"].get(key) or {"op": "notice", "since": now, "cards": []}
    was = None if "text" not in post or post.get("down") else digest(post)
    post.update(title=title, text=text, down=False, own=own, to=to)
    had = same and was is not None and was in (post.get("mailed"), post.get("had"))
    if had and not post["cards"]:
        post["mailed"] = digest(post)
    elif was != digest(post):
        if was is None or was == post.get("mailed") or any(c["digest"] == was for c in post["cards"]):
            post["since"] = now
        for name in ("mailed", "had", "held", "tried", "why", "refusals"):       # all of the text before it
            post.pop(name, None)
        if had:                                   # one may be up: this text takes its place there, and goes in no letter
            post["had"] = digest(post)
        for card in [c for c in post["cards"] if c["digest"] == digest(post)]:
            card.pop("refused", None)             # wanted again: no more to be taken down
    r["posts"][key] = post
    return dict(post)


def want_notice(config, key, title, text, now=None, same=False, uncut=None):
    """A notice wanted on the owner's tracker: put up at the next pass, or changed there when the key's is up already. same:
    only a line beside the question changed, which is no second letter. uncut: what a text was cut from, read with it before
    it goes out and never sent: half a secret is known by the whole."""
    with record(config) as r:
        _want(r, key, title, text, time.time() if now is None else now, same=same)
        post = r["posts"][key]
        if post.get("held") and post.get("uncut") != uncut:      # what kept it in may be out of it: it is another text
            for name in ("mailed", "had", "held", "tried", "why", "refusals"):
                post.pop(name, None)
            post["since"] = time.time() if now is None else now
        post.pop("uncut", None)
        if uncut:
            post["uncut"] = uncut


def ours_path(config):
    return os.path.join(folder(config), "ours.jsonl")


def _words(text):
    return hashlib.sha256(" ".join(text.split()).encode("utf-8", "replace")).hexdigest()[:16]


def _ours(config, **line):
    """One line more on what the kit posted, written before it is sent, digests alone, and kept for good: a list of deliveries may
    show any of it, however old."""
    fd = os.open(ours_path(config), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(fd, "a", encoding="utf-8") as h:
        h.write("\n" + json.dumps(line, sort_keys=True))


def _as_shown(op, given):
    """Digests of every text a call of the kit's fills in, for a list may show any of them as a title -> {"shown": all,
    "text": those with the whole text in them}."""
    said = []

    def walk(at):
        for v in at.values() if isinstance(at, dict) else at if isinstance(at, list) else ():
            walk(v)
        if isinstance(at, str) and at.strip():
            said.append(at)
    walk(fill(op["args"], given))
    return {"shown": sorted({_words(s) for s in said}), "text": sorted({_words(s) for s in said + [given["text"]] if given["text"] in s})}


def tell(config, text):
    """Something for the owner's next letter alone."""
    with record(config) as r:
        r.setdefault("tell", []).append(text)


def has(config, key):
    """Whether a notice of this key is on the record; one that cannot be read is Health's, and is taken to hold it."""
    try:
        return key in read(posts_path(config))["posts"]
    except (OSError, ValueError):
        return True


def renamed(config, old, new, now=None):
    """What a notice is about has another name: the notice up is that one's. Where the name still has a notice of what was
    settled under it, that one and this both come down as any settled one does, and the next is new."""
    with record(config) as r:
        if new not in r["posts"]:
            if old in r["posts"]:
                r["posts"][new] = r["posts"].pop(old)
            return True
    settled(config, old, now)
    return False


def want_progress(config, key, text, now=None):
    """A line of progress: once a key, ever; one still waiting gives way to it. -> whether it was taken: not while another is
    being posted, for whether that one was told is not known yet."""
    now, key = time.time() if now is None else now, _named(key, "progress")
    with record(config) as r:
        most = config.tracker["timeout_seconds"] + RETRY          # no call of it takes longer
        if any(now - p["sending"] < most for k, p in r["posts"].items() if p.get("sending") and k != key):
            return False                          # one from before that has no end was stopped half way: it counts as told
        if key in r["posts"]:
            if r["posts"][key].get("done"):
                r["posts"][key]["done"] = now     # still asked for: remembered from now on
            return True
        for p in r["posts"].values():
            if p["op"] == "progress" and not p.get("done"):
                p["done"] = now                   # never sent, and out of date
        r["posts"][key] = {"op": "progress", "since": now, "text": text}
        return True


def progress_sent(config, key):
    """Whether this line of progress has reached the tracker, or is so old that it is remembered no more."""
    post = read(posts_path(config))["posts"].get(_named(key, "progress"))
    return post is None or bool(post.get("done"))


def settled(config, key, now=None):
    """What the notice asked is settled, however it was: it comes down at the next pass, or never goes up."""
    with record(config) as r:
        post = r["posts"].get(key)                # what is in the kit's own place stays there, and is remembered
        if post is None:
            return
        if not post["cards"]:
            del r["posts"][key]
        elif not post.get("down"):
            post["down"] = True
            post.pop("tried", None)


# ---------------------------------------------------------------- what is to be done now

def _op(config, post):
    return (config.tracker.get("kit" if post.get("to") == "kit" else post["op"]) or {}) if is_set(config) else {}


def _found_by(config, post, card):
    """How a post whose answer was lost is looked for, or None: no way is set, or looking has been refused too often."""
    return _op(config, post).get("find") if (card.get("refused") or 0) < REFUSALS else None


def _next(config, post, now, asked=False):
    """The one next step for this entry on the tracker -> (what, the card it is about), or (None, None). asked: its own
    caller is waiting for it (notice()), so no wait after a failure is kept and it is posted."""
    if post["op"] == "progress":
        return ("say" if not post.get("done") and now - (post.get("tried") or 0) >= RETRY else None), None
    if not asked and now - (post.get("tried") or 0) < RETRY:
        return None, None
    want = None if post.get("down") else digest(post)
    for card in post["cards"]:
        if not card.get("up"):
            if _found_by(config, post, card):
                return ("look", card) if now - card["t"] >= LOOK_AFTER else (None, None)
            if want is None or card["digest"] != want and post.get("to") != "kit":
                return "forget", card
    for card in post["cards"]:
        if card.get("up") and (card["digest"] != want or card.get("asked")) and (want is None or post.get("to") != "kit"):
            return ("forget" if post.get("to") == "kit" else "down"), card
    if post["cards"] or want is None:
        return None, None
    if post.get("held") == want or not asked and (post.get("own") or post.get("mailed") == want):
        return None, None
    return "up", None


def _is_up(card):
    """Whether a card is up as far as is known: one whose takedown was sent and not answered may be down."""
    return bool(card.get("up") and not card.get("asked"))


def _to_mail(config, post, now):
    """Whether this notice goes to the owner's mailbox now. A halt's time is left out of its wait."""
    import halt
    if post["op"] != "notice" or post.get("own") or post.get("down") or digest(post) in (post.get("mailed"), post.get("had")):
        return False
    here = [c for c in post["cards"] if c["digest"] == digest(post) and not c.get("asked")] if is_set(config) else []
    if post.get("held") == digest(post) or here and not here[0].get("up") and not _found_by(config, post, here[0]):
        return True
    return not (here and here[0].get("up")) and (
        not is_set(config) or halt.elapsed(config, post["since"], now) >= config.tracker["mail_after_minutes"] * 60)


def due(config, now, r=None):
    """Whether a pass has anything to do."""
    r = read(posts_path(config)) if r is None else r
    posts = r["posts"].values()
    if r.get("look_why") and not _delivers(config):
        return True
    if r.get("broke") or r.get("tell") or r.get("place") != (place(config) or r.get("place")) or bool(r.get("unset")) == is_set(config) or any(_to_mail(config, p, now) for p in posts):
        return True
    if not is_set(config):                        # one settled since, still up on the tracker taken out: to be told
        return any(p.get("down") and p["cards"] and p.get("to") != "kit" for p in posts)
    if r.get("down") and now - r["down"]["last"] < RETRY:
        return False
    return bool(r.get("down") or r.get("untried")) or looks(config, r, now) or any(_next(config, p, now)[0] for p in posts)


def _delivers(config):
    return is_set(config) and bool(config.tracker.get("deliveries"))


def looks(config, r, now):
    """Whether it is time to look at the deliveries."""
    return _delivers(config) and now - (r.get("looked") or 0) >= LOOKS


# ---------------------------------------------------------------- one step

def _entry(config, key):
    return read(posts_path(config))["posts"].get(key)


def _tidy(r, key, own=False):
    """An entry nothing is wanted of any more, taken off the record. own: one a caller waited for, which is not up, too:
    once that caller has its answer."""
    post = r["posts"].get(key)
    if post and post["op"] == "notice" and not post["cards"] and (post.get("down") or own and post.get("own")):
        del r["posts"][key]


def _card(config, key, token, gone=False, **fields):
    """One card changed or taken off, whatever else of its entry changed meanwhile. The step went well: the entry's
    failures are over."""
    ours = []
    with record(config) as r:
        post = r["posts"].get(key)
        if post is None:
            return
        for card in [c for c in post["cards"] if c["token"] == token]:
            card.update(fields)
            if fields.get("id") is not None:
                ours.append({"id": str(fields["id"]), "shown": card.get("shown") or []})
            if gone:
                post["cards"].remove(card)
        for name in ("tried", "why", "refusals"):
            post.pop(name, None)
        _tidy(r, key)
    for one in ours:
        _ours(config, **one)


def _failed(config, key, now, problem, refused=True):
    """A step that failed: tried again after RETRY, behind the entries that did not. refused: by the tracker, or by a fault
    of the kit's, and not by its being down: counted, and shown on Health."""
    with record(config) as r:
        post = r["posts"].get(key)
        if post:
            post.update(tried=now, why=str(problem), refusals=(post.get("refusals") or 0) + bool(refused))


def _card_named(card, post, key):
    """A card by the title it was posted under, which may not be the one wanted now, and its id on the tracker."""
    title = card.get("title") or (post or {}).get("title") or key
    return "%s (%s on your tracker)" % (title, card["id"]) if card.get("id") not in (None, "") else title


def _tell(config, key, card, text):
    """A card the kit can do no more about: off the record, and the owner told."""
    with record(config) as r:
        post = r["posts"].get(key)
        r.setdefault("tell", []).append("## %s\n\n%s" % (_card_named(card, post, key), text))
    _card(config, key, card["token"], gone=True)


def _is_down(problem):
    """Whether it is the tracker that does not work, and not this one call of it."""
    if isinstance(problem, Refused):
        return False
    return problem.status is None and problem.code is None or problem.status in (401, 502, 504) + trackermcp.BUSY


def _say(config, session, key, post, now):
    import outgoing
    why = outgoing.refusal(config, post["text"])
    if isinstance(why, outgoing.Unread):
        raise Refused("not sent: it may hold %s" % why)
    op, given = _op(config, post), {"key": secrets.token_hex(6), "text": post["text"]}
    if not why:                                   # before it counts as said: where this cannot be written, nothing was
        _ours(config, key=given["key"], n=len(post["text"].split()), words=_words(post["text"]), **_as_shown(op, given))
    with record(config) as r:
        live = r["posts"].get(key)
        if live is None or live.get("done"):
            return None
        live["done"] = now
        if why:
            live["why"] = "it holds %s, and stays in the factory" % why
            r.setdefault("tell", []).append("## A line of progress\n\n%s\n\nIt was not posted to the tracker: %s." % (
                post["text"], live["why"]))
            return "%s: not posted: %s" % (key, live["why"])
        live["sending"] = now
    try:
        ask(config, session, op, given)
    except (Down, Refused) as problem:            # it was not taken
        if problem.ran:                           # or was, and the tool failed after: nothing is posted twice
            raise Lost(str(problem), status=200) from None
        with record(config) as r:
            if not any(p["op"] == "progress" and p["since"] > post["since"] for p in r["posts"].values()):
                r["posts"][key].pop("done", None)       # and no newer one has come since
        raise
    finally:
        with record(config) as r:
            r["posts"].get(key, {}).pop("sending", None)
    return "%s: posted" % key


def _put_up(config, session, key, post, clock):
    import outgoing
    want, whole = digest(post), "%s\n%s" % (post["title"], post["text"])
    if post.get("to") == "kit":                   # part 6: a report's own reading, stricter, which knows the kit's own lines in a diff
        import kitreport
        try:
            why = kitreport.refusal(config, whole)
        except kitreport.CannotTell as problem:
            raise Refused("not sent: %s" % problem) from None
    else:
        why = outgoing.refusal(config, whole) or outgoing.refusal(config, post.get("uncut") or "")     # each as it stands
    if isinstance(why, outgoing.Unread):
        raise Refused("not sent: it may hold %s" % why)
    op, given = _op(config, post), {"key": secrets.token_hex(6), "title": post["title"], "text": post["text"]}
    seen = _as_shown(op, given)
    if not why:                                   # before the card: where this cannot be written, nothing was sent
        _ours(config, key=given["key"], **seen)
    with record(config) as r:
        live = r["posts"].get(key)
        if live is None or live.get("down") or live["cards"] or digest(live) != want:
            return None                           # what is wanted changed meanwhile: seen to at the next step
        if why:
            live.update(held=want, why="it holds %s, and stays in the factory" % why)
            return "%s: not posted: %s" % (key, live["why"])
        card = {"token": given["key"], "digest": want, "t": clock(), "title": post["title"], "shown": seen["shown"]}
        live["cards"].append(card)
    try:
        answer = ask(config, session, op, given)
    except (Down, Refused) as problem:            # it was not taken
        if problem.ran:                           # or was, and the tool failed after: nothing is posted twice
            raise Lost(str(problem), status=200) from None
        with record(config) as r:
            live = r["posts"][key]
            live["cards"] = [c for c in live["cards"] if c["token"] != card["token"]]
            _tidy(r, key)
        raise
    except Lost:
        with record(config) as r:
            for c in r["posts"][key]["cards"]:
                if c["token"] == card["token"]:
                    c["t"] = clock()              # it may land from here on
        raise
    ref = None
    if op.get("id"):
        try:
            ref = pick(answer, op["id"])
        except Refused:
            pass
        ref = ref if _is_id(ref) else None
    if ref is None and "id" in places(config.tracker["takedown"]["args"]) and post.get("to") != "kit":
        raise Lost("the tracker took the notice and did not say which it is", 0)
    _card(config, key, card["token"], up=True, id=ref)
    return "%s: up" % key


def _is_id(ref):
    return isinstance(ref, (str, int)) and not isinstance(ref, bool) and bool(str(ref).strip())


def _count(config, key, card):
    """The tracker's own no about one card, counted by itself (a tracker that fails is asked again) -> how many by now."""
    with record(config) as r:
        live = next((c for c in r["posts"][key]["cards"] if c["token"] == card["token"]), card)
        live["refused"] = (live.get("refused") or 0) + 1
        return live["refused"]


def _take_down(config, session, key, card):
    try:
        ask(config, session, config.tracker["takedown"], {"id": card.get("id"), "key": card["token"]})
    except Lost:
        with record(config) as r:                 # it may be down already: it is no more counted as up
            for c in r["posts"][key]["cards"]:
                if c["token"] == card["token"]:
                    c["asked"] = True
        raise
    except Refused as problem:
        if _count(config, key, card) < REFUSALS:
            raise
        _tell(config, key, card, "It is settled or has changed, and your tracker will not take the notice down (%s). If it "
                                 "is still there it is yours to take down." % problem)
        return "%s: let go" % key
    _card(config, key, card["token"], gone=True)
    return "%s: taken down" % key


def _rows(at, steps):
    """Every row the last number of a path may mean, each number before it taken for every place of its list."""
    if not steps:
        return [at]
    if at is None:
        return []
    step, rest = steps[0], steps[1:]
    if isinstance(at, list) and step.isdigit():
        rows, no = [], None
        for one in at:                            # a tracker may leave out what is empty: only when no place has it is it wrong
            try:
                rows += _rows(one, rest)
            except Refused as problem:
                no = problem
        if no and not rows:
            raise no
        return rows
    if isinstance(at, dict) and step in at:
        return _rows(at[step], rest)
    raise Refused("the search's answer has no %s" % step)


def _found(answer, path, token):
    """The id at `path` in what a search found, taken only from the row that shows the notice's own reference (with no
    number in the path, from the object the id is in): a loose search finds others too, and none of those is ever taken for it.
    NOTHING when it found none; Refused when it cannot be told."""
    steps = path.split(".")
    cut = max([n + 1 for n, s in enumerate(steps) if s.isdigit()] or [len(steps) - 1])
    rows = [row for row in _rows(_opened(answer, path), steps[:cut]) if row is not None]
    for row in rows:
        if token in json.dumps(row):
            ref = pick(row, ".".join(steps[cut:])) if steps[cut:] else row
            if ref is NOTHING or isinstance(ref, str) and token in ref and ref != token:       # a sentence that says it back
                raise Refused("the search found the notice and does not say which it is")
            return ref
    if not rows or cut == len(steps) - 1 and not any(s.isdigit() for s in steps) and pick(answer, path) is NOTHING:
        return NOTHING
    raise Refused("nothing the search found shows the notice's reference")


def _look(config, session, key, post, card):
    find = _op(config, post)["find"]
    try:
        answer = ask(config, session, find, {"key": card["token"]})
        ref = _found(answer, find["id"], card["token"])
        if ref is not NOTHING and not _is_id(ref):
            raise Refused("the search found the notice and does not say which it is")
    except (Refused, Lost):                       # a search that never answers is given up too: the tracker did, just now
        _count(config, key, card)
        raise
    if ref is NOTHING:
        _card(config, key, card["token"], gone=True)
        return "%s: looked for, and not there" % key
    _card(config, key, card["token"], up=True, id=ref, refused=0)
    return "%s: found" % key


def _bring(config, session, key, clock, asked=False):
    """One entry brought to what is wanted of it, step by step. -> [a line a step]"""
    out = []
    for _ in range(8):
        post = _entry(config, key)
        todo, card = _next(config, post, clock(), asked) if post else (None, None)
        if todo is None or _halted(config):       # a halt that comes between two steps stops the next
            break
        if todo == "say":
            line = _say(config, session, key, post, clock())
        elif todo == "up":
            line = _put_up(config, session, key, post, clock)
        elif todo == "down":
            line = _take_down(config, session, key, card)
        elif todo == "look":
            line = _look(config, session, key, post, card)
        elif post.get("to") == "kit":             # forget: the kit's own place takes none down
            _card(config, key, card["token"], gone=True)
            line = None
        else:
            _tell(config, key, card, "It is settled or has changed. It was sent to your tracker and no answer came: if it "
                                     "is there, it is yours to take down.")
            line = "%s: let go" % key
        if line:
            out.append(line)
    return out


# ---------------------------------------------------------------- the pass

def _why_mailed(config, post):
    if post.get("held") == digest(post):
        return "It was not posted to the tracker: %s." % post.get("why")
    if not is_set(config):
        return "No tracker is set (factory.toml's [tracker])%s." % (
            ": it may still be up on the one that was" if post["cards"] else "")
    here = [c for c in post["cards"] if c["digest"] == digest(post)]
    if here:
        return ("It was sent to the tracker and %s, so it may be up there too%s." % (
            "the answer does not say it is up (%s)" % post["why"] if post.get("why") else "no answer came", "" if _found_by(config, post, here[0]) else ": it is not sent again"))
    return "The tracker has not taken it%s." % (": %s" % post["why"] if post.get("why") else "")


def _mail(config, now):
    """The notices whose time has come, and what else the owner is to know, in one letter to his own mailbox."""
    with record(config) as r:
        keys = [k for k, p in sorted(r["posts"].items(), key=lambda kp: (kp[1]["since"], kp[0])) if _to_mail(config, p, now)]
        parts = ["## %s\n\n%s\n\n%s" % (r["posts"][k]["title"], r["posts"][k]["text"], _why_mailed(config, r["posts"][k]))
                 for k in keys] + list(r.get("tell") or ())
        if not parts:
            return []
        if r.get("down") and is_set(config):
            parts.insert(0, "The tracker has not answered since %s: %s." % (_when(config, r["down"]["since"]), r["down"]["why"]))
        import fleetagent
        import fleetwatch
        _save(posts_path(config), r)              # a record that cannot be written files no letter: it would file it at every pass
        filed = []

        def letter(*a, **k):
            fleetagent.file_letter(*a, **k)
            filed.append(1)
        n = len(keys) + len(r.get("tell") or ())
        try:
            fleetwatch.write_report(
                config, config.owner_mailbox, "notices", "%d notice%s that would be on your tracker, or may still be" % (
                    n, "" if n == 1 else "s"), "\n\n".join(parts) + "\n", n, now, file_letter=letter, ceiling=False,
                kind="tracker_report")
        except Exception:
            if not filed:                         # the letter is there; what failed is the watcher's own line about it
                raise
        r.pop("tell", None)
        for k in keys:
            r["posts"][k]["mailed"] = digest(r["posts"][k])
    return [("tracker", "%d in the owner's mailbox" % n)]


def zone(config):
    from zoneinfo import ZoneInfo
    return ZoneInfo(config.timezone)


def _when(config, t):
    return datetime.datetime.fromtimestamp(t, zone(config)).strftime("%Y-%m-%d %H:%M")


def _shown(post):
    """Whether what is wanted is up, as far as the record knows."""
    return any(_is_up(c) and c["digest"] == digest(post) for c in post["cards"])


def _moved(config, r, now):
    """Another tracker than the one the record is of: nothing is up there, and no id of the old one's means anything.
    `untried` until it has answered."""
    here = place(config)
    if here is None:                              # none any more: what a caller was told is up is mailed with the rest
        for key, p in list(r["posts"].items()):
            if p["op"] != "notice" or p.get("to") == "kit":
                continue
            if p.get("down") and p["cards"]:      # ... and what was still to come down is told
                r.setdefault("tell", []).extend(
                    "## %s\n\nIt is settled, and was still up on your tracker, or may be, when the tracker was taken out of "
                    "the settings: it is yours to take down." % _card_named(c, p, key) for c in p["cards"])
                del r["posts"][key]
            elif p.get("own") and _shown(p):
                p["own"] = False
        return
    if r.get("place") == here:
        return
    if r.get("place"):
        for key, p in list(r["posts"].items()):
            for name in ("tried", "refusals", "why"):
                p.pop(name, None)
            if p.get("to") == "kit":
                del r["posts"][key]               # that place stays with the old one
            elif p["op"] == "notice":
                p["since"] = now                  # its wait for this tracker begins; one its caller has been told is up
                p["own"] = bool(p.get("own") and not _shown(p))
                p["cards"] = []
                _tidy(r, key)
        r.pop("down", None)
    _ours(config, moved=True)
    r.update(place=here, untried=True)


def broke(config, problem, now=None):
    """A pass that died: for Health, until one runs through."""
    with record(config) as r:
        r.setdefault("broke", {"since": time.time() if now is None else now,
                               "why": problem if isinstance(problem, str) else type(problem).__name__})


def desk_fault(config, problem, now):
    """The desk's pass failed, or (None) ran through: on Health beside the tracker, for its notices are brought up by it."""
    if problem is None and not read(posts_path(config)).get("desk"):
        return
    with record(config) as r:
        if problem is None:
            r.pop("desk", None)
        else:
            r["desk"] = {"since": (r.get("desk") or {}).get("since", now), "why": type(problem).__name__}


def _halted(config):
    import halt
    return halt.read(config) is not None


def ticking(now):
    """A clock that says `now` and goes on from there; the time itself when none is given."""
    began = time.monotonic()
    return time.time if now is None else lambda: now + time.monotonic() - began


def flush(config, now=None, open_client=client):
    """One pass: what is wanted, done; what waited too long, mailed. -> [(what, a line)]"""
    clock, out = ticking(now), []
    with sender(config) as mine:
        if not mine or _halted(config):
            return out
        with record(config) as r:
            now = clock()
            _moved(config, r, now)
            if not _delivers(config):
                r.pop("look_why", None)
            for key in list(r["posts"]):
                _tidy(r, key, own=True)
            if is_set(config):
                if r.pop("unset", None) is not None:
                    r["untried"] = True           # the same one put back: whether it answers is not known
            else:
                r.setdefault("unset", now)
                r.pop("down", None)
            for k in [k for k, p in r["posts"].items() if p.get("done") and now - p["done"] > KEPT]:
                del r["posts"][k]
            keys = [k for k, p in sorted(r["posts"].items(), key=lambda kp: (kp[1].get("tried") or 0, kp[1]["since"], kp[0]))
                    if _next(config, p, now)[0]]  # one that failed goes after the rest
            down, untried, look = r.get("down"), r.get("untried"), looks(config, r, now)
        if is_set(config) and (now - down["last"] >= RETRY if down else keys or untried or look):
            out += _send(config, keys, clock, open_client, look)
        if _halted(config):
            return out
        out += _mail(config, clock())
        with record(config) as r:
            r.pop("broke", None)                  # it ran through
        return out


def _send(config, keys, clock, open_client, look=False):
    out, session, problem, busy = [], None, None, None
    try:
        session = open_client(config)
        session.open()
        with record(config) as r:
            r.pop("untried", None)
        for key in keys:
            if _halted(config):                   # the owner's halt, while this pass was under way
                break
            try:
                out += [("tracker", line) for line in _bring(config, session, key, clock)]
            except Trouble as failure:
                _failed(config, key, clock(), failure, refused=not _is_down(failure))
                out.append(("tracker", "%s: not: %s" % (key, failure)))
                if _is_down(failure):
                    busy = failure
                    if failure.status == 401:
                        raise
                    break                         # one tool's trouble, maybe: the deliveries are looked at yet
            except Exception as failure:          # the kit's own fault with this one: said, and no other waits on it
                _failed(config, key, clock(), "the kit failed on it (%s)" % type(failure).__name__)
                out.append(("tracker", "%s: failed: %s" % (key, type(failure).__name__)))
        if look and not _halted(config):
            out += _deliveries(config, session, clock)
        if busy:
            raise busy
    except Trouble as failure:
        problem = failure
        if not out:
            out.append(("tracker", "not: %s" % problem))
    finally:
        if session is not None:
            session.close()
    with record(config) as r:
        if problem is None:
            r.pop("down", None)
        else:
            r["down"] = {"since": (r.get("down") or {}).get("since", clock()), "why": str(problem), "last": clock()}
    return out


def _deliveries(config, session, clock):
    """K4: one look at the deliveries. A tracker that is down is as it is for a post; what else fails is Health's."""
    import desk
    out, why = [], None
    try:
        out = desk.look(config, session, clock)
    except Trouble as failure:
        if _is_down(failure):
            raise
        why = str(failure)
    except Exception as failure:                  # the kit's own fault: said, and the notices go on
        why = "the kit failed on them (%s)" % type(failure).__name__
    with record(config) as r:
        r["looked"] = clock()
        r.pop("look_why", None)
        if why:
            r["look_why"] = why
            out.append(("desk", "the deliveries: not: %s" % why))
    return out


def notice(config, key, title, text, to="owner", now=None):
    """Put one notice up now, for a caller that waits and does its own telling when it cannot (never mailed by the pass).
    -> True when it is up, False when it is not or when that is not known. Never raises; each call to the tracker takes
    up to tracker.timeout_seconds. The same key again: changed when the text has (the owner's), never repeated; one whose
    answer was lost is looked for where the settings say how, and is not sent again otherwise (lost() says so).
    to="kit": the table [tracker.kit], another place of the same tracker, where one a key is put up and stays; without
    one, False."""
    clock, key = ticking(now), _named(key, to)
    try:
        if not is_set(config) or _halted(config) or to not in ("owner", "kit") or to == "kit" and not config.tracker.get("kit"):
            return False
        with sender(config, wait=config.tracker["timeout_seconds"]) as mine:
            if not mine or _halted(config):
                return False
            with record(config) as r:
                _moved(config, r, clock())
                post = _want(r, key, title, text, clock(), own=True, to=to)
            try:
                if _next(config, post, clock(), asked=True)[0]:
                    with client(config) as session:
                        _bring(config, session, key, clock, asked=True)
            finally:
                post = _entry(config, key) or {"cards": []}
                with record(config) as r:
                    _tidy(r, key, own=True)
            return any(_is_up(c) and (to == "kit" or c["digest"] == digest(post)) for c in post["cards"])
    except Exception:
        return False


def lost(config, key):
    """Whether this notice was sent and no answer came: it may be up."""
    try:
        return any(not c.get("up") for k in (key, _named(key, "kit")) for c in (_entry(config, k) or {}).get("cards") or ())
    except (OSError, ValueError):
        return False


# ---------------------------------------------------------------- Health

def health_at(path, tz=None):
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
    if r.get("desk"):
        return {"tone": "red", "since": at(r["desk"]["since"]).replace(microsecond=0).isoformat(), "text":
                "what waits on the owner cannot be read whole since %s (%s): a notice may be missing or out of date"
                % (at(r["desk"]["since"]).strftime("%Y-%m-%d %H:%M"), r["desk"]["why"])}
    if not r.get("unset") and not r.get("place"):
        return None                               # no pass has run yet
    if r.get("unset"):
        return {"tone": "", "since": at(r["unset"]).replace(microsecond=0).isoformat(), "text":
                "no tracker is set since %s: notices go to the owner's mailbox" % at(r["unset"]).strftime("%Y-%m-%d %H:%M")}
    down, posts = r.get("down"), r["posts"].values()
    if down:
        return {"tone": "red", "since": at(down["since"]).replace(microsecond=0).isoformat(), "text":
                "the tracker: no answer since %s (%s); notices go to the owner's mailbox"
                % (at(down["since"]).strftime("%Y-%m-%d %H:%M"), down["why"])}
    if r.get("untried"):
        return {"tone": "", "since": None, "text": "the tracker: set, and not tried yet"}
    refused = [p for p in posts if p.get("refusals") and not p.get("done") and (not p.get("own") or any(
        c.get("up") for c in p["cards"])) and (
        not p.get("mailed") or any(c.get("up") for c in p["cards"]))]     # what is still to be done and is refused
    if refused:
        return {"tone": "red", "since": None, "text": "the tracker refuses %d post%s: %s" % (
            len(refused), "" if len(refused) == 1 else "s", refused[0].get("why"))}
    if r.get("look_why"):
        return {"tone": "red", "since": None, "text": "the tracker: the documents delivered cannot be read (%s)" % r["look_why"]}
    up = sum(1 for p in posts if any(c.get("up") for c in p.get("cards") or ()))
    return {"tone": "green", "since": None, "text": "the tracker: %d notice%s up" % (
        up, "" if up == 1 else "s")}


# ---------------------------------------------------------------- the watcher's side

PASS = [sys.executable, os.path.join(BIN, "tracker.py"), "pass"]
RUNNING = []                             # the pass this watcher started last


def start_pass(config, now):
    """The watcher's: a pass started beside it when there is something to do, never waited for. -> [(what, a line)]"""
    ended = RUNNING[0].poll() if RUNNING else 0
    if ended is None:
        return []
    if ended:                                     # it could not run: the settings changed to ones it cannot read, or a fault
        RUNNING.clear()
        broke(config, "it ended with exit %d" % ended, now)
        return _mail(config, now)                 # so what is overdue is mailed from here, by the settings the watcher holds
    if not due(config, now):
        return []
    with sender(config) as free:
        if not free:                              # the last one is still at it
            return []
    env = dict(os.environ, FACTORY_TOML=config.path)
    env.pop("CLAUDECODE", None)                   # the watcher's own, however it was started
    RUNNING[:] = [subprocess.Popen(PASS, env=env, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)]
    return []


# ---------------------------------------------------------------- the owner's commands

USAGE = "usage: factory tracker key | factory tracker check | factory tracker status | factory tracker afresh"
OPS = ("progress", "notice", "takedown", "deliveries", "fetch", "close", "refuse", "kit")


def put_key(config, key):
    """Write the key whole, for the owner's eyes only."""
    path = config.at_root(config.tracker["key_file"])
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    for left in glob.glob(glob.escape(path) + ".*.tmp.key"):       # by one that was stopped half way
        os.unlink(left)
    tmp = "%s.%d.tmp.key" % (path, os.getpid())   # a name never served, in a folder no agent reads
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
            got[name] = None if said is NOTHING else str(said).encode("utf-8", "replace").decode("utf-8")
        out.append(got)
    return out


def is_own(config, row, data=b""):
    """Whether a row of the deliveries is something the kit posted, whenever that was: by its id and title (another list may number its tasks
    from 1 too), the title as the settings had it filled in; by its title and, in its text (data), its reference; or by its words alone, in a line of progress with little more than its reference beside them."""
    ids, keys, texts = set(), {}, set()
    try:
        with open(ours_path(config), encoding="utf-8") as h:
            lines = h.read().splitlines()
    except FileNotFoundError:
        return False
    for line in lines:
        try:
            one = json.loads(line)
        except ValueError:
            continue                              # cut off as it was written: that post was never sent
        if one.get("moved"):
            ids.clear()                           # an id is another task's there; words and references are the kit's anywhere
        elif "id" in one:
            ids.update((one["id"], s) for s in one["shown"])
        else:
            keys[one["key"]] = one
            texts.update(one["text"])
    title, said = _words(row["title"] or ""), data.decode("utf-8", "replace")
    if (str(row["id"]), title) in ids or title in texts or said.strip() and _words(said) in texts:
        return True
    words = said.split()

    def its(one):
        if "n" not in one:
            return title in one["shown"]
        return len(words) <= one["n"] + BESIDE and any(_words(" ".join(words[i:i + one["n"]])) == one["words"] for i in range(len(words) - one["n"] + 1))
    return any(k in keys and its(keys[k]) for k in re.findall(r"[0-9a-f]{12}", said))


class Empty(Refused):
    """The task is there, and no document on it."""


def fetch(config, session, ref):
    """One delivery's document, whole: its bytes."""
    op = config.tracker["fetch"]
    answer = ask(config, session, op, {"id": ref})
    said = session.said if op["document"] in ("result", "text") else None       # a document may itself read as JSON
    if said and len(said) > 1:
        raise Refused("the delivery came in %d parts, and is taken whole or not at all" % len(said))
    got = said[0] if said and op["document"] == "result" else pick(answer, op["document"])
    if not isinstance(got, str):
        raise Empty("the delivery holds no document")
    try:
        return got.encode("utf-8")
    except UnicodeEncodeError:
        raise Refused("it holds a broken character, half of an emoji most often") from None


def close(config, session, ref, line):
    """The delivery's task closed, with one line."""
    import outgoing
    why = outgoing.refusal(config, line)
    if why:
        raise Refused("the line that closes it holds %s, and stays in the factory" % why)
    return ask(config, session, config.tracker["close"], {"id": ref, "line": line})


def status(config, out):
    got = health_at(posts_path(config), zone(config))
    print(got["text"] if got else "a tracker is set, and nothing has been sent to it yet" if is_set(config) else
          "no tracker is set: notices go to the owner's mailbox", file=out)
    for key, p in sorted(read(posts_path(config))["posts"].items()):
        if p["op"] == "notice":
            print("  %s: %s" % (key, "up" if any(c.get("up") for c in p["cards"]) else "sent, and no answer came" if p["cards"] else
                                "in the owner's mailbox" if p.get("mailed") else "waiting"), file=out)
    return 0


def main(argv, out=None, err=None, ask_key=None):
    import factory_config
    import fleetlib
    out, err = out or sys.stdout, err or sys.stderr
    if argv not in (["key"], ["check"], ["status"], ["afresh"], ["pass"]):
        print(USAGE, file=err)
        return 2
    try:                                          # the pass too: it uses the key, by whatever settings it is given
        caller = "CLAUDECODE is set" if "CLAUDECODE" in os.environ else (
            "a repair's tests" if fleetlib.in_repair_tests() else fleetlib.claude_ancestor())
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
        if argv == ["afresh"]:
            with record(config) as r:
                r["place"] = "another"            # than the one the settings name: _moved sees to the rest
            import desk
            desk.forget(config)
            print("What was up is forgotten: the next pass puts up what is still wanted.", file=out)
            return 0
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
