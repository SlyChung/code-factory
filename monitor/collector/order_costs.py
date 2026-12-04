"""v19.2 addendum (A5): which order a session's tokens are spent on, and how each order went, from the board's record.

  order_of(agent)   the order the agent has picked in the record now, or None: the history store asks it as each token
                    arrives, so a token after the form (the order reported, held or stuck) is no order's
  info()            {order: {agent, type, picked, ended, how}} from the record's log: the first pick, the last ending
                    after it and what that ending was (done, held, stuck or denied); ended None while it is worked

Counts, names, ids and times only: the record's notes, questions and reports are never read here. With no record (a
vault not converted) both answer nothing, and no order row is written.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.join(os.path.dirname(os.path.dirname(HERE)), "bin")
if BIN not in sys.path:
    sys.path.insert(0, BIN)

# a log entry's `what` -> how the order ended with it; a confirm that leaves it picked (tests accepted) is no ending
ENDINGS = {"done": "done", "ask": "held", "run": "held", "wait": "held", "stuck": "stuck", "rule deny": "denied",
           "rule confirm": "done"}


class OrderCosts:
    def __init__(self, vault, types=None):
        """vault: the vault's folder; types: {agent stem: factory type} (factory_site's)."""
        self.vault, self.types = vault, dict(types or {})

    def _board(self):
        import board
        return board if board.exists(self.vault) else None

    def order_of(self, agent):
        try:
            b = self._board()
            if b is None:
                return None
            for o in b.load_cached(self.vault).orders.values():
                if o.get("agent") == agent and o.get("status") == "picked":
                    return o["id"]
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
                r["ended"], r["how"] = None, None
            elif what in ENDINGS and r["picked"] is not None:
                if what == "rule confirm" and (e.get("fields") or {}).get("status") == "picked":
                    continue                                    # tests accepted, code next: worked on
                r["ended"], r["how"] = t, ENDINGS[what]
        return out
