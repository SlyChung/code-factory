---
type: conformance
task: "[[p1-t2-builders]]"
accepted: c3d4e5f
tags: [conformance]
---

# p1-t2-builders

| Requirement | Test | Result | Commit |
| --- | --- | --- | --- |
| t2-r1 | tests/test_store.py::test_one_commit_per_tick | failing | 9f8e7d6 |
| t2-r2 | tests/test_store.py::test_no_commit_on_empty_tick | replaced by t3-r1 | 8e7d6c5 |
