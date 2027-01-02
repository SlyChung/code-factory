---
name: report-done
description: The done form: one board command with the order, the commit and a test for each requirement. Use when your work on an order is finished.
---

<!-- Rendered from method/the-loop.md by bin/kitskills.py: edit the page, never this file. -->

## Report done

**When:** your work on the order is finished: committed, the suite green, every skip named.

```
factory board done <wo> --commit <sha> --test <requirement>=<test> [--test ...]
```

- **One `--test` for each requirement the order covers,** naming the test that proves it.
- **The commit is the one the work is in,** on the order's own branch where the order has its own copy.
- The order goes to the inspector's list; the kit merges what it confirms, and sends back what does not fit (`method/merging.md`). **Stop, and stay in this session until the verdict, or
  `board.verdict_wait_minutes`.** A denial past `board.denials_before_stuck` (the second, by default) makes the order
  stuck; the planner writes its replacement.
