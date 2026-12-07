#!/usr/bin/env python3
"""v19.3 (K7): one requirement form, checked by the kit. A requirement reads "When <condition>, the <thing> shall
<result>", with at least one when-and-then example line (`example:: when <...>, then <...>`). The kit checks every
requirement a change adds or changes: in `factory spec apply`, and on any other spec commit (the vault's pre-commit
hook, beside capcheck). `spec.requirement_form = "refuse"` (the default) refuses one out of the form; "warn" reports it
and takes it. A requirement that already exists is only ever warned about.

    python3 -m unittest discover -s bin/tests -p 'test_v19_3_requirement_form.py'
"""
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [HERE, os.path.join(KIT, "hooks", "capcheck")]
import test_v19_3_change_orders as K6  # noqa: E402

PRE_COMMIT_DIR = os.path.join(KIT, "hooks", "capcheck")
FITS = ("- When the store restarts, the store shall read its last commit first. ^clock-store-commits-r4\n"
        "  example:: when the store starts after a stop, then its first read is the last commit")
NO_FORM = ("- The store reads its last commit first on a restart. ^clock-store-commits-r4\n"
           "  example:: when the store starts after a stop, then its first read is the last commit")
NO_EXAMPLE = "- When the store restarts, the store shall read its last commit first. ^clock-store-commits-r4"


def RF():
    import reqform
    return reqform


class TheForm(unittest.TestCase):
    def test_a_fitting_requirement(self):
        self.assertEqual(RF().problems(FITS.splitlines()), [])

    def test_out_of_the_form_or_with_no_example(self):
        self.assertTrue(any("When <condition>, the <thing> shall <result>" in p
                            for p in RF().problems(NO_FORM.splitlines())))
        self.assertTrue(any("example" in p for p in RF().problems(NO_EXAMPLE.splitlines())))
        bad_example = FITS.replace("when the store starts after a stop, then", "after a stop")
        self.assertTrue(RF().problems(bad_example.splitlines()))


class Setting(K6.ChangeOrders):
    def test_refuse_by_default_warn_allowed_anything_else_refused(self):
        self.assertEqual(self.config().spec["requirement_form"], "refuse")
        self.write_config('\n[spec]\nrequirement_form = "warn"\n')
        self.assertEqual(self.config().spec["requirement_form"], "warn")
        import factory_config
        self.write_config('\n[spec]\nrequirement_form = "ignore"\n')
        with self.assertRaises(factory_config.ConfigError) as got:
            self.config()
        self.assertIn("spec.requirement_form", str(got.exception))


class InAChangeOrder(K6.ChangeOrders):
    def test_a_fitting_requirement_is_applied(self):
        got = self.apply(K6.letter(K6.section(added=[FITS])))
        self.assertEqual(got["added"], ["clock-store-commits-r4"])

    def test_an_unfitting_one_refuses_the_whole_change_order(self):
        before, text = self.head(), self.page()
        for item in (NO_FORM, NO_EXAMPLE):
            with self.subTest(item=item[:40]):
                with self.assertRaises(K6.CO().Refused) as got:
                    self.apply(K6.letter(K6.section(added=[item], removed=[K6.R2])))
                self.assertIn("clock-store-commits-r4", str(got.exception))
                self.assertEqual((self.head(), self.page()), (before, text))

    def test_a_changed_one_is_checked_too(self):
        with self.assertRaises(K6.CO().Refused):
            self.apply(K6.letter(K6.section(changed=[(K6.R1, NO_FORM.replace("-r4", "-r1"))])))

    def test_warn_takes_it_and_says_so(self):
        self.write_config('\n[spec]\nrequirement_form = "warn"\n')
        got = self.apply(K6.letter(K6.section(added=[NO_FORM])))
        self.assertEqual(got["added"], ["clock-store-commits-r4"])
        self.assertTrue(any("clock-store-commits-r4" in w for w in got["warnings"]))

    def test_an_existing_unfitting_requirement_stops_nothing(self):
        # r3 is out of the form and has no example: changing r1 beside it applies, and r3 is warned about
        got = self.apply(K6.letter(K6.section(changed=[(K6.R1, K6.R1_NEW)])))
        self.assertEqual(got["changed"], ["clock-store-commits-r1"])
        self.assertTrue(any("clock-store-commits-r3" in w for w in got["warnings"]))


class InAPlainCommit(K6.ChangeOrders):
    def setUp(self):
        super().setUp()
        self.git("config", "core.hooksPath", PRE_COMMIT_DIR)

    def commit(self, old, new):
        path = os.path.join(self.vault, K6.PAGE_REL)
        with open(path, encoding="utf-8") as h:
            text = h.read()
        self.assertIn(old, text)
        with open(path, "w", encoding="utf-8") as h:
            h.write(text.replace(old, new, 1))
        self.git("add", K6.PAGE_REL)
        env = dict(os.environ, FACTORY_TOML=self.toml)
        return subprocess.run(["git", "-C", self.vault, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                               "commit", "-q", "-m", "a spec edit"], capture_output=True, text=True, env=env)

    def after_r3(self, item):
        return ("- The store loses at most one tick on a crash. ^clock-store-commits-r3\n",
                "- The store loses at most one tick on a crash. ^clock-store-commits-r3\n" + item + "\n")

    def test_a_fitting_requirement_commits(self):
        before = self.head()
        r = self.commit(*self.after_r3(FITS))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotEqual(self.head(), before)

    def test_an_unfitting_one_is_refused(self):
        before = self.head()
        r = self.commit(*self.after_r3(NO_FORM))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("clock-store-commits-r4", r.stdout + r.stderr)
        self.assertEqual(self.head(), before)

    def test_warn_commits_it_with_the_warning(self):
        self.write_config('\n[spec]\nrequirement_form = "warn"\n')
        r = self.commit(*self.after_r3(NO_FORM))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("clock-store-commits-r4", r.stdout + r.stderr)

    def test_an_existing_unfitting_requirement_stops_nothing(self):
        before = self.head()
        r = self.commit(K6.PROSE_OLD, K6.PROSE_NEW)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotEqual(self.head(), before)
        self.assertIn("clock-store-commits-r3", r.stdout + r.stderr, "warned about")

    def test_a_change_to_an_existing_unfitting_one_is_checked(self):
        r = self.commit("on a crash. ^clock-store-commits-r3", "on any crash. ^clock-store-commits-r3")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("clock-store-commits-r3", r.stdout + r.stderr)

    def test_a_page_outside_the_spec_is_not_checked(self):
        path = os.path.join(self.vault, "Design", "notes.md")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as h:
            h.write(NO_FORM + "\n")
        self.git("add", "Design/notes.md")
        r = subprocess.run(["git", "-C", self.vault, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                            "commit", "-q", "-m", "a design note"], capture_output=True, text=True,
                           env=dict(os.environ, FACTORY_TOML=self.toml))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_change_order_s_own_commit_passes_the_hook(self):
        got = self.apply(K6.letter(K6.section(added=[FITS])))
        self.assertEqual(got["commit"], self.head())


if __name__ == "__main__":
    unittest.main()
