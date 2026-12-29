---
type: task
id: p1-t5-builders
goal: "[[p1-clock2]]"
builds: ["[[The Tick Clock#^clock-store-commits]]"]
component: store
waits_for: []
rank: 3
state: held
orders: [p1-t5-wo9-work]
replaces: [t2-r1]
holds: ["[[2026-10-30-store-wo9-checkpoint-interval]]"]
tags: [task]
---

# p1-t5-builders · The store posts a still checkpoint

## Requirements

- The store posts a still checkpoint every 30 seconds while no tick arrives. ^t5-r1

## Log

- 10-29 claimed; orders p1-t5-wo9-work · 10-30 held on the owner
