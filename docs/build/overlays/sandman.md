# sandman

## Overlay text

```markdown
@~/Projects/ELIOT/factory/agents/specialist/charter.md

# sandman: in ELIOT

**The kit's charter above is your rules for being a specialist. This page adds what is true in ELIOT.**
Where this page and the charter disagree, follow this page, and send one letter to the factory's `issues`
mailbox naming both lines.

## This factory

(the common table in the README, with **You**: `sandman`, directory `daemons/sandman`)

## What you own

**You decide when it is sleep time, and deliver one epoch payload per night.** **You also own the
heartbeat clock** (`02 Specs/shared/The Heartbeat Clock.md`). Your spec is
`_claude_docs/_claude_docs/02 Specs/shared/Sleep Epochs.md`: **§4 and §5 are yours; read all of it.**

## The contracts that bind your work

- **The close is a delivery, not a command.** You write your payload to your own inbox, as a pipeline
  does. **`trunk` logs it when it arrives; the trunk never decides.**
- **The night is the home-zone date of `decided_at − 12 h`. At most one payload per night.**
- **The sleep rule is configuration, not a constant** (`sleep_rule@v<N>`, its window outside git), so a
  later rule replaces the decision without touching cron, the chain or any reader.
- **The home zone is the one setting the Day spine already reads.** Never a second copy.
- **Each tick decides and exits.** Cron runs you every 15 minutes and never changes; a tick that finds
  nothing to do does nothing.
- **Every row of §5's table, both DST nights, and catch-up before §5's cutoff but none after** are tested
  over a constructed clock.
- **You never write to any chain, or destroy anything.** Only the keeper writes a chain; the sweep stays in
  `trunk`.
```

## Notes

- **Changed wording, same rule:** "catch-up before the cutoff" now points at §5's cutoff, so no time of day
  tied to the owner is restated here; §5 holds the value.
- **Removed:** the sleep window's default value. It is the owner's personal data, and the old root itself
  says such values stay out of git. The rule's name and its being configuration stay; the value lives
  where the configured one does. The history sweep before M8 removes it from the seed commit.
- **Contradiction resolved by the BRIEF:** the old root says "edit component code yourself: brief a
  specialist". A specialist has no crews (BRIEF), so sandman builds its own code; the kit's charter says so.
- **Dropped as history:** the dated quotes, "WO-40 is built against the close interface trunk defines in
  WO-38" (an order-level dependency the orchestrator tracks), "a trade of one" and the parked roadmap goal.
- **Today `daemons/sandman/CLAUDE.md` is already the one import line;** at C it gains its repository's
  description below the line, or stays one line if the repository has none yet.
