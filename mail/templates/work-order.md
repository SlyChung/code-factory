**From:** {{orchestrator}}
**To:** the trade that owns the code
**Component:** {{component}}
**Date:** YYYY-MM-DD HH:MM ±HH:MM
**Subject:** wo-N: one line on what must become true
**Asking for:** a work package: the tests stage
**Task:** the task's ID, linked: `Board/Tasks/<task>.md`

**Repository and branch:** the path, and the branch it is on.
**Spec sections:** the ones the task builds, by link to their block IDs.

**Requirements**, word for word from the task, each with its ID:
- `<task>-r1` the requirement, exactly as the board has it.
- `<task>-r2` the next.

**Replaces:** the task's `replaces:`, word for word, or "none": built requirements whose frozen tests
this order's tests stage rewrites or retires.
**Generated files:** each file this package carries, made by `factory table make` for the task's `tables:`
(`method/generated-files.md`): its name, `source_page`, `source_version` and `source_digest`; or "none". The tests
stage carries them; the code stage carries nothing again.
**How each is verified:** the files and tests that will prove it, against code that exists.
**Order:** what this waits on in the repository, and what waits on it.
**Not in this order:** what someone might assume is included and is not.

<!-- The tests stage first: one tagged test per requirement, failing on the current code, committed with the
     pending list, and the commit reported back. The code stage is a second letter about the same order,
     "the code stage", sent only once the inspector has accepted the tests. Name it
     YYYY-MM-DD-{{orchestrator}}-<task>-wo-N-<slug>.md. 400 words at most. -->
