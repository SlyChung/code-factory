---
type: task
id: p1-t2-builders
goal: "[[p1-clock2]]"
builds: ["[[The Tick Clock#^clock-store-commits]]"]
component: store
orders: [wo7, wo8]
rank: 1
state: done
tags: [task]
---

# p1-t2-builders · The store commits each tick

## Requirements

- The store makes one commit for each tick with observations. ^t2-r1
- The store makes no commit on an empty tick. ^t2-r2
