"""Mail health (the Health screen): per-day counts of the
fleet's letters, the work orders they name, and the factory upgrades from the vault's Decision Log.

What is read, and nothing else:
  * the NAMES and SIZES of the `.md` letter files in every mailbox folder directly under the correspondence root and its
    handled/ folder, _frozen/ and everybody/ included (a file is a letter when its name is YYYY-MM-DD-<sender>-<slug>.md;
    folders inside a mailbox and symlinks are left out). Words are bytes / 6.3, so no letter is opened for them;
  * for every letter, the `**Asking for:**` header line, through the item 7 header reader (letters_source.read_headers:
    the header block only, never the body), which item 7 already reads. For a letter in <owner>/ it is classified at
    once into one of four kinds; for any letter, whether its stem is `a work package` or `an inspection` and whether its
    sender may send that stem (the owner, 2026-10-30). The line itself is never kept;
  * from the vault: the notes in vault.decisions (`Decisions/`), only their `factory:` lines (v11) and their front
    matter's `by:` and `by_default:`, counted, never kept (v16.2); and, only when the
    settings name them, the page vault.decision_log names (only its `factory:` lines; a factory part-way through moving
    its vault) and vault.moved_paths (old agent names -> new ones). No page is read at a default path.

v16.2 (K4): the number of citation findings in the crews' repositories, from the collector's reader (bin/citations.py),
at each full recompute; never a path or a line.

What is served: counts per day and per group, word counts as numbers, work order numbers with their first and
last dates, design session names (only when they are mailbox names; any other sender counts under one fixed key) and the upgrade entries vault writes for this screen. Never a
slug, a subject, an ask line, a path or a body. Nothing about a letter is logged or put in an exception message.

The mail figures are recomputed nightly (RECOMPUTE_AT, local time) and at startup; the open items in <owner>/ (one folder
listing) on every collector pass. The open count is recorded per day in the history store; its last value of a day is
that day's end-of-day count. Standard library only."""
import datetime
import json
import os
import re
import stat
import sys
import threading
import time

import letters_source
import factory_site as site  # noqa: E402
import mailnames  # noqa: E402  (hooks/, on the path from factory_site)
import names as naming  # noqa: E402  (hooks/, on the path from factory_site)

# The routing groups, in column order. The last is the owner's mailbox (site.SITE.owner), so groups() builds the tuple.
CORE_GROUPS = ("vault", "planner", "inspector")
SUCCEEDED_BY = {"orchestrator": "planner"}   # v19.3: a retired type's letters count in its successor's column
KIND_GROUP = {"trade": "trades"}   # core agents are groups of their own (by type); any other kind counts with daemons
HANDLED = "handled"
BYTES_PER_WORD = 6.3
WORKING_DAY_FILES = 20
CAP_WORDS = 400
RECOMPUTE_AT = (3, 0)          # local time of the nightly recompute
MAX_DAYS = 730                 # days kept back from today
MAX_FILES = 200000             # letter files counted at once; past this a file is skipped (and counted)
MAX_VAULT_BYTES = 2 * 1024 * 1024
ASK_KINDS = ("hands", "decision", "awareness", "none")
# v14.2 (K1): a kit release is vN or vN.M, each part 1 to 4 digits, as bin/fleetkit.py's RELEASE (a test keeps them one)
RELEASE = re.compile(r"^v([0-9]{1,4})(?:\.([0-9]{1,4}))?\Z")


def release_number(short):
    """An upgrade's place among the releases, numeric by part (v14 < v14.2 < v14.10 < v15); (-1,) when its short name is
    not a release (the upgrades from before the kit)."""
    m = RELEASE.match(short or "")
    return tuple(int(p) for p in m.groups() if p is not None) if m else (-1,)


def newest_first(ups):
    """By day, newest first; on one day, the later release first (a catch-up installs several in a day)."""
    ups.sort(key=lambda u: (u["d"], release_number(u["short"])), reverse=True)


# static/health-logic.js METRICS. v11: "released" (work released by the orchestrator) is gone, since under v10 only the
# orchestrator sends work orders; "taskFile" (letters whose name carries a task's ID) is the v10 convention.
METRIC_IDS = ("dist", "files", "words", "median", "over", "ack", "copy", "toA", "decShare", "handsShare", "wA", "woFile",
              "taskFile", "perWO", "sameDay", "orch", "plan", "t2t", "insp", "badStem")
# v10's protocol (mail/PROTOCOL.md): who may send two stems, and who may receive one (the owner, 18:42). "owner" is
# the owner's mailbox; "orchestrator" and "vault" any agent of that type. The other stems are anyone's, so they are
# not counted.
STEM_SENDERS = {"a work package": ("orchestrator",), "an inspection": ("orchestrator", "owner")}
STEM_RECIPIENTS = {"a vault update": ("vault",)}
# v12, the owner's call of 2026-11-01: the vault sends `an inspection` too, for its own chores: a letter whose task is a
# `component: vault` task on the board (VAULT_COMPONENT). For any other task it is counted as from the wrong sender.
OWN_CHORE_SENDERS = {"an inspection": ("vault",)}
VAULT_COMPONENT = "vault"
MAX_STEM_LETTERS = 200         # offending letters listed, newest first
MAX_DECISIONS = 5000           # decision notes read at once

LETTER_RE = re.compile(r"^(\d{4}-\d\d-\d\d)-(.+)\.md$")
DATE_RE = re.compile(r"(\d{4}-\d\d-\d\d)")
NAME_RE = re.compile(r"[a-z0-9_]{1,64}")


ACK_RE = re.compile(r"received|acknowledg|noted|thanks|accepted|logged|recorded|confirmed", re.I)
HANDS_RE = re.compile(r"\b(?:run|install|sudo|chattr|edit|create|restart|cron|config)", re.I)
DECISION_RE = re.compile(r"\b(?:choices?|decide[sd]?|approve[sd]?|rulings?|answer(?:s|ed)?|which|whether|yes)\b", re.I)
ARROW_RE = re.compile(r"\s(?:→|->|=>)\s")
QUERY_DATE_RE = re.compile(r"^\d{4}-\d\d-\d\d$")


# ------------------------------------------------------------------ the rules
def ask_kind(line):
    """The keyword classifier: hands, then decision, else awareness; a missing line is none."""
    if line is None or not line.strip():
        return "none"
    if HANDS_RE.search(line):
        return "hands"
    if DECISION_RE.search(line):
        return "decision"
    return "awareness"


def _alias(name, aliases):
    for _ in range(8):
        nxt = aliases.get(name)
        if nxt is None or nxt == name:
            break
        name = nxt
    return name


def parse_name(name, known, aliases):
    """A letter's file name -> (date, sender, slug), or None when it is not YYYY-MM-DD-<sender>-<slug>.md. The sender is
    the longest known name the part after the date starts with, else the text up to the next "-"; old
    names are mapped to new ones."""
    m = LETTER_RE.match(name)
    if not m:
        return None
    try:
        datetime.date.fromisoformat(m.group(1))
    except ValueError:
        return None
    rest = m.group(2).lower()
    who = None
    for k in known:                                  # longest first
        if rest == k or rest.startswith(k + "-"):
            who = k
            break
    if who is None:
        who = rest.split("-", 1)[0]
    if not who:
        return None
    return m.group(1), _alias(who, aliases), rest[len(who) + 1:]


def groups():
    """The routing groups in column order: vault, planner, inspector, trades, daemons, design, the owner."""
    return CORE_GROUPS + ("trades", "daemons", "design", site.SITE.owner)


FOUND = {"front matter": "YAML front matter", "other block": "another block", "none": "no header"}   # v17.11 (K4)


def frozen():
    """The frozen folder (layout.frozen), or None."""
    return site.SITE.excluded[0] if site.SITE.excluded else None


def not_letters():
    """v17.11 (K4): the folders the letters walk counts nothing from, as mailboxes_now does: the run queue (layout.runs;
    run requests carry front matter by design) and the frozen folder, which no agent reads (OPEN.md Q26, the owner
    11-21). A frozen letter's name still marks its day a freeze. The broadcast folder stays: every agent reads it."""
    return {site.SITE.runs} | ({frozen()} if frozen() else set())


def not_a_group():
    """Mailboxes counted in every total with no routing column: the frozen and broadcast folders."""
    return site.SITE.excluded


def group_of(name, roster):
    """vault | planner | inspector | trades | daemons | design | <owner>: a name that is neither on the roster nor
    the owner is a design session. A core agent's group is its type."""
    if name == site.SITE.owner:
        return site.SITE.owner
    kind = roster.get(name)
    if kind is None:
        return "design"
    if kind == "core":
        kind_type = site.SITE.types.get(name, name)
        kind_type = SUCCEEDED_BY.get(kind_type, kind_type)
        return kind_type if kind_type in CORE_GROUPS else "daemons"
    return KIND_GROUP.get(kind, "daemons")


def parse_moved_paths(text, roster):
    """Old -> new agent names from the Moved Paths register: lines `old → new` (or -> / =>), or table rows whose first
    two cells are the old and the new path. A path counts by its last segment; a pair counts only when the new name
    is a roster agent or the owner (renames of anything else do not matter here)."""
    def leaf(cell):
        s = cell.replace("`", "").replace("*", "").strip().strip("/").lower()
        s = s.rsplit("/", 1)[-1].strip()
        return s if NAME_RE.fullmatch(s) else None

    out = {}
    for line in text.splitlines():
        parts = ARROW_RE.split(line, 1)
        if len(parts) == 2:
            pair = (parts[0].lstrip("-*| \t"), parts[1].split("|")[0].split(" (")[0])
        else:
            cells = [c for c in line.strip().strip("|").split("|")]
            if line.lstrip().startswith("|") and len(cells) >= 2:
                pair = (cells[0], cells[1])
            else:
                continue
        old, new = leaf(pair[0]), leaf(pair[1])
        if old and new and old != new and (new in roster or new == site.SITE.owner):
            out[old] = new
    return out


def parse_decision_log(text):
    """The `factory:` lines of the Decision Log:

        factory: <short name> | <full name> | kind: mail | baseline | not mail (<reason>) | moves: <ids> | status: proposed | in force

    The date is the first YYYY-MM-DD on the line before `factory:`, else the last one in a heading above it. ->
    (upgrades, counts): an unknown `moves` id is dropped and counted, a line with no date or no kind is skipped and
    counted. Only these fields are kept."""
    ups, counts = [], {"entries": 0, "unknown_moves": 0, "skipped": 0}
    heading_date = None
    for line in text.splitlines():
        s = line.strip()
        low = s.lower()
        i = low.find("factory:")
        if i == -1:
            if s.startswith("#"):
                m = DATE_RE.search(s)
                if m:
                    heading_date = m.group(1)
            continue
        m = DATE_RE.search(s[:i])
        date = m.group(1) if m else heading_date
        fields = [f.strip().strip("*`_ ").strip() for f in s[i + len("factory:"):].split("|")]
        u = {"d": date, "short": fields[0] if fields else "", "name": fields[1] if len(fields) > 1 else "",
             "status": "", "kind": None, "moves": []}
        for f in fields[2:]:
            k, _, v = f.partition(":")
            k, v = k.strip().lower(), v.strip()
            if k == "kind":
                vl = v.lower()
                if vl == "mail":
                    u["kind"] = "mail"
                elif vl == "baseline":
                    u["kind"] = "baseline"
                elif vl.startswith("not mail"):
                    u["kind"] = "other"
                    r = re.search(r"\(([^)]{1,60})\)", v)
                    u["note"] = (r.group(1).strip() + ", not mail") if r else "not mail"
            elif k == "moves":
                for mid in (x.strip() for x in v.split(",")):
                    if not mid:
                        continue
                    if mid in METRIC_IDS:
                        u["moves"].append(mid)
                    else:
                        counts["unknown_moves"] += 1
            elif k == "status":
                u["status"] = "proposed" if v.lower().startswith("proposed") else ""
        try:
            ok = date is not None and u["kind"] is not None and bool(u["short"]) and bool(datetime.date.fromisoformat(date))
        except ValueError:
            ok = False
        if not ok:
            counts["skipped"] += 1
            continue
        if not u["name"]:
            u["name"] = u["short"]
        counts["entries"] += 1
        ups.append(u)
    newest_first(ups)
    return ups, counts


def _who(roles):
    allowed = set()
    for who in roles:
        if who == "owner":
            allowed.add(site.SITE.owner)
        else:
            allowed.update(st for st, ty in (site.SITE.types or {}).items() if ty == who)
            allowed.add(who)
    return allowed


def stem_rule(line, sender, box=None, task=None, chores=frozenset()):
    """-> None when the Asking for line carries none of the ruled stems, else (stem, True) when its sender may send it
    and its mailbox may receive it, (stem, False) when not (STEM_SENDERS, STEM_RECIPIENTS; OWN_CHORE_SENDERS when the
    letter's task is one of chores, the vault's own)."""
    if not line:
        return None
    s = line.replace("*", "").replace("`", "").strip().lower()
    stem = next((k for k in list(STEM_SENDERS) + list(STEM_RECIPIENTS) if s.startswith(k)), None)
    if stem is None:
        return None
    if stem in STEM_SENDERS:
        if task is not None and task in chores and sender in _who(OWN_CHORE_SENDERS.get(stem, ())):
            return stem, True
        return stem, sender in _who(STEM_SENDERS[stem])
    return stem, box in _who(STEM_RECIPIENTS[stem])


class Letter:
    """One letter file, as counted: no slug kept beyond the flags derived from it."""
    __slots__ = ("date", "sender", "key", "box", "words", "ack", "wos", "ask", "task", "stem", "bad_form")

    def __init__(self, date, sender, slug, box, size, ask, task=False, stem=None, bad_form=False):
        self.bad_form = bool(bad_form)   # v15.2 (K5): its header is not the protocol's **From:** block
        self.task = bool(task)       # its name carries a task's or goal's ID (hooks/mailnames.py)
        self.stem = stem             # None: neither stem; True: from a sender who may send it; False: from one who may not
        self.date, self.sender, self.box, self.ask = date, sender, box, ask
        self.key = (date, sender, hash(slug))         # a distinct letter: (date, sender, slug); the slug is not kept
        self.words = size / BYTES_PER_WORD
        self.ack = bool(ACK_RE.search(slug))
        n = naming.number_in("orders", slug)          # wo27-tests-ready: the order its name carries
        self.wos = (n,) if n else ()


def _median(values):
    v = sorted(values)
    n = len(v)
    if not n:
        return 0
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2


UNKNOWN_SENDER = "unknown sender"   # the one `ds` key for a sender fragment that is not a mailbox name; it holds a space,
#                                     which letters_source.MAILBOX_RE (and so every directory name read) cannot contain


def build_days(letters, today, roster=None, opens=None, mailboxes=None, frozen_days=()):
    """The per-day records of from Letter objects. today: a date; days run from the first letter (at most
    MAX_DAYS back) to today. opens: {YYYY-MM-DD: (open, oldest)}; a day without one reads null. mailboxes: the mailbox
    names (default: the boxes the letters sit in); a `ds` key is served only when it is one, else it is counted under
    UNKNOWN_SENDER and the fragment is dropped. -> (days, wos)."""
    roster = site.SITE.roster if roster is None else roster
    opens = opens or {}
    GROUPS = groups()
    gi = {g: i for i, g in enumerate(GROUPS)}
    boxes = {L.box for L in letters} if mailboxes is None else set(mailboxes)
    first = today - datetime.timedelta(days=MAX_DAYS)
    by_day = {}
    for L in letters:
        d = datetime.date.fromisoformat(L.date)
        if first <= d <= today:
            by_day.setdefault(L.date, []).append(L)
    start = min([datetime.date.fromisoformat(k) for k in by_day] +
                [datetime.date.fromisoformat(k) for k in frozen_days if first.isoformat() <= k <= today.isoformat()],
                default=today)
    days, wo_seen = [], {}
    d = start
    while d <= today:
        k = d.isoformat()
        ls = by_day.get(k, [])
        dist = {}
        for L in ls:
            dist[L.key] = max(dist.get(L.key, 0.0), L.words)
        wl = sorted(int(round(L.words)) for L in ls)
        snd, mx = [0] * 7, [0] * 49
        ask = [0, 0, 0, 0]
        to_a = w_a = wo = wo_td = wo_orch = ack = over = task = stems = bad_stem = bad_form = 0
        frz = k in frozen_days           # v17.11 (K4): a frozen letter marks its day, and is counted in no total
        ds = {}
        for L in ls:
            s = gi[group_of(L.sender, roster)]
            snd[s] += 1
            if L.box == site.SITE.excluded[0]:
                frz = True
            r = None if L.box in not_a_group() else gi[group_of(L.box, roster)]
            if r is not None:
                mx[s * 7 + r] += 1
            if L.box == site.SITE.owner:
                to_a += 1
                w_a += L.words
                ask[ASK_KINDS.index(L.ask or "none")] += 1
            if L.words > CAP_WORDS:
                over += 1
            if L.ack:
                ack += 1
            if L.task:
                task += 1
            if L.stem is not None:
                stems += 1
                bad_stem += not L.stem
            bad_form += L.bad_form
            if L.wos:
                wo += 1
                if r is not None and GROUPS[r] in ("trades", "daemons"):
                    wo_td += 1
                    if L.sender == "orchestrator":
                        wo_orch += 1
            if GROUPS[s] == "design":
                ds.setdefault(L.sender if L.sender in boxes else UNKNOWN_SENDER, [0, 0])[0] += 1
            if r is not None and GROUPS[r] == "design":
                ds.setdefault(L.box, [0, 0])[1] += 1
        for key, L in ((L.key, L) for L in ls):
            for n in L.wos:
                w = wo_seen.setdefault(n, {"n": n, "a": k, "b": k, "keys": set()})
                w["a"], w["b"] = min(w["a"], k), max(w["b"], k)
                w["keys"].add(key)
        is_today = d == today
        op = opens.get(k)
        days.append({"d": k, "dow": d.strftime("%a"), "wd": not is_today and len(ls) >= WORKING_DAY_FILES,
                     "frz": frz, "today": is_today, "files": len(ls), "dist": len(dist),
                     "words": int(round(sum(dist.values()))), "med": int(round(_median(wl))), "wl": wl, "over": over,
                     "ack": ack, "toA": to_a, "ask": ask, "wA": int(round(w_a)), "wo": wo, "task": task, "stems": stems, "badStem": bad_stem, "badFormat": bad_form, "woTD": wo_td,
                     "woOrch": wo_orch, "snd": snd, "mx": mx, "ds": ds,
                     "open": None if op is None else op[0], "oldest": None if op is None else op[1]})
        d += datetime.timedelta(days=1)
    wos = [{"n": w["n"], "a": w["a"], "b": w["b"], "l": len(w["keys"])} for w in sorted(wo_seen.values(), key=lambda w: w["n"])]
    return days, wos


def select(doc, query):
    """GET /api/health[?from=YYYY-MM-DD&to=YYYY-MM-DD]: the days inside the range (both ends optional, inclusive), the
    work orders touching it, every upgrade. Raises ValueError on a bad parameter (fixed texts only)."""
    from urllib.parse import parse_qs
    q = parse_qs(query or "", keep_blank_values=True)
    rng = {}
    for k, v in q.items():
        if k not in ("from", "to") or len(v) != 1 or not QUERY_DATE_RE.match(v[0]):
            raise ValueError("bad parameter %s" % ("from" if k == "from" else "to" if k == "to" else "name"))
        try:
            datetime.date.fromisoformat(v[0])
        except ValueError:
            raise ValueError("bad date in %s" % k) from None
        rng[k] = v[0]
    lo, hi = rng.get("from", "0000-00-00"), rng.get("to", "9999-99-99")
    if lo > hi:
        raise ValueError("from is after to")
    out = dict(doc)
    out["days"] = [r for r in doc["days"] if lo <= r["d"] <= hi]
    out["wos"] = [w for w in doc["wos"] if w["a"] <= hi and w["b"] >= lo]
    return out


# ------------------------------------------------------------------ reading
def vault_chores(vault):
    """The IDs of the board's `component: vault` tasks, read through the kit's one parser (bin/vaultnotes.py)."""
    if not vault:
        return frozenset()
    binp = os.path.join(site.KIT, "bin")
    if binp not in sys.path:
        sys.path.insert(0, binp)
    import vaultnotes
    out = set()
    with vaultnotes.one_look(vault):
        found = vaultnotes.grouped_notes(os.path.join(vault, vaultnotes.TASKS), vault=vault)   # v15.2: flat or by goal
        for rel, path in (found if isinstance(found, list) else [])[:MAX_DECISIONS]:
            try:
                task = vaultnotes.parse_task(vaultnotes.read_note(path), vaultnotes.note_id(rel))
            except vaultnotes.Malformed:
                continue
            if task["component"] == VAULT_COMPONENT:
                out.add(task["id"])
    return frozenset(out)


def names_now(vault):
    """The board's names as they are now (hooks/names.py), from the kit's own reader."""
    binp = os.path.join(site.KIT, "bin")
    if binp not in sys.path:
        sys.path.insert(0, binp)
    import board
    return board.names_now(vault) if vault else naming.Known()


def _named(name):
    return mailnames.parse(name)


def _carries_task(name):
    """True when a letter's file name says a task, a work order or a goal (hooks/mailnames.py, the kit's own parser)."""
    named = mailnames.parse(name)
    return bool(named and (named["task"] or named["wo"] or naming.goal_at(named["slug"])))


def read_upgrades(vault, decisions=None):
    """The factory upgrades: the factory: lines of the decision notes in decisions (default vault.decisions), then of the page
    vault.decision_log names (only when it does), the same upgrade (day, short name) once. -> (upgrades, newest first,
    {decisions, decision_log: "ok" | "missing" | "off", upgrades, unknown_moves, skipped_entries})."""
    src = {"decisions": "missing", "decision_log": "off", "upgrades": 0, "unknown_moves": 0, "skipped_entries": 0}
    ups, seen = [], set()

    def take(text):
        found, counts = parse_decision_log(text)
        src["unknown_moves"] += counts["unknown_moves"]
        src["skipped_entries"] += counts["skipped"]
        for u in found:
            if (u["d"], u["short"]) not in seen:
                seen.add((u["d"], u["short"]))
                ups.append(u)
    folder = os.path.join(vault, decisions or site.SITE.decisions or "Decisions")
    try:
        if stat.S_ISDIR(os.lstat(folder).st_mode):
            src["decisions"] = "ok"
            src["by"] = {"notes": 0, "defaulted": 0, "no_by": 0}      # v16.2 (K1), from the same one read
            for path in decision_files(folder)[:MAX_DECISIONS]:
                text = _read_small(path)
                if text is not None:
                    count_decided(src["by"], text)
                if text is not None and "factory:" in text.lower():
                    take(text)
    except OSError:
        pass
    if site.SITE.decision_log:
        text = _read_small(os.path.join(vault, site.SITE.decision_log))
        src["decision_log"] = "missing" if text is None else "ok"
        if text is not None:
            take(text)
    src.update(record="off" if not site.SITE.installs else "missing", record_skipped=0, not_installed=[])
    installs = read_installs(site.SITE.installs, src) if site.SITE.installs else None
    if installs:
        ups = with_record(ups, installs, changelog_rows(site.SITE.changelog), src)
    newest_first(ups)
    src["upgrades"] = len(ups)
    return ups, src


# ------------------------------------------------------------------ v16.2 (K1): who decided
def decided_by(text):
    """-> (by, by_default) from a decision note's front matter, as written; ("", False) when it has none."""
    lines = (text or "").split("\n")
    by, default = "", False
    if not lines or lines[0].strip() != "---":
        return by, default
    for line in lines[1:]:
        if line.strip() == "---":
            break
        key, sep, value = line.partition(":")
        value = value.split(" #", 1)[0].strip().strip("\"'").strip()
        if sep and key.strip() == "by":
            by = value
        elif sep and key.strip() == "by_default":
            default = value.lower() == "true"
    return by, default


def count_decided(counts, text):
    """Adds one decision note to {notes, defaulted (`by: vault`, `by_default: true`), no_by}, from its front matter."""
    by, default = decided_by(text)
    counts["notes"] += 1
    counts["defaulted"] += 1 if by == "vault" and default else 0
    counts["no_by"] += 0 if by else 1


# ------------------------------------------------------------------ v15.3 (K2): the record of installs
MAX_INSTALLS = 5000
DAY_RE = re.compile(r"^\d{4}-\d\d-\d\d\Z")


def read_installs(path, src):
    """The record's lines (fleetkit's installs.jsonl), oldest first, each {d, short, releases, backfilled, downgrade};
    a line that is not one is left out and counted (src["record_skipped"]). A link is never followed."""
    text = _read_small(path)
    if text is None:
        return None
    src["record"] = "ok"
    out = []
    for line in text.splitlines()[:MAX_INSTALLS]:
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except ValueError:
            item = None
        rel = item.get("releases") if isinstance(item, dict) else None
        if not isinstance(item, dict) or not RELEASE.match(str(item.get("release") or "")) \
                or not DAY_RE.match(str(item.get("day") or "")) or not isinstance(rel, list) \
                or not all(isinstance(r, str) and RELEASE.match(r) for r in rel):
            src["record_skipped"] += 1
            continue
        out.append({"d": item["day"], "short": item["release"], "releases": rel, "at": str(item.get("at") or ""),
                    "backfilled": bool(item.get("backfilled")), "downgrade": bool(item.get("downgrade"))})
    return out


_ROWS = {}


def changelog_rows(path):
    """{release: {title, kind}} from the kit checkout's CHANGELOG table (| vN | tagged | upgrade | kind | status |), read
    once per change of the file."""
    try:
        key = (path, os.stat(path).st_mtime_ns)
    except (OSError, TypeError):
        return {}
    if key not in _ROWS:
        rows = {}
        for line in (_read_small(path) or "").splitlines():
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) >= 4 and RELEASE.match(cells[0]) and cells[0] not in rows:
                rows[cells[0]] = {"title": cells[2] or cells[0], "kind": cells[3] or "kit"}
        _ROWS.clear()
        _ROWS[key] = rows
    return _ROWS[key]


def with_record(notes, installs, rows, src):
    """The upgrades drawn when the record exists: one per install, on its day, labelled with the release installed and
    carrying the releases its walk applied before it; a note naming that release gives it its words (name, kind,
    moves). A note for a release the walks carried gives nothing a tick; one for a release before the record is drawn as
    before; any other names a release never installed, and Health lists it (src["not_installed"])."""
    covered = {r for i in installs for r in [i["short"]] + i["releases"]}
    first = min(release_number(r) for r in covered)
    named = {}
    for u in sorted(notes, key=lambda u: u["d"]):
        named[u["short"]] = u
    out = []
    for i in installs:
        note, row = named.get(i["short"]), rows.get(i["short"])
        u = {"d": i["d"], "at": i["at"], "short": i["short"], "status": "", "carried": [
            {"release": r, "title": rows.get(r, {}).get("title", r)} for r in i["releases"] if r != i["short"]],
            "source": "install"}
        if note:
            u.update(name=note["name"] or i["short"], kind=note["kind"], moves=list(note["moves"]))
            if note.get("note"):
                u["note"] = note["note"]
        else:
            kind = (row or {}).get("kind", "kit")
            u.update(name=(row or {}).get("title", i["short"]), moves=[],
                     kind=kind if kind in ("mail", "baseline") else "other")
            if u["kind"] == "other":
                u["note"] = "%s, not mail" % kind
        for flag in ("backfilled", "downgrade"):
            if i[flag]:
                u[flag] = True
        out.append(u)
    for u in notes:
        if u["short"] in covered:
            continue
        if release_number(u["short"]) < first:
            out.append(u)
        else:
            src["not_installed"].append({"short": u["short"], "d": u["d"]})
    src["not_installed"].sort(key=lambda n: (n["d"] or "", release_number(n["short"])))
    return out


def decision_files(folder):
    """v15.2 (method/vault-layout.md): the decision notes flat in the folder and in each folder below it (a goal's, or
    Before phases), by name; a link to a folder is never followed."""
    out = []
    for name in sorted(os.listdir(folder)):
        if name.startswith("."):
            continue
        path = os.path.join(folder, name)
        if name.endswith(".md"):
            out.append((name, path))
        elif stat.S_ISDIR(os.lstat(path).st_mode):
            try:
                out += [(n, os.path.join(path, n)) for n in sorted(os.listdir(path)) if n.endswith(".md") and not n.startswith(".")]
            except OSError:
                continue
    return [p for _, p in sorted(out)]


def _read_small(path):
    """A vault file's text, or None. Never follows a symlink; at most MAX_VAULT_BYTES."""
    fd = None
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return None
        chunks, total = [], 0
        while total < MAX_VAULT_BYTES:
            b = os.read(fd, min(65536, MAX_VAULT_BYTES - total))
            if not b:
                break
            chunks.append(b)
            total += len(b)
        return b"".join(chunks).decode("utf-8", errors="replace")
    except OSError:
        return None
    finally:
        if fd is not None:
            os.close(fd)


def _ask_line(path):
    """-> (the `Asking for:` value of one letter, its header's kind), through the item 7 header reader, one read of the
    header block only (v15.2: the kind, for letters not in the protocol's block)."""
    return _head_of(path)[:2]


def _head_of(path):
    """_ask_line's two, and v17.3 (K5) the verdict line's reading (letters_source.verdict_of: "bad" for a Verdict line
    that is none of the four), from the same one read."""
    form = {}
    h = letters_source.read_headers(path, form=form)
    if h is None:
        return None, None, None
    v = h.get("asking for")
    return (v[0] if v else None), form.get("form"), letters_source.verdict_of(h.get("verdict"))


LETTER_NAME_RE = re.compile(r"[A-Za-z0-9._-]{1,200}\.md")      # v16.8: a name in the watcher's record, never a path


STEM_RE = re.compile(r"[a-z][a-z0-9_-]{0,40}")      # an agent's stem, as the watcher names it


def _mark(item, held):
    """V20 (H5): an alarm's item, `held: true` added when the halt raised it; otherwise as it was."""
    if held:
        item["held"] = True
    return item


def holder_of(where, now):
    """V20 (H5): -> held(t): whether what was raised at t (epoch seconds, an ISO time, or None for no start) is held,
    because the factory was halted then: t inside a halted span, the open halt to now included; no start, while
    halted now. A record that cannot be read starts at its file's own time, as the kit's clocks take it
    (halt_source.held_since, H-9 of the halt review). A reader that fails holds everything. `where`: the record's
    folder, or the record (halt_source)."""
    import halt_source
    if not where:
        return lambda t: False
    try:
        st = halt_source.state(where)
        halts = halt_source.held_since(where, now, st)
    except Exception:
        return lambda t: True

    def held(t):
        if isinstance(t, str):
            t = halt_source.parse_time(t)
        if t is None:
            return st is not None
        return any(s["from"] <= t and (s.get("open") or t < s["to"]) for s in halts)
    return held


def hold_doc(doc, held):
    """V20 (H5): a Health document built elsewhere (the sample server's) held as HealthSource holds its own: the
    watcher's alarm and silences, the stuck letters and the floor's red items, each by its start."""
    w = doc.get("watch") or {}
    if isinstance(w.get("alarm"), dict):
        _mark(w["alarm"], held(w["alarm"].get("since")))
    for item in w.get("silent") or ():
        _mark(item, held(item.get("since")))
    for item in doc.get("stuck") or ():
        _mark(item, held(item.get("since")))
    hold_floor(doc.get("floor"), held)
    return doc


def hold_floor(doc, held):
    """V20 (H5): the floor's red items (an order stalled, a trade idle with a free order, an order for the owner, an
    agent not working) marked `held` when raised inside a halt; the rest as the kit gave them. The board's stuck order
    is never held: it has no start, and a halt never made an order stuck (H-9 of the halt review). Nor is a factory.toml
    not taken up (v21.5): edited while halted, it is as wrong after."""
    if not isinstance(doc, dict):
        return doc
    for key in ("stuck", "idle_free"):
        for item in doc.get(key) or ():
            if isinstance(item, dict):
                _mark(item, held(item.get("since")))
    for item in (doc.get("board") or {}).get("for_owner") or ():
        if isinstance(item, dict) and item.get("why") != "stuck":
            _mark(item, held(item.get("since")))
    for item in doc.get("findings") or ():
        if isinstance(item, dict) and item.get("tone") == "red" and item.get("kind") != "config":
            _mark(item, held(item.get("since")))
    return doc


def tmux_sessions(command=("tmux", "list-sessions", "-F", "#{session_name}")):
    """v17.3 (K3): the names of the running tmux sessions, or None when tmux cannot be asked (not installed, no server,
    slow): Health then says nothing about who is running. Read-only; two seconds at most."""
    import subprocess
    try:
        r = subprocess.run(list(command), capture_output=True, text=True, timeout=2)
    except (OSError, subprocess.SubprocessError):
        return None
    return set(r.stdout.split()) if r.returncode == 0 else None


def agent_sessions():
    """v21.8 (K2): those sessions but the ones known to hold no Claude Code process (bin/agentup.py): an agent whose
    session holds only its shell is down."""
    sessions = tmux_sessions()
    if not sessions:
        return sessions
    binp = os.path.join(site.KIT, "bin")
    if binp not in sys.path:
        sys.path.insert(0, binp)
    import agentup
    return sessions - agentup.without(sessions)


class HealthSource:
    """root: the correspondence root; vault: the vault root (Moved Paths, Decision Log), or None; store: the history
    store (open items per day), or None. exclude: names whose letters (sent by or to them) are left out, for the
    with/without check (one sender's effect on the figures)."""

    def __init__(self, root, tz, vault=None, store=None, roster=None, clock=time.time, exclude=(), kit_status=None,
                 failing=None, citations=None, sessions=None, rules_edits=None):
        self.root, self.tz, self.vault, self.store, self.clock = root, tz, vault, store, clock
        self.rules_edits = rules_edits  # v17.4 (K4): -> the crews' rules edits [{repo, t, sha, subject}], or None
        self.sessions = sessions       # v17.3 (K3): -> the running tmux sessions, or None when it cannot tell
        self.kit_status = kit_status   # v14 (K6): -> how far the factory is behind the kit's tags (bin/fleetkit.behind)
        self.failing = failing         # v15.1: -> the collector's parts that keep failing, [{source, since, error}]
        self.citations = citations     # v16.2 (K4): -> the citation findings in the crews' repositories (bin/citations.py)
        self._roster = roster
        self.exclude = set(exclude)
        self.lock = threading.Lock()
        self._asks = {}          # (mailbox, handled, name) -> (size, mtime_ns, its Asking for line): letters already read
        self._opens = {}         # YYYY-MM-DD -> (open, oldest), this run's own readings
        self._board = None       # v17.1 (K4): the board, read again at most every minute (bin/mailclosed.Cached)
        self._about = {}         # (mailbox, name) -> (size, mtime_ns, what it names): letters at a top already read
        self.doc = None
        self.computed_on = None  # the local date of the last full compute
        self._status = {"ok": False, "error": "not computed yet"}


    @property
    def roster(self):
        """The roster given at construction, else the factory's (site.SITE.roster), read when used."""
        return site.SITE.roster if self._roster is None else self._roster
    def _now(self):
        return datetime.datetime.fromtimestamp(self.clock(), self.tz)

    # -------------------------------------------------------------- the open items (every pass)
    def poll_open(self):
        """List the top of <owner>/: (open, oldest days) for today, kept for the day and given to the history store.
        -> (open, oldest) or None when <owner>/ cannot be listed."""
        now = self._now()
        today = now.date()
        n, oldest = 0, None
        try:
            with os.scandir(os.path.join(self.root, site.SITE.owner)) as it:
                for e in it:
                    if e.name.startswith(".") or not e.name.endswith(".md") or not e.is_file(follow_symlinks=False):
                        continue
                    if e.name.lower().startswith("readme"):
                        continue
                    n += 1
                    m = LETTER_RE.match(e.name)
                    if m:
                        try:
                            age = (today - datetime.date.fromisoformat(m.group(1))).days
                        except ValueError:
                            continue
                        oldest = max(age, oldest or 0) if age >= 0 else oldest
        except OSError:
            return None
        val = (n, oldest if n else 0)
        key = today.isoformat()
        with self.lock:
            changed = self._opens.get(key) != val
            self._opens[key] = val
        if changed and self.store is not None:
            self.store.record_mail_open(key, val[0], val[1])
        return val

    ISSUES = "issues"                  # v16.8 (K4): the millwright's mailbox (mail/PROTOCOL.md)

    def mailboxes_now(self):
        """v17.1 (K4): each mailbox's outstanding letters (at its top; handled/ and a README left out) and how many are
        about a closed task (bin/mailclosed.py, the drain's and the sweep's test), read at each request: [{mailbox,
        count, finished}], largest first, those with none left out. The owner's mailbox, issues (its own line), the run
        queue and the folders no agent reads are not counted. Header blocks only, each kept while its file is unchanged."""
        mc = letters_source._mailclosed()
        if self._board is None and self.vault:
            self._board = mc.Cached(self.vault, clock=self.clock)
        brd = self._board.get() if self._board is not None else {"states": {}, "orders": {}}
        skip = set(site.SITE.excluded) | {site.SITE.owner, self.ISSUES, site.SITE.runs, HANDLED}
        out, seen = [], {}
        try:
            boxes = self._mailboxes()
        except OSError:
            return []
        for box in boxes:
            if box in skip:
                continue
            n = done = 0
            for name, path in mc.letters(os.path.join(self.root, box)):
                try:
                    st = os.lstat(path)
                except OSError:
                    continue
                key = (box, name)
                prev = self._about.get(key)
                about = prev[2] if prev and prev[:2] == (st.st_size, st.st_mtime_ns) else mc.named(name, mc.head(path))
                seen[key] = (st.st_size, st.st_mtime_ns, about)
                n += 1
                done += 1 if mc.closed_named(about[0], about[1], brd) else 0
            if n:
                out.append({"mailbox": box, "count": n, "finished": done})
        self._about = seen
        return sorted(out, key=lambda r: (-r["count"], r["mailbox"]))

    def issues_now(self):
        """v16.8 (K4): the `issues` mailbox, read at each request: {count, oldest_days} of the letters waiting at its top
        (handled/ and a README left out), each aged by its name's date in the factory's zone. Names only, never a
        letter."""
        today = self._now().date()

        def read(folder):
            n, oldest = 0, 0
            try:
                with os.scandir(folder) as it:
                    for e in it:
                        if e.name.startswith(".") or not e.name.endswith(".md") or not e.is_file(follow_symlinks=False):
                            continue
                        if e.name.lower().startswith("readme"):
                            continue
                        n += 1
                        m = LETTER_RE.match(e.name)
                        if m:
                            try:
                                oldest = max(oldest, (today - datetime.date.fromisoformat(m.group(1))).days)
                            except ValueError:
                                continue
            except OSError:
                pass
            return n, oldest if n else 0
        n, oldest = read(os.path.join(self.root, self.ISSUES))
        out = {"count": n, "oldest_days": oldest}
        # v17.4 (K3): issues/waiting/, the kit defects the millwright diagnosed and reported; only when something waits
        w, w_oldest = read(os.path.join(self.root, self.ISSUES, "waiting"))
        if w:
            out.update(waiting=w, waiting_oldest_days=w_oldest)
        state = self.millwright_state()
        if state:
            out["millwright"] = state
        return out

    RULES_EDITS_SHOWN = 10                 # v17.4 (K4): the last ten

    def rules_edits_now(self):
        """v17.4 (K4): the millwright's last rules edits in the crews' repositories, newest first: [{repo, sha, date,
        subject}]. Read from the repositories' logs (efficiency_records.rules_edits), never a diff."""
        try:
            edits = list(self.rules_edits() or []) if self.rules_edits else []
        except Exception:
            return []
        edits.sort(key=lambda e: e.get("t") or 0, reverse=True)
        return [{"repo": e["repo"], "sha": e["sha"], "subject": e["subject"],
                 "date": datetime.datetime.fromtimestamp(e["t"], self.tz).strftime("%Y-%m-%d")}
                for e in edits[:self.RULES_EDITS_SHOWN]]

    def millwright_state(self):
        """v17.3 (K3): "running" or "down", the millwright's tmux session by the `sessions` callable; None when it
        cannot tell (no millwright, no callable, tmux not answering)."""
        names = list((getattr(site.SITE, "outside_sessions", None) or {}).values())
        if not names or self.sessions is None:
            return None
        try:
            running = self.sessions()
        except Exception:
            return None
        if running is None:
            return None
        return "running" if any(n in running for n in names) else "down"

    def stuck_now(self):
        """v16.8 (K1): the letters `factory watch` marked stuck ({kind: stuck} in <tools_dir>/watch/pokes.jsonl) that still
        wait at the top of their agent's mailbox, oldest first: [{agent, letter, pokes, since}], read at each request.
        Names only, never a letter."""
        path = getattr(site.SITE, "pokes", None)
        if not path:
            return []
        box_of = {s: m for s, _, m in getattr(site.SITE, "outside", ())}
        found = {}
        try:
            with open(path, encoding="utf-8", errors="replace") as handle:
                for line in handle:
                    try:
                        e = json.loads(line)
                    except ValueError:
                        continue
                    if isinstance(e, dict) and e.get("kind") == "stuck" and isinstance(e.get("agent"), str) \
                            and isinstance(e.get("letter"), str) and LETTER_NAME_RE.fullmatch(e["letter"]):
                        found[(e["agent"], e["letter"])] = e
        except OSError:
            return []
        out, held = [], self.holder()
        for (agent, letter), e in found.items():
            box = box_of.get(agent, agent)
            if not LETTER_NAME_RE.fullmatch(box + ".md") or not os.path.isfile(os.path.join(self.root, box, letter)):
                continue
            since = e.get("since") if isinstance(e.get("since"), (int, float)) else None
            out.append(_mark({"agent": agent, "letter": letter, "pokes": e.get("pokes"),
                              "since": None if since is None else
                              datetime.datetime.fromtimestamp(since, self.tz).replace(microsecond=0).isoformat(),
                              "_t": since or 0}, held(since)))
        out.sort(key=lambda r: (r.pop("_t"), r["agent"]))
        return out

    def floor_now(self):
        """v18.2 (K4): the floor, read at each request from <tools_dir>/floor through the kit's own reader
        (bin/floor.health_at): the stuck orders, the pass's daily counts and its findings. Names and times only."""
        empty = {"stuck": [], "held": [], "idle_free": [], "trades_today": {}, "waiting": [], "days": [], "findings": [],
                 "board": None}
        where = getattr(site.SITE, "floor", None)
        if not where:
            return empty
        kit_bin = os.path.join(site.KIT, "bin")
        if kit_bin not in sys.path:
            sys.path.insert(0, kit_bin)
        try:
            import floor
            doc = floor.health_at(where, getattr(site.SITE, "stall_hours", 24), self.tz, self._now().timestamp(),
                                  vault=getattr(site.SITE, "vault_dir", None),
                                  held_limit=getattr(site.SITE, "held_limit_hours", 24))
        except Exception:
            return empty
        return hold_floor(doc, self.holder())

    def holder(self):
        """V20 (H5): holder_of the factory's halt record, now."""
        return holder_of(getattr(site.SITE, "halt", None), self.clock())

    def standing_now(self):
        """v18.4 (K1, A2): standing approvals through the kit's own reader (bin/standing.health_at): a suspended
        template, one past runs.standing_watch runs today. Names and counts only."""
        where = getattr(site.SITE, "standing", None)
        if not where:
            return []
        kit_bin = os.path.join(site.KIT, "bin")
        if kit_bin not in sys.path:
            sys.path.insert(0, kit_bin)
        try:
            import standing
            return standing.health_at(where["dir"], where["ran"], where["watch"], self._now().timestamp())
        except Exception:
            return []

    def provisional_now(self):
        """v18.5 (K1): the provisional decisions not yet confirmed, and the age of the oldest (bin/provisional.py)."""
        if not self.vault:
            return None
        kit_bin = os.path.join(site.KIT, "bin")
        if kit_bin not in sys.path:
            sys.path.insert(0, kit_bin)
        try:
            import provisional
            return provisional.health_at(self.vault, self._now().timestamp())
        except Exception:
            return None

    def permissions_now(self):
        """v18.5 (K4): a refused or waiting session, through the kit's own reader (bin/permstops.health_at): one line
        per agent, the refusals today and the last one's time, a session waiting at a permission prompt and since
        when. Names and times only."""
        where = getattr(site.SITE, "permissions", None)
        if not where:
            return []
        kit_bin = os.path.join(site.KIT, "bin")
        if kit_bin not in sys.path:
            sys.path.insert(0, kit_bin)
        try:
            import permstops
            return permstops.health_at(where["refusals"], where["prompts"], self._now().timestamp())
        except Exception:
            return []

    def owner_chores_now(self):
        """v19: the owner's chores not done, his on Health, through the kit's own reader (bin/floor.owner_chores_at)."""
        if not self.vault:
            return []
        kit_bin = os.path.join(site.KIT, "bin")
        if kit_bin not in sys.path:
            sys.path.insert(0, kit_bin)
        try:
            import floor
            return floor.owner_chores_at(self.vault)
        except Exception:
            return []

    def mcp_now(self):
        """v18.7 (K1.5): the factory's MCP server, from its record of calls through the kit's own reader
        (bin/mcpcalls.health_at): up or down and since when, the last call, calls today by tool. None where the factory
        runs none, or it has no record yet."""
        where = getattr(site.SITE, "mcp", None)
        if not where:
            return None
        kit_bin = os.path.join(site.KIT, "bin")
        if kit_bin not in sys.path:
            sys.path.insert(0, kit_bin)
        try:
            import mcpcalls
            import socket
            host, port = where["address"]
            try:                # the review of #40: up is whether it answers, as verify asks; the record says since
                with socket.create_connection(("127.0.0.1" if host in ("0.0.0.0", "::") else host, port), timeout=0.5):
                    up = True
            except OSError:
                up = False
            return mcpcalls.health_at(where["record"], self._now().timestamp(), self.tz, up=up)
        except Exception:
            return None

    def usage_check_now(self):
        """v21.6 (K2): a usage check that got no answer and no later one that did (bin/usagecheck.py's state): {since,
        text}, or None."""
        try:
            with open(getattr(site.SITE, "checks", None) or os.devnull, encoding="utf-8") as h:
                got = json.load(h).get("unanswered")
            since = datetime.datetime.fromtimestamp(float(got["since"]), self.tz)
        except (AttributeError, KeyError, OSError, OverflowError, TypeError, ValueError):
            return None
        return {"since": since.replace(microsecond=0).isoformat(), "text":
                "the usage check got no answer at %s (%s): holds lift on the stored reading until one does"
                % (since.strftime("%Y-%m-%d %H:%M"), got.get("why") or "no reason kept")}

    def tracker_now(self):
        """v2.0.0 (part 5, K1): the owner's tracker (bin/tracker.py's record): {tone, text, since}, or None."""
        try:
            path, is_set = site.SITE.tracker
        except (AttributeError, TypeError):
            return None
        kit_bin = os.path.join(site.KIT, "bin")
        if kit_bin not in sys.path:
            sys.path.insert(0, kit_bin)
        import tracker
        return tracker.health_at(path, is_set, self.tz)

    def halt_now(self):
        """V20 (H5): the owner's halt (halt_source.block), read from its record at each request."""
        import halt_source
        try:
            return halt_source.block(getattr(site.SITE, "halt", None), self.clock(), self.tz,
                                     pokes=getattr(site.SITE, "pokes", None))
        except Exception:
            return {"halted": True, "since": None, "why": None, "now": False, "unknown": True, "spans": [], "days": {},
                    "interrupted": None, "working": None}

    def watch_records(self):
        """The watcher's log, <tools_dir>/watch/pokes.jsonl, as dicts in order; [] when there is none."""
        path = getattr(site.SITE, "pokes", None)
        out = []
        if not path:
            return out
        try:
            with open(path, encoding="utf-8", errors="replace") as handle:
                for line in handle:
                    try:
                        e = json.loads(line)
                    except ValueError:
                        continue
                    if isinstance(e, dict) and isinstance(e.get("t"), (int, float)):
                        out.append(e)
        except OSError:
            pass
        return out

    def watch_now(self, records=None):
        """v17.3, the watch addendum: the watcher's own state, read at each request, names and times only. ceiling (A1):
        {limit, at} of today's last report held back by watch.reports_per_day, else None; nolane (A3): the agents whose
        last record is `nolane`; silent (A2): [{agent, since}] silent now; down: the agents whose session is down with
        mail waiting; alarm: the open alarm {line, since, cause}; cleared: the last alarm closed in the past day {since,
        lasted}; alarm_cmd: the latest alarm's failed command {error, at}; watcher: {last, every, late} from
        last-pass.json, late after three intervals with no pass."""
        records = self.watch_records() if records is None else records
        now, held = self._now(), self.holder()
        iso = lambda t: datetime.datetime.fromtimestamp(t, self.tz).replace(microsecond=0).isoformat()  # noqa: E731
        ceiling, lanes, silent, down, alarm, cleared, cmd = None, {}, {}, {}, None, None, None
        faults = {}                   # the first-day faults brief (K7): {agent: a silence's stamp later than now}
        for e in records:
            kind, agent = e.get("kind"), e.get("agent")
            named = isinstance(agent, str) and STEM_RE.fullmatch(agent)
            if kind == "ceiling":
                if datetime.datetime.fromtimestamp(e["t"], self.tz).date() == now.date():
                    ceiling = {"limit": e.get("limit"), "at": iso(e["t"])}
            elif kind in ("nolane", "lane") and named:
                lanes[agent] = kind
            elif kind == "silent" and named and isinstance(e.get("since"), (int, float)):
                silent[agent] = e["since"]
                if e["since"] <= e["t"]:      # K7: a true silence after a faulty stamp: the fault is over
                    faults.pop(agent, None)
            elif kind == "answered" and named:
                silent.pop(agent, None)
                faults.pop(agent, None)       # K7: the silence the fault was stamped on is over
            elif kind == "clock_fault" and named and isinstance(e.get("since"), (int, float)):
                faults[agent] = e["since"]
            elif kind in ("down", "up") and named:
                down[agent] = kind
            elif kind == "alarm":
                since = e.get("since") if isinstance(e.get("since"), (int, float)) else e["t"]
                alarm, cmd = _mark({"line": str(e.get("line") or ""), "since": iso(since), "cause": e.get("cause")},
                                   held(since)), None
            elif kind == "alarm_clear":
                alarm = None
                lasted = e.get("lasted") if isinstance(e.get("lasted"), (int, float)) else None
                since = e.get("since") if isinstance(e.get("since"), (int, float)) else e["t"]
                cleared = ({"since": iso(since), "lasted": lasted, "_t": e["t"]}
                           if now.timestamp() - e["t"] < 86400 else None)
            elif kind == "alarm_cmd":
                cmd = None if e.get("ok") else {"error": str(e.get("error") or "failed"), "at": iso(e["t"])}
        if cleared:
            cleared.pop("_t")
        for a, t in list(silent.items()):   # K7: a "since" later than now is never shown as one: Health names the fault
            if t > now.timestamp():
                faults[a] = silent.pop(a)
        return {"clock_faults": [{"agent": a, "stamp": iso(t)} for a, t in sorted(faults.items(), key=lambda x: (x[1], x[0]))],
                "ceiling": ceiling, "nolane": sorted(a for a, k in lanes.items() if k == "nolane"),
                "silent": [_mark({"agent": a, "since": iso(t)}, held(t))
                           for a, t in sorted(silent.items(), key=lambda x: (x[1], x[0]))],
                "down": sorted(a for a, k in down.items() if k == "down"), "alarm": alarm,
                "cleared": None if alarm else cleared, "alarm_cmd": cmd, "watcher": self.watcher_now(),
                "fresh_cancelled": self.fresh_cancelled(now)}

    def fresh_cancelled(self, now):
        """v17.8 (K2, item 7): the agents whose fresh restart was cancelled (no handoff note in time, or mail arrived)
        three times or more today, from <tools_dir>/watch/fresh.jsonl beside pokes.jsonl: [{agent, count}]."""
        path = getattr(site.SITE, "pokes", None)
        counts = {}
        if not path:
            return []
        try:
            with open(os.path.join(os.path.dirname(path), "fresh.jsonl"), encoding="utf-8", errors="replace") as handle:
                for line in handle:
                    try:
                        e = json.loads(line)
                    except ValueError:
                        continue
                    if not isinstance(e, dict) or not isinstance(e.get("t"), (int, float)):
                        continue
                    agent, outcome = e.get("agent"), str(e.get("outcome") or "")
                    if (isinstance(agent, str) and STEM_RE.fullmatch(agent) and outcome != "restarted"
                            and datetime.datetime.fromtimestamp(e["t"], self.tz).date() == now.date()):
                        counts[agent] = counts.get(agent, 0) + 1
        except OSError:
            return []
        return [{"agent": a, "count": n} for a, n in sorted(counts.items()) if n >= 3]

    def watcher_now(self):
        """A2 (7): the watcher's last turn, <tools_dir>/watch/last-pass.json {t, every}; late with no turn for three times
        its interval. None when the watcher has never written one."""
        path = getattr(site.SITE, "pokes", None)
        if not path:
            return None
        try:
            with open(os.path.join(os.path.dirname(path), "last-pass.json"), encoding="utf-8") as handle:
                beat = json.load(handle)
            t, every = float(beat["t"]), float(beat.get("every") or 60)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return None
        return {"last": datetime.datetime.fromtimestamp(t, self.tz).replace(microsecond=0).isoformat(),
                "every": int(every), "late": self._now().timestamp() - t > 3 * every}

    def alarm_now(self):
        """A2 (5): the open fleet alarm {line, since, cause}, for the banner on every screen; None when there is none."""
        try:
            return self.watch_now()["alarm"]
        except Exception:
            return None

    def opens(self):
        out = dict(self.store.mail_opens()) if self.store is not None else {}
        with self.lock:
            out.update(self._opens)
        return out

    # -------------------------------------------------------------- the mail figures (nightly)
    def due(self):
        """True when no compute has run yet, or the nightly time has passed on a day not yet computed."""
        now = self._now()
        if self.computed_on is None:
            return True
        return now.date() > self.computed_on and (now.hour, now.minute) >= RECOMPUTE_AT

    def _mailboxes(self):
        out = []
        with os.scandir(self.root) as it:
            for e in it:
                if e.name.startswith(".") or not letters_source.MAILBOX_RE.fullmatch(e.name):
                    continue
                if e.is_dir(follow_symlinks=False):
                    out.append(e.name)
        return sorted(out)

    def _files(self, path):
        """[(name, size, mtime_ns, path)] of the regular .md files directly in one folder; [] when it cannot be listed."""
        out = []
        try:
            with os.scandir(path) as it:
                for e in it:
                    if e.name.startswith(".") or not e.name.endswith(".md"):
                        continue
                    try:
                        st = e.stat(follow_symlinks=False)
                    except OSError:
                        continue
                    if stat.S_ISREG(st.st_mode):
                        out.append((e.name, st.st_size, st.st_mtime_ns, e.path))
        except OSError:
            return []
        return out

    def compute(self):
        """The full recompute: read the vault files, list every mailbox, classify <owner>/'s new letters. -> the doc."""
        now = self._now()
        today = now.date()
        src = {"ok": True, "letters": 0, "mailboxes": 0, "skipped": 0, "aliases": 0, "moved_paths": "off",
               "decision_log": "off", "decisions": "missing", "upgrades": 0, "unknown_moves": 0, "skipped_entries": 0}
        aliases, ups, by = {}, [], None
        if self.vault:
            if site.SITE.moved_paths:
                text = _read_small(os.path.join(self.vault, site.SITE.moved_paths))
                src["moved_paths"] = "missing" if text is None else "ok"
                if text is not None:
                    aliases = parse_moved_paths(text, self.roster)
                    src["aliases"] = len(aliases)
            ups, found = read_upgrades(self.vault)
            by = found.pop("by", None)
            src.update(found)
        known_names = names_now(self.vault)
        chores = vault_chores(self.vault)          # the vault's own tasks: it may send `an inspection` for them (v12)
        try:
            boxes = self._mailboxes()
        except OSError:
            with self.lock:
                self._status = {"ok": False, "error": "no correspondence directory"}
                self.computed_on = today
            return self.doc
        names = set(self.roster) | {site.SITE.owner} | set(aliases) | {b.lower() for b in boxes if b not in not_a_group()}
        known = sorted(names, key=len, reverse=True)
        letters, asks_seen, offending, misformed, bad_verdict = [], {}, [], [], []
        skip, frozen_days = not_letters(), set()
        for box in boxes:
            if box == frozen():           # its names mark freeze days; nothing in it is read or counted
                for handled in (False, True):
                    for name, _, _, _ in self._files(os.path.join(self.root, box, *([HANDLED] if handled else []))):
                        p = parse_name(name, known, aliases)
                        if p is not None:
                            frozen_days.add(p[0])
                continue
            if box in skip:
                continue
            mailbox = _alias(box.lower(), aliases) if box not in not_a_group() else box
            for handled in (False, True):
                path = os.path.join(self.root, box, *([HANDLED] if handled else []))
                if handled:
                    try:
                        if not stat.S_ISDIR(os.lstat(path).st_mode):
                            continue
                    except OSError:
                        continue
                for name, size, mtime_ns, fpath in self._files(path):
                    p = parse_name(name, known, aliases)
                    if p is None or len(letters) >= MAX_FILES:
                        src["skipped"] += 1
                        continue
                    date, sender, slug = p
                    if sender in self.exclude or mailbox in self.exclude or sender == site.KIT_SENDER:
                        continue              # v17.3 (K1): the kit's own letters count for no group
                    key = (box, handled, name)
                    prev = self._asks.get(key)
                    if prev is not None and prev[0] == size and prev[1] == mtime_ns and len(prev) > 4:
                        line, form, verdict = prev[2], prev[3], prev[4]
                    else:
                        line, form, verdict = _head_of(fpath)
                    kind = ask_kind(line) if mailbox == site.SITE.owner else None
                    named = _named(name)
                    about = mailnames.about(name, known_names) or {}
                    stem = stem_rule(line, sender, mailbox, about.get("task"), chores)
                    asks_seen[key] = (size, mtime_ns, line, form, verdict)
                    if verdict == "bad":           # v17.3 (K5): none of the four: a finding, never a guess
                        bad_verdict.append({"d": date, "sender": sender if sender in names else UNKNOWN_SENDER,
                                            "to": mailbox, "mail_id": name[:-3] if mailbox == site.SITE.owner else None})
                    bad_form = form is not None and form != "block"
                    letters.append(Letter(date, sender, slug, mailbox, size, kind, task=_carries_task(name),
                                          stem=None if stem is None else stem[1], bad_form=bad_form))
                    if bad_form:
                        misformed.append({"d": date, "sender": sender if sender in names else UNKNOWN_SENDER, "to": mailbox,
                                          "mail_id": name[:-3] if mailbox == site.SITE.owner else None,
                                          "found": FOUND.get(form, "another block")})
                    if stem is not None and not stem[1]:
                        offending.append({"d": date, "sender": sender, "to": mailbox, "task": about.get("task"),
                                          "order": about.get("order"), "stem": stem[0],
                                          "mail_id": name[:-3] if mailbox == site.SITE.owner else None})
            src["mailboxes"] += 1
        src["letters"] = len(letters)
        days, wos = build_days(letters, today, self.roster,
                               mailboxes={_alias(b.lower(), aliases) for b in boxes if b not in not_a_group()},
                               frozen_days=frozen_days)
        offending.sort(key=lambda o: (o["to"], o["sender"]))
        offending.sort(key=lambda o: o["d"], reverse=True)
        misformed.sort(key=lambda o: (o["sender"], o["to"]))
        misformed.sort(key=lambda o: o["d"], reverse=True)
        kit = None
        if self.kit_status is not None:
            try:
                kit = self.kit_status()
            except Exception:          # git missing, no checkout: Health goes on without the line
                kit = None
        cited = None
        if self.citations is not None:
            try:
                cited = int(self.citations())
            except Exception:          # git missing, a repository unreadable: Health goes on without the line
                cited = None
        doc = {"groups": list(groups()), "days": days, "wos": wos, "upgrades": ups,
               "decisions": by, "citations": cited,
               "notInstalled": list(src.get("not_installed") or []), "stemLetters": offending[:MAX_STEM_LETTERS],
               "formatLetters": misformed[:MAX_STEM_LETTERS],
               "verdictLetters": sorted(bad_verdict, key=lambda o: (o["d"], o["sender"], o["to"]))[:MAX_STEM_LETTERS],
               "kit": kit, "store": self._store_size(today),
               "recomputed_at": now.replace(microsecond=0).isoformat(), "sources": {"mail": src}}
        with self.lock:
            self._asks = asks_seen
            self.doc = doc
            self.computed_on = today
            self._status = {"ok": True}
        return doc

    def _store_size(self, today):
        """v15 (K8): what keeping everything costs: the history's bytes, their growth since a week ago (base_days'
        store.bytes), the ledger's rows. None without a store that can say."""
        if self.store is None or not hasattr(self.store, "size"):
            return None
        try:
            size = self.store.size()
            ago = (datetime.date.fromisoformat(str(today)) - datetime.timedelta(days=7)).isoformat()
            then = [n for d, m, n, _ in self.store.base_rows(ago, ago) if m == "store.bytes"]
        except Exception:
            return None
        week = int(size["bytes"] - then[0]) if then and size.get("bytes") is not None else None
        return {"bytes": size.get("bytes"), "ledger_rows": size.get("ledger_rows"), "week": week}

    def poll(self):
        """One collector pass: the open items, and the full recompute when it is due."""
        self.poll_open()
        if self.due():
            self.compute()

    def document(self, query=""):
        """GET /api/health. -> (status, body)."""
        with self.lock:
            doc, status = self.doc, dict(self._status)
        if doc is None:
            return 503, {"error": status.get("error") or "mail health not computed yet"}
        opens = self.opens()
        out = dict(doc)
        out["days"] = [dict(r, open=opens[r["d"]][0], oldest=opens[r["d"]][1]) if r["d"] in opens else r for r in doc["days"]]
        out["now"] = self._now().replace(microsecond=0).isoformat()
        out["issues"] = self.issues_now()
        out["rules_edits"] = self.rules_edits_now()
        out["mailboxes"] = self.mailboxes_now()
        out["stuck"] = self.stuck_now()
        out["watch"] = self.watch_now()
        out["floor"] = self.floor_now()
        out["standing"] = self.standing_now()      # v18.4 (K1, A2)
        out["permissions"] = self.permissions_now()   # v18.5 (K4)
        out["owner_chores"] = self.owner_chores_now()  # v19
        out["mcp"] = self.mcp_now()                   # v18.7 (K1.5)
        out["usage_check"] = self.usage_check_now()   # v21.6 (K2)
        out["tracker"] = self.tracker_now()           # v2.0.0 (part 5, K1)
        out["provisional"] = self.provisional_now()   # v18.5 (K1)
        out["halt"] = self.halt_now()                 # V20 (H5)
        try:                           # v15.1: the collector's parts that keep failing, read now, not at the nightly compute
            out["failing"] = list(self.failing()) if self.failing else []
        except Exception:
            out["failing"] = []
        try:
            return 200, select(out, query)
        except ValueError as e:
            return 400, {"error": str(e)}

    def status(self):
        with self.lock:
            return dict(self._status)


def main(argv=None):
    """Print the /api/health document for a correspondence tree (counts only), e.g. for the with/without graph check:

        python3 collector/health_source.py [--config FACTORY_TOML] [CORRESPONDENCE] [--vault VAULT] [--without NAME]

    The roster, owner and time zone come from the factory's settings, as the collector reads them; CORRESPONDENCE and
    --vault default to its correspondence folder and vault.
    """
    import argparse
    import json
    import sys
    import usage_source
    ap = argparse.ArgumentParser(description="print the mail health document (counts only)")
    ap.add_argument("correspondence", nargs="?", default=None)
    ap.add_argument("--config", default=None, help="factory.toml (default: $FACTORY_TOML, else the one beside the kit)")
    ap.add_argument("--vault", default=None)
    ap.add_argument("--without", action="append", default=[], metavar="NAME",
                    help="leave out the letters sent by or to NAME (repeatable)")
    args = ap.parse_args(argv)
    try:
        config = site.load_config(args.config)
    except Exception as e:     # the settings are required, as for the collector
        sys.exit("cannot read the factory's settings: %s" % e)
    site.use(site.from_config(config))
    hs = HealthSource(args.correspondence or config.correspondence, usage_source.display_tz()[0],
                      vault=args.vault or config.vault_dir, exclude=args.without)
    hs.compute()
    hs.poll_open()
    st, doc = hs.document()
    json.dump(doc, sys.stdout, ensure_ascii=False)
    sys.stdout.write("\n")
    return 0 if st == 200 else 1


if __name__ == "__main__":
    raise SystemExit(main())
