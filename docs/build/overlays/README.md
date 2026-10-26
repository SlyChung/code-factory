# ELIOT's overlays

M2, 2026-10-25. **What each of ELIOT's overlays must say once the base charters are generic.** For
the owner to hand to the vault at C1; the millwright does not edit the vault. One file per agent: the
overlay text to put at `_claude_docs/_claude_docs/_roots/<stem>.md`, then notes on what changed against
today's root.

## How the chain changes at conversion

| Today | After C |
| --- | --- |
| `<agent>/CLAUDE.md` = `@../_claude_docs/_claude_docs/_roots/<stem>.md` | unchanged |
| `_roots/<stem>.md` = the whole charter, ELIOT's and the type's mixed | the overlay: line 1 imports the kit's charter, then ELIOT's facts and ELIOT-only rules |
| shared rules: `01 Method/shared/How the Fleet Works.md` | the kit's `method/how-the-factory-works.md` for every factory, plus ELIOT's page for what is only ELIOT's |

The kit's path is written as `~/Projects/ELIOT/factory` throughout; if the checkout moves, only
the import lines change.

## Common to every overlay

The "This factory" table, filled for ELIOT:

| | |
| --- | --- |
| **Owner** | The owner. Mailbox: `correspondence/owner/` |
| **Mail** | `~/Projects/ELIOT/correspondence/` |
| **Kit** | `~/Projects/ELIOT/factory`, release v9. Shared rules: `method/how-the-factory-works.md` there |
| **Project rules** | `_claude_docs/_claude_docs/01 Method/shared/How the Fleet Works.md`, cut down at M3 to what is only ELIOT's |
| **What you may do unasked** | `_claude_docs/_claude_docs/03 Registers/shared/What You May Do Without Asking.md` |

## Settings that differ from the kit's defaults

Carried in ELIOT's `factory.toml`, not in the overlays:

| Agent | Kit default | ELIOT today |
| --- | --- | --- |
| orchestrator, inspector | 400k context | 500k (the BRIEF's 400k is a C-phase change for the owner to take or not) |
| inspector | allow edits in its own mailbox and the orchestrator's inbox | also `correspondence/vault/*` |
| orchestrator, inspector | — | deny reading `03 Registers/Where This Is Going and What Gates It.md` |
| trades | one crew, `crew` | three: `implementation`, `review` (read-only tools), `triage` (haiku). See the trade notes |
| sandman | specialist defaults (sonnet, 400k) | no model or context set today |

## Files

`vault.md` · `orchestrator.md` · `inspector.md` · `pipelines.md` · `parsers.md` · `graph.md` · `trunk.md` ·
`dragoman.md` · `sandman.md` · `millwright.md`
