---
name: inspect-a-tests-order
description: Brief the test-inspector, then rule from what it returns. Use when a tests order is reported to you.
---

<!-- Rendered from method/inspection.md by bin/kitskills.py: edit the page, never this file. -->

## Inspecting a tests order

1. **Brief the `test-inspector`** with the order's requirements word for word, from the board (`factory board show
   <wo>`), the task's `replaces:`, the repository and the tests commit the order reported. Nothing else.
2. **Rule from what it returns.** Every test accepted: `factory board rule <wo> confirm`. Any failed question: `deny
   --failed` with each requirement whose test failed, and the question and line it failed on as the notes.
3. **A requirement it says can't be tested as written is not accepted:** deny it, and tell the vault.
4. **Record the commit you confirmed in the conformance note: from then on those tests are frozen.**
