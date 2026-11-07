"""GET /api/routes?period=<release>|current (v15.4, K1): who writes to whom, by factory release.

What is read, and nothing else: the NAMES and modification times of the `.md` letter files in every mailbox folder
directly under the correspondence root and its handled/ folder, and in each retired mailbox in the frozen folder
(layout.frozen) and its handled/. The run-request queue (layout.runs) is not mail and is left out; a folder inside a
mailbox (a package's) is never entered, so a package counts once, by its cover letter. No letter is opened.

A letter's sender is the stem in its name (health_source.parse_name), old stems mapped through the agents' aliases: an
agent on the roster, the owner or a retired agent is its own row; any other sender is a design session, one `design`
row. Its mailbox is the folder it is filed in, old names mapped the same way. Its time is the file's modification time,
held to the day its name gives.

The periods: one per release installed, from the record of installs, or, before the record, from the vault's factory:
lines (health_source.read_upgrades, which every screen reads); `current` runs from the last install to now. A period's
working days are the whole days inside it with at least monitor.working_day_files letter files in the factory; its
per-working-day figures count the letters of those days only, so a period with none (just after an install) gives raw
counts and its hours, never a figure extrapolated from a few hours.

What is served: counts, stems and mailbox names, the periods' times. Never a slug, a subject, a body or a path.
Standard library only."""
import datetime
import os
import stat
import threading
import time

import factory_site as site
import health_source
import letters_source

DAY_S = 86400
CACHE_S = 60.0                 # the letters are listed again at most once a minute
DESIGN = "design"


def _iso(t, tz):
    return datetime.datetime.fromtimestamp(t, tz).isoformat()


def _day_start(day, tz):
    d = datetime.date.fromisoformat(day)
    return datetime.datetime(d.year, d.month, d.day, tzinfo=tz).timestamp()


def _at(text):
    try:
        t = datetime.datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None
    if t.tzinfo is None:
        t = t.replace(tzinfo=datetime.timezone.utc)
    return t.timestamp()


class RoutesSource:
    """root: the correspondence root; tz: the factory's zone; vault: the vault root, for the releases before the record
    (or None); working_day_min: monitor.working_day_files."""

    def __init__(self, root, tz, vault=None, clock=time.time, working_day_min=None):
        self.root, self.tz, self.vault, self.clock = root, tz, vault, clock
        self.working_day_min = int(working_day_min if working_day_min is not None else health_source.WORKING_DAY_FILES)
        self.lock = threading.Lock()
        self._cache = None             # (listed at, letters)

    # ------------------------------------------------------------------ the letters
    def _files(self, folder):
        """[(name, mtime)] of the regular .md files directly in folder; [] when it cannot be listed."""
        out = []
        try:
            with os.scandir(folder) as it:
                for e in it:
                    if e.name.startswith(".") or not e.name.endswith(".md"):
                        continue
                    try:
                        st = e.stat(follow_symlinks=False)
                    except OSError:
                        continue
                    if stat.S_ISREG(st.st_mode):
                        out.append((e.name, st.st_mtime))
        except OSError:
            return []
        return out

    def _dirs(self, folder):
        try:
            with os.scandir(folder) as it:
                return sorted(e.name for e in it if not e.name.startswith(".") and e.is_dir(follow_symlinks=False)
                              and letters_source.MAILBOX_RE.fullmatch(e.name))
        except OSError:
            return []

    def letters(self):
        """[(t, day, sender row, mailbox)], listed at most once a CACHE_S."""
        now = self.clock()
        with self.lock:
            if self._cache is not None and now - self._cache[0] < CACHE_S:
                return self._cache[1], self._cache[2]
        frozen, broadcast = (list(site.SITE.excluded) + ["_frozen", "everybody"])[:2]
        runs = getattr(site.SITE, "runs", "runs")
        aliases = dict(site.SITE.aliases)
        boxes, retired = [], []
        for name in self._dirs(self.root):
            if name == runs:
                continue
            if name == frozen:
                retired = self._dirs(os.path.join(self.root, frozen))
                boxes += [(os.path.join(frozen, r), r) for r in retired]
                continue
            boxes.append((name, health_source._alias(name.lower(), aliases) if name != broadcast else name))
        roster = set(site.SITE.roster)
        own = roster | {site.SITE.owner} | set(retired)
        known = sorted(own | set(aliases) | {b for _, b in boxes}, key=len, reverse=True)
        out = []
        for rel, box in boxes:
            for handled in (False, True):
                folder = os.path.join(self.root, rel, *([health_source.HANDLED] if handled else []))
                for name, mtime in self._files(folder):
                    p = health_source.parse_name(name, known, aliases)
                    if p is None or len(out) >= health_source.MAX_FILES:
                        continue
                    day, sender, _ = p
                    lo = _day_start(day, self.tz)
                    t = min(max(mtime, lo), lo + DAY_S - 1)        # the file's time, held to its name's day
                    out.append((t, day, sender if sender in own else DESIGN, box))
        out.sort()
        with self.lock:
            self._cache = (now, out, sorted(retired))
        return out, sorted(retired)

    # ------------------------------------------------------------------ the periods
    def periods(self, letters):
        """[{id, release, start, end}] oldest first; the last is `current`, to now."""
        ups = []
        if self.vault:
            try:
                found, _ = health_source.read_upgrades(self.vault)
            except OSError:
                found = []
        else:
            found = []
            if site.SITE.installs:
                src = {"record_skipped": 0}
                for i in health_source.read_installs(site.SITE.installs, src) or []:
                    found.append(dict(i, source="install"))
        for u in found:
            if not u.get("d") or u.get("status") == "proposed":
                continue
            start = _at(u["at"]) if u.get("at") else None
            ups.append((start if start is not None else _day_start(u["d"], self.tz),
                        health_source.release_number(u["short"]), u["short"]))
        ups.sort()
        now = self.clock()
        out, seen = [], {}
        for i, (start, _, short) in enumerate(ups):
            seen[short] = seen.get(short, 0) + 1
            pid = short if seen[short] == 1 else "%s@%s" % (short, datetime.datetime.fromtimestamp(start, self.tz).date())
            end = ups[i + 1][0] if i + 1 < len(ups) else now
            out.append({"id": pid, "release": short, "start": start, "end": end})
        if out:
            out[-1]["id"] = "current"
        else:
            first = letters[0][0] if letters else now
            out.append({"id": "current", "release": None, "start": first, "end": now})
        return out

    def _figures(self, p, letters, per_day):
        start, end = p["start"], p["end"]
        inside = [L for L in letters if start <= L[0] < end]
        whole = []
        day = datetime.datetime.fromtimestamp(start, self.tz).date()
        while True:
            lo = _day_start(day.isoformat(), self.tz)
            if lo + DAY_S > end:
                break
            if lo >= start and per_day.get(day.isoformat(), 0) >= self.working_day_min:
                whole.append(day.isoformat())
            day += datetime.timedelta(days=1)
        return inside, set(whole)

    # ------------------------------------------------------------------ the document
    def doc(self, query):
        params = {}
        for part in (query or "").split("&"):
            k, _, v = part.partition("=")
            if k:
                params[k] = v
        letters, retired = self.letters()
        per_day = {}
        for _, day, _, _ in letters:
            per_day[day] = per_day.get(day, 0) + 1
        periods = self.periods(letters)
        want = params.get("period") or "current"
        chosen = next((p for p in periods if p["id"] == want), None)
        if chosen is None and periods[-1]["release"] == want:
            chosen = periods[-1]
        if chosen is None:
            return 400, {"error": "no period %s: one of %s" % (want[:20], ", ".join(p["id"] for p in periods))}
        listed = []
        for p in periods:
            inside, whole = self._figures(p, letters, per_day)
            listed.append({"id": p["id"], "release": p["release"], "start": _iso(p["start"], self.tz),
                           "end": _iso(p["end"], self.tz), "hours": round((p["end"] - p["start"]) / 3600.0, 1),
                           "working_days": len(whole), "total": len(inside)})
        inside, whole = self._figures(chosen, letters, per_day)
        cells = {}
        for _, day, sender, box in inside:
            c = cells.setdefault((sender, box), [0, 0])
            c[0] += 1
            if day in whole:
                c[1] += 1
        roster = list(site.SITE.roster)
        order = {s: i for i, s in enumerate(roster + [site.SITE.owner] + retired + [DESIGN])}
        senders = sorted({s for s, _ in cells}, key=lambda s: (order.get(s, len(order)), s))
        boxes = sorted({b for _, b in cells}, key=lambda b: (order.get(b, len(order)), b))
        n_whole = len(whole)
        on_whole = sum(c[1] for c in cells.values())
        busiest = max(cells.items(), key=lambda kv: (kv[1][0], -order.get(kv[0][0], 99), -order.get(kv[0][1], 99)),
                      default=None)
        total = len(inside)
        me = next(p for p in listed if p["id"] == chosen["id"])
        return 200, {
            "period": chosen["id"], "release": chosen["release"], "start": me["start"], "end": me["end"],
            "hours": me["hours"], "working_days": n_whole, "total": total, "working_total": on_whole,
            "partial": n_whole == 0,
            "per_working_day": round(on_whole / n_whole, 2) if n_whole else None,
            "owner_share": round(sum(c[0] for (s, b), c in cells.items() if b == site.SITE.owner) / total, 4) if total else None,
            "busiest": {"from": busiest[0][0], "to": busiest[0][1], "n": busiest[1][0]} if busiest else None,
            "senders": senders, "mailboxes": boxes,
            "cells": [{"from": s, "to": b, "n": c[0], "wd": c[1],
                       "per_day": round(c[1] / n_whole, 2) if n_whole else None} for (s, b), c in sorted(
                           cells.items(), key=lambda kv: (order.get(kv[0][0], 99), kv[0][0], order.get(kv[0][1], 99), kv[0][1]))],
            "periods": listed, "working_day_min": self.working_day_min, "owner": site.SITE.owner,
        }
