---
type: task
id: p1-t4-builders
goal: "[[p1-clock2]]"
builds: ["[[The Ledger#^ledger-posts]]"]
component: ledger
orders: [wo11, wo12]
rank: 3
state: claimed
tags: [task]
---

# p1-t4-builders · The ledger posts each tick

## Requirements

- The ledger posts one entry per tick. ^t4-r1
- A crash between ticks loses at most one tick. ^t4-r2
  run:: owner · the test kills the ledger mid-post, which needs root
