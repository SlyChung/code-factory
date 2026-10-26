"""The deny-list: what must never be committed.

tests/denylist.txt holds the shapes, one regular expression per line, case-insensitive. Lines after a `# [personal]`
header are personal; the rest name the first project. Literal values never go in the repository: they come from the
untracked .denylist.local and, in CI, from the FACTORY_DENYLIST secret, one per line (a line starting `re:` is a
regular expression instead). Every literal is personal.

    personal shapes + literals  must be absent from every file of every commit, every message, every author
    every pattern              must be absent from the kit's generic folders (tests/test_agents.py)
"""
import os
import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def literal_lines():
    lines = []
    local = REPO / ".denylist.local"
    if local.exists():
        lines += local.read_text().splitlines()
    lines += os.environ.get("FACTORY_DENYLIST", "").splitlines()
    return [l.strip() for l in lines if l.strip() and not l.lstrip().startswith("#")]


def patterns(personal_only=False):
    """-> list of compiled patterns. Index order: shapes as listed, then literals."""
    out, personal = [], False
    for line in (REPO / "tests" / "denylist.txt").read_text().splitlines():
        if line.strip().lower() == "# [personal]":
            personal = True
            continue
        if line.strip() and not line.lstrip().startswith("#") and (personal or not personal_only):
            out.append(re.compile(line.strip(), re.IGNORECASE))
    for lit in literal_lines():
        out.append(re.compile(lit[3:] if lit.startswith("re:") else re.escape(lit), re.IGNORECASE))
    return out
