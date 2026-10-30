---
type: task
id: clock-t4
goal: "[[clock-g2]]"
builds: ["[[The Ledger#^ledger-posts]]"]
component: ledger
orders: [job-11, job-12]
rank: 3
state: claimed
tags: [task]
---

# clock-t4 · The ledger posts each tick

## Requirements

- The ledger posts one entry per tick. ^clock-t4-r1
- A crash between ticks loses at most one tick. ^clock-t4-r2
  run:: owner · the test kills the ledger mid-post, which needs root
