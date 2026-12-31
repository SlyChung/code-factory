#!/usr/bin/env python3
"""v16.2 (K4): `factory check citations` (bin/citations.py). Every crew repository's tracked files (`git ls-files`) are
read for citations of the vault. A path into the vault, a section number (`§3`), a heading in place of a block, and a
page or block that no longer exists are findings; a citation by note name and block ID (`[[Page#^block]]`) is the one
accepted form. A file git does not track is never read, and a link is never followed out of its repository.

    python3 -m unittest discover -s bin/tests -p 'test_citations.py'
"""
import io
import json
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_fleetcheck import Vault  # noqa: E402

FILES = {
    "README.md": "The clock beats once a minute: [[The Tick Clock#^clock-purpose]].\n",
    "docs/by-path.md": "Read it in vault/Specs/The Tick Clock.md first.\n",
    "docs/relative.md": "Read Specs/Interfaces/Store to Ledger.md.\n",
    "src/clock.py": "# the store commits each tick (spec §3)\nTABLE = data[[0, 1]]\n",
    "docs/gone.md": "As [[The Tock Clock#^clock-purpose]] says, and [[The Tick Clock#^clock-gone]].\n",
    "docs/heading.md": "As [[The Tick Clock#Purpose]] says.\n",
    "docs/page.md": "See [[No Such Page]] and [[Store to Ledger]].\n",
    "docs/other-vault.md": "The secrets live in vault/secrets/db, another tool's vault.\n",
}


class Citations(Vault):
    def setUp(self):
        super().setUp()
        self.repo = os.path.join(self.root, "builders")
        os.makedirs(self.repo)
        self.git("init", "-q")
        self.settings()
        for rel, text in FILES.items():
            self.put(rel, text)
        self.git("add", "-A")
        self.put("scratch.md", "Untracked: vault/Specs/The Tick Clock.md, §4, [[Gone#^x]].\n")
        os.makedirs(os.path.join(self.root, "outside"))
        with open(os.path.join(self.root, "outside", "far.md"), "w") as h:
            h.write("Specs/The Tick Clock.md §9\n")
        os.symlink(os.path.join(self.root, "outside", "far.md"), os.path.join(self.repo, "far.md"))
        self.git("add", "far.md")

    def settings(self, extra=""):
        super().settings(extra)
        if hasattr(self, "repo"):            # cited by the space's name, not its folder's
            with open(self.toml, "a") as h:
                h.write('\n[spaces.store]\nroom = "builders"\ndir = "builders"\n')

    def git(self, *args):
        subprocess.run(["git", "-C", self.repo] + list(args), check=True, capture_output=True,
                       env=dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
                                GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid"))

    def put(self, rel, text):
        path = os.path.join(self.repo, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as h:
            h.write(text)

    def found(self):
        import citations
        findings, stats = citations.check(self.config())
        return sorted((f["path"], f["line"], f["rule"]) for f in findings), stats

    def test_the_bad_forms_and_the_good_one(self):
        got, stats = self.found()
        self.assertEqual(got, sorted([
            ("store/docs/by-path.md", 1, "citation.path"),
            ("store/docs/relative.md", 1, "citation.path"),
            ("store/src/clock.py", 1, "citation.section"),
            ("store/docs/gone.md", 1, "citation.missing"),
            ("store/docs/gone.md", 1, "citation.missing"),
            ("store/docs/heading.md", 1, "citation.section"),
            ("store/docs/page.md", 1, "citation.missing"),
        ]))
        self.assertEqual(stats["repositories"], 1)
        self.assertEqual(stats["good"], 1, "README.md's [[The Tick Clock#^clock-purpose]]")

    def test_a_renamed_page_breaks_its_citations(self):
        os.rename(self.P("Specs/The Tick Clock.md"), self.P("Specs/The Clock.md"))
        got, stats = self.found()
        self.assertIn(("store/README.md", 1, "citation.missing"), got)
        self.assertEqual(stats["good"], 0)

    def test_untracked_files_and_links_out_of_the_repository_are_not_read(self):
        got, _ = self.found()
        self.assertFalse([g for g in got if g[0] in ("store/scratch.md", "store/far.md")], got)

    def test_code_brackets_are_not_citations(self):
        got, _ = self.found()
        self.assertEqual([g for g in got if g[0] == "store/src/clock.py"], [("store/src/clock.py", 1, "citation.section")])

    def test_the_vault_is_never_read_as_a_space(self):
        subprocess.run(["git", "-C", self.vault, "init", "-q"], check=True, capture_output=True)
        self.settings('dir = "."\n')            # a trade whose folder holds the vault as well as its repository
        _, stats = self.found()
        self.assertEqual(stats["repositories"], 1)

    def test_the_command_reports_and_passes(self):
        import citations
        os.environ["FACTORY_TOML"] = self.toml
        self.addCleanup(os.environ.pop, "FACTORY_TOML", None)
        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(citations.main(["citations"], out, err), 0, err.getvalue())
        text = out.getvalue()
        self.assertIn("store/docs/by-path.md:1: citation.path (a finding):", text)
        self.assertIn("7 findings", text)
        out = io.StringIO()
        self.assertEqual(citations.main(["citations", "--json"], out, err), 0)
        doc = json.loads(out.getvalue())
        self.assertEqual((len(doc["findings"]), doc["good"], doc["repositories"]), (7, 1, 1))
        self.assertEqual(citations.count(self.config()), 7, "Health's count")

    def test_factory_check_citations_is_the_command(self):
        import factorycli
        os.environ["FACTORY_TOML"] = self.toml
        self.addCleanup(os.environ.pop, "FACTORY_TOML", None)
        self.assertEqual(factorycli.run("check", ["citations"]), 0)
        self.assertEqual(factorycli.run("check", ["citations", "--nonsense"]), 2)


if __name__ == "__main__":
    unittest.main()
