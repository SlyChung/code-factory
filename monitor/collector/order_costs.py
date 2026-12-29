"""v19.2 addendum (A5): which order a session's tokens are spent on, and how each order went, from the board's record.

  order_of(agent)   the order the agent has picked in the record now, or None: the history store asks it as each token
                    arrives, so a token after the form (the order reported, held or stuck) is no order's
  info()            {order: {agent, type, picked, ended, how}} from the record's log: the first pick, the last ending
                    after it and what that ending was (done, held, stuck or denied); ended None while it is worked.
                    v19.3 (K1): a planner's job the same way, from the kit's start and stop lines (how: filed, nothing
                    filed, down)

Counts, names, ids and times only: the record's notes, questions and reports are never read here. With no record (a
vault not converted) both answer nothing, and no order row is written.
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.join(os.path.dirname(os.path.dirname(HERE)), "bin")
if BIN not in sys.path:
    sys.path.insert(0, BIN)
import factory_site  # noqa: E402,F401
import names as naming  # noqa: E402  (hooks/, on the path from factory_site)

# a log entry's `what` -> how the order ended with it; a confirm that leaves it picked or open (tests accepted) ends none
ENDINGS = {"done": "done", "ask": "held", "run": "held", "wait": "held", "stuck": "stuck", "rule deny": "denied",
           "rule confirm": "done"}
AGAIN = 2.0      # seconds: the picked orders are read again at least this often, whatever the log's size and time say


class OrderCosts:
    def __init__(self, vault, types=None):
        """vault: the vault's folder; types: {agent stem: factory type} (factory_site's)."""
        self.vault, self.types = vault, dict(types or {})
        self._last = None               # (the log's key, when, {agent: [the orders it has picked, by number]})

    def _board(self):
        import board
        return board if board.exists(self.vault) else None

    def _picked(self, b):
        """{agent: [the orders it has picked, by number]}. v22.1 (K3): asked at every token and tool call, so the record is
        read when its log has moved (every write of the kit's adds a line) and at least every AGAIN seconds, not each
        time."""
        key, now, last = b.log_key(self.vault), time.monotonic(), self._last
        if key is not None and last and last[0] == key and 0 <= now - last[1] < AGAIN:
            return last[2]
        out = {}
        for o in b.load(self.vault).orders.values():
            if o.get("status") == "picked":
                out.setdefault(o.get("agent"), []).append(o["id"])
        for ids in out.values():
            ids.sort(key=b.order_number)
        self._last = (key, now, out)
        return out

    def order_of(self, agent, hint=None):
        """v21 (K5): with several orders picked, a subagent's run goes to the one its description names (`wo27`, as
        the charters ask), else to the first picked by number, as a main session's tokens do."""
        try:
            b = self._board()
            if b is None:
                return None
            picked = self._picked(b).get(agent, [])
            said = {naming.number_in("orders", n) for n in naming.in_text(hint)}
            named = [i for i in picked if naming.number_in("orders", i) in said]
            if named or picked:
                return (named or picked)[0]
            if self.types.get(agent) == "planner":      # v19.3 (K1): the job the kit started it for, until stopped
                last = None
                for e in b.log_entries(self.vault):
                    if e.get("kind") == "job" and e.get("agent") == agent:
                        last = e
                return last["id"] if last and last.get("what") == "start" else None
        except Exception:
            return None
        return None

    def info(self):
        try:
            b = self._board()
            if b is None:
                return {}
            rec = b.load_cached(self.vault)
            entries = b.log_entries(self.vault)
        except Exception:
            return {}
        out = {}
        for e in sorted((e for e in entries if e.get("kind") == "order"), key=lambda e: e.get("t") or 0):
            oid, what, t = e.get("id"), e.get("what"), e.get("t")
            o = rec.orders.get(oid)
            if o is None:
                continue
            r = out.setdefault(oid, {"agent": o.get("agent"), "type": self.types.get(o.get("agent")), "picked": None,
                                     "ended": None, "how": None})
            if what == "pick":
                if r["picked"] is None:
                    r["picked"] = t
                if e.get("who") in self.types:                  # v2.0.0 (K2): its task may be another agent's by now
                    r["agent"], r["type"] = e["who"], self.types[e["who"]]
                r["ended"], r["how"] = None, None
            elif what in ENDINGS and r["picked"] is not None:
                if what == "rule confirm" and (e.get("fields") or {}).get("status") in ("picked", "open"):
                    continue                                    # tests accepted, code next: worked on (open: v22.2, it
                    # had been stuck and freed, and waits for its trade's pick)
                r["ended"], r["how"] = t, ENDINGS[what]
        before = {}                                             # v21.8: each job's row before its last start
        for e in sorted((e for e in entries if e.get("kind") == "job"), key=lambda e: e.get("t") or 0):
            if e.get("what") == "stop" and (e.get("fields") or {}).get("how") == b.NOT_STARTED and e.get("id") in before:
                was = before.pop(e["id"])                       # that start did not come off: as if never made
                out.pop(e["id"]) if was is None else out.update({e["id"]: was})
                continue
            if e.get("what") == "start":
                before[e.get("id")] = dict(out[e.get("id")]) if e.get("id") in out else None
            r = out.setdefault(e.get("id"), {"agent": e.get("agent"), "type": self.types.get(e.get("agent")),
                                             "picked": None, "ended": None, "how": None})    # v19.3 (K1): a planner's job
            if e.get("what") == "start":
                r["picked"], r["ended"], r["how"] = r["picked"] or e.get("t"), None, None
            elif e.get("what") == "stop":
                r["ended"], r["how"] = e.get("t"), (e.get("fields") or {}).get("how") or "filed"
        return out
