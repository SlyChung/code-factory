---
type: task
id: p1-t3-builders
goal: "[[p1-clock2]]"
builds: ["[[The Tick Clock#^clock-ledger-posts]]", "[[Store to Ledger#^iface-hand-off]]"]
component: ledger
waits_for: []
rank: 1
state: open
replaces: []
tags: [task]
---

# p1-t3-builders · The ledger posts each tick

## Requirements

- The ledger posts one entry for each tick the store hands it. ^t3-r1
