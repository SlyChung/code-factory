# {{component}}

Factory rules: `{{kit}}/method/how-the-factory-works.md` and `{{rules_page}}`. Where they disagree with
this file about mail, reporting or who decides, they win.

## What this produces

_(One paragraph: what this repository makes, for whom, and where its output goes. What it reads, and from
whom.)_

## How to test it

```
{{test_command}}
```

**Run with the kit's requirement plugin,** so the pending list and the tags are checked:
`PYTHONPATH={{kit}}/testing python -m pytest -p factory_req`. What green looks like: the count, and every test
that is skipped and why. _(What the suite does not cover, and what must never run against real data.)_

- **Every test proves a requirement and is tagged with its ID:** `@pytest.mark.req("clock-store-commits-r1")`. One the code
  already met when its test was written carries `existing=True`. **An untagged test is a finding,** not a
  safety net; the plugin's summary names each one.
- **A test that needs root, a network or real data** carries `run="owner"` (the requirement says
  `run:: owner`). It is skipped here; the owner runs it with `--run-owner`, through a run request.
- `pending-requirements.txt`, at the root, lists the requirement IDs whose tests are accepted and whose
  code has not landed. A listed test is expected to fail; one that passes fails the suite. The tests stage
  adds the IDs, the code stage takes them off. **A frozen test is never edited to make the list right:** a frozen test
  belongs to the inspector's ruling. A quick run of part of the suite may pass `--req-partial`; the whole-suite run
  before a commit never does.

How requirements and tests are written: `{{kit}}/method/spec-system.md`.

## The specs that bind it

_(Links to the spec sections this repository builds, by block ID: `[[Page#^block-id]]`, and to the interface
pages it implements. A rule that binds only this repository is written here, as a short list of things that
are bugs.)_

## Not yours

_(What this repository must never write, import or change, and whose it is instead.)_
