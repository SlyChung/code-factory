**From:** {{stem}}
**To:** orchestrator
**Component:** {{component}}
**Date:** YYYY-MM-DD HH:MM ±HH:MM
**Subject:** Done: wo-N, one line on what landed
**Asking for:** awareness, no action
**Task:** the task's ID, and which stage: tests or code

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

<!-- File this in the orchestrator's mailbox, then poke it. Name it
     YYYY-MM-DD-{{stem}}-<task>-wo-N-done.md, or -commits.md for several. 400 words at most. -->
