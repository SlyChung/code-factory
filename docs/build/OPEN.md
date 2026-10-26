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

### Q2 · Who may write the fence's policy, now that it is factory.toml (raised M4, 2026-10-25)

**The conflict.** ELIOT's fence let the orchestrator write `policy.json` and the hook folder. ELIOT's "What
You May Do Without Asking" says fence policy edits are the owner's. In the kit the policy is `factory.toml`,
which also holds the gate threshold, the caps and the mailroom's senders, so the old privilege would grow.

**Until decided (the kit's default, M4):** nobody writes `factory.toml` or the kit's `hooks/` folder, the
orchestrator included (`FENCE_FILES`). The orchestrator keeps its exception for the installed hook folder
(`fence.hook_dir`), other agents' settings and their roots. Narrower than today; one edit in `hook.py` to
widen.

**Options:** keep the default; or give the orchestrator `factory.toml` back (today's reach, and more).

### Q3 · `git rm` of a settings file passes the fence (raised M2, confirmed M4)

**What happens.** The scanner reads `git rm <path>` as a change to the repository root, never as deleting
the named file, so the settings rule never fires: an agent could delete its own `.claude/settings.json`.
Confirmed against the kit's scanner, read-only (M4). Plain `rm` of the same file is caught.

**Until decided:** unchanged (M4 is "behaviour unchanged"). **Default if approved:** the scanner reports
`git rm`'s operands as deletes, so the fence judges each one; the suite gains the cases. A tightening.

### Q4 · The live fence refuses some commands whose only "writes" are inside quoted text (raised M2, M4)

**What happens.** Three times the live fence refused a command because text inside a quoted heredoc or a
`python3 -c` string read as a redirect, a command substitution or an `rm`. Nothing ran each time.

**What M4 found.** The live `hook.py` and scanner are byte-identical to the seeded copies. Fed the same
command text in isolation, the kit's scanner reports no write at all. So the cause is outside the text as
I can reconstruct it (the exact payload the harness passes, or the working directory). Not reproduced, so
not fixed.

**Until decided:** nothing changes; the millwright writes such text with the Write and Edit tools.
**Default:** capture the exact payload of the next live refusal (the hook would need to log it, which is a
change to the live fence and the owner's), then fix in the kit's scanner with a test.

## Closed

- **Fix orders' stem** (M3, 2026-10-25): the inspector's fix order to the orchestrator is `a work package`,
  beside the vault's tasks and the orchestrator's work orders. The owner.
