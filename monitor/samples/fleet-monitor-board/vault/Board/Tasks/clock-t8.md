---
type: task
id: clock-t8
goal: "[[clock-g2]]"
builds: ["[[The Ledger#^ledger-archive]]"]
component: ledger
waits_for: ["[[clock-t7]]"]
rank: 7
state: planned
tags: [task]
---

# clock-t8 · The ledger reads the store's ticks

## Requirements

- The ledger reads every committed tick. ^clock-t8-r1
