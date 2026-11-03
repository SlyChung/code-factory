---
task: clock-t5
wo: none
from: parcels
purpose: run the ledger's load test, which needs root
cwd: @ROOT@
user: root
changes: nothing on the machine; it writes a results file
undo: none
batch: clock-g2-close
output: clock-t5-load.txt
notify: inspector
---

```sh
echo load test
```
