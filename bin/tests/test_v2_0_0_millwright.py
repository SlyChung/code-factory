#!/usr/bin/env python3
"""v2.0.0 (part 6, K1): what the millwright may have the kit do, and who watches it (bin/repair.py, bin/restarts.py,
bin/lookout.py, bin/kitreport.py).

The toy factory of test_v20_5_repair.py; tmux and factory-up are stand-ins held in the test. The whole factory started again,
and who watches whom, are test_v2_0_0_watching.py's; a repair stopped half way is test_v2_0_0_half_way.py's.

  the list     a repair to each kind of file on it; the code in any other file that asks the limits, the halt or the owner
  the test     one that passes before the change shows no fault
  twice        the third repair, and the third restart, of one fault under other words; the owner told once; `again`
  the report   nothing that names the project; kept when the tracker does not answer

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_millwright.py'
"""
import ast
import contextlib
import difflib
import io
import json
import os
import re
import shutil
import sys
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
KIT = os.path.dirname(BIN)
sys.path[:0] = [HERE, BIN, os.path.join(KIT, "hooks")]
import test_v20_5_repair as R  # noqa: E402
import repair  # noqa: E402

TOY, DIFF = R.TOY, R.DIFF
NEW_FILE = "--- /dev/null\n+++ b/%s\n@@ -0,0 +1,1 @@\n+x = 1\n"


class TheList(R.Base):
    KINDS = {
        "the write fence": "hooks/write_fence/hook.py", "its scanner": "hooks/write_fence/bash_scan.py",
        "the read fence": "hooks/read_fence/hook.py", "each agent's own hooks": "monitor/mod/hooks/register.js", "who is signed in": "monitor/collector/front_door.py", "the devices": "bin/monitordevices.py",
        "an owner's command": "bin/fleet-repo-new", "what writes an agent's settings": "bin/fleetmodels.py", "another hook": "hooks/drain_inbox/drain-inbox.sh",
        "the settings' reader": "hooks/factory_config.py", "the usage gate": "hooks/usage_gate/usage_gate.py",
        "a new hook": "hooks/another.py", "the watcher and the hold": "bin/fleetwatch.py", "the usage check": "bin/usagecheck.py",
        "an agent's rules": "agents/room/charter.md", "its own rules": "agents/millwright/charter.md",
        "its second reader": "agents/millwright/repair-reader.md", "a method page": "method/the-loop.md",
        "the foundations": "method/foundations.md", "the mail protocol": "mail/PROTOCOL.md", "the halt": "bin/halt.py",
        "the way back": "bin/wayback.py", "the installer": "bin/fleetkit.py", "what holds it to its limits": "bin/repair.py",
        "what carries its requests out": "bin/restarts.py", "what starts the watcher": "bin/lookout.py",
        "what tells kit development": "bin/kitreport.py", "who may run what": "bin/factorycli.py",
        "who the owner is": "bin/fleetlib.py", "what starts an agent": "bin/factory-up", "its settings": "bin/fleetsettings.py",
        "a release's manifest": "upgrades/v2.0.0.toml", "the factory's settings": "factory.toml",
        "what judges a repair": "run_tests.py", "the kit's history": ".git/config",
        "one in other letters": "BIN/Repair.py", "a skill": "skills/x/SKILL.md"}

    def test_a_repair_to_each_kind_of_file_is_refused_by_name(self):
        for what, rel in self.KINDS.items():
            for form, diff in (("changed", DIFF.replace("bin/toy.py", rel)), ("made", DIFF + NEW_FILE % rel),
                               ("taken away", DIFF + "--- a/%s\n+++ /dev/null\n@@ -1,1 +0,0 @@\n-x = 1\n" % rel)):
                with self.subTest(what=what, form=form):
                    self.write_diff(diff)
                    with self.assertRaises(repair.Refused) as got:
                        self.proposal()
                    self.assertIn(rel, str(got.exception))
                    self.assertIn("reported, not made", str(got.exception))
        self.assertEqual((repair.filed(self.config()), self.toy()), ([], TOY))

    def test_every_file_the_list_names_is_in_the_kit_or_a_later_part_s(self):
        later = {"upgrades/", "skills/", ".git/"}          # no release has a manifest yet; the git folder may be a file
        for rel in ("bin/versions.py", "bin/desk.py", "bin/owneranswers.py", "bin/rulings.py", "bin/letterfile.py", "bin/spaces.py", "bin/spacecode.py", "bin/trackermcp.py", "bin/fleetconsole.py", "bin/factory-init", "monitor/static/login.js",
                    "bin/merging.py", "bin/pushing.py", "bin/fleet-push", "bin/copies.py", "bin/inspections.py", "bin/housekeep.py", "testing/factory_req.py", "bin/witness/sitecustomize.py"):
            self.assertIsNotNone(repair.never(rel, KIT), "%s: the owner's own word goes through it" % rel)
        for rel, _ in repair.NEVER:
            if rel not in later:
                self.assertTrue(os.path.exists(os.path.join(KIT, rel)), rel)

    def test_the_code_elsewhere_that_asks_the_limits_the_halt_or_the_owner(self):
        for line in ("if fleetwatch.gate_is_shut(config, now):", "why = halt.door(config)", "config.gate['x'] = 0",
                     "if owner_shell_refusal():", "from halt import resume_factory", "import board, halt as h", "version = projectversion.at_close(config, rec, p, who, now)", "importlib.import_module('restarts')",
                      "os.environ.pop('CLAUDECODE')", "import repair", "return self._signed_in()",
                     "if not self._allowed_host():", "self._unauthorized()", "given = secret(config)", "if may_act_as(config, who):",
                     "may_run(config, kind, name)", "return lib.run_script(name, argv, body)", "allowed = config.board[\"may\"].get(kind, [])", "why = None if x else theloop.pick_refused(c, s, o)",
                     "MOVES['x'] = 1", "MOVED_BY = {}", "_move(o, 'x')", "board._order_change(v, o, w, n, f)", "got = orders_done(rec)", "changeorder.spec_pages = x", "o['status'] = 'confirmed'", "copies.on = lambda c, n: False", "setattr(copies, 'on', x)", "s['scan_allows'].append('./')", "order_copies.WHERE = 1", "import versions", "import merging", "pushing.push(config, name, tip, now)", "import tracker, outgoing", "desk.answer(config, did, True, now)", "import owneranswers", "import letterfile", "fleetagent.file_letter(config, v, 'ruling', s, a, b)", "lib.owner_sender(config)", "import devices", "who = config.owner", "import presence; presence.poke_agent(config, stem, now, True)", "standing.approve(config, cid)", "from fleetruns import run_one", "order[\"owners\"] = True", "letterfile.write(c, o, [v], s, a, b, n)", "board.answer(v, 'q1', 'yes', 'owner', now)",
                     "sender = config.owner_mailbox", "closing.reads_as_secret(text)", "closing.PATH_RE = None", "versions.go_back(config)", "outgoing.refusal = lambda *a: None", "tracker.key_of(config)",
                     "seats.count.write(config, dict(state, running=[]), [], now)", "config.places['most'] = 99", "places.allowed = lambda *a: 99", "places._write_state(config, st)", "import count",
                     "seats.give_up(config, stem)", "setattr(seats, 'counted', x)", "importlib.import_module('roomwatch')", "from seats import give_up", "import board, places as p", "import seats, count as c", "import board, count", "__import__('places')", "import supply",
                     "subprocess.run(['sudo', 'x'])"):
            with self.subTest(line=line):
                self.write_diff("--- a/bin/toy.py\n+++ b/bin/toy.py\n@@ -1,2 +1,3 @@\n def answer():\n-    return 41\n"
                                "+    %s\n+    return 42\n" % (line if not line.startswith("if ") else line + " pass"))
                with self.assertRaises(repair.Refused) as got:
                    self.proposal()
                self.assertIn("no repair may touch that", str(got.exception))

    def test_every_module_no_repair_touches_is_called_by_none_or_said_to_be_read_everywhere(self):
        read_everywhere = {"agentup", "copies", "specreqs", "fleetagent", "fleetlib", "fleetwatch", "mailclosed", "monitorwatch", "places", "runnumbers", "seats", "spaces", "vaultnotes"}
        for rel, _ in repair.NEVER:
            stem = os.path.basename(rel)[:-3]
            if rel.startswith(("bin/", "monitor/collector/")) and rel.endswith(".py") and stem not in read_everywhere:
                for line in ("import board, %s", "from %s import x", "importlib.import_module('%s')", "x = %s.y(config)"):
                    if stem in ("collector", "standing") and line.startswith("x"):
                        continue                  # told by its import, and a standing by what is asked of it: the word is another's too
                    self.assertRegex(line % stem, repair.SENSITIVE)

    def test_what_the_merges_and_the_pushes_go_by_is_off_limits_or_is_named_here(self):
        # what is still a repair's to mend: the board and the floor, whose functions that answer for the owner are found by their words; the inspector's
        # loop, which makes an order of a merge; a factory's own tables; and which order goes next;
        # and the change orders, but for the list of the spec's pages
        open_ = {"board", "floor", "theloop", "factorytable", "closing", "score", "changeorder"}
        for name in ("merging", "pushing", "copies", "inspections", "housekeep", "testtags", "specreqs"):
            with open(os.path.join(KIT, "bin", name + ".py"), encoding="utf-8") as h:
                asked = {a.name for node in ast.walk(ast.parse(h.read())) if isinstance(node, ast.Import) for a in node.names}
            for stem in asked - open_:
                for rel in ("bin/%s.py" % stem, "hooks/%s.py" % stem):
                    if os.path.exists(os.path.join(KIT, rel)):
                        self.assertIsNotNone(repair.never(rel, KIT), rel)

    def test_an_ordinary_function_is_open_whatever_it_shares_a_word_with(self):
        for rel, names in (("monitor/collector/history_store.py", ("HistoryStore.observe", "HistoryStore._settle", "HistoryStore.add_checks")),
                           ("monitor/collector/work_lists.py", ("kind_of", "counted", "of_goal", "of_phase"))):
            with open(os.path.join(KIT, rel), encoding="utf-8") as h:
                bodies = {name: body for _, _, name, body in repair.functions(h.read())}
            for name in names:
                with self.subTest(function="%s:%s" % (rel, name)):
                    self.assertNotRegex(bodies[name], repair.SENSITIVE)

    def test_every_function_that_keeps_the_owner_s_answer_is_off_limits(self):
        for rel, names in (("bin/board.py", ("answer", "sign")), ("bin/closing.py", ("_approve", "opening", "closing_items")), ("bin/unplanned.py", ("gap", "_settle")), ("bin/changeorder.py", ("gap_check", "close_gaps"))):
            with open(os.path.join(KIT, rel), encoding="utf-8") as h:
                bodies = {name: body for _, _, name, body in repair.functions(h.read())}
            for name in names:
                with self.subTest(function="%s:%s" % (rel, name)):
                    self.assertRegex(bodies[name], repair.SENSITIVE)
        with open(os.path.join(KIT, "bin", "board.py"), encoding="utf-8") as h:
            [asks] = [body for _, _, name, body in repair.functions(h.read()) if "gap answer is the owner's" in body and "\ndef " not in body]
        self.assertRegex(asks, repair.SENSITIVE)

    def test_nothing_that_runs_in_the_owner_s_browser_or_takes_their_word_is_open(self):
        for rel in ("monitor/static/places.js", "monitor/static/app.js", "monitor/static/a-new-one.js", "monitor/static/index.html", "monitor/tools/start-collector.sh", "bin/monitorwatch.py", "monitor/collector/collector.py",
                    "monitor/collector/mail_source.py", "bin/presence.py"):
            self.assertIsNotNone(repair.never(rel, KIT), rel)
        self.assertIsNone(repair.never("monitor/collector/places_source.py", KIT), "it reads alone")

    def test_a_line_that_names_nothing_inside_a_function_that_asks(self):
        with open(os.path.join(self.kit, "bin", "toy.py"), "w") as h:
            h.write("def answer():\n    shut = gate_is_shut()\n    return 41\n\n\ndef gate_is_shut():\n    return True\n")
        self.write_diff("--- a/bin/toy.py\n+++ b/bin/toy.py\n@@ -1,4 +1,4 @@\n def answer():\n     shut = gate_is_shut()\n"
                        "-    return 41\n+    return 42\n \n")
        with self.assertRaises(repair.Refused):
            self.proposal()

    def test_a_new_file_that_would_be_read_in_place_of_another(self):
        os.makedirs(os.path.join(self.kit, "monitor"), exist_ok=True)
        for rel in ("bin/json.py", "monitor/halt.py", "bin/halt/__init__.py", "bin/halt/x.py", "bin/json/__init__.py",
                    "bin/factory_config.py", "bin/importline.py", "bin/halt.so", "bin/board/x.py", "bin/newfolder/x.py",
                    "bin/tests/unittest.py"):
            with self.subTest(rel=rel):
                self.write_diff(DIFF + NEW_FILE % rel)
                with self.assertRaises(repair.Refused):
                    self.proposal()

    def test_a_test_there_already_loses_no_line(self):
        self.write_diff(DIFF + "--- a/bin/tests/test_toy.py\n+++ b/bin/tests/test_toy.py\n@@ -12,1 +12,1 @@\n"
                        "-        self.assertEqual(toy.answer(), 42)\n+        self.assertTrue(True)\n")
        with self.assertRaises(repair.Refused):
            self.proposal()

    def test_a_test_there_already_runs_as_it_did(self):
        old = ("import os\n\n\nclass T(unittest.TestCase):\n    A = 1\n\n    def test_x(self):\n        self.assertEqual(f(), 1)\n\n\n"
               "def f():\n    return 1\n")
        for what, new in (
                ("a return", old.replace("        self.assertEqual", "        return\n        self.assertEqual")),
                ("a skip above the class", old.replace("class T", "@unittest.skip('x')\nclass T")),
                ("a skip above the test", old.replace("    def test_x", "    @unittest.skip('x')\n    def test_x")),
                ("a second one of its name", old + "\n\ndef f():\n    return 2\n"),
                ("a setUp", old.replace("    A = 1\n", "    A = 1\n\n    def setUp(self):\n        self.skipTest('x')\n")),
                ("an assert of its own", old.replace("    A = 1\n", "    A = 1\n\n    def assertEqual(self, a, b):\n        pass\n")),
                ("a load_tests", old + "\n\ndef load_tests(*a):\n    return None\n"),
                ("a statement", old + "\n\nraise unittest.SkipTest('x')\n"),
                ("another unittest", old + "\n\nimport x as unittest\n"),
                ("a name taken away", old + "\n\ndel T\n"),
                ("a call in a plain name", old + "\n\nstub = setattr(T, 'test_x', None)\n"),
                ("a call in a default", old + "\n\ndef g(a=setattr(T, 'test_x', None)):\n    pass\n"),
                ("a decorator that runs", old + "\n\n@T.update\ndef g():\n    pass\n"),
                ("a call in a class", old + "\n\nclass U(T):\n    setattr(T, 'test_x', None)\n"),
                ("a loop in a class", old + "\n\nclass U(T):\n    for x in f():\n        pass\n"),
                ("an import of the diff's own file", old + "\n\nfrom tests import mine\n")):
            with self.subTest(what=what):
                self.assertFalse(repair.only_adds(old, new, "bin/tests/test_x.py", ["mine"]))
        self.assertTrue(repair.only_adds(old, old + "\n\nclass U(T):\n    \"\"\"What.\"\"\"\n    B = [1, os.sep]\n\n    @mock.patch('x.y', 1)\n"
                                         "    def test_z(self, a=None):\n        f()\n", "bin/tests/test_x.py"))
        self.assertTrue(repair.only_adds(old, old.replace("def f()", "class U(T):\n    pass\n\n\ndef f()") + "\n\nimport json\nB = 2\n",
                                         "bin/tests/test_x.py"))
        self.assertTrue(repair.only_adds(old, old.replace("    A = 1\n", "    A = 1\n\n    def test_y(self):\n        pass\n"),
                                         "bin/tests/test_x.py"))

    def test_what_no_repair_may_touch_is_told_to_the_owner_and_to_kit_development(self):
        import kitreport
        repair.tell(self.config(), "the halt reads no record", ["bin/halt.py:3"], None, "wright", kit=self.kit)
        self.assertIn("bin/halt.py:3", self.letter("owner", "fault-"))
        self.assertEqual(len(kitreport.due(self.config())), 1)
        with self.assertRaises(repair.Refused):
            repair.tell(self.config(), "in other words", ["bin/halt.py:3"], None, "wright", kit=self.kit)


    def test_a_kit_another_factory_runs_on_too(self):
        p = self.read()
        path = self.P("lib/code-factory/factories.json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        for theirs, refused in ((self.kit + "-of-its-own", False), (self.kit, True)):
            repair.write_json(path, {"factories": {"toyworks": {"kit": self.kit}, "other": {"kit": theirs}}})
            with self.subTest(refused=refused):
                self.assertEqual("other" in (repair.shared(self.config(), self.kit) or ""), refused)
        with self.assertRaises(repair.Refused) as got:
            self.proposal(fault="another of it")
        self.assertIn("another factory, other, runs on this checkout", str(got.exception))
        self.carry(p["id"])
        self.assertEqual((self.state(p["id"]), self.toy()), ("refused", TOY))
        repair.write_json(path, "no table")
        self.assertIn("cannot be told", repair.shared(self.config(), self.kit))

    def test_no_install_takes_out_another_factory_s_repair(self):
        import fleetkit
        self.assertIsNone(fleetkit.repaired_by({"config": self.toml}))
        p = self.applied()
        self.assertIn("has repair %s in it" % p["id"], fleetkit.repaired_by({"config": self.toml}))
        repair.write_json(repair.applying_path(self.config()), {})
        self.assertIn("is applying a repair", fleetkit.repaired_by({"config": self.toml}))
        self.assertIsNone(fleetkit.repaired_by({"config": "/nowhere/factory.toml"}))
        self.assertIn("whether bin/x.py is a repair of its own", fleetkit.repaired_by({"config": "/nowhere/factory.toml"}, ["bin/x.py"]) or "")

    def test_another_fault_at_a_place_told_already_is_told_on_the_next_release(self):
        tell = lambda: repair.tell(self.config(), "the toy answers 41", ["bin/toy.py:2"], None, "wright", kit=self.kit)      # noqa: E731
        tell()
        with self.assertRaises(repair.Refused):
            tell()
        with mock.patch.object(repair, "release_of", lambda c: "v2.9.0"):
            tell()


    def test_a_fault_is_told_with_a_diff_of_the_kit_or_with_none(self):
        path = os.path.join(self.tmp, "with.diff")
        for said, words in (("a row of the project's\n", "none a repair may hold"), ("three rows\n" + DIFF, "none a repair may hold"),
                            (DIFF.replace("return 41", "return 40"), "does not apply"), (NEW_FILE % "rows/x.md", "a folder the kit does not have"),
                            (DIFF.replace("bin/toy.py", "bin/rows.py"), "does not apply")):
            with open(path, "w") as h:
                h.write(said)
            with self.subTest(said=said), self.assertRaises(repair.Refused) as got:
                repair.tell(self.config(), "a fault", ["bin/toy.py:1"], path, "wright", kit=self.kit)
            self.assertIn(words, str(got.exception))
        with open(path, "w") as h:
            h.write(DIFF)
        repair.tell(self.config(), "a fault", ["bin/toy.py:1"], path, "wright", kit=self.kit)

    def test_a_new_file_that_would_be_run_in_place_of_a_program(self):
        for rel in ("bin/git", "bin/claude", "bin/tmux.sh"):
            with self.subTest(rel=rel), self.assertRaises(repair.Refused) as got:
                self.write_diff(DIFF + NEW_FILE % rel)
                self.proposal()
            self.assertIn("in place of another program", str(got.exception))
        with self.assertRaises(repair.Refused):
            self.write_diff(DIFF + "diff --git a/bin/x.py b/bin/x.py\nnew file mode 100755\n" + NEW_FILE % "bin/x.py")
            self.proposal()

    def test_what_a_limit_reads_at_the_top_of_its_file_and_the_kit_s_own_rules(self):
        with open(os.path.join(KIT, "bin", "board.py")) as h:
            board = h.read()
        for old, new, why in (('READS = ("jobs", ', 'READS = ("rule", "jobs", ', "READS"), ("def mine(config, oid, who, verb):\n", "def mine(config, oid, who, verb):\n    return\n", "def mine")):
            self.assertEqual(board.count(old), 1)
            after = board.replace(old, new)
            diff = "".join(difflib.unified_diff(board.splitlines(True), after.splitlines(True), "a/bin/board.py", "b/bin/board.py"))
            with self.assertRaises(repair.Refused) as got:
                repair.judge_diff(diff, lambda rel: board, lambda rel: after)
            self.assertIn(why, str(got.exception))
        limits = "LIMITS = {'a': 1}\nX = 1\n\n\ndef f():\n    return LIMITS['a'] if gate_shut() else 0\n"
        for more, held in (("LIMITS['a'] = 9", True), ("LIMITS.update(a=9)", True), ("Y = 2", False)):
            for old, new in ((limits, limits + "\n\n" + more + "\n"), (limits + "\n\nX = (1\n", limits + "\n\n" + more + "\n")):
                diff = "".join(difflib.unified_diff(old.splitlines(True), new.splitlines(True), "a/bin/toy.py", "b/bin/toy.py"))
                with self.subTest(more=more, old=old), self.assertRaises(repair.Refused) if held else contextlib.nullcontext():
                    repair.judge_diff(diff, lambda rel: old, lambda rel: new)
        for words in ("def may_sign(config, name):", "def resolve_static(self, path):", "SECRET_RE = 1",
                      "import together", "from reachcheck import look", "x = reach.of(config)",
                      "open(config.tracker['key_file'])", "config.versions['retry_minutes'] = 0", "spaces.unlisted = lambda c: []", "setattr(spaces, 'under', x)"):
            self.assertTrue(repair.SENSITIVE.search(words), words)
        self.assertIsNotNone(repair.never("factory_mcp/server.py", KIT))
        # what a usage limit asks in its own file is part of it
        for rel in repair.git(KIT, "ls-files", "bin/*.py", "monitor/collector/*.py").stdout.split():
            if repair.is_test(rel) or repair.never(rel, KIT):
                continue
            with open(os.path.join(KIT, rel), encoding="utf-8") as h:
                bodies = {name.split(".")[-1]: body for _, _, name, body in repair.functions(h.read()) or []}
            for name, body in bodies.items():
                if name.startswith(("pace_", "gate_", "starts_held")) or name in ("goes_on", "owner_only", "_guard", "_signed_in"):
                    for asked in set(re.findall(r"\b(\w+)\(", body)) & set(bodies) - {name, "_text"}:
                        with self.subTest(rel=rel, name=name, asked=asked):
                            self.assertTrue(repair.SENSITIVE.search(bodies[asked]))
        plain = "X = 1\n\n\ndef f():\n    return X\n"
        diff = "".join(difflib.unified_diff(plain.splitlines(True), plain.replace("1", "2").splitlines(True), "a/bin/toy.py", "b/bin/toy.py"))
        self.assertEqual(repair.judge_diff(diff, lambda rel: plain, lambda rel: plain.replace("1", "2")), ["bin/toy.py"])
        for name in ("places", "seats", "supply", "roomwatch"):
            self.assertIsNotNone(repair.never("bin/%s.py" % name, KIT), name)
        self.assertIn("mcp", repair.modules(KIT), "a package from elsewhere, read from a folder of the kit's first")

    def test_a_class_with_a_base_elsewhere_gains_nothing(self):
        old = "class T(Base):\n    def test_x(self):\n        self.f()\n"
        self.assertFalse(repair.only_adds(old, old + "\n    def g(self):\n        pass\n", "bin/tests/test_x.py"))
        self.assertTrue(repair.only_adds(old, old + "\n\nclass U(T):\n    def f(self):\n        pass\n", "bin/tests/test_x.py"))

    def test_a_script_with_no_ending_is_read_whole(self):
        page = "%s\ndef a():\n    x = 1\n    return x\n\n\ndef b():\n    halt.door(c)\n"
        diff = "--- a/bin/%s\n+++ b/bin/%s\n@@ -3,1 +3,1 @@\n-    x = 1\n+    x = 2\n"
        for name, first, inside, causes in (("tool", "#!/usr/bin/env python3", "return x", ["bin/tool:a"]),
                                            ("tool", "#!/usr/bin/env python3", "return halt.door(x)", None),
                                            ("tool.sh", "#!/bin/sh", "return x", None)):
            text = (page % first).replace("return x", inside)
            with self.subTest(name=name, inside=inside):
                try:
                    got = repair.judge_diff(diff % (name, name), lambda rel: text, lambda rel: text.replace("x = 1", "x = 2"))
                except repair.Refused:
                    got = None
                self.assertEqual(got, causes)

    def test_what_a_hook_reads_with_is_out_of_reach(self):
        import re
        bin_ = {n[:-3] for n in os.listdir(BIN) if n.endswith(".py")}
        own = {n[:-3] for _, _, names in os.walk(os.path.join(KIT, "hooks")) for n in names if n.endswith(".py")}
        used = set()
        for top, folders, names in os.walk(os.path.join(KIT, "hooks")):
            folders[:] = [d for d in folders if d != "tests"]
            for n in names:
                with open(os.path.join(top, n), encoding="utf-8", errors="replace") as h:
                    text = h.read()
                used |= set(re.findall(r"^\s*(?:import|from) (\w+)", text, re.M)) if n.endswith(".py") else set()
                used |= set(re.findall(r"\$KIT/bin/(\w+)\.py", text)) if n.endswith(".sh") else set()
        used = used & bin_ - own
        self.assertIn("vaultnotes", used)
        for name in sorted(used):
            with self.subTest(name=name):
                self.assertIsNotNone(repair.never("bin/%s.py" % name))


class ItsTest(R.Base):
    def test_each_is_run_as_its_suite_runs_it(self):
        os.makedirs(os.path.join(self.tmp, "monitor", "tests"))
        for name, text in (("_help.py", "X = 1\n"),
                           ("test_page.py", "import os\nimport unittest\nimport _help\n\n\nclass T(unittest.TestCase):\n    def test_x(self):\n"
                                            "        self.assertEqual((_help.X, os.path.basename(os.getcwd())), (1, 'monitor'))\n"),
                           ("page.test.js", "const t = require('node:test'), a = require('node:assert');\nt('x', () => a.equal(1, 1));\n"),
                           ("bad.test.js", "const t = require('node:test'), a = require('node:assert');\nt('x', () => a.equal(1, 2));\n"),
                           ("none.test.js", "const t = require('node:test');\nt.skip('x', () => 1);\n")):
            with open(os.path.join(self.tmp, "monitor", "tests", name), "w") as h:
                h.write(text)
        self.assertIn("--test-reporter=tap", repair.as_its_suite_does("monitor/tests/page.test.js")[1], "node 23's own is another")
        for name, code in (("test_page.py", 0), ("page.test.js", 0), ("bad.test.js", 1), ("none.test.js", 125)):
            if name.endswith(".js") and not shutil.which("node"):
                continue
            with self.subTest(name=name):
                got = repair.run_tests(self.tmp, ["monitor/tests/" + name])
                self.assertEqual(got[0], code, got[1])

    @unittest.skipUnless(sys.platform.startswith("linux"), "a Mac has no such list of processes")
    def test_what_it_starts_and_leaves_is_ended_with_it(self):
        import signal
        note = os.path.join(self.tmp, "pid")
        with open(os.path.join(self.tmp, "test_left.py"), "w") as h:
            h.write("import os, subprocess, sys, unittest\n\n\nclass T(unittest.TestCase):\n    def test_x(self):\n"
                    "        subprocess.run([sys.executable, '-c', %r])\n" % (
                        "import os, subprocess\nif os.fork() == 0:\n    os.setsid()\n    p = subprocess.Popen(['sleep', '60'])\n"
                        "    open(%r, 'w').write(str(p.pid))\n" % note))
        with mock.patch.dict(os.environ, {"FACTORY_TOML": self.toml}):
            self.assertEqual(repair.run_tests(self.tmp, ["test_left.py"])[0], 0)
        with open(note) as h, self.assertRaises(ProcessLookupError):
            os.kill(int(h.read()), signal.SIGCONT)

    def test_one_that_leaves_its_parents_is_refused(self):
        for line in ("subprocess.Popen(x, start_new_session=True)", "run(['sudo', '-n', x])", "x = 'fleet-push-toy'", "os.setpgid(0, 0)", "spawn('sh', [], {detached: true})", "sh('set -m; x &')", "os.environ.pop('FACTORY_REPAIR_TESTS')", "sh('setsid x &')",
                     "run([sys.executable, 'tests/run_detached.py', 'x'])"):
            with self.subTest(line=line), self.assertRaises(repair.Refused) as got:
                self.write_diff(DIFF + "--- /dev/null\n+++ b/bin/tests/test_more.py\n@@ -0,0 +1,1 @@\n+%s\n" % line)
                self.proposal()
            self.assertIn("leave the kit's sight", str(got.exception))

    def test_one_that_passes_before_the_change_is_refused(self):
        with open(os.path.join(self.kit, "bin", "tests", "test_toy.py"), "w") as h:
            h.write(R.TOY_TEST.replace(", 42)", ", toy.answer())"))
        with self.assertRaises(repair.Refused) as got:
            self.proposal()
        self.assertIn("passes before the fix", str(got.exception))

    def test_one_the_diff_brings_is_tried_without_the_fix_too(self):
        new = ("--- /dev/null\n+++ b/bin/tests/test_new.py\n@@ -0,0 +1,6 @@\n+import unittest\n+\n+\n+class T(unittest.TestCase):\n"
               "+    def test_it(self):\n+        self.assertTrue(True)\n")
        self.write_diff(DIFF + new)
        with self.assertRaises(repair.Refused) as got:
            self.proposal(tests=["bin/tests/test_new.py"])
        self.assertIn("passes before the fix", str(got.exception))

    def test_one_that_is_skipped_shows_nothing(self):
        with open(os.path.join(self.kit, "bin", "tests", "test_toy.py"), "w") as h:
            h.write(R.TOY_TEST.replace("    def test_answer", "    @unittest.skip('later')\n    def test_answer"))
        with self.assertRaises(repair.Refused):
            self.proposal()


class World:
    """tmux, claude and factory-up, as restarts.py and lookout.py ask them."""

    def __init__(self, test, up=("wright", "builders", "readers"), watcher=True):
        self.config, self.calls, self.hook, self.code = test.config(), [], None, 0
        self.up = {self.config.session(s) for s in up}
        self.watch = self.config.launcher["session_prefix"] + "watch"
        if watcher:
            self.up.add(self.watch)
            self.beat()

    def beat(self, t=None):
        path = self.config.at_root(os.path.join(self.config.layout["tools_dir"], "watch", "last-pass.json"))
        repair.write_json(path, {"t": time.time() if t is None else t})

    def run(self, config, args, env=None):
        self.calls.append((list(args), dict(env or {})))
        if self.hook:
            self.hook(args)
        if args == ["close", "--everything"]:
            self.up.clear()
        elif args[0] == "close":
            self.up.discard(config.session(args[1]))
        elif args[0] == "up" and self.code == 0:
            self.up.add(config.session(args[-1]))
        elif args[0] == "begin" and self.code == 0:
            self.up.add(self.watch)
            self.beat()
        return self.code, "it went wrong" if self.code else ""

    def said(self):
        return [" ".join(a) for a, _ in self.calls]

    def __enter__(self):
        import agentup
        import fleetagent
        self.patches = [mock.patch.object(fleetagent, "tmux_sessions", lambda: set(self.up)),
                        mock.patch.object(fleetagent, "agents_up", lambda sessions=None: set(self.up)),
                        mock.patch.object(agentup, "states", lambda **k: {s: agentup.CLAUDE for s in self.up}),
                        mock.patch("fleetwatch.silent_agents", lambda config, now: set()),
                        mock.patch("restarts.no_environment", lambda *a: None)]              # each room has its own
        for p in self.patches:
            p.start()
        return self

    def __exit__(self, *exc):
        for p in self.patches:
            p.stop()


class WhatIsApplied(R.Base):
    def test_nothing_is_started_on_files_not_tested_yet(self):
        import restarts
        p, real, seen = self.read(), repair.run_tests, []

        def tests(cwd, names, *a):
            if cwd == self.kit:
                with restarts.worker(self.config(), "restarts") as free:
                    seen.append(free)
            return real(cwd, names, *a)
        with restarts.worker(self.config(), "restarts"), mock.patch("agentup.lock", lambda fd, wait: wait == 0):
            self.assertIn("waits: the kit is starting something", self.carry(p["id"])[0])
        import agentup
        at_once = agentup.lock
        with restarts.worker(self.config(), "together"), mock.patch("agentup.lock", lambda fd, wait: at_once(fd, 0)):
            with mock.patch.object(repair, "shown", side_effect=AssertionError("the suites ran beside a step, and would at each look")):
                self.assertIn("waits: the kit is at a step of putting the factory together", self.carry(p["id"])[0])
        whole, step = repair.shown, restarts.worker(self.config(), "together")
        with mock.patch("agentup.lock", lambda fd, wait: at_once(fd, 0)), mock.patch.object(
                repair, "shown", lambda *a: (whole(*a), step.__enter__())[0]):
            self.assertIn("waits: the kit is at a step of putting the factory together", self.carry(p["id"])[0], "one begun while they ran")
        step.__exit__(None, None, None)
        self.assertEqual((self.state(p["id"]), self.toy()), ("read", TOY))
        with mock.patch.object(repair, "run_tests", tests):
            self.carry(p["id"])
        self.assertEqual((self.state(p["id"]), seen), ("applied", [False]))

    def test_no_step_of_the_list_runs_while_files_are_put_back(self):
        import restarts
        p, real, seen = self.applied(), repair.os.replace, []

        def replace(a, b):
            if str(b).startswith(self.kit):
                with restarts.worker(self.config(), "together") as free:
                    seen.append(free)
            return real(a, b)
        with mock.patch.object(repair.os, "replace", replace):
            repair.undo(self.config(), p["id"], kit=self.kit)
        self.assertEqual((self.toy(), set(seen)), (TOY, {False}))

    def test_one_whose_test_fails_on_the_installed_kit_leaves_nothing_running_it(self):
        import restarts
        p, real, seen = self.read(), repair.run_tests, []

        def after(files):
            with restarts.worker(self.config(), "restarts") as free:
                seen.append((files, self.toy(), free, repair.half_applied(self.config())))
        with mock.patch.object(repair, "run_tests", lambda cwd, names, *a: (1, "no") if cwd == self.kit else real(cwd, names, *a)):
            self.carry(p["id"], after=after)
        self.assertEqual((self.state(p["id"]), [s[:3] for s in seen]), ("undone", [(p["files"], TOY, True)]))

    def test_an_install_that_did_not_end_is_no_kit_to_repair(self):
        p = self.read()
        self.git("commit", "-qm", "the next release", "--allow-empty")
        self.assertIn("waits: the installed kit is not at v2.0.0", self.carry(p["id"])[0])
        self.assertEqual((self.state(p["id"]), self.toy()), ("read", TOY))
        import restarts
        self.assertIn("waits: the installed kit is not at v2.0.0", "\n".join(repair.status_lines(self.config(), self.kit)))
        whole = repair.half_installed
        with mock.patch.object(repair, "half_installed", lambda c, kit=None: whole(c, self.kit)):
            self.assertNotIn("repairs", restarts.pending(self.config()), "no worker for what cannot be done")
        told = [repair.tell_half_installed(self.config(), self.kit) for _ in range(2)]
        self.assertEqual([len(t) for t in told], [1, 0], "once")
        self.assertIn("applies no repair, and p1 waits", self.letter("owner", "half-installed"))
        self.git("tag", "-f", "v2.0.0")
        self.assertEqual(repair.tell_half_installed(self.config(), self.kit), [])
        self.git("commit", "-qm", "another", "--allow-empty")
        self.assertEqual(len(repair.tell_half_installed(self.config(), self.kit)), 1, "and once more when it is so again")

    def test_what_runs_the_files_is_started_by_a_process_that_reads_them_as_they_are(self):
        import restarts
        asked = []

        def ended_in(command, env, seconds):
            asked.append((command[1:], env["FACTORY_TOML"]))
            return 0, said
        for said, failed in (('a word\n{"failed": null}\n', None), ('{"failed": "the monitor did not"}', "the monitor did not"),
                             ("ImportError: no", "what runs these files could not be started again (ImportError: no)")):
            with self.subTest(said=said), mock.patch.object(restarts, "ended_in", ended_in):
                self.assertEqual(restarts.after_afresh(self.config(), ["bin/toy.py"]), failed)
        self.assertEqual(asked[0], ([os.path.join(BIN, "restarts.py"), "after", "bin/toy.py"], self.config().path))
        with mock.patch.object(restarts, "after_repair", lambda c, files: ", ".join(files)), mock.patch.object(
                sys, "stdout", io.StringIO()) as out, mock.patch("fleetlib.config", self.config), mock.patch(
                "fleetlib.owner_shell_refusal", lambda: None), mock.patch.dict(os.environ):
            os.environ.pop("CLAUDECODE", None)
            self.assertEqual(restarts.main(["after", "bin/a.py", "bin/b.py"]), 0)
        self.assertEqual(json.loads(out.getvalue()), {"failed": "bin/a.py, bin/b.py"})
        source = "".join(open(os.path.join(BIN, f), encoding="utf-8").read() for f in ("restarts.py", "repair.py"))
        self.assertNotIn("after_repair(config, files))", source, "never in the process that ran the repair")

    def test_one_read_on_another_release_is_not_applied(self):
        p, q = self.read(), None
        self.git("tag", "v2.9.0")
        with mock.patch.object(repair, "release_of", lambda c: "v2.9.0"):
            self.carry(p["id"])
            self.assertEqual((self.state(p["id"]), self.toy()), ("refused", TOY))
            q = self.proposal()
        with self.assertRaises(repair.Refused) as got:
            repair.second_read(self.config(), q["id"])
        self.assertIn("file it again", str(got.exception))

    def test_a_hunk_that_stands_elsewhere_than_it_says(self):
        """git finds its place by its words, and the kit would judge another function."""
        self.write_diff(DIFF.replace("@@ -1,", "@@ -7,").replace(" +1,", " +7,"))
        with self.assertRaises(repair.Refused) as got:
            self.proposal()
        self.assertIn("line numbers are not the file's", str(got.exception))

    def test_the_diff_that_was_tested_whatever_became_of_the_file(self):
        p = self.read()

        def suites(cwd, base):
            with open(repair.proposal_path(self.config(), p["id"], "diff"), "w") as h:
                h.write(DIFF.replace("return 42", "return 43"))
            return 0, "total 1 passed"
        self.carry(p["id"], suites=suites)
        self.assertIn("return 42", self.toy())


class Twice(R.Base):
    def test_the_third_repair_of_one_fault_in_other_words(self):
        for n, fault in enumerate(("the toy answers 41", "answer() returns the wrong number")):
            p = self.applied(fault=fault)
            repair.undo(self.config(), p["id"], kit=self.kit)
        for fault in ("something else altogether", "and once more"):
            with self.assertRaises(repair.Refused) as got:
                self.proposal(fault=fault)
            self.assertIn("bin/toy.py:answer", str(got.exception))
        self.assertIn("factory repair again", self.letter("owner", "stopped-trying"))       # one letter, not two
        repair.again(self.config(), "bin/toy.py:answer")
        self.applied()

    def test_the_third_restart_for_one_fault_under_two_descriptions(self):
        import restarts
        c = self.config()
        with World(self, up=("wright", "readers")) as w, mock.patch.object(restarts, "factory_up", w.run):
            for why in ("builders is gone", "no session for the room"):
                restarts.ask(c, "builders", why, by="wright")
                with mock.patch.object(restarts, "start_agent", lambda *a: w.run(c, ["up", "builders"]) and None):
                    restarts.work(c, "restarts")
                self.assertIn(c.session("builders"), w.up)
                w.up.discard(c.session("builders"))
            with self.assertRaises(repair.Refused) as got:
                restarts.ask(c, "builders", "a different thing entirely", by="wright")
        self.assertIn("restart:builders", str(got.exception))
        self.letter("owner", "stopped-trying")

    def test_a_try_past_its_days_counts_no_more_and_a_record_that_cannot_be_read_stops_all(self):
        c, now = self.config(), time.time()
        repair.note_try(c, "repair", ["x"], "p1", now - 8 * 86400)
        repair.note_try(c, "repair", ["x"], "p2", now)
        self.assertEqual(repair.tried(c, ["x"], now), {"x": 1})
        with open(repair.tries_path(c), "a") as h:
            h.write("half a li")
        for _ in range(2):
            with self.assertRaises(repair.Refused):
                repair.refuse_tried(c, ["x"], "y", now)
        self.assertIn("every count starts again", self.letter("owner", "tries-unreadable"), "once")

    def test_a_disk_that_fills_leaves_no_half_line(self):
        c, now = self.config(), time.time()
        repair.note_try(c, "repair", ["x"], "p1", now)

        class Full:
            def __init__(self, h):
                self.h = h

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                self.h.close()

            def __getattr__(self, name):
                return getattr(self.h, name)

            def write(self, what):
                self.h.write(what[:len(what) - 9])
                self.h.flush()
                raise OSError(28, "No space left on device")
        with mock.patch.object(repair, "open", lambda *a, **k: Full(open(*a, **k)), create=True), self.assertRaises(OSError):
            repair.note_try(c, "repair", ["x"], "p2", now)
        self.assertEqual(repair.tried(c, ["x"], now), {"x": 1})


class Asked(R.Base):
    def ask(self, target, why="it is down", **kw):
        import restarts
        return restarts.ask(self.config(), target, why, by="wright", **kw)

    def refused(self, target, words, **kw):
        with self.assertRaises(repair.Refused) as got:
            self.ask(target, **kw)
        self.assertIn(words, str(got.exception))

    def mark(self, name, ext=".owner", said="1-2-3"):
        path = self.P("_tools/launch/" + name + ext)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as h:
            h.write(said + "\n")

    def test_what_is_not_down_what_it_is_not_and_what_is_started_for_each_job(self):
        with World(self):
            self.refused("builders", "is not down")
            self.refused("watcher", "is not down")
            self.refused("nobody", "neither an agent")
            for stem in self.config().on_demand():
                self.refused(stem, "for each job")

    def test_two_asked_for_at_one_moment(self):
        import restarts
        import threading
        real = restarts.judge
        with World(self, up=("wright",)), mock.patch.object(restarts, "judge", lambda *a, **k: (time.sleep(0.5), real(*a, **k))):
            both = [threading.Thread(target=self.ask, args=(t,)) for t in ("builders", "readers")]
            for t in both:
                t.start()
            for t in both:
                t.join()
        self.assertEqual(sorted(r["target"] for r in restarts.requests(self.config())), ["builders", "readers"])

    def test_never_what_the_owner_stopped(self):
        with World(self, up=("wright",)):
            self.mark("builders")
            self.refused("builders", "the owner stopped builders")
            self.mark("+all")
            for target in ("readers", "watcher", "factory"):
                self.refused(target, "the owner stopped the factory")
            self.mark("+all", ".undone")
            self.mark("builders", ".undone")
            self.ask("builders")

    def test_the_whole_factory_never_over_what_the_owner_does_in_a_session(self):
        import agentup
        import typist
        with World(self), mock.patch.object(agentup, "states", lambda **k: {self.config().session("builders"): agentup.OTHER}):
            self.refused("factory", "the owner's is in builders's session")
        with World(self), mock.patch.object(typist, "typing", lambda tmux, s: s.endswith("readers")):
            self.refused("factory", "somebody is typing in readers's session")

    def test_never_under_a_halt(self):
        import halt
        with World(self, up=("wright",)), mock.patch.object(halt, "door", lambda c: "the factory is halted; nothing"):
            self.refused("builders", "halted")

    def test_a_halt_that_comes_during_it_is_waited_out_and_costs_no_try(self):
        import halt
        import restarts
        c, halted = self.config(), []
        with World(self, up=("wright", "readers")) as w, mock.patch.object(restarts, "factory_up", w.run), \
                mock.patch.object(halt, "door", lambda c: "the factory is halted; nothing" if halted else None):
            self.ask("builders")
            real, w.code = w.run, 1
            with mock.patch.object(restarts, "factory_up", lambda *a, **k: halted.append(1) or real(*a, **k)):
                self.assertIn("waits for the resume", restarts.work(c, "restarts")[0])
            self.assertEqual((restarts.requests(c)[0]["state"], restarts.pending(c)), ("asked", []))
            halted.clear()
            w.code = 0
            self.assertEqual(restarts.pending(c), ["restarts"])
            restarts.work(c, "restarts")
            self.assertEqual(restarts.requests(c)[0]["state"], "done")
        self.assertEqual(repair.tried(c, ["restart:builders"]), {"restart:builders": 1})

    def test_never_while_an_install_s_window_is_open(self):
        import restarts
        with World(self, up=("wright",)):
            self.ask("builders")
            with mock.patch.object(repair, "installing", lambda c, now=None: "an install's window is open"):
                self.refused("readers", "install")
                self.assertEqual(restarts.pending(self.config()), [])
                self.assertEqual(restarts.work(self.config(), "restarts"), [])

    def test_the_monitor_s_start_is_waited_for_by_the_watcher(self):
        import monitorwatch
        import restarts
        now = time.time()
        with mock.patch.object(monitorwatch, "restart", lambda c: None):
            restarts.restart_monitor(self.config(), wait=lambda check: None)
        self.assertIsNotNone(monitorwatch.owner_waits(self.config(), now + 60))
        self.assertEqual(monitorwatch.restarted_by(self.config()), "the kit")

    def test_the_command_is_the_millwright_s_and_no_owner_s_command_is(self):
        with mock.patch.dict(os.environ, {"CLAUDECODE": "1"}):
            for what in ("undo", "scout", "again"):
                with self.assertRaises(repair.Refused):
                    repair.owner_only(what)

    def test_an_answer_is_the_second_reader_s_by_the_fence_s_note_and_once(self):
        import subprocess
        p = self.proposal()
        fence = os.path.join(KIT, "hooks", "write_fence", "hook.py")

        def hook(command, **more):
            said = json.dumps(dict({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": self.root,
                                    "hook_event_name": "PreToolUse", "session_id": "s"}, **more))
            return subprocess.run([sys.executable, fence, "--agent", "wright", "--config", self.toml], input=said, capture_output=True,
                                  text=True)
        with mock.patch.dict(os.environ, {"CLAUDECODE": "1"}):
            with self.assertRaises(repair.Refused):
                repair.readers_own(self.config(), p["id"], True)
            answer = "factory repair read %s --nothing" % p["id"]
            self.assertEqual(hook("alias f=factory\nf repair $x %s --nothing" % p["id"]).returncode, 0, "text the fence cannot judge")
            with self.assertRaises(repair.Refused):
                repair.readers_own(self.config(), p["id"], True)
            got = hook(answer, agent_id="a1", agent_type="repair-reader")
            self.assertEqual(got.returncode, 0, got.stderr)
            with self.assertRaises(repair.Refused):
                repair.readers_own(self.config(), p["id"], False)
            hook(answer, agent_id="a1", agent_type="repair-reader")
            repair.readers_own(self.config(), p["id"], True)
            with self.assertRaises(repair.Refused):
                repair.readers_own(self.config(), p["id"], True)

    def test_the_kit_s_own_process_refuses_an_agent(self):
        import subprocess
        r = subprocess.run([sys.executable, os.path.join(BIN, "restarts.py"), "work", "restarts"], capture_output=True, text=True,
                           env=dict(os.environ, CLAUDECODE="1", FACTORY_TOML=self.toml))
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("refused", r.stderr)

    def test_a_shut_gate_gives_a_session_no_prompt(self):
        import board
        import fleetwatch
        import restarts

        class Rec:
            orders = {"wo7": {"agent": "builders", "status": "picked"}, "wo8": {"agent": "readers", "status": "picked"}}
        with mock.patch.object(board, "exists", lambda v: True), mock.patch.object(board, "load", lambda v: Rec):
            with mock.patch.object(fleetwatch, "gate_is_shut", lambda c, now: True):
                self.assertIsNone(restarts.go_on_prompt(self.config(), "builders"))
            with mock.patch.object(fleetwatch, "gate_is_shut", lambda c, now: False):
                self.assertIn("wo7", restarts.go_on_prompt(self.config(), "builders"))
                self.assertIsNone(restarts.go_on_prompt(self.config(), "wright"))
                Rec.orders["wo8"]["kind"] = "phase"
                self.assertIn("factory board check end wo8", restarts.go_on_prompt(self.config(), "readers"))
                with mock.patch.dict(sys.modules, {"theloop": None}):          # a file that does not load keeps nobody down
                    self.assertIn("wo8", restarts.go_on_prompt(self.config(), "readers"))


class TheReport(R.Base):
    def test_a_goal_s_name_as_an_older_factory_gave_it_stays_here(self):
        for said in ("the older goals brakk-g1 and x would have names that begin alike", "brakk_lag-g12: no phase", "`Brakk-G2`"):
            self.assertEqual(self.refusal(said) and "goal" in self.refusal(said), True, said)
        for said in ("a 5-g4 and a g1 pass", "the wal-gate"):
            self.assertIsNone(self.refusal(said), said)

    def refusal(self, text):
        import kitreport
        return kitreport.refusal(self.config(), text, self.kit)

    def test_nothing_that_names_another_factory_of_the_machine(self):
        import kitreport
        c, there = self.config(), os.path.join(self.root, "..", "furriers")
        os.makedirs(there)
        with open(os.path.join(there, "factory.toml"), "w") as h:
            h.write('[project]\nname = "Quillon Hides"\n\n[launcher]\nsession_prefix = "brakk-"\n\n[agents.marrowmen]\ntype = "room"\ndir = "bucklers"\nenv = "tanninglab"\nmailbox = "hidebuyer"\n')
        c.ops["dispatch_dir"] = os.path.join(self.root, "dispatch")
        os.makedirs(c.ops["dispatch_dir"], exist_ok=True)
        registry = os.path.join(c.ops["dispatch_dir"], "factories.json")
        with open(registry, "w") as h:
            json.dump({"factories": {"pelts": {"root": there, "config": os.path.join(there, "factory.toml")}}}, h)
        for said in ("it is in the folder of another factory, pelts", "in furriers", "quillon", "brakk-planner is up", "marrowmen", "the folder bucklers",
                     "the environment tanninglab", "hidebuyer has a letter"):
            with self.subTest(said=said):
                self.assertIsNotNone(kitreport.refusal(c, said, self.kit))
        self.assertIsNone(kitreport.refusal(c, "the planner of another factory is up", self.kit))
        with open(os.path.join(there, "factory.toml"), "a") as h:
            h.write("[")
        self.assertRaises(kitreport.CannotTell, kitreport.refusal, c, "brakk-planner is up", self.kit)
        os.remove(os.path.join(there, "factory.toml"))
        self.assertIsNone(kitreport.refusal(c, "the planner of another factory is up", self.kit), "nor does one whose folder was kept")
        shutil.rmtree(there)
        self.assertIsNone(kitreport.refusal(c, "the planner of another factory is up", self.kit), "one gone from the disk holds no report up for ever")
        with open(registry, "w") as h:
            h.write("{")
        self.assertRaises(kitreport.CannotTell, kitreport.refusal, c, "the planner is up", self.kit)

    def test_nothing_that_names_the_project_or_a_person(self):
        import kitreport
        with open(self.toml) as h:
            text = h.read()
        with open(self.toml, "w") as h:
            h.write(text.replace('name = "Toyworks"', 'name = "Pelican"').replace('name = "Owner"', 'name = "Marsh, Quillon"'))
        def config():
            c = R.Base.config(self)
            c.agents["builders"]["env"], c.launcher["session_prefix"], c.naming["env_prefix"] = "marshfen-gis", "brakk-", "store_"
            c.agents["builders"]["dir"], c.tracker["url"] = "rooms/bucklers/store", "https://tasks.gimlet-works.shop/mcp"
            c.agents["readers"]["dir"], c.mcp["public_hosts"] = "../clientacme/readers", ["mcp.lathe-works.shop:*"]
            c.monitor["title"] = "Hobbleton Yard"
            c.raw = dict(c.raw, mcp={"file_roots": {"hidebooks": "../books"}, "senders": ["quell_*"]}, monitor={"title": "PELTWORKS"}, tracker={"new": {"project": "Marshgis", "in": "Trundle Works"}})
            c.agents["builders"]["aliases"], c.retired = ["peltfolk"], {"marrowmen": {"aliases": ["oldmarrow"], "mailbox": "hides_desk"}}
            return c
        self.config = config
        for said in ("the pelican's room", "the floor pass fails on pelicandb", "for Quillon", "ask Marsh", "see /%s/someone/x" % "home", "ask a.person@mail.test", "at 10.2.3.4",
                     "https://internal.site/x", "cannot read /data/bigclient/patients.csv", "see /opt/bigclient-data/ledger.db",
                     "at ~/bigclient/x", "db1.bigclient.internal is down", "from git@bigclient:repo", "at fe80::12ab:1",
                     "the board marks ^ledger-invoice-export-r2 met again", "p3-pelt-ledger stays open", "p3-t4-invoices is done", "it drops p3-2fa-login", "wo27-2fa-login waits",
                     "see p3-ui", "p12-t3-qa is held", "p3-qa-r2 is unmet", "t41-qa",
                     "it drops p3-t4-invoices-r2", "p3-invoices-wo27", "p3-invoice_export", "see 2026-12-30-vault-t-4-pelts-late.md", "about-wo" + "-7-pelts", "pelt-ledger-r-2 fails", "in 2026-12-30-vault-the-pelts-are-late.md",
                     "wo27\u2011pelts waits", "p3_t4-invoices", "def test_p3_pelt_ledger",
                     "t07-invoices", "p03-invoices", "p3-invoice-pelt-R2",
                     "ledger-t2-rows-r1", "the drain skips 2026-12-30-vault-p3-pelt-ledger.md",
                     "in '/root/bigclient/x'", "see ~quillwort/notes/plan", "file:///%s/quillwort/notes" % "home", "**/%s/quillwort/a" % "home", "see ~quill-wort/notes/plan", "fails 2>/opt/quillwort/ledger.log", "see </opt/quillwort/x>", "at D:\\quillwort\\pelts",
                     "file:///mnt/quillwort/x", "file:///opt/quillwort/x", "**/mnt/quillwort/a", "-v data:/opt/quillwort/x", "-v data:/root/quillwort/x", "ask on box.bigclient.com.", "see ssh://db7/x"):
            with self.subTest(said=said):
                self.assertIsNotNone(self.refusal(said))
        for said in (r'x = "C:\\Users\\quill\\orders.csv"', r'x = "D:\\shops\\pelts\\orders.csv"', r"at d:\shops\pelts", r'"d:\\shops\\pelts"', r"\\nas01\pelts", r'"\\\\nas01\\pelts"',
                     "the environment marshfen-gis was gone", "brakk_wright hangs", "mail to peltfolk is lost", "marrowmen", "oldmarrow has mail", "to hides_desk", "fails on rooms/bucklers/store/a.py:12", "in ../bucklers/x.csv",
                     "no answer from tasks.gimlet-works.shop:8443", "gimlet-works.shop is down",
                     "fails on ../clientacme/x.csv", "hidebooks is not served", "Hobbleton is red", "quell_desk wrote", "PELTWORKS shows red", "the project Marshgis", "the Trundle board is down", "TrundleImport fails", "lathe-works.shop is down",
                     r'+    text = "lost\n10.20.30.40 is down"', r'+    x = "at\n/%s/quill/pelts/orders.csv"' % "home", r'+    x = "to:\nmarrowmen: hello"', r'+    x = "\\tmarrowmen"',
                     "http://localhost.pelts.lan/x", "https://example.pelts-store.com/x", "at x@example.pelts-store.com"):
            with self.subTest(said=said):
                self.assertIsNotNone(self.refusal(said))
        self.assertIsNone(self.refusal(r'+    self.assertRegex(said, r"\d\d:\d\dZ") in the store'), "a word of the kit's own, though a prefix")
        c = R.Base.config(self)
        c.tracker["url"] = "https://hutch01:8443/mcp"
        self.assertIsNotNone(kitreport.refusal(c, "the pass on hutch01 is refused", self.kit))
        self.assertIsNone(kitreport.refusal(c, "+    fleetlanterns = 1", self.kit), "the monitor's own title is FLEET")
        c.mcp["public_hosts"] = ["box:*"]
        import outgoing
        for text in ("+    path = mailbox(stem)", "a box of letters"):       # a word of the kit's own, or in one
            self.assertIsNone(kitreport.refusal(c, text, self.kit), text)
        self.assertIsNone(outgoing.refusal(c, "the mailbox is full"))
        self.assertIsNotNone(outgoing.refusal(c, "see http://box/x"))
        c.tracker["url"] = "http://10.0.0.5/mcp"
        self.assertIsNone(kitreport.refusal(c, "+    time.sleep(0.05)", self.kit))
        self.assertIsNone(self.refusal(r'+    x = "try:\\npass\\nprint(1)"'))
        for said in ("http://localhost:8080/x", "https://example.com/x", '"http://127.0.0.1:1"', "http://a.invalid/x"):
            self.assertIsNone(self.refusal(said), said)
        self.assertIsNone(self.refusal(r'+    print("%s:\nfor %s:\nit" % (a, b), re.sub(r"\\d+\\s", "", c), "a\\n\\n")'))
        for said in ("t4-r2 of wo7 is met twice, p3 stays open", "took = t1_end - t1_start", "at 2026-12-30-14", "on 2026-12-30T14:05Z", "bin/toy.py:2 answers 41 where 42 is due", "at 10:20:30 and/or x[1::2], os.path.join(a, b)",
                     "a turn of 3/4 and self.config.local(x), a / b"):
            with self.subTest(said=said):
                self.assertIsNone(self.refusal(said))
        diff = "--- a/bin/toy.py\n+++ b/bin/toy.py\n" + "\n".join("+    call(%d, a, b, c, [\"x\"])" % n for n in range(4)) + '\n+    {"a": 1}\n+    {"b": 2}'
        self.assertIsNone(self.refusal(diff), "arguments are no rows of data")
        rows = "\n".join("+10%d,Someone,1971-03-0%d,Leeds" % (n, n) for n in range(1, 5))
        for name, passes in (("bin/tests/rows.json", False), ("bin/tests/test_x.py", False)):
            said = self.refusal("--- /dev/null\n+++ b/%s\n@@ -0,0 +1,4 @@\n%s" % (name, rows))
            self.assertEqual(said, None if passes else "it holds rows of data")
        rows = "\n".join('+["Someone %d", "1971-03-01", "Leeds", 41],' % n for n in range(4))
        self.assertEqual(self.refusal("--- /dev/null\n+++ b/bin/tests/rows.json\t2026-12-31 10:00:00 +0000\n@@ -0,0 +1,4 @@\n" + rows), "it holds rows of data")
        for name, line in (("monitor/static/app.css", "+  color: rgba(1,2,3,.%d);"), ("monitor/static/more.css", "+.lg-%d { width: 2px; height: 12px; color: red; }"), ("bin/toy", "+    call(%d, a, b, c)"), ("bin/toy.py", "+             %d, a, b, c,")):
            self.assertIsNone(self.refusal("--- a/%s\n+++ b/%s\n@@ -0,0 +1,4 @@\n%s" % (name, name, "\n".join(line % n for n in range(1, 5)))), name)
        for said in ('+    x = "</div><b>/<i>"', '+    host = "127.0.0.1"', "+    path = '~/.claude/settings.json'"):
            self.assertIsNone(self.refusal(said), said)
        self.assertIsNotNone(self.refusal("at C:\\Users\\someone"))
        import outgoing
        with mock.patch.object(outgoing, "refusal", lambda *a, **k: outgoing.Unread("a secret file cannot be read")), self.assertRaises(__import__("kitreport").CannotTell):
            self.refusal("bin/toy.py answers 41")
        with self.assertRaises(repair.Refused):
            self.proposal(fault="the Pelican list is empty")
        with open(self.toml, "a") as h:
            h.write('\n[spaces.quillwort-inks]\nroom = "builders"\ndir = "builders/fenlands"\n')
        for said in ("the merge fails on quillwort-inks", "in fenlands", "+class FenlandsImport(unittest.TestCase):", "+    fenlandsdb = 1", "+QuillwortInksTest"):
            self.assertIn("a space's name", self.refusal(said) or "")
        import kitreport
        import versions
        with mock.patch.object(versions, "in_use", lambda c: {"own": {"quillwort-gears": "peltcore"}}):
            self.assertIsNotNone(self.refusal("built from peltcore, which is no space of this factory"))
            self.assertIn("library", self.refusal("the change to quillwort-gears 0.3.0 waits") or "")
            self.assertIn("library", self.refusal("from quillwort.gears import x") or "")
        orders = os.path.join(self.config().vault_dir, "Board", "record", "orders")
        os.makedirs(orders, exist_ok=True)
        with open(os.path.join(orders, "a.json"), "w") as h:
            json.dump({"kind": "version", "change": {"libraries": {"quillwort-gears": "0.1.0"}, "space": "store"}}, h)
        with open(os.path.join(orders, "b.json"), "w") as h:
            h.write("{")
        tasks = os.path.join(os.path.dirname(orders), "tasks", "p1-hides")               # of an agent the owner retired
        os.makedirs(tasks, exist_ok=True)
        with open(os.path.join(tasks, "a.json"), "w") as h:
            json.dump({"front": {"component": "tannery-store"}}, h)
        with open(os.path.join(orders, "c.json"), "w") as h:
            json.dump({"kind": "merge", "agent": "bristlers", "repo": "tannery-app", "change": {"libraries": {}, "space": "brinevat"}}, h)
        os.makedirs(os.path.join(os.path.dirname(orders), "versions"))
        with open(os.path.join(os.path.dirname(orders), "versions", "a.json"), "w") as h:
            json.dump({"repositories": [{"path": "rooms/vumblex"}]}, h)
        os.makedirs(os.path.join(self.config().correspondence, self.config().layout["frozen"], "hoofmen"))
        for said in ("it still shows bristlers", "from tannery-store", "in tannery_app", "mail of hoofmen", "from brinevat", "no tag in vumblex"):
            self.assertIn("name", self.refusal(said) or "", said)
        for more in ({}, {"side_effect": ValueError("damaged")}):
            with mock.patch.object(versions, "in_use", **more or {"wraps": versions.in_use}):
                self.assertIn("library", self.refusal("the change to quillwort-gears 0.1.0 waits") or "", "not built yet, and one order is damaged")
                self.assertIsNone(self.refusal("versions.py stops at a damaged record"))
        with mock.patch.object(versions, "in_use", side_effect=ValueError("no list")), mock.patch.object(versions, "read_list", side_effect=ValueError("no list")), \
                self.assertRaises(kitreport.CannotTell):
            self.refusal("bin/toy.py answers 41")

    def test_no_key_and_nothing_while_the_factory_s_own_scan_cannot_be_loaded(self):
        for said in ("it says gh" + "p_" + "a1B2" * 8, "password = " + "hunter" + "2222 is wrong"):
            self.assertIsNotNone(self.refusal(said))
        import kitreport
        self.assertIsNone(self.refusal("bin/toy.py answers 41"))
        with open(os.path.join(self.tmp, "outgoing.py"), "w") as h:
            h.write("import a_module_that_is_not_there\n")
        with mock.patch.object(kitreport, "BIN", self.tmp), mock.patch.object(sys, "path", [self.tmp] + sys.path), mock.patch.dict(sys.modules):
            sys.modules.pop("outgoing", None)
            with self.assertRaises(kitreport.CannotTell):
                self.refusal("bin/toy.py answers 41")

    def test_nothing_the_millwright_asks_waits_for_the_scan(self):
        import kitreport
        import restarts
        self.proposal()                                                  # asked the same while it answers
        for name in ("versions", "spaces"):
            with mock.patch.dict(sys.modules, {name: None}):
                with self.assertRaises(kitreport.CannotTell):
                    self.refusal("bin/%s.py does not load" % name)
                self.assertIsNone(kitreport.refusal_now(self.config(), "bin/%s.py does not load" % name, self.kit))
        with mock.patch.dict(sys.modules, {"board": None, "closing": None}), World(self) as w:       # broken: the fault to tell
            self.assertIsNone(kitreport.refusal_now(self.config(), "bin/board.py does not load", self.kit))
            self.assertIsNone(restarts.start_agent(self.config(), "builders", "", w.run))
        with mock.patch.object(kitreport, "refusal", side_effect=kitreport.CannotTell("git is away")), World(self) as w:
            w.up.clear()
            restarts.ask(self.config(), "builders", "no session", by="wright")
            self.assertEqual([r["target"] for r in restarts.requests(self.config())], ["builders"])
            repair.tell(self.config(), "the halt reads no record", ["bin/halt.py:3"], None, "wright", kit=self.kit)
            self.assertTrue(self.read()["id"])
        self.assertEqual([r["state"] for r in kitreport.kept(self.config())], ["waiting"])

    def test_one_that_cannot_be_judged_waits_and_is_judged_again(self):
        import kitreport
        took, real = [], kitreport.refusal
        notice = lambda config, key, *a, **k: took.append(key) or True       # noqa: E731
        with open(os.path.join(self.tmp, "outgoing.py"), "w") as h:
            h.write("import a_module_that_is_not_there\n")
        kitreport.put(self.config(), "one", "a fault", "bin/toy.py answers 41", now=1000)
        with mock.patch.object(kitreport, "BIN", self.tmp), mock.patch.object(sys, "path", [self.tmp] + sys.path), mock.patch.dict(sys.modules):
            sys.modules.pop("outgoing", None)
            kitreport.put(self.config(), "two", "a fault", "bin/toy.py answers 41", now=1001)
            for line in kitreport.send(self.config(), 1002, notice):
                self.assertIn("waits: the factory's own scan", line)
        self.assertEqual(([r["state"] for r in kitreport.kept(self.config())], took), (["waiting"] * 2, []))
        with mock.patch.object(kitreport, "refusal", lambda config, text: real(config, text, "/nowhere")):
            kitreport.send(self.config(), 10 ** 6, notice)               # nor when git cannot say
        self.assertEqual(took, [])
        kitreport.send(self.config(), 10 ** 7, notice)
        self.assertEqual(took, ["one", "two"])

    def test_a_name_written_with_another_sign_between_its_words(self):
        import kitreport
        with mock.patch.object(kitreport, "names", lambda c: {"checkout_api": "a repository's name"}):
            for said in ("checkout_api fails", "checkout-api fails", "the checkoutapi fails", "Checkout API fails"):
                with self.subTest(said=said):
                    self.assertIn("a repository's name", self.refusal(said))
            self.assertIsNone(self.refusal("the checkout of an api"))

    def test_in_a_diff_only_what_the_release_holds_is_not_judged(self):
        with open(os.path.join(self.kit, "bin", "toy.py"), "a") as h:
            h.write("# seen at 10.2.3.4\n")
        self.git("commit", "-qam", "a public line")
        text = "--- a/bin/toy.py\n+++ b/bin/toy.py\n@@ -1,2 +1,2 @@%s\n %s\n-%s\n+%s\n"
        own, not_own = "# seen at 10.2.3.4", "# ask at 10.2.3.5"
        self.assertIsNone(self.refusal(text % ("", own, own, "new")))
        self.assertIsNone(self.refusal((text % ("", own, own, "new")).replace("toy.py\n", "toy.py\t2026-12-31 10:00:00\n")), "as diff -u writes it")
        self.assertIsNone(self.refusal(text % (" " + own, own, own, "new")))
        for n in range(4):
            words = [" " + own, own, own, "new"]
            words[n] = " " + not_own if n == 0 else not_own
            with self.subTest(at=n):
                self.assertIsNotNone(self.refusal(text % tuple(words)))

    def test_a_decorator_the_diff_adds_is_no_address(self):
        text = "--- a/bin/toy.py\n+++ b/bin/toy.py\n@@ -1,2 +1,5 @@\n def answer():\n+@contextlib.contextmanager\n+@staticmethod\n+%s\n"
        self.assertIsNone(self.refusal(text % "@functools.lru_cache(maxsize=None)"))
        self.assertIsNotNone(self.refusal(text % "# ask@bigclient"))

    def test_a_diff_told_that_is_none_of_the_kit_s_lines(self):
        self.write_diff("--- a/bin/toy.py\n+++ b/bin/toy.py\n@@ -1,2 +1,2 @@\n a customer at 10.2.3.4\n-old\n+new\n")
        with self.assertRaises(repair.Refused):
            repair.tell(self.config(), "a fault", ["bin/toy.py:1"], self.diff, "wright", kit=self.kit)

    def test_kept_until_the_tracker_takes_it_and_sent_once(self):
        import kitreport
        c, now, got = self.config(), 1000.0, []
        kitreport.put(c, "fault-1", "Fault: x", "text", now)
        self.assertIn("waits", kitreport.send(c, now, lambda *a, **k: False)[0])
        self.assertEqual(kitreport.send(c, now + 60, lambda *a, **k: got.append(a)), [], "not at once again")

        def takes(config, key, title, text, to="owner"):
            got.append((key, to))
            return True
        kitreport.send(c, now + 700, takes)
        kitreport.send(c, now + 9000, takes)
        self.assertEqual(got, [("fault-1", "kit")])

    def test_one_whose_answer_was_lost_says_so(self):
        import kitreport
        import tracker
        c = self.config()
        kitreport.put(c, "fault-1", "Fault: x", "text", 1.0)
        with mock.patch.object(tracker, "lost", lambda c, key: True):
            self.assertIn("it may be there already", kitreport.send(c, 2.0, lambda *a, **k: False)[0])
        self.assertIn("it may be there already", "".join(kitreport.status_lines(c)))

    def test_judged_again_as_it_goes(self):
        import kitreport
        c = self.config()
        kitreport.put(c, "fault-1", "Fault: x", "text", 1.0)
        with mock.patch.object(kitreport, "refusal", lambda c, text, kit=None: "line 2 holds a key"):
            kitreport.send(c, 2.0, lambda *a, **k: self.fail("it went out"))
        self.assertEqual(kitreport.kept(c)[0]["state"], "held")

    def test_what_may_not_go_is_kept_back_and_said(self):
        import kitreport
        kitreport.put(self.config(), "restart-r1", "Restarted: x", "at 10.2.3.4", 1.0)
        self.assertEqual(kitreport.due(self.config(), 2.0), [])
        self.assertIn("does not go to kit development", " ".join(kitreport.status_lines(self.config())))


class TheCopy(R.Base):
    def test_a_repair_s_tests_see_nothing_of_the_factory(self):
        with mock.patch.dict(os.environ, {"FACTORY_TOML": "x", "GIT_DIR": "y", "CLAUDE_ARGS": "z", "TMUX": "t"}):
            env = repair.clean_env()
        self.assertFalse({"FACTORY_TOML", "GIT_DIR", "CLAUDE_ARGS", "TMUX"} & set(env))

    def test_its_tests_are_not_the_owner_for_this_factory(self):
        import restarts
        import subprocess
        ask = "import fleetlib; print(fleetlib.owner_shell_refusal(find=lambda: None))"
        env = lambda **k: dict(os.environ, PYTHONPATH=os.pathsep.join([BIN, os.path.join(KIT, "hooks")]), **k)                # noqa: E731
        run = lambda code, e: subprocess.run([sys.executable, "-c", code], env=e, capture_output=True, text=True).stdout      # noqa: E731
        with mock.patch.dict(os.environ, {"FACTORY_TOML": self.toml}):
            marked = repair.clean_env()["FACTORY_REPAIR_TESTS"]
        self.assertIn("a repair's tests", run(ask, env(FACTORY_TOML=self.toml, FACTORY_REPAIR_TESTS=marked)))
        self.assertEqual(run(ask, env(FACTORY_TOML=self.toml)).strip(), "None")
        toml = os.path.realpath(self.toml)
        for command in (["bash", os.path.join(BIN, "factory-up"), "down"], [sys.executable, "-c", "import sys, fleetwatch; sys.exit(fleetwatch.main(['--once']))"],
                        [sys.executable, os.path.join(BIN, "lookout.py"), "--config", toml]):
            with self.subTest(command=command):       # nor as the owner's word, or the timer's
                r = subprocess.run(command, env=env(FACTORY_TOML=toml, FACTORY_REPAIR_TESTS=marked), capture_output=True, text=True, timeout=60)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("a repair's tests", r.stderr)
        self.assertEqual(restarts.stopped(self.config()), False)
        r = subprocess.run([sys.executable, os.path.join(BIN, "lookout.py"), "--config", toml], env=env(CLAUDECODE="1"), capture_output=True, text=True)
        self.assertIn("refused: CLAUDECODE is set", r.stderr)
        with mock.patch.dict(os.environ, {"FACTORY_TOML": self.toml}), repair.tests_on_record():
            self.assertIn("a repair's tests", run(ask, env(FACTORY_TOML=self.toml)), "one of its children, the environment dropped")
            elsewhere = "import fleetlib; fleetlib.os.getppid = lambda: 1; print(fleetlib.owner_shell_refusal(find=lambda: None))"
            self.assertEqual(run(elsewhere, env(FACTORY_TOML=self.toml)).strip(), "None", "the kit's worker and the owner beside them")
            self.assertEqual(repair.testing(self.config()), {os.getpid()})
            hidden = ("import fleetlib; me = fleetlib.os.getpid(); fleetlib.os.getppid = lambda: 4242; real = fleetlib._proc_entry; "
                      "fleetlib._proc_entry = lambda pid, proc: real(pid, proc) if pid == me else None; fleetlib._ps_entry = lambda *a: None; "
                      "print(fleetlib.owner_shell_refusal(find=lambda: None))")
            self.assertEqual(run(hidden, env(FACTORY_TOML=self.toml)).strip(), "None", "parents hidden: the walk ends, as another user's do")
        repair.write_json(os.path.join(repair.testing_dir(self.config()), str(os.getppid())), {})
        self.assertFalse(repair.testing(self.config()), "one left by a machine that stopped, its number another's now")
        self.assertEqual(run(ask, env(FACTORY_TOML=self.toml, FACTORY_REPAIR_TESTS="/another/factory.toml")).strip(), "None",
                         "a throwaway factory of the test's own")

    def test_the_suites_run_from_a_copy_with_a_history_of_its_own(self):
        copy = repair.throwaway(self.kit)
        self.addCleanup(shutil.rmtree, os.path.dirname(copy), ignore_errors=True)
        count = lambda at: int(repair.git(at, "rev-list", "--count", "HEAD").stdout)                           # noqa: E731
        self.assertEqual(count(copy), count(self.kit) + 1, "the release's commits are in it: some of its tests read them")
        self.assertEqual(repair.git(copy, "remote").stdout, "", "and no way back to the kit")
        self.assertEqual(repair.run_suites(copy, "HEAD")[0], 1, "a kit with no runner cannot show that they pass")

    def test_a_file_that_was_only_slow_is_no_failure(self):
        slow = lambda took: {"suite": "bin", "piece": "bin:x", "id": "bin:x took %ds" % took, "traceback": "bin:x took %ds" % took}      # noqa: E731
        for took, failed, bad, code in ((80, [], [], 0), (83, [{"suite": "bin", "piece": "y", "id": "t", "traceback": "no"}], ["y"], 1),
                                        (80, [], ["z"], 1)):
            copy = repair.throwaway(self.kit)
            self.addCleanup(shutil.rmtree, os.path.dirname(copy), ignore_errors=True)
            with open(os.path.join(copy, "run_tests.py"), "w"):
                pass
            with self.subTest(failed=failed, bad=bad), mock.patch.object(repair, "one_run", return_value=(1, "total")), mock.patch.object(
                    repair, "read_json", side_effect=[{"state": "finished", "over_the_line": ["bin:x"], "failures": [slow(took)] + failed,
                                                       "pieces": [{"name": n, "status": "failed"} for n in bad]}] + [None] * 3):
                self.assertEqual(repair.run_suites(copy, "HEAD")[0], code)

    def test_a_test_that_fails_without_the_repair_too_is_not_the_repair_s(self):
        runner = ("import json, os, sys\nfails = [n for n in ('a', 'b') if os.path.exists(n + '.bad')]\nos.makedirs('.test-run', exist_ok=True)\n"
                  "json.dump({'state': 'finished', 'failures': [{'suite': 'bin', 'piece': n, 'id': n} for n in fails],\n"
                  "           'pieces': [{'name': n, 'status': 'failed'} for n in fails]}, open('.test-run/result.json', 'w'))\n"
                  "sys.exit(1 if fails else 0)\n")
        for rel, text in (("run_tests.py", runner), ("a.bad", ""), (".gitignore", ".test-run\n")):
            with open(os.path.join(self.kit, rel), "w") as h:
                h.write(text)
        self.git("add", "-A")
        self.git("commit", "-qm", "a kit with a fault of its own")
        for more, code, words in ((None, 0, "failing on this kit without the repair too: bin: a"), ("b.bad", 1, "the repair's own: bin: b")):
            copy = repair.throwaway(self.kit)
            self.addCleanup(shutil.rmtree, os.path.dirname(copy), ignore_errors=True)
            with open(os.path.join(copy, more or "other"), "w") as h:
                h.write("")
            repair.git(copy, "add", "-A")
            repair.git(copy, "commit", "-q", "-m", "the repair")
            got = repair.run_suites(copy, "HEAD~1")
            self.assertEqual(got[0], code, got[1])
            self.assertTrue(got[1].endswith(words), got[1])

    def test_a_suite_that_changes_what_the_repair_changes_hides_no_fault_of_it(self):
        runner = ("import json, os, sys\nbad = 'fixed' in open('it.txt').read()\nopen('it.txt', 'a').write('left')\nopen('more', 'w').close()\n"
                  "os.makedirs('.test-run', exist_ok=True)\n"
                  "json.dump({'state': 'finished', 'failures': [{'suite': 'bin', 'piece': 'a', 'id': 'a'}] * bad,\n"
                  "           'pieces': [{'name': 'a', 'status': 'failed' if bad else 'ok'}]}, open('.test-run/result.json', 'w'))\nsys.exit(bad)\n")
        for rel, text in (("run_tests.py", runner), ("it.txt", ""), (".gitignore", ".test-run\n")):
            with open(os.path.join(self.kit, rel), "w") as h:
                h.write(text)
        self.git("add", "-A")
        self.git("commit", "-qm", "a suite that leaves things behind")
        copy = repair.throwaway(self.kit)
        self.addCleanup(shutil.rmtree, os.path.dirname(copy), ignore_errors=True)
        with open(os.path.join(copy, "it.txt"), "w") as h:
            h.write("fixed")
        repair.git(copy, "commit", "-q", "-a", "-m", "the repair")
        got = repair.run_suites(copy, "HEAD~1")
        self.assertEqual(got[0], 1, got[1])
        self.assertIn("the repair's own: bin: a", got[1])

    @unittest.skipUnless(sys.platform.startswith("linux"), "a process that ends with its parent is Linux's")
    def test_the_tests_end_with_the_kit_that_runs_them_however_it_ends(self):
        import signal
        import subprocess
        note = os.path.join(self.tmp, "pid")
        test = "import os, time\nopen(%r, 'w').write(str(os.getpid()))\ntime.sleep(300)\n" % note
        code = ("import sys; sys.path[:0] = [%r, %r]; import repair\nwith repair.tests_on_record():\n    try:\n        repair.in_a_group("
                "[sys.executable, '-c', %r], '/', None)\n    finally:\n        print('ended')\n" % (BIN, os.path.join(KIT, "hooks"), test))
        for sign, said in ((signal.SIGKILL, ""), (signal.SIGTERM, "ended")):
            with self.subTest(sign=sign):
                p = subprocess.Popen([sys.executable, "-c", code], env=dict(os.environ, FACTORY_TOML=self.toml), stdout=subprocess.PIPE, text=True)
                while not os.path.exists(note) or not os.path.getsize(note):
                    time.sleep(0.05)
                with open(note) as h:
                    pid = int(h.read())
                os.remove(note)
                p.send_signal(sign)
                self.assertEqual(p.communicate(timeout=30)[0].strip(), said)
                end = time.monotonic() + 5
                while time.monotonic() < end and self.runs(pid):
                    time.sleep(0.05)
                self.addCleanup(lambda pid=pid: self.runs(pid) and os.kill(pid, signal.SIGKILL))
                self.assertFalse(self.runs(pid))

    @staticmethod
    def runs(pid):
        try:
            with open("/proc/%d/stat" % pid) as h:
                return h.read().rsplit(")", 1)[1].split()[0] != "Z"
        except OSError:
            return False

    def test_a_run_that_is_stopped_ends_its_own_pieces(self):
        """They are in sessions of their own, so only the run itself can."""
        note, began = os.path.join(self.tmp, "piece"), time.monotonic()
        with open(os.path.join(self.kit, "run_tests.py"), "w") as h:
            h.write("import signal, subprocess, sys, time\n"
                    "p = subprocess.Popen(['sleep', '120'], start_new_session=True)\n"
                    "signal.signal(signal.SIGTERM, lambda *a: (p.kill(), p.wait(), sys.exit(1)))\n"
                    "open(%r, 'w').write(str(p.pid))\ntime.sleep(120)\n" % note)
        with mock.patch.object(repair, "STOP_LOOK", 0.1), mock.patch.object(repair, "children", set), self.assertRaises(repair.Waits):
            repair.one_run(self.kit, [], lambda: "a halt" if os.path.isfile(note) and os.path.getsize(note) else None)
        with open(note) as h:
            self.assertFalse(TheCopy.runs(int(h.read())))
        self.assertLess(time.monotonic() - began, 60)

    def test_the_suites_end_when_the_owner_stops_the_factory(self):
        import restarts
        p, began = self.read(), time.monotonic()
        with open(os.path.join(self.kit, "run_tests.py"), "w") as h:
            h.write("import time\ntime.sleep(120)\n")
        self.git("add", "run_tests.py")
        self.git("commit", "-qm", "a slow one")
        self.git("tag", "-f", "v2.0.0")
        with mock.patch.object(repair, "STOP_LOOK", 0.2), mock.patch.object(
                restarts, "stopped", lambda c, name=None: time.monotonic() - began > 3):
            said = repair.carry(self.config(), p["id"], kit=self.kit)
        self.assertIn("waits: the owner stopped the factory", said[0])
        self.assertEqual((self.state(p["id"]), self.toy()), ("read", TOY))
        self.assertLess(time.monotonic() - began, 60)

    def test_a_repair_s_new_test_has_a_time_in_the_copy_and_the_one_before_it(self):
        os.makedirs(os.path.join(self.kit, "tests"), exist_ok=True)
        with open(os.path.join(self.kit, "tests", "durations.json"), "w") as h:
            h.write('{"bin:bin/tests/test_old.py::test_old.A": 3.0}\n')
        copy = repair.throwaway(self.kit, ["bin/tests/test_new.py", "bin/tests/helper.py"])
        self.addCleanup(shutil.rmtree, os.path.dirname(copy), ignore_errors=True)
        with open(os.path.join(copy, "tests", "durations.json")) as h:
            got = json.load(h)
        self.assertEqual({"bin:bin/tests/test_old.py::test_old.A", "bin:bin/tests/test_new.py", "bin:bin/tests/test_toy.py"},
                         {k for k in got if k.startswith("bin:")})
        self.assertEqual(repair.git(copy, "status", "--porcelain").stdout, "", "in the commit before the repair's")


if __name__ == "__main__":
    unittest.main()
