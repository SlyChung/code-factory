# The board sample (v11)

An invented vault and mail folder for the toy factory (`monitor/tests/_samples.py`): goals, tasks, spec sections and
conformance notes in every state the Board and Roadmap screens show, owed letters that hold tasks, and a run request.
Today, for the sample, is 2026-10-30. `@ROOT@` in a run request is replaced by a real folder when the sample is copied
(the console's parser needs its `cwd` to exist). Nothing here is real.

| Goal | State | Tasks |
| --- | --- | --- |
| p1-clock1 | accomplished on 2026-09-28 | p1-t1-builders done |
| p1-clock2 | working since 2026-10-05, the current phase | t2 done but its r1 now failing (broken after done), t3 done (replaces t2-r2), t4 claimed (pending, owner run), t5 held on a run request, t6 proposed done, t7 open (waiting on a design session), t8 planned (blocked by t7), t9 a held chore (waiting on parcels), t10 claimed (waiting on the owner's decision) |
| p1-clock3 | planned, after p1-clock2 | none yet |
| p1-ledger1 | planned, after p1-clock3, target later | none yet |
