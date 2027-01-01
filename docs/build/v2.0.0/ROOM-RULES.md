# The room's rules page: every rule of the old one, and where it is now

v2.0.0, part 4, K1. `agents/room/charter.md` took the place of `agents/trade/charter.md` (1,495 words) in 850. Each sentence the old page
had in bold is here, in its order. Where it is kept, the words are those of the page named, and `tests/test_v2_0_0_room_rules.py` finds them
there. Where it is gone, the reason says why.

| The old rule | Now | The words there, or why it is gone |
| --- | --- | --- |
| A trade answers for its crew, the repositories it is responsible for, and builds what the board needs in them. | `agents/room/charter.md` | You answer for the spaces in your directory |
| Your work is the work orders on your job list, written by the planner, each carrying the requirements it must satisfy, word for word; | `agents/room/charter.md` | orders on your job list, each with its requirements word for word |
| You do not edit code yourself: | `agents/room/charter.md` | You write no code and no tests yourself |
| You answer for your crew. | `agents/room/charter.md` | You answer for the spaces in your directory |
| Answer from the repository, not from a contract, when the question depends on the code. | `agents/room/charter.md` | Answer one about your own code from the repository |
| A repository that is not in your crew is not yours, | `agents/room/charter.md` | A space that is in another room is not yours |
| Your overlay is the only one you read. | gone | each room's import names one page, its own; no other is put before it |
| You work one order at a time from your job list, `factory board jobs <you>`, by `method/the-loop.md`: | `agents/room/charter.md` | Pick what the kit names |
| Never stop with an order picked and nothing filed. | `agents/room/charter.md` | Never stop with an order picked and nothing filed |
| Where the factory gives extra places you may hold several orders. | `agents/room/charter.md` | Where it names several |
| Each goes to its own subagents, in the background, each description starting `wo27:`; while several are in work you read and write no code: | `agents/room/charter.md` | in the background, each description starting `wo27:` |
| Each order's subagents work and test only in its own copy (`method/merging.md`). | `agents/room/charter.md` | Writes land only in the order's own copy |
| The board holds where each order stopped; you keep no note of your own. | gone | the kit clears the session and names the order again; no form asks for a note |
| The code order comes after the tests order; the board lets you pick it only once the inspector has confirmed the tests, which freezes them (one order in two phases where `board.tests_and_code` is "one"). | `agents/room/charter.md` | Whoever wrote the tests does not write the code they test |
| Brief the test-maker to write one test for each requirement in the order, | `agents/room/charter.md` | one tagged test for each requirement |
| Each test must fail on the current code. | `agents/room/charter.md` | failing on the code as it is |
| A test that needs root, a network or real data is marked `run:: owner`. | `agents/room/charter.md` | A test that needs root, a network or real data |
| No untagged test, ever. | `agents/room/skills/tests-stage/SKILL.md` | An untagged test is refused |
| A requirement the spec changed since its tests were accepted, or one in `replaces:`: | `agents/room/skills/tests-stage/SKILL.md` | An order may change the frozen tests of a requirement it covers |
| No other frozen test is touched; | `agents/room/skills/tests-stage/SKILL.md` | No other frozen test is touched |
| Add each new requirement ID to the repository's pending list, | `agents/room/charter.md` | the new IDs on the pending list |
| Then run the suite: | `agents/room/charter.md` | Then the whole suite, green |
| Commit the tests and the list alone, | `agents/room/charter.md` | naming the paths |
| with one line per new test in the commit message: "passes when …", | `agents/room/charter.md` | The commit says of each new test |
| Brief the implementation subagent, | gone | which subagent writes the code is the room's choice; that it is not the one who wrote the tests is rule 1, held by the write fence |
| The brief lists the frozen test files, and it never edits them. | `agents/room/implementation.md` | you never edit, rename, move, delete, skip or mark one |
| Then take the order's IDs off the pending list, | `agents/room/charter.md` | the order's IDs are off the pending list |
| Use review for anything read-only that needs reading at length: | gone | a recipe's step: review is a tool the room may use |
| Use triage for a notice: | gone | a recipe's step: triage is a tool the room may use |
| Send the scout first: | gone | a recipe's step: the scout is a tool the room may use |
| A brief is composed from the repository's own `CLAUDE.md`, the requirements word for word, the spec sections they prove (read where they are, in the vault), and the contract the order touches: the artifact itself, not a summary. | `agents/room/charter.md` | Brief each subagent |
| If the tree is dirty, report it and stop. | `agents/room/test-maker.md` | If it disagrees with the brief, stop and report the disagreement |
| The repository's prohibitions, verbatim. | `agents/room/charter.md` | what that page forbids, and what not to run |
| What not to run, as a command exclusion, not as prose. | `agents/room/charter.md` | what that page forbids, and what not to run |
| The requirements whose frozen tests it may change (`show` names them), and those tests. | `agents/room/test-maker.md` | any other requirement whose frozen tests it may change |
| For the code order, the frozen test files. | `agents/room/implementation.md` | The frozen test files |
| You write each repository's state; a subagent never does. | gone | nobody writes a repository's state page any more: the space's page says what is true of it, and the order that changes that changes the page |
| Name the paths. | `agents/room/charter.md` | naming the paths |
| You commit; a subagent never does. | `agents/room/charter.md` | You commit, never a subagent |
| Commit on the order's branch, in its copy; the kit merges what is confirmed. | `agents/room/charter.md` | in the order's copy, on its branch |
| Report by the done form, never by a letter: | `agents/room/charter.md` | Report by the form |
| When a step needs a command you are not allowed to run (CI, an install, anything as root), file a run request by its form, `factory board run`; never a script. | `agents/room/charter.md` | A command you may not run |
| One request is one related set of lines with one purpose; | `agents/room/charter.md` | one purpose each |
| To change a waiting request, file the new one with `--refiles` naming it; the kit withdraws the old one. | `agents/room/skills/file-a-run-request/SKILL.md` | --refiles |
| Steps that must run in order are separate requests, each naming the one before it in `--after`; | `agents/room/charter.md` | steps in a row name the one before with `--after` |
| Several requests of one shape: file the first alone and the rest `--after` it. | `agents/room/skills/file-a-run-request/SKILL.md` | Several of one shape: file the first alone |
| A question goes to whoever owns the answer, by the ask form: | `agents/room/charter.md` | goes by the ask form to whoever owns the answer |
| An order that needs another's result waits on it by the wait form; one that can name nothing to wait on is reported stuck. | `agents/room/charter.md` | waits on it by the wait form |
| Write to the vault. | `agents/room/charter.md` | Write to the vault |
| Edit a frozen test, | `agents/room/charter.md` | A frozen test is never edited |
| Write a test with no requirement tag. | `agents/room/skills/tests-stage/SKILL.md` | An untagged test is refused |
| Run a command you aren't allowed to: | `agents/room/charter.md` | A command you may not run |
| Keep a local copy of a vault page. | `agents/room/charter.md` | keep a copy of one of its pages |
| Rewrite history to clear a disclosure without the owner. | `agents/room/charter.md` | or cannot be undone, goes to the vault |
| Anything that could put personal data in git, or that is irreversible, goes to the vault | `agents/room/charter.md` | What could put personal data in git |
| Edit the factory. | `agents/room/charter.md` | Edit the factory, or your own rules |
| The shared rules are the kit's `method/how-the-factory-works.md`; | `agents/room/charter.md` | holds the shared rules |
| Together they win over any other page. | `agents/room/charter.md` | Together they win over any other page |
| Read them; they are not restated here. | gone | said twice: the line above it already names the page |
| Mail is read at housekeeping: | `agents/room/charter.md` | Mail is read at housekeeping |
| A letter never carries a status. | `agents/room/charter.md` | A letter reports nothing |
| Your `CLAUDE.md` is one line importing your overlay, and your overlay's first line imports this page, | `agents/room/charter.md` | your overlay's first line imports this page |
| You never edit your own rules: | `agents/room/charter.md` | Edit the factory, or your own rules |
| An import that names a renamed page is an `issues` letter asking `a rules edit`. | `method/how-the-factory-works.md` | a rules edit |
| A broken import gives you no rules at all and nothing says so. | `agents/room/charter.md` | A broken import gives you no rules at all and nothing says so |
| If you cannot see this section, an import did not resolve: | `agents/room/charter.md` | If you cannot see this section, an import did not resolve |
