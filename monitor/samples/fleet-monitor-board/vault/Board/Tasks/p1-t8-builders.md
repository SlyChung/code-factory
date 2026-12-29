---
type: task
id: p1-t8-builders
goal: "[[p1-clock2]]"
builds: ["[[The Ledger#^ledger-archive]]"]
component: ledger
waits_for: ["[[p1-t7-builders]]"]
rank: 7
state: planned
tags: [task]
---

# p1-t8-builders · The ledger reads the store's ticks

## Requirements

- The ledger reads every committed tick. ^t8-r1
