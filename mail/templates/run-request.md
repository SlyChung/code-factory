---
task: <task ID, as in the file's name; the millwright leaves it out>
wo: <the work order's number, or none; the millwright leaves it out>
from: {{stem}}
letter: <the millwright only (v15.2): the issues letter the job came from, by its file name; delete the line otherwise>
purpose: <one line: why this needs running>
cwd: <one absolute folder>
user: <the one user it runs as: root, or another>
changes: <what it changes on the machine>
undo: <the command that undoes it, or none>
batch: <goal>-open for an environment the goal's setup lists, <goal>-close for an install once its tasks are done, or fix for a fault fix (the millwright's is always fix)
kind: <environment, install, reinstall, test or other; delete the line if none fits>
check: <for kind: reinstall only, a command that exits non-zero when the installer would make anything new; delete it otherwise>
refiles: <the number (R-57) or the name of your own waiting request this one replaces: the kit withdraws it; delete the line otherwise>
after: <the number (R-57) or the name of each request this one runs after, separated by commas: it is held until each has run with exit 0; delete the line otherwise>
---

```sh
<the lines that run, and nothing else; never end on `echo "exit=$?"`>
```
