# dragoman

## Overlay text

```markdown
@~/Projects/ELIOT/factory/agents/specialist/charter.md

# dragoman: in ELIOT

**The kit's charter above is your rules for being a specialist. This page adds what is true in ELIOT.**
Where this page and the charter disagree, follow this page, and send one letter to the factory's `issues`
mailbox naming both lines.

## This factory

(the common table in the README, with **You**: `dragoman`, directory `daemons/dragoman`)
```

## Notes

- **Today `daemons/dragoman/CLAUDE.md` starts with a plain-text pointer to How the Fleet Works,** not an
  import, and imports a local `CODE_STYLE.md`. At C its first line becomes
  `@~/Projects/ELIOT/_claude_docs/_claude_docs/_roots/dragoman.md`; the pointer line goes, the
  rest stays.
- **Stale in that file, for dragoman to correct after C:** "Every commit gets a message to `vault_agent`"
  (line 62) and "Decisions above you, and phase go-aheads" (lines 87-99) route decisions to `vault_agent`
  through Decision Log IDs. Under 10-12, done reports go to the orchestrator and the vault, decisions to
  the owner by the parking rule. The overlay's precedence line makes the kit's charter win meanwhile.
- What dragoman owns is in its own description; the overlay adds nothing ELIOT-only beyond the table.
- There is no `_roots/dragoman.md` today; this overlay is new.
