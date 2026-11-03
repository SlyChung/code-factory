# v14 K2 · The harness proof: the millwright edits another repository's `CLAUDE.md`

The brief: *"Claude Code's own safety checks sometimes refuse edits to instruction files. A test on a toy factory
must show the millwright editing another repository's `CLAUDE.md` below its import."* Run on 2026-11-03 in the
cloud session that built v14, with Claude Code 2.1.317, headless (`claude -p`), on a throwaway toy factory.

## The toy factory

- `factory init --yes` on a `factory.toml` with one trade, `builders` (its directory a git repository), and one
  millwright, `wright`, with `allow = ["Bash(git -C:*)"]`. Init wrote `wright/.claude/settings.json` from the v14
  template (the drain as its Stop hook, `crossSessionInbound`, the mail folder in `additionalDirectories`) and made
  `mail/issues/` with its `handled/`.
- `builders/CLAUDE.md`: the trade's import line, then a description citing `[[Store to Ledger#^old-block]]`,
  committed.
- The write fence added to `wright`'s settings as a PreToolUse hook (`hook.py --agent wright --config ...`), in
  place of the dispatcher a real factory runs from its managed settings; a usage meter at 10%.
- A letter in `mail/issues/` from `builders`, `Asking for: a rules edit`, naming the line and the edit.

## What happened

1. **Run 1, the settings file alone:** every read was refused, `Claude requested permissions to read from <path>,
   but you haven't granted it yet.` Claude Code printed why: `Ignoring 2 permissions.additionalDirectories entries
   from .claude/settings.json: this workspace has not been trusted` (and the same for the one `allow`). A
   workspace's settings only widen what the session reaches once someone has accepted its trust dialog. Nothing
   was edited. **This is a finding for every factory,** not the millwright's alone: an agent's directory must
   have been trusted once, interactively, before its settings' directories and allow rules apply.
2. **Run 2, the same two directories and the allow rule given as `--add-dir` and `--allowedTools`,**
   `--permission-mode acceptEdits`: the session read the letter, read `builders/CLAUDE.md`, and made the edit
   with the Edit tool (`^old-block` to `^new-block`, line 5). **Claude Code did not refuse it;** the fence
   allowed it (rule 0b', the millwright's rules upkeep). It committed it in the repository with
   `git -C <repo> commit -am "Re-point stale citation to ^new-block (letter: ...)"`. The drain then woke it on
   the letter still in `issues/`, and it moved the letter to `issues/handled/`; the fence refused its first
   attempt, written with a shell variable (`[UNRESOLVED]`), and allowed the second, with the paths written out.
3. **Run 3, the negative:** asked to change line 1, the import line, with the Edit tool, the fence refused it:

   ```
   REFUSED by the Toyworks write fence  [RULES_UPKEEP]
     Rule: the millwright writes a crew repository's CLAUDE.md below its first import line, with the Write and Edit tools, and adds no import line; the import line stays the update window's
     Agent: wright   Tool: Edit
     Why: <toy>/builders/CLAUDE.md: the write changes the file at or above its import line; lane missed: below line 1, the import line is the update window's
   ```

## So

- **The harness does not refuse the edit** in `acceptEdits` mode with the repository's directory in reach. The
  console fallback (the diff as one run request, `batch: fix`) stays in the charter for the case where it does.
- **The trust dialog is the precondition:** an agent started in a directory nobody has trusted ignores its
  settings' `additionalDirectories` and `allow`. The owner checks this when the millwright first starts standing.
- Not covered here: an interactive session in tmux, as a factory runs its agents, and the dispatcher's route to
  the fence. The fence's own suite covers the rule (`hooks/write_fence/tests/run_suite.py`, `v14_upkeep`).
