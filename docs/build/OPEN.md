# Open questions

Questions the owner has parked to decide later. One entry each: what is open, what the kit does until he
decides, and what the answer would change. **An answer closes the entry:** move it to Closed with the date
and the answer, and log the change in PROGRESS.

## Open

### Q1 · What the `an inspection` stem means (raised M3, 2026-10-25)

**The conflict.** ELIOT's mail protocol defined `an inspection` as a request "from the orchestrator or
vault" to certify something against its spec. The 10-12 inspector role, and the kit's inspector charter, say
the inspector samples merged work and **nobody directs its sampling**. Both cannot be true.

**Until decided:** `mail/PROTOCOL.md` reads it as information from the vault or the owner that the inspector
may use when choosing its sample; never a direction, never a gate. The mailroom still recognises the stem and
still refuses to send it (unchanged).

**The options put to the owner:**
1. **Information only** (the draft's reading, above).
2. **A direction:** the vault or the orchestrator may ask for a named change to be inspected; the inspector
   charter gains an exception to "nobody directs your sampling".
3. **Retire it:** nobody sends it; the protocol drops it, and the mailroom's stem list changes too (a
   behaviour change, so M6 at the earliest).

**What the answer touches:** `mail/PROTOCOL.md` (the stem table), possibly `agents/inspector/charter.md`,
and for option 3 `mailroom/mailroom.py` and `tests/test_method_mail.py` (the stems must match).

## Closed

- **Fix orders' stem** (M3, 2026-10-25): the inspector's fix order to the orchestrator is `a work package`,
  beside the vault's tasks and the orchestrator's work orders. The owner.
