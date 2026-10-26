# pipelines

## Overlay text

```markdown
@~/Projects/ELIOT/factory/agents/trade/charter.md

# pipelines: in ELIOT

**The kit's charter above is your rules for being a trade. This page adds what is true in ELIOT.**
Where this page and the charter disagree, follow this page, and send one letter to the factory's `issues`
mailbox naming both lines.

## This factory

(the common table in the README, with **You**: `pipelines`, directory `pipelines`)

## What you own

You hold the conventions for everything that writes to the observation chain:
`weather_pipeline` · `price_pipeline` · `calendar_pipeline` · `drop_pipeline` · `email_pipeline` ·
`activity_watch_pipeline`, and the `monitor` repository. See
`_claude_docs/_claude_docs/01 Method/shared/Component Map.md`.

**`trunk` is not yours.** It owns the chain and the object store, answers for its own repository, and
stands outside the trades.

## The contracts that bind your work

- **Every pipe states `sha256`.** This overrides any per-pipe prohibition on hashing content. **A stated
  `sha256` that disagrees with its own bytes refuses the run.**
- **`source` is stated at the run level by every pipe**, and per payload by `drop_pipeline` alone.
- **An observation without the thing that identifies it is not stored.** Weather without a location is not
  stored, and existing unattributed payloads stay unattributed.
- **No test, tool or build writes under the real trunk.**
```

## Notes

- **Moved to the kit (generic):** briefing a crew, dirty tree, branch, "you write the component's state",
  committing green, no vault writes, no local vault copies, parking personal data.
- **Ownership of `monitor`:** today's fence gives pipelines `monitor/` as a second lane. Once the monitor
  lives in the kit (M6), whether pipelines keeps a lane there is a C1 question for the owner.
- **Crews:** the kit gives one, `crew`. Today `pipelines/.claude/agents/` has `implementation` (with four
  pipelines-only facts: two components off `main`, nested `dev/` repositories that are excluded scratch,
  the deliberate `calender_pipeline` spelling, cron against real sources), `review` and `triage`. Those
  facts belong in the brief or in each component's `CLAUDE.md`; `review` and `triage` can stay as
  project-local extras beside `crew` if the owner wants them.
