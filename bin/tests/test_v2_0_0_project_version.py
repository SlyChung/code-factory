#!/usr/bin/env python3
"""v2.0.0 (part 1, K7): the project's version follows its phases. The owner's signed close records it with every repository's commit,
and the kit tags each there; what could not be tagged is tagged later at that commit; 1.0.0 is the owner's own.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_project_version.py'
"""
import os
import subprocess
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import phases as P  # noqa: E402
import specpages  # noqa: E402
import test_v22_3_closing as K  # noqa: E402
import names as naming  # noqa: E402

REPOS = ("bells", "cases", "dials", "gears", "hands")


class Numbers(unittest.TestCase):
    def test_what_each_close_makes(self):
        for now, phase, then in (("0.0.0", "3", "0.3.0"), ("0.8.0", "8b", "0.8.1"), ("0.8.1", "9", "0.9.0"), ("0.6.0", "5", "0.6.1"),
                                 ("0.7.0", "8b", "0.7.1"), ("0.9.0", "10", "0.10.0"), ("0.3.1", "3b", "0.3.2"), ("0.0.0", "0", "0.0.1"),
                                 ("1.0.0", "12", "1.1.0"), ("1.1.0", "12b", "1.2.0"), ("2.9.4", "3", "2.10.0")):
            self.assertEqual(naming.version_after(now, phase), then, (now, phase))

    def test_a_fix_release_is_read_and_sorted(self):
        self.assertEqual(sorted(["0.10.0", "0.3.1", "1.0.0", "0.3.0", "0.4.0"], key=naming.version_key),
                         ["0.3.0", "0.3.1", "0.4.0", "0.10.0", "1.0.0"])
        for no in ("0.3", "v0.3.0", "0.03.0", "0.3.0 ", "", None, 3):
            self.assertIsNone(naming.version_key(no), no)


class Versions(P.Phases):
    opened = False

    def setUp(self):
        super().setUp()
        self.spaces = {}
        for name in REPOS:
            self.space(name, "smiths")
            self.git(name, "init", "-q", "-b", "main")
            self.commit(name)

    def repo(self, name):
        return os.path.join(self.root, "smiths", name)

    def git(self, name, *args):
        r = subprocess.run(["git", "-C", self.repo(name), "-c", "user.name=t", "-c", "user.email=t@example.com"] + list(args),
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()

    def commit(self, name):
        self.git(name, "commit", "-q", "--allow-empty", "-m", "work")
        return self.git(name, "rev-parse", "HEAD")

    def tags(self, name):
        """{tag: its commit}"""
        return {t: self.git(name, "rev-parse", t + "^{commit}") for t in self.git(name, "tag", "--list").split()}

    def set_project(self, lines):
        path = os.path.join(self.root, "factory.toml")
        with open(path) as h:
            text = h.read()
        with open(path, "w") as h:
            h.write(text.replace("[project]\n", "[project]\n" + lines + "\n", 1))

    def close(self, n):
        """Phase n, with no goal of its own, opened and signed closed. -> what the owner reads."""
        if naming.phase(n) not in self.rec().phases:
            self.cmd("owner", "add", "phase", n)
        if not self.p(n).get("opened"):
            self.sign("open", n)
        return self.sign("close", n)

    def versions(self):
        import projectversion
        return [v["id"] for v in projectversion.made(self.rec())]


class TheClose(Versions):
    def test_the_version_is_recorded_with_every_commit_and_each_repository_is_tagged(self):
        at = {r: self.git(r, "rev-parse", "HEAD") for r in REPOS}
        said = self.close("3")
        self.assertIn("version 0.3.0: tagged in 5 repositories", said)
        v = self.rec().versions["0.3.0"]
        self.assertEqual((v["phase"], v["by"]), ("3", "owner"))
        self.assertEqual({r["path"]: (r["commit"], r["tagged"]) for r in v["repositories"]},
                         {"smiths/" + r: (at[r], True) for r in REPOS})
        for r in REPOS:
            self.assertEqual(self.tags(r), {"v0.3.0": at[r]})
        self.assertIn("phase 3 closed", self.git("bells", "tag", "-n", "--list", "v0.3.0"))

    def test_the_commit_is_the_branch_s_whatever_is_checked_out(self):
        main = self.git("bells", "rev-parse", "HEAD")
        self.git("bells", "checkout", "-q", "-b", "work")
        self.commit("bells")
        self.close("3")
        self.assertEqual(self.tags("bells"), {"v0.3.0": main})

    def test_a_lettered_phase_and_one_closed_out_of_order_raise_the_last_number(self):
        for n in ("8", "8b", "7", "9"):
            self.close(n)
        self.assertEqual(self.versions(), ["0.8.0", "0.8.1", "0.8.2", "0.9.0"])
        self.assertEqual([self.rec().versions[v]["phase"] for v in self.versions()], ["8", "8b", "7", "9"])

    def test_a_repository_that_has_the_tag_elsewhere_refuses_the_close_and_nothing_is_written(self):
        self.git("dials", "tag", "v0.3.0")
        self.commit("dials")
        self.cmd("owner", "add", "phase", "3")
        self.sign("open", "3")
        self.no("smiths/dials has a tag v0.3.0 already, at another commit", "owner", "sign", "3", "close")
        self.assertEqual([self.tags(r) for r in ("bells", "hands")], [{}, {}])
        self.git("dials", "tag", "-d", "v0.3.0")
        self.close("3")
        self.assertEqual(self.versions(), ["0.3.0"])

    def test_a_tag_already_at_that_commit_is_the_version_s(self):
        self.git("dials", "tag", "v0.3.0")
        self.assertIn("tagged in 5 repositories", self.close("3"))

    def test_a_repository_with_no_commit_is_recorded_and_owes_no_tag(self):
        self.space("new", "smiths")
        self.git("new", "init", "-q", "-b", "main")
        self.assertIn("tagged in 5 repositories", self.close("3"))
        self.assertIn({"path": "smiths/new", "commit": None, "tagged": False}, self.rec().versions["0.3.0"]["repositories"])
        import projectversion
        self.assertEqual(projectversion.tag_pass(self.config(), P.NOW), [])

    def test_a_space_whose_folder_is_gone_refuses_the_close(self):
        import shutil
        self.cmd("owner", "add", "phase", "3")
        self.sign("open", "3")
        shutil.rmtree(self.repo("cases"))
        self.no("the folder of the space cases is missing", "owner", "sign", "3", "close")
        self.assertNotIn("0.3.0", self.rec().versions)

    def test_a_repository_that_is_no_space_is_named_to_the_owner(self):
        del self.spaces["cases"]
        self.write_config(self._extra)
        for said in (self.close("3"), self.cmd("owner", "sign", "1.0.0")):
            self.assertRegex(said, r"not in it: (\S+, )*smiths/cases, which no \[spaces.<name>\] of factory.toml names")

    def test_a_repository_whose_work_is_on_another_branch_refuses_the_close(self):
        self.git("cases", "branch", "-m", "main", "stable")
        self.cmd("owner", "add", "phase", "3")
        self.sign("open", "3")
        self.no("smiths/cases has work, but the kit finds no commit on its branch main", "owner", "sign", "3", "close")

    def test_a_project_that_arrives_part_way(self):
        self.set_project('version = "0.4.2"')
        self.close("4b")
        self.close("7")
        self.assertEqual(self.versions(), ["0.4.3", "0.7.0"])

    def test_a_version_that_is_none_is_refused_in_the_settings(self):
        import factory_config
        for wrong in ('version = "0.4"', "version = 1", 'version_one = "all of it"', "version_one = [3]"):
            with self.subTest(wrong), open(os.path.join(self.root, "factory.toml")) as h:
                was = h.read()
            self.set_project(wrong)
            with self.assertRaisesRegex(factory_config.ConfigError, "project.version"):
                self.config()
            with open(os.path.join(self.root, "factory.toml"), "w") as h:
                h.write(was)


class ItsLists(K.Closing):
    def test_the_owner_reads_the_version_before_he_confirms(self):
        self.checked()
        self.cmd("planner", "carry", "5", "--to", "p6-shop2")
        self.assertIn("the project's version will be 0.5.0, tagged in 0 repositories", self.sign("close"))
        self.assertEqual(self.rec().versions, {})
        self.sign("close", "5", "--confirm")
        self.assertEqual(list(self.rec().versions), ["0.5.0"])


class StoppedPartWay(Versions):
    def closed_after_three(self):
        """Phase 3 closed, the tags of the last two repositories refused by git."""
        import projectversion
        real = projectversion._tag
        with mock.patch.object(projectversion, "_tag", lambda v, r, repo: "the disk is full" if os.path.basename(repo) in REPOS[3:]
                               else real(v, r, repo)):
            return self.close("3")

    def test_the_phase_is_closed_and_the_rest_are_tagged_at_the_commit_recorded(self):
        import projectversion
        at = {r: self.git(r, "rev-parse", "HEAD") for r in REPOS}
        said = self.closed_after_three()
        self.assertIn("tagged in 3 repositories", said)
        self.assertIn("not tagged in smiths/gears: the disk is full", said)
        self.assertTrue(self.p("3")["closed"])
        for r in REPOS:
            self.commit(r)                           # the work goes on
        got = projectversion.tag_pass(self.config(), P.NOW)
        self.assertEqual(got, [("0.3.0", "tagged in smiths/gears"), ("0.3.0", "tagged in smiths/hands")])
        for r in REPOS:
            self.assertEqual(self.tags(r), {"v0.3.0": at[r]})
        self.assertEqual(projectversion.tag_pass(self.config(), P.NOW), [], "nothing is owed")

    def test_health_names_it_until_it_is_there(self):
        import projectversion
        self.closed_after_three()
        self.commit("gears")
        self.git("gears", "tag", "v0.3.0")           # someone's own, elsewhere
        projectversion.tag_pass(self.config(), P.NOW)
        self.floor.clear_findings(self.config(), P.NOW)
        self.assertEqual([f["what"] for f in self.floor.findings(self.config())],
                         ["version 0.3.0 is not tagged in smiths/gears: it has a tag v0.3.0 at another commit"])
        self.git("gears", "tag", "-d", "v0.3.0")
        projectversion.tag_pass(self.config(), P.NOW)
        self.floor.clear_findings(self.config(), P.NOW)
        self.assertEqual(self.floor.findings(self.config()), [])

    def test_a_board_that_takes_no_write_stops_no_other_pass(self):
        import projectversion
        self.closed_after_three()
        with mock.patch.object(self.board, "write_files", side_effect=OSError("index.lock is there")):
            got = projectversion.tag_pass(self.config(), P.NOW)
            self.assertIn("index.lock is there", " ".join(projectversion.tag(self.config(), P.NOW)))
        self.assertEqual(got[0], ("0.3.0", "not tagged in smiths/gears"))
        self.assertIn("index.lock is there", self.floor.findings(self.config())[0]["what"])
        self.assertEqual(len(projectversion.tag_pass(self.config(), P.NOW)), 2)

    def test_a_repository_the_crews_have_no_more_owes_nothing(self):
        import shutil
        import projectversion
        self.closed_after_three()
        for r in REPOS[3:]:
            shutil.rmtree(self.repo(r))
        self.assertEqual(projectversion.tag_pass(self.config(), P.NOW), [])

    def test_a_tag_lost_since_is_put_back_and_one_moved_is_named(self):
        import projectversion
        self.close("3")
        at = self.tags("bells")
        self.assertEqual(projectversion.tag_pass(self.config(), P.NOW), [])
        self.git("bells", "tag", "-d", "v0.3.0")
        self.commit("bells")
        self.git("cases", "tag", "-f", "v0.3.0", self.commit("cases"))
        self.assertEqual(projectversion.tag_pass(self.config(), P.NOW),
                         [("0.3.0", "tagged in smiths/bells"), ("0.3.0", "not tagged in smiths/cases")])
        self.assertEqual(self.tags("bells"), at)
        self.assertIn("smiths/cases: it has a tag v0.3.0 at another commit", self.floor.findings(self.config())[0]["what"])

    def test_a_tag_named_in_other_bytes_stops_nothing(self):
        import projectversion
        with open(os.path.join(self.repo("bells").encode(), b".git/packed-refs"), "ab") as h:
            h.write(self.git("bells", "rev-parse", "HEAD").encode() + b" refs/tags/caf\xe9\n")
        self.assertIn("tagged in 5 repositories", self.close("3"))
        self.assertEqual(projectversion.tag_pass(self.config(), P.NOW), [])

    def test_the_watcher_makes_them(self):
        import fleetwatch
        import projectversion
        self.closed_after_three()
        with mock.patch.object(self.floor, "floor_pass", return_value=[]), mock.patch.object(self.floor, "planner_pass", return_value=[]), \
                mock.patch.object(self.floor, "budget_pass", return_value=[]):
            self.assertEqual(len(fleetwatch.floor_pass(self.config(), P.NOW)), 2)
        self.assertEqual(projectversion.tag_pass(self.config(), P.NOW), [])


class One(Versions):
    def test_it_shows_what_is_asked_and_what_is_not_proven_and_he_decides(self):
        specpages.put(self.vault, "clock-keeps-r1")
        self.set_project('version_one = ["clock-keeps-r1", "p5-shop1-r1", "clock-nothing-r9", "a stranger can set it up"]')
        self.close("3")
        said = self.cmd("owner", "sign", "1.0.0")
        for line in ("the project is at 0.3.0", "not proven: clock-keeps-r1 (on no task)",
                     "not proven: p5-shop1-r1 (its goal is not signed off)",
                     "not proven: clock-nothing-r9 (no requirement of the spec or the board)",
                     "not proven: a stranger can set it up (yours to judge: it names no requirement)",
                     "the project's version will be 1.0.0, tagged in 5 repositories", "nothing is signed yet"):
            self.assertIn(line, said)
        self.assertEqual(self.versions(), ["0.3.0"])
        self.assertIn("version 1.0.0: tagged in 5 repositories", self.cmd("owner", "sign", "1.0.0", "--confirm"))
        self.assertEqual(self.versions(), ["0.3.0", "1.0.0"])
        self.assertIn("v1.0.0", self.tags("bells"))
        self.assertEqual(len(self.rec().versions["1.0.0"]["not_proven"]), 4)
        self.close("4")                              # from there each closed phase raises the middle number
        self.close("4b")
        self.assertEqual(self.versions()[2:], ["1.1.0", "1.2.0"])
        self.assertEqual(self.rec().versions["1.1.0"]["phase"], "4")
        self.no("the project is at 1.2.0 already", "owner", "sign", "1.0.0", "--confirm")

    def test_a_proven_requirement_is_said_so(self):
        self.set_project('version_one = ["p5-shop1-r1"]')
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.goals["p5-shop1"]["front"]["state"] = "accomplished"
            self.board._save(self.vault, rec, "goals", rec.goals["p5-shop1"], "test", P.NOW, "set", {})
        self.assertIn("proven: p5-shop1-r1", self.cmd("owner", "sign", "1.0.0").splitlines())

    def test_a_task_s_own_requirement_is_known(self):
        self.set_project('version_one = ["t1001-r1"]')
        self.assertIn("not proven: t1001-r1 (not proven)", self.cmd("owner", "sign", "1.0.0"))

    def test_a_goal_renamed_since_is_found_by_the_name_he_wrote(self):
        self.set_project('version_one = ["p6-shop2-r1"]')
        self.cmd("planner", "rename", "p6-shop2", "p6-counter")
        self.assertIn("not proven: p6-shop2-r1 (its goal is not signed off)", self.cmd("owner", "sign", "1.0.0"))

    def test_nothing_written_down_is_said(self):
        self.assertIn("nothing is written down for 1.0.0", self.cmd("owner", "sign", "1.0.0"))

    def test_no_other_version_is_signed_and_no_agent_signs_one(self):
        self.no("every other version is made by a phase's close", "owner", "sign", "0.4.0")
        with self.assertRaises(self.board.Refused):
            self.cmd("planner", "sign", "1.0.0", "--confirm")


class TheScreen(Versions):
    def test_the_document_has_the_version_now_and_the_one_each_phase_makes(self):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "monitor", "collector"))
        import work_source
        self.close("3")
        self.cmd("owner", "add", "phase", "5b")
        doc = work_source.work(self.rec(), [], P.NOW, config=self.config())
        self.assertEqual(doc["version"], "0.3.0")
        self.assertEqual({p["number"]: (p["version"], p["will_make"]) for p in doc["phases"]},
                         {"1": (None, "0.3.1"), "3": ("0.3.0", None), "5": (None, "0.5.0"), "5b": (None, "0.5.1"), "6": (None, "0.6.0")})


if __name__ == "__main__":
    unittest.main()
