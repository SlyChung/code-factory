"""V20 halt review, H-2: the dashboard and the kit read the halt record one way, the kit's (`bin/halt.read`): open()
it; nothing at its path means not halted; anything else that fails means halted, its start the record file's own time
when there is one. A missing `why` is accepted. Every odd shape below goes to both readers, and they must agree on
halted or not, on whether the start is known, and on the start, the reason and `now` when it is.

    python3 -m unittest discover -s tests -p 'test_halt_agree.py'     (from monitor/)
"""
import json
import os
import shutil
import sys
import tempfile
import unittest

from _collector_support import REPO  # noqa: F401  (collector/ on sys.path)
import halt_source as hs

sys.path.insert(0, os.path.join(os.path.dirname(REPO), "bin"))
import halt as kit  # noqa: E402

GOOD = {"since": "2026-12-10T12:00:00Z", "why": "the update is built", "now": False}


def text(doc):
    return json.dumps(doc) + "\n"


def write(where, data):
    os.makedirs(where, exist_ok=True)
    with open(os.path.join(where, "halt.json"), "wb") as h:
        h.write(data if isinstance(data, bytes) else data.encode("utf-8"))


SHAPES = [
    ("never halted", lambda where: None),
    ("the folder, no record", lambda where: os.makedirs(where)),
    ("the kit's own shape", lambda where: write(where, text(GOOD))),
    ("no why key", lambda where: write(where, text({"since": GOOD["since"], "now": True}))),
    ("why null", lambda where: write(where, text(dict(GOOD, why=None)))),
    ("since with +00:00", lambda where: write(where, text(dict(GOOD, since="2026-12-10T12:00:00+00:00")))),
    ("since with a fraction", lambda where: write(where, text(dict(GOOD, since="2026-12-10T12:00:00.5Z")))),
    ("since without a zone", lambda where: write(where, text(dict(GOOD, since="2026-12-10T12:00:00")))),
    ("no since", lambda where: write(where, text({"why": None, "now": False}))),
    ("why a number", lambda where: write(where, text(dict(GOOD, why=3)))),
    ("now missing", lambda where: write(where, text({"since": GOOD["since"], "why": None}))),
    ("now a string", lambda where: write(where, text(dict(GOOD, now="yes")))),
    ("a list", lambda where: write(where, "[]")),
    ("null", lambda where: write(where, "null")),
    ("truncated", lambda where: write(where, '{"since": "2026-12-10T1')),
    ("empty", lambda where: write(where, "")),
    ("not UTF-8", lambda where: write(where, b'{"since": "\xff\xfe", "why": null, "now": false}')),
    ("halt.json a folder", lambda where: os.makedirs(os.path.join(where, "halt.json"))),
]


def _file_for_folder(where):
    os.makedirs(os.path.dirname(where), exist_ok=True)
    with open(where, "w") as h:
        h.write("x")


def _dangling(where):
    os.makedirs(where)
    os.symlink(os.path.join(where, "nowhere.json"), os.path.join(where, "halt.json"))


def _link_to_good(where):
    os.makedirs(where)
    real = os.path.join(os.path.dirname(where), "elsewhere.json")
    with open(real, "w") as h:
        h.write(text(GOOD))
    os.symlink(real, os.path.join(where, "halt.json"))


def _dangling_folder(where):
    os.makedirs(os.path.dirname(where), exist_ok=True)
    os.symlink(os.path.join(os.path.dirname(where), "gone"), where)


def _locked_folder(where):
    write(where, text(GOOD))
    os.chmod(where, 0)


SHAPES += [
    ("a regular file where the halt folder should be", _file_for_folder),
    ("halt.json a dangling link", _dangling),
    ("halt.json a link to a good record", _link_to_good),
    ("the halt folder a dangling link", _dangling_folder),
    ("a folder that cannot be listed", _locked_folder),
]

# What each shape must read as, halted or not, the start known or not (both readers, the kit's ruling)
EXPECT = {"never halted": (False, None), "the folder, no record": (False, None),
          "the kit's own shape": (True, True), "no why key": (True, True), "why null": (True, True),
          "halt.json a link to a good record": (True, True), "the halt folder a dangling link": (False, None)}


def kit_says(where):
    h = kit.read(where)
    if h is None:
        return (False, None, None, None, None)
    known = h["problem"] is None
    return (True, known, h["t"] if known else None, h["why"], h["now"])


def monitor_says(where):
    st = hs.state(where)
    if st is None:
        return (False, None, None, None, None)
    known = not st["unknown"]
    return (True, known, st["since"] if known else None, st["why"], st["now"])


class Agree(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(self._clean)

    def _clean(self):
        for top, dirs, _ in os.walk(self.tmp):
            for d in dirs:
                p = os.path.join(top, d)
                if not os.path.islink(p):
                    os.chmod(p, 0o700)
        shutil.rmtree(self.tmp)

    def test_every_odd_shape_reads_the_same_in_the_kit_and_on_the_dashboard(self):
        for name, make in SHAPES:
            with self.subTest(shape=name):
                if name == "a folder that cannot be listed" and os.geteuid() == 0:
                    self.skipTest("root reads a folder whatever its mode")
                where = os.path.join(self.tmp, name.replace(" ", "_").replace("'", ""), "tools", "halt")
                os.makedirs(os.path.dirname(where), exist_ok=True)
                make(where)
                k, m = kit_says(where), monitor_says(where)
                self.assertEqual(k, m, "%s: kit %r, monitor %r" % (name, k, m))
                want = EXPECT.get(name, (True, False))
                self.assertEqual(k[:2], want, name)

    def test_a_missing_reason_is_accepted_and_the_start_is_known(self):
        where = os.path.join(self.tmp, "tools", "halt")
        write(where, text({"since": GOOD["since"], "now": False}))
        st = hs.state(where)
        self.assertEqual((st["unknown"], st["why"], st["since"]), (False, None, kit.epoch(GOOD["since"])))

    def test_the_record_in_memory_reads_as_the_file_does(self):
        for name, make in SHAPES:
            where = os.path.join(self.tmp, "m-" + name.replace(" ", "_").replace("'", ""), "tools", "halt")
            os.makedirs(os.path.dirname(where), exist_ok=True)
            make(where)
            p = os.path.join(where, "halt.json")
            if not (os.path.isfile(p) and not os.path.islink(p)):
                continue
            with open(p, "rb") as h:
                data = h.read()
            try:
                mem = {"halt.json": data.decode("utf-8")}
            except UnicodeDecodeError:
                continue
            with self.subTest(shape=name):
                self.assertEqual(monitor_says(mem), monitor_says(where), name)


if __name__ == "__main__":
    unittest.main()
