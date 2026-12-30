#!/usr/bin/env python3
"""changeorder.py -- v19.3 (K6): a change order is a list of deltas to the spec, applied whole or not at all.
Standard library only. The form is method/change-orders.md:

  # Change order                       the letter's first heading; prose before the first section is not applied
  ## <page>#^<section block ID>        one section of a spec page (`(new)` after it: a section the change adds)
  ### Heading                          a new section's heading, one line
  ### Added                            requirement items, each with its example lines; an item with no ID takes the next
  ### Changed                          `Old:` the item as the spec holds it, `New:` the item as it is to read
  ### Removed                          each item as the spec holds it
  ### Prose                            `Old:` paragraphs as the spec holds them, `New:` what replaces them (no Old: added)

`factory spec apply <change-order> [--dry-run]` (the vault's, or the owner's) checks every delta against the spec and
every requirement it adds or changes against the form (hooks/capcheck/reqform.py, spec.requirement_form). Any delta
that does not apply refuses the whole change order, with a reply the vault forwards; otherwise the pages are written and
committed alone in the vault's repository, through its pre-commit hook, the commit's last paragraph listing what moved
as trailers (moved() reads them; the planner's spec job carries the list):

  Change-order: <mailbox>/<letter>
  Sections: <block>, ...
  Added: <requirement>, ... | none
  Changed: ...
  Removed: ...
  Moved: <every requirement added, changed or removed>, ... | none
"""
import os
import re
import subprocess
import sys
import time

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _p in (os.path.join(KIT, "hooks"), os.path.join(KIT, "hooks", "capcheck")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import names as naming  # noqa: E402
import reqform  # noqa: E402

SPECS = reqform.SPECS
SECTION_RE = re.compile(r"^## (?:\[\[)?(?P<page>[^#\]\n]+?)#\^(?P<block>[a-z0-9][a-z0-9-]*)(?:\]\])?"
                        r"(?P<new>\s+\(new\))?\s*$")
PART_RE = re.compile(r"^### (?P<part>heading|added|changed|removed|prose)\s*$", re.I)
MARK_RE = re.compile(r"^\**(?P<mark>old|new):\**\s*$", re.I)
HEADER_RE = re.compile(r"^\*\*(?P<key>[A-Za-z ]+):\*\*\s*(?P<value>.*?)\s*$")
HEADING_RE = re.compile(r"^(#{1,6}) ")
TRAILERS = ("Change-order", "Sections", "Added", "Changed", "Removed", "Moved", "Replaces", "Gap", "Digest")
ASKING = "a vault update: a change order, applied whole with factory spec apply"


class Refused(Exception):
    """The change order changes nothing; the text says why, in a form the vault can send back."""


# ---------------------------------------------------------------- reading the form

def headers(text):
    out = {}
    for line in text.splitlines():
        if reqform.CHANGE_ORDER_RE.match(line):
            break
        m = HEADER_RE.match(line)
        if m:
            out.setdefault(m.group("key").strip().lower(), m.group("value"))
    return out


def is_change_order(text):
    return reqform.is_change_order(text)


def _items(lines, where, problems):
    """Requirement items: a `- ` line and the indented lines under it; blank lines between items."""
    out = []
    for line in lines:
        if not line.strip():
            continue
        if line.startswith("- "):
            out.append([line.rstrip()])
        elif line[:1] in (" ", "\t") and out:
            out[-1].append(line.rstrip())
        else:
            problems.append("%s: %r is not part of a requirement item (`- <sentence> ^<id>`, then its indented "
                            "`example::` lines)" % (where, line.strip()[:60]))
    return out


def _marked(lines, where, problems):
    """-> [(mark, lines)] of the `Old:` and `New:` blocks, their blank edges trimmed."""
    out = []
    for line in lines:
        m = MARK_RE.match(line.strip())
        if m:
            out.append((m.group("mark").lower(), []))
        elif out:
            out[-1][1].append(line.rstrip())
        elif line.strip():
            problems.append("%s: text before its first `Old:` or `New:`" % where)
    trimmed = []
    for mark, block in out:
        while block and not block[0].strip():
            block.pop(0)
        while block and not block[-1].strip():
            block.pop()
        trimmed.append((mark, block))
    return trimmed


def item_id(item):
    m = reqform.ITEM_RE.match(item[0]) if item else None
    return m.group("id") if m else None


def parse(text):
    """-> {"subject", "from", "sections": [{page, block, new, heading, added, changed, removed, prose}]}. A form that
    cannot be read refuses the whole change order."""
    if not is_change_order(text):
        raise Refused("this is no change order: its first heading is not `# Change order` (method/change-orders.md)")
    lines = text.splitlines()
    start = next(i for i, l in enumerate(lines) if reqform.CHANGE_ORDER_RE.match(l))
    problems, sections, cur, part = [], [], None, None
    code = {i - start - 1 for i in reqform.fenced(lines) if i > start}   # the review of #45: a fence's `#` is code
    for k, line in enumerate(lines[start + 1:]):
        if k in code and cur is not None and part is not None:
            cur["raw"][part].append(line)
            continue
        m = SECTION_RE.match(line)
        if m:
            cur = {"page": m.group("page").strip(), "block": m.group("block"), "new": bool(m.group("new")),
                   "raw": {}}
            sections.append(cur)
            part = None
            continue
        if line.startswith("## "):
            problems.append("%r: a section is named `## <page>#^<section block ID>`" % line[:60])
            cur = None
            continue
        if cur is None:
            continue                          # the prose before the first section says why; it is not applied
        p = PART_RE.match(line)
        if p:
            part = p.group("part").lower()
            if part in cur["raw"]:
                problems.append("^%s: `### %s` twice" % (cur["block"], p.group("part")))
            cur["raw"].setdefault(part, [])
        elif line.startswith("#"):
            problems.append("^%s: %r is no part (Heading, Added, Changed, Removed, Prose)" % (cur["block"], line[:60]))
        elif part is None:
            if line.strip():
                problems.append("^%s: text before its first part (`### Added`, ...)" % cur["block"])
        else:
            cur["raw"][part].append(line)
    if not sections:
        problems.append("it names no section: `## <page>#^<section block ID>`")
    seen = {}
    for s in sections:
        where = "^%s" % s["block"]
        raw = s.pop("raw")
        s["heading"] = None
        if s["new"] and naming.requirement_of(s["block"] + "-r1"):      # v2.0.0 (K4): its requirements would read as the board's own
            problems.append("%s: a new section's ID does not read as a goal's or a task's (p3-clock, t212)" % where)
        if s["new"]:
            heading = [l.strip() for l in raw.get("heading", []) if l.strip()]
            if len(heading) != 1:
                problems.append("%s (new): `### Heading` holds the new section's heading, one line" % where)
            else:
                s["heading"] = heading[0].lstrip("#").strip()
        elif "heading" in raw:
            problems.append("%s: `### Heading` is for a new section only (`(new)` after its name)" % where)
        s["added"] = _items(raw.get("added", []), where + " Added", problems)
        s["removed"] = _items(raw.get("removed", []), where + " Removed", problems)
        s["changed"], s["prose"] = [], []
        blocks = _marked(raw.get("changed", []), where + " Changed", problems)
        for i in range(0, len(blocks), 2):
            pair = blocks[i:i + 2]
            if len(pair) != 2 or pair[0][0] != "old" or pair[1][0] != "new":
                problems.append("%s Changed: each change is `Old:` then `New:`, one requirement item each" % where)
                break
            old = _items(pair[0][1], where + " Changed", problems)
            new = _items(pair[1][1], where + " Changed", problems)
            if len(old) != 1 or len(new) != 1:
                problems.append("%s Changed: `Old:` and `New:` hold one requirement item each" % where)
                continue
            rid = item_id(old[0])
            if rid is None:
                problems.append("%s Changed: the old item ends in its ID, `^%s-r<N>`" % (where, s["block"]))
                continue
            if item_id(new[0]) is None:
                new[0][0] = "%s ^%s" % (new[0][0], rid)
            elif item_id(new[0]) != rid:
                problems.append("%s Changed: a changed requirement keeps its ID (%s, not %s)" % (
                    where, rid, item_id(new[0])))
            s["changed"].append((old[0], new[0]))
        old = None
        for mark, block in _marked(raw.get("prose", []), where + " Prose", problems):
            if mark == "old":
                if old is not None:
                    problems.append("%s Prose: `Old:` twice with no `New:` between" % where)
                old = block
            else:
                problems += _prose_problems(block, where)
                s["prose"].append((old, block))
                old = None
        if old is not None:
            problems.append("%s Prose: an `Old:` with no `New:` after it (an empty `New:` removes it)" % where)
        for item in s["removed"]:
            if item_id(item) is None:
                problems.append("%s Removed: each item as the spec holds it, ending in its ID" % where)
        if not (s["added"] or s["changed"] or s["removed"] or s["prose"] or s["new"]):
            problems.append("%s: names no change" % where)
        ids = [item_id(i) for i in s["added"]] + [item_id(o) for o, _ in s["changed"]] + [item_id(i) for i in s["removed"]]
        for rid in [r for r in ids if r]:
            if not rid.startswith(s["block"] + "-r"):
                problems.append("%s: %s is no requirement of this section (its IDs are ^%s-r<N>)" % (where, rid, s["block"]))
            if rid in seen:
                problems.append("%s: %s is named twice" % (where, rid))
            seen[rid] = True
    h = headers(text)
    gaps = [g.strip() for g in (h.get("gap") or "").split(",") if g.strip()]       # v19.3 (K8)
    problems += ["**Gap:** %r is no gap's name (like gap115 or p3-t212-gap115, several by commas)" % g for g in gaps
                 if naming.number_in("gaps", g) is None]
    if problems:
        raise Refused(problems)
    return {"subject": h.get("subject") or "", "from": h.get("from") or "", "sections": sections,
            "gaps": list(dict.fromkeys(gaps))}


# ---------------------------------------------------------------- applying it to the pages

def spec_pages(vault):
    """-> {page title: [paths in the vault]} of every page under Specs/."""
    out = {}
    for d, dirs, files in os.walk(os.path.join(vault, SPECS)):
        dirs[:] = sorted(x for x in dirs if not x.startswith("."))
        for f in sorted(files):
            if f.endswith(".md"):
                out.setdefault(f[:-3], []).append(os.path.relpath(os.path.join(d, f), vault).replace(os.sep, "/"))
    return out


def _state_lines(lines, block):
    pat = re.compile(r"^state::.*\^%s\s*$" % re.escape(block))
    code = reqform.fenced(lines)
    return [i for i, l in enumerate(lines) if i not in code and pat.match(l)]


def _state_line(lines, block):
    found = _state_lines(lines, block)
    return found[0] if found else None


def _section(lines, block):
    """-> (state line index, end of the section's own body: the next heading outside fenced code) or None."""
    i = _state_line(lines, block)
    if i is None:
        return None
    code = reqform.fenced(lines)
    j = i + 1
    while j < len(lines) and (j in code or not HEADING_RE.match(lines[j])):
        j += 1
    return i, j


def _requirements(lines, block, lo, hi):
    return {rid: it for rid, it in reqform.items("\n".join(lines)).items()
            if rid.startswith(block + "-r") and lo <= it["start"] < hi}


def _paragraphs(lines, lo, hi):
    """-> [(start, end)] of the prose in lines[lo:hi]: runs of non-blank lines that are no requirement item (fenced
    code is prose)."""
    code = reqform.fenced(lines)
    item = lambda k: k not in code and reqform.ITEM_RE.match(lines[k])  # noqa: E731
    out, i = [], lo
    while i < hi:
        if not lines[i].strip():
            i += 1
            continue
        if item(i):
            i += 1
            while i < hi and lines[i].strip() and lines[i][:1] in (" ", "\t"):
                i += 1
            continue
        j = i
        while j < hi and lines[j].strip() and not item(j):
            j += 1
        out.append((i, j))
        i = j
    return out


def _paras_of(block_lines):
    out, cur = [], []
    for line in block_lines + [""]:
        if line.strip():
            cur.append(line)
        elif cur:
            out.append(" ".join(reqform.normal(cur)))
            cur = []
    return out


def _put_block(lines, at, block):
    """Insert block at index at, with one blank line on each side where there is text."""
    new = list(block)
    if at > 0 and lines[at - 1].strip():
        new = [""] + new
    if at < len(lines) and lines[at].strip():
        new = new + [""]
    lines[at:at] = new


def _shown(item):
    return "\n".join("    " + l for l in item)


def _rnum(rid):
    return int(rid.rsplit("-r", 1)[1])


def _sorted(ids):
    return sorted(set(ids), key=lambda r: (r.rsplit("-r", 1)[0], _rnum(r)))


def _built(lines, block):
    """The owner's ruling (2026-12-04): a section whose state line reads built or pending is built: a change waits in a
    pending callout until its task is done (method/spec-system.md)."""
    i = _state_line(lines, block)
    return i is not None and re.match(r"^state::\s*(built|pending)\b", lines[i]) is not None


def _bare(item):
    """An item's lines without its block ID: a block ID is on one line of the vault (fleetcheck's block.duplicate)."""
    return [re.sub(r"\s*\^[a-z0-9][a-z0-9-]*-r[0-9]+\s*$", "", item[0])] + list(item[1:])


def _callout(name, done):
    """The pending callout for one section's deltas, as applied in place (done: added, changed, removed, prose)."""
    out = ["> [!pending] change order %s" % name]
    for rid, item in done["added"]:
        out += ["> Added, as %s:" % rid] + ["> " + l for l in _bare(item)]
    for rid, item in done["changed"]:
        out += ["> Changed, %s, to read:" % rid] + ["> " + l for l in _bare(item)]
    for rid in done["removed"]:
        out.append("> Removed: %s" % rid)
    for old, new in done["prose"]:
        if new:
            out += ["> Prose, %s:" % ("to read" if old is not None else "added")] + ["> " + l for l in new]
        else:
            out += ["> Prose removed:"] + ["> " + l for l in old]
    return out


def _pend(lines, block, callout):
    """Write a built section's callout at the end of its body, its state line to pending; the built text stays."""
    i, j = _section(lines, block)
    lines[i] = re.sub(r"^state::\s*built\b", "state:: pending", lines[i])
    while j > i + 1 and not lines[j - 1].strip():
        j -= 1
    _put_block(lines, j, callout)


def _apply_section(lines, s, page, problems, moved, done=None, old_tags=(), gone=()):
    where = "^%s (%s)" % (s["block"], page)
    done = done if done is not None else {}
    for k in ("added", "changed", "removed", "prose"):
        done.setdefault(k, [])
    if s["new"]:
        if any(l.rstrip().endswith("^" + s["block"]) for l in lines):
            problems.append("%s: a new section, but the page already has ^%s" % (where, s["block"]))
            return
        level = next((lines[i - 1].split(" ", 1)[0] for i, l in enumerate(lines)
                      if i and l.startswith("state::") and HEADING_RE.match(lines[i - 1])), "##")
        while lines and not lines[-1].strip():
            lines.pop()
        lines += ["", "%s %s" % (level, s["heading"]), "state:: planned ^%s" % s["block"]]
    found = _section(lines, s["block"])
    if found is None:
        problems.append("%s: the page has no section ^%s (a state line ending in it)" % (where, s["block"]))
        return
    if len(_state_lines(lines, s["block"])) > 1:
        problems.append("%s: ^%s is on more than one section of the page: give each its own block ID first" % (
            where, s["block"]))
        return
    for old in s["removed"]:
        rid = item_id(old)
        lo, hi = _section(lines, s["block"])
        have = _requirements(lines, s["block"], lo, hi).get(rid)
        if have is None:
            problems.append("%s: %s, to remove, is not in the section" % (where, rid))
        elif reqform.normal(have["lines"]) != reqform.normal(old):
            problems.append("%s: %s, to remove, does not match the spec, which holds:\n%s" % (
                where, rid, _shown(have["lines"])))
        else:
            del lines[have["start"]:have["end"]]
            moved["removed"].append(rid)
            done["removed"].append(rid)
    for old, new in s["changed"]:
        rid = item_id(old)
        lo, hi = _section(lines, s["block"])
        have = _requirements(lines, s["block"], lo, hi).get(rid)
        if have is None:
            problems.append("%s: %s, to change, is not in the section" % (where, rid))
        elif reqform.normal(have["lines"]) != reqform.normal(old):
            problems.append("%s: %s: the old text does not match the spec, which holds:\n%s" % (
                where, rid, _shown(have["lines"])))
        else:
            lines[have["start"]:have["end"]] = new
            if reqform.normal(old) != reqform.normal(new):
                moved["changed"].append(rid)
                done["changed"].append((rid, new))
    for old, new in s["prose"]:
        lo, hi = _section(lines, s["block"])
        paras = _paragraphs(lines, lo + 1, hi)
        done["prose"].append((old, new))
        if old is None:
            first_item = min([it["start"] for it in _requirements(lines, s["block"], lo, hi).values()] or [hi])
            before = [p for p in paras if p[1] <= first_item]
            at = before[-1][1] if before else lo + 1
            _put_block(lines, at, new)
            continue
        want = _paras_of(old)
        texts = [" ".join(reqform.normal(lines[a:b])) for a, b in paras]
        hit = next((k for k in range(len(texts) - len(want) + 1) if texts[k:k + len(want)] == want), None)
        if not want or hit is None:
            problems.append("%s: the old prose is not in the section, which holds:\n%s" % (
                where, "\n".join("    " + t for t in texts) or "    (no prose)"))
            continue
        a, b = paras[hit][0], paras[hit + len(want) - 1][1]
        if new:
            lines[a:b] = new
        else:
            del lines[a:b]
            if a < len(lines) and not lines[a].strip() and a > 0 and not lines[a - 1].strip():
                del lines[a]
    if s["added"]:
        lo, hi = _section(lines, s["block"])
        have = _requirements(lines, s["block"], lo, hi)
        taken = [_rnum(r) for r in have] + [_rnum(r) for r in moved["removed"] if r.startswith(s["block"] + "-r")]
        taken += [int(n) for n in re.findall(r"\^%s-r([0-9]+)\b" % re.escape(s["block"]), "\n".join(lines))]
        taken += [int(n) for l in lines if l.startswith(">")      # the fourth review of #45 (3): an ID a pending
                  for n in re.findall(r"\b%s-r([0-9]+)\b" % re.escape(s["block"]), l)]   # callout names is taken
        taken += [_rnum(item_id(i)) for i in s["added"] if item_id(i)]
        block = []
        for item in s["added"]:
            rid = item_id(item)
            if rid is None:
                n = max(taken + [0]) + 1
                while "%s-r%d" % (s["block"], n) in old_tags or "%s-r%d" % (s["block"], n) in gone:          # v2.0.0 (K5): an old test's tag is no new requirement's name
                    n += 1
                rid = "%s-r%d" % (s["block"], n)
                taken.append(_rnum(rid))
                item = ["%s ^%s" % (item[0].rstrip(), rid)] + item[1:]
            elif rid in have or any(l.rstrip().endswith("^" + rid) for l in lines):
                problems.append("%s: %s, to add, is already in the page" % (where, rid))
                continue
            elif rid in old_tags:
                problems.append("%s: %s, to add, is an old test's tag (Board/Old tags.md): take another number" % (where, rid))
                continue
            elif rid in gone:
                problems.append("%s: %s, to add, is one the spec dropped, and a task or a test bears its name still: take another number" % (
                    where, rid))
                continue
            block += item
            moved["added"].append(rid)
            done["added"].append((rid, item))
        if have:
            at = max(it["end"] for it in have.values())
            lines[at:at] = block
        else:
            at = hi
            while at > lo + 1 and not lines[at - 1].strip():
                at -= 1
            _put_block(lines, at, block)


def plan(vault, order, mode="refuse", name="(this change order)"):
    """-> ({page path: new text}, {"added", "changed", "removed", "moved", "sections", "replaces"}, warnings); any delta
    that does not apply, or a requirement out of the form while mode is "refuse", raises Refused with every reason.
    The owner's ruling (2026-12-04): every delta is tried in place (the checks, the IDs, the form); a built section's
    are then written as a pending callout instead, and its changed and removed requirements are `replaces`."""
    import specreqs
    pages, old, gone = spec_pages(vault), specreqs.listed_old(vault), specreqs.gone(vault)
    problems, texts, old_items, eols, first = [], {}, {}, {}, {}
    moved = {"added": [], "changed": [], "removed": []}
    tried = []
    for s in order["sections"]:
        found = pages.get(s["page"]) or []
        if len(found) != 1:
            problems.append("^%s: %s" % (s["block"], "no spec page %r under %s/" % (s["page"], SPECS) if not found
                                         else "%r names more than one page (%s)" % (s["page"], ", ".join(found))))
            continue
        rel = found[0]
        if os.path.islink(os.path.join(vault, rel)):
            problems.append("^%s: %s is a link, not a page of the vault's own: a change order writes no page through "
                            "a link" % (s["block"], rel))
            continue
        if rel not in texts:
            with open(os.path.join(vault, rel), "rb") as h:
                raw = h.read().decode("utf-8")
            eols[rel] = "\r\n" if "\r\n" in raw else "\n"           # a page keeps its line endings
            texts[rel] = raw.replace("\r\n", "\n")
            first[rel] = texts[rel]
            old_items.update({rid: it["lines"] for rid, it in reqform.items(texts[rel]).items()})
        lines = texts[rel].splitlines()
        done = {}
        _apply_section(lines, s, s["page"], problems, moved, done, old, gone)
        texts[rel] = "\n".join(lines) + "\n"
        tried.append((s, rel, done))
    warnings = []
    for rel, text in texts.items():
        refusals, warned = reqform.check_change(old_items, text)
        warnings += warned
        if mode == "refuse":
            problems += ["%s: %s" % (rel, r) for r in refusals]
        else:
            warnings += refusals
    if not problems and all([l.rstrip() for l in texts[r].splitlines()] == [l.rstrip() for l in first[r].splitlines()]
                            for r in texts):
        problems.append("it changes nothing in the spec: every delta is already as the spec stands")
    if problems:
        raise Refused(problems)
    real, replaces = {}, []
    for s, rel, done in tried:
        lines = real.setdefault(rel, first[rel].splitlines())
        if not s["new"] and _built(first[rel].splitlines(), s["block"]):
            _pend(lines, s["block"], _callout(name, done))
            replaces += [rid for rid, _ in done["changed"]] + list(done["removed"])
        else:
            _apply_section(lines, s, s["page"], [], {"added": [], "changed": [], "removed": []}, None, old, gone)
    texts = {r: ("\n".join(real[r]) + "\n").replace("\n", eols[r]) for r in texts}
    result = {k: _sorted(v) for k, v in moved.items()}
    result["replaces"] = _sorted(replaces)
    result["moved"] = _sorted(moved["added"] + moved["changed"] + moved["removed"])
    result["sections"] = list(dict.fromkeys(s["block"] for s in order["sections"]))
    return texts, result, warnings


# ---------------------------------------------------------------- the command

def refusal(rel, problems):
    """The reply the vault sends the change order's author: nothing changed, and every reason."""
    if isinstance(problems, str):
        problems = [problems]
    return ("The change order %s was not applied: nothing in the spec changed. Put each of these right and send it "
            "again, against the spec as it stands (method/change-orders.md):\n\n%s" % (
                rel, "\n".join("- " + p for p in problems)))


def resolve(config, name):
    """-> (its path, its name in the mail folder): a change order in the mail folder, by path or by its name in the
    vault's mailbox (or its handled/)."""
    corr = os.path.realpath(config.correspondence)
    box = config.mailbox(config.vault_stem)
    if os.path.isabs(name):
        tries = [name]
    else:
        tries = [os.path.abspath(name), os.path.join(corr, name), os.path.join(corr, box, name),
                 os.path.join(corr, box, config.layout["handled"], name)]
    for t in tries:
        if os.path.isfile(t):
            real = os.path.realpath(t)
            if not real.startswith(corr + os.sep):
                raise Refused("%s is outside the mail folder: a change order arrives in the vault's mailbox" % name)
            return real, os.path.relpath(real, corr).replace(os.sep, "/")
    raise Refused("no change order %s in the mail folder (%s)" % (name, corr))


def _git(vault, *args, env=None):
    return subprocess.run(["git", "-C", vault, "-c", "user.name=factory", "-c", "user.email=factory@localhost"]
                          + list(args), capture_output=True, text=True, env=env)


def digest(text):
    """The third review of #45 (the second review's spec 3): what makes a change order the same one again is what it
    says, from its `# Change order` heading on (the letter's header lines aside), not its file name."""
    import hashlib
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    m = re.search(r"^# Change order\b", text, re.M)
    body = text[m.start():] if m else text
    return hashlib.sha256("\n".join(l.rstrip() for l in body.strip().split("\n")).encode("utf-8")).hexdigest()[:16]


def message(order, rel, result, digested=None):
    def line(key, ids):
        return "%s: %s" % (key, ", ".join(ids) if ids else "none")
    subject = " ".join((order["subject"] or os.path.basename(rel)).split())[:60]
    return "\n".join(["spec: change order, %s" % subject, "",
                      "From %s; applied whole by `factory spec apply` (method/change-orders.md)." % (
                          order["from"] or "its sender"), "",
                      "Change-order: %s" % rel, "Sections: %s" % ", ".join(result["sections"]),
                      line("Added", result["added"]), line("Changed", result["changed"]),
                      line("Removed", result["removed"]), line("Moved", result["moved"]),
                      line("Replaces", result.get("replaces") or [])]
                     + (["Gap: %s" % ", ".join(result["gaps"])] if result.get("gaps") else [])
                     + (["Digest: %s" % digested] if digested else []))


def carried_warnings(rec, removed):
    """The review of #45 (spec 9): a requirement removed from the spec that a task still lists is
    flagged; the planner's start names it with its tasks, and the planner changes them."""
    import floor
    return ["%s, removed, is carried by %s: the planner is told, and changes %s" % (
        rid, ", ".join(tasks), "it" if len(tasks) == 1 else "them")
        for rid, tasks in floor.carriers(rec, removed).items() if tasks]


def put(path, data):
    """A page's bytes, written beside it and moved into place (os.replace): a reader, or a kill, sees the old page or
    the new one, never part of one. A temporary file a kill leaves is named .<page>.changeorder and is never a page."""
    tmp = os.path.join(os.path.dirname(path), "." + os.path.basename(path) + ".changeorder")
    with open(tmp, "wb") as h:
        h.write(data)
        h.flush()
        os.fsync(h.fileno())
    os.replace(tmp, path)


ANY_LIST_ITEM_RE = re.compile(r"^[ \t]*(?:[-*+]|[0-9]+[.)]) ")


def _prose_problems(block, where):
    """The review of #45 (spec 9): a Prose `New:` is prose. A requirement in it would escape Added, the form's count and
    Moved; a heading would cut the section. Fenced code is prose, whatever it holds."""
    out, code = [], reqform.fenced(block)
    for i, line in enumerate(block):
        if i in code:
            continue
        if HEADING_RE.match(line):
            out.append("%s Prose: `New:` carries a heading (%s): a new part of the page is its own section, "
                       "`## <page>#^<block> (new)`" % (where, line.strip()))
        elif reqform.ANY_ITEM_RE.match(line) or (ANY_LIST_ITEM_RE.match(line) and re.search(r"\bshall\b", line)):
            out.append("%s Prose: `New:` carries a requirement (%s): a requirement goes under `### Added`"
                       % (where, line.strip()[:80]))
    return out


def apply(config, name, now=None, dry=False):
    """Apply one change order whole, commit it alone, -> {"commit", "added", "changed", "removed", "moved", "sections",
    "warnings", "letter"}; or raise Refused with the reply to send its author, nothing changed."""
    path, rel = resolve(config, name)
    vault = config.vault_dir
    now = time.time() if now is None else now
    with open(path, encoding="utf-8", errors="replace") as h:
        text = h.read()
    try:
        order = parse(text)
    except Refused as why:
        raise Refused(refusal(rel, why.args[0]))
    if not os.path.isdir(os.path.join(vault, ".git")):
        raise Refused(refusal(rel, "the vault has no git repository to commit the change order in"))
    import board
    with board.locked(vault):
        done = applied(vault, rel, digest(text))
        if done:
            raise Refused(refusal(rel, "it was applied already, in the vault's commit %s: a change order is applied "
                                       "once" % done[:12]))
        named = spec_pages(vault)
        dirty = sorted({p for s in order["sections"] for p in named.get(s["page"]) or []
                        if _git(vault, "diff", "--quiet", "HEAD", "--", p).returncode != 0})
        if dirty:
            raise Refused(refusal(rel, ["%s has an edit not committed: commit it or put it back first" % p
                                        for p in dirty]))
        try:
            texts, result, warnings = plan(vault, order, config.spec["requirement_form"],
                                           os.path.basename(rel)[:-3] if rel.endswith(".md") else os.path.basename(rel))
            result["gaps"] = gap_check(config, board.load(vault), order, result)        # v19.3 (K8)
        except Refused as why:
            raise Refused(refusal(rel, why.args[0]))
        dirty = [p for p in texts if _git(vault, "diff", "--quiet", "HEAD", "--", p).returncode != 0]
        if dirty:
            raise Refused(refusal(rel, ["%s has an edit not committed: commit it or put it back first" % p
                                        for p in dirty]))
        warnings += carried_warnings(board.load(vault), result["removed"])
        result.update(warnings=warnings, letter=rel, commit=None)
        if dry:
            return result
        before = {}
        for p, t in texts.items():
            with open(os.path.join(vault, p), "rb") as h:
                before[p] = h.read()
        env = dict(os.environ, FACTORY_TOML=config.path) if getattr(config, "path", None) else None
        try:
            for p, t in texts.items():           # the review of #45 (spec 5): whole or not at all, even when killed
                put(os.path.join(vault, p), t.encode("utf-8"))
            r = _git(vault, "add", "--", *texts)
            if r.returncode == 0:
                r = _git(vault, "commit", "-q", "-m", message(order, rel, result, digest(text)), "--", *texts, env=env)
            if r.returncode != 0:
                raise Refused(refusal(rel, "the vault's repository did not take the commit:\n%s" % "\n".join(
                    "    " + l for l in (r.stdout + r.stderr).strip().splitlines()[-12:])))
        except BaseException:
            for p, t in before.items():
                put(os.path.join(vault, p), t)                           # put back byte for byte
            _git(vault, "reset", "-q", "--", *texts)
            raise
        result["commit"] = _git(vault, "rev-parse", "HEAD").stdout.strip()
        close_gaps(config, order, rel, result, now)
    if result.get("gaps"):
        import resolutions
        resolutions.write(config, now)
    return result


def gap_check(config, rec, order, result):
    """v19.3 (K8): the gaps a change order closes (`**Gap:** <gap>`), each open; a change the vault makes itself to close
    one touches at most vault.gap_section_limit spec sections, or it is the owner's: escalate it. A change order
    that closes only escalated gaps (a design session's answer) has no limit. -> the gaps; or raise Refused."""
    problems = []
    gaps = list(dict.fromkeys(rec.known().now(g) for g in order.get("gaps") or []))        # named in either form
    for gid in gaps:
        g = rec.gaps.get(gid)
        if g is None:
            problems.append("**Gap:** %s is no gap of the board (`factory board unplanned`)" % gid)
        elif g.get("closed"):
            problems.append("**Gap:** %s closed already (by %s)" % (gid, g.get("closed_by") or "-"))
    limit = config.vault["gap_section_limit"]
    # the review of #45 (spec 8): a gap not escalated is the vault's to settle, whatever the letter's From says
    own = [g for g in gaps if g in rec.gaps and not rec.gaps[g].get("escalated")]
    if own and len(result["sections"]) > limit:
        problems.append("it touches %d spec sections (%s) to close %s, past vault.gap_section_limit (%d): a change that "
                        "large is the owner's. Escalate it: %s" % (
                            len(result["sections"]), ", ".join(result["sections"]), ", ".join(gaps), limit,
                            "; ".join("`factory board gap escalate %s --why \"<why>\"`" % g for g in gaps)))
    if problems:
        raise Refused(problems)
    return gaps


def close_gaps(config, order, rel, result, now):
    """v19.3 (K8): each gap the change order names, closed by it, keeping who settled it (the vault's own resolution
    goes on the resolution doc, bin/resolutions.py). Inside the writers' lock."""
    import board
    if not result.get("gaps"):
        return
    rec = board.load(config.vault_dir)
    items = [("gaps", dict(rec.gaps[g], closed=now, closed_by="change order " + rel,
                           settled_by=(order.get("from") or "-") if rec.gaps[g].get("escalated")
                           else config.vault_stem)) for g in result["gaps"]]
    board._save_many(config.vault_dir, rec, items, "kit", now, "gap close",
                     {"gaps": result["gaps"], "by": rel})


def applied(vault, rel, digested=None):
    """-> the vault's commit that applied the change order rel, or None. A commit carrying a `Digest:` matches by what
    the change order says (the third review of #45: the same name may be another's); an older one by the file name,
    wherever the letter has been moved since."""
    name = os.path.basename(rel)
    r = _git(vault, "log", "--format=%H%x00%B%x01", "-F", "--grep", "Change-order: ",
             "HEAD", "--not", "--glob=refs/factory/befor[e]")                   # not an older factory's own (bin/takein.py)
    for entry in r.stdout.split("\x01") if r.returncode == 0 else []:
        sha, _, body = entry.strip().partition("\x00")
        fields = {}
        for line in body.splitlines():
            key, _, value = line.partition(": ")
            if key in ("Change-order", "Digest"):
                fields[key] = value.strip()
        if "Change-order" not in fields:
            continue
        if "Digest" in fields and digested:
            if fields["Digest"] == digested:
                return sha
        elif os.path.basename(fields["Change-order"]) == name:
            return sha
    return None


def moved(vault, commit="HEAD"):
    """The list a change order's commit carries, for the planner's spec job: {"change_order", "sections", "added",
    "changed", "removed", "moved"}; None for a commit that carries none (its diff is read instead)."""
    r = _git(vault, "log", "-1", "--format=%B", commit)
    if r.returncode != 0:
        return None
    last = r.stdout.strip().split("\n\n")[-1].splitlines()
    found = {}
    for line in last:
        key, _, value = line.partition(": ")
        if key in TRAILERS:
            found[key] = value.strip()
    if "Moved" not in found:
        return None
    ids = lambda v: [] if v in ("", "none") else [x.strip() for x in v.split(",") if x.strip()]  # noqa: E731
    return {"change_order": found.get("Change-order"), "sections": ids(found.get("Sections", "")),
            "added": ids(found.get("Added", "")), "changed": ids(found.get("Changed", "")),
            "removed": ids(found.get("Removed", "")), "moved": ids(found["Moved"]),
            "replaces": ids(found.get("Replaces", ""))}


USAGE = "usage: factory spec apply <change-order> [--dry-run]"


def spec_body(argv, ctx):
    """`factory spec apply`: the vault's in its session (or the owner's); fleetlib checks who runs it."""
    import fleetlib
    args = list(argv)
    dry = "--dry-run" in args
    args = [a for a in args if a != "--dry-run"]
    if len(args) != 2 or args[0] != "apply":
        fleetlib.refuse(USAGE)
    config = fleetlib.config()
    try:
        got = apply(config, args[1], dry=dry)
    except Refused as why:
        fleetlib.refuse(str(why), log_reason="the change order did not apply; nothing changed")
    ctx.commit = got["commit"]
    print("%s %s%s" % ("dry run, nothing written:" if dry else "applied", got["letter"],
                       ": commit %s" % got["commit"][:12] if got["commit"] else ""))
    for key in ("added", "changed", "removed", "moved"):
        print("%s: %s" % (key, ", ".join(got[key]) or "none"))
    for w in got["warnings"]:
        print("warn: " + w)


# ---------------------------------------------------------------- writing one (the design tool `propose`)

def render(subject, sections, intro=""):
    """A change order's text, below its letter's header, from [{page, block, new, heading, added: [item text],
    changed: [{old, new}], removed: [item text], prose: [{old, new}]}]; parse() reads it back."""
    out = ["# Change order", ""]
    if intro.strip():
        out += [intro.strip(), ""]
    for s in sections:
        out += ["## %s#^%s%s" % (s.get("page", ""), s.get("block", ""), " (new)" if s.get("new") else ""), ""]
        if s.get("new"):
            out += ["### Heading", "", s.get("heading") or "", ""]
        if s.get("added"):
            out += ["### Added", ""] + [str(i).rstrip() for i in s["added"]] + [""]
        if s.get("changed"):
            out += ["### Changed", ""]
            for c in s["changed"]:
                out += ["Old:", "", str(c.get("old", "")).rstrip(), "", "New:", "", str(c.get("new", "")).rstrip(), ""]
        if s.get("removed"):
            out += ["### Removed", ""] + [str(i).rstrip() for i in s["removed"]] + [""]
        if s.get("prose"):
            out += ["### Prose", ""]
            for p in s["prose"]:
                if p.get("old"):
                    out += ["Old:", "", str(p["old"]).rstrip(), ""]
                out += ["New:", "", str(p.get("new") or "").rstrip(), ""]
    return "\n".join(out).rstrip() + "\n"
