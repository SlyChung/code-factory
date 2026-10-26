"""Data stack: the stdout JSON document of the factory's status command (monitor.status_cmd), passed through untouched.

The command is run without a shell, with a timeout, at most once per CACHE_SECONDS (the result of a failure is
cached for the same time, so a broken command is not retried faster than a working one). The document is parsed
and re-serialised by the HTTP layer; no key is added, removed or reordered. Failure text is bounded and never
contains the command's output (it may hold paths or counts of the operator's data)."""
import json
import subprocess
import threading
import time

TIMEOUT = 20
CACHE_SECONDS = 30
MAX_OUTPUT = 4 * 1024 * 1024


class DataStackSource:
    def __init__(self, argv, clock=time.monotonic, timeout=TIMEOUT, cache_seconds=CACHE_SECONDS, cwd=None):
        self.argv = list(argv)
        self.cwd = cwd             # project.root: a relative status command is the factory's own
        self.clock = clock
        self.timeout = timeout
        self.cache_seconds = cache_seconds
        self.lock = threading.Lock()
        self.fetched = None      # clock reading of the last run
        self.value = None
        self.source = {"ok": False, "error": "not run yet"}
        self.runs = 0            # how many times the command was started (tests)

    def get(self):
        """-> (document | None, source dict). Runs the command only when the cache is older than the window."""
        with self.lock:
            now = self.clock()
            if self.fetched is None or now - self.fetched >= self.cache_seconds:
                self.value, self.source = self._run()
                self.fetched = self.clock()
            return self.value, dict(self.source)

    def _run(self):
        if not self.argv:
            return None, {"ok": False, "error": "no command configured"}
        self.runs += 1
        try:
            p = subprocess.run(self.argv, shell=False, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, timeout=self.timeout, check=False,
                               cwd=self.cwd)
        except subprocess.TimeoutExpired:
            return None, {"ok": False, "error": "timeout after %gs" % self.timeout}
        except (OSError, ValueError) as e:
            return None, {"ok": False, "error": "cannot run command (%s)" % type(e).__name__}
        if p.returncode != 0:
            return None, {"ok": False, "error": "exit status %d" % p.returncode}
        if len(p.stdout) > MAX_OUTPUT:
            return None, {"ok": False, "error": "output too large"}
        try:
            doc = json.loads(p.stdout.decode("utf-8"))
        except (ValueError, RecursionError):
            return None, {"ok": False, "error": "output is not valid JSON"}
        return doc, {"ok": True}
