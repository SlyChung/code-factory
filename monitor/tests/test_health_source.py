"""Mail health: collector/health_source.py and GET /api/health.

  RoundTrip  a correspondence tree built from sample-mail-health.json gives back, through the real
             scanner, every per-day field a letter tree determines (the sample is synthetic: see its docstring)
  Rules      sender parsing, groups, words from size, median, the cap, copies, _frozen / everybody, work orders,
             ask kinds, working days
  Vault      Moved Paths and the Decision Log's factory: lines
  Schedule   the nightly recompute, open items every pass and per day in the history store
  Served     GET /api/health through the collector (login, range, 503 when off)
  Privacy    what is read (names and sizes; only amelia/'s header block) and that no slug, ask line, body, Decision
             Log text or path reaches /api/health, the history file or stderr

Temp dirs only; the real correspondence tree and vault are never touched."""
import contextlib
import datetime
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

from _collector_support import REPO, Clock, Http, Tree, factory_site, usage_source

import _samples
import health_source as hs  # noqa: E402  (collector/ is on sys.path via _collector_support)
import history_store as history_store_mod  # noqa: E402
import letters_source  # noqa: E402

TZ = datetime.timezone(datetime.timedelta(hours=-4))
NOON = datetime.datetime(2026, 10, 12, 12, 0, tzinfo=TZ).timestamp()        # the sample's "today at noon"
SAMPLE = os.path.join(REPO, "samples", "fleet-monitor-mail-health", "sample-mail-health.json")
# The vault pages a factory may still name in its settings (vault.decision_log, vault.moved_paths): v11 reads them only
# when named, never at a default path that assumes a layout; the decisions are Decisions/ notes (vault.decisions).
LOG, MOVED = os.path.join("Old Pages", "Decision Log.md"), os.path.join("Old Pages", "Moved Paths.md")
TRADES, DAEMONS = ("pipeworks", "parcels"), ("trove", "dragline", "sandpit", "graph")
ASK_LINE = {"hands": "please run the install script", "decision": "which option do you approve",
            "awareness": "for your information"}


def load_sample():
    """The design sample, in the toy factory's names (tests/_samples.py)."""
    return _samples.load("fleet-monitor-mail-health", "sample-mail-health.json")


def write(path, text="x", size=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    data = text.encode("utf-8")
    if size is not None:
        data = (data + b"\n" + b"y" * size)[:size] if len(data) < size else data[:size]
    with open(path, "wb") as f:
        f.write(data)
    return path


def amelia_letter(sender, kind, body="Body."):
    lines = ["**From:** %s" % sender, "**Subject:** S"]
    if kind != "none":
        lines.append("**Asking for:** %s" % ASK_LINE[kind])
    return "\n".join(lines) + "\n\n" + body + "\n"


def sample_tree(root):
    """Build a correspondence tree from the sample. Per day: the routing matrix gives (sender group, mailbox group)
    files, the rest of each group's sent files go to everybody/, design sessions split by `ds`; work-order, ack and
    copy slugs give wo / woTD / woOrch, ack and dist; amelia/'s letters carry an Asking for line of their kind; the
    9 newest-first amelia/ letters from 10-05 on stay at the top (open 9, oldest 7 d at 10-12), the rest go to handled/.
    -> {day: {"woOrch": what the tree can give}}."""
    d = load_sample()
    notes, amelia = {}, []
    for r in d["days"]:
        day = "2026-" + r["d"]
        from_q = {k: v[0] for k, v in r["ds"].items()}
        to_q = {k: v[1] for k, v in r["ds"].items()}

        def take(q):
            for k in sorted(q):
                if q[k] > 0:
                    q[k] -= 1
                    return k
            raise AssertionError("ds quota exhausted on " + day)

        rr = [0, 0, 0]

        def agent(g, i):
            name = hs.groups()[g]
            if name == "trades":
                return TRADES[i % 2]
            if name == "daemons":
                return DAEMONS[i % 4]
            if name == "planner":                            # v19.3: the toy's column 1 is its retired orchestrator
                return "orchestrator"
            return name

        files = []                                           # [sender, box]
        for s in range(7):
            for c in range(7):
                for i in range(r["mx"][s * 7 + c]):
                    snd = take(from_q) if s == 5 else agent(s, i)
                    box = take(to_q) if c == 5 else agent(c, i + 1)
                    files.append([snd, box])
            row = sum(r["mx"][s * 7:(s + 1) * 7])
            for i in range(r["snd"][s] - row):
                files.append([take(from_q) if s == 5 else agent(s, i), "everybody"])
        assert len(files) == r["files"], day
        flags = [None] * len(files)                          # "wo" | "ack" | "copy-of-<j>"
        td = [i for i, f in enumerate(files) if f[1] in TRADES + DAEMONS]
        orch_td = [i for i in td if files[i][0] == "orchestrator"]
        n_orch = min(r["woOrch"], len(orch_td))
        pick = orch_td[:n_orch] + [i for i in td if files[i][0] != "orchestrator"][:r["woTD"] - n_orch]
        assert len(pick) == r["woTD"], day
        rest = [i for i, f in enumerate(files) if f[1] not in TRADES + DAEMONS]
        pick += rest[:r["wo"] - r["woTD"]]
        assert len(pick) == r["wo"], day
        for i in pick:
            flags[i] = "wo"
        free = [i for i in range(len(files)) if flags[i] is None and files[i][1] != "amelia"]
        for i in free[:r["ack"]]:
            flags[i] = "ack"
        # copies: same sender, same kind of slug (plain, wo, ack), a different (mailbox, handled) slot
        need = r["files"] - r["dist"]
        pools = {}
        for i in range(len(files)):
            if files[i][1] != "amelia":
                pools.setdefault((files[i][0], flags[i] or ""), []).append(i)
        head = list(range(len(files)))
        handled = [False] * len(files)
        for _, idx in sorted(pools.items(), key=lambda kv: (-len(kv[1]), kv[0])):
            groups = []                                      # [(head, {(box, handled)})]
            for i in idx:
                placed = False
                for g, slots in groups if need else ():
                    for h in (False, True):
                        if (files[i][1], h) not in slots:
                            slots.add((files[i][1], h))
                            head[i], handled[i], placed = g, h, True
                            need -= 1
                            break
                    if placed:
                        break
                if not placed:
                    groups.append((i, {(files[i][1], False)}))
        kinds = []
        for k, n in zip(hs.ASK_KINDS, r["ask"]):
            kinds += [k] * n
        ai = 0
        for i, (snd, box) in enumerate(files):
            f, h = flags[i], head[i]
            slug = "job-%d-task-%d" % (100 + h, h) if f == "wo" else "received-%d" % h if f == "ack" else "note-%d" % h
            name = "%s-%s-%s.md" % (day, snd, slug)
            if box == "amelia":
                amelia.append((day, name, amelia_letter(snd, kinds[ai])))
                ai += 1
                continue
            write(os.path.join(root, box, *(["handled"] if handled[i] else []), name), "Body.\n")
        assert ai == len(kinds), day
        notes[day] = {"woOrch": n_orch, "dist": r["dist"] + need, "wd": r["wd"]}
    amelia.sort(key=lambda a: a[0], reverse=True)
    top = [a for a in amelia if a[0] >= "2026-10-05"][:8] + [a for a in amelia if a[0] == "2026-10-05"][-1:]
    for day, name, text in amelia:
        write(os.path.join(root, "amelia", *([] if (day, name, text) in top else ["handled"]), name), text)
    return notes


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="health-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.root = os.path.join(self.tmp, "correspondence")
        self.vault = os.path.join(self.tmp, "vault")
        os.makedirs(self.root)
        self.clock = Clock(NOON)

    def put(self, rel, text="Body.\n", size=None):
        return write(os.path.join(self.root, *rel.split("/")), text, size)

    def source(self, **kw):
        return hs.HealthSource(self.root, TZ, clock=self.clock, **kw)

    def settings(self, **kw):
        """The factory's vault settings for this test (decision_log, moved_paths, decisions), restored after."""
        import copy
        before = factory_site.SITE
        site = copy.copy(before)
        for k, v in kw.items():
            setattr(site, k, v)
        factory_site.use(site)
        self.addCleanup(factory_site.use, before)

    def days(self, **kw):
        src = self.source(**kw)
        src.compute()
        return {r["d"]: r for r in src.doc["days"]}


class CommandLine(Base):
    def test_the_document_is_built_for_the_factory_in_the_settings(self):
        self.put("vault/2026-10-09-orchestrator-a.md")
        toml = os.path.join(self.tmp, "factory.toml")
        with open(toml, "w") as h:
            h.write(_samples.toy_factory_toml(self.tmp))
        out = io.StringIO()
        before = factory_site.SITE
        self.addCleanup(factory_site.use, before)
        factory_site.use(factory_site.Site())     # nothing known until the settings are read
        with contextlib.redirect_stdout(out):
            self.assertEqual(hs.main(["--config", toml]), 0)
        doc = json.loads(out.getvalue())
        self.assertEqual(doc["groups"][-1], _samples.TOY_OWNER)
        # v19.3 (K10): the toy's `[agents.orchestrator]` table is read as retired, and the planner, a core agent the file
        # leaves out, comes first
        self.assertEqual(list(factory_site.SITE.roster),
                         ["planner"] + [r[0] for r in _samples.TOY_ROSTER if r[0] != "orchestrator"])

    def test_unreadable_settings_exit_with_the_reason(self):
        with self.assertRaises(SystemExit) as e:
            hs.main(["--config", os.path.join(self.tmp, "missing.toml"), self.root])
        self.assertIn("cannot read the factory's settings", str(e.exception.code))


class RoundTrip(Base):
    def test_the_sample_comes_back_from_a_letter_tree(self):
        """Every field a letter tree determines, for all 36 days. The sample is synthetic, and three of its fields are
        not always derivable from letters: woOrch where it exceeds the orchestrator's letters to trades and daemons that
        day (7 days), frz on the freeze days, which carry no _frozen/ letter (frz is checked in Rules), and dist on 7
        quiet days (below). Words, median and the cap come from sizes and are checked in Rules."""
        notes = sample_tree(self.root)
        store = history_store_mod.HistoryStore(":memory:", lambda ts: str(ts), clock=self.clock)
        self.addCleanup(store.close)
        raw = load_sample()
        for r in raw["days"]:                                 # earlier passes' end-of-day readings
            if not r["today"] and not (r["open"] == 0 and r["oldest"] == 0):
                store.record_mail_open("2026-" + r["d"], r["open"], r["oldest"])
        src = self.source(store=store)
        src.compute()
        src.poll_open()
        st, doc = src.document()
        self.assertEqual(st, 200)
        got = {r["d"]: r for r in doc["days"]}
        self.assertEqual(sorted(got), ["2026-" + r["d"] for r in raw["days"]])
        same = ("dow", "wd", "today", "files", "toA", "ask", "snd", "mx", "ds", "ack", "wo", "woTD")
        for r in raw["days"]:
            g = got["2026-" + r["d"]]
            for k in same:
                want = {n: v for n, v in r[k].items() if v != [0, 0]} if k == "ds" else r[k]   # no [0, 0] entries
                self.assertEqual(g[k], want, "%s %s" % (r["d"], k))
            self.assertEqual(g["woOrch"], notes[g["d"]]["woOrch"], r["d"])
            self.assertEqual(g["dist"], notes[g["d"]]["dist"], r["d"])
            none = r["open"] == 0 and r["oldest"] == 0
            self.assertEqual((g["open"], g["oldest"]), (None, None) if none else (r["open"], r["oldest"]), r["d"])
        self.assertEqual(sum(1 for r in raw["days"] if notes["2026-" + r["d"]]["woOrch"] != r["woOrch"]), 7)
        # distinct letters: exact on every working day; 7 quiet days have more distinct letters than a tree allows
        # (a copy needs two letters from one sender, and those days have at most one per sender and kind)
        off = [r["d"] for r in raw["days"] if got["2026-" + r["d"]]["dist"] != r["dist"]]
        self.assertEqual(off, ["09-11", "09-26", "10-03", "10-04", "10-07", "10-08", "10-09"])
        self.assertFalse(any(r["wd"] for r in raw["days"] if r["d"] in off))
        self.assertEqual((got["2026-10-12"]["open"], got["2026-10-12"]["oldest"]), (9, 7))   # 9, from 10-05
        src_mail = doc["sources"]["mail"]
        self.assertEqual((src_mail["ok"], src_mail["letters"], src_mail["skipped"]), (True, sum(r["files"] for r in raw["days"]), 0))


class Rules(Base):
    def test_sender_is_the_longest_known_name_else_up_to_the_next_dash(self):
        known = sorted(["vault", "vault_prior", "claude_alpha", "amelia", "orchestrator"], key=len, reverse=True)
        al = {"vault_prior": "vault"}
        self.assertEqual(hs.parse_name("2026-10-09-vault_prior-plan-x.md", known, al), ("2026-10-09", "vault", "plan-x"))
        self.assertEqual(hs.parse_name("2026-10-09-claude_alpha-a-b.md", known, al), ("2026-10-09", "claude_alpha", "a-b"))
        self.assertEqual(hs.parse_name("2026-10-09-claude_new-a.md", known, al), ("2026-10-09", "claude_new", "a"))
        self.assertEqual(hs.parse_name("2026-10-09-vaultish-a.md", known, al), ("2026-10-09", "vaultish", "a"))
        self.assertEqual(hs.parse_name("2026-10-09-amelia.md", known, al), ("2026-10-09", "amelia", ""))
        for bad in ("README.md", "notes.md", "2026-13-01-vault-x.md", "2026-10-09-vault-x.txt", "2026-10-09.md"):
            self.assertIsNone(hs.parse_name(bad, known, al), bad)

    def test_groups(self):
        self.assertEqual([hs.group_of(n, factory_site.SITE.roster) for n in
                          ("vault", "orchestrator", "inspector", "pipeworks", "parcels", "dragline", "sandpit", "trove",
                           "graph", "amelia", "claude_alpha")],
                         ["vault", "planner", "inspector", "trades", "trades", "daemons", "daemons", "daemons",
                          "daemons", "amelia", "design"])

    def test_ask_kinds(self):
        self.assertEqual([hs.ask_kind(x) for x in (None, "", "  ", "please run the backup", "add a cron line",
                                                   "edit the config", "which do you prefer", "approve or not",
                                                   "a yes or no", "yesterday's report", "for your information")],
                         ["none", "none", "none", "hands", "hands", "hands", "decision", "decision", "decision",
                          "awareness", "awareness"])

    def test_words_from_size_median_cap_and_copies(self):
        # three distinct letters; one copied into two more mailbox slots (top of trove, vault/handled)
        self.put("vault/2026-10-09-orchestrator-a.md", size=630)          # 100 words
        self.put("trove/2026-10-09-orchestrator-a.md", size=630)
        self.put("vault/handled/2026-10-09-orchestrator-a.md", size=630)
        self.put("vault/2026-10-09-inspector-b.md", size=2527)            # 401.1 words: over the cap
        self.put("inspector/2026-10-09-vault-c.md", size=2520)            # 400 words: not over
        d = self.days()["2026-10-09"]
        self.assertEqual((d["files"], d["dist"], d["words"], d["over"], d["wl"], d["med"]),
                         (5, 3, 100 + 401 + 400, 1, [100, 100, 100, 400, 401], 100))
        self.put("pipeworks/2026-10-09-orchestrator-d.md", size=63 * 50)  # 500 words: an even count of files
        self.assertEqual(self.days()["2026-10-09"]["med"], 250)

    def test_everybody_counts_everywhere_but_the_matrix_and_frozen_marks_the_day_only(self):
        # v17.11 (K4, OPEN.md Q26, the owner 11-21): the frozen folder, which no agent reads, is counted in no total; a
        # letter there still marks its day a freeze (the chart's freeze bands)
        self.put("_frozen/2026-10-09-vault-a.md")
        self.put("everybody/2026-10-09-orchestrator-b.md")
        self.put("vault/2026-10-09-orchestrator-c.md")
        d = self.days()["2026-10-09"]
        self.assertEqual((d["files"], d["dist"], d["frz"], sum(d["mx"]), d["snd"][:2]), (2, 2, True, 1, [0, 2]))
        self.assertFalse(self.days()["2026-10-10"]["frz"])

    def test_folders_symlinks_and_other_files_are_left_out(self):
        self.put("vault/2026-10-09-orchestrator-a.md")
        self.put("vault/2026-10-09-orchestrator-bundle/README.md")       # a report bundle (a folder): out
        self.put("vault/notes.txt")
        self.put("vault/README.md")
        self.put("vault/handled/deeper/2026-10-09-orchestrator-x.md")
        os.symlink(os.path.join(self.root, "vault", "2026-10-09-orchestrator-a.md"),
                   os.path.join(self.root, "vault", "2026-10-09-orchestrator-link.md"))
        src = self.source()
        src.compute()
        self.assertEqual({r["d"]: r["files"] for r in src.doc["days"]}["2026-10-09"], 1)
        self.assertEqual(src.doc["sources"]["mail"]["skipped"], 1)    # README.md: a .md that is not a letter

    def test_work_orders_released_and_same_day(self):
        self.put("pipeworks/2026-10-09-orchestrator-job-12-build.md")
        self.put("trove/2026-10-09-vault-job-12-note.md")
        self.put("vault/2026-10-10-pipeworks-job-12-done.md")
        self.put("vault/handled/2026-10-10-pipeworks-job-12-done.md")      # a copy: one distinct letter
        self.put("pipeworks/2026-10-10-orchestrator-job-7-x.md")
        self.put("pipeworks/2026-10-10-orchestrator-two-job-3-and-job-4.md")
        self.put("pipeworks/2026-10-10-orchestrator-swo-9.md")             # not wo-NN
        src = self.source()
        src.compute()
        days = {r["d"]: r for r in src.doc["days"]}
        self.assertEqual([(days[k]["wo"], days[k]["woTD"], days[k]["woOrch"]) for k in ("2026-10-09", "2026-10-10")],
                         [(2, 2, 1), (4, 2, 2)])
        self.assertEqual(src.doc["wos"], [{"n": 3, "a": "2026-10-10", "b": "2026-10-10", "l": 1},
                                          {"n": 4, "a": "2026-10-10", "b": "2026-10-10", "l": 1},
                                          {"n": 7, "a": "2026-10-10", "b": "2026-10-10", "l": 1},
                                          {"n": 12, "a": "2026-10-09", "b": "2026-10-10", "l": 3}])

    def test_acknowledgements_design_sessions_and_old_names(self):
        os.makedirs(os.path.join(self.vault, "03 Registers", "shared"))
        self.settings(moved_paths=MOVED)
        write(os.path.join(self.vault, MOVED), "| Old | New |\n|---|---|\n| `vault_prior/` | `vault/` |\n")
        self.put("vault/2026-10-09-orchestrator-thanks-for-it.md")
        self.put("vault/2026-10-09-orchestrator-plan.md")
        self.put("claude_alpha/2026-10-09-vault_prior-brief.md")
        self.put("vault/2026-10-09-claude_alpha-reply.md")
        self.put("orchestrator/2026-10-09-claude_new-hello.md")
        d = self.days(vault=self.vault)["2026-10-09"]
        self.assertEqual(d["ack"], 1)
        self.assertEqual(d["ds"], {"claude_alpha": [1, 1], hs.UNKNOWN_SENDER: [1, 0]})   # claude_new has no mailbox
        self.assertEqual(d["snd"], [1, 2, 0, 0, 0, 2, 0])                 # vault_prior is vault
        self.assertEqual(d["mx"][0 * 7 + 5], 1)                            # vault -> design

    def test_ds_serves_only_mailbox_names_and_counts_an_unknown_sender_under_one_fixed_key(self):
        self.put("vault/2026-10-09-orchestrator-a.md")
        self.put("claude_alpha/2026-10-09-vault-b.md")
        self.put("vault/2026-10-09-claude_alpha-c.md")                      # a known mailbox as sender: its own name
        before = self.days()["2026-10-09"]
        self.put("graph/2026-10-09-zqfragmentx-note.md")                   # the probe: a sender fragment, no such mailbox
        self.put("vault/2026-10-09-zqfragmenty-note.md")
        src = self.source()
        src.compute()
        d = {r["d"]: r for r in src.doc["days"]}["2026-10-09"]
        self.assertEqual(d["ds"].get("claude_alpha"), [1, 1])
        self.assertEqual(d["ds"][hs.UNKNOWN_SENDER], [2, 0])
        self.assertEqual(sorted(d["ds"]), sorted(["claude_alpha", hs.UNKNOWN_SENDER]))
        text = json.dumps(src.document()[1])
        self.assertNotIn("zqfragment", text)
        self.assertNotIn("zqfragment", json.dumps(src.doc))
        self.assertEqual(d["files"], before["files"] + 2)                  # nothing is dropped from the totals
        self.assertEqual(d["snd"][5], before["snd"][5] + 2)
        self.assertEqual(d["dist"], before["dist"] + 2)
        for k in ("toA", "wo", "woTD", "ack", "over"):
            self.assertEqual(d[k], before[k], k)

    def test_the_fixed_ds_key_cannot_be_a_mailbox_name(self):
        self.assertIsNone(letters_source.MAILBOX_RE.fullmatch(hs.UNKNOWN_SENDER))

    def test_amelia_asks_words_and_working_days(self):
        self.put("amelia/2026-10-09-vault-a.md", amelia_letter("vault", "hands"))
        self.put("amelia/handled/2026-10-09-orchestrator-b.md", amelia_letter("orchestrator", "decision"))
        self.put("amelia/2026-10-09-inspector-c.md", amelia_letter("inspector", "awareness"))
        self.put("amelia/2026-10-09-trove-d.md", amelia_letter("trove", "none"))
        for i in range(16):
            self.put("vault/2026-10-09-orchestrator-n%d.md" % i)
        for i in range(19):
            self.put("vault/2026-10-11-orchestrator-n%d.md" % i)
        for i in range(25):
            self.put("vault/2026-10-12-orchestrator-n%d.md" % i)
        days = self.days()
        d = days["2026-10-09"]
        self.assertEqual((d["toA"], d["ask"], d["files"], d["wd"]), (4, [1, 1, 1, 1], 20, True))
        size = sum(os.path.getsize(os.path.join(self.root, p)) for p in (
            "amelia/2026-10-09-vault-a.md", "amelia/handled/2026-10-09-orchestrator-b.md", "amelia/2026-10-09-inspector-c.md",
            "amelia/2026-10-09-trove-d.md"))
        self.assertEqual(d["wA"], round(size / 6.3))
        self.assertEqual((days["2026-10-10"]["files"], days["2026-10-10"]["wd"]), (0, False))   # a day without mail
        self.assertFalse(days["2026-10-11"]["wd"])                                              # 19 files
        self.assertEqual((days["2026-10-12"]["today"], days["2026-10-12"]["wd"]), (True, False))  # today never counts
        self.assertEqual([days[k]["dow"] for k in sorted(days)], ["Fri", "Sat", "Sun", "Mon"])

    def test_future_and_old_dates(self):
        self.put("vault/2026-10-13-orchestrator-a.md")                   # tomorrow: not shown
        self.put("vault/2020-01-01-orchestrator-a.md")                   # older than MAX_DAYS: not shown
        self.put("vault/2026-10-11-orchestrator-a.md")
        self.assertEqual(sorted(self.days()), ["2026-10-11", "2026-10-12"])

    def test_without_drops_letters_from_and_to_a_name(self):
        self.put("graph/2026-10-11-trove-a.md")
        self.put("trove/2026-10-11-graph-b.md")
        self.put("trove/2026-10-11-vault-c.md")
        self.assertEqual(self.days()["2026-10-11"]["files"], 3)
        self.assertEqual(self.days(exclude=("graph",))["2026-10-11"]["files"], 1)

    def test_no_correspondence_root_is_a_fixed_error(self):
        src = hs.HealthSource(os.path.join(self.tmp, "gone"), TZ, clock=self.clock)
        src.compute()
        self.assertEqual(src.status(), {"ok": False, "error": "no correspondence directory"})
        self.assertEqual(src.document(), (503, {"error": "no correspondence directory"}))


class Vault(Base):
    def test_moved_paths_arrows_and_tables(self):
        roster = factory_site.SITE.roster
        text = ("# Moved Paths\n\n- `_old_docs/vault_prior/` → `vault/` (2026-10-10)\n"
                "- memory_trove -> trove\n| dragline_daemon | dragline | 10-10 |\n| sandpit_daemon/ | sandpit/ |\n"
                "- `01 Method/old.md` → `01 Method/new.md`\n- random_tool → other_tool\n| Old | New |\n")
        self.assertEqual(hs.parse_moved_paths(text, roster), {"vault_prior": "vault", "memory_trove": "trove",
                                                              "dragline_daemon": "dragline", "sandpit_daemon": "sandpit"})

    def test_decision_log_factory_lines(self):
        text = "\n".join([
            "# Decision Log", "", "## 2026-09-28", "Some decision about something else.",
            "- factory: Rebuild | Rebuild: review after merge, caps, write only when blocked or done | kind: mail | "
            "moves: words, median, ack | status: in force",
            "## 2026-10-05",
            "- factory: Usage gate | Usage gate at 87% | kind: not mail (usage) | status: in force",
            "- 2026-10-10 factory: Fleet move | Fleet move: names, envs, folders | kind: baseline | status: in force",
            "- **2026-10-12** factory: Orchestrator-only WOs | Work orders only from the orchestrator; vault sends tasks | "
            "kind: mail | moves: released, plan, nonsense | status: proposed (awaiting charters)",
            "- factory: No kind | x | moves: words",
            "factory: no date anywhere?",
        ])
        ups, counts = hs.parse_decision_log(text)
        self.assertEqual(ups, [
            {"d": "2026-10-12", "short": "Orchestrator-only WOs", "name": "Work orders only from the orchestrator; vault sends tasks",
             "status": "proposed", "kind": "mail", "moves": ["plan"]},     # v11: released is no longer a figure
            {"d": "2026-10-10", "short": "Fleet move", "name": "Fleet move: names, envs, folders", "status": "", "kind": "baseline", "moves": []},
            {"d": "2026-10-05", "short": "Usage gate", "name": "Usage gate at 87%", "status": "", "kind": "other", "moves": [],
             "note": "usage, not mail"},
            {"d": "2026-09-28", "short": "Rebuild", "name": "Rebuild: review after merge, caps, write only when blocked or done",
             "status": "", "kind": "mail", "moves": ["words", "median", "ack"]}])
        self.assertEqual(counts, {"entries": 4, "unknown_moves": 2, "skipped": 2})

    def test_releases_on_one_day_are_newest_first_by_release(self):
        # v14.2, K1: a catch-up installs several releases in one day; the order is the release's, numeric by part
        text = "\n".join("- 2026-11-04 factory: %s | release %s | kind: mail | status: in force" % (r, r)
                          for r in ("v14.2", "v14", "v14.10", "v13"))
        ups, _ = hs.parse_decision_log(text + "\n- 2026-11-03 factory: v15 | an earlier day | kind: mail")
        self.assertEqual([u["short"] for u in ups], ["v14.10", "v14.2", "v14", "v13", "v15"])

    def test_the_release_pattern_is_fleetkit_s(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("fleetkit_for_test", os.path.join(REPO, "..", "bin", "fleetkit.py"))
        fleetkit = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fleetkit)
        self.assertEqual(hs.RELEASE.pattern, fleetkit.RELEASE.pattern)

    def test_release_notes_read_from_the_folder_are_in_release_order(self):
        # the notes' names sort v14, v14.10, v14.2: the order must come from the releases, not the file names
        for name, release in (("a", "v14"), ("b", "v14.10"), ("c", "v14.2")):
            write(os.path.join(self.vault, "Decisions", "2026-11-04 %s.md" % name), "2026-11-04 factory: %s | release %s | kind: mail\n" % (release, release))
        ups, _ = hs.read_upgrades(self.vault)
        self.assertEqual([u["short"] for u in ups], ["v14.10", "v14.2", "v14"])

    def test_the_seven_seed_upgrades_give_the_samples(self):
        """vault tags the seed upgrades in the §10.6 grammar; the result is the sample's upgrade list."""
        raw = load_sample()["upgrades"]
        lines = []
        for u in raw:
            kind = u["kind"] if u["kind"] != "other" else "not mail (%s)" % u["note"].replace(", not mail", "")
            lines.append("- 2026-%s factory: %s | %s | kind: %s | moves: %s | status: %s" % (
                u["d"], u["short"], u["name"], kind, ", ".join(u["moves"]), u["status"] or "in force"))
        ups, counts = hs.parse_decision_log("\n".join(lines))
        # v11: a figure no longer kept (released) is dropped from moves and counted
        want = [dict(u, d="2026-" + u["d"], status="proposed" if u["status"] else "",
                     moves=[m for m in u["moves"] if m in hs.METRIC_IDS]) for u in raw]
        self.assertEqual(ups, want)
        self.assertEqual(counts, {"entries": 7, "unknown_moves": 1, "skipped": 0})

    def test_sources_say_what_was_read(self):
        self.put("vault/2026-10-11-orchestrator-a.md")
        src = self.source(vault=self.vault)
        src.compute()
        m = src.doc["sources"]["mail"]
        self.assertEqual((m["moved_paths"], m["decision_log"], m["decisions"], m["upgrades"]), ("off", "off", "missing", 0))
        self.settings(decision_log=LOG, moved_paths=MOVED)
        src.compute()
        m = src.doc["sources"]["mail"]
        self.assertEqual((m["moved_paths"], m["decision_log"]), ("missing", "missing"))
        write(os.path.join(self.vault, LOG), "## 2026-10-10\n- factory: A | B | kind: mail | moves: x, words\n")
        write(os.path.join(self.vault, MOVED), "- vault_prior → vault\n")
        write(os.path.join(self.vault, "Decisions", "D-0001 C.md"), "2026-10-11 factory: C | D | kind: baseline\n")
        src.compute()
        m = src.doc["sources"]["mail"]
        self.assertEqual((m["moved_paths"], m["aliases"], m["decision_log"], m["decisions"], m["upgrades"], m["unknown_moves"]),
                         ("ok", 1, "ok", "ok", 2, 1))


class Decisions(Base):
    """W5 (v11): the upgrades are the factory: lines of the Decisions/ notes; the old Decision Log page only when named."""

    def compute(self):
        src = self.source(vault=self.vault)
        src.compute()
        return src.doc

    def test_the_upgrades_are_the_decision_notes_factory_lines(self):
        write(os.path.join(self.vault, "Decisions", "D-0001 Kit v10.md"),
              "# D-0001 Kit v10\n\nWhy.\n\n2026-10-29 factory: v10 | Draft 3 | kind: not mail (roles) | status: in force\n")
        write(os.path.join(self.vault, "Decisions", "D-0002 Ticks.md"), "# D-0002 Ticks\n\nNo factory line here.\n")
        doc = self.compute()
        self.assertEqual([(u["d"], u["short"], u["kind"]) for u in doc["upgrades"]], [("2026-10-29", "v10", "other")])
        self.assertEqual(doc["sources"]["mail"]["decisions"], "ok")

    def test_the_folder_is_vault_decisions(self):
        self.settings(decisions="Records")
        write(os.path.join(self.vault, "Records", "D-0001 A.md"), "2026-10-29 factory: v10 | A | kind: mail\n")
        write(os.path.join(self.vault, "Decisions", "D-0002 B.md"), "2026-10-30 factory: v11 | B | kind: mail\n")
        self.assertEqual([u["short"] for u in self.compute()["upgrades"]], ["v10"])

    def test_a_factory_part_way_through_its_move_shows_both_once(self):
        self.settings(decision_log=LOG)
        write(os.path.join(self.vault, LOG), "## 2026-09-28\n- factory: v1 | Rebuild | kind: mail\n"
                                             "- 2026-10-29 factory: v10 | Draft 3 | kind: not mail (roles)\n")
        write(os.path.join(self.vault, "Decisions", "D-0001 Kit v10.md"), "2026-10-29 factory: v10 | Draft 3 | kind: not mail (roles)\n")
        write(os.path.join(self.vault, "Decisions", "D-0002 Kit v11.md"), "2026-10-30 factory: v11 | The monitor | kind: not mail (monitor)\n")
        self.assertEqual([u["short"] for u in self.compute()["upgrades"]], ["v11", "v10", "v1"])

    def test_no_page_is_read_at_a_layout_s_default_path(self):
        write(os.path.join(self.vault, "01 Method", "shared", "Decision Log.md"), "- 2026-10-10 factory: A | B | kind: mail\n")
        write(os.path.join(self.vault, "03 Registers", "shared", "Moved Paths.md"), "- vault_prior → vault\n")
        doc = self.compute()
        self.assertEqual(doc["upgrades"], [])
        self.assertEqual((doc["sources"]["mail"]["decision_log"], doc["sources"]["mail"]["moved_paths"],
                          doc["sources"]["mail"]["aliases"]), ("off", "off", 0))


class KitBehind(Base):
    """v14, K6: Health shows how far the factory is behind the kit checkout's tags, as `factory status` does."""

    def test_the_doc_carries_the_kit_s_standing(self):
        status = {"release": "v12", "latest": "v14", "behind": 2,
                  "missed": [{"release": "v13", "title": "The console"}, {"release": "v14", "title": "Design first"}]}
        src = self.source(kit_status=lambda: status)
        src.compute()
        self.assertEqual(src.doc["kit"], status)

    def test_no_standing_when_it_cannot_be_read(self):
        def broken():
            raise OSError("no git")
        src = self.source(kit_status=broken)
        src.compute()
        self.assertIsNone(src.doc["kit"])
        src = self.source()
        src.compute()
        self.assertIsNone(src.doc["kit"])


class StoreSize(Base):
    """v15, K8: Health shows what keeping everything costs: the history's size, its growth over the last week, the
    ledger's rows."""

    def test_the_doc_carries_the_store_s_size_and_its_week(self):
        class Store:
            def size(self):
                return {"bytes": 12 * 2 ** 20, "ledger_rows": 34567, "since": None}

            def base_rows(self, frm=None, to=None):
                return [(frm, "store.bytes", float(10 * 2 ** 20), 0)] if frm else []

            def record_mail_open(self, *a):
                pass

            def mail_opens(self):
                return []
        src = self.source(store=Store())
        src.compute()
        self.assertEqual(src.doc["store"], {"bytes": 12 * 2 ** 20, "ledger_rows": 34567, "week": 2 * 2 ** 20})

    def test_no_store_no_line(self):
        src = self.source()
        src.compute()
        self.assertIsNone(src.doc["store"])


class KitTrials(unittest.TestCase):
    """v15, K6: the collector's kit standing carries the trials running, with their days left, for Health."""

    def test_the_standing_carries_the_trials(self):
        import collector
        import fleetmodels
        cfg = object()
        real = (fleetmodels.running, fleetmodels.now)
        self.addCleanup(lambda: (setattr(fleetmodels, "running", real[0]), setattr(fleetmodels, "now", real[1])))
        fleetmodels.now = lambda: 1000.0
        fleetmodels.running = lambda config, at=None: [{"agent": "builders", "sub": None, "during": "haiku",
                                                        "before": "sonnet", "start": 0.0, "end": 1000.0 + 1.5 * 86400}]
        got = collector.trials_brief(cfg)
        self.assertEqual(got, [{"agent": "builders", "sub": None, "during": "haiku", "before": "sonnet", "left": 2}])


class TaskIds(Base):
    """W5 (v11): letters carry their task's ID (hooks/mailnames.py); Health counts the letter files that do."""

    def test_a_task_id_in_a_letter_s_name_is_counted(self):
        self.put("vault/2026-10-11-orchestrator-clock-t2-claimed.md")
        self.put("orchestrator/2026-10-11-pipeworks-clock-t2-" + "wo-%d" % 7 + "-done.md")
        self.put("amelia/2026-10-11-vault-clock-g2-ready-for-sign-off.md")
        self.put("vault/2026-10-11-orchestrator-no-task-here.md")
        self.assertEqual(self.days()["2026-10-11"]["task"], 3)

    def test_released_is_gone_and_task_ids_are_a_figure(self):
        self.assertNotIn("released", hs.METRIC_IDS, "under v10 only the orchestrator sends work orders")
        self.assertIn("taskFile", hs.METRIC_IDS)
        ups, counts = hs.parse_decision_log("- 2026-10-12 factory: v7 | X | kind: mail | moves: released, plan\n")
        self.assertEqual((ups[0]["moves"], counts["unknown_moves"]), (["plan"], 1))


class Stems(Base):
    """The owner, 2026-10-30 (the review of #2): v10's protocol says who sends two stems. A work package comes from the
    orchestrator only; an inspection from the orchestrator or the owner by hand. Health counts the letters with either
    stem and the ones whose sender breaks the rule, from the Asking for header the letters source already reads."""

    def letter(self, rel, ask):
        self.put(rel, "**From:** x\n**Asking for:** %s\n\nBODY-CANARY\n" % ask)

    def test_work_packages_and_inspections_from_the_right_sender(self):
        self.letter("pipeworks/2026-10-11-orchestrator-clock-t2-order.md", "a work package: the tests stage")
        self.letter("pipeworks/2026-10-11-vault-clock-t2-order.md", "a work package: do this")                # wrong
        self.letter("inspector/2026-10-11-orchestrator-clock-t2-accept.md", "an inspection: accept these tests")
        self.letter("inspector/2026-10-11-amelia-clock-t2-look.md", "an inspection: look at this")             # by hand
        self.letter("inspector/2026-10-11-pipeworks-clock-t2-judge.md", "**an inspection**: judge me")         # wrong
        self.letter("vault/2026-10-11-pipeworks-clock-t2-done.md", "a vault update: done")
        self.letter("vault/2026-10-11-orchestrator-clock-t2-claim.md", "a vault update: claimed")
        # the owner, 18:42: a vault update to anyone but the vault (a rule on the recipient)
        self.letter("parcels/2026-10-11-orchestrator-clock-t2-misfiled.md", "a vault update: to the wrong box")  # wrong
        self.letter("amelia/2026-10-11-pipeworks-clock-t2-for-you.md", "a work package: from a trade")             # wrong
        self.letter("vault/2026-10-11-pipeworks-clock-t2-question.md", "a reply: anything else")                  # other stem
        day = self.days()["2026-10-11"]
        self.assertEqual((day["stems"], day["badStem"]), (9, 4))

    def test_each_offending_letter_is_listed_by_its_name_s_parts(self):
        wo = "wo-%d" % 7
        self.letter("pipeworks/2026-10-11-vault-clock-t2-%s-order.md" % wo, "a work package: SLUG-FREE")
        self.letter("parcels/2026-10-10-orchestrator-clock-t3-misfiled.md", "a vault update: x")
        self.letter("amelia/2026-10-11-pipeworks-clock-t2-for-you.md", "a work package: x")
        src = self.source()
        src.compute()
        self.assertEqual(src.doc["stemLetters"], [
            {"d": "2026-10-11", "sender": "pipeworks", "to": "amelia", "task": "clock-t2", "wo": None, "stem": "a work package",
             "mail_id": "2026-10-11-pipeworks-clock-t2-for-you"},
            {"d": "2026-10-11", "sender": "vault", "to": "pipeworks", "task": "clock-t2", "wo": 7, "stem": "a work package",
             "mail_id": None},
            {"d": "2026-10-10", "sender": "orchestrator", "to": "parcels", "task": "clock-t3", "wo": None, "stem": "a vault update",
             "mail_id": None}])
        self.assertNotIn("order", json.dumps(src.doc["stemLetters"]), "no slug of a letter outside the owner's mailbox")

    def test_v15_2_a_letter_not_in_the_protocol_s_block_is_counted_and_listed_by_sender(self):
        # v15.2 (K5): the millwright's first letters had YAML front matter; Health counts them as it counts wrong stems
        self.letter("vault/2026-10-11-orchestrator-clock-t2-claim.md", "a vault update: claimed")
        self.put("issues/2026-10-11-orchestrator-install-report.md",
                 "---\nfrom: orchestrator\nto: owner\nsubject: SUBJ-CANARY\n---\n\nBODY-CANARY\n")
        self.put("amelia/2026-10-11-orchestrator-install-done.md", "---\nfrom: orchestrator\nsubject: x\n---\n\nBody\n")
        self.put("vault/2026-10-11-pipeworks-a-note.md", "Just a line of text.\n")
        self.assertEqual(self.days()["2026-10-11"]["badFormat"], 3)
        src = self.source()
        src.compute()
        self.assertEqual(src.doc["formatLetters"], [          # v17.11 (K4): each names the header it found
            {"d": "2026-10-11", "sender": "orchestrator", "to": "amelia", "mail_id": "2026-10-11-orchestrator-install-done",
             "found": "YAML front matter"},
            {"d": "2026-10-11", "sender": "orchestrator", "to": "issues", "mail_id": None, "found": "YAML front matter"},
            {"d": "2026-10-11", "sender": "pipeworks", "to": "vault", "mail_id": None, "found": "no header"}])
        self.assertNotIn("CANARY", json.dumps(src.doc))

    def chore(self, tid, component):
        write(os.path.join(self.vault, "Board", "Tasks", tid + ".md"),
              '---\ntype: chore\nid: %s\ngoal: "[[clock-g2]]"\ncomponent: %s\nrank: 1\nstate: claimed\ntags: [chore]\n---\n\n'
              "# %s · A chore\n\n## Requirements\n\n- It is done. ^%s-r1\n" % (tid, component, tid, tid))

    def test_the_vault_sends_an_inspection_for_its_own_chores_only(self):
        # v12, the owner's call of 2026-11-01: a component: vault task is the vault's, and it asks for the verdict
        self.chore("clock-t6", "vault")
        self.chore("clock-t2", "pipeworks")
        self.letter("inspector/2026-10-11-vault-clock-t6-verdict.md", "an inspection: the chore is done")
        self.letter("inspector/2026-10-11-vault-clock-t2-verdict.md", "an inspection: not the vault's task")  # wrong
        self.letter("inspector/2026-10-11-vault-verdict.md", "an inspection: no task at all")                # wrong
        src = self.source(vault=self.vault)
        src.compute()
        day = {r["d"]: r for r in src.doc["days"]}["2026-10-11"]
        self.assertEqual((day["stems"], day["badStem"]), (3, 2))
        self.assertEqual(sorted(o["task"] or "" for o in src.doc["stemLetters"]), ["", "clock-t2"])
        # the rule follows the board, not a cached answer: clock-t2 becomes the vault's
        self.chore("clock-t2", "vault")
        self.clock.t += 1
        src.compute()
        day = {r["d"]: r for r in src.doc["days"]}["2026-10-11"]
        self.assertEqual(day["badStem"], 1)

    def test_a_figure_kept_and_nothing_else(self):
        self.assertIn("badStem", hs.METRIC_IDS)
        self.letter("pipeworks/2026-10-11-vault-clock-t2-order.md", "a work package: ASK-CANARY")
        src = self.source()
        src.compute()
        self.assertNotIn("ASK-CANARY", json.dumps(src.doc))
        self.assertNotIn("BODY-CANARY", json.dumps(src.doc))


class Schedule(Base):
    def test_recomputed_at_start_then_nightly_at_three(self):
        self.put("vault/2026-10-11-orchestrator-a.md")
        src = self.source()
        self.assertTrue(src.due())
        src.poll()
        self.assertEqual(src.doc["recomputed_at"], "2026-10-12T12:00:00-04:00")
        for h, due in ((13, False), (23, False), (24 + 2, False), (24 + 3, True)):
            self.clock.t = NOON + (h - 12) * 3600
            self.assertEqual(src.due(), due, h)
        src.poll()
        self.assertEqual(src.doc["recomputed_at"], "2026-10-13T03:00:00-04:00")
        self.assertEqual(src.doc["days"][-1]["d"], "2026-10-13")
        self.assertFalse(src.due())

    def test_open_items_every_pass_and_per_day_in_the_history(self):
        store = history_store_mod.HistoryStore(":memory:", lambda ts: str(ts), clock=self.clock)
        self.addCleanup(store.close)
        self.put("amelia/2026-10-05-vault-a.md", amelia_letter("vault", "hands"))
        self.put("amelia/2026-10-11-vault-b.md", amelia_letter("vault", "decision"))
        self.put("amelia/handled/2026-10-01-vault-c.md", amelia_letter("vault", "decision"))
        src = self.source(store=store)
        src.poll()
        self.assertEqual(store.mail_opens(), {"2026-10-12": (2, 7)})
        os.rename(os.path.join(self.root, "amelia", "2026-10-05-vault-a.md"),
                  os.path.join(self.root, "amelia", "handled", "2026-10-05-vault-a.md"))
        self.clock.t += 3600
        src.poll()                                                        # not due: the open count still moves
        self.assertEqual(store.mail_opens(), {"2026-10-12": (1, 1)})
        _, doc = src.document()
        self.assertEqual((doc["days"][-1]["open"], doc["days"][-1]["oldest"]), (1, 1))
        self.clock.t += 14 * 3600                                         # 10-13 03:00: a new day, recomputed
        src.poll()
        self.assertEqual(store.mail_opens(), {"2026-10-12": (1, 1), "2026-10-13": (1, 2)})
        _, doc = src.document()
        self.assertEqual([(r["d"], r["open"], r["oldest"]) for r in doc["days"][-2:]],
                         [("2026-10-12", 1, 1), ("2026-10-13", 1, 2)])
        # the readings outlive the process and the retention
        store.prune()
        self.assertEqual(len(store.mail_opens()), 2)
        src2 = self.source(store=store)
        src2.compute()
        self.assertEqual(src2.document()[1]["days"][-2]["open"], 1)

    def test_no_letters_in_amelia_reads_zero(self):
        os.makedirs(os.path.join(self.root, "amelia"))
        self.assertEqual(self.source().poll_open(), (0, 0))
        self.assertIsNone(hs.HealthSource(os.path.join(self.tmp, "gone"), TZ, clock=self.clock).poll_open())

    def test_the_range(self):
        for d in ("2026-10-09", "2026-10-10", "2026-10-11"):
            self.put("vault/%s-orchestrator-job-%s-a.md" % (d, d[-1]))
        src = self.source()
        src.compute()
        st, doc = src.document("from=2026-10-10&to=2026-10-11")
        self.assertEqual((st, [r["d"] for r in doc["days"]], [w["n"] for w in doc["wos"]]),
                         (200, ["2026-10-10", "2026-10-11"], [0, 1]))
        for q in ("from=10-10", "to=2026-02-30", "from=2026-10-11&to=2026-10-10", "x=1", "from=a&from=b"):
            self.assertEqual(src.document(q)[0], 400, q)


class Served(unittest.TestCase):
    def setUp(self):
        self.t = Tree()
        self.addCleanup(self.t.close)
        self.t.write_meter()
        self.corr = os.path.join(self.t.root, "correspondence")
        write(os.path.join(self.corr, "vault", "2026-10-11-orchestrator-a.md"))
        write(os.path.join(self.corr, "amelia", "2026-10-11-vault-b.md"), amelia_letter("vault", "decision"))
        self.vault = os.path.join(self.t.root, "vault")
        write(os.path.join(self.vault, "Decisions", "D-0001 A.md"), "- 2026-10-10 factory: A | B | kind: baseline\n")
        self.clock = Clock(NOON)

    def test_api_health_needs_the_login_and_answers_the_document(self):
        app = self.t.app(clock=self.clock, health_dir=self.corr, vault_dir=self.vault)
        h = Http(app)
        self.addCleanup(h.close)
        self.assertEqual(h.request("GET", "/api/health", auth=False)[0], 401)
        st, doc = h.get_json("/api/health")
        self.assertEqual(st, 200)
        self.assertEqual([r["d"] for r in doc["days"]], ["2026-10-11", "2026-10-12"])
        self.assertEqual((doc["days"][0]["toA"], doc["days"][0]["ask"]), (1, [0, 1, 0, 0]))
        self.assertEqual((doc["days"][-1]["open"], doc["days"][-1]["oldest"]), (1, 1))
        self.assertEqual([u["short"] for u in doc["upgrades"]], ["A"])
        self.assertEqual(doc["groups"], list(hs.groups()))
        self.assertEqual(h.get_json("/api/health?from=2026-10-12")[1]["days"][0]["d"], "2026-10-12")
        self.assertEqual(h.get_json("/api/health?from=bad")[0], 400)
        snap = app.snapshot()
        self.assertNotIn("health", snap["sources"])                     # the snapshot is unchanged

    def test_off_answers_503(self):
        app = self.t.app(clock=self.clock)
        h = Http(app)
        self.addCleanup(h.close)
        self.assertEqual(h.get_json("/api/health"), (503, {"error": "mail health is off"}))

    def test_api_health_carries_the_vault_s_counts(self):
        # v16.2 (K1, K4): the decision notes by who decided, and the citation findings from the collector's reader
        app = self.t.app(clock=self.clock, health_dir=self.corr, vault_dir=self.vault, citations=lambda: 4)
        h = Http(app)
        self.addCleanup(h.close)
        st, doc = h.get_json("/api/health")
        self.assertEqual((st, doc["citations"], doc["decisions"]), (200, 4, {"notes": 1, "defaulted": 0, "no_by": 1}))

    def test_the_collector_s_reader_is_bin_citations(self):
        import types
        import collector
        seen = []
        fake = types.ModuleType("citations")
        fake.count = lambda config: seen.append(config) or 9
        sys.modules["citations"] = fake
        self.addCleanup(sys.modules.pop, "citations", None)
        self.assertEqual(collector.citation_findings("the-config")(), 9)
        self.assertEqual(seen, ["the-config"])

    def test_api_routes_needs_the_login_and_answers_the_matrix(self):
        # v15.4 (K1): who writes to whom, from the same letters' names, under the release the vault's note names
        app = self.t.app(clock=self.clock, health_dir=self.corr, vault_dir=self.vault)
        h = Http(app)
        self.addCleanup(h.close)
        self.assertEqual(h.request("GET", "/api/routes", auth=False)[0], 401)
        st, doc = h.get_json("/api/routes")
        self.assertEqual(st, 200, doc)
        self.assertEqual((doc["period"], doc["release"], doc["total"]), ("current", "A", 2))
        self.assertEqual(h.get_json("/api/routes?period=nope")[0], 400)
        self.assertEqual(self.t.app(clock=self.clock).routes_doc("")[0], 503)

    def test_a_failing_pass_is_logged_by_type_only(self):
        app = self.t.app(clock=self.clock, health_dir=self.corr, vault_dir=self.vault)

        def boom():
            raise RuntimeError("BODY-CANARY " + self.corr)
        app.health.poll = boom
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            app.poll_once()
        self.assertEqual(err.getvalue(), "mail health failed: RuntimeError\n")


    def test_v15_1_one_poll_s_failure_does_not_take_the_board_down_and_health_names_it(self):
        # v15.1: the board and the Efficiency source are polled apart; a failure is logged under the part that broke,
        # by type only, and Health shows a source that keeps failing, since when and its type
        class Part:
            def __init__(self, fail=None):
                self.polls, self.fail = 0, fail

            def poll(self):
                self.polls += 1
                if self.fail:
                    raise self.fail("PATH-CANARY " + self.fail.__name__)
        board, eff = Part(), Part(TypeError)
        app = self.t.app(clock=self.clock, health_dir=self.corr, vault_dir=self.vault, board=board, efficiency=eff)
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            app.poll_board()
            self.clock.t += 60
            app.poll_board()
        self.assertEqual(board.polls, 2, "the board is polled whatever the Efficiency source does")
        self.assertEqual(err.getvalue(), "efficiency failed: TypeError\nefficiency failed: TypeError\n")
        since = app.iso(NOON)
        self.assertEqual(app.failing_sources(), [{"source": "efficiency", "since": since, "error": "TypeError"}],
                         "since the first failure, not the last")
        h = Http(app)
        self.addCleanup(h.close)
        self.assertEqual(h.get_json("/api/health")[1]["failing"], [{"source": "efficiency", "since": since, "error": "TypeError"}])
        board.fail, eff.fail = RuntimeError, None
        with contextlib.redirect_stderr(io.StringIO()) as err2:
            app.poll_board()
        self.assertEqual(err2.getvalue(), "board failed: RuntimeError\n")
        self.assertEqual(eff.polls, 3, "and the other way round")
        self.assertEqual([f["source"] for f in app.failing_sources()], ["board"], "a source that answers again is cleared")
        self.assertNotIn("CANARY", json.dumps(app.failing_sources()))


CANARIES = ("SLUG-CANARY", "ASK-CANARY", "BODY-CANARY", "SUBJ-CANARY", "LOG-CANARY", "PATH-CANARY")


class Privacy(Base):
    def setUp(self):
        super().setUp()
        self.root = os.path.join(self.tmp, "PATH-CANARY", "correspondence")
        self.vault = os.path.join(self.tmp, "PATH-CANARY", "vault")
        body = "**Subject:** SUBJ-CANARY\n\nBODY-CANARY " + "z" * 3000 + "\n"
        self.put("vault/2026-10-11-orchestrator-SLUG-CANARY-a.md", "**Asking for:** ASK-CANARY run it\n" + body)
        self.put("claude_alpha/2026-10-11-vault-SLUG-CANARY-job-5.md", body)
        self.put("amelia/2026-10-11-inspector-SLUG-CANARY-b.md",
                 "**From:** inspector\n**Subject:** SUBJ-CANARY\n**Asking for:** ASK-CANARY which one\n\nBODY-CANARY\n")
        self.put("_frozen/2026-10-11-vault-SLUG-CANARY-c.md", body)
        self.settings(decision_log=LOG, moved_paths=MOVED)
        write(os.path.join(self.vault, LOG),
              "## 2026-10-10\nLOG-CANARY a decision that is not for this screen\n- factory: Move | Fleet move | kind: baseline\n")
        write(os.path.join(self.vault, MOVED), "LOG-CANARY\n- vault_prior → vault\n")
        write(os.path.join(self.vault, "Decisions", "D-0002 Kit.md"), "LOG-CANARY why\n2026-10-11 factory: v2 | Kit | kind: mail\n")

    def check(self, text, where):
        for c in CANARIES:
            self.assertNotIn(c, text, "%s carries %s" % (where, c))

    def test_only_names_sizes_and_owners_header_block_are_read(self):
        opened = []
        real_open = os.open

        def spy(path, *a, **k):
            opened.append(str(path))
            return real_open(path, *a, **k)
        reads = []
        real_read = os.read

        def rspy(fd, n):
            b = real_read(fd, n)
            reads.append(len(b))
            return b
        with mock.patch.object(hs.os, "open", spy), mock.patch.object(letters_source.os, "open", spy), \
                mock.patch.object(letters_source.os, "read", rspy):
            src = self.source(vault=self.vault)
            src.compute()
            src.poll_open()
        letters_opened = [p for p in opened if p.startswith(self.root)]
        # the owner, 2026-10-30: every letter's header block is read, for its stem (the review of #2); never a body
        self.assertEqual(sorted(letters_opened), sorted(os.path.join(self.root, r) for r in (
            "amelia/2026-10-11-inspector-SLUG-CANARY-b.md", "vault/2026-10-11-orchestrator-SLUG-CANARY-a.md",
            "claude_alpha/2026-10-11-vault-SLUG-CANARY-job-5.md")))      # v17.11 (Q26): the frozen letter is never opened
        self.assertEqual(sorted(p for p in opened if p.startswith(self.vault)),
                         sorted(os.path.join(self.vault, p) for p in (MOVED, LOG, os.path.join("Decisions", "D-0002 Kit.md"))))
        self.assertLessEqual(sum(reads), letters_source.CHUNK * 2 * len(letters_opened))   # header blocks, not letters
        # a second compute does not read the unchanged letter again
        opened.clear()
        with mock.patch.object(letters_source.os, "open", spy):
            src.compute()
        self.assertEqual([p for p in opened if p.startswith(self.root)], [])

    def test_no_slug_ask_body_log_text_or_path_is_served_kept_or_logged(self):
        store = history_store_mod.HistoryStore(":memory:", lambda ts: str(ts), clock=self.clock)
        self.addCleanup(store.close)
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            src = self.source(vault=self.vault, store=store)
            src.poll()
            st, doc = src.document()
        self.assertEqual(st, 200)
        text = json.dumps(doc)
        self.check(text, "/api/health")
        self.assertNotIn(self.root, text)
        self.assertNotIn(self.tmp, text)
        self.assertEqual(doc["days"][0]["ask"], [0, 1, 0, 0])            # the kind is kept, the line is not
        self.assertEqual(doc["wos"], [{"n": 5, "a": "2026-10-11", "b": "2026-10-11", "l": 1}])
        self.assertEqual([u["short"] for u in doc["upgrades"]], ["v2", "Move"])
        self.check("\n".join(store.db.iterdump()), "the history database")
        self.check(err.getvalue(), "stderr")

    def test_the_real_process(self):
        """The startup line gives counts only; /api/health answers; nothing read is printed."""
        import http.client
        import re
        import signal
        import subprocess
        import sys
        import threading
        t = Tree()
        self.addCleanup(t.close)
        t.write_meter()
        corr = os.path.join(t.root, "PATH-CANARY", "correspondence")
        vault = os.path.join(t.root, "PATH-CANARY", "vault")
        shutil.copytree(self.root, corr)
        shutil.copytree(self.vault, vault)
        toml = t.factory_toml(extra='[vault]\ndecision_log = "%s"\nmoved_paths = "%s"\n' % (LOG, MOVED))
        cmd = [sys.executable, os.path.join(REPO, "collector", "collector.py"), "--port", "0", "--config", toml,
               "--meter", t.meter, "--status-cmd", t.status, "--socket", t.sock, "--correspondence", corr, "--vault", vault,
               "--no-history", "--poll-interval", "0.2"]
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=t.root)
        killer = threading.Timer(30, p.kill)
        killer.start()
        self.addCleanup(killer.cancel)
        self.addCleanup(lambda: p.poll() is None and p.kill())
        first = p.stdout.readline()
        self.assertRegex(first, r"; health 3 letter files, 2 upgrades, 1 old names; ")    # v17.11 (Q26): not the frozen one
        login = p.stdout.readline()
        port, tok = re.fullmatch(r"open http://localhost:(\d+)/login#(\S+)\n", login).groups()
        hc = http.client.HTTPConnection("127.0.0.1", int(port), timeout=10)
        hc.request("POST", "/api/login", body=json.dumps({"token": tok}), headers={"Host": "localhost:" + port})
        resp = hc.getresponse()
        resp.read()
        cookie = resp.getheader("Set-Cookie").split(";", 1)[0]
        hc.close()
        hc = http.client.HTTPConnection("127.0.0.1", int(port), timeout=10)
        hc.request("GET", "/api/health", headers={"Host": "localhost:" + port, "Cookie": cookie})
        resp = hc.getresponse()
        body = resp.read().decode()
        hc.close()
        self.assertEqual(resp.status, 200)
        self.check(body, "/api/health (real process)")
        p.send_signal(signal.SIGTERM)
        out = first + login + p.stdout.read()
        err = p.stderr.read()
        p.wait(timeout=15)
        p.stdout.close()
        p.stderr.close()
        self.check(out.replace(t.meter, "").replace(t.sock, ""), "stdout")
        self.check(err, "stderr")


if __name__ == "__main__":
    unittest.main()


class VaultCounts(Base):
    """v16.2 (K1, K4): Health counts the decision notes by the marked default (`by: vault`, `by_default: true`), and the
    ones with no `by:`, so a default stays visible and never reads as a real attribution; and the citation findings in
    the crews' repositories (`factory check citations`), from the collector's reader."""

    def note(self, name, front):
        write(os.path.join(self.vault, "Decisions", name), "---\ntype: decision\n%stags: [decision]\n---\n\n# %s\n\nWhy.\n"
              % (front, name[:-3]))

    def test_the_decision_notes_by_who_decided(self):
        self.note("D-0001 A.md", "by: owner\n")
        self.note("D-0002 B.md", "by: vault\nby_default: true\n")
        self.note("D-0003 C.md", "by: vault\nby_default: true\n")
        self.note("D-0004 D.md", "")
        os.makedirs(os.path.join(self.vault, "Decisions", "Before phases"))
        self.note("Before phases/D-0005 E.md", "by: vault\n")
        src = self.source(vault=self.vault)
        src.compute()
        self.assertEqual(src.doc["decisions"], {"notes": 5, "defaulted": 2, "no_by": 1})

    def test_no_vault_no_counts(self):
        src = self.source()
        src.compute()
        self.assertIsNone(src.doc["decisions"])

    def test_the_citation_findings_from_the_collector_s_reader(self):
        src = self.source(vault=self.vault)
        src.citations = lambda: 12
        src.compute()
        self.assertEqual(src.doc["citations"], 12)

        def broken():
            raise OSError("no git")
        src.citations = broken
        src.compute()
        self.assertIsNone(src.doc["citations"], "a reader that fails: Health goes on without the line")
        self.assertIsNone(self.source().compute()["citations"])
