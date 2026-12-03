**From:** factory
**To:** {{orchestrator}}
**Date:** {{date}}
**Subject:** {{order}}: the tests rejected twice, yours to decide
**Asking for:** a decision
**Task:** {{task}}
**Order:** {{order}}
**Commit:** {{commit}}

The inspector has rejected this order's tests twice; the kit stops moving it. Both verdicts:
{{verdicts}}

The second is left in your mailbox. Decide what the trade does next, then do one of two things:

- `factory order place {{order}} <stage>` hands the order back to the kit at the stage you name (`tests out` for the
  trade to try the tests again, after a narrower order or an answer from the vault); the kit moves it from there.
- `factory order withdraw {{order}}` withdraws it: it waits on no one and no longer counts toward the task's "every
  order code done". Take a new number with `factory board add order` if the work is to be ordered again.

<!-- Sent by the kit's floor pass, never by an agent. Named YYYY-MM-DD-factory-<task>-wo-N-rejected-twice.md. -->
