"""v18.2 (K2, K3): the kit sends the inspector `an inspection`, signed `factory` (the tests stage, and a task whose
orders are all code done). Health leaves the kit's own letters out of its stem counts (they are `factory`'s, never an
agent's), so the kit's inspection is never counted as from the wrong sender. A guard: v18.2 needed no change here."""
import unittest

import _collector_support  # noqa: F401  (puts collector/ on the path)

from test_health_source import Stems


class KitInspection(Stems):
    def test_the_kit_s_inspection_is_never_counted_as_from_the_wrong_sender(self):
        self.letter("inspector/2026-10-11-factory-clock-t2-inspection.md", "an inspection")
        self.letter("inspector/2026-10-11-factory-clock-t2-task-inspection.md", "an inspection")
        self.letter("inspector/2026-10-11-pipeworks-clock-t2-judge.md", "an inspection: judge me")      # still wrong
        day = self.days()["2026-10-11"]
        self.assertEqual((day["stems"], day["badStem"]), (1, 1), "the kit's two are left out; the trade's is wrong")


for _name in dir(Stems):
    if _name.startswith("test_"):
        setattr(KitInspection, _name, None)


if __name__ == "__main__":
    unittest.main()
