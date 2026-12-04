---
name: file-a-run-request
description: The run-request form: the exact command, why, where it stopped. Use when an order needs a command you may not run.
---

<!-- Rendered from method/the-loop.md by bin/kitskills.py: edit the page, never this file. -->

## File a run request

**When:** the order needs a command you may not run (CI, an install, anything as root).

```
factory board run <wo> --command "<the exact command>" --why "<why>" --where "<where it stopped>"
    --cwd <dir> --user <user> --changes "<what it changes>" --undo "<how it is undone>" --batch <batch>
```

- **One request is one purpose;** two jobs are two requests.
- **The console's other fields go the same way, when needed:** `--kind`, `--check`, `--output`, `--notify`, `--refiles`,
  `--after`, `--expect`, `--requirement`. A request the console would refuse is refused here, with its fix.
- The kit files the request in the run queue for the owner, and the order is held. **Stop: the kit clears your
  session.**
