#!/usr/bin/env python3
"""v19.3 (K7): one requirement form, checked by the kit. Standard library only.

A spec requirement is a list item under its section, ending in its block ID `^<section-id>-r<N>`, and reads
one of five forms (the owner's ruling of 2026-12-04): "When <condition>, the <thing> shall <result>", "While <state>, ...",
"Where <feature>, ...", "If <condition>, then the <thing> shall <result>", or "The <thing> shall <result>". At least one indented `example:: when <...>, then <...>` line follows
it (method/spec-system.md). The kit checks every requirement a change adds or changes: `factory spec apply`
(bin/changeorder.py) through check_change(), and every other commit to the vault through its pre-commit hook, which
runs this beside capcheck.

Usage:  python3 reqform.py --staged [--config FACTORY_TOML]
Checks the spec pages staged in the repository the command runs in, against HEAD. spec.requirement_form = "refuse"
(default): a new or changed requirement out of the form refuses the commit (exit 1); "warn": it is reported and the
commit goes on. A requirement that exists unchanged is only ever warned about. Exit 2: the settings cannot be read.
"""
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

SPECS = "Specs"
FORM = ('When <condition>, the <thing> shall <result>", "While <state>, ...", "Where <feature>, ...", '
        '"If <condition>, then the <thing> shall <result>" or "The <thing> shall <result>')
ITEM_RE = re.compile(r"^- (?P<text>.*?)\s*\^(?P<id>[a-z0-9][a-z0-9-]*-r[0-9]+)\s*$")
# Any list item that carries a requirement's ID, whatever its marker or indent: the check sees it, and refuses a new
# one that is not a top-level `- ` item (the review of #45).
ANY_ITEM_RE = re.compile(r"^[ \t]*(?:[-*+]|[0-9]+[.)]) (?P<text>.*?)\s*\^(?P<id>[a-z0-9][a-z0-9-]*-r[0-9]+)\s*$")
FENCE_RE = re.compile(r"^[ \t]{0,3}(`{3,}|~{3,})")
SENTENCE_RES = (re.compile(r"^(?:When|While|Where) (?P<condition>\S.*?), the (?P<thing>\S.*?) shall (?P<result>\S.*)$"),
                re.compile(r"^If (?P<condition>\S.*?), then the (?P<thing>\S.*?) shall (?P<result>\S.*)$"),
                re.compile(r"^The (?P<thing>\S.*?) shall (?P<result>\S.*)$"))
EXAMPLE_RE = re.compile(r"^example::\s*(?P<text>.*)$", re.I)
EXAMPLE_FORM_RE = re.compile(r"^when\b.+\bthen\b.+", re.I)
CHANGE_ORDER_RE = re.compile(r"^# Change order\b", re.I)


def is_change_order(text):
    """A letter whose first heading is `# Change order` (method/change-orders.md): it may run past caps.letter."""
    for line in text.splitlines():
        if line.startswith("# "):
            return bool(CHANGE_ORDER_RE.match(line))
    return False


def fenced(lines):
    """-> the indexes of the lines inside a fenced code block (``` or ~~~), its fence lines included."""
    out, opened = set(), None
    for i, line in enumerate(lines):
        m = FENCE_RE.match(line)
        if opened is None:
            if m:
                opened = m.group(1)
                out.add(i)
        else:
            out.add(i)
            if m and m.group(1)[0] == opened[0] and len(m.group(1)) >= len(opened) and not line.strip()[len(
                    m.group(1)):].strip():
                opened = None
    return out


def items(text):
    """-> {id: {"start": line index, "end": one past its last line, "lines": [its lines]}} of every requirement item:
    a list item ending in `^<id>-r<N>` (any marker, any indent), with the indented lines under it. Fenced code is
    code."""
    lines = text.splitlines()
    code = fenced(lines)
    out, i = {}, 0
    while i < len(lines):
        m = ANY_ITEM_RE.match(lines[i]) if i not in code else None
        if not m:
            i += 1
            continue
        indent = len(lines[i]) - len(lines[i].lstrip())
        j = i + 1
        while (j < len(lines) and j not in code and lines[j].strip()
               and len(lines[j]) - len(lines[j].lstrip()) > indent and not ANY_ITEM_RE.match(lines[j])):
            j += 1
        out[m.group("id")] = {"start": i, "end": j, "lines": lines[i:j]}
        i = j
    return out


def normal(lines):
    """An item or a paragraph as compared: each line stripped, its spaces collapsed, blank lines dropped."""
    return [" ".join(l.split()) for l in lines if l.strip()]


def problems(lines):
    """-> what is wrong with one requirement item (its lines), [] when it fits the form."""
    m = ITEM_RE.match(lines[0]) if lines else None
    text = m.group("text") if m else (lines[0][2:] if lines and lines[0].startswith("- ") else "")
    out = []
    if lines and not m and ANY_ITEM_RE.match(lines[0]):
        out.append("a requirement is a top-level `- ` list item")
    s = next((m for m in (r.match(text.strip()) for r in SENTENCE_RES) if m), None)
    if not s or any(not part.strip(" .;:*_").lower().replace("shall", "").strip()
                    for part in (s.group("thing"), s.group("result"))):
        out.append('not in the form "%s"' % FORM)
    examples = [EXAMPLE_RE.match(l.strip()) for l in lines[1:]]
    examples = [e.group("text").strip() for e in examples if e]
    if not examples:
        out.append("no example: at least one line `example:: when <...>, then <...>` under it")
    elif not any(EXAMPLE_FORM_RE.match(e) for e in examples):
        out.append("no example reads `when <...>, then <...>`")
    return out


def check_change(old_items, new_text):
    """-> (refusals, warnings), each a list of lines. old_items: {id: lines} as the spec held them before the change.
    A requirement new or changed in new_text is checked: a refusal when out of the form. One unchanged is only warned
    about."""
    refusals, warnings = [], []
    for rid, it in items(new_text).items():
        found = problems(it["lines"])
        if not found:
            continue
        before = old_items.get(rid)
        if before is not None and normal(before) == normal(it["lines"]):
            warnings.append("%s: exists out of the form (%s); put it in the form when it is next changed"
                            % (rid, "; ".join(found)))
        else:
            refusals.append("%s: %s" % (rid, "; ".join(found)))
    return refusals, warnings


def _git(*args):
    return subprocess.run(["git"] + list(args), capture_output=True, text=True)


def staged(prefix):
    """-> (refusals, warnings) for the spec pages staged under prefix (a path in the repository, `Specs`)."""
    r = _git("diff", "--cached", "--name-only", "--no-renames", "-z", "--", prefix)
    if r.returncode != 0:
        raise RuntimeError("git diff: %s" % r.stderr.strip())
    paths = [p for p in r.stdout.split("\0") if p.endswith(".md")]
    old_items, new_texts = {}, []
    for p in paths:
        head = _git("show", "HEAD:" + p)
        if head.returncode == 0:
            old_items.update({rid: it["lines"] for rid, it in items(head.stdout).items()})
        now = _git("show", ":" + p)
        if now.returncode == 0:
            new_texts.append(now.stdout)
    refusals, warnings = [], []
    for text in new_texts:
        r, w = check_change(old_items, text)
        refusals += r
        warnings += w
    return refusals, warnings


def spec_prefix(config):
    """The spec folder as a path in the repository the hook runs in: the vault's Specs/ when the vault is inside it."""
    top = _git("rev-parse", "--show-toplevel").stdout.strip()
    specs = os.path.join(config.vault_dir, SPECS)
    if top:
        rel = os.path.relpath(os.path.realpath(specs), os.path.realpath(top))
        if not rel.startswith(".."):
            return rel
    return SPECS


def main(argv):
    import factory_config
    config_path = None
    if "--config" in argv:
        i = argv.index("--config")
        config_path = argv[i + 1] if i + 1 < len(argv) else ""
    try:
        config = factory_config.load(config_path)
        mode = config.spec["requirement_form"]
        refusals, warnings = staged(spec_prefix(config))
    except (factory_config.ConfigError, ValueError, KeyError, TypeError, RuntimeError) as problem:
        print("reqform: cannot check the requirements: %s" % problem)
        return 2
    for w in warnings:
        print("warn: " + w)
    for r in refusals:
        print(("warn: " if mode == "warn" else "refused: ") + r)
    return 1 if refusals and mode == "refuse" else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
