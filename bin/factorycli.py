"""factorycli.py -- `factory <command>`: the one command install.sh puts on the owner's PATH. Standard library only.

Each command is one of the kit's own, by its old name in bin/; the old names keep working as aliases until a factory is
converted. Before running any command but `init`, `factory` finds the factory's settings when $FACTORY_TOML is not set:
the folder it is run in, or the nearest parent, that holds a factory.toml or a subfolder whose factory.toml names that
folder as its root (fleetagent.find_factory). Found nowhere, the command reads factory.toml beside the kit, as before.
"""
import os
import sys

BIN = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, BIN)

# command -> (the script in bin/ that does it, the arguments it is given first)
SCRIPTS = {
    "up": ("factory-up", ["up"]),
    "down": ("factory-up", ["down"]),
    "restart": ("factory-up", ["restart"]),
    "status": ("factory-up", ["status"]),
    "envs": ("factory-up", ["envs"]),
    "attach": ("factory-up", ["attach"]),
    "apply": ("fleet-apply", []),
    "verify": ("fleet-apply", ["kit", "verify"]),
    "repo-new": ("fleet-repo-new", []),
}

# every command `factory` knows; `init` and `help` are answered before a factory is looked for
COMMANDS = ("init", "help") + tuple(SCRIPTS) + ("new", "retire", "runs", "run", "deny", "check", "trial", "monitor",
                                               "fresh", "watch", "mail", "table", "window", "order", "floor", "here",
                                               "poke", "standing", "mcp", "board", "ledger", "spec",
                                               "housekeep", "rehearsal", "probe", "halt", "resume", "repair", "usage", "versions", "copy", "push",
                                               "tracker", "desk", "put-together", "step")

USAGE = """usage: factory <command> [arguments]

  init [--yes] [--dry-run]          ask the setup questions, then write factory.toml and every agent's files
  put-together <plan.toml> [--yes] [--dry-run] | put-together --example
                                    a whole factory from one plan file (v2.0.0): what needs root, a key or your shell, then
                                    the millwright does the rest step by step; run again, it goes on where it stopped
  step [next | <name>]              the millwright's: that list, its next step, or one step again; the kit does each
  new room [name] [--dir D] [--apply]
                                    add a room, of one repository or several (directory: here; name: the
                                    directory's); a dry run unless --apply
  retire <name> [--apply]           retire one; nothing is deleted
  up | down | restart | status | envs | attach [agent...]
                                    the agents' tmux sessions
  apply kit vN.N.N [--downgrade] | apply kit forget | apply <repo>
                                    install a kit release (every release since this factory's, in order; the way
                                    back it names undoes it, until `apply kit forget` once verify has passed), or
                                    one repository's cron block or units
  trial <agent>[.<subagent>] <model> <days>  |  trial end <agent>[.<subagent>] keep|revert
                                    switch one model for a fixed time, asking first; the next up, restart or status
                                    after its end reverts it (factory.toml is never edited)
  apply settings [--yes]            bring every agent's settings into line with factory.toml: each diff shown,
                                    asked first; a hand edit factory.toml does not explain is never overwritten
  verify                            read a kit release back and close its update window; report every agent
                                    whose settings differ from what factory.toml gives, as a diff
  repo-new <room> <name> ...        a new space: its repository and its [spaces.<name>]
  push [show] | push setup | push key   what goes to each space's remote; the helper that pushes, by sudo; its key
  versions [show] | versions back   every library's one version and each room's environment; back: the set before this
                                    one in use again. A change is an order: factory board add version
  copy <order> | copy test <order> [arguments] | copy submodules <order>
                                    an order's own copy of its space; its space's tests there
  runs [--list]                     the console: the run requests waiting, driven with the arrow keys
                                    (--list prints them, numbered; off a terminal, runs prints them)
  run <number|id> [--chain]  |  run --batch <name>
                                    show one exactly as it will run, ask, run it, mail the result; <id> may be
                                    any part of an id that names one request; --chain: it and what runs after it
                                    in one go; --batch: every request of one batch, in run order
  deny <id> "<reason>"              refuse one; the sender gets the reason
  check vault [path ...] [--json]   check the vault, or those notes, against method/spec-system.md; read-only
  check vault --provisional         the provisional decisions each design session is to confirm; read-only
  check citations [--json]          the vault's citations in every crew repository's tracked files; read-only
  check reach                       what in a room's environment, tests, programs and links leads to a closed path or to
                                    another factory of the machine, and what cannot be proved; read-only
  check start                       one page before the start: what came in, what is not proven, what stayed, what disagrees,
                                    what is red, and what is the owner's to do; read-only
  table make <page>#^<id> --into <package folder> | table install <file> <destination> | table check <file>
                                    a marked spec table as a generated file: made into an unsent package, installed
                                    byte for byte, checked against the spec (method/generated-files.md)
  check [mail]                      the mail folder's folders nobody owns, and old names still holding letters
  watch [--once [--dry-run]]        the owner-side loop, every 2 minutes in this order: the runs pass (the run
                                    queue kept, the unasked runs, the owner's notice), the floor pass (goals and
                                    tasks opened, overturned decisions, the worked-out states and notes written; the
                                    planner started for its job), the loop (each agent's list: an order to pick, a
                                    verdict told, a session cleared at its order's end, a stopped agent found), the
                                    mail pass and the morning pass; `factory up` starts it in its own tmux session
  fresh --once [--dry-run] | --watch
                                    each agent, and why none is restarted: the kit clears an agent that works orders
                                    at each order's end and starts the planner for each job (--watch: the same loop
                                    as `factory watch`)
  mcp settings [--from <file>]      the [mcp] table to paste, from the old mailroom.json; writes nothing
  order new <task> <room> | order place <number> <stage> | order withdraw <number> | floor move <number> <stage>
                                    the work-order numbers and stages of a board not converted yet (v19.1); on a
                                    converted board an order is `factory board add order`, `withdraw` and `free`
  board <command> ...               the board's record: jobs <agent>, show <id>; one command a change, run by
                                    the agent type board.may names (factory board, with no command, lists them)
  standing candidates | approve <C-n> [...] | list | suspend|resume|remove <name> | add <name> <blank> <value>
                                    standing approvals: the shapes you approved that ran clean, offered; one you approve
                                    runs by template, unasked, at the watcher's pass (runs.standing)
  here [minutes] | here --end        the owner is at the console: every agent with work in flight is told once to file
                                    now what it will need him for (runs.here_minutes); a second call extends, --end closes
  poke <agent>                      one agent gets the kit's line to read its mailbox; once a minute; asks if the gate is shut
  repair file|read|report|tell|restart|show|status|scout|undo|again ...
                                    v2.0.0: the millwright files a repair of the installed kit, or asks for a restart of
                                    what is down, and the kit does it within its limits; status shows all of it; scout,
                                    undo and again are the owner's
  window check                      the millwright's read-back of the open update window: every listed change, ok
                                    or FAIL with whose fix it is; changes nothing (verify stays the owner's)
  mail sweep [--apply] [--days N] | mail sweep --old-names [--apply]
                                    file the letters at each mailbox's top about a closed task, and notices older
                                    than N days (7), into its handled/; --old-names: deliver what sits in an old
                                    name's folder; a dry run unless --apply; never the owner's mailbox, issues, an
                                    open task's letter or a package folder
  monitor devices [--revoke <name|all>]
                                    the monitor's remembered devices; --revoke works with the monitor stopped
  monitor front-door                the front door's secret, made new and printed once, for your sign-in proxy;
                                    the old one stops at the monitor's next request; never from a Claude session
  monitor restart                   the monitor's collector ended and started again (v21.2: the upgrade notes' step)
  spec apply <change-order> [--dry-run]
                                    the vault's: apply a change order (method/change-orders.md) whole to the spec
                                    pages, or change nothing and print the reply to send; committed alone, its
                                    trailers listing the requirements that moved
  housekeep start | done [--fixed W]... [--behaviour W]... [--security W]...
                                    a room's: the repository its housekeeper tidies (one a housekeeping, each at
                                    most once in housekeeping.every_days), and what it returned (v19.4)
  ledger repair [--apply]           mark the ledger rows the fault before v19.2 wrote (one agent's minute above
                                    monitor.ledger_minute_bound): kept, and left out of every figure; a dry run unless
                                    --apply
  rehearsal make | remove | read [--dir D] [--apply]
                                    a throwaway factory beside any real one, to rehearse a release on (V20): make
                                    [--prefix P] [--port N] [--release vN.N.N] [--no-start] refuses names or ports in use;
                                    remove takes all of it away; read reads the checklist off its records
  probe [--yes]                     start each subagent definition once, with a brief that asks for nothing, and
                                    record its start size, marked as a probe; says first how many sessions it will
                                    start, starts none without --yes or while the gate is shut or the pace holds
                                    (v19.6)
  usage check                       one fresh reading of the week's usage now, from the check session (v21.6), with its
                                    age and what it cost; held or not, never in a halt; exit 1 when none came
  tracker key|check|status|afresh   your tracker (v2.0.0, factory.toml's [tracker]): key asks for its key, unseen, and
                                    keeps it where no agent reads it; check tries every tool the settings name and
                                    posts nothing; status says what is up; afresh forgets what is up, for another
                                    account at the same address; never from a Claude session
  desk jobs | accept|decline <d1> <mark>
                                    what waits for the desk's words, and each document that came by your tracker (v2.0.0);
                                    let one that someone else posted go to the vault as a request of yours, or not
  halt [--now] [--why "..."]        the owner halts the factory and keeps it up (V20): nothing is typed into a
                                    session, none is started for a job, the CLI is not run; a turn under way
                                    finishes; letters are still filed. Says how many sessions are idle, let finish
                                    and interrupted; while halted, says since when and changes nothing (but --now)
  resume                            the factory goes on: the halt's time is left out of every clock that waits
  help                              this list

Run from the owner's own shell, anywhere inside the project. Exit 0 ok, 2 refused (nothing changed), 1 error."""


def locate():
    """Set $FACTORY_TOML for the command from where it is run, unless it is set already."""
    if os.environ.get("FACTORY_TOML"):
        return
    import fleetagent
    found = fleetagent.find_factory(os.getcwd())
    if found:
        os.environ["FACTORY_TOML"] = found


def run(command, argv, prog=None):
    """Run one command; -> its exit code. prog names it in messages and the run log (an alias passes its old name)."""
    import fleetagent
    if command in ("-h", "--help", "help"):
        print(USAGE)
        return 0
    if command == "init":
        return fleetagent.init_main(argv, prog or "factory init")
    if command not in COMMANDS:
        print("factory: unknown command %r\n\n%s" % (command, USAGE), file=sys.stderr)
        return 2
    if command == "put-together":        # v2.0.0 (part 6, K2): the factory it is about is made by it, so it locates none
        import together
        return together.put_together_main(argv, prog or "factory put-together")
    if command == "rehearsal":           # V20 (K4): never inside a factory, so it locates none
        why = "CLAUDECODE is set" if "CLAUDECODE" in os.environ else fleetagent.lib().owner_shell_refusal()
        if why:
            print("factory rehearsal: refused: %s: this runs only from the owner's own shell" % why, file=sys.stderr)
            return 2
        import rehearsal
        return rehearsal.main(argv)
    try:
        locate()
    except fleetagent.lib().Failed as failure:
        print("%s: error: %s" % (prog or "factory " + command, failure), file=sys.stderr)
        return 1
    import kitseen
    kitseen.note_caller()                # V20, the fourth review of #48: which kit an agent's commands run, once
    if command == "check":
        if argv[:1] == ["citations"]:     # v16.2 (K4)
            import citations
            return citations.main(argv)
        import fleetcheck  # read-only, so it keeps no run log: it does not go through fleetagent.main
        return fleetcheck.main(argv)
    if command == "table":               # v17.7: a spec table reaching a repository as a generated file
        import factorytable
        return factorytable.main(argv)
    if command == "fresh":               # v16.7 (K3): an idle, large room starts fresh
        import fleetfresh
        return fleetfresh.main(argv)
    if command == "watch":               # v16.8 (K1): no letter waits on an idle agent
        import fleetwatch
        return fleetwatch.main(argv)
    if command == "monitor":             # v16.4: the monitor's remembered devices
        import monitordevices
        return monitordevices.main(argv)
    if command in ("order", "floor"):     # v18.2 (K1): work-order numbers, the orchestrator's; a move by hand, the owner's
        import floor
        return fleetagent.main(prog or "factory " + command, floor.order_body if command == "order" else floor.floor_body, argv,
                               agents_run_it=("planner",) if command == "order" else False)   # the review of #42; v19.3
    if command == "board":               # v19.1 (K3): the board's record, one command a change; agents run it in their sessions
        import board
        return fleetagent.main(prog or "factory board", board.board_body, argv, agents_run_it=True,
                               log_args=board.log_args)     # the second review of #43: free text as word counts
    if command == "spec":                # v19.3 (K6): a change order applied whole; the vault's, or the owner's
        import changeorder
        return fleetagent.main(prog or "factory spec", changeorder.spec_body, argv, agents_run_it=("vault",))
    if command == "copy":                # v2.0.0 (part 3, K1): an order's own copy, and its tests there
        import copies
        return fleetagent.main(prog or "factory copy", copies.body, argv, agents_run_it=("room", "inspector"))
    if command == "housekeep":           # v19.4 (K5): a room's housekeeper, bounded by the kit; the room's
        import housekeep
        return fleetagent.main(prog or "factory housekeep", housekeep.housekeep_body, argv, agents_run_it=("room",))
    if command in ("halt", "resume"):    # V20, the halt addendum (H1): the owner's alone
        import halt
        return fleetagent.main(prog or "factory " + command, halt.halt_body if command == "halt" else halt.resume_body, argv)
    if command == "ledger":              # v19.2 addendum (A8): the rows the ledger fault wrote, marked; the owner's
        import ledgerrepair
        return fleetagent.main(prog or "factory ledger", ledgerrepair.ledger_body, argv)
    if command == "probe":               # v19.6 (K2): each subagent's start size, measured once; the owner's
        import fleetprobe
        return fleetagent.main(prog or "factory probe", fleetprobe.probe_body, argv)
    if command == "push":                # v2.0.0 (part 3, K3): the owner's
        import pushing
        return fleetagent.main(prog or "factory push", pushing.body, argv, log_args=pushing.log_args)
    if command == "versions":            # v2.0.0 (part 2, K2): the owner's
        import versions
        return fleetagent.main(prog or "factory versions", versions.body, argv)
    if command == "usage":               # v21.6 (K1): one usage check now; the owner's
        import usagecheck
        return fleetagent.main(prog or "factory usage", usagecheck.usage_body, argv)
    if command == "tracker":             # v2.0.0 (part 5, K1): the owner's tracker: its key, a check, what is up
        import tracker
        return tracker.main(argv)
    if command == "desk":                # v2.0.0 (part 5, K2, K4): the desk's words, the vault's word on a document, the owner's
        import desk
        return fleetagent.main(prog or "factory desk", desk.desk_body, argv, agents_run_it=("desk", "vault"), log_args=desk.log_args)
    if command == "mcp":                 # the review of #40: the [mcp] table from the old mailroom.json, writes nothing
        import mcpsettings
        return fleetagent.main(prog or "factory mcp", mcpsettings.mcp_body, argv)
    if command == "standing":            # v18.4 (K1): standing approvals, from the owner's own approvals
        import standing as standing_approvals    # a module name of its own: run() also calls standing() below
        return fleetagent.main(prog or "factory standing", standing_approvals.standing_body, argv)
    if command in ("here", "poke"):      # v18.4 (K6, K7): the owner at the console; one agent poked
        import presence
        return fleetagent.main(prog or "factory " + command, presence.here_body if command == "here" else presence.poke_body,
                               argv)
    if command == "repair":              # v2.0.0 (part 6, K1): the millwright asks, the kit does; undo, scout, again are the owner's
        import repair
        return fleetagent.main(prog or "factory repair", repair.body, argv, agents_run_it=("millwright",))
    if command == "step":                # v2.0.0 (part 6, K2): the millwright asks for the list's next step, the kit does it
        import together
        return fleetagent.main(prog or "factory step", together.step_body, argv, agents_run_it=("millwright",))
    if command == "window":              # v18.1 (K4): the millwright's read-back of the open update window
        import fleetkit
        return fleetagent.main(prog or "factory window", fleetkit.window_body, argv,
                               agents_run_it=("millwright",))      # the review of #42: the millwright's, checked here
    if command == "mail":                # v17.1 (K4): file the finished letters
        import fleetmail
        return fleetagent.main(prog or "factory mail", fleetmail.mail_body, argv)
    if command == "new":
        return fleetagent.main(prog or "factory new", fleetagent.new_body, argv)
    if command == "retire":
        return fleetagent.main(prog or "factory retire", fleetagent.retire_body, argv)
    if command == "trial":       # v15 (K6)
        import fleetmodels
        return fleetagent.main(prog or "factory trial", fleetmodels.trial_body, argv)
    if command in ("runs", "run", "deny"):
        import fleetruns
        body = {"runs": fleetruns.runs_body, "run": fleetruns.run_body, "deny": fleetruns.deny_body}[command]
        return fleetagent.main(prog or "factory " + command, body, argv)
    script, first = SCRIPTS[command]
    if command in ("up", "restart", "status"):
        import fleetmodels
        fleetmodels.before_command(command)     # v15 (K6): a trial whose days are up is reverted first
    if command == "status":
        standing()
    path = os.path.join(BIN, script)
    os.execv(path, [path] + first + list(argv))


def standing():
    """v14 (K6): `kit vM · latest vN · K behind`, and each missed release's one line, from the kit checkout's tags.
    Nothing is fetched; a factory whose settings or tags cannot be read says nothing here."""
    try:
        import fleetlib
        import fleetkit
        b = fleetkit.behind(fleetlib.config())
    except Exception:
        return
    if b.get("installed_on"):                  # v15.3: from the record of installs
        print("installed %s on %s" % (b["release"], b["installed_on"]))
    print(fleetkit.behind_line(b))
    for m in b["missed"]:
        print("  %s · %s" % (m["release"], m["title"]))
    try:                                       # v21 (K5): the places in one line
        import places
        print(places.status_line(fleetlib.config()))
    except Exception:
        pass
    try:                                       # v21.5 (K4): the agents whose settings are behind factory.toml
        import fleetsettings
        for line in fleetsettings.behind_lines(fleetlib.config()):
            print(line)
    except Exception:
        pass
    try:                                       # v21.6 (K2): the week's usage, when it was read and what brought it
        import usagecheck
        line = usagecheck.week_line(fleetlib.config())
        if line:
            print(line)
    except Exception:
        pass
    try:                                       # v20.5 (K4): every repair on the release, and every hand change
        import repair
        for line in repair.status_lines(fleetlib.config()):
            print(line)
    except Exception:
        return
    try:                                       # v17.3 (K3): issues, and whether anyone is there to read them
        import fleetagent
        line = fleetagent.issues_status(fleetlib.config())
    except Exception:
        line = None
    if line:
        print(line)
    sys.stdout.flush()


def main(argv):
    if not argv:
        print(USAGE, file=sys.stderr)
        return 2
    import fleetlib
    if fleetlib.under_a_space():                              # v2.0.0 (part 2, K2): `factory down` asks nobody who runs it
        print("factory %s: refused: a space's own code, run by the kit, asks: it is nobody in the factory" % argv[0], file=sys.stderr)
        return fleetlib.EXIT_REFUSED
    return run(argv[0], argv[1:])
