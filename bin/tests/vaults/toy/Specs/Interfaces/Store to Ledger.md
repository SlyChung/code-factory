---
type: interface
tags: [spec, interface]
---

# Store to Ledger

## The store hands each tick to the ledger
state:: planned · tasks:: [[clock-t3]] ^iface-hand-off

Each committed tick is handed to the ledger once, in order.

## Shapes
state:: planned · tasks:: [[clock-t3]] ^iface-shapes

A hand-off is one tick: its minute, in UTC, and the jobs it carried.

## Examples
state:: planned · tasks:: [[clock-t3]] ^iface-examples

The tick of 14:00 with two jobs is handed once, after the store commits it.

## Failure behaviour
state:: planned · tasks:: [[clock-t3]] ^iface-failure

A ledger that does not take a tick is handed it again on the next tick, in order, before the new one.
