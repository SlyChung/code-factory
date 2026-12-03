#!/usr/bin/env python3
"""v17.3 (K4): `factory check mail` (and a bare `factory check`) reports the mail folder's folders that nobody owns: not
an agent's mailbox, a design session's (mail.design_sessions), the owner's, nor one the kit makes (issues, the run
queue, the broadcast folder, the retired folder). An old name's folder (an agent's aliases, the millwright's stem) that
still holds letters at its top is a finding with the count; empty, it is said nothing of. Read-only; exit 1 with a
finding, 0 without.

    python3 -m unittest discover -s bin/tests -p 'test_check_mail.py'
"""
import io
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_fleetcheck as T  # noqa: E402

import fleetcheck  # noqa: E402

# v19.3 (K1): the aliased agent was the orchestrator, whose table the kit now reads as retired (its aliases with it);
# the same old names are the inspector's here (assessor), a live agent
EXTRA = ('\n[agents.assessor]\ntype = "inspector"\naliases = ["conductor", "stage"]\n\n'
         '[agents.wright]\ntype = "millwright"\n')


class CheckMail(T.Vault):
    def setUp(self):
        super().setUp()
        self.settings(EXTRA)
        self.mail = os.path.join(self.root, "mail")
        for box in ("builders", "assessor", "issues", "claude_design", "everybody", "_frozen", "conductor", "stage",
                    "wright", "scratch", "old_store", ".hidden"):
            os.makedirs(os.path.join(self.mail, box, "handled"), exist_ok=True)
        for name in ("2026-11-03-builders-a.md", "2026-11-04-builders-b.md"):
            open(os.path.join(self.mail, "conductor", name), "w").close()
        open(os.path.join(self.mail, "conductor", "handled", "2026-11-01-builders-old.md"), "w").close()
        open(os.path.join(self.mail, "wright", "2026-11-05-builders-a-fault.md"), "w").close()

    def run_check(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        os.environ["FACTORY_TOML"] = self.toml
        try:
            code = fleetcheck.main(list(argv), out=out, err=err)
        finally:
            os.environ.pop("FACTORY_TOML", None)
        return code, out.getvalue(), err.getvalue()

    def test_the_findings_and_their_counts(self):
        code, out, err = self.run_check("mail")
        self.assertEqual(code, 1, err)
        lines = out.strip().splitlines()
        self.assertIn("mail.old-name: conductor/: an old name of assessor, 2 letters at its top: "
                      "factory mail sweep --old-names delivers them", lines)
        self.assertIn("mail.old-name: wright/: an old name of issues, 1 letter at its top: "
                      "factory mail sweep --old-names delivers them", lines)
        self.assertIn("mail.unknown: old_store/: no agent's, no design session's, not the owner's, not the kit's", lines)
        self.assertIn("mail.unknown: scratch/: no agent's, no design session's, not the owner's, not the kit's", lines)
        joined = "\n".join(lines)
        for quiet in ("stage/", "builders/", "issues/", "claude_design/", "everybody/", "_frozen/", "owner/", "runs/",
                      ".hidden"):
            self.assertNotIn(" " + quiet, joined)
        self.assertEqual(lines[-1], "4 findings in the mail folder")

    def test_a_bare_check_is_the_mail_check(self):
        # v17.4 (K1) changed this: a bare check reads the agents' pages too; its mail findings are the mail check's
        bare, mail = self.run_check(), self.run_check("mail")
        self.assertEqual(bare[0], mail[0])
        self.assertEqual([l for l in bare[1].splitlines() if l.startswith("mail.")],
                         [l for l in mail[1].splitlines() if l.startswith("mail.")])

    def test_nothing_to_say(self):
        import shutil
        for box in ("conductor", "wright", "scratch", "old_store"):
            shutil.rmtree(os.path.join(self.mail, box))
        code, out, _ = self.run_check("mail")
        self.assertEqual((code, out.strip()), (0, "the mail folder: every folder is someone's"))


class RetiredMailbox(CheckMail):
    """v19.3 (K10): the install leaves the retired orchestrator's mailbox where it was, and its old names with it: they
    are the retired agent's, not nobody's, and a running factory's check stays quiet about them."""

    def setUp(self):
        T.Vault.setUp(self)
        self.settings('\n[agents.conductor]\ntype = "orchestrator"\naliases = ["stage"]\n')
        self.mail = os.path.join(self.root, "mail")
        for box in ("builders", "conductor", "stage"):
            os.makedirs(os.path.join(self.mail, box, "handled"), exist_ok=True)
        open(os.path.join(self.mail, "conductor", "2026-11-26-assessor-clock-t21-tests-accepted.md"), "w").close()
        open(os.path.join(self.mail, "stage", "2026-11-03-builders-a.md"), "w").close()

    def test_the_retired_agent_s_folders_are_someone_s(self):
        code, out, err = self.run_check("mail")
        self.assertEqual((code, out.strip()), (0, "the mail folder: every folder is someone's"), err)

    def test_the_findings_and_their_counts(self):
        pass

    def test_a_bare_check_is_the_mail_check(self):
        pass

    def test_nothing_to_say(self):
        pass


if __name__ == "__main__":
    unittest.main()
