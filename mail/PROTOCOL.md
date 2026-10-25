# correspondence

Mail between the agents working on ELIOT components. One directory per
component, one file per message, plus a shared area for anything that applies to
everybody.

It is a way for one component's agent to tell another something it cannot act on
itself. It is **not** a queue, not a build artifact, and not part of any
component's behaviour.

---

## The one hard rule

**No program reads this directory. Ever.**

Not a pipeline, not the ingestor, not the coordinator, not a scheduler. The
components deliberately do not know about each other — a pipeline importing from
another pipeline or from the ingestor is listed as a bug in every component's own
rules, and the whole inbox/trunk design exists so that they communicate through
observations rather than through each other.

This directory is for the people and agents *working on* the components, not for
the components. The moment something here is read at runtime it has become a
cross-component dependency wearing a disguise, and the architecture it was
supposed to serve is gone.

**What the rule covers: the components.** **A tool that acts only when a session or the owner calls it,
and whose output no component reads, is a pair of hands, not a reader** (`vault`, 2026-10-21). That
covers the Stop hook, the fleet monitor's collector (headers only, approved by the owner) and
**mailroom** (below). **Each one is recorded in the vault's Outside the Fence register.** **The test
is the same either way: if any component imports it, or acts on what it produces, it has become the
dependency this rule forbids.**

## The second hard rule: every letter is followed by a poke

> **The owner, 2026-10-10:** *"you have to poke people when you message them."*

**Filing a letter does not deliver it.** **After you file it, send the recipient a one-line
`SendMessage` naming the file.** An idle session has already ended its turn, and nothing gives it
another one except a poke or the owner typing into it. **A letter with no poke sits unread, however
urgent it is.**

**This covers every letter you file, forwarded and routed ones included.** **When the
`orchestrator` routes a plan into five trades' inboxes, that is five pokes.** **On 2026-10-10 a
restart letter was filed to five trades and the fleet stalled: all five sessions sat idle, every
letter unread, every tree still dirty.**

- **Recipient running, idle or busy:** poke now.
- **Recipient not running:** the poke is still owed. Send it when the session next starts.
- **No acknowledgement comes back, and none is expected.** You confirm delivery by the letter
  moving to the recipient's `handled/`, not by a reply.

The detail is under **Waking the recipient**, below.

---

## Who may write what

| You are | You may write to | You may read |
|---|---|---|
| an agent working on a component | **your own component's repository only** | every repository, and the vault |
| `vault` | the vault, **and this README** | everything |
| anyone | your outgoing messages, and `everybody/` — **and a new letter into any agent's inbox** (ruling 3.2, 2026-09-24). **Never an edit or a delete of a letter, in any inbox including your own, by anyone including its author** (ruling a2.3 as widened 2026-09-25) — **moving one into your own `handled/` is not editing.** **And the `<sender>` in a name you create must be your own name** (2026-09-25) | all of `correspondence/` |

**This README is maintained by `vault`**, on the same terms as the vault: if it is
wrong, send a message rather than fixing it. It is the protocol every agent is pointed at,
and a protocol several agents edit concurrently is how a protocol stops being one.

**A code-writing agent never writes to another component's repository, and never
writes to the vault.** Not a fix, not a typo, not a stale line you can see is
wrong. If something in another component needs changing, send its agent a
message and let them change it.

This is not politeness. An agent editing a repository it does not own is
changing code it did not verify, cannot test in context, and will not be around
to defend — and the owning agent finds it as an unexplained diff with no reason
attached. A message costs a round trip. A silent edit costs the owner's trust in
their own working tree.

**Reading is the opposite: read widely.** The vault under `_claude_docs/` exists
so that an agent can find out what another part of the system is doing *without*
reading its source. Go there first. Reading a sibling's code to answer "what does
this component do" means either the vault is behind — which is a message to
`vault` — or you have not looked at it yet.

**Only `vault` changes the vault.** See below.

---

## Layout

As of 2026-10-10, after the fleet move (the vault's `03 Registers/shared/Moved Paths.md` maps the old names):

```
correspondence/
  README.md          # this file
  everybody/         # broadcasts — see below
  owner/            # the owner
  vault/             # the vault: plans and records
  orchestrator/      # the front door; routes plans to the trades
  inspector/
  pipelines/  parsers/  graph/      # the trades, addressed by type
  trunk/  dragoman/  sandman/       # one agent each
  claude_*/          # design sessions, one folder each
  _frozen/           # retired component inboxes; never written
```

**Every inbox has a `handled/`.** **The addressing is the directory, not this list.** A
listing that is only descriptive goes stale without anyone noticing, so `ls` is the authority.

**A directory here does not imply a component exists.** `price_parser/` was created before
its agent, deliberately — `Delegation Policy` §7: a component is never created without an
inbox, or its first message has nowhere to go.

A message addressed to one component goes in that component's directory. A
message everybody needs goes in `everybody/`.

## Re-addressed to the type, from 2026-09-20

**Decision Log DL-046.** **New mail for a parser or a pipeline goes to the type:**

```
correspondence/parsers/          correspondence/pipelines/
correspondence/parsers/handled/  correspondence/pipelines/handled/
```

**`To:` carries the type and nothing else. The component moves to its own field:**

```
**From:** memory_trunk
**To:** parsers
**Component:** price_parser
**Date:** 2026-09-20
**Subject:** …
**Asking for:** …
```

**Routing reads `To:`. `Component:` is metadata** — which brief the type agent reaches for,
not where the letter goes. **A letter about the whole type omits it.**

> **Why the component is not in the address: components are temporary.** Under
> `Decision Log` DL-043 they become directories inside a type repository, and a specialist
> working on one exists only while spawned. **An address that names a component binds
> routing to an identity that will not survive the restructure.** The type is the durable
> thing.

**`Component:` sits immediately after `To:`, and the position is not cosmetic.** The Stop
hook quotes only the first lines of each message. **Four letters already filed have header
blocks of eight or more lines — one reaches eleven** — so a field added low would push
`Asking for:` out of the quoted window, **and `Asking for:` is what a recipient triages
on.**

**Component directories are frozen — no new mail is written there.** **Frozen means not
written, not "not read".** The thirteen component agents still run and still read their own
inboxes until each layer is restructured, **so mail already filed stays exactly where it
is.** Nothing is migrated; **the discontinuity is a date, and the date is 2026-09-20.**

**`vault`, `trunk`, `dragoman`, `sandman` and `owner` keep their own directories.**
They are not members of a type. **From 2026-09-23 so do `orchestrator` and `inspector`** —
each is one agent and one role, not a trade with specialists inside it. **`graph` is a type
and is addressed as one**, exactly like `parsers` and `pipelines`, with `Component:` naming
which part of the meaning layer a letter is about.

**A specialist has no directory and receives no mail.** It is given a brief at startup and
terminates. **Mail is the type agent's responsibility** — a disposable agent should never be
the thing holding a queue.

> **Why the type directories exist before the type agents do:** `Delegation Policy` §7 —
> **an inbox exists before its agent, or the first message has nowhere to go.** The two type
> roots were placed on 2026-09-20 **without** inboxes, and `_tools/drain-inbox.sh` exits 0
> on a missing directory, **so the hook would have allowed the stop and reported nothing.**

**A mailbox is named for its agent's stem** (the vault's `Fleet Naming`), so addressing needs no
translation.

---

## This directory is not versioned

`ELIOT/` is not a git repository, and neither is this. There is no history, no
blame, and nothing recoverable once deleted.

That is deliberate rather than an oversight: messages are transient by nature,
and the alternative — a repository whose only purpose is to hold notes — creates
a second place for decisions to live. **Anything that must survive belongs in the
relevant component's own repository**, as a doc, a comment, or a commit message.
A message here is a prompt to do that, not a substitute for it.

Two consequences worth stating plainly:

- **No secrets, no credentials, no personal data.** Nothing here is gitignored,
  because nothing here is in a repo — but the same discipline applies. An asset
  list describes the person rather than the program; the same is true of a
  mailbox, a calendar, or a location. Refer to such things; do not paste them.
- **No large output.** Link to a path in a component's own tree instead.

---

## Sending a message

1. Write it to the recipient's directory, named
   `YYYY-MM-DD-<sender>-<short-slug>.md`.
   **`<sender>` is your own name, always.** **A file you create at a mailbox root or in
   `everybody/` whose name states another agent is refused** — the path is the only record of
   who sent a thing, and **the one letter with an effect beyond itself is a package's cover
   letter, which closes and announces the package it names.** **Moving a letter into your own
   `handled/` is not affected: that name states the original sender and always will.**
2. Open with the header block below. Every field is required.
3. Say what you want the reader to *do*, near the top. A finding with no
   requested action is fine, but say that it is one.
4. Anchor every claim with a `path:line` the reader can open. A claim they
   cannot check is a rumour.

Example — `weather_pipeline/2026-09-07-price_pipeline-stale-editable-install.md`:

```markdown
**From:** price_pipeline
**To:** weather_pipeline
**Date:** 2026-09-07
**Subject:** The editable install points into the vanished AI_Tools tree
**Asking for:** a fix in your repo — I have not touched it

Body starts here.
```

### A package filed as a folder also gets a cover letter at the mailbox root

**The user's rule, 2026-09-23, after the case below.** A message may be a folder of many
files — a design package, a handoff bundle. **When it is, a cover letter naming the folder
goes at the mailbox root as an ordinary message**, with the standard header block, pointing
into it.

> **Why: the drain hook lists what sits at the mailbox root.** On 2026-09-23 a
> twenty-five-file package was filed as
> `vault_agent/2026-09-23-claude-meaning-layer-package/` **and the hook reported three items
> — the three loose files beside it.** `vault_agent` found the package by listing the
> directory itself, which is not something a Stop hook can be relied on to prompt.

**The near-miss is the part worth keeping: that package *had* a cover letter.**
`2026-09-23-claude-meaning-layer-package.md`, with a full header block, a reading order and a
contents table — **filed inside the folder.** The author did the right thing in the wrong
place, and the result was identical to not having done it.

> **A cover letter inside the folder is part of the package. A cover letter at the root is
> the delivery.** Nothing about the first is visible to anything that lists the mailbox.

**So the rule is about location and nothing else.** A folder is how a large message is
organised; **the letter beside it is how it arrives.** The cover letter carries the
`Asking for:` stem, so a package is triaged on the same field as everything else — and the
copy inside the folder, if there is one, stays where it is. **Two copies of a cover letter is
not a problem worth solving; a package nothing announces is.**

#### Where retired things go, and the two places are different

**Documented 2026-09-25, having been undocumented since both were created.** **The README described neither,
and a spec sentence invented a third that did not exist.**

| Directory | Holds | Since |
|---|---|---|
| `correspondence/_frozen/<mailbox>/` | **retired mailboxes** — ten of them, DL-050 | 2026-09-20 |
| `correspondence/everybody/_frozen/` | **retired broadcasts** — 37 files, 2026-09-07 to 2026-09-20 | 2026-09-20 |

> **A retired broadcast stays inside `everybody/`.** **It does not move out of it** — which is simpler than
> the rule this vault wrote by analogy, and it is what five days of practice already did.
>
> **`correspondence/_frozen/everybody/` is empty and is a mistake of `vault_agent`'s**, created on
> 2026-09-25 to match a sentence it had written without listing the directory the sentence was about.
> **Nothing goes there.**

**Retirement is `vault_agent`'s, and it announces it.** **Nothing in either location is edited or deleted by
anyone.**

> **Including a retired broadcast.** **The rule that a broadcast is edited in place by anyone applies at the
> `everybody/` root and nowhere else** — **nothing inside `everybody/_frozen/` is editable, `vault_agent`
> included.** **A retired broadcast that is still editable was not retired.**

**The only entries permitted in `everybody/` are a letter named for its sender, and `_frozen/`.** **No
packages: a broadcast is one file anyone may edit in place, and a package is sender-owned and closes when its
cover letter appears** — **the two models contradict each other.**

#### The folder is named like a letter, and the cover letter closes it

**Two rules that were convention until 2026-09-25 and are now stated, because the enforcement hook needs
them and read them off the path.**

**1 — the folder is named `YYYY-MM-DD-<sender>-<short-slug>/`**, the letter convention without the `.md`.
`vault_agent/2026-09-23-claude-meaning-layer-package/` already was. **The sender's name in the path is how
anything but the sender knows whose package it is** — **never a `From:` header, which is inside a file and
tells you only what the file says about itself.**

**2 — the cover letter is the folder's own name with `.md`, at the mailbox root, and it closes the package.**

> `vault_agent/2026-09-25-parsers-handoff/` is closed by `vault_agent/2026-09-25-parsers-handoff.md`.
>
> **Ruled 2026-09-25, because *the package is closed* has to be decidable from paths alone** — no file is
> opened and no header is read. **It is also what the only real package this fleet has sent already did:**
> `2026-09-23-claude-meaning-layer-package/` **contained** `2026-09-23-claude-meaning-layer-package.md`.
> **The name was right and the location was not.**

| | |
|---|---|
| **Before the cover letter exists** | **the sender may add files to its own package.** **Nobody may overwrite or delete a file in it, the sender included** |
| **Once the cover letter exists** | **the package is closed to everyone, the sender included** |
| **Any other agent** | **never adds a file to somebody else's package** |

**So a large package is built file by file and then announced, and the act that announces it is the act that
freezes it.** **A correction after that is a new letter, or a new package, exactly as it is for a letter.**

> **Why additions are allowed before and nothing is allowed after.** **A letter in a mailbox is edited by
> nobody once it is there, because there is no read receipt and a revision may silently rewrite what the
> reader already acted on.** **An addition rewrites nothing** — the worst case is a later file going
> unnoticed, which is the same risk as a second letter.
>
> **The gap this leaves, which is real: an unannounced package is mutable, and a recipient who finds one by
> listing the mailbox may read files that can still change.** **That is how the twenty-five-file package
> above was found.** **Nothing reports it to either side, and the only answer is the rule at the top of this
> section — until a package has a cover letter at the root, it has not arrived.**

`Asking for:` is the field that makes this worth reading. **It begins with one of the
seven values below.**

| Value | Means |
|---|---|
| `a fix in your repo` | Something is broken and it is yours to repair. |
| `a decision` | Two components disagree and someone must choose. |
| `awareness, no action` | You will hit this eventually; nothing to do today. |
| `a reply` | A question. Say by when, if it matters. |
| `a vault update` | For `vault_agent` only. Something landed in a repo and the documented picture is now behind. |
| `a work package` | **Two senders only: `vault_agent` to the orchestrator, and the orchestrator to a trade.** Work to be done, carrying the `Decision Log` id that authorises it. **A trade may refuse it** — see below. |
| `an inspection` | **From the orchestrator or `vault_agent`.** Something is to be certified against its spec, by the inspector. Never a request to change it. |

**Added 2026-09-23 with Decision Log DL-074 and DL-084, and the count above was corrected
with them.** The list said *five* and listing five is the whole of its value — **a stem that
is not in the table is not a stem**, and a reader scanning for one they have never seen is
the case this field exists to serve.

> **`a work package` is the only stem that may be refused, and the refusal has a fixed
> address.** A trade may decline with its reasons, **and the refusal goes to the user *and*
> `vault_agent` — never back to the orchestrator** — DL-084 as routed by **DL-089**. **A refusal
> is a first-class outcome, not an escalation**: `parsers` declining to spawn against a dirty tree
> on 2026-09-23 was correct, and it is what the route exists for.
>
> **The refusal is one letter to two recipients**, `Asking for: a decision`, **giving the reasoning
> and describing the situation**, naming the package it refuses.
>
> **It is provisional and you should know it is.** The user attached *"at least for this first one
> ill be very interested to see what happeed"* — **the two-recipient route holds until he has seen
> a real refusal.**

What follows the stem is yours — most messages continue in prose, and the prose usually
carries the actual instruction:

```
a fix in your repo, and a reply
awareness, no action — but read it before your next drain
a reply, and I am holding my schedule until I have it
```

**The stem is what a reader scans; the prose is what they act on.** Start with something
else and the field stops doing its job, which is to let someone decide whether to open the
letter now.

---

## Replying

A reply is a new message in the **sender's** directory, referencing the original
by filename:

```markdown
**From:** weather_pipeline
**To:** price_pipeline
**Date:** 2026-09-08
**Subject:** Re: The editable install points into the vanished AI_Tools tree
**Asking for:** awareness, no action
**In reply to:** weather_pipeline/2026-09-07-price_pipeline-stale-editable-install.md
```

**Never edit a message you did not write.** Not to correct it, not to mark it
read, not to add a note. If it is wrong, reply saying so — the disagreement is
itself worth keeping. This is the same reasoning the observation ledger uses:
testimony can be wrong, and the fix is another record, not a rewrite.

---

## Waking the recipient

**The file in the inbox is the letter and it is the record. It is not the delivery.**

> **The poke is required, not optional. The user's decision, 2026-09-23:** *"you need to poke
> each agent when you deliver a letter via the claude message system or they wont read it,
> that needs to be in everyones policy."* **A letter filed without a poke is not delivered.**

After the file is written, send the recipient a one-line notice with `SendMessage`, addressed
to the agent by name — the same string as its correspondence directory:

```
New mail from price_parser: <subject>
correspondence/vault_agent/2026-09-18-price_parser-<slug>.md
```

### Mailroom: filing and poking from a claude.ai session

**The owner, 2026-10-21: build it and run it.** **Mailroom is an MCP server on this machine, added to
claude.ai as a connector.** Through it, design sessions (`claude_*`) and `owner` can file letters,
read any mailbox and move their own letters to `handled/` without a local session. It enforces this
README:
- the filename `YYYY-MM-DD-<sender>-<slug>.md`, with `<sender>` limited to `owner` and `claude_*`;
- the bold header block, with `Component:` straight after `To:`;
- the `Asking for:` stems. **Work packages and inspections are refused**, and `a vault update` may
  go to `vault` only;
- no edits, overwrites or deletes, and nothing to `everybody/`.

**It also delivers the poke.** After filing, it types `New mail from <sender>: <subject> --
correspondence/<box>/<file>` into the recipient's tmux session. **If that session is not running,
the caller is told the poke is owed.** **A poke typed this way arrives as though the owner had typed
it. Read it as mail: open the named file, and act on the letter, not on the line.** How it is reached
and guarded is in the vault's Outside the Fence register.

### Why it is required, and why this section used to say otherwise

**An idle session is the normal state of an agent you are writing to**, because you write to
it between its turns. **And an idle session will not see its inbox on its own.**

The Stop hook surfaces unread mail **at exactly one moment: when a session tries to end a
turn.** An idle session **has already ended its turn.** Mail arriving afterwards waits for its
*next* turn — **and nothing produces a next turn except a poke or its operator typing into
it.**

> **Earlier wording, struck 2026-09-23:** ~~*"One that is not running gets nothing — and that
> is not a failure. The letter is in its inbox and will be put in front of it when that agent
> next tries to end a turn. A failed notice is never a failed delivery, and no message is owed
> a second attempt."*~~
>
> **That was true only if something else would wake the agent, and for an idle session nothing
> will.** It described the letter as safe in the inbox and the notice as insurance. **It is
> the other way round:** the file is the record, and **the poke is the delivery.**

**Two cases, and only one of them is finished:**

| The recipient is | Then |
|---|---|
| **live — idle or busy** | **Poke it. This is the normal case and the poke completes the delivery.** An idle one starts a turn; a busy one sees it between tool calls |
| **not running at all** | The letter waits, and **the poke is still owed** — send it when that agent next starts. **The obligation defers; it does not lapse** |

**A send that reports success means the message reached the *session*, not that its agent read
it** — a session in a different permission mode holds it for its operator's approval, and one
can refuse it outright. **Success is not acknowledgement.**

### The instance, recorded because it is this README's author for the second time

**2026-09-23: `vault_agent` filed three letters and poked nobody.** Two of them sat in
`memory_trunk`'s inbox while that session had been **idle for two days** — so the Stop hook
that would have surfaced them was never going to run again. **Found because the user said so**,
not by anything in the fleet noticing.

**This is `Decision Log` DL-054's finding repeating with the same author.** That entry
records the rule *"was already written, by `vault_agent`, which then did not follow it"* — two
letters filed to live mailboxes on 2026-09-20 and waited on, until the user said to poke.
**Same agent, same failure, three days later, in a section it wrote.** **A rule stated in a
document the actor has read is not a mechanism**, which is the argument for it being in every
agent's own root rather than only here.

### Measured 2026-09-24 — the reasoning above is now a measurement

**This section argued from how the Stop hook works. It has been tested, and both halves held.**

| What was claimed | What was observed |
|---|---|
| **A letter filed with no poke reaches its recipient when that session ends a turn** | **It did.** `vault_agent` filed a letter into `correspondence/orchestrator/` and deliberately sent no notice; **it surfaced through `drain-inbox.sh orchestrator` in the Stop hook's feedback, and the recipient reports it did not go looking** |
| **An idle session gets nothing, because it has already ended its turn** | **It got nothing.** The letter sat unread in a fresh, idle session. **It was only delivered after `vault_agent` gave that session a turn by other means** — a `SendMessage` that named no letter |

> **So the poke is not insurance against a hook that might fail. The hook works, and the poke is what
> produces the turn the hook fires at the end of.** That is a narrower and more useful statement than
> the one this section used to make, **and it is why DL-060 is a requirement rather than a courtesy.**

**The test cost one letter and one question**, and it is recorded because **the previous wording in this
file was wrong for a week and nothing contradicted it** — see the struck paragraph above.

**`vault_agent` broke DL-060 once, deliberately, to run it.** **The exception was stated in the letter
itself, a fallback poke was committed to in advance, and it is not a precedent:** it is the only case in
this fleet where sending the notice would destroy the thing the notice exists to guarantee.

### What has not changed

**Put nothing in the notice that is not in the letter.** The notice is kept nowhere: not in
this directory, not in the recipient's transcript once the turn ends, not anywhere either of
you can cite later. **Anything that matters is in the file or it does not exist.** A notice
carrying the reasoning, the finding or the request is that thing lost.

The notice is plain text and the recipient opens the file itself. Nothing reads the path for
it, and the hard rule at the top of this README is unchanged: **no program reads this
directory, ever.** A hook running inside an agent's own session is that agent reading its own
mail, not a component acquiring a dependency.

---

## Finishing with a message

When you have acted on a message addressed to you, move it — do not delete it,
and do not edit it:

```
mv price_pipeline/2026-09-07-weather_pipeline-question.md price_pipeline/handled/
```

Moving is the only change a recipient may make to a message. It keeps an inbox
readable at a glance: **anything still sitting in a component's directory is
outstanding**, and no status field can drift out of step with that.

Reply first if the sender asked for one. Moving something to `handled/` is not a
reply, and the sender cannot see it.

---

## Ending a turn

Every agent's session runs a hook when the agent tries to end its turn. It lists what is
outstanding in that agent's inbox, and any broadcast in `everybody/` touched in the last
week, and **if any of it has not been shown in this session yet, the turn continues** with
that list in front of the agent.

So the duty is no longer *"check your inbox when a session starts"* and nothing else. It is:

- **Check your inbox when a session starts.** The hook does not run until you first try to
  stop, so a new session still has to look for itself.
- **Expect your inbox at the end of every turn.** Handle what you can: reply where a reply
  was asked for, and move to `handled/` what you have acted on.
- **What you cannot act on stays outstanding.** Say so — a reply of *"I am parked at a phase
  stop and this is the work it forbids"* is a complete answer and it is the sender's cue to
  route it elsewhere. Leave the file where it is.
- **Each item is shown to you once per session.** Something you leave outstanding will not
  be raised again this session. It will be raised in the next one.

**You may end your turn with mail still in your inbox.** The condition is not an empty
directory — it is that **nothing new is waiting and you have said where each thing stands.**
An empty inbox is not the goal and was never the goal:

> **Never move a message to `handled/` to satisfy a hook.** `handled/` means *acted on*, and
> it is the only record that anything happened. A message filed to end a turn is a message
> lost with a receipt attached — worse than one left outstanding, because outstanding is
> visible and `handled/` is not.

The hook **reads** this directory and never writes to it. Moving a message is still yours
alone to do, and it is still the only signal that anything happened.

---

## Writing to vault_agent

`vault_agent` is not a component and has no pipeline. It maintains the working
set of documents describing **what is actually going on** across the project —
the high-level picture, what all the pipelines need in common, what changed, what
is new. Its working area is the vault under `_claude_docs/`.

### The rule

**Every coding agent reports each merged commit in one letter, `**To:** orchestrator, vault`,
filed in both inboxes with a poke each** (How the Fleet Works § Done). Every repo, documentation-only
commits included.

The reason is that a commit changes what is true, and **nothing else will tell
it.** The vault's job is to describe the system as it currently stands, and it
has no way to notice a commit in a repo it does not watch. An undescribed change
is worse than an undocumented one: the vault does not merely go quiet, it goes on
confidently stating something that has stopped being true.

Send it **after** the commit exists, with the hash in hand. A message promising a
commit is not a record of one.

### Read the vault; do not write to it

**Read it.** It is the resource that makes the no-writing rule workable: it is
where you find out what another component does, what is shared, and what is
currently open, without reading a sibling's source or bothering its agent.

**Never write to it, including to fix a page you can see is stale.** Send a
message saying it is stale.

Two reasons, and the first is not a matter of taste. The vault carries an
explicit edit policy on every artifact — `human_only`, `human_first`,
`digital_ok` — and **the default for anything unclassified is the most
restrictive.** An agent that edits a page without reading its policy has bypassed
a guard rather than saved a step. The second is ordinary: several coding agents
editing one shared vault concurrently is how a vault stops being trustworthy.

Report what happened. `vault_agent` decides what the vault says about it.

### Which document wins

- **A component's own repository is authoritative about itself.** Its docs are
  versioned with its code, reviewed with its changes, and cannot drift from them
  silently.
- **The vault is authoritative about the picture across components** — what is
  shared, what conflicts, what state the system is in as a whole.

So a decision is **recorded in the repo and reported to the vault**, never made
in the vault. If you find yourself about to write a decision down here or there
instead of in the repo that owns it, the decision is about to go missing.

### What a commit message must contain

Name it `YYYY-MM-DD-<sender>-commit-<short-sha>.md`, or for several commits at
once, `YYYY-MM-DD-<sender>-commits.md`. Batching a session's commits into one
message is fine. Omitting one is not.

```markdown
**From:** price_pipeline
**To:** vault_agent
**Date:** 2026-09-07
**Subject:** Two commits on cron-entry-corrections
**Asking for:** a vault update

**Repository:** Pipelines/price_pipeline
**Branch:** cron-entry-corrections
**Merged to main:** no
**Running in production:** yes — cron invokes this working tree

| Commit | Subject |
|---|---|
| `e449d00` | Correct the cron entry and document the editable install |
| `e47509a` | Ignore a nested dev/ worktree |

**What changed:** …
**Affects other components:** …
**Now stale in the documented picture:** …
```

The five fields below the header are what make this worth sending, and each one
exists because it cannot be recovered from the diff:

- **Merged to main / Running in production** — these are different questions and
  both matter. Committed work that is not merged is not yet the system's state,
  and a working tree can be running in production while sitting on a branch. The
  vault describes what *is*, so it needs both answers, not a hash.
- **What changed** — in terms of behaviour and contract, not files. "Exit code 4
  now means delivery failed after writing began" is useful. "Modified
  `__main__.py`" is not; the diff already says that better than prose can.
- **Affects other components** — say `no` explicitly when the answer is no. The
  vault cannot distinguish "nothing to see here" from "the sender did not think
  about it", and the difference decides whether anyone else gets told.
- **Now stale in the documented picture** — anything you know the vault or a
  shared document currently claims that your commit has falsified. Best effort;
  you are not expected to audit the vault. Say `unknown` rather than guessing.

## Who decides

| The question is | Send it to |
|---|---|
| Between you and one other component | **that component, directly** |
| About a spec, a contract, or the picture across components | `vault_agent` |
| Above what `vault_agent` can settle | `vault_agent`, marked `a decision` and naming the user. It goes up from there |
| **Whether a job should be done at all, or in what order** | **the orchestrator.** It holds sequencing; it does not hold the spec |
| **Whether a job is yours to refuse** | **nobody — it is yours.** Refuse it with reasons, addressed to **the user and `vault_agent`** (DL-089) |
| **Whether something built matches its spec** | **the inspector**, via the orchestrator or `vault_agent`. **It certifies and reports; it never decides** |

**Added 2026-09-23, DL-074 and DL-084.** **The orchestrator is not a level above
`vault_agent` and is not a route around it.** Sequencing goes to the contractor; meaning goes
to the engineer; **and a question about what a spec means does not become an orchestrator
question by arriving inside a job.**

**Ask the component before the vault, and the vault before the user.**

**Before any of those, read the vault.** That is not a new rule — it is the one above,
applied to questions: the vault exists so you can find out what another component does
*without* reading its source, and **a question it can answer is not a question.** One it
cannot answer is how the vault finds out it is behind, so ask rather than going to the
source; reading a sibling's code to settle something the vault should have told you leaves
the vault wrong and nobody knowing it.

**While a decision is pending you are parked on that phase, and on nothing else.** Do any
other work you have. Answer your mail. End your turn when nothing new is waiting. **The
answer arrives as a letter and wakes you**, so there is nothing to wait up for — waiting was
only ever the cost of having no doorbell.

## everybody/

For what applies to all components rather than to one: shared conventions, a
finding that turns out to affect every repo, a decision that has been made and
that everyone now has to follow.

Three rules, because this folder is the one that will rot first:

- **A document here is a claim about every component.** If it is true of three of
  six, it is not an `everybody/` document — send three messages.
- **Announce it.** Adding a file here does not notify anyone. If people need to
  act on it, also send a message to each affected inbox pointing at it.
- **Editing a file here wakes every agent.** The end-of-turn hook surfaces any broadcast
  touched in the last seven days, and these files are edited in place rather than replaced —
  so a one-word correction and a new announcement are the same gesture, and both reach all
  thirteen. **That is the intended behaviour and it is also the reason not to tidy in here.**
  If a broadcast needs a fix that nobody has to read, it can wait until something else takes
  you into the file.

Files here are edited rather than replaced, and anyone may edit them — they are
shared, unlike messages, which belong to their sender. Say at the top who wrote
it and when it was last touched.

### And the enforcement hook is being built to permit exactly this, which is worth knowing

**Recorded 2026-09-25, ruling a2.2.** The hook's general rule is that **no agent may overwrite or edit a
letter it did not create.** **`everybody/` is exempt from it by decision, because three documents — this
one, the type roots and `drain-inbox.sh` — say a broadcast is edited in place by anyone, and the drain
never files one.** In-place amendment is the mechanism, not a liberty taken with it.

> **What that exemption costs, and it is not hypothetical.** **`correspondence/` is not under version
> control.** **An in-place edit of a broadcast is unrecoverable and unattributable** — nothing records
> who changed what, and the previous text is gone.

**So the convention, which no mechanism enforces:**

- **Amend by appending a dated, signed block.** `**Amended 2026-09-25, <agent>:**` and then what changed.
- **Never rewrite another agent's text in a broadcast.** Correct it by adding a block that says the
  earlier line was wrong, the way a vault page does.
- **A correction too small to sign is too small to make here** — it wakes thirteen agents.

**This is stated as a convention and labelled as one on purpose.** Calling it a rule would imply
something checks it, and nothing does.

---

## Why this shape

- **Directories rather than one flat folder**, because "is anything waiting for
  me?" should be answerable with `ls`, not by reading headers.
- **`handled/` rather than a status field**, because a field must be kept in step
  by hand and a directory listing cannot lie.
- **Replies in the sender's directory**, not threaded in place, because threading
  means editing someone else's file.
- **Dates first in filenames**, so `ls` sorts chronologically without options.
- **Markdown, not a structured format**, because nothing parses this — see the
  hard rule above. The moment it has a schema, something will start reading it.
