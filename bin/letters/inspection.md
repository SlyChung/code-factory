**From:** factory
**To:** {{inspector}}
**Date:** {{date}}
**Subject:** {{order}}: the tests stage at {{commit}}, for your verdict
**Asking for:** an inspection
**Task:** {{task}}
**Order:** {{order}}
**Commit:** {{commit}}

The kit sends this on the trade's `done` for the tests stage (v18.2). Judge the tests at the commit above against the
task's requirements, then file one verdict in the orchestrator's mailbox (a `**Verdict:**` line, as the kit reads it), naming this
task and this commit on its own lines.

**Passes when**, from the trade's `done` ({{done}}), word for word:
{{passes_when}}

<!-- Sent by the kit's floor pass, never by an agent; never acted on by the pass. Named
     YYYY-MM-DD-factory-<task>-wo-N-inspection.md. -->
