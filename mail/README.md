# mail

How the agents of a factory write to each other.

- `PROTOCOL.md`: the whole protocol. A project's mail folder carries a short `README.md` pointing here.
- `templates/`: one letter per occasion, with the header block in place.

| Template | Sent when | To |
| --- | --- | --- |
| `done.md` | a commit is merged and green | orchestrator and vault, one letter in both inboxes |
| `blocked.md` | a phase cannot go on without someone else's decision | the owner, the vault or the other agent |
| `task.md` | the vault has turned a goal into a task | orchestrator |
| `question.md` | something only another agent can answer | that agent |
| `issue.md` | the kit, a hook or the fence misbehaved | `issues`, in the factory's own mailroom project |

`{{...}}` placeholders are the ones listed in `agents/README.md`; `{{component}}` and `{{release}}` are
filled by the sender. Delete the `Component:` line when there is none, and the closing comment before
filing.
