# method

The shared rules every agent in every factory reads. Each charter in `agents/` points here; a project adds
its own rules on its rules page, named in each overlay.

| Page | Covers |
| --- | --- |
| `foundations.md` | what no change may break: the eight rules every other rule and every change is judged against |
| `how-the-factory-works.md` | who does what, done, parking, mail in brief, the factory itself. **Where another page disagrees, this one and the project's rules page win** |
| `may-do-without-asking.md` | what any agent does without asking, and the short list that waits for the owner |
| `testing.md` | what "tests green" must include, and the pending list |
| `failure-modes.md` | a checklist of mistakes factories have made; read before reporting |
| `naming.md` | one stem per agent across every namespace; the Python floor for agents' environments |
| `code-style.md` | how code is written and presented |
| `vault-layout.md` | where each note of the vault lives: a folder per goal for tasks, conformance, questions and decisions; spec pages by system area |
| `gap-hunt.md` | hunting a goal's design gaps before it opens: the seven kinds, the nine steps, each gap a row of the unplanned board, what the kit counts |
| `closing-a-phase.md` | how a phase ends (v22.3): the must-finish list and the punch list, its limit, the one check of the whole phase, what is carried to the next |
| `merging.md` | an order's own copy, how its tests run there, and the kit's merge: what comes back, what is looked at again |
| `handoff.md` | the handoff note: when a long-lived agent is asked for one, what it holds by type, where it lives, and that a fresh session reads it after its rules and before its inbox |
| `generated-files.md` | a table on a spec page that code reads: the `generates::` mark, `factory table make`, `install` and `check`, what the fence refuses, a changed table |
| `change-orders.md` | a change to the spec as a list of deltas: the form, `factory spec apply`, what moved, the requirement form on every spec commit |
| `spec-system.md` | how the vault writes the spec and the board: sections and states, requirements and tests, `replaces:`, the conformance record, goals and their dates, tasks, phases, holds, upgrades as decisions |

No file name here has a space: an import path with one fails silently.
