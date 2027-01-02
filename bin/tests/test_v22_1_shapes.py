#!/usr/bin/env python3
"""v22.1 (K4): a starting shape is built once in a process and copied, and no test sees what another did to its copy."""
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import shapes  # noqa: E402
import catchup  # noqa: E402

OLD = 1_600_000_000


def a_shape():
    """Classes of its own for each test here, so that what one built is not there for the next."""
    built = []

    class Shape(unittest.TestCase):
        SAYS = "ready"

        @shapes.built_once("tmp")
        def setUp(self):
            built.append(self._testMethodName)
            self.tmp = tempfile.mkdtemp(prefix="shape-test-")
            self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
            self.said = [self.SAYS]
            self.file = os.path.join(self.tmp, "clock.txt")
            with open(self.file, "w") as f:
                f.write(self.SAYS)
            os.chmod(self.file, 0o640)
            os.utime(self.file, (OLD, OLD))
            os.symlink("clock.txt", os.path.join(self.tmp, "link"))

        def runTest(self):
            pass

        first = second = runTest
    return Shape, built


class Shapes(unittest.TestCase):
    def begin(self, cls, name):
        test = cls(name)
        test.setUp()
        self.addCleanup(test.doCleanups)
        return test

    def test_a_folder_that_a_process_left_behind_made_again_gets_the_shape_itself(self):
        top = tempfile.mkdtemp(prefix="shape-copy-")
        self.addCleanup(shutil.rmtree, top)
        os.makedirs(os.path.join(top, "kept", "vault"))
        os.makedirs(os.path.join(top, "there", "state"))
        shapes._copy(os.path.join(top, "kept"), os.path.join(top, "there"))
        self.assertTrue(os.path.isdir(os.path.join(top, "there", "vault")), os.listdir(os.path.join(top, "there")))

    def test_a_test_does_not_see_what_the_one_before_did_to_its_copy(self):
        cls, built = a_shape()
        one = self.begin(cls, "first")
        with open(one.file, "w") as f:
            f.write("damaged")
        open(os.path.join(one.tmp, "left behind"), "w").close()
        one.said.append("damaged")
        one.doCleanups()
        for name in ("second", "first"):       # the second copy, and one made after a copy was damaged too
            two = self.begin(cls, name)
            with open(two.file) as f:
                self.assertEqual(f.read(), "ready")
            self.assertEqual((sorted(os.listdir(two.tmp)), two.said), (["clock.txt", "link"], ["ready"]))
            os.remove(two.file)
            two.said.clear()
            two.doCleanups()
            self.assertFalse(os.path.exists(two.tmp))
        self.assertEqual(built, ["first"])

    def test_a_copy_keeps_times_modes_and_links(self):
        cls, built = a_shape()
        self.begin(cls, "first").doCleanups()
        two = self.begin(cls, "second")
        st = os.stat(two.file)
        self.assertEqual((st.st_mtime, st.st_mode & 0o777), (OLD, 0o640))
        self.assertEqual(os.readlink(os.path.join(two.tmp, "link")), "clock.txt")
        self.assertEqual(built, ["first"])

    def test_a_class_that_says_something_else_gets_a_shape_of_its_own(self):
        cls, built = a_shape()
        other = type("Other", (cls,), {"SAYS": "other"})
        self.begin(cls, "first").doCleanups()
        two = self.begin(other, "second")
        with open(two.file) as f:
            self.assertEqual(f.read(), "other")
        self.assertEqual(built, ["first", "second"])

    def test_a_value_only_a_class_below_has_counts_too(self):
        """An overridden method reads LOUD, which the setUp's own class does not know: two shapes, not one."""
        cls, built = a_shape()

        class Below(cls):
            LOUD = False
            SAYS = property(lambda self: "LOUD" if self.LOUD else "quiet")
        self.begin(Below, "first").doCleanups()
        two = self.begin(type("Louder", (Below,), {"LOUD": True}), "second")
        with open(two.file) as f:
            self.assertEqual(f.read(), "LOUD")
        self.assertEqual(built, ["first", "second"])

    def test_two_at_once_each_have_their_own_folder(self):
        cls, built = a_shape()
        self.begin(cls, "first").doCleanups()
        one, two = self.begin(cls, "first"), self.begin(cls, "second")
        self.assertNotEqual(one.tmp, two.tmp)

    def test_a_setup_that_leaves_more_than_a_folder_runs_each_time(self):
        cls, built = a_shape()
        plain = cls.setUp.__wrapped__

        def more(test):
            plain(test)
            test.handle = object()             # nothing that can be handed to another test
        cls.setUp = shapes.built_once("tmp")(more)
        self.begin(cls, "first").doCleanups()
        self.begin(cls, "second").doCleanups()
        self.assertEqual(built, ["first", "second"])

    def test_the_factories_the_long_files_start_from_are_shared(self):
        for cls in (catchup.Factory, catchup.Running):
            one = self.begin(cls, "run")
            folder, toml = one.tmp, os.path.join(one.tmp, "toyworks", "left by a test")
            open(toml, "w").close()
            one.doCleanups()
            two = self.begin(cls, "run")
            self.assertEqual((two.tmp, os.path.exists(toml)), (folder, False), cls.__name__)
            two.doCleanups()


if __name__ == "__main__":
    unittest.main()
