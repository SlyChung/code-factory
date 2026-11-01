---
type: task
id: clock-t2
goal: "[[clock-g1]]"
builds: ["[[The Tick Clock#^clock-store-commits]]"]
component: store
waits_for: ["[[clock-t1]]"]
rank: 2
state: done
orders: [job-7, job-8]
replaces: []
tags: [task]
---

# clock-t2 · The store commits each tick

## Requirements

- The store makes exactly one commit for each tick that has observations. ^clock-t2-r1
- The store makes no commit on a tick with no observations. ^clock-t2-r2

## Log

- 10-10 claimed; orders job-7, job-8 · 10-18 done
