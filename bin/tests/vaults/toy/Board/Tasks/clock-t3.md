---
type: task
id: clock-t3
goal: "[[clock-g2]]"
builds: ["[[The Tick Clock#^clock-ledger-posts]]", "[[Store to Ledger#^iface-hand-off]]"]
component: ledger
waits_for: []
rank: 1
state: open
replaces: []
tags: [task]
---

# clock-t3 · The ledger posts each tick

## Requirements

- The ledger posts one entry for each tick the store hands it. ^clock-t3-r1
