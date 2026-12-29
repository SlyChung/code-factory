#!/usr/bin/env python3
"""v2.0.0 (part 1, K6): the kit's own version is three numbers, always; the first generation's tags are no releases, and nothing is
installed over a factory that runs one of them.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_versions.py'
"""
import os
import re
import sys
import tomllib
import unittest

import test_fleetkit as T

for p in (os.path.join(T.KIT, "bin"), os.path.join(T.KIT, "hooks"), os.path.join(T.KIT, "monitor", "collector")):
    if p not in sys.path:
        sys.path.insert(0, p)

OLD = ("v20", "v21.10", "v2.0", "v2", "v1")
ORDER = ["v2.0.0", "v2.0.1", "v2.1.0", "v2.10.0", "v10.0.0"]


class Numbers(unittest.TestCase):
    def test_three_numbers_in_order(self):
        import fleetkit
        self.assertEqual(sorted(reversed(ORDER), key=fleetkit.number), ORDER)
        self.assertEqual(fleetkit.number("v2.10.0"), (2, 10, 0))

    def test_every_reader_takes_three_numbers_and_no_other(self):
        import base_measures
        import efficiency
        import fleetkit
        import health_source
        for name, key in (("the kit's", fleetkit.number), ("Health's", health_source.release_number),
                          ("Efficiency's", efficiency.release_key), ("the base's", base_measures._release_key)):
            self.assertEqual(sorted(reversed(ORDER), key=key), ORDER, name)
            for bad in OLD + ("v2.0.0.0", "v2.0.01", "v02.0.0", "2.0.0", "v2.0.0\n", "v2.0.0-rc1", "", None):
                self.assertEqual(key(bad), (-1,), "%s reading of %r" % (name, bad))


class Installs(T.Kit):
    def test_a_repository_with_both_generations_walks_the_three_number_tags_alone(self):
        self.at_release("v2.0.0")
        for tag in ("v20", "v21.10"):
            self.git("tag", tag)
        self.commit("v2.0.1")
        self.commit("v2.10.0")
        code, out = self.kit_cmd("v2.10.0", "--yes")
        self.assertEqual(code, 0, out)
        walked = [l.split()[0] for l in out.splitlines() if re.match(r"^    v\d", l)]
        self.assertEqual(walked, ["v2.0.1", "v2.1.0", "v2.10.0"])
        self.assertNotIn("v21.10", out)
        import fleetkit
        self.assertEqual(fleetkit.tags(self.kit), ["v2.0.1", "v2.1.0", "v2.10.0"])

    def test_a_name_that_is_not_three_numbers_is_refused(self):
        for bad in OLD:
            self.git("tag", bad) if bad not in self.git("tag").split() else None
            code, out = self.kit_cmd(bad, "--yes")
            self.assertEqual(code, 2, out)
            self.assertIn("%s is no release: a release has three numbers, as v2.0.0" % bad, out)
        self.assertEqual(self.release(), "v2.0.0")

    def test_an_install_over_the_first_generation_is_refused_in_one_line_and_writes_nothing(self):
        for old in ("v21.10", "v20"):
            self.at_release(old)
            with open(self.toml) as h:
                before = h.read()
            here = self.git("rev-parse", "HEAD")
            code, out = self.kit_cmd("v2.1.0", "--yes")
            self.assertEqual(code, 2, out)
            said = [l for l in out.splitlines() if "first generation" in l]
            self.assertEqual(len(said), 1, out)
            self.assertIn("this factory runs %s, of the kit's first generation" % old, said[0])
            self.assertIn("in new folders (`factory init`)", said[0])
            with open(self.toml) as h:
                self.assertEqual(h.read(), before)
            self.assertEqual(self.git("rev-parse", "HEAD"), here)
            self.assertFalse(os.path.exists(self.P("_tools/fleet/installs.jsonl")))
            self.assertFalse(os.path.exists(self.P("correspondence/keeper")))
        code, out = self.kit_cmd("v2.1.0", "--yes", "--downgrade")
        self.assertEqual((code, "first generation" in out), (2, True), out)


class TheTree(unittest.TestCase):
    def test_no_upgrade_file_of_the_first_generation(self):
        import fleetkit
        folder = os.path.join(T.HERE, "fixtures", "upgrades")
        names = os.listdir(folder) if os.path.isdir(folder) else []
        self.assertEqual([n for n in names if n.endswith(".toml") and not fleetkit.RELEASE.match(n[:-5])], [])
        self.assertNotIn("v2.0.0.toml", names, "a fresh install has none")
        for n in names:                               # each later release's: its own name, and agents by type only
            with open(os.path.join(folder, n), "rb") as h:
                manifest = tomllib.load(h)
            self.assertEqual(manifest["release"], n[:-5])
            for c in manifest.get("change", []):
                self.assertTrue(str(c.get("agents", "*")) == "*" or c["agents"].startswith("type:"), (n, c["what"]))

    def test_the_changelog_has_two_parts(self):
        import fleetkit
        with open(os.path.join(T.KIT, "CHANGELOG.md"), encoding="utf-8") as h:
            text = h.read()
        new, old = text.split("\n# The first generation\n")
        for part, shape in ((new, fleetkit.RELEASE), (old, re.compile(r"^v[0-9]+(\.[0-9]+)?\Z"))):
            rows = [l.split("|")[1].strip() for l in part.splitlines() if re.match(r"^\| v[0-9]", l)
                    and not l.startswith("| v21.7 |  ")]
            heads = [l[3:].strip() for l in part.splitlines() if re.match(r"^## v[0-9]", l)]
            self.assertTrue(rows and heads)
            self.assertEqual([r for r in rows + heads if not shape.match(r)], [])
        self.assertEqual(new.count("\n## "), len(re.findall(r"^## v", new, re.M)))
        for word in ("a big release:** a fresh install", "`factory apply kit` installs it", "it only fixes"):
            self.assertIn(word, new)
        self.assertNotRegex(old, r"(?m)^\| v22")


if __name__ == "__main__":
    unittest.main()
