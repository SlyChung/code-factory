**From:** factory
**To:** {{inspector}}
**Date:** {{date}}
**Subject:** {{task}}: every order's code done, for your verdict on the task
**Asking for:** an inspection
**Task:** {{task}}

Every work order of this task has reported its code stage done ({{orders}}): {{commits}}. Judge whether every
requirement of the task passes or waits on the owner, then file one verdict in the orchestrator's mailbox
(a `**Verdict:**` line, as the kit reads it): `done accepted` or `done not accepted`, naming this task and the commit you judged.

<!-- Sent by the kit's floor pass when a task's last order is code done (v18.2); never acted on by the pass. Named
     YYYY-MM-DD-factory-<task>-task-inspection.md. -->
