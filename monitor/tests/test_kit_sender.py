"""v17.3 (K1): the watcher's letters come from `factory`, the kit's own sender, never the owner's. The monitor's measures
and the Efficiency records never count `factory` as the owner, an agent or a design session: Health's daily counts and
efficiency_records.read_letters (which the base measures read) leave its letters out."""
import os
import unittest

import _collector_support  # noqa: F401  (puts collector/ on the path)

import efficiency_records as R  # noqa: E402
import factory_site  # noqa: E402
import names  # noqa: E402  (hooks/, on the path from the collector)
from test_health_source import Base


class HealthCounts(Base):
    def test_a_letter_from_factory_is_counted_for_no_group(self):
        self.put("vault/2026-10-10-orchestrator-a-question.md")
        self.put("vault/2026-10-10-factory-stuck-letters.md")
        self.put("vault/2026-10-10-%s-a-decision.md" % factory_site.SITE.owner)
        src = self.source()
        src.compute()
        self.assertEqual(src.doc["sources"]["mail"]["letters"], 2, "the orchestrator's and the owner's; not the kit's")


class EfficiencyLetters(unittest.TestCase):
    def test_read_letters_leaves_the_kit_s_out(self):
        import tempfile
        import shutil
        root = tempfile.mkdtemp(prefix="kit-sender-")
        self.addCleanup(shutil.rmtree, root, True)
        os.makedirs(os.path.join(root, "vault"))
        for name, sender in (("2026-10-10-orchestrator-a-question.md", "orchestrator"),
                             ("2026-10-10-factory-stuck-letters.md", "factory")):
            with open(os.path.join(root, "vault", name), "w") as h:
                h.write("**From:** %s\n**Asking for:** awareness, no action\n" % sender)
        got = R.read_letters(root, names.Known())
        self.assertEqual([L["sender"] for L in got], ["orchestrator"])


if __name__ == "__main__":
    unittest.main()
