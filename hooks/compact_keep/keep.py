#!/usr/bin/env python3
"""keep.py -- v17.8 (K3): what a compaction must keep, by agent type. Standard library only.

A PreCompact hook in each type's settings (agents/<type>/settings.template.json) runs `keep.py <type>`. Claude Code
uses a PreCompact hook's stdout as instructions for the compaction summary, for automatic compaction as for `/compact`
(code.claude.com/docs/en/hooks, PreCompact). It exits 0 always and prints nothing for a type it does not know: it never
blocks a compaction.
"""
import sys

KEEP = {
    "vault": "Keep, word for word where it matters: the job in hand and where it stands; rulings made and not yet "
             "written down in Decisions/ or Questions/; letters read and not yet answered, by file name. Drop what the "
             "vault's pages already hold: they are re-read from disk.",
    "orchestrator": "Keep: the orders in flight, by number and task, and what each waits on (the inspector's verdict, a "
                    "trade's report, a hold's file). Drop what the board or a letter already holds: re-read it.",
    "inspector": "Keep: the inspection in hand, its commit, and what is left to check; the verdicts given and not yet "
                 "reported. Drop the suite output already ruled on.",
    "trade": "Keep: the order and stage in hand, the failing test and its error, and what is uncommitted, by path. Drop "
             "file contents already committed: re-read them.",
}


def main(argv):
    text = KEEP.get(argv[0] if argv else "")
    if text:
        sys.stdout.write(text + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
