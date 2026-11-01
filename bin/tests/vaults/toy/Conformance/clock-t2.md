---
type: conformance
task: "[[clock-t2]]"
accepted: 3c4d5e6
tags: [conformance]
---

# clock-t2

| Requirement | Test | Result | Commit |
| --- | --- | --- | --- |
| clock-t2-r1 | tests/test_store.py::test_one_commit_per_tick | passing | 4d5e6f7 |
| clock-t2-r2 | tests/test_store.py::test_no_commit_on_an_empty_tick | passing | 4d5e6f7 |
