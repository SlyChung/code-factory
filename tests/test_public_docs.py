"""v18.6: the repository reads true to a stranger (claude_code_dev's V18.6 brief, K1, K2 and K5).

  K1  LICENSE is the MIT licence, 2026, SlyChung, and the README links it.
  K2  every relative link in README.md and under docs/ (outside docs/build/, the build record) resolves; every
      `factory` command the README and the field guide show is one `factory` knows; the README is under 1,200 words,
      has one picture, and its quick start is what tests/test_toy_factory.py walks, or it says what that test leaves
      out.
  K5  SECURITY.md and CONTRIBUTING.md are there, and say what the brief asks.

    python3 -m unittest tests.test_public_docs
"""
import os
import re
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "bin"))

MIT = ("Permission is hereby granted, free of charge, to any person obtaining a copy",
       "The above copyright notice and this permission notice shall be included in all",
       'THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND')


def read(rel):
    with open(os.path.join(REPO, rel), encoding="utf-8") as h:
        return h.read()


def without_code(text):
    """The text with fenced blocks and code spans blanked, so a link inside an example is not taken as a link."""
    text = re.sub(r"^```.*?^```", "", text, flags=re.S | re.M)
    return re.sub(r"`[^`\n]*`", "", text)


def links(text):
    """Every link target in Markdown text: [x](target), ![x](target), and <img src="target">."""
    body = without_code(text)
    found = re.findall(r"!?\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)", body)
    found += re.findall(r"<img[^>]*\bsrc=\"([^\"]+)\"", body)
    return found


def broken_links(path, text):
    """-> the relative links in text, written in the file at path, that name no file or folder in the tree."""
    out = []
    for target in links(text):
        if re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I) or target.startswith("#"):
            continue
        rel = target.split("#", 1)[0]
        if not rel:
            continue
        where = os.path.normpath(os.path.join(os.path.dirname(path), rel))
        if not where.startswith(REPO + os.sep) or not os.path.exists(where):
            out.append(target)
    return out


def shown_commands(text):
    """-> each `factory ...` form the text shows: in a code span or a fenced line beginning `factory `, and the first
    column of a table headed `factory ...`. Each form as its words up to the first argument."""
    forms = re.findall(r"`factory ([^`]+)`", text)
    forms += re.findall(r"^\s*factory ([^\n#]+)", "\n".join(re.findall(r"^```[a-z]*\n(.*?)^```", text, re.S | re.M)), re.M)
    rows = text.split("\n")
    for i, row in enumerate(rows):
        if re.match(r"^\|\s*`factory \.\.\.`\s*\|", row):
            for line in rows[i + 2:]:
                if not line.startswith("|"):
                    break
                forms += re.findall(r"`([^`]+)`", line.split("|")[1])
    out = []
    for form in forms:
        words = []
        for word in re.split(r"[\s,|]+", form.strip()):
            if not re.fullmatch(r"[a-z][a-z-]*", word):
                break
            words.append(word)
        if words:
            out.append(" ".join(words))
    return out


def unknown_commands(text):
    """-> the shown forms whose command `factory` does not know, or whose words its usage does not hold in order."""
    import factorycli
    usage = " ".join(factorycli.USAGE.split())
    out = []
    for form in shown_commands(text):
        if form.split()[0] not in factorycli.COMMANDS:
            out.append(form)
        elif not re.search(r"(^|[\s|])%s($|[\s|\[<])" % re.escape(form), usage):
            out.append(form)
    return out


def words(text):
    return len(re.sub(r"<[^>]+>", " ", text).split())


class TheCheckers(unittest.TestCase):
    """The checks themselves find what they look for."""

    def test_a_broken_link_is_found_and_a_good_one_is_not(self):
        text = "[a](docs/field-guide.md) [b](docs/nosuch.md) ![c](nosuch.png) [d](https://x.example) [e](#top) `[f](gone.md)`"
        self.assertEqual(broken_links(os.path.join(REPO, "README.md"), text), ["docs/nosuch.md", "nosuch.png"])

    def test_an_unknown_command_is_found_and_a_known_one_is_not(self):
        text = "`factory up` `factory frobnicate` `factory mail sweep --apply` `factory mail shred`\n\n" \
               "```sh\nfactory init --yes\nfactory teleport\n```\n\n" \
               "| `factory ...` | does |\n| --- | --- |\n| `runs`, `deny <id>` | x |\n| `explode` | y |\n"
        self.assertEqual(sorted(unknown_commands(text)), ["explode", "frobnicate", "mail shred", "teleport"])


class License(unittest.TestCase):
    def test_license_is_mit_2026_slychung(self):
        self.assertTrue(os.path.exists(os.path.join(REPO, "LICENSE")), "no LICENSE at the root")
        text = read("LICENSE")
        self.assertTrue(text.startswith("MIT License"), text[:40])
        self.assertIn("Copyright (c) 2026 SlyChung", text)
        for line in MIT:
            self.assertIn(line, text)

    def test_the_readme_names_and_links_it(self):
        text = read("README.md")
        self.assertIn("LICENSE", links(text))
        self.assertRegex(text, r"\bMIT\b")
        self.assertNotIn("Private for now", text)


class Readme(unittest.TestCase):
    def setUp(self):
        self.text = read("README.md")

    def test_under_1200_words(self):
        self.assertLess(words(self.text), 1200)

    def test_one_picture_of_the_dashboard(self):
        pictures = [t for t in links(self.text) if t.lower().endswith((".png", ".jpg", ".webp", ".svg"))]
        self.assertEqual(len(pictures), 1, pictures)

    def test_it_says_what_it_is_not_and_how_it_is_built(self):
        flat = " ".join(self.text.split())
        for phrase in ("CHANGELOG.md", "docs/build/", "Claude Code", "the first factory"):
            self.assertIn(phrase, flat)

    def test_the_quick_start_is_what_the_toy_factorys_test_walks(self):
        toy = read(os.path.join("examples", "toy-factory", "README.md"))
        walked = "\n".join(re.findall(r"^```sh\n(.*?)^```", toy, re.S | re.M))
        block = re.findall(r"^```sh\n(.*?)^```", self.text, re.S | re.M)
        self.assertEqual(len(block), 1, "one quick-start block")
        flat = " ".join(self.text.split())
        self.assertIn("tests/test_toy_factory.py", flat)
        for line in filter(None, (l.strip() for l in block[0].splitlines())):
            if line.startswith(("git clone", "cd ")):
                self.assertIn("the clone", flat, "the README says the test does not cover the clone")
                continue
            self.assertIn(line.replace("./install.sh", '"$KIT/install.sh"'), walked, line)


class Links(unittest.TestCase):
    def test_every_relative_link_resolves(self):
        pages = ["README.md", "SECURITY.md", "CONTRIBUTING.md"]
        for root, dirs, files in os.walk(os.path.join(REPO, "docs")):
            dirs[:] = [d for d in dirs if os.path.join(root, d) != os.path.join(REPO, "docs", "build")]
            pages += [os.path.relpath(os.path.join(root, f), REPO) for f in files if f.endswith(".md")]
        for rel in pages:
            path = os.path.join(REPO, rel)
            if not os.path.exists(path):
                continue
            with self.subTest(page=rel):
                self.assertEqual(broken_links(path, read(rel)), [])


class Commands(unittest.TestCase):
    def test_every_command_the_readme_and_field_guide_show_is_one_factory_knows(self):
        for rel in ("README.md", os.path.join("docs", "field-guide.md")):
            with self.subTest(page=rel):
                text = read(rel)
                self.assertTrue(shown_commands(text))
                self.assertEqual(unknown_commands(text), [])


class AroundIt(unittest.TestCase):
    def test_security_says_report_privately_through_github(self):
        text = " ".join(read("SECURITY.md").split())
        self.assertIn("private vulnerability reporting", text.lower())
        for part in ("fence", "hooks", "dashboard"):
            self.assertIn(part, text)
        self.assertNotRegex(text, r"[\w.+-]+@[\w-]+\.[\w.]+")

    def test_contributing_points_at_the_rules(self):
        text = " ".join(read("CONTRIBUTING.md").split())
        for phrase in ("CLAUDE.md", "Tests first", "Generic means generic", "Real counts"):
            self.assertIn(phrase, text)
        self.assertIn("issue", text.lower())


if __name__ == "__main__":
    unittest.main()
