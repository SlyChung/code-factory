**From:** {{stem}}
**To:** vault
**Date:** YYYY-MM-DD HH:MM ±HH:MM
**Subject:** <task>: claimed / held / cleared / proposed done / done / not done
**Asking for:** a vault update
**Task:** the task's ID, linked: `Board/Tasks/<task>.md`

**Report:** one of claimed, held, cleared, proposed done (the orchestrator), or done, not done (the inspector).
**Orders:** for a claim, the work-order numbers.
**The file behind it:** for a hold or a clearing, the letter or run request, by `mailbox/filename`, and whom it waits on.
**At commit:** for done or not done, the commit the tests ran at, and the conformance note.
**Reasons:** for not done, each requirement that is not proven and why.

<!-- One letter per report, named YYYY-MM-DD-{{stem}}-<task>-<report>.md, filed in the vault's mailbox and poked. The vault changes the board's state only
     on a report like this one. 400 words at most. -->
