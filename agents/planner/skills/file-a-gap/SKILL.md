---
name: file-a-gap
description: What a gap is and the one command that files it: level, kind, what it holds. Use for anything you cannot plan.
---

<!-- Rendered from method/planning.md by bin/kitskills.py: edit the page, never this file. -->

## Filing a gap

**A gap is anything a trade would have to ask about or guess:** a requirement that can't be tested as written, two that
contradict, a contract that isn't written down, a step only the owner can take, a value nobody has decided.

`factory board gap add <phase> <level> "<what is missing, and where you looked>" --kind <kind> --holds <id>,...`

- **Its level** is where planning stopped: `scope`, `goal`, `task` or `work order`.
- **Its kind** is the gap hunt's (`method/gap-hunt.md`).
- **What it holds:** the goal or task that cannot go on until it closes.
- **Who has it is worked out by the kit:** you, for a task with no orders; the vault, for one that needs words in the
  spec; the owner, for one the vault escalated.
- **A gap closes** when the spec change or the board change that fills it lands, and keeps how it closed. **A goal opens
  only when it has no open gap at goal or task level.**
