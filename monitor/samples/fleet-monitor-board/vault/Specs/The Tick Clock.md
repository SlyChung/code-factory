---
type: spec
tags: [spec]
---

# The Tick Clock

## The clock ticks
state:: built · tasks:: [[p1-t1-builders]] ^clock-ticks

The clock emits one tick a second.

## The store commits each tick
state:: built · tasks:: [[p1-t2-builders]] · [[p1-t7-builders]] ^clock-store-commits

The store commits once per tick, batching whatever arrived since the last one.

## The store checkpoints
state:: built · tasks:: [[p1-t3-builders]] ^clock-checkpoint

The store posts a still checkpoint every 30 seconds.

## The clock corrects its drift
state:: pending · tasks:: [[p1-t6-builders]] ^clock-drift

The clock follows the machine's time.

> [!pending] [[p1-t6-builders]]
> The clock drifts less than a second a day.
