**From:** {{stem}}
**To:** orchestrator
**Component:** {{component}}
**Date:** YYYY-MM-DD HH:MM ±HH:MM
**Subject:** Done: wo-N, one line on what landed
**Asking for:** awareness, no action
**Task:** the task's ID
**Order:** wo-N
**Stage:** tests | code
**Commit:** the commit this stage ends on, at its short hash

**Repository:** {{dir}}
**Branch:** main
**Merged to main:** yes
**Running in production:** no, or how it runs

| Commit | Subject |
| --- | --- |
| `abc1234` | the commit's subject line |

**Tests:** `the exact command`, exit 0; N passed, 0 failed, 0 skipped (name every skip and what it could not reach).
**Pending list:** the IDs this commit added (tests stage) or took off (code stage).
**Passes when:** tests stage, one line per new test: `test_name`: passes when the behaviour that makes it pass, in
the requirement's terms.
**What changed:** behaviour and contract, not files.
**Affects other components:** no, or which and how.
**Now stale in the documented picture:** unknown, or the page and the claim.
**Choices I made:** one line each, for anything one edit can undo.

<!-- Keep exactly one of the two values on the Stage line, and the order and commit as they are: the kit reads the
     three lines as they stand and moves the order's stage on them (v18.2); a value it cannot read is a finding on
     Health, never a guess. File this in the orchestrator's mailbox, then poke it. Name it
     YYYY-MM-DD-{{stem}}-<task>-wo-N-done.md, or -commits.md for several. 400 words at most. -->
