"""v21 (K8): a document kept between requests, so that no request waits on a full read of the board.

The first factory's dashboard said "loading" for a long time once its board grew past 1,000 orders: each source rebuilt
its document inside the request that found it old, under the source's lock, so every request that came while one was
being built queued behind it (the millwright's scout, 2026-12-19: 210 threads waiting).

A Kept builds on a thread of its own. A request gets the last document at once when it is younger than max_age. When
it is older, the request starts one build (never a second while one runs) and waits for it at most `wait` seconds; if
the build is not done by then, the request gets the last document with its age, and the build goes on. Before the
first document there is nothing to show: the request waits the same bound, then is told how long the read has run.
wait None is the old way, for tests and tools: the request waits for the build, however long.

    kept = Kept(build, max_age=10.0, wait=REQUEST_WAIT)
    value, info = kept.get()     # info: {as_of, age, reading_since} (epoch seconds, None when not)
"""
import threading
import time

REQUEST_WAIT = 1.0      # seconds a request waits for a build before it gets the last document; the bound is 3


class Kept:
    def __init__(self, build, max_age, wait=None, clock=time.time, name="document"):
        self.build, self.max_age, self.wait, self.clock, self.name = build, max_age, wait, clock, name
        self.lock = threading.Lock()
        self.value, self.at = None, None          # the last build's result, and when it began
        self.error = None                         # the last build's exception, when it raised
        self.running = None                       # (threading.Event, began) while a build runs

    # -------------------------------------------------------------- the build
    def _run(self, done, began):
        try:
            value, error = self.build(), None
        except Exception as e:                    # kept and told, never a request's crash
            value, error = None, e
        with self.lock:
            if error is None:
                self.value, self.at = value, began
            self.error = error
            self.running = None
        done.set()

    def _start(self, background):
        """-> the running build's Event, starting one when none runs. Under self.lock."""
        if self.running is None:
            done, began = threading.Event(), self.clock()
            self.running = (done, began)
            if background:
                threading.Thread(target=self._run, args=(done, began), daemon=True,
                                 name="kept-" + self.name).start()
            else:
                return done, (done, began)
        return self.running[0], None

    def _fresh(self):
        return self.at is not None and self.clock() - self.at < self.max_age

    # -------------------------------------------------------------- the readers
    def get(self):
        """-> (value or None, info). value None: nothing built yet (or the only build failed: info["error"])."""
        with self.lock:
            if self._fresh():
                return self.value, self._info()
            done, mine = self._start(self.wait is not None)
        if mine is not None:                      # wait None: this request builds, as before v21
            self._run(*mine)
        else:
            done.wait(self.wait)
        with self.lock:
            return self.value, self._info()

    def poll(self, ahead=0.5):
        """The collector's own thread: build now when the document is past `ahead` of its max_age (or wait for the build
        running), so a request finds it young. Never from a request. Raises what the build raised, for the collector's
        failing parts."""
        with self.lock:
            if self.at is not None and self.clock() - self.at < self.max_age * ahead:
                return
            done, mine = self._start(False)
        if mine is not None:
            self._run(*mine)
        else:
            done.wait()
        with self.lock:
            error = self.error
        if error is not None:
            raise error

    def last(self):
        with self.lock:
            return self.value

    def _info(self):
        now = self.clock()
        return {"as_of": self.at, "age": None if self.at is None else max(0.0, now - self.at),
                "reading_since": self.running[1] if self.running else None,
                "error": "%s: %s" % (type(self.error).__name__, self.error) if self.error else None}


def stamp(doc, info, clock=time.time):
    """The document as served: a copy with `kept` {as_of, age_seconds, reading_since} (ISO, UTC) for the page to say how
    old what it shows is."""
    import datetime

    def iso(t):
        return None if t is None else datetime.datetime.fromtimestamp(t, datetime.timezone.utc).isoformat(
            timespec="seconds")
    out = dict(doc)
    out["kept"] = {"as_of": iso(info["as_of"]), "age_seconds": None if info["age"] is None else round(info["age"], 1),
                   "reading_since": iso(info["reading_since"])}
    return out


def pending(info, what, clock=time.time):
    """The answer before the first document: (503, {error, pending, reading_since}) saying how long the read has run."""
    since = info.get("reading_since")
    if info.get("error") and since is None:
        return 503, {"error": "%s could not be read: %s" % (what, info["error"])}
    secs = 0 if since is None else max(0, int(clock() - since))
    return 503, {"error": "%s is being read: the read began %d second%s ago; this screen asks again" % (
        what, secs, "" if secs == 1 else "s"), "pending": True, "reading_for": secs}
