# Progress of v2.0.0's part 4, rooms, short orders and places

One line per finished step, newest last, as in [the shared file](../PROGRESS.md).

- 2026-12-31, K1, the room agent: `docs/build/v2.0.0/trade_to_room.py` renames the type in 407 files (a branch cut before runs it on itself and
  only then merges). The page is written anew, 877 words from 1,495; `ROOM-RULES.md` answers each of its old bold rules, eight of them
  gone, and `tests/test_v2_0_0_room_rules.py` holds the list to the pages. The write fence lets the room's own session write only the
  pending list in a copy, and holds a subagent to an order and a stage: 5 of the group's 110 checks failed on the fence before. 3,945 checks.
- 2026-12-31, K2, short orders: `bin/shortorders.py`, `--traps`, `board.order_words`. Tests first: all 10 in `test_v2_0_0_short_orders.py` failed on
  the code before.
- 2026-12-31, the reviews of K1 and K2: six rounds, the last clear; 31 findings, each fix shown failing first. The word rule went from many forms
  to a few plain signs, as each patch let the next sentence be refused; its limits are in the CHANGELOG. The fence knows `git mv` for git's own
  hand (3,946 checks), an install makes the folder it needs, and a factory.toml that says `trade` is told what to write.
- 2026-12-31, the full run of K1 and K2 found three things in the tests themselves: two fixtures that still said the old type, two classes that
  shared one built toy factory, and the fence's own count of its checks. All tests passed; the count is now 3,946.
- 2026-12-31, K3 and K4, places: `hooks/place_count/` counts each subagent and refuses one past the limit; `bin/places.py` lends, keeps and frees;
  `[places]` in factory.toml; the Places screen shows the running subagents. Tried under the real Claude Code with two places and three starts: the
  third was refused, a helper ran on its parent's, and none was held at the end.
- 2026-12-31, the first review of K3 and K4: ten findings, all right, all fixed. A refused subagent always stands in line, a pace hold and a silent
  watcher included; a helper's start answers no claim; an agent that cannot be told for 5 minutes keeps no place empty; the places begin at the
  baselines. Found beside them: the count knows an order by its number and the board by its whole name, so no order ranked and Places named no
  task; the kit's side now looks it up by number, and the tests give it as the hook does.
- 2026-12-31, the second review of K3 and K4: 15 findings, all fixed, 21 tests failing first. The count's own tests were in no suite; a room in
  line may end its turn; a place told of is kept from a newcomer; who waits is on the log; the hook's settings refuse where it cannot run. A
  hold starts no subagent but a parent's first helper (OPEN.md, Q47). The simulated day counts no places, as its agents start no subagent.
- 2026-12-31, the third review of K3 and K4: six findings, all fixed, seven tests failing first: a subagent's name is its agent's own, two refused
  starts are kept two places, a second session ends no wait of the first, no order past a room's own while the count cannot be read.
- 2026-12-31, the fourth review of K3 and K4: eight findings, all fixed, eight tests failing first. A subagent's own file says which call started it, so
  two started together cannot have each other's place; a place told of before a halt is told again after it; a step that fails lends nothing.
- 2026-12-31, the fifth review of K3 and K4: six findings, all fixed, five tests failing first: `board.extra_places_max` is refused and names
  `places.most`; a start nobody heard is found by Claude Code's own file; a full run's ten failures were older tests' numbers and lists, brought up
  to date. The new files' times are recorded, and `test_v21_7_placelog.py`, 50 s before, takes 4.
- 2026-12-31, the sixth review of K3 and K4: four findings, all fixed, five tests failing first: subagents in line rank by their order's score once
  it is picked or reported too (`score.table(in_work=True)`); while the watcher's step fails an agent is still told of its own place; a room in
  line for one order is asked for the ending of another; a claim that cannot be told of a place holds back nobody's pick.
- 2026-12-31, the seventh review of K3 and K4: ten findings, all fixed, eleven tests failing first: the inspector is told of no more reports than
  the inspection has places for (a written `board.inspector_rulings`, and after a step that failed); a helper is part of its parent's cost
  whatever order it names; no start in a hold where the count cannot be read; one started again, by a message or by Claude Code itself, keeps its
  place and its order; a `/clear` frees no background subagent that runs on; a denied order's subagent goes first within its list; a start put
  right is counted once; another agent's subagent keeps no place for a room's order.
- 2026-12-31, the eighth review of K3 and K4: eight findings, all fixed, nine tests failing first: an agent told of a place has it whichever of its
  orders it starts; `places.most` holds while the watcher is silent too; a ruling with its helpers is one report; one killed with its session a day
  ago holds nothing; a late start has its order and its parent back, and a parent that goes on its helpers; a second message to a subagent that is
  starting is a letter; an unused place is lent to must-finish work before one is opened.
- 2026-12-31, the ninth review of K3 and K4: four findings, all fixed, six tests failing first: a compaction after a `/clear` ends no subagent
  that runs on; a helper that writes to its ended parent is not its parent, and no loop of parents counts as nothing; the first turn the count
  cannot be read the inspection has its own places only; reports and a phase check's items share the places that are free.
- 2026-12-31, the tenth review of K3 and K4: three findings, all fixed, three tests failing first: a start that takes no place takes no turn in
  line; one Claude Code goes on with by itself has a place of its own, not another's; a helper let start while the count could not be read is
  its parent's.
- 2026-12-31, the eleventh review of K3 and K4: three findings, all fixed, four tests failing first: one whose transcript cannot be found holds
  its place 30 minutes, not for good; a report in line holds up nothing the inspector has picked; a room that only finishes its orders is kept
  the places it stands in line for.
- 2026-12-31, the twelfth review of K3 and K4: three findings, all fixed, three tests failing first: one line a pass goes to the inspector; an
  agent refused after it was told of a place is told again; a merge order's subagent is no report being ruled.
- 2026-12-31, the thirteenth review of K3 and K4: two findings, both fixed, two tests failing first: starts asked for in one message have the
  baseline and no more while the count cannot be read (each is kept beside the session's subagents until it starts); a subagent freed as silent
  that goes on is counted again.
- 2026-12-31, the fourteenth review of K3 and K4: five findings, all fixed, five tests failing first: a claim is dropped only where its order
  moved on since; with the count unreadable, the subagents of a session before a `/clear` count too, and an agent has its own places where nothing
  can be written; one freed as silent is looked for until it ends, and its end is on the log.
- 2026-12-31, the fifteenth review of K3 and K4: one finding, fixed, its test failing first: a room keeps an unused place of its own only for the
  orders its picks would allow.
- 2026-12-31, the sixteenth review of K3 and K4: three findings, all fixed, three tests failing first: an owner told of a place has it before
  another owner; a subagent that starts as another type than asked for has the place asked for; after a halt a room in line is not told to go on.
- 2026-12-31, the seventeenth review of K3 and K4: three findings, all fixed, three tests failing first: a place told of is kept when the ranks
  change; a subagent that goes on after a `/clear` is looked for where it wrote; housekeeping opens no run while no place is free for it.
- 2027-01-01, the eighteenth review of K3 and K4: one finding, fixed, its test failing first: a phase's check holds no place beside its checkers'.
- 2027-01-01, the nineteenth review of K3 and K4: five findings, fixed, the tests failing first (5 in the count, 2 in places, 1 in housekeeping):
  must-finish work goes before the punch list wherever a place came from; the places the inspection's reports wait for are no borrower's; an open
  phase check's items count among what the inspection wants; a room whose housekeeping finds no place stands in line for it; after a stop each is
  told again once. Count 74, places 42, housekeeping 31.
- 2027-01-01, the twentieth review of K3 and K4: three findings, all of the claim a room holds for its housekeeping, fixed, the tests failing first:
  it outlives a `/clear`, is told again when another took the place, and goes once the room has an order. Count 75, places 43.
- 2027-01-01, the twenty-first review of K3 and K4: one finding, fixed, its test failing first: an owner's start for no order the watcher ranks (its
  housekeeping) waits behind no borrower. Count 76.
- 2027-01-01, the twenty-second review of K3 and K4: two findings, fixed, the tests failing first: reports nothing is at yet ask for a place beside
  all that runs, helpers counted; a housekeeping claim its subagent took over goes on with its session.
  A full run on c26d1458: 12,306 of 12,313 passed, 5 skipped, 2 failed, both tests' own: one expected no lent places, one held the year 2026.
- 2027-01-01, the twenty-third review of K3 and K4: one finding, fixed, its test failing first: a retired room's claim goes. Places 44.
- 2027-01-01, the twenty-fourth review of K3 and K4: one finding, fixed, its test failing first: a merge in the inspector's hands hid a waiting
  report, and its place was lent. Places 45. A full run on c881ec52: 12,310 of 12,316 passed, 5 skipped, 1 failed: test_v21_1_restarts, where tmux
  refused a new session in the moment its server went with the last one; 4 of 4 alone since, and nothing of this part's is near it.
- 2027-01-01, the twenty-fifth review of K3 and K4: two findings, fixed, the tests failing first: the same start tried again is one in line (its
  type and description are kept on the claim); the watcher frees what ended before it works out the places. Count 77, places 46.
- 2027-01-01, the twenty-sixth review of K3 and K4: two findings, fixed, the tests failing first: a letter to a subagent freed as silent reaches it
  while it has not ended; a session that starts up is a new process's, so the count's suite passes inside Claude Code too. Count 78.
  A full run on 3fb5b381: 12,313 of 12,318 passed, 5 skipped.
- 2027-01-01, the twenty-seventh review of K3 and K4: one finding, fixed, its test failing first: only one of this same process is still running.
- 2027-01-01, the twenty-eighth review of K3 and K4: two findings, fixed, the tests failing first: a place is kept for a report only where it may be
  ruled beside those under way; who a free place goes to is judged in one place (count.gets) for the hook and the watcher both. Count 79, places 47.
- 2027-01-01, the twenty-ninth review of K3 and K4: three findings, fixed, the tests failing first: the count ends itself after 8 seconds and needs
  no `timeout` (a Mac has none); a start tried again in other words is one in line; whom the watcher may tell is looked up without the count's lock.
  Count 80, places 48. A full run on d97e4010: 12,316 of 12,321 passed, 5 skipped.
- 2027-01-01, the thirtieth review of K3 and K4: two findings, fixed, the tests failing first: where the subagents cannot be counted the capacity record,
  the export and the Efficiency screen leave the figure out (a gap, never 0); an older kit's places.json is no figure of this one's. Count 81,
  places 49.
- 2027-01-01, the thirty-first review of K3 and K4: three findings, fixed, the tests failing first: `factory status`, Lanes and the Places screen say that
  what runs cannot be counted, never 0; the Efficiency chart leaves an older kit's hours out (they counted orders); a place told of for one order
  and used for another leaves the first in line. A full run on 30c40939: 12,320 of 12,325 passed, 5 skipped.
- 2027-01-01, the thirty-second review of K3 and K4: one finding, fixed, its test failing first: where there is no /proc (a Mac) a session's process
  is found with `ps`, so a second session in a room's folder ends nothing of the first. Count 82.
- 2027-01-01, the thirty-third review of K3 and K4: three findings, fixed, the tests failing first: a place found for housekeeping is kept for that room;
  a start that failed or was denied gives its place back at once (two more of Claude Code's events, PostToolUseFailure and PermissionDenied, in the
  room's and the inspector's settings); a report worded anew is one in line. Count 83, places 50.
- 2027-01-01, the thirty-fourth review of K3 and K4: three findings, fixed, the tests failing first: the screen and the record keep a place as the hook
  does (none in a hold, none for one that could not be told); an order in line is on the Places screen once; a housekeeping that does not open
  gives its place up. Places 53. A full run on 6869be0d: 12,322 of 12,327 passed, 5 skipped.
- 2027-01-01, the thirty-fifth review of K3 and K4: one finding, fixed, its test failing first: PermissionDenied stood in the two settings twice, and
  JSON keeps the last, so the record of what is denied had gone. Count 84.
- 2027-01-01, the thirty-sixth review of K3 and K4: nothing found. K3 and K4 are ready; the full run on this commit is in the pull request.
- 2026-12-31, K5, the supply: `bin/supply.py`, `places.move_minutes`; `board.place_step` and `board.shortfall_minutes` gone. The replay of an invented
  week: the old rule moved 121 times, by up to 4, used 54 points and left 402 orders undone; by the cost 35 moves of one, 67 points, 87 undone.
- 2027-01-01, the first review of K5: eight findings, all fixed, ten of the tests failing first. A cost is read over the hours the record measured alone,
  from a ledger and a meter of the same span, no marked minute and no rise counted twice; an estimate goes up only while every place is used; a ledger
  silent for a day is estimated over; a punch-list order asks for no place to come; an inspector's hours are not an order's. Supply 21, goal first 18.
- 2027-01-01, the second review of K5: six findings. Fixed, their tests failing first: a hole in the ledger (the collector down, rows marked) counts neither as
  place-hours nor as points; a reset is found by the fall itself; the last step to the baselines and to the most is taken; a refused order is one place in
  use, not two. Not changed: with no weekly reading the places still go down by one each time, as the brief has every move (OPEN Q47). Supply 24.
- 2027-01-01, the third review of K5: four findings, all fixed, their tests failing first: an old session's low figure is no reset; a ledger row of calls
  with no tokens covers no hour; the places a must-finish order has still to take are counted for each order; a locked database keeps the number, for a
  day. Supply 27, goal first 19.
- 2027-01-01, the fourth review of K5: four findings, all fixed, their tests failing first: the list of wall-clock reads; the places goal work could fill
  are rounded once for the factory; a watcher's pass that failed once gives the number back; old sessions' figures are dropped over the whole
  week (`climb`), not stretch by stretch. Supply 29, goal first 20.
- 2027-01-01, the fifth review of K5: four findings, all fixed, their tests failing first: whether every place is used goes by the pick's own reckoning
  (`places.share`); a subagent's order is read from its start too; what goal work has still to take is reckoned order by order; tokens are read over
  the time that was measured alone. Supply 32, goal first 21.
- 2027-01-01, the sixth review of K5: two findings, fixed, their tests failing first: a mid-week reset is seen whatever its first figure; a silence of the
  ledger under an hour is a hole too where the places ran an hour between them meanwhile. Supply 34.
- 2027-01-01, the seventh review of K5: two findings, fixed, their tests failing first: what the sessions use in a quiet stretch is in no place's cost;
  `board.place_step` and `board.shortfall_minutes` in a `factory.toml` are named as gone. Supply 36.
- 2027-01-01, the eighth review of K5: three findings, fixed, their tests failing first: a week's meter silent for a day takes the places down to the
  baselines; a figure that stood while subagents worked and then caught up counts; the tokens are read from the table that has them as they arrive
  (`usage`), not when a turn is over. Supply 39.
- 2027-01-01, the ninth review of K5: one finding, fixed, its test failing first: after a silence each session's whole use of it falls on one minute, so a
  hole ends ten minutes after the tokens come again. Supply 40.
- 2027-01-01, the tenth review of K5: three findings, fixed, their tests failing first: a rise after a reset is taken from the reset once the meter has
  climbed from it; a jump a minute after another counts; the places go down from the number in force, not from the one behind goal work's cap. Supply 42.
- 2027-01-01, the eleventh review of K5: one finding, fixed, its test failing first: a step down behind goal work's cap takes nothing from the number in
  force while that one is not too many. Supply 43.
- 2027-01-01, the twelfth review of K5: one finding, fixed, its test failing first: on a step down the number behind goal work's cap goes to the answer at
  once, so nothing too many opens when the cap lifts. Supply 43.
- 2027-01-01, the thirteenth review of K5: nothing found. K5 is ready; the full run on this commit is in the pull request.
- 2026-12-31, K6, a room that is down: `bin/roomwatch.py`, a pass of the watcher's before the loop's; `watch.room_notice_minutes`, `room_restart_minutes`,
  `room_silent_minutes`; `near-cap.jsonl`. 16 tests, none of which can pass before it, as the module is new.
- 2026-12-31, K7, the screens: a chip for each order in Lanes with its subagents, a subagent's lane under the order it names, and Efficiency's
  days for each requirement done, subagents for each order and time near the cap. Tests first: 8 failed on the code before. Drawn and looked
  at with the sample, 1440 and 390 wide; the headline's overlap was found so. `method/may-do-without-asking.md` names no recipe's step: unchanged.
- 2027-01-01, K6 and K7 on top of K5 as reviewed: the order a description names is asked of `hooks/names.py`, and the screen takes the order the server says.
- 2027-01-01, the first review of K6 and K7: thirteen findings, all fixed, their tests failing first (14 failed on the code before): mostly a healthy room
  taken as stuck (a turn just begun, the monitor down, a command of its own under way), an owner's down during the stop, one failed start a turn, and
  what is told written before it is told. Room down 28.
- 2027-01-01, the second review of K6 and K7: eight findings, all fixed, their tests failing first: the rooms' pass runs after the loop's, so two and five
  minutes hold at the watcher's own two-minute pace; a turn the monitor calls stale or offline stands still too; a shut gate's hours count for nothing;
  a session is not closed while the owner is closing it or where there is nothing to start it on. Room down 36.
- 2027-01-01, the third review of K6 and K7: six findings, all fixed, their tests failing first: whether a room's subagent runs is asked of the kit's own
  count; one its owner reads is not typed into; a given-up room has come back only once it works again; the others are looked at anew after a start; a
  gate that shuts during the turn holds the starts; the clocks go by the watcher's own pace. Room down 16, left alone 26.
- 2027-01-01, the fourth review of K6 and K7: six findings, all fixed, their seven tests failing first: a room put in the background, or with its owner's
  own program in it, is not closed; its places are its own from the moment it is started; one with a subagent in line keeps its session; a long call that
  is no command has an hour; an MCP server's shell is no command; a turn with the gate shut starts the clocks again, however short. Room down 16, left
  alone 33. The release notes, the settings page and OPEN Q47 say so.
- 2027-01-01, the fifth review of K6 and K7: six findings, all fixed, their tests failing first: a shut gate is noted on each of the watcher's three
  ways (the fourth's was on one); a halt or an install's window during one room's start leaves the others alone; a turn that stands still with a
  subagent in line is left too; with `places.most` 0, where no subagent is counted, no live room is restarted; on a Mac an MCP server's shell is told by
  `ps`; the days for a requirement wait for each order of its task that names none. Room down 16, left alone 38.
- 2027-01-01, the sixth review of K6 and K7: four findings, all fixed, their tests failing first: the monitor's lane says whether a tool call is under way
  (`lanes_now.in_call`), as one that hangs stays "working" there; a room a line has just gone into, or with words unsent in its box, is not closed; the
  time near its cap is kept when its new session is past it too; an alarm that fails is said and on Health. The tests of the later reviews are
  `test_v2_0_0_room_at_work.py`. Room down 16, left alone 26, at work 17.
- 2027-01-01, the seventh review of K6 and K7: five findings, all fixed, their tests failing first: a room that takes no line is started again too, the
  kit's own unsent line in its box no bar; so is a turn that stands still before its first pick; the places of a room whose restart did not take are
  lent, but for ten minutes after each new try; one cause that stops every room is one letter and one alarm; a long call keeps its hour when the monitor
  forgets the session. Room down 16, left alone 26, at work 22.
- 2027-01-01, the eighth review of K6 and K7: four findings, all fixed, their tests failing first: a room at its prompt that the monitor no longer hears is
  not one that stands still; one whose prompt waits for the owner is left alone, and one in a housekeeping run until that ends. The clock list's name of
  one clock was behind the code, in the commit before this. Room down 16, left alone 26, at work 25.
- 2027-01-01, the ninth review of K6 and K7: three findings, all fixed, their tests failing first: `factory restart` of several leaves a mark for each
  until it ends, and the kit starts none of them meanwhile; a time the watcher took no turn counts as none near the cap; a line that did not go in once is
  forgotten when a later one does. Room down 16, left alone 26, at work 29.
- 2027-01-01, the tenth review of K6 and K7: one finding, fixed, its tests failing first: a room its owner has just left, or whose long command has just
  ended, is told again before it is taken as stuck. Room down 16, left alone 26, at work 32.
- 2027-01-01, the eleventh review of K6 and K7: three findings: a time near the cap that a failing pass wrote twice counts once; no agent reads the two new
  records; an MCP server connected again later is taken for a command, a limit now in OPEN Q47. The day's tests, red on the commit before by a form of
  `tmux list-clients` the stand-in is not compared on, pass again (27). Room down 16, left alone 26, at work 33.
- 2027-01-01, the twelfth review of K6 and K7: five findings, all fixed, their tests failing first: a turn the Stop hook ended is over, whatever the
  monitor missed; a session the kit started whose first turn does not begin within 5 minutes did not take; the hour in which others are on Health alone runs
  from the last letter; a line that is disputed each time is one that does not go in; Health that cannot be written keeps no letter back. The tests of the
  last reviews are `test_v2_0_0_room_reviews_last.py`. Room down 16, left alone 26, at work 25, the last 14.
- 2027-01-01, the thirteenth review of K6 and K7: three findings, all fixed, their tests failing first: a room whose turn or last subagent ended less than
  45 seconds ago is told at the next look; a start counts from when it was made, not from its pass's beginning; one the owner is restarting is not closed
  either. The count now keeps when a subagent ended. Room down 16, left alone 26, at work 25, the last 18.
- 2027-01-01, the fourteenth review of K6 and K7: three findings, all fixed, their tests failing first: a shut gate is no time in which a started session
  could have begun; a subagent that ends while the pass runs has just ended too; a room whose start line is owed, or went in this pass, is not hurried.
  Room down 16, left alone 26, at work 25, the last 21.
- 2027-01-01, the fifteenth review of K6 and K7: three findings, all fixed, their tests failing first: an owner's `factory down` during the kit's start of
  a room holds; what was owed to the session before goes into no new one; the days for a requirement the spec changed are those of the orders written since.
  Room down 16, left alone 26, at work 25, the last 23.
- 2027-01-01, the sixteenth review of K6 and K7: two findings, both fixed, their tests failing first: a shut gate or its owner's look starts a hung room's
  clock again and forgets nothing else; one whose turn ended unheard of the monitor with an order picked stands still too. Room down 16, left alone 26, at
  work 25, the last 26.
- 2027-01-01, the seventeenth review of K6 and K7: one finding, fixed, its test failing first: a room that registered idle, was told of an order and died
  before its pick is started again. Room down 16, left alone 26, at work 25, the last 27.
- 2027-01-01, the eighteenth review of K6 and K7: two findings, both fixed, their tests failing first: a started session that worked before the gate shut
  has begun; a restart's mark that cannot be read fails no pass. Room down 16, left alone 26, at work 25, the last 29.
- 2027-01-01, the nineteenth review of K6 and K7: three findings, all fixed, their tests failing first: a room its owner took down and started again is the
  kit's to watch; a session newer than the kit's start ends what was held against the room; a room is told to go on, with one order too. The suites' copied
  folders are copied again where a process left by the test before wrote into one (two failures in 47 runs of one class, under load). Room down 16, left
  alone 26, at work 25, the last 32.
- 2027-01-01, the twentieth review of K6 and K7: five findings, all fixed, their tests failing first: a subagent freed as silent may run yet, and its room is
  left alone for half an hour more; when such a one ends is kept; one given up hours ago that its owner starts is not held to it; a record that cannot be
  written stops no turn under a shut gate; a failure of the rooms' pass is not said while it does not run. Room down 16, left alone 26, at work 25, the
  last 21, and 15 in `test_v2_0_0_room_reviews_after.py`.
- 2027-01-01, the twenty-first review of K6 and K7: four findings, all fixed, their tests failing first: what goes wrong with one room stops the look at no
  other, and no session is closed before the next one's line is made; one given up is its owner's again however long ago that was; the days for a
  requirement are each task's own, and its tests alone are not it done. Room down 16, left alone 26, at work 25, the last 21, after 18.
- 2027-01-01, the twenty-second review of K6 and K7: three findings, all fixed, their tests failing first: a room's own session is told from its owner's
  by tmux's time of it, kept as the kit starts it (a turn that lagged the clock, or a later try that hung too, forgot that it had failed); a room's
  housekeeping in line for a place is no work of its. Room down 16, left alone 26, at work 25, the last 21, after 21.
- 2027-01-01, the twenty-third review of K6 and K7: three findings, all fixed, their tests failing first: a try to start a room is on record before it is
  made, and a start that raises is one that failed; a watcher that a timer starts each seven minutes is judged by its own pace; the collector drops a
  session killed in a call 75 seconds after its agent was started again, where it kept it half an hour. Room down 16, left alone 26, at work 25, the last
  21, after 25, the collector's calls in flight 2 more.
