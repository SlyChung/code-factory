---
title: _roots/ — what this directory is
tier: _roots — not a tier
status: current
version: 3
source: DL-083 gives the import model; the two constraints below were read against code.claude.com/docs/en/memory
updated: 2026-10-10
tags: [roots, imports]
---

# `_roots/` — import targets, on a path with no spaces

> ## **If a file has to be imported by anything, it lives here.**
>
> **An agent's root text is one kind of import target; a shared file that a root imports is another.**
> **Both live here. Nothing here is designed here, and nothing here carries reasoning.**

## Two constraints, and they are why this directory exists

### 1. An `@import` pulls in a whole file. It cannot import a section

**So one agent, one page.** A root pointing at a page that describes two agents gives both agents
each other's rules.

### 2. A space in an import path does not resolve, silently

**Every vault tier directory has a space in its name.** `_roots/` has none. **An agent whose import
does not resolve has no rules at all and looks like it is working normally.**

## What is here

| File | Imported by |
|---|---|
| `orchestrator.md` · `inspector.md` | `orchestrator/CLAUDE.md` · `inspector/CLAUDE.md` |
| `parsers.md` · `pipelines.md` · `graph.md` · `sandman.md` | each trade's `CLAUDE.md` |
| `CODE_STYLE_V3.md` | the component roots |

## Who may change what

**No agent edits its own root.** **The `orchestrator` may edit other agents' roots and settings, never
its own.** **The owner changes the `orchestrator`'s.**

## Caps

**A session-start file is 1,500 words** and everything one agent loads at session start is **4,000
words combined**. `tools/capcheck.py` checks both.
