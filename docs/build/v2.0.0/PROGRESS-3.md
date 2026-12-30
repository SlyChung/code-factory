# Progress of v2.0.0's part 3, own copies and merging

One line per finished step, newest last, as in [the shared file](../PROGRESS.md).

- 2026-12-30, K1, an order's own copy: `bin/copies.py`, `hooks/order_copies.py`, the write fence's COPIES, `factory copy`. Tests first: 19 of 19
  in `test_v2_0_0_copies.py` failed on the code before; of the fence's 45 new checks 44 did. Green after: 19, and 3,785 checks. The
  copy is a git work tree, made at the pick; everything goes by the order's `copy` field, so an order already begun ends as it began.
  What a run tested is proved by a witness of where each module came from.
- 2026-12-30, K2, the merge: `bin/merging.py`, begun by the watcher, one process for a space. Tests first: 22 of 22 in
  `test_v2_0_0_merging.py` failed on the code before, 1 of the inspector's read fence and 1 of the Work pages. A new status, `confirmed`,
  stands between reported and done; done is merged. A trade's housekeeping has a copy too, and its merge gives the inspector a merge
  order, as no one ruled on it.
- 2026-12-30, K1 and K2, older tests: the toy factories whose agents write in a space's own folder say `own_copies = false`, five files.
  None of their checks changed.
