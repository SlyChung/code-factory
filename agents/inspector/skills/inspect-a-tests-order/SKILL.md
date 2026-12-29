---
name: inspect-a-tests-order
description: The order-inspector's: brief the test-inspector, then propose the verdict. Use when the brief names a tests order.
---

<!-- Rendered from method/inspection.md by bin/kitskills.py: edit the page, never this file. -->

## Inspecting a tests order

1. **Brief the `test-inspector`** with the order's requirements word for word, from `factory board brief <wo>`, the
   frozen tests it may change, the repository, the tests commit the order reported and light or strict. Nothing else.
2. **Propose the verdict from what it returns.** Every test accepted: `confirm`. Any failed question: `deny`, with each
   fault: its requirement, the question and the line.
3. **A requirement it says can't be tested as written is not accepted:** deny it, and say so in `vault`.
