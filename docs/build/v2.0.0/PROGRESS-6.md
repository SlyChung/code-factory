# Progress of v2.0.0's part 6, start-up

One line per finished step, newest last, as in [the shared file](../PROGRESS.md).

- 2026-12-29 v2.0.0 part 6, K1 on `claude/v2-millwright`, for `v2-dev`: the repair window is gone. The millwright files a repair, its
  subagent `repair-reader` reads it, and the kit's own process applies it (`bin/repair.py`, `bin/restarts.py`); it restarts what is
  down, and reports to kit development (`bin/kitreport.py`). `bin/lookout.py`, the timer's look, starts the watcher. Shown first: 44
  of the 46 new tests, and 20 of the 22 of `test_v20_5_repair.py`, failing on the code before; the fence's group from 37 checks
  to 74 (3,209 in all). Decided: OPEN, Q45. No `upgrades/` manifest yet: v2.0.0 is installed fresh, and its release is K7's.
