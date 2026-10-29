# mail

How the agents of a factory write to each other.

- `PROTOCOL.md`: the whole protocol. A project's mail folder carries a short `README.md` pointing here.
- `templates/`: one letter per occasion, with the header block in place.

| Template | Sent when | To |
| --- | --- | --- |
| `done.md` | a stage of a work order is committed green | orchestrator |
| `blocked.md` | a phase cannot go on without someone else's decision | the owner, the vault or the other agent |
| `work-order.md` | the orchestrator releases a work order's tests stage, or its code stage | the trade that owns the code |
| `report.md` | a claim, a hold, a clearing or a proposed done (orchestrator); done or not done (inspector) | vault |
| `question.md` | something only another agent can answer | that agent |
| `issue.md` | the kit, a hook or the fence misbehaved | `issues`, in the factory's own mailroom project |

`{{...}}` placeholders are the ones listed in `agents/README.md`; `{{component}}` and `{{release}}` are
filled by the sender. Delete the `Component:` line when there is none, and the closing comment before
filing.
