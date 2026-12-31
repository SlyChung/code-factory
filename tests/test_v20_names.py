"""V20 (K3): the point releases read together. Nothing v19.0 to v19.6 retired (v19.6 retired none) is still named where
an agent or the owner reads: the orchestrator, the readiness review, `factory check vault --ready`, the letter templates
v19.2 retired, the floor passes the loop replaced, the handoff note. One page is held: `method/handoff.md` and its row
in `method/README.md` stay as v19.7 signed them (ruled 2026-12-12; the page goes in a later release with its table
rows). Checked over the charters, subagents and skills (agents/), the method pages, the protocol and templates
(mail/), the README, `factory`'s and the board's usage text and the factory MCP server's tool descriptions. And every command `factory` and `factory board` take is in their usage text,
and every `factory` command in the README's table.

    python3 -m unittest tests.test_v20_names
"""
import ast
import pathlib
import re
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bin"))
sys.path.insert(0, str(ROOT / "hooks"))

RETIRED_TEMPLATES = ("done", "blocked", "verdict", "work-order", "question", "run-request", "inspection", "code-stage",
                     "tests-returned", "rejected-twice", "task-inspection", "mark-built")
RETIRED = {
    "the orchestrator (v19.3)": r"\borchestrator",
    "the readiness review (v19.3)": r"\breadiness (review|check|gate)",
    "`factory check vault --ready` (v19.3)": r"vault --ready",
    "a retired letter template (v19.2)": r"mail/templates/(%s)\.md" % "|".join(RETIRED_TEMPLATES),
    "the handoff note (v19.2)": r"\bhandoff\b",
    "the fresh pass (v19.2)": r"\bfresh pass\b|\bfresh starts\b",
    "the stall pokes (v19.2)": r"\bstall pok",
    "the free-order pass (v19.2)": r"\bfree-order pass\b|\bfree order pass\b",
    "the idle pass (v19.2)": r"\bidle pass\b|\bthe idle count\b",
    "the open pass (V20: it poked the orchestrator)": r"\bopen pass\b",
    "a work-order letter (v19.2)": r"\bwork-order letter|\btyped letters?\b",
    "the kit's claim of a task (v19.2)": r"\bnext_open_task\b|\bhand line\b|\bgrounded again\b",
}


def pages():
    out = sorted(ROOT.glob("agents/**/*.md")) + sorted(ROOT.glob("method/*.md")) + sorted(ROOT.glob("mail/**/*.md"))
    return out + sorted(ROOT.glob("examples/**/*.md")) + [ROOT / "README.md"]


# Held as v19.7 signed it (ruled 2026-12-12): the page itself, and its row in the method index.
HELD_PAGE = "method/handoff.md"


def held(rel, line):
    return rel == HELD_PAGE or (rel == "method/README.md" and "`handoff.md`" in line)


def hits(text, rel=None):
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        if held(rel, line):
            continue
        for what, pattern in RETIRED.items():
            if re.search(pattern, line, re.I):
                out.append((n, what, line.strip()[:120]))
    return out


def tool_texts():
    """{name: description} of every tool the factory MCP server serves, and its instructions."""
    server = ROOT / "factory_mcp" / "server.py"
    tree = ast.parse(server.read_text(encoding="utf-8"))
    out = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and any(
                isinstance(d, ast.Call) and getattr(d.func, "id", None) == "tool" for d in node.decorator_list):
            out[node.name] = ast.get_docstring(node) or ""
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "INSTRUCTIONS" for t in node.targets) \
                and isinstance(node.value, ast.Constant):                   # not the line that puts the name in
            out["INSTRUCTIONS"] = ast.literal_eval(node.value)
    sys.path.insert(0, str(ROOT / "factory_mcp"))
    import figures_tools
    for name, text in figures_tools.DESCRIPTIONS.items():
        out["figures " + name] = text
    return out


class NothingRetiredIsNamed(unittest.TestCase):

    def test_no_page_names_anything_retired(self):
        found = []
        for p in pages():
            for n, what, line in hits(p.read_text(encoding="utf-8"), str(p.relative_to(ROOT))):
                found.append("%s:%d (%s): %s" % (p.relative_to(ROOT), n, what, line))
        self.assertEqual(found, [], "\n".join(found))

    def test_no_retired_template_or_page_is_shipped(self):
        there = [t for t in RETIRED_TEMPLATES if (ROOT / "mail" / "templates" / (t + ".md")).exists()]
        self.assertEqual(there, [])

    def test_the_held_page_is_the_one_v19_7_signed(self):
        import hashlib
        lines = (ROOT / "docs" / "build" / "v19.7" / "files.sha256").read_text(encoding="utf-8").splitlines()
        signed = {line.split()[1]: line.split()[0] for line in lines if line.strip()}
        page = ROOT / HELD_PAGE
        self.assertEqual(hashlib.sha256(page.read_bytes()).hexdigest(), signed[HELD_PAGE],
                         "%s is held as v19.7 signed it, until a later release removes it with its rows" % HELD_PAGE)

    def test_no_usage_text_names_anything_retired(self):
        import board
        import factorycli
        import floor
        texts = {"factory": factorycli.USAGE, "factory board": board.USAGE, "factory order": floor.USAGE}
        texts.update({"board set: %s" % k: v for k, v in list(board.KIT_FIELDS.items())
                      + list(board.SET_ELSEWHERE.items())})
        found = ["%s:%d (%s): %s" % (where, n, what, line) for where, text in texts.items()
                 for n, what, line in hits(text)]
        self.assertEqual(found, [], "\n".join(found))

    def test_no_tool_description_names_anything_retired(self):
        found = ["%s:%d (%s): %s" % (name, n, what, line) for name, text in tool_texts().items()
                 for n, what, line in hits(text)]
        self.assertEqual(found, [], "\n".join(found))


class EveryCommandIsListed(unittest.TestCase):

    def test_factory_usage_lists_every_command(self):
        import factorycli
        listed = set()
        for line in re.findall(r"^  (\S.*?)(?:\s{2,}|$)", factorycli.USAGE, re.M):
            listed |= set(re.findall(r"(?:^|\| )([a-z][a-z-]*)", line))
        missing = [c for c in factorycli.COMMANDS if c not in listed]
        self.assertEqual(missing, [])

    def test_the_readme_table_lists_every_command(self):
        import factorycli
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        start = text.index("| `factory ...` |")
        table = text[start:text.index("\n\n", start)]
        named = set(re.findall(r"`([a-z][a-z-]*)", table))
        missing = [c for c in factorycli.COMMANDS if c not in named]
        self.assertEqual(missing, [])

    def test_board_usage_lists_every_command_in_the_form_it_takes(self):
        import board
        source = (ROOT / "bin" / "board.py").read_text(encoding="utf-8")
        names = sorted(set(re.findall(r'elif name == "([a-z ]+)"', source)))
        missing = [n for n in names if not re.search(r"(^|\| |\s)%s\b" % re.escape(n), board.USAGE, re.M)]
        self.assertEqual(missing, [])
        for form, options in (("done", ("--commit", "--test")), ("stuck", ("--where", "--why")),
                              ("ask", ("--to", "--question", "--where", "--default")), ("wait", ("--on", "--where")),
                              ("withdraw", ("--replaced-by",)), ("met", ("--where",))):
            line = re.search(r"\b%s <[^|]*" % form, board.USAGE)
            self.assertIsNotNone(line, form)
            for option in options:
                self.assertIn(option, line.group(0), "%s: %s" % (form, option))


class Caps(unittest.TestCase):
    """Every charter at or under 1,500 words and every method page and the protocol at or under 2,000, counted as
    `wc -w` counts them."""

    def test_every_page_under_its_cap(self):
        over = []
        for p, cap in ([(p, 1500) for p in sorted(ROOT.glob("agents/*/charter.md"))]
                       + [(p, 2000) for p in sorted(ROOT.glob("method/*.md")) + [ROOT / "mail" / "PROTOCOL.md"]]):
            n = len(p.read_bytes().split())
            if n > cap:
                over.append("%s: %d > %d" % (p.relative_to(ROOT), n, cap))
        self.assertEqual(over, [])


if __name__ == "__main__":
    unittest.main()
