---
title: What You May Do Without Asking
tier: 03 Registers
status: current — the starting set from claude_core, 2026-10-10, with vault's defaults. The owner overturns any row with one word
source: The owner, 2026-10-10, "everyone keeps asking me for permission to do things and the system keeps staalling out"; claude_core's goal of the same day (correspondence/vault/handled/); the reversibility rule in [[How the Fleet Works]]
updated: 2026-10-10
tags: [register, shared, permissions, reversibility]
---

# What You May Do Without Asking

> **If an action is on this page, do it and say so in your next letter. Don't ask.** **If it isn't
> here, apply the rule in [[How the Fleet Works]]:** if one edit can undo it, take your default, act,
> and report it in one line so the owner can overturn it. **Only the list at the bottom waits for him.**

This is the inverse of [[Outside the Fence]]. That page lists what escapes the rules; this one lists
what the rules already allow. **An agent that can look the answer up stops guessing, and guesses are
what reach the owner.**

## Pre-approved, for every agent

| Action | Limit |
|---|---|
| **Commit in your own repository**, a rename the fleet has already decided included. **It is also an obligation:** a specialist's work is done only once you've committed it green (§ Done in [[How the Fleet Works]]) | your own lane; suite green first; name the paths; never `push --force`, never rewrite published history. **A diff that touches a `CLAUDE.md` may still be denied by the classifier: that one goes to the owner** |
| **Rename, move or create a file inside your own lane** | the write fence decides what your lane is |
| **Re-point your import at a page that was renamed** | **this is not a rule change**: the rule is the same, only its filename moved. Commit it and say so |
| **Install a declared dependency into your own environment** | only what your repository's declaration names |
| **Read anything** in the vault or in `correspondence/` | reading is never a request |
| **Brief a specialist** for work inside your lane. **A named `Agent(<name>)` allow rule in your settings means the spawn prompts no one**: The owner saw no prompts after the rules went in (WO-53, 2026-10-10) | the brief states what not to run, as a command exclusion, not as prose (see below) |
| **Take the default you named in a letter** when nobody has answered | only if one edit can undo it |

**Write the exclusion into the command.** On 2026-10-10 a brief said "do not run `test_live.py`",
and the specialist ran `unittest discover`, which picked it up and read the real trunk twice.
**The brief was obeyed as written and violated in effect.**

## Still the owner's, and only these

- **`sudo` and `chattr`**
- **Fence policy edits**, and anything that widens what an agent may write
- **The orchestrator's own settings**
- **Anything irreversible**, anything that touches or exposes his data, and anything that costs money
- **Whether something is worth building at all**
- **Deleting an env or a mailbox**, or anything in `everybody/`

**Something not on either list is reversible by default.** If you are about to ask the owner, check
first whether one edit could undo it. If it could, act instead of asking.
