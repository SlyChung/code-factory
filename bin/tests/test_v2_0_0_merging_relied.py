#!/usr/bin/env python3
"""v2.0.0 (part 3, K1 and K2): a contract order and the space that relies on its own; a merge that was killed.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_merging_relied.py'
"""
import os
import shutil
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_v2_0_0_copies import NOW, Space, git  # noqa: E402


class Relied(Space):
    """A contract order, and a space that relies on its own."""

    def test_trouble_in_the_other_space_holds_up_that_order_alone(self):
        self.space("shop", "builders", test="true", relies_on=["store"])
        a = self.picked("one-thing", risk=["contract"])
        self.confirmed(a, {"notes.txt": "two\n"})
        b = self.picked("another-thing")
        self.confirmed(b, {"more.txt": "x\n"}, now=NOW + 1)
        repo = os.path.join(self.root, "builders", "shop")
        for why, files in (("no copy of shop", None), ("spaces.shop.source", {"back/shop.py": "x = 1\n"})):
            with self.subTest(why=why):
                shutil.rmtree(repo, True)
                os.makedirs(repo)
                git(repo, "init", "-q", "-b", "main")
                if files:
                    self.write(repo, files)
                    self.commit(repo)
                said = dict(self.merge(NOW + 2))
                self.assertIn(why, said[a])
                self.assertEqual(self.o(b)["status"], "done", said)


    def test_a_suite_red_without_the_order_too_is_the_other_space_s(self):
        shop = os.path.join(self.root, "builders", "shop")
        os.makedirs(shop, exist_ok=True)
        git(shop, "init", "-q", "-b", "main")
        self.write(shop, {"shop.py": "x = 1\n"})
        self.commit(shop)
        reads = "python3 -c 'import clock, shop, sys; sys.exit(%s)'"
        for n, (test, said_is) in enumerate(((reads % "1", "does not pass without this order either"), (reads % "clock.hour() != 1", "sent back: the suite of shop"),
                                             ("true", "waits: it loaded none of shop's modules"))):
            with self.subTest(test=test):
                self.space("shop", "builders", test=test, relies_on=["store"])
                a = self.picked("a-thing-%s" % "abc"[n], risk=["contract"])
                self.confirmed(a, {"src/clock/__init__.py": "def hour():\n    return %d\n" % (n + 2),
                                   "tests/test_clock.py": "import unittest\nimport clock\n\n\nclass T(unittest.TestCase):\n    def test_t(self):\n        pass\n"})
                self.assertIn(said_is, dict(self.merge(NOW + 2 + n))[a])
                self.board._order_change(self.vault, a, "kit", NOW, "withdraw", lambda rec, o: o.update(status="withdrawn"))


    def test_an_order_of_tests_on_a_red_branch_is_shown_to_the_other_space_too(self):
        shop = os.path.join(self.root, "builders", "shop")
        os.makedirs(shop)
        git(shop, "init", "-q", "-b", "main")
        self.write(shop, {"shop.py": "x = 1\n"})
        self.commit(shop)
        self.write(self.repo, {"broken.txt": "x\n"})
        self.commit(self.repo, "the owner's own")
        self.space("store", "builders", test="false")
        self.space("shop", "builders", test="python3 -c 'import clock, shop, sys; sys.exit(clock.hour() == 5)'", relies_on=["store"])
        a, b = self.picked("one-thing", kind="tests", risk=["contract"]), self.picked("another-thing", kind="tests", risk=["contract"])
        self.confirmed(a, {"src/clock/__init__.py": "def hour():\n    return 5\n"})
        self.confirmed(b, {"notes.txt": "two\n"}, now=NOW + 1)
        said = dict(self.merge(NOW + 2))
        self.assertIn("sent back: the suite of shop", said[a])
        self.assertEqual(said[b], "merged")

    def test_the_other_space_red_for_the_branch_s_reason_holds_up_no_repair(self):
        shop = os.path.join(self.root, "builders", "shop")
        os.makedirs(shop)
        git(shop, "init", "-q", "-b", "main")
        self.write(shop, {"shop.py": "x = 1\n"})
        self.commit(shop)
        self.write(self.repo, {"src/clock/__init__.py": "def hour():\n    return 5\n"})
        self.commit(self.repo, "the owner's own")
        reads = "python3 -c 'import clock, sys; sys.exit(clock.hour() == 5)'"
        self.space("store", "builders", test=reads)
        self.space("shop", "builders", test=reads.replace("clock, ", "clock, shop, "), relies_on=["store"])
        a = self.picked("the-tests", kind="tests", risk=["contract"])
        self.confirmed(a, {"notes.txt": "two\n"})
        self.assertEqual(self.merge(), [(a, "merged")])
        b = self.picked("the-mending", risk=["contract"])
        self.confirmed(b, {"src/clock/__init__.py": "def hour():\n    return 6\n"}, now=NOW + 1)
        self.space("shop", "builders", test="python3 -c 'import clock, shop, sys; sys.exit(1)'", relies_on=["store"])
        self.assertIn("does not pass without this order either, and that of store does not on its branch", dict(self.merge(NOW + 2))[b])

    def test_an_order_of_tests_on_a_red_branch_is_built_for_the_other_space(self):
        shop = os.path.join(self.root, "builders", "shop")
        os.makedirs(shop)
        git(shop, "init", "-q", "-b", "main")
        self.write(shop, {"shop.py": "x = 1\n"})
        self.commit(shop)
        self.write(self.repo, {".gitignore": "__pycache__/\nbuilt\n"})
        self.commit(self.repo, "what is ignored")
        self.space("store", "builders", test="touch built; false")
        self.space("shop", "builders", relies_on=["store"], test="python3 -c '%s'" % "; ".join((
            "import clock, shop, os, sys", "at = os.path.dirname(os.path.dirname(os.path.dirname(clock.__file__)))", 'sys.exit(not os.path.exists(at + "/built"))')))
        a = self.picked("the-tests", kind="tests", risk=["contract"])
        self.confirmed(a, {"notes.txt": "two\n"})
        self.assertEqual(self.merge(), [(a, "merged")])

    def test_the_other_space_moves_while_its_suite_runs(self):
        shop, ran = os.path.join(self.root, "builders", "shop"), os.path.join(self.root, "ran")
        os.makedirs(shop)
        git(shop, "init", "-q", "-b", "main")
        self.write(shop, {"shop.py": "x = 1\n"})
        self.commit(shop)
        self.space("shop", "builders", relies_on=["store"], test="echo x >>%s; [ $(wc -l <%s) -gt 1 ] || git -C %s -c user.name=a -c user.email=a@b commit -q "
                   "--allow-empty -m new; python3 -c 'import clock, shop'" % (ran, ran, shop))
        a = self.picked(risk=["contract"])
        self.confirmed(a, {"notes.txt": "two\n"})
        self.assertEqual(self.merge(), [(a, "merged")])
        with open(ran) as h:
            self.assertEqual(len(h.readlines()), 2, "the newest of it is tried too")

    def test_a_clone_runs_no_hook_of_the_user_s(self):
        hooks = os.path.join(self.root, "hooks")
        self.write(hooks, {"post-checkout": "#!/bin/sh\ntouch %s/ran\n" % self.root})
        os.chmod(hooks + "/post-checkout", 0o755)
        with mock.patch.dict(os.environ, GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="core.hooksPath", GIT_CONFIG_VALUE_0=hooks):
            self.merging._clone("store", self.repo, "main", os.path.join(self.root, "a", "clone"))
        self.assertTrue(os.path.isfile(self.root + "/a/clone/notes.txt"))
        self.assertFalse(os.path.exists(self.root + "/ran"))

    def test_what_its_own_suite_builds_is_there_for_the_other_s(self):
        shop = os.path.join(self.root, "builders", "shop")
        os.makedirs(shop, exist_ok=True)
        git(shop, "init", "-q", "-b", "main")
        self.write(shop, {"shop.py": "x = 1\n"})
        self.commit(shop)
        self.write(self.repo, {".gitignore": "__pycache__/\nbuilt\n"})
        self.commit(self.repo, "what is ignored")
        self.space("store", "builders", test="python3 -c 'import clock' && touch built")
        self.space("shop", "builders", relies_on=["store"], test="python3 -c '%s'" % "; ".join((
            "import clock, shop, os, sys", "at = os.path.dirname(os.path.dirname(os.path.dirname(clock.__file__)))",
            'sys.exit(clock.hour() != 1 or not os.path.exists(at + "/built"))')))
        oid = self.picked(risk=["contract"])
        self.confirmed(oid, {"src/clock/__init__.py": "def hour():\n    return 2\n"})
        self.assertIn("sent back: the suite of shop", self.merge()[0][1])


if __name__ == "__main__":
    unittest.main()
