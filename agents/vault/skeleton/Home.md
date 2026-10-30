---
type: home
tags: [home]
---

# {{project}}

_(One paragraph: what this project is, and for whom. The vault keeps this page; it links, it does not explain.)_

## The spec

- [[Rules]]: this project's rules, added to the kit's
- [[Components]]: which repository belongs to which trade
- [[Glossary]]: the terms the spec relies on
- `Specs/`: one page per capability, the manual of the finished system

## The board

Open and held tasks, by goal:

```base
filters:
  and:
    - file.inFolder("Board/Tasks")
    - 'state != "done"'
    - 'state != "planned"'
views:
  - type: table
    name: Open and held
    order:
      - file.name
      - goal
      - rank
      - state
      - holds
```

Goals: `Board/Goals/`. Open questions: `Questions/`.

How these pages are written: the kit's `method/spec-system.md`.
