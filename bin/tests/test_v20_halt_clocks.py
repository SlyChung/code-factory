#!/usr/bin/env python3
"""V20, the halt addendum, H4: resume, and the clocks.

  elapsed     the kit keeps the halted spans (spans.jsonl, and the halt under way), and every clock that measures
              waiting reads elapsed time through one function, halt.elapsed, that leaves them out (the rulings of
              2026-12-10 evening, 2)
  the clocks  named here, each reads halt.elapsed; a subtraction from the wall clock anywhere in bin/ that is not a
              named clock is listed with why it is no wait, so a new clock that reads the wall clock fails
  resume      after a halt longer than every clock: no finding on Health, no silence, no letter stuck, no clear typed
              for a verdict that "timed out", no housekeeping run stopped; the watcher's own turn
  the tell    staggered, the agents with an order picked first, each told "go on" once; one tell for each order,
              counting the resume's own (ruling 8): the loop does not type its own line for it too
  the gate    a resume under a shut gate types nothing and says why; the gate's reading at the resume decides, so a
              halt across a weekly reset resumes on the new week's readings

    python3 -m unittest discover -s bin/tests -p 'test_v20_halt_clocks.py'
"""
import ast
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
KIT = os.path.dirname(BIN)
sys.path.insert(0, HERE)
sys.path.insert(0, BIN)
import test_v20_halt_door as D  # noqa: E402

NOW, MIN = D.NOW, D.MIN
HOUR, DAY = 3600, 86400

# The clocks that wait (ruling 2's list, and the watcher's alarms, H5's "no alarm fires because of a halt"): each
# function named reads halt.elapsed.
CLOCKS = {
    "the places' shortfall": ("bin/places.py", "waited"),          # v21 (K1)
    "the told clock": ("bin/theloop.py", "stopped_agents"),
    "the verdict wait": ("bin/theloop.py", "loop_pass"),
    "a clear's check": ("bin/theloop.py", "loop_pass"),
    "an owed clear, and no lanes": ("bin/theloop.py", "overdue"),
    "a stopped lane": ("bin/theloop.py", "stopped_agents"),
    "the planner's stopped lane": ("bin/floor.py", "_planner_ended"),
    "the planner up with no job": ("bin/floor.py", "planner_pass"),
    "a letter made a mail order": ("bin/theloop.py", "mail_orders"),
    "a stalled stage": ("bin/floor.py", "stalled_for"),
    "a stalled stage's poke": ("bin/floor.py", "stall_pass"),
    "a number issued too long": ("bin/floor.py", "issued_too_long"),
    "grounding": ("bin/floor.py", "planner_pass"),
    "a held order's limit": ("bin/board.py", "for_owner"),
    "unruled after a day": ("bin/floor.py", "met_waits"),
    "a task waiting open": ("bin/floor.py", "open_waits"),
    "a task waiting on the planner": ("bin/floor.py", "planner_waits"),
    "a merge order waiting": ("bin/floor.py", "merge_waits"),
    "a planner's gap": ("bin/floor.py", "planner_gaps"),
    "a goal held from opening": ("bin/floor.py", "openings_waits"),
    "the kit's own writes waiting": ("bin/floor.py", "apply_writes"),
    "the kit's check orders and states failing": ("bin/floor.py", "floor_pass"),
    "a room idle with a free order": ("bin/floor.py", "health_at"),
    "the planner's daily retry": ("bin/floor.py", "planner_pass"),
    "the housekeeper's limit (at done, and on the loop's pass)": ("bin/housekeep.py", "past_time"),
    "the housekeeper's seven-day turn": ("bin/housekeep.py", "start"),
    "the fresh pass": ("bin/fleetfresh.py", "blocker"),
    "silence": ("bin/fleetwatch.py", "update_silence"),
    "the roll call's answer": ("bin/fleetwatch.py", "fleet_alarm"),
    "a letter stuck": ("bin/fleetwatch.py", "mail_pass"),
    "runs waiting long": ("bin/runnotice.py", "waiting"),
}

# Every other subtraction from the wall clock in bin/: (file, function, expression) -> why it is no clock that waits.
TIMER = ("a timer that starts work: what comes due in a halt is told once after the resume (ruling 3), never once "
         "for each time it was missed")
WALL = {
    # v2.0.0 (part 6, K1): what is down is told by real time, and nothing of these is started or told in a halt
    ("bin/lookout.py", "looked", "now - max(st.get('starts') or [0])"): "an hour with no start of the watcher: a new spell",
    ("bin/lookout.py", "looked", "now - st.setdefault('stuck', now)"): "two looks at a watcher that looks stuck, not one",
    ("bin/lookout.py", "looked", "now - starts[-1]"): "the spacing of the watcher's starts, which are none in a halt",
    ("bin/lookout.py", "looked", "now - t"): "the watcher's starts of the last hour: a count, not a wait",
    ("bin/repair.py", "health", "now - (r.get('at') or now)"): "a repair's age on the calendar: a release is due, halt or not",
    ("bin/repair.py", "refuse_tried", "now - told[-1]['t']"): "the days the tries are counted over",
    ("bin/repair.py", "tried", "now - e['t']"): "the days the tries are counted over",
    ("bin/restarts.py", "go_on", "time.time() - first"): "how long the starts of a whole restart took; a halt ends the look before the next one",
    ("bin/restarts.py", "keep_millwright", "now - last"): "the spacing of the millwright's starts, which are none in a halt",
    ("bin/restarts.py", "monitor_down", "now - beat"): "whether the monitor's collector runs now",
    ("bin/restarts.py", "watcher_down", "now - beat"): "whether the watcher turns, which it does in a halt too",
    ("bin/restarts.py", "with_desk", "now - t"): "how long the desk's pane has printed nothing: whether its turn is over now",
    # v22.1 (K3): how long ago a file was written, against the file system's own clock; nothing waits on it
    ("bin/board.py", "_read_kept", "now - SETTLED_NS"): "a file written just now is read again at the next look",
    # v2.0.0 (part 2, K2)
    ("bin/pushing.py", "due", "now - (had.get('ended') or had.get('tried') or 0)"): "how long between two tries: one due in a halt goes right after it, and harms nothing",
    ("bin/merging.py", "_no_lock", "time.time() - os.path.getmtime(lock)"): "a git lock's age, as the disk has it: one no git can still hold",
    ("bin/copies.py", "sweep", "time.time() - is_.st_mtime"): "a folder's age, as the disk has it: one a run has only just made is not held yet",
    ("bin/copies.py", "tidy", "time.time() - KEEP_PINS"): "a file's age, as the disk has it: which copy a subagent wrote to, swept after a week",
    ("bin/versions.py", "show", "time.time() - 86400"): "the day's new libraries, shown",
    # v21.4 (K3, K5): records and freshness, no wait
    ("bin/fleetwatch.py", "keep_line", "now - (LINES_DAYS - 1) * DAY"): "the days the watcher's own lines are kept",
    ("bin/statusfile.py", "_collectors", "now - float(meta.get('beat') or 0)"): "whether the monitor's collector runs now",
    ("bin/repair.py", "readers_own", "now - (note.get('t') or 0)"): "how old the fence's note of a second reader's call is",
    # v2.0.0 (part 5, K1): the owner's tracker, a service outside: the spacing of calls to it; a notice's wait reads halt.elapsed
    ("bin/tracker.py", "_next", "now - (post.get('tried') or 0)"): "the spacing of two tries of one call",
    ("bin/tracker.py", "_next", "now - card['t']"): "how long a post whose answer was lost may still be landing",
    ("bin/tracker.py", "due", "now - r['down']['last']"): "the spacing of two tries of a tracker that is down",
    ("bin/tracker.py", "flush", "now - down['last']"): "the same",
    ("bin/tracker.py", "looks", "now - (r.get('looked') or 0)"): "the spacing of two looks at the deliveries waiting",
    ("bin/tracker.py", "want_progress", "now - p['sending']"): "whether a call begun may still be on its way: no call outlasts it",
    ("bin/desk.py", "look.old", "now - d.setdefault('over', now)"): "the days a delivery that is over is remembered",
    ("bin/desk.py", "look", "now - d['unheard']"): "the week a notice of the vault's words stands: the owner reads it in a halt too",
    ("bin/tracker.py", "flush", "now - p['done']"): "the days a line of progress sent is remembered",
    # v21.6 (K1): the usage check, which never runs in a halt; no order waits on any of these
    ("bin/usagecheck.py", "due", "now - came"): "how old the stored reading is: a halt makes it older too",
    ("bin/usagecheck.py", "settled", "now - t"): "the spacing of two checks, a call to Claude each: real time",
    ("bin/usagecheck.py", "waits", "now - beat"): "whether the watcher that sends the check is running",
    ("bin/usagecheck.py", "left_hanging", "time.time() - began"): "a check that never ended: its process's own time",
    ("bin/usagecheck.py", "read_words", "now - at"): "the reading's age, shown",
    # v21 (K1, K5): the places' readings are the week's burn over real time; the shortfall's clock reads halt.elapsed
    ("bin/places.py", "keep_reading", "now - hours * 3600"): "the window of meter readings the burn is read over",
    ("bin/places.py", "landing", "now - hours * 3600"): "the window of meter readings the burn is read over",
    ("bin/places.py", "measure", "now - (last.get('t') or 0)"): "the capacity record's spacing: a measure, not a wait",
    ("bin/places.py", "waited", "now - since"): "the wall clock where the halt record cannot be read",
    ("bin/places.py", "_seen", "now - drawn"): "whether any status line is drawn now: a meter nothing writes says nothing",
    ("bin/places.py", "turning", "now - float(st['t'])"): "the places' freshness: a watcher that stopped gives none",
    ("bin/places.py", "next_step", "now - st['moved']"):
        "v2.0.0 (part 4, K5): the spacing of two moves of the number of places, shown",
    ("bin/places.py", "reading", "now - _seen(config, week, now)"):
        "how old the week's meter is, against the clock that wrote it",
    ("bin/roomwatch.py", "room_pass", "now - last['t']"): "v2.0.0 (part 4, K6): the watcher's own pace, between its last two turns: real time",
    ("bin/theloop.py", "stopped_agents", "now - looked_at"): "the same, as the loop has it",
    ("bin/roomwatch.py", "room_pass.one", "now - t"): "v2.0.0 (part 4, K6): the spacing of the kit's own starts of a room: real time",
    ("bin/roomwatch.py", "room_pass.one", "now - tries[-1]"): "the same",
    ("bin/places.py", "missed", "now - last"): "whether the watcher looked meanwhile: a halt is a time it did not",
    ("bin/roomwatch.py", "room_pass.one", "now - e['up']"): "how long the session has been up, as tmux says it",
    ("bin/roomwatch.py", "room_pass.one", "now - o[kind]"): "how long ago another room failed in the same way: what is told, not a wait",
    ("bin/roomwatch.py", "lent", "now - max(e.get('tries') or [0])"): "how long since the kit's own start of it: real time",
    ("bin/roomwatch.py", "just_ended", "now - t"): "under a minute since an end: a halt gives no turn of the watcher",
    ("bin/roomwatch.py", "freed", "now - (x.get('t') or x.get('silent') or 0)"): "a subagent runs on in a halt: how long it has been silent, really",
    ("bin/roomwatch.py", "being_restarted", "now - at"): "the age of a mark, whose process is asked too",
    ("bin/roomwatch.py", "spoken_to", "now - (led.get('typed') or 0)"): "a line just gone in, before its lane shows the turn",
    ("bin/supply.py", "turn", "now - (cost.get('t') or 0)"):
        "how often the cost is read again: real time",
    ("bin/supply.py", "turn", "now - st['moved']"):
        "the spacing of two moves; after a halt one may come at once",
    ("bin/supply.py", "an_order_takes", "now - WEEK"):
        "the week of the record that is read",
    ("bin/supply.py", "figures", "now - since"):
        "how many days the record has",
    ("bin/supply.py", "figures", "now - WEEK"):
        "the week of the record that is read",
    ("bin/supply.py", "figures", "now - HOUR"):
        "the record's newest hour; a halted one has no place in it",
    ("bin/supply.py", "turn", "now - cost['since']"):
        "how long the monitor's database has not been read",
    ("bin/supply.py", "figures", "now - newest"):
        "whether the monitor's ledger is written now",
    ("bin/placelog.py", "history", "now - c['from']"): "v21.7: the part of the hour under way that has passed",
    ("bin/places.py", "stopped", "now - last"): "v21.5: whether the watcher itself stood still, a halt among the causes",
    ("bin/places.py", "why_idle", "now - (o.get('since') or now)"):
        "v21.2 (K3): the longest a report has waited, shown in the capacity record; nothing waits on it",
    ("bin/places.py", "counted", "now - float(last)"):
        "v21.5: the time since the watcher's last turn, counted only when short: a halt's span is left out by it",
    ("bin/board.py", "for_owner", "now - o['since']"): "the hours shown, after the limit read through halt.elapsed",
    ("bin/board.py", "for_owner", "now - (o.get('since') or now)"): "a caller with no factory: no halt record to read",
    ("bin/floor.py", "stalled_for", "now - since"): "a caller with no factory: no halt record to read",
    ("bin/housekeep.py", "resumed", "now - max(since, run.get('started') or since)"):
        "the halt's time since the run started: what the resume gives back to it",
    ("bin/factorytimes.py", "stats_of", "now - i['start']"): "a measure of the past, for figures",
    ("bin/factorytimes.py", "collect", "now - SERIES_DAYS * 86400.0"): "a window of the past, for figures",
    ("bin/fleetfresh.py", "read_lanes", "now - beat"): "the monitor's heartbeat: whether its reading is fresh",
    # the first-day faults brief (K1): the watcher restarts a stopped collector halted or not (it uses no tokens)
    ("bin/monitorwatch.py", "monitor_pass", "now - beat"): "the monitor's heartbeat: whether it is fresh",
    ("bin/monitorwatch.py", "monitor_pass", "now - last"): "a restarted collector's start, which no halt pauses",
    ("bin/monitorwatch.py", "owner_waits", "now - t"): "v21.2: the owner's restart's start, which no halt pauses",
    ("bin/monitorwatch.py", "owner_record", "now - t"): "v21.2: whether the owner's record is ahead of the clock",
    ("bin/monitorwatch.py", "drop_far_ahead", "now - t"): "v21.2: whether the owner's record is ahead of the clock",
    ("bin/typist.py", "typing", "now - int(ln)"): ("v20.3 (K1): a client's last keystroke, tmux's wall-clock stamp: "
                                                 "someone typing now, which no halt pauses"),
    ("bin/typist.py", "blind", "time.time() - t"): ("v20.4 (K2): a line typed without a box in this pass, a few "
                                                    "seconds back: not typed twice, which no halt pauses"),
    ("bin/monitorwatch.py", "monitor_pass", "now - t"): "the restarts of the last hour: a count, not a wait",
    ("bin/monitorwatch.py", "tell", "now - beat"): "the heartbeat's age, said in the owner's letter",
    ("bin/monitorwatch.py", "main", "time.time() - beat"): "the heartbeat's age, shown by factory status",
    ("bin/fleetfresh.py", "read_lanes", "now - t"): "the monitor's reading: whether it is fresh",
    ("bin/fleetruns.py", "supersede", "now - os.lstat(e['path']).st_mtime"): "a file settling before it is read",
    ("bin/fleetruns.py", "tell_withdrawn", "time.time() - os.lstat(os.path.join(folder, name)).st_mtime"):
        "a file settling before it is read",
    ("bin/fleetruns.py", "auto_deny", "now - os.lstat(e['path']).st_mtime"): "a file settling before it is read",
    ("bin/fleetwatch.py", "read_log", "now - config.watch['log_days'] * DAY"): "the log's window",
    ("bin/fleetwatch.py", "archive_log", "now - config.watch['log_days'] * DAY"): "the log's window",
    ("bin/fleetwatch.py", "_fresh", "now - seen"): "the pace's own code, left as it is (ruling 2)",
    ("bin/fleetwatch.py", "pace_anchor", "now - (week.get('observed_at') or 0)"): "the pace's own code (ruling 2)",
    ("bin/theloop.py", "pane_lanes", "now - t"): "a reading of the millwright's pane: quiet for a while is a turn over",
    ("bin/fleetwatch.py", "idle", "now - last"): "a reading of the session: no tool call for a while is a turn over",
    ("bin/fleetwatch.py", "fleet_alarm", "now - (alarm.get('since') or now)"): "how long an alarm lasted, recorded",
    ("bin/fleetwatch.py", "monitor_stale", "now - beat"): "the monitor's heartbeat's age, as read_lanes judges it (K7)",
    ("bin/fleetwatch.py", "morning_pass", "now - oldest"): "the oldest issue's age, shown",
    ("bin/fleetwatch.py", "mail_pass", "now - last"): "the probe of an agent already silent: " + TIMER,
    ("bin/fleetwatch.py", "mail_pass", "now - t"): "a letter due its poke: " + TIMER,
    ("bin/fleetwatch.py", "mail_pass", "now - max(pokes.get((stem, n), [0]))"): "a letter's next poke: " + TIMER,
    ("bin/fleetwatch.py", "notice_batches", "now - ns[0][1]"): "notices due their line: " + TIMER,
    ("bin/fleetwatch.py", "notice_batches", "now - last.get(stem, 0)"): "notices due their line: " + TIMER,
    ("bin/fleetwatch.py", "report_stuck.age", "now - since"): "a stuck letter's age, shown",
    ("bin/fleetwatch.py", "open_pass", "now - at"): "an open task due its line: " + TIMER,
    ("bin/fleetwatch.py", "open_pass", "now - last"): "the open pass's own spacing: " + TIMER,
    ("bin/fleetwatch.py", "halt_pass", "now - h['t']"): "the halt's own grace, from the halt: no wait the halt holds",
    ("bin/fleetwatch.py", "main", "now - last_mail"): "the watcher's own spacing of its turns",
    ("bin/floor.py", "spec_jobs", "now - g['t']"): "commits settling before a spec job is made of them",
    ("bin/floor.py", "room_numbers_at", "now - st['since']"): "a measure of the past, for figures",
    ("bin/halt.py", "resume_factory", "now - epoch(since)"): "the halt's own length, said at the resume",
    ("bin/mailclosed.py", "get", "now - self.at"): "a cache's age",
    ("bin/presence.py", "poke_agent", "now - last"): "the owner's poke, once a minute",
    ("bin/provisional.py", "health_at", "now - min(made)"): "a decision's age, shown; nothing waits on it",
}


def wall_subtractions():
    """{(file, function, expression)} of every `now - x` and `time.time() - x` in bin/'s own modules."""
    found = set()
    for name in sorted(os.listdir(BIN)):
        if not name.endswith(".py"):
            continue
        rel = "bin/" + name
        with open(os.path.join(BIN, name), encoding="utf-8") as h:
            tree = ast.parse(h.read())
        stack = []

        class Visit(ast.NodeVisitor):
            def visit_FunctionDef(self, f):
                stack.append(f.name)
                self.generic_visit(f)
                stack.pop()
            visit_AsyncFunctionDef = visit_FunctionDef

            def visit_BinOp(self, b):
                if isinstance(b.op, ast.Sub) and ast.unparse(b.left) in ("now", "time.time()"):
                    found.add((rel, ".".join(stack) or "<module>", ast.unparse(b)))
                self.generic_visit(b)
        Visit().visit(tree)
    return found


def calls_elapsed(rel, function):
    with open(os.path.join(KIT, rel), encoding="utf-8") as h:
        tree = ast.parse(h.read())
    for f in ast.walk(tree):
        if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)) and f.name == function:
            return any(isinstance(n, ast.Call) and ast.unparse(n.func) == "halt.elapsed" for n in ast.walk(f))
    return None


class Housekept(unittest.TestCase):
    def test_done_and_the_loop_s_pass_read_the_limit_through_past_time(self):
        with open(os.path.join(BIN, "housekeep.py"), encoding="utf-8") as h:
            tree = ast.parse(h.read())
        for name in ("done", "overdue"):
            f = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
            self.assertTrue(any(isinstance(n, ast.Call) and ast.unparse(n.func) == "past_time" for n in ast.walk(f)), name)


class Elapsed(D.Halted):
    def span(self, a, b):
        import halt
        os.makedirs(halt.folder(self.config()), exist_ok=True)
        with open(halt.path(self.config(), halt.SPANS), "a") as h:
            h.write(json.dumps({"halted": halt.iso(a), "resumed": halt.iso(b), "why": None, "now": False}) + "\n")

    def test_no_halt_is_the_wall_clock(self):
        import halt
        self.assertEqual(halt.elapsed(self.config(), NOW - HOUR, NOW), HOUR)

    def test_a_finished_halt_is_left_out(self):
        import halt
        self.span(NOW - 3 * HOUR, NOW - HOUR)
        self.assertEqual(halt.elapsed(self.config(), NOW - 4 * HOUR, NOW), 2 * HOUR)
        self.assertEqual(halt.elapsed(self.config(), NOW - 2 * HOUR, NOW), HOUR, "a start inside the span")
        self.assertEqual(halt.elapsed(self.config(), NOW - 30 * MIN, NOW), 30 * MIN, "a start after it")

    def test_the_halt_under_way_is_left_out(self):
        import halt
        self.halt(NOW - HOUR)
        self.assertEqual(halt.elapsed(self.config(), NOW - 3 * HOUR, NOW), 2 * HOUR)

    def test_spans_that_overlap_count_once_and_a_bad_line_is_left_out(self):
        import halt
        self.span(NOW - 5 * HOUR, NOW - 3 * HOUR)
        self.span(NOW - 4 * HOUR, NOW - 2 * HOUR)
        with open(halt.path(self.config(), halt.SPANS), "a") as h:
            h.write("not json\n")
        self.assertEqual(halt.elapsed(self.config(), NOW - 6 * HOUR, NOW), 3 * HOUR)


class TheClocks(unittest.TestCase):
    def test_every_named_clock_reads_elapsed_time(self):
        for name, (rel, function) in sorted(CLOCKS.items()):
            with self.subTest(clock=name):
                self.assertIs(calls_elapsed(rel, function), True, "%s: %s's %s reads the wall clock" % (name, rel, function))

    def test_a_new_clock_reading_the_wall_clock_fails(self):
        found = wall_subtractions()
        new = sorted(found - set(WALL))
        self.assertEqual(new, [], "a clock that waits reads halt.elapsed; one that does not wait is listed in WALL "
                                  "with why")
        self.assertEqual(sorted(set(WALL) - found), [], "WALL names only what is there")


class Resumed(D.Halted):
    """Through the watcher's own turn: a halt of three days, longer than every clock, and the resume."""

    def setUp(self):
        super().setUp()
        import halt
        self.slept = []
        old = halt.pause
        self.addCleanup(setattr, halt, "pause", old)
        halt.pause = self.slept.append

    def resume_at(self, now):
        import halt
        return halt.resume_factory(self.config(), now)

    def findings(self):
        import floor
        return [f.get("what") for f in floor.findings(self.config())]

    def watch_log(self, kind):
        import fleetwatch
        return [e for e in fleetwatch.read_log(self.config(), NOW + 10 * DAY) if e.get("kind") == kind]

    def test_a_verdict_wait_through_the_halt_clears_no_session_until_its_own_time(self):
        self.turn(NOW)
        self.b("done", self.wo, "--commit", "abc1234", "--test", "t2-r1=test_one")
        self.turn(NOW + MIN)
        self.halt(NOW + 2 * MIN)
        for h in range(1, 72):
            self.turn(NOW + 2 * MIN + h * HOUR)
        back = NOW + 3 * DAY
        self.resume_at(back)
        self.turn(back + MIN)
        self.turn(back + 20 * MIN)
        self.assertNotIn("/clear", self.typed_to("builders"), "the verdict wait does not count the halt")
        self.assertEqual(self.findings(), [])
        self.turn(back + 30 * MIN)
        self.assertIn("/clear", self.typed_to("builders"), "its own thirty minutes, the halt left out")

    def test_an_order_picked_is_told_once_counting_the_resume(self):
        import halt
        import theloop
        self.turn(NOW)
        self.turn(NOW + MIN // 2)                 # v2.0.0 (part 4, K6): before a room is told to go on (watch.room_notice_minutes)
        self.halt(NOW + MIN)
        back = NOW + 3 * DAY
        said = self.resume_at(back)
        self.assertEqual(self.typed_to("builders"), [], "the resume types nothing itself: the watcher's turn does")
        self.assertTrue(any("builders to go on with %s" % self.wo in line for line in said), said)
        self.turn(back)
        told = self.typed_to("builders")
        self.assertEqual(len(told), 1, told)
        self.assertIn(self.wo, told[0])
        self.assertIn("Go on with it", told[0])
        for m in range(1, 10):
            self.turn(back + m * MIN)
        stopped = theloop.STOPPED_LINE % (self.wo, self.wo, self.wo)
        self.assertNotIn(stopped, self.typed_to("builders"), "one tell for the order: the resume's")
        self.assertEqual(len(self.typed_to("builders")), 1)
        self.assertEqual(self.findings(), [])
        self.assertIsNone(halt.read(self.config()))

    def test_no_alarm_no_silence_no_letter_stuck_after_a_long_halt(self):
        self.turn(NOW)
        self.halt(NOW + MIN)
        for h in range(1, 72):
            self.turn(NOW + MIN + h * HOUR)
        back = NOW + 3 * DAY
        self.resume_at(back)
        for m in range(1, 6):
            self.turn(back + m * MIN)
        self.assertEqual(self.findings(), [])
        for kind in ("silent", "alarm", "stuck"):
            self.assertEqual(self.watch_log(kind), [], kind)

    def test_a_resume_under_a_shut_gate_types_nothing_and_says_why(self):
        self.turn(NOW)
        self.halt(NOW + MIN)
        self.gate = True
        said = self.resume_at(NOW + DAY)
        self.assertIn("usage gate", " ".join(said))
        self.turn(NOW + DAY)
        self.turn(NOW + DAY + 2 * MIN)
        self.assertEqual(self.typed_to("builders"), [])
        self.gate = False                                      # the tells wait until it opens, then go once
        self.turn(NOW + DAY + 4 * MIN)
        self.assertEqual(len(self.typed_to("builders")), 1)

    def test_the_gate_s_reading_at_the_resume_decides(self):
        self.turn(NOW)
        self.gate = True                                       # the week ran out before the halt
        self.halt(NOW + MIN)
        self.gate = False                                      # the halt ran across the weekly reset
        self.resume_at(NOW + 2 * DAY)
        self.turn(NOW + 2 * DAY)
        self.assertEqual(len(self.typed_to("builders")), 1, "told on the new week's reading")

    def test_the_tells_are_staggered_as_factory_up_starts_sessions(self):
        r = self.add_order()
        theirs = r.stdout.split()[0]
        self.assertEqual(self.run_board("pick", theirs, where="readers").returncode, 0)
        self.turn(NOW)
        self.halt(NOW + MIN)
        self.resume_at(NOW + DAY)
        self.turn(NOW + DAY)
        self.assertEqual(self.slept, [self.config().launcher["stagger_seconds"]], "between two tells, not before the first")
        self.assertEqual(len(self.typed_to("builders")), 1)
        self.assertIn(theirs, self.typed_to("readers")[0])
        self.assertEqual(self.typed_to("inspector") + self.typed_to("keeper"), [], "nothing picked: nothing typed")


class Held(D.Halted):
    def test_a_held_order_s_limit_leaves_the_halt_out(self):
        import board
        import halt
        config = self.config()
        os.makedirs(halt.folder(config), exist_ok=True)
        with open(halt.path(config, halt.SPANS), "w") as h:
            h.write(json.dumps({"halted": halt.iso(NOW - 3 * DAY), "resumed": halt.iso(NOW - HOUR), "why": None,
                                "now": False}) + "\n")

        class Rec:
            orders = {"wo4": {"status": "held", "since": NOW - 4 * DAY + 2 * HOUR, "agent": "builders"}}
        limit = board.HELD_LIMIT_HOURS
        self.assertGreater(4 * DAY, limit * HOUR)
        self.assertEqual(board.for_owner(Rec, NOW, config=config), [], "a day held, the halt left out")
        self.assertEqual(len(board.for_owner(Rec, NOW)), 1, "without the factory's record, the wall clock")


class Silence(D.Halted):
    def test_a_poke_left_unanswered_through_the_halt_is_no_silence(self):
        import fleetwatch
        config = self.config()
        st = {"silent": {}, "silent_at": {}, "asked": {"builders": [NOW]}}
        self.halt(NOW + MIN)
        import halt
        halt.resume_factory(config, NOW + DAY)
        fleetwatch.update_silence(config, "builders", st, {"last_call": NOW - HOUR}, None, NOW + DAY + MIN,
                                  lambda stem: True)
        self.assertEqual(st["silent"], {})
        fleetwatch.update_silence(config, "builders", st, {"last_call": NOW - HOUR}, None,
                                  NOW + DAY + config.watch["answer_minutes"] * MIN, lambda stem: True)
        self.assertIn("builders", st["silent"], "its own answer_minutes, the halt left out")


class Housekeeping(D.Halted):
    def test_a_run_open_through_the_halt_is_not_past_its_time_and_its_marker_moves(self):
        import halt
        import housekeep
        config = self.config()
        repo = os.path.join(self.root, "builders")
        runs = {repo: {"room": "builders", "started": NOW, "head": "abc", "deadline": NOW + 30 * MIN,
                       "outcome": "open", "returned": None, "ended": None}}
        os.makedirs(housekeep.open_dir(config), exist_ok=True)
        with open(os.path.join(housekeep.folder(config), "runs.json"), "w") as h:
            json.dump(runs, h)
        marker = os.path.join(housekeep.open_dir(config), housekeep.record_name(repo))
        with open(marker, "w") as h:
            h.write("%d\n" % (NOW + 30 * MIN))
        self.halt(NOW + 10 * MIN)
        self.assertEqual(housekeep.overdue(config, NOW + DAY), [], "the halt under way is left out")
        halt.resume_factory(config, NOW + DAY)
        self.assertEqual(housekeep.overdue(config, NOW + DAY + 10 * MIN), [], "twenty minutes are left to it")
        with open(marker) as h:
            self.assertEqual(int(h.read().split()[0]), int(NOW + 30 * MIN + DAY - 10 * MIN),
                             "the commit-msg hook and the fence read the deadline moved by the halt")
        self.assertEqual(len(housekeep.overdue(config, NOW + DAY + 21 * MIN)), 1, "then past its time")


if __name__ == "__main__":
    unittest.main()
