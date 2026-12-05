#!/usr/bin/env python3
"""The re-review of #35 (B, C): one grounding at a time must not stop the floor. v19.3 (K1, K10): retired with the
orchestrator. Its tests were all of the orchestrator's job list and its tell: resumes in turn before the open task, a held
task blocking nothing, a held task of a goal not working left and counted, and the grounding clock running from the tell.
The planner has no tell and no groundings: it is started fresh for one job a session (test_v19_3_planner.py: Starts),
a task near opening with no orders is a job on its list (Orders), and a session started and silent past
floor.grounding_hours is one finding and the alarm path (Starts.test_started_and_silent_past_grounding_hours_is_a_
finding_that_stands). The Health count of tasks left in goals that are not working was the orchestrator pass's, and
retired with it.

    python3 -m unittest discover -s bin/tests -p 'test_v18_2_groundings.py'
"""
