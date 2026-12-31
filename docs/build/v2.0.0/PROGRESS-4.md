# Progress of v2.0.0's part 4, rooms, short orders and places

One line per finished step, newest last, as in [the shared file](../PROGRESS.md).

- 2026-12-31, K1, the room agent: `docs/build/v2.0.0/trade_to_room.py` renames the type in 407 files (a branch cut before runs it on itself and
  only then merges). The page is written anew, 877 words from 1,495; `ROOM-RULES.md` answers each of its old bold rules, eight of them
  gone, and `tests/test_v2_0_0_room_rules.py` holds the list to the pages. The write fence lets the room's own session write only the
  pending list in a copy, and holds a subagent to an order and a stage: 5 of the group's 110 checks failed on the fence before. 3,945 checks.
- 2026-12-31, K2, short orders: `bin/shortorders.py`, `--traps`, `board.order_words`. Tests first: all 10 in `test_v2_0_0_short_orders.py` failed on
  the code before.
