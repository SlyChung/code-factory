---
name: file-a-run-request
description: The run-request form: the exact command, why, where it stopped. Use when an order needs a command you may not run.
---

<!-- Rendered from method/the-loop.md by bin/kitskills.py: edit the page, never this file. -->

## File a run request

**When:** the order needs a command you may not run (CI, a machine install, anything as root). A library is
none: the planner asks for it, or a room for itself, `factory board add version`; anyone else writes to the planner.

```
factory board run <wo> --command "<the exact command>" --why "<why>" --where "<where it stopped>"
    --cwd <dir> --user <user> --changes "<what it changes>" --undo "<how it is undone>" --batch <batch>
```

- **One request is one purpose;** two jobs are two requests. Several of one shape: file the first alone and the rest
  `--after` it.
- **One you no longer need:** `mv` it into the queue's `withdrawn/`, then append `withdrawn: <reason>` with the Edit tool.
- **On a mail, answer or issue order, add `--task <task>`:** the task the run is for, which must exist. The
  millwright's issue order may leave it out: its request names the issues letter.
- **The console's other fields go the same way, when needed:** `--kind`, `--check`, `--output`, `--notify`, `--refiles`,
  `--after`, `--expect`, `--requirement`.
- The kit files the request in the run queue for the owner, and the order is held. **Stop: the kit clears your
  session.**
