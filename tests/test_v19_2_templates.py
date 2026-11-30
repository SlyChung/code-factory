"""v19.2 (K7): no letter carries a status. The templates for done, blocked, verdict, tests returned, code stage,
inspection, task inspection, work order, question, run request, rejected twice and mark built are retired from
mail/templates/: the six an agent wrote are gone, and the six the kit itself wrote for a vault not converted yet are
the kit's own letters (bin/letters/), which no agent reads. No page an agent reads names a retired template; each
names the board command instead. mail/PROTOCOL.md ends no longer than it began (1,997 words by the kit's counter).

    python3 -m unittest discover -s tests -p 'test_v19_2_templates.py'
"""
import os
import re
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AGENTS_WROTE = ("done", "blocked", "verdict", "work-order", "question", "run-request")
KIT_WROTE = ("tests-returned", "code-stage", "inspection", "task-inspection", "rejected-twice", "mark-built")
READ_BY_AGENTS = ("agents", "method", "mail")


def read(rel):
    with open(os.path.join(REPO, rel), encoding="utf-8") as h:
        return h.read()


class Retired(unittest.TestCase):
    def test_the_twelve_are_gone_from_mail_templates(self):
        have = {n[:-3] for n in os.listdir(os.path.join(REPO, "mail", "templates"))}
        self.assertEqual(sorted(have & set(AGENTS_WROTE + KIT_WROTE)), [])

    def test_the_kit_s_six_are_its_own_letters(self):
        for name in KIT_WROTE:
            self.assertTrue(os.path.isfile(os.path.join(REPO, "bin", "letters", name + ".md")), name)

    def test_no_page_an_agent_reads_names_one(self):
        pattern = re.compile(r"mail/templates/(%s)\.md" % "|".join(AGENTS_WROTE + KIT_WROTE))
        found = []
        for top in READ_BY_AGENTS:
            for root, _, files in os.walk(os.path.join(REPO, top)):
                for name in files:
                    if name.endswith(".md"):
                        rel = os.path.relpath(os.path.join(root, name), REPO)
                        found += ["%s: %s" % (rel, m.group(0)) for m in pattern.finditer(read(rel))]
        self.assertEqual(found, [])

    def test_the_protocol_ends_no_longer_than_it_began(self):
        self.assertLessEqual(len(read("mail/PROTOCOL.md").split()), 1997)


if __name__ == "__main__":
    unittest.main()
