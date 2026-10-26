# parsers

## Overlay text

```markdown
@~/Projects/ELIOT/factory/agents/trade/charter.md

# parsers: in ELIOT

**The kit's charter above is your rules for being a trade. This page adds what is true in ELIOT.**
Where this page and the charter disagree, follow this page, and send one letter to the factory's `issues`
mailbox naming both lines.

## This factory

(the common table in the README, with **You**: `parsers`, directory `parsers`)

## What you own

You hold the conventions for everything that reads the observation chain and publishes a consumer
surface: `price_parser` · `weather_parser` · `calendar_parser` · `email_parser`. See
`_claude_docs/_claude_docs/01 Method/shared/Component Map.md`.

## The contracts that bind your work

- **Output is `ParseResult`.**
- **A key never carries a foreign subject.** Collision safety never depends on an identifier the source
  chose. `calendar_parser`'s `(payload_hash, event_id)` is the exemplar.
- **Everything past the chain is derivable from it.** No clock, no path and no machine fact in derived
  state. **Code version lives in the repository and never in the data.**
- **A parser emits `role`**, a raw, unregistered, chain-derived string naming the structural position a
  mention sat in, **with a declaration of what each value means and what in your code tests it.**
  **`graph` maps `role` to a registered slot at its own build time.** **You never mint a slot.**
- **No test, tool or build writes under the real trunk.**
```

## Notes

- **Moved to the kit (generic):** "answer from the repository, not the contract", crews, no vault writes,
  no local vault copies.
- **Component list:** today's root lists four; `parsers/` also holds `location_parser` and
  `parsers_runner`. The vault should confirm the list against the Component Map; the overlay names
  whatever the map says.
- **Crews:** as for pipelines; `parsers/.claude/agents/` has the same three.
