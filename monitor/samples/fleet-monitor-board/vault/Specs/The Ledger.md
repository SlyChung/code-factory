---
type: spec
tags: [spec]
---

# The Ledger

## The ledger posts each tick
state:: planned · tasks:: [[clock-t4]] ^ledger-posts

The ledger posts one entry per tick.

## The ledger reports its lag
state:: planned · tasks:: [[clock-t5]] ^ledger-reports

The ledger reports how far it is behind the clock.

## The ledger reads the store
state:: planned · tasks:: [[clock-t8]] ^ledger-archive

The ledger reads every committed tick from the store.
