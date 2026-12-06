#!/usr/bin/env python3
"""v17.6 (K3): the kit ships skills, starting with two.

  where      agents/<type>/skills/<name>/SKILL.md in the kit; installed into that type's agents' .claude/skills/ by the
             step that writes subagent definitions; verify reports one that differs; no agent writes there (the fence,
             as .claude/agents/)
  one place  each skill is rendered from its method page (bin/kitskills.py): the page holds the procedure, the skill is
             its copy, and a test fails when the committed skill is not what the page renders
  the two    gap-hunt (vault; the second reader starts with it), from method/gap-hunt.md's steps; tests-stage (trade; the
             test-maker starts with it), from method/testing.md's tests stage and pending list
  limits     a skill under 1,200 words; a description under 200 characters that names when to use it

    python3 -m unittest discover -s bin/tests -p 'test_v17_6_skills.py'
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_fleetmodels as M  # noqa: E402

BIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KIT = os.path.dirname(BIN)
sys.path[:0] = [BIN, os.path.join(KIT, "hooks")]
SKILLS = (("vault", "gap-hunt"), ("trade", "tests-stage"))


def skill_path(kind, name):
    return os.path.join(KIT, "agents", kind, "skills", name, "SKILL.md")


def read(path):
    with open(path) as h:
        return h.read()


class TheTwo(unittest.TestCase):
    def test_each_is_its_page_rendered(self):
        import kitskills
        for kind, name in SKILLS:
            with self.subTest(skill=name):
                self.assertEqual(read(skill_path(kind, name)), kitskills.render(kind, name),
                                 "edit the method page and run `python3 bin/kitskills.py write`, never the skill")

    def test_the_limits(self):
        for kind, name in SKILLS:
            text = read(skill_path(kind, name))
            head = text.split("---\n", 2)[1]
            fm = dict(l.split(": ", 1) for l in head.splitlines() if ": " in l)
            with self.subTest(skill=name):
                self.assertEqual(fm["name"], name)
                self.assertLess(len(fm["description"]), 200)
                self.assertRegex(fm["description"], r"Use (when|for|before)")
                self.assertLess(len(text.split()), 1200)

    def test_gap_hunt_holds_the_nine_steps(self):
        text = read(skill_path("vault", "gap-hunt"))
        for n in range(1, 10):
            self.assertRegex(text, r"(?m)^%d\. \*\*" % n)

    def test_tests_stage_holds_what_the_inspector_refuses(self):
        text = " ".join(read(skill_path("trade", "tests-stage")).replace("**", "").split())
        for needle in ("tagged", "pending-requirements.txt", "covering existing behaviour", "retire",
                       "pins more than its requirement", "untagged", "contradicts its own assertion"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)

    def test_the_page_holds_them_first(self):
        page = " ".join(read(os.path.join(KIT, "method", "testing.md")).replace("**", "").split())
        for needle in ("pins more than its requirement", "untagged", "contradicts its own assertion", "retire"):
            self.assertIn(needle, page)
        self.assertLess(len(page.split()), 2000)

    def test_each_subagent_names_its_skill(self):
        # v19.3 (K5): the vault's second-reader, which named gap-hunt, left the vault; the planner's reads alone and
        # loads no skill, and the vault keeps gap-hunt for itself (test_skills_by_type). The trade's pair stands.
        for kind, sub, skill in (("trade", "test-maker", "tests-stage"),):
            text = read(os.path.join(KIT, "agents", kind, sub + ".md"))
            head = text.split("---\n", 2)[1]
            with self.subTest(sub=sub):
                self.assertIn("skills:\n  - %s\n" % skill, head)

    def test_skills_by_type(self):
        import factory_config
        forms = factory_config.FORMS_BY_TYPE      # v19.4: an agent is installed with its type's forms too
        self.assertEqual(factory_config.skills_of("vault"), ("gap-hunt",) + forms["vault"])
        self.assertEqual(factory_config.skills_of("trade"), ("tests-stage",) + forms["trade"])
        self.assertEqual(factory_config.skills_of("inspector"),          # v19.4 (K2): its three, from inspection.md
                         ("inspect-a-tests-order", "inspect-a-code-order", "work-a-merge") + forms["inspector"])


class Installed(unittest.TestCase):
    setUp, write_toml, env, factory, P, config, hash = (M.Models.setUp, M.Models.write_toml, M.Models.env,
                                                        M.Models.factory, M.Models.P, M.Models.config, M.Models.hash)

    def installed(self, stem, name):
        return os.path.join(self.config().at_root(self.config().agents[stem]["dir"]), ".claude", "skills", name, "SKILL.md")

    def test_installed_for_its_type_and_no_other(self):
        self.assertEqual(read(self.installed("vault", "gap-hunt")), read(skill_path("vault", "gap-hunt")))
        self.assertEqual(read(self.installed("builders", "tests-stage")), read(skill_path("trade", "tests-stage")))
        self.assertFalse(os.path.exists(self.installed("builders", "gap-hunt")))
        self.assertFalse(os.path.exists(self.installed("vault", "tests-stage")))
        import factory_config                     # v19.4 (K2): the inspector has its own now, and no other type's
        folder = os.path.join(self.config().at_root(self.config().agents["inspector"]["dir"]), ".claude", "skills")
        self.assertEqual(sorted(os.listdir(folder)), sorted(factory_config.skills_of("inspector")))

    def test_verify_reports_a_skill_that_differs(self):
        import io
        import fleetsettings
        with open(self.installed("builders", "tests-stage"), "a") as h:
            h.write("\nA line nobody wrote in the kit.\n")
        out = io.StringIO()
        states = fleetsettings.report(self.config(), out)
        found = [s for s in states if s.get("skill") == "tests-stage"]
        self.assertEqual([s["state"] for s in found], ["differs"])
        self.assertIn("WARN skill builders: tests-stage", out.getvalue())
        self.assertNotIn("WARN skill vault", out.getvalue())


if __name__ == "__main__":
    unittest.main()
