# A ruling by letter (the factory's MCP server's `rule` tool writes these; the vault applies them as written, where the vault's own rules allow)

One letter to the vault, `**Asking for:** a vault update: <subject>`, signed by the design session. Exactly one of the
three forms below.

## Answering one question

```
**Rules:** [[<the question's title>]]

Place the decision note below as written, and mark the question settled:: [[<D-number> <title>]].

**Place:** Decisions/<D-number> <title>.md

```markdown
---
type: decision
by: <the design session>
made: <YYYY-MM-DDTHH:MM>
tags: [decision]
---

# <D-number> <title>

<the ruling>

[[<the question>]] [[<what it touches>]]
```
```

## Confirming provisional decisions

```
**Confirms:** [[<D-number> <title>]]
**Confirms:** [[<D-number> <title>]]

In each, as written:

```yaml
provisional: confirmed
answered: <YYYY-MM-DDTHH:MM>
answered_by: <the design session>
```
```

## Overturning one

```
**Overturns:** [[<D-number> <title>]]

In it, as written:

```yaml
provisional: overturned
answered: <YYYY-MM-DDTHH:MM>
answered_by: <the design session>
overturned_by: "[[<the new D-number> <title>]]"
```

And place the ruling that replaces it:

**Place:** Decisions/<the new D-number> <title>.md

```markdown
(the decision note, as above)
```
```

## A package of pages

The `propose` tool files a folder of pages beside its cover letter of the same name; the cover letter maps each file to
the vault page it replaces whole. Apply every page, or none.
