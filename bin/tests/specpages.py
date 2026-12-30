"""v2.0.0 (K4): a spec page for the tests whose tasks list the spec's requirements. It holds no test."""
import os

EXAMPLE = "  example:: when %s is asked for, then it holds"


def item(rid, words=None):
    return "- %s ^%s\n%s\n" % (words or "The part shall hold %s." % rid, rid, EXAMPLE % rid)


def put(vault, *rids, title="The Parts", words=None, state="planned", callout=""):
    """The page Specs/<title>.md with these requirements, each under its section; words: {id: its sentence}."""
    out, blocks = ["---\ntype: spec\ntags: [spec]\n---\n\n# %s\n" % title], []
    for rid in rids:
        block = rid.rsplit("-r", 1)[0]
        if block not in blocks:
            blocks.append(block)
    for block in blocks:
        out.append("\n## %s\nstate:: %s ^%s\n\n" % (block.replace("-", " "), state, block))
        out += [item(r, (words or {}).get(r)) for r in rids if r.rsplit("-r", 1)[0] == block]
    path = os.path.join(vault, "Specs", title + ".md")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as h:
        h.write("".join(out) + callout)
    return path
