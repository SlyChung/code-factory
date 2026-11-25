---
type: decision
# by: who decided. Every decision note carries it (factory check vault: decision.by). One of:
#   owner      the owner decided it. Each section it shapes records his call: approved:: [[D-<nnnn> <Title>]]
#   vault      the vault's own reversible call (method/working-with-the-owner.md); no approved:: line
#   <stem>     a design session, or an agent, by its stem, when its letter made the call
# A note whose body names no one (an old note, backfilled) takes the marked default instead:
#   by: vault
#   by_default: true
# The default is never written where the body says who decided, and never with any other by:.
# v18.5: a provisional decision (method/working-with-the-owner.md) is a marked default that also carries:
#   provisional: true          until its design session answers: then confirmed, or overturned
#   confirm_by: <session>      the design session that confirms it
#   made: <YYYY-MM-DDTHH:MM>   when it was made
# and, once answered (never by the vault):
#   answered: <YYYY-MM-DDTHH:MM>
#   answered_by: <session>
#   overturned_by: "[[D-<nnnn> <Title>]]"   when overturned: the decision that replaces it
by: owner
tags: [decision]
---

# D-<nnnn> <Title>

<What was decided, in a sentence or two.> <Why: the options weighed, and what decided it.>

Shapes [[<Page>#^<block>]].
