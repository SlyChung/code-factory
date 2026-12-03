---
name: wait-on-an-order
description: The wait form: the order it waits on and where it stopped. Use when an order needs another order's result first.
---

<!-- Rendered from method/the-loop.md by bin/kitskills.py: edit the page, never this file. -->

## Wait on an order

**When:** the order needs another order's result first.

```
factory board wait <wo> --on <the other wo> --where "<where it stopped>"
```

- A wait that would close a loop is refused, by name.
- The order is held; **stop: the kit clears your session.**
