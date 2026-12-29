# Progress of v2.0.0's part 5, the front desk

One line per finished step, newest last, as in [the shared file](../PROGRESS.md).

- 2026-12-29 v2.0.0 part 5, K1, the tracker: `bin/tracker.py` (the settings as used, the record, the pass, the owner's commands),
  `bin/trackermcp.py` (the one adapter), `bin/outgoing.py` (what a text is read for before it leaves). On the code before:
  `test_v2_0_0_tracker.py` cannot be loaded (its modules did not exist), the read hook's new test fails in all 10 of its
  cases, Health's 4 and the red lines' 1 fail. The write fence's 60 new checks passed on the code before too: they
  keep what already held. Decided: a pass in a process of its own beside the watcher; `sent` on the record before the call.
