#!/usr/bin/env python3
"""The first-day faults brief (K8): the install's letters say "no agent's file changed" for a release that has no
manifest, never name a manifest that is not there (which reads as a manifest missing).

    python3 -m unittest discover -s bin/tests -p 'test_v20_2_install_letter.py'
"""
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import fleetagent  # noqa: E402
import fleetkit  # noqa: E402
import halt  # noqa: E402


class Config:
    vault_stem = "vault"
    correspondence = "/no/such/mail"       # v21.8: the job looks there for a letter of an earlier try

    def mailbox(self, stem):
        return stem


class InstallLetter(unittest.TestCase):
    def setUp(self):
        self.kit = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.kit, "upgrades"))
        with open(os.path.join(self.kit, "upgrades", "v2.9.2.toml"), "w") as handle:
            handle.write('release = "v2.9.2"\n')
        self.letters = []

        def file_letter(config, stem, name, subject, asking, body, next_free=False):
            self.letters.append(body)
            return "/mail/%s/%s.md" % (stem, name)
        for patch in (mock.patch.object(fleetkit, "KIT", self.kit),
                      mock.patch.object(fleetagent, "file_letter", file_letter),
                      mock.patch.object(fleetagent, "poke", lambda *a, **k: "poked")):
            patch.start()
            self.addCleanup(patch.stop)

    def test_the_millwrights_job_names_only_manifests_that_exist_and_says_the_others_changed_no_agents_file(self):
        window = {"releases": ["v2.9.1", "v2.9.2"], "paths": ["a"], "expires_at": time.time() + 3600}
        with mock.patch.object(halt, "door", lambda config: "halted"):
            fleetkit.spawn_millwright(Config(), "millwright", "v2.9.2", window)
        job = self.letters[-1]
        self.assertIn("upgrades/v2.9.2.toml", job)
        self.assertNotIn("upgrades/v2.9.1.toml", job, "a manifest that is not there is never named")
        self.assertIn("v2.9.1 has no manifest: no agent's file changed in it", job)

    def test_the_vaults_letter_says_no_agents_file_changed_for_a_release_with_no_manifest(self):
        with mock.patch.object(fleetkit, "notes_place", lambda target, r: "the kit's CHANGELOG.md"):
            fleetkit.tell_the_vault_once(Config(), "v2.9.2", ["v2.9.1", "v2.9.2"],
                                         manifest_of={"v2.9.2": {"release": "v2.9.2"}}.get)
        body = self.letters[-1]
        row = [line for line in body.splitlines() if line.startswith("- v2.9.1")]
        self.assertEqual(len(row), 1, body)
        self.assertIn("no manifest: no agent's file changed", row[0])
        self.assertNotIn("no agent's file changed", [line for line in body.splitlines() if line.startswith("- v2.9.2")][0])

    def test_a_release_carried_by_another_is_not_said_to_have_no_manifest(self):
        with mock.patch.object(fleetkit, "notes_place", lambda target, r: "the kit's CHANGELOG.md"):
            fleetkit.tell_the_vault_once(Config(), "v2.9.2", ["v2.9.1", "v2.9.2"], carried_only={"v2.9.1": "v2.9.2"},
                                         manifest_of={"v2.9.2": {"release": "v2.9.2"}}.get)
        row = [line for line in self.letters[-1].splitlines() if line.startswith("- v2.9.1")][0]
        self.assertIn("carried by v2.9.2", row)
        self.assertNotIn("no manifest", row, "no tag was walked for it: its manifest is its carrier's to read")


if __name__ == "__main__":
    unittest.main()
