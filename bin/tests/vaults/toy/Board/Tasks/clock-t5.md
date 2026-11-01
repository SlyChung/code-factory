---
type: task
id: clock-t5
goal: "[[clock-g2]]"
builds: ["[[The Tick Clock#^clock-store-commits]]"]
component: store
waits_for: []
rank: 3
state: held
orders: [job-9]
replaces: [clock-t2-r1]
holds: ["[[2026-10-30-store-clock-t5-job-9-checkpoint-interval]]"]
tags: [task]
---

# clock-t5 · The store posts a still checkpoint

## Requirements

- The store posts a still checkpoint every 30 seconds while no tick arrives. ^clock-t5-r1

## Log

- 10-29 claimed; orders job-9 · 10-30 held on the owner
