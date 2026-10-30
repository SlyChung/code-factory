---
type: task
id: clock-t2
goal: "[[clock-g2]]"
builds: ["[[The Tick Clock#^clock-store-commits]]"]
component: store
orders: [job-7, job-8]
rank: 1
state: done
tags: [task]
---

# clock-t2 · The store commits each tick

## Requirements

- The store makes one commit for each tick with observations. ^clock-t2-r1
- The store makes no commit on an empty tick. ^clock-t2-r2
