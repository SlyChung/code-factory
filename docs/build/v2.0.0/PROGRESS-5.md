# Progress of v2.0.0's part 5, the front desk

One line per finished step, newest last, as in [the shared file](../PROGRESS.md).

- 2026-12-29 v2.0.0 part 5, K1, the tracker: `bin/tracker.py` (the settings as used, the record, the pass, the owner's commands),
  `bin/trackermcp.py` (the one adapter), `bin/outgoing.py` (what a text is read for before it leaves). On the code before:
  `test_v2_0_0_tracker.py` cannot be loaded (its modules did not exist), the read hook's new test fails in all 10 of its
  cases, Health's 4 and the red lines' 1 fail. The write fence's 60 new checks passed on the code before too: they
  keep what already held. Decided: a pass in a process of its own beside the watcher; `sent` on the record before the call.
- 2026-12-29 K1, the first review: 14 findings, all real, each fixed (18 tests failing on the commit before, 17 of them new). An
  empty line in a `.env` file stopped every notice and said so nowhere; the key's file had a name the MCP server would serve
  (now `tracker.key`, and a name it would serve is refused); one takedown that kept failing held up the rest; a way back
  put back an old record of what is up; a caller that waits looked too soon and posted twice; a notice settled just before
  it was sent went up; looking for one found another's (`{key}` is now a word of its own); a changed address used the old
  tracker's ids; a busy tracker counted as one that refuses; two kinds of older server could not be read.
- 2026-12-29 K1, the second review: 13 findings, all real. Most were in how a post's state was kept, so that part of
  `bin/tracker.py` was written again, simpler: an entry says what is wanted, its cards what is on the tracker, and each step
  brings the one to the other. 15 of the 72 tests failing on the commit before (12 of the 13 new ones; 3 old ones read the
  record's new shape). The status file's new test found a fault no review did: the monitor could not have started, its
  `Site` taking no `tracker`. Decided: a line of progress is recorded as sent before the call, and sent once or not at all.
- 2026-12-29 K1, the third review: 11 findings, all real, each fixed (12 of 13 new tests failing on the commit before; the
  thirteenth asks Health what the code before had to be told). The worst: a notice its caller changed came down and did
  not go up, and one text held twice stopped every letter. Health reads from the record alone whether a tracker is set.
- 2026-12-29 K1, the fourth review: 10 findings, all real, each fixed (10 of 10 new tests failing on the commit before). A
  halt stops a pass under way; a changed or a new address is tried at once; when the pass cannot run at all, the watcher
  mails what is overdue by the settings it holds; a notice of the kit's has a place of its own on the record.
- 2026-12-29 K1, the fifth review: 11 findings, all real, each fixed (11 of 11 new tests failing on the commit before). A
  halt that comes during a pass holds its letters back too; a new address is not called well until it has answered; a
  takedown that worked and whose answer was lost is not asked for again and again.
- 2026-12-29 K1, a full run of 9488ef4d (after the second review), as an ordinary user: 10,444 run, 10,434 passed, 4 failed,
  1 error, 5 skipped (the retired verdict template; the real CLI not installed for that user; the drain's Python found by
  its path; no python3.10; playwright). The five, each put right: the README a word too long and naming two commands
  `factory` does not know as such; the fence's new group with no recorded time; a notice's wait counted a halt's time (it
  reads `halt.elapsed` now, and the other clocks of the tracker's are on the list with why); the way back's record of the
  owner's files read a stand-in's settings.
- 2026-12-29 K1, the sixth review: 7 findings, all real, each fixed (8 tests failing on the commit before, 6 of them new). A
  lost notice is taken only for a task that shows its own reference, so a loose search never closes one of the owner's;
  a search refused five times is given up and he is told; a halt stops a pass between two steps; the three commands
  refuse a caller that left its session, by `CLAUDECODE`.
- 2026-12-29 K1, the seventh review: 6 findings, all real, each fixed (6 of 6 new tests failing on the commit before). What
  is up goes along to a tracker newly set, its wait begun again, a caller's own included. The fifth review's reading of a
  takedown refused after a lost answer is taken back: a no may mean "not now", so it is asked five times like any other.
- 2026-12-29 K1, the eighth review: 10 findings, all real, each fixed (10 of 10 new tests failing on the commit before).
  Settings that cannot be sent, or hold the key itself, are refused; what is up as the tracker is taken out of the settings is
  mailed; a letter filed is filed once, whatever fails after it; lines of progress and notices keep their keys apart.
- 2026-12-29 K1, the ninth review: 5 findings, all real, each fixed (5 of 5 new tests failing on the commit before). The
  reference is asked of the very row an id is taken from, in lists within lists too; a search's refusals are not counted as
  the takedown's; a caller's own notice is mailed when the tracker is taken out, and shows on Health when it will not come down.
- 2026-12-29 K1, the tenth review: 8 findings, all real, each fixed (7 tests, one of them an older one that said the
  opposite, all failing on the commit before). A takedown whose answer is lost in any way leaves its notice counted as
  maybe down; one still to come down as the tracker is taken out is told by letter; a line of progress still asked for is
  remembered past 14 days; what is in the kit's own place is never forgotten; no session runs `tracker.py pass`; an address
  with the key or a password in its host is refused; the page says which `.env` values are looked for.
- 2026-12-29 K1, the eleventh review: 6 findings, all real, each fixed (7 of 7 new tests failing on the commit before). A
  notice whose takedown got no answer is no more counted as up, so one asked again is mailed after its wait like any other
  (an older test asked at each hour and now asks within the wait); `.env` values are looked for with their escapes undone and
  over several lines; one settled after the tracker was taken out is told; the same tracker put back is tried; a no to the
  call asked again with its headers is a refusal; a path that begins with a number reads an answer that is a bare list.
- 2026-12-29 K1, the twelfth review: 3 findings, all real, each fixed (3 of 3 new tests failing on the commit before). An
  older 3.11 or 3.12 reads a whole answer as whole; a `.env` setting is read however it is named, and a line that reads as no
  setting is itself looked for; the pass is refused below a session, as the other `tracker` commands are.
- 2026-12-29 K1, the thirteenth review: 5 findings, all real, each fixed (4 of 4 new tests failing on the commit before; the
  fifth was the tests themselves, red below a session, and 154 of 154 pass there now). A dead address of the tracker's never
  has all of a call's time; a stream that only pings is no answer; a `.env` value is looked for as a shell reads it too; no
  refusal of the settings repeats what may be the key, typed in the wrong place.
- 2026-12-29 K1, the fourteenth review: 3 findings, all real, each fixed (3 of 3 new tests failing on the commit before). No
  setting of the tracker's is repeated in a refusal, whichever it is; a record that cannot be written files no letter, so
  none comes twice; the time left after a connection is the call's, not the address's share.
- 2026-12-29 K1, the fifteenth review: 5 findings, all real, each fixed (6 of 6 tests, one of them the read fence's own,
  failing on the commit before). A tool's own error counts as an answer lost, since it may come after its work: looked for or
  told, never just sent again (five older tests now have the server refuse before the tool runs); an answer of one plain text
  is at `result` too; a secret file is read whole and in whatever it is written; the read hook refuses a loop over the key's
  folder, as over the watcher's. A quick run of the commit two before: 10,076 run, 10,073 passed, 3 skipped (the retired
  verdict template, the drain's python fallback, no python3.10), 46 test files left out.
- 2026-12-29 K1, the sixteenth review: 5 findings, all real, each fixed (4 of 4 tests, one of them the read fence's own,
  failing on the commit before). The read hook refuses a loop whose pattern takes in one of the owner's files, from whatever
  folder above it; the key's file has a folder of its own and is no other secret's; a blank id is none; a list that a
  library sends as a text for each row, or as none, is read as one.
- 2026-12-29 K1, the seventeenth review: 5 findings, all real, each fixed (3 of 3 tests, one of them the read fence's own,
  failing on the commit before). The read hook's look at patterns is replaced by one plain refusal: a pattern in the tools
  folder that takes in the key's folder, in a command with a word worked out as it runs, and only where there is such a
  key; an answer in neither text nor structure is not an empty list; a found notice with no usable id is not up; the page every
  agent reads says that the owner's keys and records are never opened (39 words, recorded in v19.7's files).
- 2026-12-29 K1, the eighteenth review: 1 finding, real, fixed (its test failing for 4 of its 5 codes on the commit before,
  the fifth being the one that is still tried again). A server's own error to a tool's call counts as an answer lost, but for
  the codes that say the tool never ran.
- 2026-12-29 K1, the nineteenth review: 5 findings, all real, each fixed (5 of 5 tests, one of them the read fence's own,
  failing on the commit before). The tracker's folder, with its key and its record, is closed whole: no read, search or
  command that names it, runs in it or takes it in, whatever the command is (so `ls _tools/*` is refused once there is one,
  and `ls _tools` is not); a letter about a notice to take down names it as it was posted, with its id; a password in an
  address is looked for as it is as well as it is spelled; what a stopped `factory tracker key` left is cleared.
- 2026-12-29 K1, the twentieth review: 5 findings, all real, each fixed (failing on the commit before: 22 commands and calls of
  the read fence's tests, 2 places for the key's file, and a path into the data). The key's file is in the tracker's folder
  and nowhere else, so one folder is closed; a command that names the tools folder, or runs in it, and that folder is
  refused however the two are joined, and so is any pattern there that takes it in; Glob too; a path into the data folder
  is held as the project writes it.
- 2026-12-29 K1, the twenty-first review: 4 findings, all real, each fixed (4 of 4 tests, one of them the read fence's own,
  failing on the commit before). The read hook refuses a path part in the tools folder that is worked out as it runs; an
  install's restore point copies nothing of the tracker's folder, and going back leaves it; `factory tracker afresh` starts
  again for another account at the same address; a route or a folder named users is no home folder.
- 2026-12-29 K1, the twenty-second review: 4 findings, all real, each fixed (4 of 4 tests failing on the commit before). A
  `.env` value in backticks or `$'...'`, or with a comment close behind it, is looked for; a delivered document that reads as
  JSON arrives as it is, and one in parts is refused; a restore point leaves the tracker's folder out whole, whatever a pass
  writes there meanwhile; the checks on GitHub name the one class that needs the `mcp` package and run it once it is there.
  The reviews' tests are a file of their own (137 tests, 16.5 s, beside 42 in 11.7 s): one file had come to 34 s.
- 2026-12-29 K1, the twenty-third review: 2 findings, both real, each fixed (2 of 2 tests failing on the commit before). A
  document in a field named `text` is that field, not the answer around it; the vault's Glob is refused the tracker's folder
  by a pattern too, as every other agent's is.
- 2026-12-29 K1, the twenty-fourth review: 5 findings, all real, each fixed (5 of 5 tests, one of them the read fence's own,
  failing on the commit before; the first is a matter of the page: another account at the same address is changed to under a
  halt). A search's sentence that says the question back is no id; a `.env` value is looked for with its characters unescaped;
  the hook refuses the tracker's name put together with the tools folder's; going back to a release that does not close the
  folder names the key and says to revoke it. The test against the real library waits 90 s for it to load, and says so when it
  does not: beside a full machine it did not in 25.
- 2026-12-29 K1, the twenty-fifth review: 2 findings, both real, each fixed (3 of 3 tests, one of them the read fence's own,
  failing on the commit before). The hook follows a path to where it leads, and takes the bare word for the folder only
  where the text names the tools folder itself: a product's own `src/tracker`, or the word in a search of the kit, goes on.
  A secret file that cannot be read is named, and what it holds back is asked again; an encrypted file or an editor's holds
  nothing. A quick run of the commit three before (8f9b7395): 10,109 run, 10,106 passed, 3 skipped (the retired verdict
  template, the drain's python fallback, no python3.10).
- 2026-12-29 K1, the twenty-sixth review: 1 finding, real, fixed (its three commands refused on the commit before). The tools
  folder quoted in backticks, or before a pattern's `$`, is no path worked out as the command runs.
- 2026-12-29 K1, the twenty-seventh review: 1 finding, real, fixed (its test failing on the commit before). Going back a release
  names only a key as a key to revoke, and never the kit's own lock.
- 2026-12-29 K1, the twenty-eighth review: clear, at 5aae16d9. The full run is of the commit that ticks K1's box; its counts are
  on the pull request.
- 2026-12-29 K5: the MCP server only reads. Its four writing tools, its senders and `factory mailbox new` are gone, its one letter
  writer moved to `bin/`, its name is `<project> factory`. On the code before, its new tests: 12 run, 8 failures.
- 2026-12-29 K3: the owner's answers. `bin/owneranswers.py` lists what waits for him and writes his answer; the dashboard shows and
  sends it. On the code before: 17 run, 3 failures and 12 errors (the kit's); 11 run, 11 errors (the routes); 8 of 171 failed (the
  page's). Each passes now. The kit's pages say what changed, inside their caps.
- 2026-12-29 K3 and K5, the first review: 10 findings, all real, fixed (nine tests failing on the commit before: seven of the
  kit's, one of the routes, one of the page). A gap he answered closes as settled by him, its order says he answered it, and
  the vault's charter has it written in. No word of an answer is in the run log. A page of the server's `questions` or
  `unplanned` always moves on. The Board never redraws the answer he is writing. A reply to an old design session's mailbox is
  refused.
- 2026-12-29 K3 and K5, the second review: 5 findings, all real, fixed (five tests failing on the commit before). Questions that
  cannot be read are said to be. A gap raised to him again carries nothing of his first answer, on the page or the record, and the
  vault's order for an answered gap always says so. A gap his own change order closes is not asked of him.
- 2026-12-29 K3 and K5, the third review: 5 findings, all real, fixed (six tests failing on the commit before). The dashboard, Health,
  the owner's command and the server's `questions` leave out the same gaps; `questions` pages each of its lists; a refused answer
  leaves nothing behind for the next question, and an older read, back late, changes nothing.
- 2026-12-29 K3 and K5, the fourth review: 5 findings, all real, fixed (five tests failing on the commit before). Only the owner's own
  letters take a question off his list, signed as he signs; a refused second answer leaves no word in the run log; an agent made
  since the monitor's start can be replied to; the old settings file without its `senders` line serves no outside mailbox.
- 2026-12-29 K3: a quick run over what changed found `bin/answers.py` hiding the tests' own `answers.py` (17 tests failed): it is
  `bin/owneranswers.py`.
- 2026-12-29 K3 and K5, the fifth review: 4 findings, all real, fixed (four tests failing on the commit before). A broken character
  and an option typed by a slip are refused with nothing written; two open questions of one title are not guessed between; a repair
  to `bin/` names every service that runs its code.
- 2026-12-29 K3 and K5, the sixth review: 5 findings, all real, fixed (on the commit before, 3 tests, 1 page test and 3 fence checks
  fail). A gap that names nothing says which goals it holds; a blank field of a question note is blank; a dashboard on a copy
  takes no answers; no redraw under a press; the fence lets the vault reply once to a letter of the owner's that waits (3,239
  checks). The second quick run's log: 52 failures of the name clash (a stale file in the copy) and 2 real, both fixed: the protocol
  2 words over its cap, and `rulings` not among the modules `bin/board.py` may import inside a command.
- 2026-12-29 K3 and K5, the seventh review: 4 findings, all real, fixed. Of the fence's exception only the first reply to each of his
  letters is outside the day's count; an answer carries when its gap was raised, so words for the first raising are refused after
  a second; a letter's name in the mailbox's handled/ is taken, so an answer given again the same day is work again; a ruling or a
  change order of the owner's is never "finished" because it names a done task.
- 2026-12-29 K3 and K5, the eighth review: 3 findings, all real, fixed (3 tests and 1 fence check fail on the commit before). A letter
  is the owner's by its name and its `From:` both, wherever one takes a question off his list or earns a reply; his mailbox's own
  name counts in the "finished" test; the digest gained a sixth part, what waits to be confirmed, so a day with one sends it.
- 2026-12-29 K3 and K5, the ninth review: 4 findings, all real, fixed (2 tests, 1 page test and 1 fence check fail on the commit
  before). One reply to each of his letters whatever the day; words typed for a gap's first raising never
  fill the box of its second; the old settings file's server says which mailboxes it serves no more, and how to name the
  owner's; a question whose orders have all ended is asked no longer.
- 2026-12-29 K3 and K5, the tenth review: 1 finding, real, fixed (2 page tests fail on the commit before). With answering on the
  dashboard off, each card says how it is answered instead: the command for its kind, and for a note of the vault's that none does.
- 2026-12-29 K3 and K5, the eleventh review: 1 finding, real, fixed (2 page tests fail on the commit before). A send whose answer
  was lost says so, and the next read of the list says what became of it: it still waits and his words are kept, or it waits no more.
- 2026-12-29 K3 and K5, the twelfth review: 4 findings, all real, fixed (each with a test that fails on the commit before). A gap is "with
  the vault" only by a read made after it was raised; `list_projects` reads a changed factory.toml; his answer to a gap goes on in a
  pace hold; an answer on its way is found under the title a renaming gave its question.
- 2026-12-29 K3 and K5, the thirteenth review: 3 findings, all real, fixed (each with a test that fails on the commit before). A
  question's title is matched as written and as renamed; an answer pokes nobody while the usage gate is shut; a letter the disk had
  no room for leaves no half of itself.
- 2026-12-29 K3 and K5, the fourteenth review: 2 findings, both real, fixed (3 tests fail on the commit before). Each answer to a gap
  is an order of its own, by its time; a question note in `Questions/Later/` holds no goal.
- 2026-12-29 K3 and K5, the fifteenth review: 1 finding, real, fixed (1 page test fails on the commit before). An answer refused
  because its gap was raised again is told on the new card, with his words.
- 2026-12-29 K3 and K5, the sixteenth review: 2 findings, both real. Three rounds had found holes in the same note, so it is one rule
  now, `answerNote` in `monitor/static/work-logic.js`, tested read by read: his words are in it once the card holds them no more.
- 2026-12-29 K3 and K5, the seventeenth review: 1 finding, real, fixed (3 page tests fail on the commit before). "Answer it here" is said of
  a gap only when its card is on the page; else the row gives the command.
- 2026-12-29 K3 and K5, the eighteenth review: 1 finding, real, fixed (3 fence checks fail on the commit before). The fence refuses a
  letter to a folder that is no mailbox of the factory's: since v17.3 it had let one through for the design sessions' (3,243 checks).
- 2026-12-29 K3 and K5, the nineteenth review: 1 finding, real, fixed (2 tests fail on the commit before). What a waiting letter of his
  settles is read from its form alone: a change order's headers as the vault's command reads them, a ruling's lines outside its note.
- 2026-12-29 K3 and K5, the twentieth review: 1 finding, real, fixed (1 test fails on the commit before). The old settings file's server
  hides what a session's name or pattern matches, never the owner's mailbox nor everything for `*`, and names each folder it hides.
- 2026-12-29 K3 and K5, the twenty-first review: 2 findings, one cause, fixed (4 fence checks fail on the commit before). An Edit of a
  file that is not there makes it, and the fence now judges it so: the vault could sign a letter in its own mailbox with the
  owner's name that way, an older hole the answers now lean on (3,247 checks, 0 failed).
- 2026-12-29 K3 and K5, the twenty-second review: 2 findings, both real, fixed (4 fence checks and 1 test fail on the commit before). In
  the mail folder a new file is made by the Write tool alone, in place of round 21's reading of an Edit as a create, which had let one
  past the checks that read a Write; one unreadable question note hides no other (3,249 checks, 0 failed).
- 2026-12-29 K3 and K5, the twenty-third review: 1 finding, real, fixed (3 fence checks for it fail on the commit before). The refusal of
  round 22 covers the commands that make the file they change, too; the CHANGELOG says what a hook that reads text cannot see (3,252 checks, 0 failed).
- 2026-12-29 K3 and K5, the twenty-fourth review: 1 finding, real, fixed (1 page test fails on the commit before). "Needs you" drops a
  question the newer read of the answers no longer lists.
- 2026-12-29 K3 and K5, the twenty-fifth review: clear, at 13f65d67. What is left is the full run on the commit to merge.
- 2026-12-29 K2 and K4, the desk and a document delivered: `bin/desk.py`, `agents/desk/`, the type `desk`, `[desk]`, `tracker.owners`, the rule DESK
  in both hooks, `factory desk`, the delivery on the dashboard's Board, pages and settings. Tests first, on the code before: 55 of 55
  in `bin/tests` (no such module), 5 of 5 of the read hook's, 5 of 5 of the settings', the 17 fence checks and 1 page test fail there.
  After: 55, 5, 5 and 17 pass. The read hook's test found the desk's own four commands refused, as the scanner takes any command's
  words for possible files. Decided: OPEN Q43. Next: a quick run, the reviews, a full run, one real run.
- 2026-12-29 K3 and K5, the full run of abf11469 as an ordinary user, 4 workers: 10,629 run, 10,624 passed, 0 failed, 5 skipped (the
  retired verdict template; no real CLI; `/usr/bin/python3` found by its path; no Python 3.10; no Playwright). Pull request 83, on top of 81.
- 2026-12-29 K2 and K4, a real run against an invented tracker, the watcher in a process of its own, real tmux, a stand-in for the
  model that runs the desk's commands: a gap raised to the owner was up in 5 seconds in the desk's words, answered, and down 73 seconds later;
  his document reached the vault byte for byte at the next look; a stranger's was held, asked about, and declined; the vault's session
  was refused the owner's word on it. To be run again on the commit to merge.
- 2026-12-29 K2 and K4, the first review: 14 findings, all real, 13 fixed in the code, each with a test that fails on the commit before (18 of
  42 of the deliveries', 6 of 31 of the desk's), and one in the pages: the day's line goes out on a quiet day too, as the brief says.
  Among them: only the vault's own order, and one alone, is the owner's by a document; a yes lets in the text he was shown and no other
  (`factory desk accept d1 <mark>`); one document that cannot be read stops no other; a task opened again brings another text; another
  tracker's ids are not the old one's; the desk's words are of what it was shown.
- 2026-12-29 K2 and K4, a quick run of the first commit found 4 tests of the kit to bring up: the README's list without `help`, the fence
  group's recorded time, the types' windows, two subtractions named as no wait. (52 more failures were of the test folder: it held a file the
  tree has not had since round 24.)
- 2026-12-29 K2 and K4, the second review: 8 findings, all real, fixed; 9 tests fail on the commit before (8 of 50, 1 of 32). The worst: the board's
  lock and the desk's taken in two orders, which could stop the factory; and half an emoji in a document's title stopped every notice.
- 2026-12-29 K2 and K4, the third review: 6 findings, all real, fixed; 8 tests fail on the commit before (6 of 54, 2 of 34). A document whose
  poster is not named stopped every notice; one edited before the vault answered was closed with the edit unread; a dropped task was told as finished.
- 2026-12-29 K2 and K4, the fourth review: 7 findings, all real, fixed; 6 tests fail on the commit before (4 of 58, 1 of 35, 1 of 15). Most in one
  place, the close: a text that cannot be read again, or is gone, no longer keeps a task open, and a task off the list for one look keeps what is owed.
- 2026-12-29 K2 and K4, read again before the fifth review: 3 more, fixed, 3 of 60 tests fail on the commit before. A delivery stopped before its
  letter was there keeps its one package; a copy damaged after the owner's yes does not ask him again; a letter the vault filed with no word
  counts as "it has it", so its task is not left open. Now 35 desk, 60 deliveries, 15 answer routes, 86 of the pages' count: 0 failed.
- 2026-12-29 K2 and K4, a quick run of c401c9ae: 10,738 run, 10,733 passed, 0 failed, 5 skipped (the same five).
- 2026-12-30 K2 and K4, the fifth review: 7 findings, all real, fixed; 8 tests fail on the commit before (3 of 38, 4 of 64, 1 of 5). The desk's
  session is not lost by one look; a halt stops a pass between two documents; an apostrophe can be written; a document over or declined is
  known after a change of tracker; a name or a title that may not go out is left out; a line's news is not told twice; no dashboard named
  where none is served.
- 2026-12-30 K2 and K4, the sixth review: 5 findings, all real, fixed; 10 tests fail on the commit before (2 of 40, 7 of 66, 1 of 79). Decided:
  each text delivered has a name of its own, so a change order names the text it was written from. The vault's refusal reaches the owner with
  the task gone; the desk's words are taken for a thing the watcher has not seen; its session is recorded before it starts; two documents are
  two rows on the dashboard's list of change orders.
- 2026-12-30 K2 and K4, the seventh review: 3 findings, all real, fixed; 5 of 70 tests fail on the commit before. One document the tracker
  will not hand over or close holds up no other; a task that is the owner's to close still brings another text; the notice of a document sent
  back with its task gone stands until his next document, or a week.
- 2026-12-30 K2 and K4, the eighth review: 7 findings, all real, fixed; 7 tests fail on the commit before (3 of 42, 4 of 74). A line of the
  kit's own that changes files no second letter; the owner's yes outlives a stop half way and a look that did not list its task; one answer
  lost loses no edit; a delivered change order the spec refuses goes back to the owner (`method/change-orders.md`, 246 words more than v19.7
  in all); one with no Subject goes by its package's name; nobody asks the desk a question.
- 2026-12-30 K2 and K4, the ninth review: 4 findings, all real, fixed; 4 tests fail on the commit before (1 of 43, 3 of 77). The vault's
  refusal reaches the owner after a change of tracker too; a kit line that changes while a post is unanswered loses no notice; each change to
  a document held is told with its new mark, which `factory desk jobs` prints; one trouble told in other words is one notice.
- 2026-12-30 K4, 510 random orders of events (edits, a task closed and opened, answers lost, halts, a change of tracker, the vault's and the
  owner's words), a script outside the kit: one fault, fixed, 1 test of 78 fails on the commit before: a task opened again between two looks
  brings another text too. Afterwards none in 180 more.
- 2026-12-30 K2 and K4, a quick run of 11d39021: 10,774 run, 10,768 passed, 1 failed, 5 skipped (the same five). The one: a week's wait was
  not on the list of clocks that go on in a halt; listed, with why.
- 2026-12-30 K2 and K4, the tenth review: 4 findings, all real, fixed; 16 tests fail on the commit before (2 of 45, 14 of 81, most for want of the
  record's new `mark`). One document answered "busy" holds up no other; a held document's mark is random, so no other text can be made for
  a yes; a task given to another agent is not told as finished again; two of the vault's questions of one title are two notices. 330 more
  random orders of events: one flagged, and it was a notice mailed as it should be.
- 2026-12-30 K2 and K4, the eleventh review: 5 findings, all real, fixed; 6 tests fail on the commit before (5 of 49, 1 of 82). In the line of
  progress: what was sent back and finished again is told again, a task begun and held is under way, one set aside is not next. A text cut
  says so, and the vault's words on a document it sends back are taken only whole (1,000 characters). A desk's session whose table was taken
  out is stopped.
- 2026-12-30 K2 and K4, the twelfth review: 7 findings, all real, fixed; 7 tests fail on the commit before (1 of 50, 6 of 88). A name like the
  owner's is not his; a text sent back once is sent back wherever it is posted; a busy notice holds up no document; a close goes on being
  tried; a delivery stopped half way and a change of tracker make one letter; one source that cannot be read silences no other; a yes names
  its text. 180 more random orders of events: none.
- 2026-12-30 K1: `v2-dev` at 77436b38 (part 1 whole) merged in: conflicts in the CHANGELOG (the tracker's section now stands under v2.0.0),
  the config's checks (both kept), the fence's count (3,358), the pages' digests and words, and the recorded times.
- 2026-12-30 K3 and K5: K1's branch as it is now, `v2-dev` at 77436b38 in it, merged in: the same files' records and lists, both sides kept
  (the fence's count is 3,378), and `bin/mailclosed.py`, where each side had added to one place. `method/board.md` was 2 words over its cap with both, and lost 3.
- 2026-12-30 K2 and K4: the board's branch as it is now, `v2-dev` at 77436b38 in it, merged in: both sides kept (the fence's count is 3,395);
  the README lost words to stay under its 1,200.
- 2026-12-30 K2 and K4, the thirteenth review: 2 findings, both real and fixed, each with a test that fails on the code before (2 of 2).
  One source of waiting items that cannot be read no longer stops the desk from wording the rest: `factory desk jobs` says which one
  it could not read. A secret file that cannot be read just now no longer changes a notice's words, so the notice stays up.
  Desk 51, deliveries 89, answer routes 15, all passed.
- 2026-12-30 K2 and K4, the fourteenth review: 3 findings, all real and fixed, each with a test that fails on the code before (3 of 3).
  No session is started for what cannot be read just now; a desk whose table gets a new name has its old session ended; the run log
  keeps of a `factory desk` command only its name, options and what reads as an ID, with no free text even from a refused one.
  Desk 54, deliveries 89, answer routes 15, all passed.
- 2026-12-30 K3 and K5: `v2-dev` with PR 81 in it taken in; the review of the merge before it found nothing important. GitHub's
  quick check was red on a skip it did not know: the one test that asks the real `mcp` package for the server's name. CI now runs
  it in the step that has the package, and a kit test holds that for every such test (2 of its 2 cases failed before).
- 2026-12-30 K2 and K4, the fifteenth review: 7 findings, all real and fixed. A text the vault sent back goes back with the same
  words on every task that brings it, one still open, one closed or one of a tracker started afresh (3 of the 7, one rule now); the
  owner's yes outlives a tracker started afresh; a held document whose title or poster changed is asked about again; a long text or
  title is read for secrets whole before it is cut; a goal named anew keeps its notice; `desk.settle_minutes` is 0 to 60 on its page.
  6 new tests and 2 changed, each failing on the code before. Desk 56, deliveries 93, answer routes 15, all passed.
- 2026-12-30 K2 and K4, the sixteenth review: 4 findings, all real and fixed. A question of the vault's keeps its notice when a goal
  takes it from `Later/`; a text sent back once goes back when it comes as an edit too; the fence gives the desk no tool but Bash,
  whatever servers its session has; a letter that a way back took out of the vault's mailbox unread is delivered again. 2 new tests
  and 1 longer, each failing on the code before, and 5 checks of the fence (3,400). Desk 56, deliveries 95, all passed, and 270
  invented orders of events outside the kit, with a text posted twice and a letter taken out among them, found nothing.
- 2026-12-30 K2 and K4, the seventeenth review: 4 findings, all real and fixed. A question's name is quoted in the command the desk is
  given, whatever its title; what is raised as a session ends does not wait 15 minutes for the next; the charter says which words
  after "factory" the managed refusal takes for the owner's command; going back to a release from before the tracker names the
  delivery record as no key, and the documents on a line of their own. 5 new tests and 1 longer. Desk 59, deliveries 95, tracker
  reviews 144, read hook's desk 6, the fence's desk group 22, all passed.
- 2026-12-30 K2 and K4, the eighteenth review: 4 findings, all real and fixed. A fault while the line of progress is worked out no
  longer keeps the notices back; the MCP server serves nothing of a factory's tracker folder, by any file root; the vault's word on
  a document is taken after its letter was filed too, until the task is closed; a refused `factory desk` command leaves none of its
  words in the run log (the test that looked there read the wrong files, and reads the right ones now). 3 new tests and 1 longer, each
  failing on the code before. Desk 60, deliveries 96, the MCP server's 117, all passed.
- 2026-12-30 K2 and K4, the nineteenth review: 3 findings, all real and fixed. The read hook reads the desk's command one character
  at a time, as a shell does, and refuses a comment, so no quote in one hides a variable or a file name pattern; the vault's reason
  for sending a document back stands when its task is closed after the notice went up; the MCP server knows a tracker's folder by
  what is in it too, where a project of the old settings file names no factory. 2 new tests and 1 longer, each failing on the
  code before. Desk 60, deliveries 97, the MCP server's 117, the read hook's 100, all passed.
- 2026-12-30 K2 and K4, the twentieth review: 2 findings, both real and fixed. The kit's own line, written by a tracker into the text of
  the task it is about, is no edit of the document, so nothing is delivered again for it; a long text is read whole for secrets
  only where the kit's own cut of it goes out, the desk's words stand for themselves, and no word is cut in two. 2 new tests and 1
  longer, each failing on the code before. Desk 61, deliveries 98, all passed; 135 invented orders of events found nothing.
- 2026-12-30 K2 and K4, the twenty-first review: 3 findings, all real and fixed. A letter with the vault is followed whatever became of
  its task, and one taken out is delivered again at once; a held document's notice never says "posted by you" and says the name
  is none of the owner's; every line the kit put on a task counts as its own, not the last alone. 3 new tests, each failing on
  the code before. Desk 61, deliveries 101, all passed; 135 more invented orders of events found nothing.
- 2026-12-30 K2 and K4, the twenty-second review: 2 findings, both real and fixed. A question that takes the name of one just settled
  no longer leaves a card behind on the tracker; the desk's session refuses messages of other sessions. 1 new test and 1 longer,
  each failing on the code before. Desk 62, deliveries 101, the signed pages' 84, the agents' 66 (1 skipped), all passed.
- 2026-12-30 K2 and K4, the twenty-third review: 5 findings, all real and fixed. A text is known by what it says without any line of the
  kit's in it, so a refusal written into it twice is no edit, nor a new document after `factory tracker afresh`; the tries to read a
  text and to close its task are counted apart, so an edit is seen; a notice that never comes down keeps no document back,
  whatever the tracker answers; a title left out of a notice stays out while a secret file cannot be read. 4 new tests, each
  failing on the code before. Desk 62, deliveries 105, tracker 186, answers 45, all passed; 360 more invented orders of events,
  a tracker that writes into the text among them, found nothing.
- 2026-12-30 K2 and K4, the twenty-fourth review: 4 findings, all real and fixed. A tracker's record that was removed has every notice
  again; a desk's pass that fails is on Health, red, until one runs through; the vault's name and the document's in code marks are
  read as the kit's other readers take them; the MCP server serves a project's own folder named `tracker`. 3 new tests and 1
  longer, each failing on the code before. Desk 64, deliveries 105, the MCP server's 118, tracker 186, all passed.
- 2026-12-30 K2 and K4, the twenty-fifth review: 3 findings, all real and fixed. A line of progress is not replaced while it is
  being posted, so what it told is in the next one if it fails; the owner's no to another's document is none to the same text
  of his own; a delivery is forgotten 30 days after it was over, not after its task was last listed. 4 new tests and 1 changed,
  each failing on the code before. Desk 65, deliveries 107, the MCP server's 118, tracker 187, all passed.
- 2026-12-30 K2 and K4, the twenty-sixth review: 4 findings, all real and fixed. A document whose kept copy is gone is fetched again
  though a line of the kit's is in it; the list of wall-clock readings names the two new ones (its test was red at the last commit);
  a line on its way is waited for as long as the tracker's own timeout and five minutes; a document delivered again has a name not
  used before, so the loop makes an order for it. 1 new test and 2 longer, each failing on the code before, and the list's own.
  Desk 65, deliveries 108, the MCP server's 118, tracker 187, halt clocks 16, all passed.
- 2026-12-30 K2 and K4, the twenty-seventh review: 3 findings, all real and fixed. A document sent back settles no gap once its task
  has left the tracker either; a long question's cut text and its whole text are each read for secrets and data alone, not joined;
  a document taken out of the vault's mailbox unread is sent again though its task is gone, or the owner is told where the kit's
  copy is gone too. 2 new tests and 1 longer, each failing on the code before. Desk 66, deliveries 109, the MCP server's 118,
  tracker 187, halt clocks 16, all passed.
- 2026-12-30 K2 and K4: a quick run of everything that changed, on the twenty-sixth review's commit c9f6f395: passed, 533 test files,
  5 skipped by name (the retired template, the real CLI, the drain's python, python 3.10, playwright).
- 2026-12-30 K2 and K4, the twenty-eighth review: 4 findings, all real and fixed. A document the spec was changed from is not sent
  back; `took` takes only an order written from that document, and the one applied where one was, and names that one by itself; a
  long question held for a secret past its cut goes up once that is out; the watcher reads the clock and the halt again after the
  desk's start. Decided: an order not applied yet may be named, for the vault's word is that it has the document. 3 new tests, each
  failing on the code before. Desk 67, deliveries 110, the MCP server's 118, tracker 187, the watcher's 24 and the usage check's 62,
  halt clocks 16, all passed.
- 2026-12-30 K2 and K4, the twenty-ninth review: 2 findings, both real and fixed. The vault's words on a document it sent back reach
  the owner by letter where the tracker brings no documents any more; a program of the owner's in the desk's session is left alone.
  2 new tests, each failing on the code before. Desk 68, deliveries 111, the MCP server's 118, tracker 187, the watcher's 24, the
  usage check's 62, halt clocks 16, all passed.
- 2026-12-30 K2 and K4, the thirtieth review: 2 findings, both real and fixed. The kit's lines on a task are known for as long as the
  task is, so a document sent back is not delivered again after a month; a task whose text holds the kit's lines alone holds no
  document. 1 new test and 1 longer, each failing on the code before. Desk 68, deliveries 112, the MCP server's 118, tracker 187,
  the watcher's 24, the usage check's 62, halt clocks 16, all passed.
- 2026-12-30 K2 and K4, the thirty-first review: 3 findings, all real and fixed. The kit's own notices in a wide list of deliveries
  are no documents; a goal or a task named anew in a question makes no new question, and no second letter; while the gate is shut the
  kit's words go out once a thing has settled, as the pages say. 4 new tests and 1 changed, each failing on the code before but the
  one that keeps a desk that is up its words. Desk 71, deliveries 113, the MCP server's 118, tracker 187, the watcher's 24, the usage
  check's 62, halt clocks 16, all passed.
- 2026-12-30 K2 and K4, the thirty-second review: 3 findings, all real, all in the spot the last round added, so one simpler rule took
  its place: every post of the kit's leaves a line in `tracker/ours.jsonl` before it is sent (its reference, digests of its title and
  its words, then its id), kept for good, and whatever in a list of deliveries is one of these is no document: however old, after
  `afresh`, and a line of progress too. 1 new test of four cases, each failing on the code before. Desk 71, deliveries 114, the MCP
  server's 118, tracker 187, the way back's 20, halt clocks 16, all passed.
- 2026-12-30 K2 and K4, the thirty-third review: 3 findings, all real and fixed. A document of the owner's that quotes a line of
  progress is a document; a change order the vault wrote from a delivered one is never filed unread as about a done task; a run
  request that a standing approval or an open rerun window lets run is no notice. 2 new tests and 1 longer, each failing on the code
  before. Desk 72, deliveries 115, answers 45, tracker 187, standing 39, rerun 13, closed mail 13, halt clocks 16, all passed.
- 2026-12-30 K2 and K4, the thirty-fourth review: 1 finding, real and fixed. The desk's session, which is never typed to, is not
  counted among those the alarm of silent agents weighs. 1 new test, failing on the code before. Desk 73, deliveries 115, the
  watcher's 47, halt clocks 16, all passed.
- 2026-12-30 K2 and K4, the thirty-fifth review: 3 findings, all real and fixed. Words with half a character are refused, and what is
  wrong with one notice keeps no other back; a delivered text that cannot be read again leaves its task open and he is told (it was
  closed before: his edit could be lost); a title makes no line of its own in a letter, whatever a reader takes for one. 3 new tests
  and 1 changed, each failing on the code before. Desk 73, deliveries 118, answers 45, the MCP server's 118, tracker 187, halt
  clocks 16, all passed.
- 2026-12-30 K2 and K4, the thirty-sixth review: 1 finding, real and fixed. A post of the kit's own that could not be read at first is
  still known for one once it is. 1 test with one more case, failing on the code before. Deliveries 118, all passed.
- 2026-12-30 K2 and K4: a second quick run of everything that changed, on the thirty-fourth review's commit: passed.
- 2026-12-30 K2 and K4, the thirty-seventh review: 1 finding, real and fixed. A run request with his approval that is held behind one
  denied, withdrawn or failed is told to him: nothing else moves it. 1 test longer, failing on the code before. Desk 73, the run
  requests' own files 65, fleetruns 70 of which one, the interrupt's, fails when started by hand with signals
  ignored and passes in `run_tests.py`.
- 2026-12-30 K2 and K4, the thirty-eighth review: 2 findings, both real and fixed. A `[tracker.refuse]` tool that carries none of the
  vault's words is no saying of them: a notice does; a text that cannot be read again is told once, however the tracker's error reads
  each time. 2 new tests, each failing on the code before. Deliveries 120, all passed.
- 2026-12-30 K2 and K4, the thirty-ninth review: 3 findings, all real and fixed. A letter that is in the vault's mailbox takes the
  vault's word though the pass was stopped before it wrote so; a document the vault took is remembered until an order from it is
  applied, however long that takes; a vault or mail folder named anew in factory.toml waits for the monitor's next start, so an
  answer goes where the question was read. 2 new tests and 1 longer, each failing on the code before. Desk 73, deliveries 121, the
  monitor's answer routes 16, halt clocks 16, all passed.
- 2026-12-30 K2 and K4, the fortieth review: 2 findings, both real and fixed. What the kit posted is known in a list of deliveries by
  its id and its title together, so a document whose task has the number of an old notice arrives; after `factory tracker afresh` a
  task takes a delivery the vault has only when it is the owner's or was posted by the same person, its own before any other. 3 new
  tests, each failing on the code before. Desk 73, deliveries 124, tracker 187, answers 45, halt clocks 16, all passed.
- 2026-12-30 K2 and K4, the forty-first review: 1 finding, real and fixed. Whether a document is the owner's is judged once, from the
  tracker's name as it came, and kept: a name with a space more took the owner's delivery after `factory tracker afresh`. The test of
  the round before now has three names, failing on the code before with one of them. Desk 73, deliveries 124, tracker 187, answers
  45, MCP 118, halt clocks 16, all passed.
- 2026-12-30 K2 and K4, the forty-second review: 2 findings, both real and fixed. What the kit posted is known by every text the
  settings had it fill in, so a notice whose title has words of its own round it is no document; and what was posted is written down
  before a post counts as sent, so a disk that is full loses no line of progress. 1 new test and 4 new cases in two others, each
  failing on the code before. Desk 73, deliveries 124, tracker 188, answers 45, MCP 118, halt clocks 16, all passed.
- 2026-12-30 K2 and K4, the forty-third review: clear, at ffc11dd1.
- 2026-12-30 K2 and K4, the real run again, at ffc11dd1, as on 2026-12-29: the gap raised to the owner was up in 5 seconds in the desk's
  words and down 73 seconds after his answer; his document reached the vault byte for byte, and its task closed once the vault said it
  had it; a stranger's was held and asked about, an agent's yes and a wrong mark were refused, and the owner's no took the notice down.
  Three test files' times recorded again. What is left is the full run on this commit; its counts are in the pull request.
- 2026-12-31 K3 and K5, `v2-dev` with part 2 (PRs 79 and 85) taken in on PR 83: seven files in conflict, both sides kept in each.
  `mailbox new` and `env-promote` are both gone, `versions` is there; the fence makes 3,792 checks (3,772 and this branch's 20);
  `method/board.md` is at 1,999 words. The kit's suite found 1 page test and 1 word count to bring up; the fence, the answers,
  the tracker and the halt clocks pass.
- 2026-12-31 K2 and K4, PR 83 with `v2-dev`'s part 2 in it taken in: six files in conflict, both sides kept in each. The fence makes
  3,814 checks (3,792 and this branch's 22). Two tests wrote the settings anew from a file that now ends with its spaces, and wrote
  those twice; they build it from what they set. Desk 73, deliveries 124, halt clocks 16, all passed.
- 2026-12-31 K2 and K4, the review of that merge: 1 finding, real and fixed. The desk's charter names `versions` too among the words
  never to write straight after "factory": part 2's fence takes it for the owner's command, in quoted text as well. Its test asks the
  fence now, and fails on the charter before. A scan of all 42 other commands' names found no other.
- 2026-12-31 K2 and K4, the second review of that merge: 1 finding, real and fixed. Part 2 made the search for files of secrets a walk
  through every agent's folder, and the desk made it twice for each delivery it remembers, at every turn: it is one walk a look now, and
  none where no document waits to be told of (`outgoing.one_look`). 1 new test, failing on the code before (8 walks for none told, 14
  for three). Desk 73, deliveries 125, tracker 195, all passed. PR 83's full run at 541911fb: 11,578 run, 11,573 passed, 0 failed, 5
  skipped by name, as before.
- 2026-12-31 K2 and K4, the third review of that merge: 2 findings, both real and fixed. A delivery's title and poster are judged once
  before there is anything to tell of it, so a secret file that cannot be read later takes no title out of a notice; and a library
  new to the project is in the next line of progress, with who asked and why, as part 2's brief says (its record had no reader).
  3 new tests, each failing on the code before. Desk 75, deliveries 126, halt clocks 16, all passed.
- 2026-12-31 K2 and K4, the fourth review of that merge: 3 findings, all real, all in the libraries of the round before, so one rule took
  their place: the kit adds each new library to the line itself, whole and none left out, as it adds the figures, whoever wrote the
  words. A reason is no longer cut, so it is read for secrets whole. 1 new test: its case of seven libraries fails on the code before,
  its case of a secret passes there, as those words named no library. Desk 76, deliveries 126, versions' change 18, all passed.
- 2026-12-31 K2 and K4, the fifth review of that merge: 1 finding, real and fixed. A library's version is written with a v in the line, as
  a bare one of four parts reads as a host's address and kept the whole line off the tracker. 1 test with such versions, failing on
  the code before. Desk 76, all passed.
- 2026-12-31 K2 and K4, the sixth review of that merge: clear. What is left is the full run on this commit; its counts are in the pull
  request.
