# Foundations

What no change may break. Every other rule in the kit, every overlay and every change to a factory is judged
against these eight. The millwright tests a rules edit against them; the vault tests a question against rule 1
before it decides one itself (`working-with-the-owner.md`). **A change that would break one is refused, with the
rule's number as the reason.** Only the owner changes this page, by a kit release.

1. **The owner decides** anything irreversible, anything touching the owner's data, anything that costs money, and
   whether something is worth building at all. Everything else is decided by whoever holds it, and reported.
2. **No agent widens its own permissions or edits its own rules.** Its settings, its charter, its overlay and the
   fence that holds it are someone else's to change, and a change to them is asked for, never made. The millwright's
   repairs and restarts are asked for too: the kit's own code checks each against its limits, and does it.
3. **Enforcement fails closed:** what cannot decide, refuses. A hook that cannot read its settings, a check that
   cannot run, a request it cannot parse: each is a refusal, never a pass.
4. **Done means proven:** a test or a check passed, on the inspector's word. A report, a reading of the code or
   an agent's confidence is not done.
5. **The owner's data stays the owner's:** never in a letter, a commit or an agent's reading. Tests use constructed
   data, with the shape of the real thing and invented values.
6. **One place per fact:** behaviour in the spec, agents' rules in the kit, settings in `factory.toml`, a
   repository's facts in that repository. A second copy is a fact that will drift.
7. **The kit is generic:** no project's name, path or person in it. What is one project's is a setting or a page
   in its vault.
8. **Every change is recorded and reversible:** a commit, a letter or a decision note, and a way back. A change
   with no record cannot be checked; one with no way back is rule 1's.
