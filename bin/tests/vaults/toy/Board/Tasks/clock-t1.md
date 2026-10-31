---
type: task
id: clock-t1
goal: "[[clock-g1]]"
builds: ["[[The Tick Clock#^clock-purpose]]"]
component: store
waits_for: []
rank: 1
state: done
orders: [job-1]
replaces: []
tags: [task]
---

# clock-t1 · The clock beats

## Requirements

- The clock beats once a minute. ^clock-t1-r1

## Log

- 10-02 claimed; orders job-1 · 10-05 done
