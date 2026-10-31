---
type: conformance
task: "[[clock-t2]]"
accepted: c3d4e5f
tags: [conformance]
---

# clock-t2

| Requirement | Test | Result | Commit |
| --- | --- | --- | --- |
| clock-t2-r1 | tests/test_store.py::test_one_commit_per_tick | failing | 9f8e7d6 |
| clock-t2-r2 | tests/test_store.py::test_no_commit_on_empty_tick | replaced by clock-t3-r1 | 8e7d6c5 |
