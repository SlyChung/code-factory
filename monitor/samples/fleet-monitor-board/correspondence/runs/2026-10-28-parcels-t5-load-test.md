---
task: p1-t5-builders
wo: none
from: parcels
purpose: run the ledger's load test, which needs root
cwd: @ROOT@
user: root
changes: nothing on the machine; it writes a results file
undo: none
batch: p1-clock2-close
output: p1-t5-builders-load.txt
notify: inspector
---

```sh
echo load test
```
