# mail

How the agents of a factory write to each other.

- `PROTOCOL.md`: the whole protocol. A project's mail folder carries a short `README.md` pointing here.
- `templates/`: one letter per occasion, with the header block in place.

| Template | Sent when | To |
| --- | --- | --- |
| `done.md` | a stage of a work order is committed green | orchestrator |
| `blocked.md` | a phase cannot go on without someone else's decision | the owner, the vault or the other agent |
| `work-order.md` | the orchestrator dispatches a work order, its tests stage; the kit releases its code stage (v18.2) | the trade that owns the code |
| `inspection.md`, `code-stage.md`, `tests-returned.md`, `rejected-twice.md`, `task-inspection.md`, `mark-built.md` | the kit's own letters, signed `factory`, as the floor pass moves an order or a task (v18.2); nobody reports a task's state | the inspector, the trade, the orchestrator, the vault |
| `question.md` | something only another agent can answer | that agent |
| `install-report.md` | the millwright has applied a release's manifest, or stopped part-way (v15.2) | the owner |
| `issue.md` | the kit, a hook or the fence misbehaved (`a fix in the kit`) | `issues`, the factory's mailbox the millwright reads |
| `run-request.md` | a command you may not run: an install, CI, anything as root, a test that needs real data. **Not a letter:** front matter and one command block, nothing else. `batch:` is required (`<goal>-open`, `<goal>-close` or `fix`, v14); `kind:` and, for a reinstall, `check:`; `output:` (a file name: the console writes it in `runs/results/`) and `notify:` (an agent) are optional | the queue, `<mail folder>/runs/`, named as a letter is; trades and the inspector, and the millwright with `batch: fix` and `letter:` naming its issues letter (v15.2). The owner runs it with `factory run` or denies it; its requester alone may withdraw it while it waits: a plain `mv` into the queue's `withdrawn/`, same name, then `withdrawn: <reason>` appended by the Edit tool (v16.8) |

The block runs with `PATH` (`/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin`), `HOME`, `USER`, `LOGNAME` and `LANG`, and nothing else; a `systemctl --user` or `journalctl --user` line also gets `XDG_RUNTIME_DIR` and `DBUS_SESSION_BUS_ADDRESS` when the user's runtime folder exists (v18.4). Give a command that is not on that PATH by its full path: a request whose command does not resolve is refused as it is filed.

A request by standing approval (v18.4) names a template the owner approved, in `<queue>/standing/<name>.json`, and gives
each blank as `value.<blank>: <value>`: `template: <name>` beside `task`, `wo`, `from`, `purpose` and `batch`, and no
block, `cwd`, `user`, `changes` or `undo`, which are the template's. A value outside its blank's list, or a path outside
its roots or one your own hooks refuse you, is refused as it is filed; file the request the ordinary way instead.

`{{...}}` placeholders are the ones listed in `agents/README.md`; `{{component}}` and `{{release}}` are
filled by the sender. Delete the `Component:` line when there is none, and the closing comment before
filing.
