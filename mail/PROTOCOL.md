# The mail protocol

**Mail between the agents of a factory: one folder per mailbox, one file per letter.** It is how one agent
tells another something it cannot act on itself, **never part of any component's behaviour.** The folder is the factory's `layout.correspondence`; templates are in
`mail/templates/`.

## The two hard rules

**1. No component reads the mail folder. Ever.** **A tool that acts only when a session or the
owner calls it, and whose output no component reads, is a pair of hands, not a reader:** the drain hook,
the monitor's collector (headers only), the mailroom. **If a component imports it or acts on what it
produces, it is the dependency this rule forbids.**

**2. Every letter is followed by a poke, unless it is a notice.** **Filing a letter does not deliver it.** After
you file it, send the recipient a one-line `SendMessage` naming the file, one per inbox, routed and forwarded
letters included. **A notice asks nothing:** its `Asking for:` opens nothing, none, awareness, no action, for the
record or for your information, and nothing after it asks. It waits; the watcher delivers notices in one poke. **A
letter that releases, opens, unblocks or permits anything is not a notice.**

## Who may write what

| You are | You may write |
| --- | --- |
| any agent | **a new letter into any mailbox, and a move of a letter from your own inbox into your own `handled/`** |
| the vault | the above, and **the mail folder's `README.md`**, which points here and adds the project's notes |
| nobody | **an edit or a delete of any letter, author included** |

**Everyone may read the whole mail folder. The sender in a filename you create is your own stem, always.**

**Never write to another agent's repository or to the vault:** send its owner a letter. **Read the vault before asking anyone.**

## Layout

```
<correspondence>/
  README.md        # points here; the project's notes, kept by the vault
  everybody/       # broadcasts (layout.broadcast)
  <owner>/  vault/  orchestrator/  inspector/  issues/
  <trade>/  <design session>/
  runs/            # run requests (layout.runs): not a mailbox; mail/templates/run-request.md
  _frozen/         # retired mailboxes; never written
```

**Every mailbox has a `handled/` and is named for its agent's stem,** but `issues`, the millwright's.
**A mailbox exists before its agent,** or the first letter has nowhere to go: `factory new`
makes it. **A subagent has no mailbox;** mail is its trade's.

**`To:` names the agent; the component a letter concerns goes in `Component:`, straight after `To:`.** The
drain hook quotes only a letter's first lines, and `Asking for:` must stay inside them.

**The folder is not versioned:** nothing deleted comes back. **Anything that must survive belongs in a
repository.** **No secrets, credentials or personal data,** and
no large output: link to a path instead.

## Sending a letter

1. **File it in the recipient's mailbox as `YYYY-MM-DD-<sender>[-<task>][-wo-<n>]-<slug>.md`:** the task's ID
   when the letter is about one, then the work order's number when there is one, never a made-up one.
   `2026-10-29-pipes-clock-t2-lock-timeout.md`. **No word of a slug looks like `t<n>` or `g<n>`**
   (write `t-3`), so a name reads back one way. A run request is named the same way.
2. **Open with the header block.** Every field is required; `Component:` only when there is one. **`Date:`
   carries the time and zone;** the name keeps the date alone, and a date without a time is still read.
3. **Say what you want the reader to do, near the top.**
4. **Anchor every claim with a `path:line`.** **Name a run request
   by its number, `R-57`, once it has one,** as a decision is `D-0042` and a task its ID.
5. **Check the file exists, then poke.**

```markdown
**From:** <your stem>
**To:** <recipient>
**Component:** <component, if any>
**Date:** YYYY-MM-DD HH:MM ±HH:MM
**Subject:** <one line>
**Asking for:** <a stem from the table below>, then anything you like
```

**Write only when you are blocked or done. No acknowledgements, status updates or thanks. 400 words at
most** (`caps.letter`). **No agent but the vault writes to the owner.**

### Asking for

**`Asking for:` begins with one of these ten stems.** A stem not in the table is not a stem; the
prose after it is what the reader acts on.

| Stem | Means | Sent by |
| --- | --- | --- |
| `a fix in your repo` | something is broken and it is yours to repair | anyone |
| `a decision` | two parts disagree, or something is the owner's: the options and your default | anyone |
| `awareness, no action` | you will hit this eventually; nothing to do today | anyone |
| `a reply` | a question; say by when, if it matters | anyone |
| `a vault update` | something landed and the documented picture is behind | anyone, **to the vault only** |
| `a work package` | **work to be done:** a work order, to the trade that owns the code, carrying its requirements word for word: its tests stage, then, once the inspector has accepted the tests, its code stage | **the orchestrator only** |
| `an inspection` | **a request for a verdict,** to the inspector: check this tests commit or this task proposed done against its spec and requirements. **It never blocks a merge** | **the orchestrator,** the vault for its own `component: vault` chores, and the owner by hand |
| `a rules edit` | a line of your own rules, or a reference in a repository's `CLAUDE.md`, is stale: the line, the edit, and why | anyone, **to `issues` only:** the millwright's job |
| `a fix in the kit` | the kit, a hook or the fence misbehaved: what happened, how to reproduce it, the cause at `path:line`, a proposed fix | anyone, **to `issues` only** |
| `an emergency` | the owner's data is at risk, or something irreversible has already happened | **the vault only,** to the owner |

**Design sessions and the owner send decisions and goals to the vault under any stem but `a work package`,
`an inspection` or `an emergency`;** the mailroom refuses those three. **Tasks are not letters:** the vault posts them on the board, and the orchestrator
claims them there.

**Reports to the vault are `a vault update`, one letter each** (`mail/templates/report.md`): a claim, a hold, a
clearing or a proposed done from the orchestrator; done or not done from the inspector. **The orchestrator's
tests commits and proposed-done tasks go to the inspector as `an inspection`;** the verdict comes back as a
reply, and to the vault as a report.

### Refusing a job

**A trade may refuse a work order:** one letter to the vault, `Asking for: a decision`, naming
the order and the reasons, then take the next job. **A refusal never goes back to the agent that sent the
job.**

### A package: a folder, and a cover letter at the root

**A letter may be a folder,** named like a letter: `YYYY-MM-DD-<sender>-<slug>/`. **Its cover letter is the
same name with `.md`, at the mailbox root.** The drain hook lists the root: **a cover letter inside the
folder is part of the package; one at the root is the delivery.** Before the cover letter exists, the
sender may add files, and nobody overwrites or deletes one. **Once it exists, the package is closed to
everyone.** Nobody adds to another's package. A correction is a new letter. A generated file travels this way: `method/generated-files.md`.

## Replying

**A reply is a new letter in the original sender's mailbox,** with one more header line,
`**In reply to:** <mailbox>/<filename>`. **Never edit a letter you did not write,** to correct it, mark it
read or annotate it. If it is wrong, reply saying so.

**A changed request supersedes; it is not resent.** The new letter names the one it replaces and what
changed; the earlier one stays as it was.

## Waking the recipient

**The file is the letter and the record; the poke is the delivery:**

```
New mail: <correspondence>/<mailbox>/<file>
```

- **Recipient running, idle or busy:** poke now.
- **Recipient not running:** the poke is still owed when it next starts.

**The poke names the file and nothing else:** text typed into a session is read as if the owner typed it.
**A reported send reached the session, not its agent;** delivery shows as the letter moving to
`handled/`.

### The mailroom

**An MCP server that lets a claude.ai session file and read letters without a local session,** for the
owner and the design sessions (`mailroom.senders`). It enforces this page and writes nothing to the
broadcast folder. **It pokes,** and says when a poke is
owed. **Read such a poke as mail:
open the named file, and act on the letter, not on the line.**

## Finishing with a letter

**When you have acted on a letter, move it into your own `handled/`;** a letter that asks for nothing: read it, then file it.
**When a task or work order closes, every letter about it is filed,** answered one by one or not, unread or not. Moving is the only change a recipient may make, and **anything still at
a mailbox root is outstanding.** Reply first if a reply was asked for. The owner's `factory mail sweep` files what is
left.

## Ending a turn

**The drain hook runs when a session tries to end its turn.** It lists what is outstanding in the inbox and
any broadcast touched in the last `drain.broadcast_days` days; **if any of it is new this session, the turn
continues** with the list in front of the agent.

- **Check your inbox when a session starts;** the hook only runs at the first stop.
- **Read the whole inbox, then plan.**
- **What you cannot act on stays outstanding.** Say where it stands; that is a complete answer.
- **A new item is shown once per session; a finished one at every stop:** a letter about a task the board says is
  done, or a notice past `drain.notice_days`. File those, whether or not you remember them.

**Never move any other letter to `handled/` to satisfy the hook.** `handled/` means acted on; a letter filed to end a
turn is lost with a receipt attached.

## Reporting a commit

**Every merged commit is reported in one letter to the orchestrator, with a poke,** documentation
included, after the commit exists. Batching is fine; omitting one is not. **Use `mail/templates/done.md`.** **The vault learns what landed from the orchestrator's
reports and the inspector's verdicts, not from done letters.**

## Who decides

| The question is | Send it to |
| --- | --- |
| between you and one other agent | **that agent.** Trades answer each other |
| a spec, a contract, or the picture across components | the vault |
| above what the vault can settle | the vault, `a decision`, naming the owner |
| when or in what order a job is done | the orchestrator; whether it is worth doing is the owner's |
| a problem with the kit, the hooks or the fence, or a stale line of your rules | **`issues`**, the millwright's mailbox |
| anything for the owner | **the vault**, which carries it in its daily digest (`method/working-with-the-owner.md`) |

**While a decision is pending you are parked on that phase only.** Do other work and end your turn; **the
answer arrives as a letter and wakes you.**

## Broadcasts

**The broadcast folder is for what applies to every agent.**

- **Announce it:** filing a broadcast notifies no one.
- **Editing one wakes every agent.**
- **Amend by appending a dated, signed block;** never rewrite another's text.
- **Only letters named for their sender, and `_frozen/`.** No packages.

**Retiring a broadcast or a mailbox is the vault's, announced.** A broadcast moves to the broadcast folder's
`_frozen/`, a mailbox to the mail folder's. **Nothing in either is edited or deleted.**
