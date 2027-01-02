# {{component}}

Factory rules: `{{kit}}/method/how-the-factory-works.md` and `{{rules_page}}`. Where they disagree with
this page about mail, reporting or who decides, they win.

## What it does

_(One paragraph: what this repository makes, for whom, and where its output goes. What it reads, and from whom.)_

## What others rely on

_(The interfaces it implements, by block ID, `[[Page#^block-id]]`, and what other spaces read from it or call.)_

## What is forbidden

_(What this repository must never write, import or change, and whose it is instead; the rules that bind only it.)_

## How to test it

```
{{test_command}}
```

**Run with the kit's requirement plugin,** so the pending list and the tags are checked:
`PYTHONPATH={{kit}}/testing:$PYTHONPATH python -m pytest -p factory_req`. _(What the suite does not cover, and what must never
run against real data.)_

- **Every test proves a requirement and is tagged with its ID:** `@pytest.mark.req("clock-store-commits-r1")`; `existing=True` where the
  code already met it. **An untagged test is a finding,** not a safety net.
- **A test that needs root, a network or real data** carries `run="owner"` (the requirement says `run:: owner`). It is
  skipped here; the owner runs it with `--run-owner`, through a run request.
- `pending-requirements.txt` lists the requirement IDs whose tests are accepted and whose code has not landed. The tests
  stage adds them, the code stage takes them off. **A frozen test is never edited to make the list right:** a frozen
  test belongs to the inspector's ruling. The whole-suite run before a commit never passes `--req-partial`.

How requirements and tests are written: `{{kit}}/method/spec-system.md`.

## Known traps

_(What went wrong here once, or surprises whoever is new to it, a line each.)_
