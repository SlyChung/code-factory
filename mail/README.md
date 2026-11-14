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
| `install-report.md` | the millwright has applied a release's manifest, or stopped part-way (v15.2) | the owner |
| `issue.md` | the kit, a hook or the fence misbehaved (`a fix in the kit`) | `issues`, the factory's mailbox the millwright reads |
| `run-request.md` | a command you may not run: an install, CI, anything as root, a test that needs real data. **Not a letter:** front matter and one command block, nothing else. `batch:` is required (`<goal>-open`, `<goal>-close` or `fix`, v14); `kind:` and, for a reinstall, `check:`; `output:` (a file name: the console writes it in `runs/results/`) and `notify:` (an agent) are optional | the queue, `<mail folder>/runs/`, named as a letter is; trades and the inspector, and the millwright with `batch: fix` and `letter:` naming its issues letter (v15.2). The owner runs it with `factory run` or denies it; its requester alone may withdraw it while it waits: a plain `mv` into the queue's `withdrawn/`, same name, then `withdrawn: <reason>` appended by the Edit tool (v16.8) |

`{{...}}` placeholders are the ones listed in `agents/README.md`; `{{component}}` and `{{release}}` are
filled by the sender. Delete the `Component:` line when there is none, and the closing comment before
filing.
