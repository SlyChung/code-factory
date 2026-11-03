---
task: <task ID, as in the file's name>
wo: <the work order's number, or none>
from: {{stem}}
purpose: <one line: why this needs running>
cwd: <one absolute folder>
user: <the one user it runs as: root, or another>
changes: <what it changes on the machine>
undo: <the command that undoes it, or none>
batch: <goal>-open for an environment the goal's setup lists, <goal>-close for an install once its tasks are done, or fix for a fault fix
kind: <environment, install, reinstall, test or other; delete the line if none fits>
check: <for kind: reinstall only, a command that exits non-zero when the installer would make anything new; delete it otherwise>
---

```sh
<the lines that run, and nothing else; never end on `echo "exit=$?"`>
```
