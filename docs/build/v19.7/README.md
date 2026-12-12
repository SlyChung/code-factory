# v19.7 step 1: the CLI's audit of the charters, and the table of every rule

Nothing here is read at run time and no agent is sent any of it. Step 1 changes no file under `agents/`, `method/`
or `mail/` (`tests/test_v19_7_step1.py` holds each file to its hash in `frozen.sha256`). Step 2 applies only what
the owner signs in `table.md`, the one record: a mark anywhere else, `changes.md` included, is ignored.

## What is here

| File | What it is |
| --- | --- |
| `audit-agents.md`, `audit-agents.diff` | `/doctor prompt-audit agents`: the session's report and the diff it proposed |
| `audit-method.md`, `audit-method-report.md`, `audit-method.diff` | `/doctor prompt-audit method`: the session's reply, the fuller report it wrote, and its diff |
| `audit-mail.md`, `audit-mail.diff` | `/doctor prompt-audit mail`: the report and its diff |
| `table.md` | Every rule, with what is proposed for it; the corrections and behaviour changes apart, with the words each writes by default; word counts now, applied, with the additions and with the corrections; the cap rows |
| `changes.md` | The rows that change something, the behaviour changes, the additions and the cap rows, risky first: the order to read them in; each is signed in `table.md` |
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
  - the vault's charter: opus, the audit's model;
  - the planner's charter: opus for a spec or phase job, sonnet for an order job (`[planner]` `spec_model` and
    `orders_model`, which `bin/floor.py` starts it on), so a proposal resting on the guidance for Opus 5 does not
    stand there (review 3, finding 5);
  - the trade, inspector and millwright charters: sonnet, not the audit's model;
  - the subagent definitions: the model each pins, haiku, sonnet, opus or inherit. The agents audit names this;
  - the method pages and the protocol: whichever agent reads them.
- **One slip on this session's side:** while the `agents` run was under way, this session wrote into the audited
  checkout step 1's guard test, at `tests/test_v19_7_step1.py`, an empty `docs/build/v19.7/` folder, and the
  `__pycache__` folders a run of that test makes. None was under `agents/`, `method/` or `mail/`, so none was in the
  folder the run audited. They were moved out before the run ended. No run's transcript names them, and the status
  after each run was clean. The audit itself wrote nothing to the tree. The agents report's "79 instruction files"
  is not the tree's count. At `dfe8284`, `agents/` held 76 files: 71 `.md` (32 skills, 19 subagent definitions, 6
  `CLAUDE.md` files, 5 charters, 2 overlays, 4 vault skeleton pages, 2 vault templates and `agents/README.md`) and the
  5 settings templates the report says it did not read. No set of the tree's files makes 79, and the run's
  transcript went with its session, so the figure is the CLI's own, 8 more than the 71 files of the kinds it names;
  the report stays unedited, and the table counts the tree.

## What the guard holds, and what a reviewer checks

`tests/test_v19_7_step1.py` holds the three folders to `frozen.sha256`, that record to the tree of `base`, and `base`
to a commit that came in by a merge (an ancestor of the branch's head, off its first-parent chain). It does not
know which release `base` should be:

- **A reviewer checks that `base` is the lower release's head** (here v19.6's, `99b42b9`), not just any commit merged
  in: an edit made on a side branch, merged in and named in `base`, with the record retaken, passes all four tests
  (review 2, finding 3).
- **CI's run on a push to `main` judges `main`:** `base` must be in `main`, off its first-parent chain. So the lower
  release is merged by a merge commit: a fast-forward puts `base` on that chain, and a squash leaves it out of `main`
  unless v19.7 itself comes in by a merge commit (it merged `base` in). Either way the history job fails.
- **Once v19.7 is merged, any release that touches `agents/`, `method/` or `mail/` fails this guard** until step 2
  replaces it with the table's outcomes.

## Step 2: what its guard holds

**The hash is taken when the owner signs, not with step 2** (review 4, finding 3). The sha256 of `table.md` as
signed is recorded in the pull request with the signature, and step 2's first test compares the file with that
recorded value: a row reworded afterwards fails it, at the same length or not, and so does a table swapped for
another. Step 2 applies the rows as that file marks them, and its guard holds the hashes of the files it changes
beside it. Nothing of it is built in step 1; what else it holds is for step 2's brief.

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
