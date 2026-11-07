---
type: spec
tags: [spec]
---

# The Tick Clock

## Purpose
state:: built · tasks:: [[clock-t1]] ^clock-purpose

The clock beats once a minute, and every scheduled job runs on a beat.

## The store commits each tick
state:: pending · tasks:: [[clock-t2]] ^clock-store-commits

The store commits once per tick, batching whatever arrived since the last one. Ticks are UTC, as
[[D-0001 Ticks Are UTC]] says.

> [!pending] [[clock-t5]]
> The store posts a still checkpoint every 30 seconds instead of every minute.

## The ledger posts each tick
state:: planned · tasks:: [[clock-t3]] · contracts:: [[Store to Ledger]] ^clock-ledger-posts

The ledger posts one entry per tick, from what the store hands it ([[Store to Ledger#^iface-hand-off]]).
