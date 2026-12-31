# mail

How the agents of a factory write to each other.

- `PROTOCOL.md`: the whole protocol. A project's mail folder carries a short `README.md` pointing here.
- `templates/`: one letter per occasion. `issue.md` and `install-report.md` carry the header block; `ruling.md` shows
  the body of a ruling.

**No letter carries a status (v19.2):** done, blocked, a verdict, a work order, a question and a run request are
board forms (`method/the-loop.md`), and their templates are retired.

| Template | Sent when | To |
| --- | --- | --- |
| `ruling.md` | the owner's answer to an open question, which the dashboard files (v2.0.0), or a ruling of his by letter | the vault |
| `install-report.md` | the millwright has applied a release's manifest, or stopped part-way (v15.2) | the owner |
| `issue.md` | the kit, a hook or the fence misbehaved (`a fix in the kit`) | `issues`, the factory's mailbox the millwright reads |
| `factory board run` (v19.2), not a template | a command you may not run: an install, CI, anything as root, a test that needs real data. Not a letter: the form writes the request (front matter and one command block, nothing else) into the queue, checked as the console checks it, and holds the order on it. `--batch` is required (`<goal>-open`, `<goal>-close` or `fix`); `--kind`, `--check`, `--output`, `--notify`, `--after`, `--refiles` are optional | the queue, `<mail folder>/runs/`, named as a letter is; trades, the inspector and the millwright (whose request names its issues letter). The owner runs it with `factory run` or denies it; its requester alone may withdraw it while it waits: a plain `mv` into the queue's `withdrawn/`, same name, then `withdrawn: <reason>` appended by the Edit tool (v16.8) |

The block runs with `PATH` (`/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin`), `HOME`, `USER`, `LOGNAME` and `LANG`, and nothing else; a `systemctl --user` or `journalctl --user` line also gets `XDG_RUNTIME_DIR` and `DBUS_SESSION_BUS_ADDRESS` when the user's runtime folder exists (v18.4). Give a command that is not on that PATH by its full path: a request whose command does not resolve is refused as it is filed.

A request by standing approval (v18.4) names a template the owner approved, in `<queue>/standing/<name>.json`, and gives
each blank as `value.<blank>: <value>`: `template: <name>` beside `task`, `wo`, `from`, `purpose` and `batch`, and no
block, `cwd`, `user`, `changes` or `undo`, which are the template's. A value outside its blank's list, or a path outside
its roots or one your own hooks refuse you, is refused as it is filed; file the request the ordinary way instead.

`{{stem}}` and `{{release}}` are filled by the sender: your stem, and the kit release. Delete the closing comment before
filing.
