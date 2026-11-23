**From:** {{stem}}
**To:** orchestrator
**Date:** YYYY-MM-DD HH:MM ±HH:MM
**Subject:** <task>: tests accepted, or done not accepted, in a few words
**Asking for:** awareness, no action
**Task:** the task's ID
**Verdict:** tests accepted | tests rejected | done accepted | done not accepted

Keep exactly one of the four values on the Verdict line, as written, and nothing else on it: it is read as it stands
(a value that is none of the four is a finding on Health, never a guess).

**Commit:** the commit judged, at its short hash.
**Reasons:** one line each: for a refusal, the requirement, the test or the line, and what is wrong with it; for an
acceptance, what you ran and what passed.
**Conformance note:** updated, and with what.

<!-- All four verdicts go in the orchestrator's mailbox, where the kit's floor pass reads them (v18.2). Poke it. Name it YYYY-MM-DD-{{stem}}-<task>-<verdict>.md. 400 words at
     most. -->
