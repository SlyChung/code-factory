#!/usr/bin/env python3
"""The review of SlyChung/code-factory#37 (v18.4), items 1 to 3, each probe as the review ran it.

  1  a request that runs unasked (by standing approval, or by a rerun window) carries no `check:` and no
     `kind: reinstall`: `standing.never` says so for both routes. A request by template takes a fixed set of fields
     (what names the work, `template`, the `value.*` lines, `after`, `refiles`, `notify`, `output`); any other is
     refused at filing, by name. An ordinary reinstall request still reaches the owner as today.
  2  a path value never begins with `-`: refused at filing, with the reason. The review's probe, a template
     `find {{b1}} -name x` filed with `value.b1: -delete`, deletes nothing.
  3  the preflight refuses only what cannot run: a relative path is resolved against the request's folder; a name is
     judged only where nothing earlier in the block could have provided it, and never inside a test for its presence.

    python3 -m unittest discover -s bin/tests -p 'test_review_37.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_fleetruns as T  # noqa: E402
import test_v18_4_rerun as R  # noqa: E402
import test_v18_4_standing as S  # noqa: E402


class UnaskedCarriesNoCheck(S.Standing):
    """Item 1, by standing approval."""

    def test_a_template_request_with_kind_reinstall_and_a_check_is_refused_and_runs_nothing(self):
        self.looks(3)
        self.approve(name="look")
        touched = self.P("touched-by-check")
        rid, path = self.by_template("look", {"b1": "a.txt"},
                                     extra="kind: reinstall\ncheck: touch %s\n" % touched)
        self.refused(rid, path, "kind")
        self.unasked()
        self.assertFalse(os.path.exists(touched), "the check ran as the owner, unasked")
        self.assertFalse(self.handled_now(rid))

    def test_an_unknown_field_on_a_request_by_template_is_refused_by_name(self):
        self.looks(3)
        self.approve(name="look")
        rid, path = self.by_template("look", {"b1": "a.txt"}, extra="kind: test\n", slug="unknown")
        self.refused(rid, path, "kind")

    def test_never_says_a_check_runs_no_request_unasked(self):
        import standing
        req = {"fields": {"user": self.user, "kind": "reinstall", "check": "true"}, "block": "ls"}
        self.assertIn("check", standing.never(req, owner=self.user))


class WindowCarriesNoCheck(R.Window):
    """Item 1, by rerun window."""

    def test_the_same_block_with_a_check_waits_for_the_owner(self):
        _, code, out = self.first()
        self.assertEqual(code, 0, out)
        touched = self.P("touched-by-check")
        rid = self.again(extra="kind: reinstall\ncheck: touch %s\n" % touched, slug="with-check")
        got = self.unasked()
        self.assertNotIn(rid, got)
        self.assertFalse(os.path.exists(touched), "the check ran as the owner, unasked")
        self.assertFalse(self.handled(rid))

    def test_an_ordinary_reinstall_request_still_reaches_the_owner(self):
        import factory_config
        import fleetruns
        text = T.request(cwd=self.P("builders"), user=self.user, extra="kind: reinstall\ncheck: true\n")
        req = fleetruns.parse_bytes(factory_config.load(self.toml), "2026-10-29-builders-clock-t2-%s-reinstall.md" % T.WO,
                                    text.encode(), writing=True)
        self.assertEqual(req["fields"]["kind"], "reinstall")


class PathValueNeverAnOption(S.Standing):
    """Item 2."""

    def find_template(self):
        for name in ("a.txt", "b.txt", "c.txt"):
            self.ran("find %s -name x\n" % name)
        return self.approve(name="seek", kinds={"b1": "path"}, roots={"b1": [self.P("builders")]})

    def test_the_probe_deletes_nothing(self):
        self.find_template()
        rid, path = self.by_template("seek", {"b1": "-delete"})
        self.refused(rid, path, "-delete", "begins with -")
        self.unasked()
        for name in ("a.txt", "b.txt", "c.txt"):
            self.assertTrue(os.path.exists(self.P("builders/" + name)), name)

    def test_help_too(self):
        self.find_template()
        rid, path = self.by_template("seek", {"b1": "--help"}, slug="help")
        self.refused(rid, path, "begins with -")


class PreflightRefusesOnlyWhatCannotRun(T.Console):
    """Item 3: each of the review's probes is filed; what cannot run still is not."""

    def setUp(self):
        super().setUp()
        sys.path[:0] = [p for p in (T.BIN, os.path.join(T.KIT, "hooks")) if p not in sys.path]
        os.environ["FACTORY_TOML"] = self.toml
        self.addCleanup(os.environ.pop, "FACTORY_TOML", None)
        os.makedirs(self.P("builders/scripts"))
        for rel in ("run.sh", "scripts/t.sh"):
            with open(self.P("builders/" + rel), "w") as h:
                h.write("#!/bin/sh\necho ok\n")
            os.chmod(self.P("builders/" + rel), 0o755)

    def parse(self, block):
        import factory_config
        import fleetruns
        text = T.request(cwd=self.P("builders"), user=self.user, block=block)
        return fleetruns.parse_bytes(factory_config.load(self.toml), "2026-10-29-builders-clock-t2-%s-a-run.md" % T.WO,
                                     text.encode(), writing=True)

    def refused(self, block):
        import fleetruns
        with self.assertRaises(fleetruns.Invalid) as got:
            self.parse(block)
        return str(got.exception)

    def test_each_probe_is_filed(self):
        for block in ("./run.sh\n",
                      "scripts/t.sh\n",
                      "./scripts/t.sh --fast\n",
                      "cd scripts && ./t.sh\n",
                      "printf '#!/bin/sh\\necho hi\\n' > made.sh\nchmod +x made.sh\n./made.sh\n",
                      "python3 -m pip install --user toolx && toolx --version\n",
                      "python3 -m pip install --user toolx\n%s/.local/bin/toolx --version\n" % os.path.expanduser("~"),
                      "command -v toolx >/dev/null && toolx --version || echo 'not installed'\n"):
            with self.subTest(block=block):
                self.parse(block)

    def test_a_bare_missing_program_first_is_still_refused(self):
        self.assertIn("frobnicate-xyz", self.refused("frobnicate-xyz --go\n"))
        self.assertIn("nosuch.sh", self.refused("./nosuch.sh\n"))
        self.assertIn("frobnicate-xyz", self.refused("cd /tmp\nfrobnicate-xyz --go\n"))


class APathFolderIsJudgedAsItself(S.Standing):
    """Item 4: the owner reads it where he sets a blank's kind to path, and the CHANGELOG says it is no hook's."""

    def test_approve_says_so_for_a_path_blank(self):
        for name in ("a.txt", "b.txt", "c.txt"):
            self.ran("cat %s\n" % name)
        code, out = self.factory("standing", "approve", "C-1", "--name", "peek", "--kind", "b1=path",
                                 "--roots", "b1=%s" % self.P("builders"))
        self.assertEqual(code, 0, out)
        self.assertIn("a folder given is judged as itself; what the command reads beneath it, a link included, is not",
                      out)

    def test_the_changelog_lists_it_with_what_no_hook_can_see(self):
        with open(os.path.join(T.KIT, "CHANGELOG.md")) as h:
            entry = h.read().split("\n## v18.4\n", 1)[1].split("\n## v18.3\n", 1)[0]
        part = " ".join(entry.split("### What no hook enforces", 1)[1].split("###", 1)[0].split())
        self.assertIn("a folder given is judged as itself", part)


for _cls in (UnaskedCarriesNoCheck, PathValueNeverAnOption, APathFolderIsJudgedAsItself):
    for _name in [n for n in dir(S.Standing) if n.startswith("test_")]:
        if _name not in _cls.__dict__:
            setattr(_cls, _name, None)
for _name in [n for n in dir(R.Window) if n.startswith("test_")]:
    if _name not in WindowCarriesNoCheck.__dict__:
        setattr(WindowCarriesNoCheck, _name, None)
for _name in [n for n in dir(T.Console) if n.startswith("test_")]:
    if _name not in PreflightRefusesOnlyWhatCannotRun.__dict__:
        setattr(PreflightRefusesOnlyWhatCannotRun, _name, None)
del _cls, _name


if __name__ == "__main__":
    unittest.main()
