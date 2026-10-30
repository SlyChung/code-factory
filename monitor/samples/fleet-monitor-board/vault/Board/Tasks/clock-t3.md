---
type: task
id: clock-t3
goal: "[[clock-g2]]"
builds: ["[[The Tick Clock#^clock-checkpoint]]"]
component: store
orders: [job-9]
replaces: [clock-t2-r2]
rank: 2
state: done
tags: [task]
---

# clock-t3 · The store checkpoints every 30 seconds

## Requirements

- The store posts a still checkpoint every 30 seconds. ^clock-t3-r1
