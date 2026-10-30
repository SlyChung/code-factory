---
type: spec
tags: [spec]
---

# The Tick Clock

## The clock ticks
state:: built · tasks:: [[clock-t1]] ^clock-ticks

The clock emits one tick a second.

## The store commits each tick
state:: built · tasks:: [[clock-t2]] · [[clock-t7]] ^clock-store-commits

The store commits once per tick, batching whatever arrived since the last one.

## The store checkpoints
state:: built · tasks:: [[clock-t3]] ^clock-checkpoint

The store posts a still checkpoint every 30 seconds.

## The clock corrects its drift
state:: pending · tasks:: [[clock-t6]] ^clock-drift

The clock follows the machine's time.

> [!pending] [[clock-t6]]
> The clock drifts less than a second a day.
