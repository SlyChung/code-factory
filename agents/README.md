# agents

One base model per agent type. A project's agent is a base plus a short overlay kept in the project's vault.

| Folder | Type | Holds |
| --- | --- | --- |
| `vault/` | one per factory: plans, keeps the records | `charter.md`, `settings.json`, `CLAUDE.md` |
| `orchestrator/` | one per factory: grounds tasks into work orders | `charter.md`, `settings.json`, `CLAUDE.md` |
| `inspector/` | one per factory: samples merged work | `charter.md`, `settings.json`, `CLAUDE.md` |
| `trade/` | one per group of similar repos; spawns crews | `charter.md`, `settings.json`, `CLAUDE.md`, `crew.md` |
| `specialist/` | long-lived, one repo with its own identity | `charter.md`, `settings.json`, `CLAUDE.md` |
| `component/` | a repo inside a trade | `CLAUDE.md` |
| `millwright/` | spawned to install releases, diagnose the factory and report bugs | `charter.md`, `settings.json`, `CLAUDE.md` |

Seeded from ELIOT: the vault's `CLAUDE.md`, and `_roots/` orchestrator, inspector, pipelines (as the trade)
and sandman (as the specialist), with each agent's settings. The `CLAUDE.md` templates, `crew.md` and the
component base are written after the first push.
