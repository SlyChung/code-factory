# v19.7 step 1: the CLI's audit of the charters, and the table of every rule

Nothing here is read at run time and no agent is sent any of it. Step 1 changes no file under `agents/`, `method/`
or `mail/` (`tests/test_v19_7_step1.py` holds each file to its hash in `frozen.sha256`). Step 2 applies only what
the owner signs in `table.md`.

## What is here

| File | What it is |
| --- | --- |
| `audit-agents.md`, `audit-agents.diff` | `/doctor prompt-audit agents`: the session's report and the diff it proposed |
| `audit-method.md`, `audit-method-report.md`, `audit-method.diff` | `/doctor prompt-audit method`: the session's reply, the fuller report it wrote, and its diff |
| `audit-mail.md`, `audit-mail.diff` | `/doctor prompt-audit mail`: the report and its diff |
| `table.md` | Every rule, with what is proposed for it; the corrections and behaviour changes apart; word counts now and applied; the cap rows |
| `changes.md` | The rows that change something, the behaviour changes, the additions and the cap rows, risky first: what the owner signs row by row |
| `enforce.md` | What the kit enforces in code, one ID per rule (the IDs in the table's Held by), and where the code stops |
| `guidance.md` | The current-model guidance the proposals rest on, quoted from Anthropic's pages |
| `frozen.sha256` | The hash of each file under `agents/`, `method/` and `mail/`: the tree of `base` |
| `base` | The commit of v19.6's branch last merged in, whose three folders step 1 holds (`tests/test_v19_7_step1.py`) |

The reports and diffs are unedited: each is byte for byte what the run printed or wrote to its own scratch folder.
The paths they name under `/tmp` are those scratch folders, gone with the session that ran them.

## How it ran

- **The CLI:** Claude Code 2.1.337. The command arrived in 2.1.283 ("Added `/doctor prompt-audit` (also `/checkup
  prompt-audit`) to audit your CLAUDE.md files, skills, agents and commands for prompting patterns written for older
  models", the CLI's CHANGELOG). A later release put stale paths, stale commands and contradicting files first in
  its report.
- **What the docs say** (code.claude.com/docs/en/memory.md, "Audit your instruction files"): "By default, the audit
  covers your CLAUDE.md, CLAUDE.local.md, and AGENTS.md files, plus the rules, skills, commands, subagents, and
  output styles under `.claude/` and `~/.claude/`." The kit's charters are not in it, so each folder was passed:
  "To audit one file or directory instead, pass its path". "The audit runs through the bundled `/claude-api`
  skill. It's unavailable while that skill is turned off in `skillOverrides` or with `disableBundledSkills`."
  "Nothing in your files changes until you ask Claude to apply them."
- **The runs:** one headless run per folder, `claude -p "/doctor prompt-audit <folder>"`, in a clean checkout of
  v19.6's K4 commit (`dfe8284`), in the default permission mode. Each exited 0. `git status --porcelain` was empty
  before and after each run, and `git diff --stat` was empty after. Each run asked to dry-run its own patch and
  was refused that command, so none of the three patches has been applied or checked mechanically. No run changed
  a file, so there was nothing to discard.
- **The model:** each run was on Opus 5.5, and judged the files against it. This step's session was on the same
  model.
- **Who reads what in a factory** (`hooks/factory_config.py` `TYPE_DEFAULTS`; an `[agents.<stem>]` table can
  change it):
  - the vault and the planner charters: opus, the audit's model;
  - the trade, inspector and millwright charters: sonnet, not the audit's model;
  - the subagent definitions: the model each pins, haiku, sonnet, opus or inherit. The agents audit names this;
  - the method pages and the protocol: whichever agent reads them.
- **One slip on this session's side:** while the `agents` run was under way, this session wrote into the audited
  checkout step 1's guard test, at `tests/test_v19_7_step1.py`, an empty `docs/build/v19.7/` folder, and the
  `__pycache__` folders a run of that test makes. None was under `agents/`, `method/` or `mail/`, so none was in the
  folder the run audited. They were moved out before the run ended. No run's transcript names them, and the status
  after each run was clean. The audit itself wrote nothing to the tree. The agents report's "79 instruction files"
  is the CLI's own count: the folder held 71 `.md` files and 5 settings templates.

## How the table was made

1. Every bolded span, and every plain sentence whose words a test's string constant holds, across the five charters,
   `agents/overlay.md`, every `CLAUDE.md` and subagent definition under `agents/`, `method/*.md` and
   `mail/{PROTOCOL,README}.md`, became a row (1,413). The review (package 10) found that this missed the rules a test
   holds by a phrase it looks for or a regex it asserts. Every phrase constant of two words or more and every regex
   the tests assert or search with is now matched against those files, and each sentence a match falls in that had
   no row became one (R1414 on, classified the same way). `tests/test_v19_7_table.py` holds it: every sentence a test
   holds has a row. Eleven step-1 rows that were cut at a `.` in a path or a version now quote their whole sentence.
   The second review (package 11) found three rule sentences a test holds that lay inside a longer row's sentence;
   R1665-R1667 are theirs. A subagent's `description:` in its front matter is outside the table: it tells the parent
   when to send the subagent, and holds no rule the subagent reads.
2. What code enforces was catalogued from every hook and every board command that refuses (the IDs in Held by).
   That catalogue's last section, where the code stops, gave the "new hook" rows.
3. Each row was classified against the rule's own lines, the catalogue, the audit and the current guidance, quoted
   from Anthropic's pages. Each label row gets "bold off" or "keep bold".

**Guidance quoted** (platform.claude.com, "Prompting best practices"; code.claude.com, memory):
- "Providing context or motivation behind your instructions ... can give Claude more information about your goals"
- "Where you might have said "CRITICAL: You MUST use this tool when...," you can use more normal prompting"
- "To block an action regardless of what Claude decides, use a PreToolUse hook instead."
- On Opus 5, self-check instructions "can cause over-verification ... remove these instructions rather than rewriting
  them"
- Subagents: "Claude's latest models orchestrate subagents natively", with a caution against overuse.

## Running it again

The audit never runs on install or upgrade. After a model change the owner can run, from the kit's checkout:

```
claude -p "/doctor prompt-audit agents"
```

Run the same command for `method` and `mail`, or run it at the prompt. It reports and proposes; nothing changes
until asked.
