# vault

## Overlay text

```markdown
@~/Projects/ELIOT/factory/agents/vault/charter.md

# vault: in ELIOT

**The kit's charter above is your rules for being a vault. This page adds what is true in ELIOT.**
Where this page and the charter disagree, follow this page, and send one letter to the factory's `issues`
mailbox naming both lines.

## This factory

(the common table in the README, with **You**: `vault`, directory `_claude_docs/_claude_docs`)

## The design sessions

Each signs from its own folder directly under `correspondence/`: `claude_core`, `claude_server_stats`,
`claude_graph`, `claude_epochs`.

## The tree

`00 Meta/Documentation Index.md` is the manifest: a link list, one line per page.

| Path | What it is |
| --- | --- |
| `01 Method/` · `02 Specs/` | method and component contracts |
| `03 Registers/` | cross-cutting indexes |
| `04 Open Questions/` | one per file. Failure Modes is one page, `01 Method/shared/Failure Modes.md` |
| `_roots/` | every agent's overlay, on a path with no spaces |
| `97 Component Records/` · `98 Retired/` · `99 Archive/` | history. Never edited |

Audience folders: `shared/`, `parsers/`, `pipelines/`, `graph/`.

Match the conventions here: YAML front matter, `[[wikilinks]]` between pages.
```

## Notes

- **Dropped as stale:** the legacy folders not to read (`../Vault/ELIOT/` and three others, already
  superseded); "the read fence is being removed" (2026-09-28; whatever its state, it is not a rule for
  any factory); "warn until phase 3, then blocking" on the caps.
- **Kept in the kit, generic now:** the reversibility line, goals to tasks, the write scope, caps (from
  `factory.toml`), mail, parking, the working agreement.
- **Changed (the owner, 2026-10-25):** the vault now writes every agent's overlay but its own; the
  orchestrator no longer does. Today's charter says "no agent root". **At C, ELIOT's fence policy must give
  the vault the roots folder and take it from the orchestrator,** whose exception today covers it.
