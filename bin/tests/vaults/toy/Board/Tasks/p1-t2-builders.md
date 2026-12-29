---
type: task
id: p1-t2-builders
goal: "[[p1-clock1]]"
builds: ["[[The Tick Clock#^clock-store-commits]]"]
component: store
waits_for: ["[[p1-t1-builders]]"]
rank: 2
state: done
orders: [p1-t2-wo7-work, p1-t2-wo8-work]
replaces: []
tags: [task]
---

# p1-t2-builders · The store commits each tick

## Requirements

- The store makes exactly one commit for each tick that has observations. ^t2-r1
- The store makes no commit on a tick with no observations. ^t2-r2

## Log

- 10-10 claimed; orders p1-t2-wo7-work, p1-t2-wo8-work · 10-18 done
