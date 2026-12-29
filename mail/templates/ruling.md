# A ruling by letter (the dashboard writes the first form for the owner's answer; the vault applies them as written, where the vault's own rules allow)

One letter to the vault, `**Asking for:** a vault update: <subject>`, from the owner. Exactly one of the
three forms below.

## Answering one question

```
**Rules:** [[<the question's title>]]

Place the decision note below as written, and mark the question settled:: [[<D-number> <title>]]. Each section it shapes
records it: approved:: [[<D-number> <title>]].

**Place:** Decisions/<D-number> <title>.md

```markdown
---
type: decision
by: owner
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
answered_by: owner
```
```

## Overturning one

```
**Overturns:** [[<D-number> <title>]]

In it, as written:

```yaml
provisional: overturned
answered: <YYYY-MM-DDTHH:MM>
answered_by: owner
overturned_by: "[[<the new D-number> <title>]]"
```

And place the ruling that replaces it:

**Place:** Decisions/<the new D-number> <title>.md

```markdown
(the decision note, as above)
```
```

## A package of pages

A folder of pages sits beside its cover letter of the same name; the cover letter maps each file to
the vault page it replaces whole. Apply every page, or none.
