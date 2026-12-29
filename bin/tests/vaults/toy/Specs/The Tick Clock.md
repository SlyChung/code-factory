---
type: spec
tags: [spec]
---

# The Tick Clock

## Purpose
state:: built · tasks:: [[p1-t1-builders]] ^clock-purpose

The clock beats once a minute, and every scheduled job runs on a beat.

## The store commits each tick
state:: pending · tasks:: [[p1-t2-builders]] ^clock-store-commits

The store commits once per tick, batching whatever arrived since the last one. Ticks are UTC, as
[[D-0001 Ticks Are UTC]] says.

> [!pending] [[p1-t5-builders]]
> The store posts a still checkpoint every 30 seconds instead of every minute.

## The ledger posts each tick
state:: planned · tasks:: [[p1-t3-builders]] · contracts:: [[Store to Ledger]] ^clock-ledger-posts

The ledger posts one entry per tick, from what the store hands it ([[Store to Ledger#^iface-hand-off]]).
