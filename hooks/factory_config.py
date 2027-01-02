"""
factory_config.py -- reads a factory's `factory.toml` for the kit's hooks, with the kit's defaults.

Every hook reads the same file the same way: this module. Standard library only (tomllib, so Python 3.11+).
It never writes anything. A missing file, a TOML error or a missing required key raises ConfigError; each
caller decides what that means (the fence refuses, the statusline prints "??", the drain reports and lets
the turn end).

Every factory has exactly one vault, one planner and one inspector, whether or not the file names them: an agent the
file leaves out is added with its type as its stem (the vault in layout.vault, the planner and the inspector in
layout.factory). A table of one of those types only overrides its defaults; a second is an error. v19.3 (K10): the
orchestrator is retired; a table that still names one is read into `retired`, never into `agents`.

Where the file is: $FACTORY_TOML if set, else `factory.toml` beside the kit (the kit is this file's
parent's parent). Paths inside it are relative to `project.root` unless absolute; `~` expands.
"""
import glob
import os
import json
import re
import tomllib

import names as naming

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV = "FACTORY_TOML"
TYPES = ("vault", "planner", "inspector", "room", "millwright", "desk")
FOR_ONE_JOB = ("planner", "desk")           # started fresh by the kit for one job and stopped after, never standing or typed to
CORE = ("vault", "planner", "inspector")  # one of each in every factory, named or not
RETIRED_TYPES = {"orchestrator": "v19.3"}       # v19.3 (K10): read into Config.retired; the kit starts and writes it nothing
# The vault's layout, the same in every factory (method/spec-system.md): `factory init` makes it, capcheck scopes by it.
VAULT_PAGES = ("Home.md", "Rules.md", "Components.md", "Glossary.md")
VAULT_FOLDERS = ("Specs", "Specs/Interfaces", "Board", "Board/Goals", "Board/Tasks", "Decisions", "Conformance",
                 "Questions", "Design")
MONITOR_MOD = "<kit>/monitor/mod"     # the agents' mod, as launcher.plugin_dirs names it
ISSUES = "issues"   # v14: the millwright's mailbox, where a fault in the kit or a stale rule is reported (K2)
VAULT_DEFAULTS = {"rules_page": "Rules.md", "may_do_page": "Rules.md", "decisions": "Decisions",  # decisions: v11, the monitor
                  "gap_section_limit": 2}   # v19.3 (K8): the spec sections a change the vault makes to close a gap may touch
# [vault] keys v10 retired: the audience folders went with the read hook, which decides who reads what.
VAULT_RETIRED = ("tiers", "audiences", "agent_folders")

# The kit's defaults, section by section (docs/build/factory.toml.md). A key the file leaves out takes these.
# v2.0.0 (part 2, K1): a space is one repository with its documents and its settings: [spaces.<name>], its room and folder and these
SPACE_DEFAULTS = {
    "branch": "main",
    "test": None,                # the command that runs its whole suite; unset: named by `factory check`
    "orders_at_once": 2,         # from pick to merge, where each order works in a copy of its own (part 3); else one
    "strict": [],                # the paths in it that make an order strict whatever its mark (v22.2, K3)
    # v2.0.0 (part 3, K1, K2): bin/copies.py and bin/merging.py
    "own_copies": None,          # whether each order works in its own copy; unset: board.own_copies
    "source": None,              # the folders its modules are imported from, relative to it; unset: found (copies.sources)
    "relies_on": [],             # the spaces it relies on: its suite runs too before an order marked `contract` in one of them is merged
    "scan_allows": [],           # the paths in it the scan before a merge passes over
    "remote": None,              # v2.0.0 (part 3, K3): where the kit pushes its branch and the versions' tags: an https address, or a folder; unset: nowhere
}
REMOTE_RE = re.compile(r"(https://[A-Za-z0-9.-]+(:[0-9]+)?)?/[A-Za-z0-9._~/-]+")      # as bin/fleet-push takes them


def _place(remote):
    """Which repository an address names, however it is written."""
    at = re.sub(r"(\.git)?/*\Z", "", re.sub(r"(?<!:)/+", "/", remote))
    return at.lower() if at.startswith("https:") else at


SPACE_RE = re.compile(r"[a-z][a-z0-9_-]{0,63}")
NO_SPACE = ("vault", "owner")    # a task's component may be these too: the vault's own work, the owner's
# v19.1 (K3): the `factory board` commands that write; reading (jobs, show) is anyone's
BOARD_COMMANDS = ("add phase", "add goal", "add task", "add requirement", "add order", "add version", "set", "edit", "priority", "pick", "done",
                  "rename",                # v2.0.0 (K2): a goal's name, its phase in it
                  "stuck", "ask", "run", "wait", "rule", "answer", "result", "sign", "free", "gap", "idle",
                  "withdraw", "met",       # v19.3 (K4): the planner's
                  "checked",               # v19.4 (K4): the inspector's, on a merge order
                  "fault",                 # v22.2 (K5): a fault found later in work that was confirmed
                  # v22.3 (bin/closing.py): the two lists and the ways off them; the phase check; the owner's points
                  "list", "merge", "drop", "agree", "move", "carry", "check", "points",
                  "sort")                  # v2.0.0 (part 6, K4): what an older factory left unfinished
ORDER_KINDS = ("tests", "code", "single")   # v19.3 (K4): board.order_budget's keys (one order, two phases: single)
DEFAULTS = {
    "layout": {
        "correspondence": "mail",
        "broadcast": "everybody",
        "runs": "runs",  # the run-request queue, a folder in the mail folder (V6)
        "handled": "handled",
        "frozen": "_frozen",
        "roots_dir": "_roots",
        "tools_dir": "_tools",
        "copies_dir": "_copies",     # v2.0.0 (part 3, K1): each order's own copy of its space, <space>/<order>
    },
    "fence": {
        "system_temp": "/tmp",
        "memory_projects_dir": ".claude/projects",
        "timeout_seconds": 5,
        "harness_timeout_seconds": 10,
        "bash_scan_sha256_prefix": None,  # None: the kit's own pin, in hook.py
        # v17.4 (K5, the owner's call): the read hook refuses the millwright project.data_dir, session transcripts and
        # secrets (hooks/never_served.py); false turns it off
        "millwright_read_limits": True,
    },
    "gate": {
        "threshold": 87,
        "stop_margin": 5,
        "hold_seconds": 600,
        # v19.6 (K1): the weekly limit's pace line; pace = false: the pace off, every limit still read (the gate shuts
        # on the five-hour window too, which v19.5 did not read)
        "pace": True,
        "pace_lead": 12,
        "owner_reserve": 0,
        "pace_resume": 2,
        # v21.6 (K1): one small session asked for a fresh reading before a hold lifts on the clock (bin/usagecheck.py)
        "usage_check": True,
        "check_wait_seconds": 90,
        "check_minutes": 10,
        "check_model": "haiku",
    },
    "drain": {
        "max_listed": 8,
        "max_surfaced": 25,
        "resurface_minutes": 30,      # v16.8 (K1): a letter still waiting is surfaced again after this long
        "notice_days": 1,             # v17.1 (K4): a notice older than this is listed under "finished, file these"
        "broadcast_days": 7,
        "header_lines": 10,
        "timeout_seconds": 20,
    },
    "reach": {"closed": []},             # v2.0.0 (part 6, K2): paths no agent reads, writes or runs in (hooks/reach.py)
    "caps": {
        "session_start": 1500,
        "combined": 4000,
        "live_page": 2000,
        "spec_page": 12000,
        "letter": 400,
        "letter_cutoff": None,
        "index_prose_max": 3,
        "exempt_top": [],
        "exempt_dirs": [".git", ".claude", "tools", "archive", "handled"],
        "combined_extra": [],
        "spec_tier": None,
    },
    "naming": {
        "stem_pattern": "[a-z][a-z0-9_]{0,63}",
        "python": "3.10",
    },
    "launcher": {
        "stagger_seconds": 2,
        "stop_timeout_seconds": 15,
        "start_seen_seconds": 120,            # v21.8 (K2): claude seen running in its session within this, or not started
        "claude_args": "",
        "plugin_dirs": [],
        "agent_env_var": "FACTORY_AGENT",
        # v20.3 (K1): the one sender, bin/typist.py
        "enter_pause_seconds": 1.0,
        "enter_tries": 3,
        "clear_seen_seconds": 30,
        "unsent_minutes": 10,
        # v20.4 (K2, K3): no box found, the session's own sign judges a line; a stall is the owner's letter
        "turn_seen_seconds": 45,
        "type_without_box": True,
        "unreadable_letter_minutes": 5,
    },
    "ops": {
        "system_python": "/usr/bin/python3",
        "conda_envs_dir": "~/miniconda3/envs",
        "installer_path": "tools/install_crontab.py",
        "managed_settings": "/etc/claude-code/managed-settings.json",
        "dispatch_dir": "/usr/local/lib/code-factory",
        "sudoers_dir": "/etc/sudoers.d",     # v2.0.0 (part 3, K3): the line that lets the watcher run the push helper
        "update_window_hours": 2,
    },
    # v2.0.0 (part 2, K2): one set of versions for the project, each room's environment built from it (bin/versions.py)
    "versions": {
        "file": "versions.toml",         # the list, relative to project.root; the kit writes it
        "free_gb": 5,                    # what a change leaves free on the environments' disk, beside what it builds
        "test_minutes": 60,              # how long one space's suite may take on a new environment
        "retry_minutes": 10,             # how often a change that waits (no room on the disk) is tried again
    },
    # v18.7 (K1): the factory's MCP server, which the mailroom became. Its address is the mailroom's, so a connector keeps
    # it; the secret stays in a file outside git (secret_file), never in factory.toml
    "mcp": {
        "host": "127.0.0.1",
        "port": 8765,
        "public_hosts": [],
        "vault_exclude": [],
        "file_roots": {},
        "python": "python3",
    },
    "monitor": {
        "enabled": True,
        "port": 8766,
        "bind": "127.0.0.1",
        "status_cmd": None,
        "title": "FLEET",
        "recompute_at": "03:00",
        "working_day_files": 20,
        "pace_tolerance": 1.0,
        "model_weights": {"opus": 5, "fable": 5, "sonnet": 3, "haiku": 1, "default": 3},
        # v15: each kind of token's weight (K1); how long the history is kept, 0 = everything, and the ledger (K8).
        # v19.6 (K4): a cache write's weight by its lifetime, the documented charges (a five-minute write 1.25 times an
        # input token, a one-hour write 2 times), and which lifetime an agent's own session and a subagent write at
        "token_weights": {"input": 1, "output": 5, "cache_read": 0.1, "cache_write_5m": 1.25, "cache_write_1h": 2},
        "cache_lifetime": {"agent": "1h", "subagent": "5m"},
        "history_retention_days": 0,
        "ledger_retention_days": 0,
        # v19.2 (A6): the most one session adds to the ledger in a minute, all four kinds of token together; above it a
        # reading is an anomaly on Health, never added (a gap since the session's last reading earns its minutes)
        "ledger_minute_bound": 50000000,
        # v15.2 (K4): the Mail screen's Handled button moves the owner's letter to his handled/
        "handled": True,
        # v17.1 (K5): the Mail screen's Reply box, under the same switch: a reply's body is at most this many characters
        "reply_max_chars": 8000,
        # v16.1 (K1): the waiting graph hides an edge whose oldest letter is older than this many days (a toggle shows it)
        "waiting_stale_days": 7,
        # v17.5 (K3): the mail graph draws a link red when its oldest letter is older than this many hours
        "mail_old_hours": 24,
        # v16.4: one more host the collector answers, through Tailscale Serve (unset: localhost only); a new device's
        # lifetime, a whole number of days from 1 to 3650 or "never"
        "public_host": None,
        "device_days": 90,
        # V20 addendum (package 20, K1): the HTTPS port Serve answers on for public_host (443: the bare name, as before)
        "public_port": 443,
        # v21.1 (K1): the owner's sign-in proxy (the front door): the users it may let in (none: off), the header naming
        # who signed in, and the header carrying the secret in front_door_secret_file (<tools_dir>/monitor/front-door.key)
        "front_door_users": [],
        "front_door_user_header": "X-Forwarded-User",
        "front_door_secret_header": "X-Factory-Front-Door",
    },
    # v16.7 (K3): `factory fresh` restarts an agent fresh when it is idle (idle_minutes) and its context is large
    # (threshold); agents: the agents it watches (None: every room)
    "fresh": {
        "enabled": True,
        "agents": None,
        "threshold": 80000,
        "idle_minutes": 5,
    },
    # v16.8 (K1): `factory watch`'s mail pass (an idle agent with a letter waiting longer than mail_minutes is poked, at
    # most mail_pokes times, then the letter is stuck) and its open pass (a task open longer than open_minutes pokes an
    # idle orchestrator)
    "watch": {
        # v2.0.0 (part 4, K6): a room whose turn is over with an order picked is told to go on by then, and started again by then; one whose
        # own turn runs with no tool call for so long is stuck too (bin/roomwatch.py)
        "room_notice_minutes": 2,
        "room_restart_minutes": 5,
        "room_silent_minutes": 15,
        "mail_enabled": True,
        "open_enabled": True,
        "mail_minutes": 5,
        "mail_pokes": 3,
        "open_minutes": 5,
        # v17.3, the watch addendum: reports a day (A1); minutes an agent has to answer a poke, and between probes of a
        # silent one (A2); the share of running sessions silent that raises the fleet alarm, and the owner's command for
        # it (a list, no shell; unset: none); days of the log the passes read (A4)
        "reports_per_day": 6,
        "answer_minutes": 10,
        "silent_minutes": 30,
        "notice_minutes": 60,     # v17.8 (K4): an idle agent's oldest unread notice this old: one poke for all of them
        "alarm_share": 0.5,
        "alarm_cmd": None,
        "log_days": 14,
        # v17.4 (K2): the morning pass: when issues holds anything, the millwright is poked once a day from this time,
        # the project's time zone (HH:MM)
        "morning": "08:00",
    },
    # v18.2: the kit holds the floor: the floor pass moves work orders' stages on typed letters (Part A); an order whose
    # stage has not moved in stall_hours gets one poke, then a line on Health (K4); the orchestrator on demand: stopped
    # after orchestrator_idle_minutes idle with nothing left to it, Health told after grounding_hours started and silent
    # (Part B)
    # v19.1 (K2, K3): the board's record: how long an order may stay held before the owner sees it, how long a
    # denial's notes run before `rule` warns, and who may run which `factory board` command, by agent type (the kit
    # moves status; the owner, in their own shell, may run any)
    # v2.0.0 (part 4, K3 to K5): a place is one running subagent (hooks/place_count/count.py). most: the places of the whole factory, never past
    # what Claude Code runs at once; 0: nothing is counted and nothing lent, one order in work for each agent. room, inspection: the baselines, the places
    # each room and the inspection have of their own (one room's: agents.<room>.places). claim_minutes: how long a place that freed is kept for
    # the agent told of it. silent_minutes: a subagent whose transcript has not moved for so long holds no place
    "places": {
        "most": 24,
        "room": 1,
        "inspection": 2,
        "claim_minutes": 5,
        "silent_minutes": 30,
        "move_minutes": 10,      # v2.0.0 (part 4, K5): the number of places moves by one, at most this often (bin/supply.py)
    },
    "board": {
        "held_limit_hours": 24,
        "denial_note_words": 150,
        "where_stopped_words": 150,          # v19.2 (K2): a form's "where it stopped" past this warns and is accepted
        "verdict_wait_minutes": 30,          # v19.2 (K5): how long a reporter's session waits for the verdict
        "clear_owed_minutes": 60,            # the second review of #44 (F8): an owed clear, or no lanes, this long: Health
        "stopped_minutes": 10,               # the third review of #44 (2): a lane idle this long is a stopped agent
        "told_minutes": 10,                  # first-day faults (K3): an order's end not cleared and told this long: Health
        "tests_and_code": "two",             # v19.2 (K4): two linked orders per room's piece; "one": one order, two phases
        "denials_before_stuck": 1,           # v19.2's addendum (A1): denials that go back to the agent; the next is stuck
        "order_words": 120,      # v2.0.0 (part 4, K2): an order's own text and traps, its requirements apart
        "text_words": 300,       # the second review of #43: a free-text field past this many words is refused
        "order_budget": None,    # v19.3 (K4): {kind of order: tokens}; an order that ended over it is a line on Health
        # v21 (K1): the stretch the week's burn is read over, for the landing the screens show
        "burn_hours": 6,
        # v21.2 (K1): which order goes next. Every work order that can be picked now has a total, worked out when read
        # (bin/score.py): its kind (finishes a chain, continues one, a single order, starts one), score_idle_agent for
        # each idle room it frees an order of at once, score_frees_now for each order it frees at once and
        # score_frees_later for each it frees a step later. The highest is listed first and a lower pick is refused.
        # score = false: v21's order and refusals, line for line
        "score": True,
        "score_idle_agent": 20,
        "score_finishes": 15,
        "score_continues": 10,
        "score_single": 5,
        "score_starts": 0,
        "score_frees_now": 3,
        "score_frees_later": 1,
        # v21.2 (K2): the reports the inspector rules at once, as many to a space as it takes orders, the longest waiting first, on the
        # place each report's order already holds (where subagents are counted; one at a time where they are not, as v20.6)
        # v22.2 (K2): unset, every place holding a report is ruled on at once, up to the CLI's own limit on subagents
        # (cli_subagents); a number written here caps it
        "inspector_rulings": None,
        # v22.2 (K1, K3, K4): the words an order-inspector's answer may run to; and what still denies on a second look in a part
        # that did not change (any other new fault there is filed as a task)
        "answer_words": 500,
        "own_copies": True,          # v2.0.0 (part 3, K1): each order works in its own copy; false: in the space's folder, one at a time
        "merges_before_stuck": 3,    # v2.0.0 (part 3, K2): the times an order comes back from its merge before it is stuck
        "merge_minutes": 60,         # and how long one space's suite may take there
        "push_red_hours": 24,        # v2.0.0 (part 3, K3): how long a space's push may fail before Health has it red
        "page_words": 600,           # v2.0.0 (part 2, K3): the words a space's page, its repository's CLAUDE.md, may run to
        "vault_strict": [],          # v2.0.0 (part 2, K1): the paths in the vault that count so; a repository's are its space's
        "second_look_denies": ["loses data", "records something false", "stops for good", "security hole"],
        # v21.5 (K3): places a room could fill, standing unfilled this long, are a red item on Health; so is a room told
        # of orders it has places for that picks none of them in told_pick_minutes
        "unfilled_minutes": 30,
        "told_pick_minutes": 15,
        # v21.5 (K2): a room past its context's threshold (fresh.<type>.threshold) with orders in work is named no new
        # order; those it holds reach their verdicts, and it is cleared then. false: v21's, cleared with orders in work
        # and its new session told each
        "finish_before_clear": True,
        # v22.3 (K3): the most open tasks a phase's punch list may hold when the phase closes; the watcher takes up a change
        "punch_limit": 10,
        # v22.3 (K5): a list that alone holds its phase and has not shrunk in this many hours of work: the owner is told
        "punch_stall_hours": 24,
        # v22.3 (K4): the replacements a must-finish order gets; past them its requirement is a question to the vault
        "replacements_before_question": 2,
        # v22.3 (K6): the points of the week's usage a phase check may take, and where it may try the running product
        # (words for the inspector, like "the test shop on port 8080"); unset: the system-level tests, and it says so
        "phase_check_points": 10,
        "phase_check_where": None,
        "may": {                             # v19.2 (K1, K2): the forms are the agents': each its own skills' commands
            "vault": ["set", "edit", "priority", "gap", "answer",
                      "pick", "done", "stuck", "ask", "wait", "idle", "fault",
                      "agree"],              # v22.3 (K3): the drop of a task that holds a requirement of the spec
            # v19.3 (K10, K2): the planner writes the board's goals, tasks, their requirements (each with its spec ID)
            # and orders, and keeps the gaps; the vault writes the spec
            "planner": ["add goal", "rename", "add task", "add requirement", "edit", "add order", "add version", "gap", "set", "withdraw", "met",
                        "answer",            # v21.11 (K3): the questions put to it, as every agent asked one
                        "idle", "fault",
                        "list", "merge", "drop", "move", "carry",       # v22.3 (K1, K3, K7)
                        "sort"],             # v2.0.0 (part 6, K4)
            "inspector": ["rule", "checked", "pick", "stuck", "ask", "run", "wait", "idle", "answer",
                          "fault",           # v22.2 (K5): a fault found later in confirmed work, whoever finds it
                          "check"],          # v22.3 (K6): the phase check
            "room": ["add version",         # v2.0.0 (part 2, K2): a library for its own room
                      "pick", "done", "stuck", "ask", "run", "wait", "idle", "answer", "fault"],
            "millwright": ["pick", "stuck", "ask", "run", "idle", "answer"],
        },
    },
    # v19.3 (K7): a new or changed spec requirement out of the forms (the owner's ruling 2: five, among them "When
    # <condition>, the <thing> shall <result>") with an example line: "refuse" refuses it (factory spec apply, the
    # vault's pre-commit hook), "warn" reports and takes it
    "spec": {
        "requirement_form": "refuse",
    },
    "floor": {
        "enabled": True,
        "stall_hours": 24,
        "grounding_hours": 2,            # v19.3 (K1): the planner started for a job and nothing filed this long
        "planner_restart_minutes": 15,   # first-day faults (K8): a planner session gone down with nothing filed is
        "planner_restarts": 3,           # ... started again after this long, this many times at most
    },
    # v16.3 (K1): an invalid run request is denied with its fix, through fleetruns.deny, when the console reads it
    # v18.5 (K1): a question that states its default and what undoes it is settled at once by a provisional decision,
    # which a design session confirms or overturns later; off, every question waits for its answer as before
    "questions": {
        "provisional": True,
    },
    # v19.3 (K1): the planner's models by job (a spec job; a task's orders and a stuck order) and how close spec
    # commits must fall to make one job
    # v19.4 (K5): a room's housekeeper tidies one repository a housekeeping, each at most once in every_days, and is
    # put back past minutes; a room hands its log-reader any output over room.log_lines lines
    "housekeeping": {
        "every_days": 7,
        "minutes": 20,
    },
    "halt": {                            # V20, the halt addendum (H3)
        "grace_minutes": 10,             # after `factory halt`, a turn under way has this long before the watcher names
    },                                   # each session still working (nothing interrupts it: the CLI's interrupt is not used)
    "tracker": {                         # v2.0.0 (part 5, K1): the owner's tracker (docs/tracker.md); unset, there is none
        "adapter": None,                 # "mcp": an MCP server over HTTP, the one adapter there is
        "url": None,                     # its address; {key} in it is the key, for a tracker that takes it so
        "key_header": "Authorization",   # the header that carries the key ("" for none)
        "key_value": "Bearer {key}",
        "timeout_seconds": 90,           # an answer is waited for this long
        "mail_after_minutes": 30,        # a notice waiting longer goes to the owner's mailbox instead
        "owners": [],                    # K4: the names, as the tracker gives them (`by`), whose documents go to the vault
    },                                   # unasked; anyone else's is held until the owner says so
    "desk": {                            # v2.0.0 (part 5, K2): the front desk (bin/desk.py)
        "day_line": "18:00",             # the day's line of progress goes out from then; "" for none
        "settle_minutes": 2,             # what comes this close together is one session of the desk's
        "wait_minutes": 60,              # a notice the desk has not worded by then goes out in the kit's own words
        "session_minutes": 15,           # a desk's session still up after this is stopped
    },
    "repair": {                          # v2.0.0 (part 6, K1): what the kit does for the millwright, without waiting
        "tries": 2,                      # how often one fault is repaired, or one thing started again, before the owner is
        "tries_days": 7,                 # told instead; counted by its cause over this many days
        "settle_minutes": 30,            # a restart of the whole factory lets the turns under way end for this long
        "old_days": 14,                  # a repair no release has replaced by then is told to the owner
    },
    "room": {
        "log_lines": 200,
    },
    "planner": {
        "spec_model": "opus",
        "orders_model": "sonnet",
        "settle_minutes": 5,
    },
    "runs": {
        "auto_deny_invalid": True,
        # v18.4 (K2): after a clean run the owner may allow the same block again, unasked, for rerun_minutes or
        # rerun_max runs, whichever comes first (the first non-zero exit closes it too)
        "rerun_minutes": 60,
        "rerun_max": 10,
        # v18.4 (K10): a command the owner sets (a list, run without a shell, the counts as its last argument), run once
        # when the requests waiting reach notice_waiting and once for each request waiting longer than notice_hours;
        # unset, nothing runs (the Board's badge says the same)
        "notice_cmd": None,
        "notice_waiting": 5,
        "notice_hours": 4,
        # v18.4 (K6): "I'm here": the window factory here opens with no minutes, and the dashboard button's three lengths
        "here_minutes": 60,
        "here_lengths": [30, 60, 120],
        # v18.4 (K1, A1, A2): standing approvals: all on or off; a template's daily cap when the owner gives none; the
        # Health line past standing_watch runs in a day; a shape the history shows fewer times is not offered
        "standing": True,
        "standing_per_day": 10,
        "standing_watch": 30,
        "suggest_min": 3,
    },
}

# V20 (K3): the kind of value each setting takes when set whose default is unset (each other setting takes its default's
# kind: a number for a number, true or false, a string, a list or a table); and the settings that take one more
WHEN_SET = {
    ("fence", "bash_scan_sha256_prefix"): str, ("caps", "letter_cutoff"): str, ("caps", "spec_tier"): str,
    ("monitor", "status_cmd"): str, ("monitor", "public_host"): str,
    ("fresh", "agents"): list, ("watch", "alarm_cmd"): list, ("board", "order_budget"): dict,
    ("board", "inspector_rulings"): int,
    ("board", "phase_check_where"): str,
    ("runs", "notice_cmd"): list,
    ("tracker", "adapter"): str, ("tracker", "url"): str,
}
ALSO = {("monitor", "device_days"): ("never",)}
# the settings whose reader falls back to its default on a value it cannot take, by design: the usage gate keeps working
# at 87 rather than stop every write (hooks/usage_gate; the fence suite's "falls back to 87" cases)
FALLS_BACK = {("gate", "threshold")}
KIND_WORDS = {bool: "true or false", int: "a number", float: "a number", str: "a string in quotes", list: "a list",
              dict: "a table"}


def check_kinds(data, path):
    """V20 (K3): every setting given in a table the kit has defaults for is of the kind it takes, or factory.toml is
    refused, naming it; a setting's own range is checked where it is read."""
    tables = dict(DEFAULTS, vault=VAULT_DEFAULTS)
    for table, defaults in tables.items():
        given = data.get(table, data.get("mailroom") if table == "mcp" else None)
        if given is None:
            continue
        if not isinstance(given, dict):
            raise ConfigError("%s: [%s] is a table" % (path, table))
        for key, value in given.items():
            if key not in defaults or value in ALSO.get((table, key), ()) or (table, key) in FALLS_BACK:
                continue
            want = WHEN_SET.get((table, key)) or type(defaults[key])
            if want in (int, float):
                ok = isinstance(value, (int, float)) and not isinstance(value, bool)
            else:
                ok = isinstance(value, want)
            if not ok:
                raise ConfigError("%s: %s.%s is %s%s" % (path, table, key, KIND_WORDS[want],
                                                       "" if table == "tracker" else ", not %r" % (value,)))


# v2.0.0 (part 5, K1): the operations of [tracker], each a table {tool, args} and what its answer or its find is read by:
# (the {names} its args may use, the names of them it must use one of, the paths it must give, those it may)
TRACKER_OPS = {
    "progress": (("text", "key"), ("text",), (), ()),
    "notice": (("key", "title", "text"), ("text",), (), ("id",)),
    "kit": (("key", "title", "text"), ("text",), (), ("id",)),
    "takedown": (("id", "key"), ("id", "key"), (), ()),
    "deliveries": ((), (), ("list", "id"), ("title", "by")),
    "fetch": (("id",), ("id",), ("document",), ()),
    "close": (("id", "line"), ("id",), (), ()),
    "refuse": (("id", "line"), ("id",), (), ()),
}
TRACKER_FINDS = ("notice", "kit")        # may say how a post whose answer was lost is looked for: [tracker.notice.find]
TRACKER_NAME = re.compile(r"\{([a-z_]+)\}")


def tracker_sends(value):
    """Whether an operation's args hold only what can be sent: TOML's dates and times, and its inf and nan, cannot be."""
    if isinstance(value, dict):
        return all(map(tracker_sends, value.values()))
    if isinstance(value, list):
        return all(map(tracker_sends, value))
    return isinstance(value, (str, int)) or isinstance(value, float) and value - value == 0


def tracker_names(value):
    """The {names} used anywhere in an operation's args."""
    if isinstance(value, dict):
        return {n for v in value.values() for n in tracker_names(v)}
    if isinstance(value, list):
        return {n for v in value for n in tracker_names(v)}
    return set(TRACKER_NAME.findall(value)) if isinstance(value, str) else set()


# v15.4 (K3): the compaction window Claude Code takes (autoCompactWindow); it ignores any other value without a word
CONTEXT_MIN, CONTEXT_MAX = 100000, 1000000

# Model and context by agent type (the BRIEF's defaults); an [agents.<stem>] table may override either.
TYPE_DEFAULTS = {
    "vault": ("opus", 400000),
    "planner": ("opus", 400000),          # v19.3 (K1): its model by job is [planner]'s
    "inspector": ("sonnet", 200000),      # v17.8 (K3)
    "room": ("sonnet", 150000),      # v16.7 (K1): its main session coordinates; its subagents read
    "millwright": ("sonnet", 400000),
    "desk": ("haiku", 200000),            # v2.0.0 (part 5, K2): the cheapest; it words notices, and decides nothing
}


# v17.8 (K2): the fresh pass's numbers by type: idle minutes, the context it counts as large, the handoff note's words.
# [fresh.<type>] changes one for a type, an agent's own `fresh` table for that agent; fresh.threshold and
# fresh.idle_minutes, as before v17.8, are the room's. The millwright is never restarted fresh.
FRESH_TYPES = {
    "room": {"idle_minutes": 5, "threshold": 80000, "note_words": 150},
    "vault": {"idle_minutes": 15, "threshold": 120000, "note_words": 300},
    "inspector": {"idle_minutes": 15, "threshold": 120000, "note_words": 150},
}
# v17.9 (K2): Claude Code's idle compaction, by type ([idle_compaction.<type>]) or by agent ([agents.<stem>.idle_compaction]):
# `enabled` renders the settings' idleCompaction, `min_tokens` the env CLAUDE_CODE_IDLE_COMPACT_MIN_TOKENS; left out,
# nothing is rendered and Claude Code's own default applies. The CLI raises a threshold under 100000 to 100000 in
# silence (code.claude.com/docs/en/env-vars), so the kit refuses one instead.
IDLE_COMPACT_MIN = 100000
IDLE_COMPACTION_KEYS = ("enabled", "min_tokens")
# v19.6 (K2): each type's subagent limits and their defaults: how many at once; how deep (1: a subagent starts none)
SCORE_POINTS = ("score_idle_agent", "score_finishes", "score_continues", "score_single", "score_starts",
                "score_frees_now", "score_frees_later")      # v21.2 (K1): bin/score.py
SUBAGENT_LIMITS = {"concurrent": 3, "depth": 1}
# v22.2 (K1): one subagent inspects each report and starts its own helpers, one layer deeper. Subagents start subagents
# from Claude Code 2.1.172, and the depth variable is read from 2.1.217 (code.claude.com/docs/en/sub-agents and its
# CHANGELOG, read 2026-12-24); on an older one the order-inspector has no Agent tool and does its helpers' work itself
# v2.0.0 (part 4, K3): a room's too: a subagent that waits on a helper lends it its place. How many run at once is places.most's
TYPE_SUBAGENT_LIMITS = {"inspector": {"depth": 2}, "room": {"depth": 2}}
# v22.2 (K2): the CLI's own default since 2.1.349, by the machine's memory: 64 at once, 32 at 4 GB or less
# (code.claude.com/docs/en/env-vars, read 2026-12-24). The inspector's session is sized to it, its rulings' helpers
# counted. From 2.1.217 the CLI takes the number the kit writes; one older has no such limit to pass
CLI_SUBAGENTS_NOW, CLI_SUBAGENTS_SMALL, SMALL_MEMORY = 64, 32, 4 * 1024 ** 3


def cli_subagents(memory=None):
    """The subagents Claude Code runs at once in one session by default, on this machine (memory: its bytes, for a test).
    A machine whose memory cannot be read is taken as a small one."""
    if memory is None:
        try:
            memory = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
        except (OSError, ValueError):
            memory = 0
    return CLI_SUBAGENTS_NOW if memory > SMALL_MEMORY else CLI_SUBAGENTS_SMALL


# v19.6 (K3): effort, fixed at a session's start. An agent's level is its settings file's `effortLevel`, which takes
# these four (code.claude.com/docs/en/settings); a subagent's is its definition's `effort:`, which takes max too
# (code.claude.com/docs/en/sub-agents). The default is the level every model the kit names runs at today
# (code.claude.com/docs/en/model-config), so the release changes no behaviour.
AGENT_EFFORTS = ("low", "medium", "high", "xhigh")
SUBAGENT_EFFORTS = AGENT_EFFORTS + ("max",)
EFFORT_DEFAULT = "medium"

FRESH_RANGES = {"idle_minutes": (1, 1440), "threshold": (1000, 1000000), "note_words": (50, 1000)}


# v15 (K6): a room's subagents (agents/room/<name>.md) and the models agents.<stem>.subagent_models may name.
# v17.6 (K1, K2): the subagents of each type: the room's scout, the vault's two readers, the inspector's scout (the
# room's file); a type not listed has none, and subagent_models is refused for it
SUBAGENTS_BY_TYPE = {"room": ("test-maker", "implementation", "review", "triage", "scout",
                               "housekeeper", "log-reader"),          # v19.4 (K5)
                     "vault": ("reader", "scribe", "mail-clerk"),     # v19.3 (K5): second-reader is the planner's
                     # v19.3 (K5): the planner's readers and drafters; its own session holds the plan
                     "planner": ("spec-reader", "second-reader", "diff-reader", "task-drafter", "code-scout",
                                 "order-writer"),
                     # v19.4 (K1): the inspector rules from what its three return; the scout stays
                     "millwright": ("repair-reader",),        # v2.0.0 (part 6, K1): a repair's second reader
                     "inspector": ("scout", "test-inspector", "test-runner", "code-checker",
                                   "order-inspector",                       # v22.2 (K1): one for each report
                                   "phase-checker")}                        # v22.3 (K6): one for each item of a check
SUBAGENT_NAMES = SUBAGENTS_BY_TYPE["room"]
SUBAGENT_MODELS = ("opus", "sonnet", "haiku", "fable", "inherit")


# v17.6 (K3): the kit's skills by type (agents/<type>/skills/<name>/SKILL.md), installed into .claude/skills/
SKILLS_BY_TYPE = {"vault": ("gap-hunt",), "room": ("tests-stage",),
                  "planner": ("plan-a-phase", "write-a-tasks-orders", "file-a-gap"),     # v19.3 (K5)
                  "inspector": ("inspect-a-tests-order", "inspect-a-code-order", "work-a-merge")}    # v19.4 (K2)


# v19.2 (K2): the loop's forms each type uses, rendered from method/the-loop.md by bin/kitskills.py. v19.4: installed
# with the type's own skills; until then only upgrades/v19.2.toml put them in place, so an agent made new had none.
FORMS_BY_TYPE = {
    "room": ("report-done", "report-stuck", "ask-a-question", "file-a-run-request", "wait-on-an-order", "send-mail",
              "housekeeping"),
    "inspector": ("report-stuck", "ask-a-question", "file-a-run-request", "wait-on-an-order", "send-mail",
                  "housekeeping"),
    "vault": ("report-done", "report-stuck", "ask-a-question", "wait-on-an-order", "send-mail", "housekeeping"),
    "millwright": ("report-stuck", "ask-a-question", "file-a-run-request", "send-mail", "housekeeping"),   # K9: filed, done
}


def skills_of(kind):
    """The skills an agent of this type is installed with, its own then its forms: () for a type with none."""
    return SKILLS_BY_TYPE.get(kind, ()) + FORMS_BY_TYPE.get(kind, ())


def subagents_of(kind):
    """The named subagents an agent of this type is installed with and may spawn: () for a type with none."""
    return SUBAGENTS_BY_TYPE.get(kind, ())


def subagent_source(kind, name):
    """The kit's file a subagent's definition is copied from, relative to agents/: <type>/<name>.md, or the room's
    when the type shares it (the inspector's scout)."""
    own = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "agents", kind, name + ".md")
    return "%s/%s.md" % (kind if os.path.isfile(own) else "room", name)


def braces(text):
    """Each path a shell would read in one with {a,b} in it, a thousand at most; one with none is itself. Of a {1..3} the pattern it is in."""
    out = [re.sub(r"\{[^{},]*\.\.[^{},]*\}", "*", text)]
    for _ in range(9):
        now = [t[:m.start()] + one + t[m.end():] for t in out for m in [re.search(r"\{([^{}]*,[^{}]*)\}", t)] if m for one in m.group(1).split(",")]
        if not now:
            break
        out = now[:1000]
    return out


def _gate_number(value):
    return not isinstance(value, bool) and isinstance(value, (int, float)) and value == value and 0 <= value < float("inf")


class ConfigError(ValueError):
    """The file is missing, is not TOML, or lacks something a hook needs."""


def locate(explicit=None):
    """The path to read: an explicit one, else $FACTORY_TOML, else factory.toml beside the kit."""
    return explicit or os.environ.get(ENV) or os.path.join(os.path.dirname(KIT), "factory.toml")


class Config:
    """One factory's settings. Sections are plain dicts with the defaults filled in."""

    def __init__(self, data, path):
        self.path = os.path.realpath(path)
        self.given = os.path.abspath(path)        # v21.5 (K4): as named, a link not followed: read again by this one
        self.raw = data
        check_kinds(data, self.path)
        project = self.table(data, "project")
        self.name = self.text(project, "name", "project")
        self.slug = project.get("slug") or self.name.lower()
        self.check_version(project)
        # a relative root is read from the folder holding this file, so a factory can move as one tree
        root = os.path.expanduser(self.text(project, "root", "project"))
        self.root = os.path.realpath(os.path.join(os.path.dirname(self.path), root))
        owner = self.table(data, "owner")
        self.owner = self.text(owner, "name", "owner")
        self.owner_mailbox = owner.get("mailbox") or self.owner.lower()
        if "mailbox" not in owner and not re.fullmatch(r"[a-z0-9][a-z0-9_]*", self.owner_mailbox):
            import mailnames            # v20.1 (K3): unset, and the name is no stem: the name made into one (kept if none)
            self.owner_mailbox = mailnames.stem(self.owner) or self.owner_mailbox

        # sections with defaults
        self.layout = self.section(data, "layout")
        self.layout["vault"] = self.text(self.table(data, "layout"), "vault", "layout")
        # the factory's own folder (the orchestrator's and the inspector's homes): by default the one holding this file
        self.layout.setdefault("factory", os.path.relpath(os.path.dirname(self.path), self.root))
        self.vault = dict(VAULT_DEFAULTS, **data.get("vault", {}))
        for key in VAULT_RETIRED:
            if key in self.vault:
                raise ConfigError("%s: vault.%s was retired in v10: the vault has no audience folders, and the read hook "
                                  "decides who reads what. Delete the line" % (self.path, key))
        limit = self.vault["gap_section_limit"]
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ConfigError("%s: vault.gap_section_limit is a whole number of spec sections, 1 or more (the default 2), "
                              "not %r" % (self.path, limit))
        self.fence = self.section(data, "fence")
        # the release's hooks, pinned for this factory by `factory apply kit vN`: the fence the dispatcher runs
        self.fence.setdefault("pin_dir", self.layout["tools_dir"] + "/hooks")
        self.fence.setdefault("hook_dir", self.fence["pin_dir"] + "/write_fence")
        if not isinstance(self.fence.get("millwright_read_limits"), bool):          # v17.4 (K5)
            raise ConfigError("%s: fence.millwright_read_limits is true or false" % self.path)
        self.gate = self.section(data, "gate")
        self.gate.setdefault("meter_file", self.layout["tools_dir"] + "/usage/meter.json")
        self.check_gate()
        self.drain = self.section(data, "drain")
        self.drain.setdefault("state_dir", "$XDG_STATE_HOME/%s-drain" % self.slug)
        self.caps = self.section(data, "caps")
        self.data_dir = project.get("data_dir", "data")
        self.kit_release = project.get("kit_release")
        self.naming = self.section(data, "naming")
        self.naming.setdefault("env_prefix", self.slug + "_")
        self.launcher = self.section(data, "launcher")
        # every agent's tmux session and `claude -n` name is <session_prefix><stem>, so two factories never share one
        self.launcher.setdefault("session_prefix", re.sub(r"[^A-Za-z0-9_-]", "-", self.slug) + "-")
        if not isinstance(self.launcher["session_prefix"], str) or not re.match(r"^[A-Za-z0-9_-]*$", self.launcher["session_prefix"]):
            raise ConfigError("%s: launcher.session_prefix may hold only letters, digits, _ and -" % self.path)
        self.ops = self.section(data, "ops")
        for key in ("rebuild_script", "rebuild_python"):      # v2.0.0 (part 2, K2)
            if key in self.ops:
                raise ConfigError("%s: ops.%s: nobody rebuilds an environment by hand now: a change of version is an order, `factory "
                                  "board add version`: take the line out" % (path, key))
        self.versions = self.section(data, "versions")
        for key in ("free_gb", "test_minutes", "retry_minutes"):
            if type(self.versions[key]) not in (int, float) or self.versions[key] < (0 if key == "free_gb" else 1):
                raise ConfigError("%s: versions.%s is a number, %s or more, not %r" % (path, key, 0 if key == "free_gb" else 1,
                                                                                       self.versions[key]))
        if not isinstance(self.versions["file"], str) or not self.versions["file"].strip():
            raise ConfigError("%s: versions.file is a path, relative to project.root" % path)
        self.ops.setdefault("registry", self.layout["tools_dir"] + "/fleet/registry.json")
        self.ops.setdefault("run_log", self.data_dir + "/primary/fleet-ops/fleet-ops.log")
        self.ops.setdefault("seal_root", self.data_dir + "/primary")
        self.ops.setdefault("update_window", self.layout["tools_dir"] + "/fleet/update-window.json")
        self.ops.setdefault("seal_bin", "/usr/local/sbin/fleet-seal-%s" % self.slug)
        self.ops.setdefault("push_bin", "/usr/local/sbin/fleet-push-%s" % re.sub(r"[^A-Za-z0-9_-]+", "-", self.slug))      # v2.0.0 (part 3, K3)
        if not re.fullmatch(r"/[A-Za-z0-9._/-]*/fleet-push-[A-Za-z0-9_-]+", str(self.ops["push_bin"])) or not re.fullmatch(
                r"/[A-Za-z0-9._/-]+", str(self.ops["sudoers_dir"])):
            raise ConfigError("%s: ops.push_bin is an absolute path whose name starts with fleet-push-, which the write fence refuses to every agent, and "
                              "ops.sudoers_dir a folder, not %r and %r" % (self.path, self.ops["push_bin"], self.ops["sudoers_dir"]))
        self.mail = dict(data.get("mail", {}))
        self.timezone = project.get("timezone", "UTC")
        self.questions = self.section(data, "questions")
        if not isinstance(self.questions.get("provisional"), bool):
            raise ConfigError("%s: questions.provisional is true or false" % self.path)
        self.runs = self.section(data, "runs")
        if not isinstance(self.runs.get("auto_deny_invalid"), bool):
            raise ConfigError("%s: runs.auto_deny_invalid is true or false" % self.path)
        cmd = self.runs.get("notice_cmd")                     # v18.4 (K10)
        if cmd is not None and (not isinstance(cmd, list) or not cmd or not all(isinstance(a, str) and a for a in cmd)):
            raise ConfigError("%s: runs.notice_cmd is a list: the command, then its arguments (run without a shell, the "
                              "counts added as the last argument)" % self.path)
        if isinstance(self.runs.get("notice_hours"), bool) or not isinstance(self.runs.get("notice_hours"), (int, float)) \
                or not 0 < self.runs["notice_hours"] <= 720:
            raise ConfigError("%s: runs.notice_hours is a number above 0, at most 720" % self.path)
        lengths = self.runs.get("here_lengths")
        if (not isinstance(lengths, list) or not lengths or len(lengths) > 6
                or not all(type(m) is int and 1 <= m <= 480 for m in lengths)):
            raise ConfigError("%s: runs.here_lengths is a list of up to 6 whole minutes, each from 1 to 480" % self.path)
        if not isinstance(self.runs.get("standing"), bool):
            raise ConfigError("%s: runs.standing is true or false" % self.path)
        for key, lo, hi in (("rerun_minutes", 1, 1440), ("rerun_max", 1, 1000), ("notice_waiting", 1, 1000),
                            ("here_minutes", 1, 480), ("standing_per_day", 1, 10000), ("standing_watch", 1, 100000),
                            ("suggest_min", 1, 100)):    # v18.4
            if type(self.runs.get(key)) is not int or not lo <= self.runs[key] <= hi:
                raise ConfigError("%s: runs.%s is a whole number from %d to %d" % (self.path, key, lo, hi))
        # v18.7 (K1): [mcp], the factory's MCP server. The old [mailroom] table is read for this release, with a line;
        # a factory that has neither never ran one, and does not now
        self.renamed = []
        if "mailroom" in data and "mcp" in data:
            raise ConfigError("%s: both [mailroom] and [mcp]: [mailroom] is the old name of [mcp]; keep [mcp] only"
                              % self.path)
        if "mailroom" in data:
            self.renamed.append("%s: [mailroom] is read for this release; its new name is [mcp]" % self.path)
        table = data.get("mcp", data.get("mailroom"))
        if table is not None and not isinstance(table, dict):
            raise ConfigError("%s: [mcp] is a table" % self.path)
        served = table is not None
        # v2.0.0 (part 5, K5): the server only reads: no name signs through it, and it wakes nobody
        table = dict(table or {})
        for key in ("senders", "poke_skip"):
            if key in table:
                del table[key]
                self.renamed.append("%s: mcp.%s is read by nothing since v2.0.0, for the MCP server only reads: take it out"
                                    % (self.path, key))
        self.mcp = self.section({"mcp": table}, "mcp")
        self.mcp.setdefault("enabled", served)
        self.mcp.setdefault("secret_file", self.layout["tools_dir"] + "/mcp/secret.env")
        self.mcp.setdefault("tmux_session", self.launcher["session_prefix"] + "mcp")
        # v19 (K1): the name the server serves this factory under, the one its chats call it by; the slug unless set
        self.mcp.setdefault("name", self.slug)
        m = self.mcp
        if not isinstance(m["enabled"], bool):
            raise ConfigError("%s: mcp.enabled is true or false" % self.path)
        if type(m["port"]) is not int or not 1 <= m["port"] <= 65535:
            raise ConfigError("%s: mcp.port is a whole number from 1 to 65535" % self.path)
        if not isinstance(m["host"], str) or not m["host"].strip():
            raise ConfigError("%s: mcp.host is an address to listen on (127.0.0.1 unless you mean otherwise)" % self.path)
        for key in ("public_hosts", "vault_exclude"):
            if not isinstance(m[key], list) or not all(isinstance(v, str) and v for v in m[key]):
                raise ConfigError("%s: mcp.%s is a list of names" % (self.path, key))
        if not isinstance(m["file_roots"], dict) or not all(
                isinstance(k, str) and isinstance(v, str) and v for k, v in m["file_roots"].items()):
            raise ConfigError("%s: mcp.file_roots is a table of name = folder" % self.path)
        for key in ("secret_file", "tmux_session", "python"):
            if not isinstance(m[key], str) or not m[key]:
                raise ConfigError("%s: mcp.%s is a non-empty string" % (self.path, key))
        if not isinstance(m["name"], str) or not re.fullmatch(r"[a-z0-9_][a-z0-9_.-]{0,63}", m["name"]):
            raise ConfigError("%s: mcp.name is the project's name in the server: lowercase letters, digits, _ . -"
                              % self.path)
        self.mailroom = self.mcp           # the old name, for what still reads it this release
        self.monitor = self.section(data, "monitor")
        self.monitor.setdefault("cookie_name", "%s_monitor" % self.slug)
        self.monitor.setdefault("tmux_session", self.launcher["session_prefix"] + "monitor")
        # v21.1 (K1): the front door's secret, beside the devices record: the owner's, kept from every agent
        self.monitor.setdefault("front_door_secret_file", self.layout["tools_dir"] + "/monitor/front-door.key")
        self.monitor.setdefault("socket", "$XDG_RUNTIME_DIR/%s-monitor/mod.sock" % self.slug)
        self.monitor.setdefault("history_db", "$XDG_STATE_HOME/%s-monitor/history.sqlite3" % self.slug)
        self.monitor["token_weights"], self.monitor["cache_lifetime"] = self.weights_table(
            (data.get("monitor") or {}).get("token_weights"), (data.get("monitor") or {}).get("cache_lifetime"))
        days = self.monitor["device_days"]
        if not (days == "never" or (type(days) is int and 1 <= days <= 3650)):
            raise ConfigError('%s: monitor.device_days %r is a whole number of days from 1 to 3650, or "never"'
                              % (self.path, days))
        bound = self.monitor["ledger_minute_bound"]
        if not (type(bound) is int and bound >= 1):
            raise ConfigError("%s: monitor.ledger_minute_bound %r is a whole number of tokens, 1 or more"
                              % (self.path, bound))
        host = self.monitor["public_host"]
        if host is not None and not (isinstance(host, str) and re.fullmatch(
                r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+", host)):
            raise ConfigError("%s: monitor.public_host %r is a host name, like monitor.example-tailnet.invalid: no scheme, "
                              "port or path" % (self.path, host))
        if type(self.monitor["port"]) is not int or not 1 <= self.monitor["port"] <= 65535:
            raise ConfigError("%s: monitor.port is a whole number from 1 to 65535" % self.path)
        pport = self.monitor["public_port"]
        if not (type(pport) is int and 1 <= pport <= 65535):
            raise ConfigError("%s: monitor.public_port %r is a whole number from 1 to 65535: the HTTPS port Tailscale "
                              "Serve answers on for monitor.public_host (443 when left out)" % (self.path, pport))
        if host is None and "public_port" in (data.get("monitor") or {}):
            raise ConfigError("%s: monitor.public_port is set but monitor.public_host is not: the port is where the "
                              "server's tailnet name answers, so set monitor.public_host too, or remove "
                              "monitor.public_port" % self.path)
        # v21.1 (K1): the front door's settings
        users = self.monitor["front_door_users"]
        if not (isinstance(users, list) and all(isinstance(u, str) and u.strip() == u and u and u.isprintable()
                                                for u in users)):
            raise ConfigError("%s: monitor.front_door_users %r is a list of the user names the front door passes, each "
                              "in quotes, like [\"owner@example.invalid\"] ([]: the front door is off)" % (self.path, users))
        for key in ("front_door_user_header", "front_door_secret_header"):
            name = self.monitor[key]
            if not (isinstance(name, str) and re.fullmatch(r"[A-Za-z0-9!#$%&'*+.^_`|~-]+", name)):
                raise ConfigError("%s: monitor.%s %r is a header name, like X-Forwarded-User" % (self.path, key, name))
        if self.monitor["front_door_user_header"].lower() == self.monitor["front_door_secret_header"].lower():
            raise ConfigError("%s: monitor.front_door_user_header and monitor.front_door_secret_header are the same "
                              "header: the user and the secret come in two" % self.path)
        door, tools = self.monitor["front_door_secret_file"], self.at_root(self.layout["tools_dir"])
        if not (isinstance(door, str) and door and
                os.path.realpath(self.at_root(door)).startswith(os.path.realpath(tools) + os.sep)):
            raise ConfigError("%s: monitor.front_door_secret_file %r is a path under layout.tools_dir, where no agent's "
                              "lane reaches (the write fence keeps it as it keeps the devices record)" % (self.path, door))
        import copy
        self.tracker = copy.deepcopy(self.section(data, "tracker"))      # v2.0.0 (part 5, K1)
        self.check_tracker()
        # launcher.plugin_dirs left out: the kit's mod while the monitor is on, as docs/build/factory.toml.md says (the
        # review of #4: the code gave none, and every agent read "no heartbeat"); an explicit [] still means none
        if "plugin_dirs" not in (data.get("launcher") or {}):
            self.launcher["plugin_dirs"] = [MONITOR_MOD] if self.monitor.get("enabled") else []

        # agents: one table per stem, plus the core agents the file leaves out
        agents = data.get("agents", {})
        if not isinstance(agents, dict):
            raise ConfigError("%s: agents is not a table of [agents.<stem>] tables" % self.path)
        # v19.2 (K6): every agent's subagents start without the parent's conversation unless this is true
        agents = dict(agents)
        self.fork_subagents = agents.pop("fork_subagents", False)
        if not isinstance(self.fork_subagents, bool):
            raise ConfigError("%s: agents.fork_subagents is true or false (false: subagents start clean)" % self.path)
        # v19.4 (K6): `factory check` warns of a session or a subagent that started larger than this (None: never)
        self.start_size_warn = agents.pop("start_size_warn", None)
        if self.start_size_warn is not None and (not isinstance(self.start_size_warn, int)
                                                 or isinstance(self.start_size_warn, bool) or self.start_size_warn < 1):
            raise ConfigError("%s: agents.start_size_warn is a whole number of tokens, 1 or more (leave it out for no "
                              "warning)" % self.path)
        pattern = re.compile(r"^(?:%s)$" % data.get("naming", {}).get("stem_pattern", "[a-z][a-z0-9_]{0,63}"))
        core_dirs = {"vault": self.layout["vault"],
                     "planner": os.path.normpath(os.path.join(self.layout["factory"], "planner")),
                     "inspector": os.path.normpath(os.path.join(self.layout["factory"], "inspector"))}
        tables = {}
        self.retired, self.retired_lines = {}, []        # v19.3 (K10)
        if "trade" in data:                              # v2.0.0 (part 4, K1): read by nobody, it would change nothing and say nothing
            raise ConfigError("%s: [trade] is a table of v21 and before: v2.0.0 calls a trade a room; write [room]" % self.path)
        for stem, entry in agents.items():
            if not isinstance(entry, dict):
                raise ConfigError("%s: agents.%s is not a table" % (self.path, stem))
            kind = entry.get("type", stem if stem in CORE or stem in RETIRED_TYPES else None)
            if kind in RETIRED_TYPES:
                self.retired[stem] = dict(entry, type=kind, dir=entry.get("dir", os.path.normpath(
                    os.path.join(self.layout["factory"], stem)) if stem == kind else stem))
                self.retired_lines.append("agents.%s: the %s was retired in %s; the kit starts it and writes to it "
                                          "nothing, and its folder and mailbox stay" % (stem, kind, RETIRED_TYPES[kind]))
                continue
            if kind == "specialist":
                raise ConfigError('%s: agents.%s.type is "specialist", which v10 retired: a specialist is a room whose crew '
                                  'is one repository. Write type = "room"' % (self.path, stem))
            if kind == "trade":                            # v2.0.0 (part 4, K1)
                raise ConfigError('%s: agents.%s.type is "trade", which v2.0.0 calls a room: write type = "room". A factory of the kit\'s first '
                                  'generation (v21 and before) is not brought over: v2.0.0 is installed fresh, in new folders (`factory init`)' % (
                                      self.path, stem))
            if kind not in TYPES:
                raise ConfigError("%s: agents.%s.type is %r; expected one of %s" % (self.path, stem, kind, ", ".join(TYPES)))
            tables[stem] = dict(entry, type=kind)
        for kind in CORE:
            named = [s for s, e in tables.items() if e["type"] == kind]
            if len(named) > 1:
                raise ConfigError("%s: more than one %s (%s)" % (self.path, kind, ", ".join(named)))
        implicit = {}
        for kind in CORE:
            if not any(e["type"] == kind for e in tables.values()):
                if kind in tables:
                    raise ConfigError("%s: the %s's default stem %r is a %s here; give the %s a table of its own"
                                      % (self.path, kind, kind, tables[kind]["type"], kind))
                implicit[kind] = {"type": kind}
        self.agents = {}
        for stem, entry in list(implicit.items()) + list(tables.items()):
            kind = entry["type"]
            if not pattern.match(stem):
                raise ConfigError("%s: agent stem %r does not match naming.stem_pattern" % (self.path, stem))
            if not naming.STEM_RE.fullmatch(stem):       # v2.0.0 (K2): it is a task's last part
                raise ConfigError("%s: agent stem %r reads as a number of the board's (t2, wo7, q4, run5, gap6, r1): name the agent "
                                  "otherwise" % (self.path, stem))
            if stem == self.layout["runs"]:
                raise ConfigError("%s: agent stem %r is the run-request queue's folder (layout.runs)" % (self.path, stem))
            if stem == ISSUES:
                raise ConfigError("%s: agent stem %r is the millwright's mailbox; name the agent otherwise" % (self.path, stem))
            also = entry.get("also_dirs", [])
            if not isinstance(also, list) or not all(isinstance(x, str) and x for x in also):
                raise ConfigError("%s: agents.%s.also_dirs is not a list of paths" % (self.path, stem))
            directory = entry.get("dir", core_dirs.get(kind, stem))
            if not isinstance(directory, str) or not directory:
                raise ConfigError("%s: agents.%s.dir is empty" % (self.path, stem))
            model, context = TYPE_DEFAULTS[kind]
            context = entry.get("context", context)
            if type(context) is not int or not CONTEXT_MIN <= context <= CONTEXT_MAX:
                raise ConfigError("%s: agents.%s.context %r is not a whole number from %d to %d: Claude Code takes the "
                                  "window only there and ignores any other in silence" % (
                                      self.path, stem, context, CONTEXT_MIN, CONTEXT_MAX))
            env = entry.get("env", "auto" if kind == "room" else "-")
            if env == "auto" and kind != "room":         # v2.0.0 (part 2, K2): an environment of the kit's is built for a room
                raise ConfigError("%s: agents.%s.env: \"auto\" is a room's, whose environment the kit builds from the list of versions; "
                                  "name one, or \"-\" for none" % (self.path, stem))
            if "branch" in entry:                        # v2.0.0 (part 2, K1)
                raise ConfigError("%s: agents.%s.branch: a branch is a space's now: write it in [spaces.<name>]" % (self.path, stem))
            if "places" in entry and (kind not in ("room", "inspector") or type(entry["places"]) is not int or entry["places"] < 1):
                raise ConfigError("%s: agents.%s.places is a whole number, 1 or more: the places a room has of its own, or the inspector for "
                                  "inspection" % (self.path, stem))
            aliases = entry.get("aliases", [])
            if not isinstance(aliases, list) or not all(isinstance(x, str) and x for x in aliases):
                raise ConfigError("%s: agents.%s.aliases is not a list of names" % (self.path, stem))
            # v15 (K6): a room's subagent's model, {subagent: model}; the definitions as released when unset
            subs = entry.get("subagent_models", {})
            names = subagents_of(kind)                  # v17.6: each type's own subagents; none, refused
            if not isinstance(subs, dict) or any(k not in names or v not in SUBAGENT_MODELS for k, v in subs.items()):
                raise ConfigError("%s: agents.%s.subagent_models is not a table of a %s's subagents (%s) to a model (%s)"
                                  % (self.path, stem, kind, ", ".join(names) or "it has none", ", ".join(SUBAGENT_MODELS)))
            # v19.3 (K1): the planner runs on demand, started fresh for one job a session; every other agent is standing
            standing = entry.get("standing", kind not in FOR_ONE_JOB)
            if not isinstance(standing, bool):
                raise ConfigError("%s: agents.%s.standing is true or false" % (self.path, stem))
            if kind in FOR_ONE_JOB and standing:
                raise ConfigError("%s: agents.%s.standing: the %s is started fresh for one job a session and "
                                  "stopped when its work is filed; it is never a standing session" % (self.path, stem, kind))
            self.agents[stem] = dict(entry, type=kind, dir=directory, also_dirs=list(also), subagent_models=dict(subs),
                                     standing=standing,
                                     kind=entry.get("kind", kind), aliases=list(aliases),
                                     all_correspondence=bool(entry.get("all_correspondence", kind == "vault")),
                                     model=entry.get("model", model), context=context,
                                     env=env, poke=bool(entry.get("poke", True)))
        self.spaces = self.spaces_table(data.get("spaces", {}), data)
        if "closed" in data or set(self.section(data, "reach")) - {"closed"}:       # a plan says [closed] paths: here that would close nothing
            raise ConfigError('%s: what is closed to every agent is [reach] closed = ["~/old-store"], and nothing else is read' % self.path)
        self.closed = self.closed_paths(self.section(data, "reach"))
        self.vault_stem, self.planner, self.inspector = (
            next(s for s, a in self.agents.items() if a["type"] == kind) for kind in CORE)
        # v19.3 (K10): the gate's letter goes to the owner unless the file names an agent (it went to the orchestrator)
        self.gate.setdefault("escalate_to", None)
        gone = self.gate["escalate_to"]
        if isinstance(gone, str) and gone in self.retired:     # the review of #45 (planner 10): never an unread mailbox
            self.retired_lines.append("gate.escalate_to: %s, the %s, was retired in %s; the gate's letter goes to the "
                                      "owner" % (gone, self.retired[gone]["type"],
                                                 RETIRED_TYPES[self.retired[gone]["type"]]))
            self.gate["escalate_to"] = None
        # v14 (K2): the issues mailbox is the millwright's inbox; a factory has at most one millwright
        millwrights = [s for s, a in self.agents.items() if a["type"] == "millwright"]
        if len(millwrights) > 1:
            raise ConfigError("%s: more than one millwright (%s); the issues mailbox has one reader" % (self.path, ", ".join(millwrights)))
        self.millwright = millwrights[0] if millwrights else None
        desks = [s for s, a in self.agents.items() if a["type"] == "desk"]      # v2.0.0 (part 5, K2): at most one too
        if len(desks) > 1:
            raise ConfigError("%s: more than one desk (%s); a notice is worded once" % (self.path, ", ".join(desks)))
        self.desk_stem = desks[0] if desks else None
        self.desk = self.section(data, "desk")
        if not (self.desk["day_line"] == "" or re.fullmatch(r"([01][0-9]|2[0-3]):[0-5][0-9]", self.desk["day_line"])):
            raise ConfigError("%s: desk.day_line is a time of day, HH:MM in the project's time zone (\"18:00\"), or \"\" for "
                              "no line" % self.path)
        for key, lo, hi in (("settle_minutes", 0, 60), ("wait_minutes", 0, 1440), ("session_minutes", 1, 240)):
            if type(self.desk[key]) is not int or not lo <= self.desk[key] <= hi:
                raise ConfigError("%s: desk.%s is a whole number from %d to %d" % (self.path, key, lo, hi))
        self.fresh = self.section(data, "fresh")             # v16.7 (K3)
        f = self.fresh
        if not isinstance(f.get("enabled"), bool):
            raise ConfigError("%s: fresh.enabled is true or false" % self.path)
        for key, lo, hi in (("threshold", 1000, CONTEXT_MAX), ("idle_minutes", 1, 1440)):
            if type(f.get(key)) is not int or not lo <= f[key] <= hi:
                raise ConfigError("%s: fresh.%s is a whole number from %d to %d" % (self.path, key, lo, hi))
        f_given = data.get("fresh") or {}
        self.fresh_given = dict(f_given) if isinstance(f_given, dict) else {}   # v19.2 (K6): what the file sets
        self.fresh_types = {}
        for kind, base in FRESH_TYPES.items():
            own = dict(base, **({"idle_minutes": f["idle_minutes"], "threshold": f["threshold"]} if kind == "room" else {}))
            own.update(self.fresh_table(f.get(kind), "fresh.%s" % kind))
            self.fresh_types[kind] = own
        for key in list(f):
            if key in RETIRED_TYPES and isinstance(f[key], dict):
                self.retired_lines.append("fresh.%s: the %s was retired in %s; the table is ignored" % (
                    key, key, RETIRED_TYPES[key]))
                continue
            if isinstance(f[key], dict) and key not in FRESH_TYPES:
                raise ConfigError("%s: fresh.%s: the fresh pass restarts a room, the vault or the "
                                  "inspector, never a %s" % (self.path, key, key))
        for stem, a in self.agents.items():
            self.fresh_table(a.get("fresh"), "agents.%s.fresh" % stem)
        if isinstance(f.get("agents"), list):        # the review of #45 (planner 10): a retired agent, dropped
            gone = [a for a in f["agents"] if a in self.retired]
            for a in gone:
                self.retired_lines.append("fresh.agents: %s, the %s, was retired in %s; dropped from the list" % (
                    a, self.retired[a]["type"], RETIRED_TYPES[self.retired[a]["type"]]))
            f["agents"] = [a for a in f["agents"] if a not in self.retired]
        if f.get("agents") is not None and (not isinstance(f["agents"], list)
                                            or any(a not in self.agents for a in f["agents"])):
            raise ConfigError("%s: fresh.agents is a list of the agents' names (left out: every room)" % self.path)
        self.subagent_limits = self.subagent_limits_table(data.get("subagents", {}))    # v19.6 (K2)
        self.effort, self.subagent_effort = self.effort_table(data.get("effort", {}))     # v19.6 (K3)
        ic = data.get("idle_compaction", {}) or {}          # v17.9 (K2)
        if not isinstance(ic, dict):
            raise ConfigError("%s: idle_compaction is a table of [idle_compaction.<type>] tables" % self.path)
        self.idle_compaction_types = {}
        for kind, table in ic.items():
            if kind in RETIRED_TYPES:
                self.retired_lines.append("idle_compaction.%s: the %s was retired in %s; the table is ignored" % (
                    kind, kind, RETIRED_TYPES[kind]))
                continue
            if kind not in TYPES:
                raise ConfigError("%s: idle_compaction.%s: a table is by agent type (%s)" % (self.path, kind, ", ".join(TYPES)))
            self.idle_compaction_types[kind] = self.idle_compaction_table(table, "idle_compaction.%s" % kind)
        for stem, a in self.agents.items():
            self.idle_compaction_table(a.get("idle_compaction"), "agents.%s.idle_compaction" % stem)
        self.housekeeping = self.section(data, "housekeeping")     # v19.4 (K5)
        self.room = self.section(data, "room")
        for where, key in (("housekeeping", "every_days"), ("housekeeping", "minutes"), ("room", "log_lines")):
            v = getattr(self, where).get(key)
            if type(v) is not int or v <= 0:
                raise ConfigError("%s: %s.%s is a whole number above 0" % (self.path, where, key))
        self.halt = self.section(data, "halt")               # V20, the halt addendum (H3)
        if type(self.halt.get("grace_minutes")) is not int or self.halt["grace_minutes"] < 0:
            raise ConfigError("%s: halt.grace_minutes is a whole number, 0 or more" % self.path)
        self.repair = self.section(data, "repair")           # v2.0.0 (part 6, K1)
        for key in ("tries", "tries_days", "settle_minutes", "old_days"):
            if type(self.repair.get(key)) is not int or self.repair[key] <= 0:
                raise ConfigError("%s: repair.%s is a whole number above 0" % (self.path, key))
        self.board = self.section(data, "board")             # v19.1 (K3)
        if "extra_places_max" in self.board:                 # v2.0.0 (part 4, K3): a limit that stopped working is never passed over
            raise ConfigError("%s: board.extra_places_max is gone: a place is one running subagent now, and places.most is the most there ever are "
                              "(24; 0 for one order in work an agent). Take the line out" % path)
        for key in ("place_step", "shortfall_minutes"):      # ... (K5): set for the old rule, which reckoned in points
            if key in self.board:
                self.retired_lines.append("board.%s: gone in v2.0.0; how many places there are goes by what one costs, one more or less each "
                                          "places.move_minutes, and places.most is the limit" % key)
        for key in ("held_limit_hours", "denial_note_words", "where_stopped_words", "verdict_wait_minutes",
                    "clear_owed_minutes", "stopped_minutes", "told_minutes", "text_words", "order_words",
                    "unfilled_minutes", "told_pick_minutes"):
            v = self.board.get(key)
            if type(v) is not int or v <= 0:
                raise ConfigError("%s: board.%s is a whole number above 0" % (self.path, key))
        v = self.board.get("denials_before_stuck")
        if type(v) is not int or v < 1:                      # the second review of #44 (F12)
            raise ConfigError("%s: board.denials_before_stuck is a whole number, 1 or more: how many denials go back to "
                              "the agent before the next makes the order stuck (not %r)" % (self.path, v))
        if type(self.board.get("own_copies")) is not bool:    # v2.0.0 (part 3, K1)
            raise ConfigError("%s: board.own_copies is true or false, not %r" % (self.path, self.board.get("own_copies")))
        for key in ("merges_before_stuck", "merge_minutes", "push_red_hours"):  # v2.0.0 (part 3, K2)
            v = self.board.get(key)
            if type(v) is not int or v < 1:
                raise ConfigError("%s: board.%s is a whole number, 1 or more, not %r" % (self.path, key, v))
        for key in ("burn_hours",):
            v = self.board.get(key)
            if type(v) not in (int, float) or v <= 0:
                raise ConfigError("%s: board.%s is a number above 0, not %r" % (self.path, key, v))
        if type(self.board.get("score")) is not bool:         # v21.2 (K1)
            raise ConfigError("%s: board.score is true or false (false: v21's job list and refusals), not %r" % (
                self.path, self.board.get("score")))
        if type(self.board.get("finish_before_clear")) is not bool:      # v21.5 (K2)
            raise ConfigError("%s: board.finish_before_clear is true or false, not %r" % (
                self.path, self.board.get("finish_before_clear")))
        for key in SCORE_POINTS:
            v = self.board.get(key)
            if type(v) is not int or v < 0:
                raise ConfigError("%s: board.%s is a whole number of points, 0 or more, not %r" % (self.path, key, v))
        v = self.board.get("inspector_rulings")              # v21.2 (K2)
        if v is not None and (type(v) is not int or v < 1):
            raise ConfigError("%s: board.inspector_rulings is a whole number, 1 or more: the most reports the inspector "
                              "rules at once (unset: every place holding one), not %r" % (self.path, v))
        self.check_inspections()
        budget = self.board.get("order_budget")
        if budget is not None and (not isinstance(budget, dict) or any(
                k not in ORDER_KINDS or type(v) is not int or v <= 0 for k, v in budget.items())):
            raise ConfigError("%s: board.order_budget is a table of tokens by kind of order (%s), each a whole number "
                              "above 0: [board.order_budget] code = 400000" % (self.path, ", ".join(ORDER_KINDS)))
        if self.board.get("tests_and_code") not in ("two", "one"):
            raise ConfigError('%s: board.tests_and_code is "two" (a tests order, then a code order) or "one"' % self.path)
        may = dict(DEFAULTS["board"]["may"])
        given = (data.get("board") or {}).get("may") or {}
        if not isinstance(given, dict):
            raise ConfigError("%s: board.may is a table by agent type: [board.may] vault = [\"set\", ...]" % self.path)
        for kind, names in given.items():
            if kind in RETIRED_TYPES:
                self.retired_lines.append("board.may.%s: the %s was retired in %s; the row is ignored" % (
                    kind, kind, RETIRED_TYPES[kind]))
                continue
            if kind not in TYPES:
                raise ConfigError("%s: board.may.%s: a row is an agent type (%s)" % (self.path, kind, ", ".join(TYPES)))
            if not isinstance(names, list) or [n for n in names if n not in BOARD_COMMANDS]:
                raise ConfigError("%s: board.may.%s: a list of board commands (%s); not %s" % (
                    self.path, kind, ", ".join(BOARD_COMMANDS),
                    ", ".join(repr(n) for n in (names if isinstance(names, list) else [names]) if n not in BOARD_COMMANDS)))
            may[kind] = list(names)
        self.board["may"] = may
        self.spec = self.section(data, "spec")               # v19.3 (K7)
        if self.spec.get("requirement_form") not in ("refuse", "warn"):
            raise ConfigError('%s: spec.requirement_form is "refuse" (a requirement out of the form is refused) or '
                              '"warn" (reported and taken), not %r' % (self.path, self.spec.get("requirement_form")))
        self.places = self.section(data, "places")           # v2.0.0 (part 4, K3)
        for key in DEFAULTS["places"]:
            v, least = self.places.get(key), 0 if key == "most" else 1
            if type(v) is not int or v < least:
                raise ConfigError("%s: places.%s is a whole number, %d or more, not %r" % (self.path, key, least, v))
        self.floor = self.section(data, "floor")             # v18.2
        if not isinstance(self.floor.get("enabled"), bool):
            raise ConfigError("%s: floor.enabled is true or false" % self.path)
        if "orchestrator_idle_minutes" in self.floor:            # v19.3 (K1): the planner is stopped when its job is filed
            del self.floor["orchestrator_idle_minutes"]
            self.retired_lines.append("floor.orchestrator_idle_minutes: retired in v19.3 with the orchestrator; ignored")
        for key in ("stall_hours", "grounding_hours", "planner_restart_minutes"):
            v = self.floor.get(key)
            if isinstance(v, bool) or not isinstance(v, (int, float)) or v <= 0:
                raise ConfigError("%s: floor.%s is a number above 0" % (self.path, key))
        v = self.floor.get("planner_restarts")
        if isinstance(v, bool) or not isinstance(v, int) or v < 0:
            raise ConfigError("%s: floor.planner_restarts is a whole number, 0 or more" % self.path)
        self.planner_settings = self.section(data, "planner")  # v19.3 (K1)
        for key in ("spec_model", "orders_model"):
            if self.planner_settings.get(key) not in SUBAGENT_MODELS[:-1]:
                raise ConfigError("%s: planner.%s is one of %s, not %r" % (
                    self.path, key, ", ".join(SUBAGENT_MODELS[:-1]), self.planner_settings.get(key)))
        v = self.planner_settings.get("settle_minutes")
        if type(v) is not int or not 1 <= v <= 1440:
            raise ConfigError("%s: planner.settle_minutes is a whole number of minutes from 1 to 1440: spec commits "
                              "this close make one job (not %r)" % (self.path, v))
        self.watch = self.section(data, "watch")             # v16.8 (K1)
        w = self.watch
        for key in ("mail_enabled", "open_enabled"):
            if not isinstance(w.get(key), bool):
                raise ConfigError("%s: watch.%s is true or false" % (self.path, key))
        for key, lo, hi in (("room_notice_minutes", 1, 60), ("room_restart_minutes", 4, 120), ("room_silent_minutes", 5, 1440),    # v2.0.0 (part 4, K6)
                            ("mail_minutes", 1, 1440), ("mail_pokes", 1, 50), ("open_minutes", 1, 1440),
                            ("reports_per_day", 0, 100), ("answer_minutes", 1, 1440), ("silent_minutes", 1, 1440), ("notice_minutes", 1, 1440),
                            ("log_days", 1, 3650)):
            if type(w.get(key)) is not int or not lo <= w[key] <= hi:
                raise ConfigError("%s: watch.%s is a whole number from %d to %d" % (self.path, key, lo, hi))
        if w["room_restart_minutes"] < w["room_notice_minutes"] + 3:
            raise ConfigError("%s: watch.room_restart_minutes is at least 3 more than watch.room_notice_minutes: a room told to go on needs the time "
                              "to" % self.path)
        stuck_at = w["mail_minutes"] * w["mail_pokes"]       # the review of #24 (item 3): silence judged first
        if w["answer_minutes"] > stuck_at:
            raise ConfigError("%s: watch.answer_minutes (%d) is at most mail_minutes x mail_pokes (%d x %d = %d): past it, "
                              "a letter goes stuck before its agent is known to be silent" % (
                                  self.path, w["answer_minutes"], w["mail_minutes"], w["mail_pokes"], stuck_at))
        morning = w.get("morning")                            # v17.4 (K2)
        if not isinstance(morning, str) or not re.fullmatch(r"([01][0-9]|2[0-3]):[0-5][0-9]", morning):
            raise ConfigError("%s: watch.morning is a time of day, HH:MM in the project's time zone (\"08:00\")" % self.path)
        share = w.get("alarm_share")
        if type(share) not in (int, float) or not 0 < share <= 1:
            raise ConfigError("%s: watch.alarm_share is a number above 0 and at most 1" % self.path)
        w["alarm_share"] = float(share)
        cmd = w.get("alarm_cmd")
        if cmd is not None and (not isinstance(cmd, list) or not cmd or not all(isinstance(c, str) and c for c in cmd)):
            raise ConfigError("%s: watch.alarm_cmd is a list: the command, then its arguments (run without a shell, the "
                              "alarm's line added as the last argument)" % self.path)
        self.check_owner_mailbox("mailbox" in owner)

    def check_tracker(self):
        """v2.0.0 (part 5, K1): [tracker], whole or refused: a wrong table found here is one never found by a post."""
        t = self.tracker

        def no(what):
            raise ConfigError("%s: tracker.%s (docs/tracker.md)" % (self.path, what))
        tools = self.at_root(self.layout["tools_dir"])
        # a refusal never repeats what may be the key itself, put in the wrong place
        t.setdefault("key_file", self.layout["tools_dir"] + "/tracker/tracker.key")
        if not (isinstance(t["key_file"], str) and os.path.dirname(os.path.realpath(self.at_root(t["key_file"]))) ==
                os.path.join(os.path.realpath(tools), "tracker")):
            no("key_file is a file in <layout.tools_dir>/tracker, the folder the read hook closes to every agent")
        import never_served
        if not never_served.secret_name(os.path.basename(t["key_file"])):
            no("key_file is a name the factory's MCP server never serves, like tracker.key")
        for key in t:
            if key not in DEFAULTS["tracker"] and key != "key_file" and key not in TRACKER_OPS:
                no("%s is no setting of the tracker's" % key)
        for key, least, most in (("timeout_seconds", 1, 600), ("mail_after_minutes", 0, 1440)):
            if not least <= t[key] <= most:
                no("%s %r is a number from %d to %d" % (key, t[key], least, most))
        if not all(isinstance(o, str) and o.strip() for o in t["owners"]):
            no("owners is a list of names, as the tracker gives them")
        if t["key_header"] and not re.fullmatch(r"[A-Za-z0-9!#$%&'*+.^_`|~-]+", t["key_header"]):
            no("key_header is a header name, like Authorization")
        if not (t["key_value"].isascii() and t["key_value"].isprintable()):
            no("key_value is one line of plain characters, {key} where the key goes")
        if t["adapter"] is None:
            if len(t) > len(DEFAULTS["tracker"]) + 1 or t["url"] is not None:
                no("adapter is not set, and the rest of the table is: set adapter = \"mcp\", or take the table out")
            return
        if not (t["key_header"] and "{key}" in t["key_value"] or "{key}" in (t["url"] or "")):
            no("key_value has no {key}, nor has url: the key itself is in its own file, never here")
        if t["adapter"] != "mcp":
            no("adapter is \"mcp\", an MCP server over HTTP: the one adapter the kit has")
        from urllib.parse import urlsplit
        try:
            url = urlsplit(t["url"] or "")
            host, _ = url.hostname, url.port
        except ValueError:
            host = None
        if not host or not t["url"].isascii() or not t["url"].isprintable() or " " in t["url"] or set("@{") & set(url.netloc) or url.fragment:
            no("url is the tracker's address, like https://tracker.example.invalid/mcp")
        if url.scheme != "https" and not (url.scheme == "http" and host in ("127.0.0.1", "::1", "localhost")):
            no("url is https: the key goes over it (plain http only to this machine's own address)")
        for name in ("progress", "notice", "takedown"):
            if name not in t:
                no("%s is required: [tracker.%s] with its tool and args" % (name, name))
        given = [n for n in ("deliveries", "fetch", "close") if n in t]
        if given and len(given) < 3 or "refuse" in t and not given:
            no("deliveries, fetch and close come together or not at all (refuse only with them)")
        for name in TRACKER_OPS:
            if name in t:
                self.check_tracker_op(name, t[name], *TRACKER_OPS[name], no=no)
        if "id" in tracker_names(t["takedown"]["args"]) and "id" not in t["notice"]:
            no("notice needs id, the path in its answer to what [tracker.takedown] calls {id}")
        if "key" in tracker_names(t["takedown"]["args"]) and "key" not in tracker_names(t["notice"]["args"]):
            no("notice.args must use {key} for [tracker.takedown] to name it by")

    @staticmethod
    def check_tracker_op(name, op, may, must, paths, more, no):
        if not isinstance(op, dict):
            no("%s is a table: [tracker.%s] with its tool and args" % (name, name))
        finds = name in TRACKER_FINDS
        for key in op:
            if key not in ("tool", "args") + paths + more + (("find",) if finds else ()):
                no("%s.%s is no setting of it" % (name, key))
        op.setdefault("args", {})
        if not isinstance(op.get("tool"), str) or not op["tool"]:
            no("%s.tool is the name of one of the tracker's tools" % name)
        if not isinstance(op["args"], dict):
            no("%s.args is a table: what the tool is given" % name)
        if not tracker_sends(op["args"]):
            no("%s.args holds a date, a time or no number at all: put it in quotes" % name)
        used = tracker_names(op["args"])
        if used - set(may):
            no("%s.args uses {%s}; it may use %s" % (name, "}, {".join(sorted(used - set(may))),
                                                    ", ".join("{%s}" % n for n in may) or "none"))
        if must and not used & set(must):
            no("%s.args must use %s" % (name, " or ".join("{%s}" % n for n in must)))
        for key in paths + more:
            if key in paths and key not in op or key in op and not (isinstance(op[key], str) and op[key]):
                no("%s.%s is the path of it in the tool's answer, like task.id" % (name, key))
        if finds and "find" in op:
            find = op["find"]
            if not (isinstance(find, dict) and "find" not in find):
                no("%s.find is a table: tool, args and id" % name)
            Config.check_tracker_op(name + ".find", find, ("key",), ("key",), ("id",), (), no)
            if "key" not in used:
                no("%s.args must use {key} for find to look for it" % name)

    def check_version(self, project):
        """v2.0.0 (part 1, K7): the version the project arrives with, and what the owner wants of its 1.0.0."""
        self.version, self.version_one = project.get("version", "0.0.0"), project.get("version_one", [])
        if naming.version_key(self.version) is None:
            raise ConfigError('%s: project.version is three numbers, like "0.3.0": the version the project arrives with, not %r' % (
                self.path, self.version))
        if not isinstance(self.version_one, list) or [w for w in self.version_one if not isinstance(w, str) or not w.strip()
                                                      or "\n" in w]:
            raise ConfigError("%s: project.version_one is a list of what 1.0.0 needs, each a requirement's ID or a sentence, not %r" % (
                self.path, self.version_one))

    def check_owner_mailbox(self, given):
        """Review 1 of v20.1 (finding 7): the owner's mailbox is no box another reader takes, and, when unset, the
        cleaning K3 does moves no letters out of sight. One line each, a ConfigError."""
        mine = self.owner_mailbox
        taken = [(ISSUES, "the millwright's issues box"), (self.layout["broadcast"], "the broadcast box (layout.broadcast)"),
                 (self.layout["runs"], "the run-request queue (layout.runs)")]
        taken += [(self.mailbox(s), "agent %s's mailbox" % s) for s in sorted(self.agents)]
        for box, whose in taken:
            if mine == box:
                raise ConfigError("%s: [owner] mailbox %r is %s: set [owner] mailbox to a name of its own, a stem "
                                  "(lowercase letters, digits and _)" % (self.path, mine, whose))
        if not naming.STEM_RE.fullmatch(mine):                    # v2.0.0 (K2): it is the last part of a task of the owner's own
            import mailnames
            could = mailnames.stem(mine)
            raise ConfigError("%s: [owner] mailbox %r is no stem (a lowercase letter, then letters, digits and _, not a number of the "
                              "board's like t2), and no letter or task could carry it: set [owner] mailbox to one%s" % (
                                  self.path, mine, ", like %s" % could if could and naming.STEM_RE.fullmatch(could) else ""))
        old = self.owner.lower()
        if not given and old != mine:
            mail = self.correspondence
            if os.path.isdir(os.path.join(mail, old)) and not os.path.isdir(os.path.join(mail, mine)):
                raise ConfigError("%s: [owner] mailbox is unset and the owner's letters are in %r, the name lowercased, "
                                  "while v20.1 reads %r, the name made a stem: rename the folder %s to %s, or set "
                                  "[owner] mailbox" % (self.path, os.path.join(mail, old), os.path.join(mail, mine),
                                                       old, mine))

    @staticmethod
    def table(data, name):
        value = data.get(name)
        if not isinstance(value, dict):
            raise ConfigError("no [%s] table" % name)
        return value

    def text(self, table, key, section):
        value = table.get(key)
        if not isinstance(value, str) or not value:
            raise ConfigError("%s: %s.%s is required" % (getattr(self, "path", "factory.toml"), section, key))
        return value

    @staticmethod
    def section(data, name):
        merged = dict(DEFAULTS.get(name, {}))
        merged.update(data.get(name, {}) or {})
        return merged

    def weights_table(self, weights, lifetime):
        """v19.6 (K4): monitor.token_weights over the kit's (a kind left out keeps its default; the single `cache_write`
        of v15 to v19.5 weighs both lifetimes unless one is given) and monitor.cache_lifetime over the kit's."""
        kit = DEFAULTS["monitor"]
        out, life = dict(kit["token_weights"]), dict(kit["cache_lifetime"])
        if weights is not None and not isinstance(weights, dict):
            raise ConfigError("%s: monitor.token_weights is a table of %s" % (self.path, ", ".join(out)))
        weights = dict(weights or {})
        if "cache_write" in weights:
            out["cache_write_5m"] = out["cache_write_1h"] = weights.pop("cache_write")
        for k, v in weights.items():
            if k not in out:
                raise ConfigError("%s: monitor.token_weights.%s is not a kind of token: the kinds are %s" % (
                    self.path, k, ", ".join(out)))
            out[k] = v
        for k, v in out.items():
            if type(v) not in (int, float) or v < 0:
                raise ConfigError("%s: monitor.token_weights.%s %r is a number, 0 or more" % (self.path, k, v))
        if lifetime is not None and not isinstance(lifetime, dict):
            raise ConfigError('%s: monitor.cache_lifetime is a table: agent and subagent, each "5m" or "1h"' % self.path)
        for k, v in (lifetime or {}).items():
            if k not in life:
                raise ConfigError('%s: monitor.cache_lifetime.%s is not a setting: agent and subagent, each "5m" or '
                                  '"1h"' % (self.path, k))
            if v not in ("5m", "1h"):
                raise ConfigError('%s: monitor.cache_lifetime.%s %r is "5m" or "1h", the two lifetimes Claude Code '
                                  "documents for a cache write" % (self.path, k, v))
            life[k] = v
        return out, life

    def check_inspections(self):
        """v22.2 (K1, K3, K4): the inspection's settings, refused when they could not be gone by."""
        v = self.board.get("answer_words")
        if type(v) is not int or v < 50:
            raise ConfigError("%s: board.answer_words is a whole number, 50 or more: the words an order-inspector's "
                              "answer may run to, not %r" % (self.path, v))
        v = self.board.get("page_words")
        if type(v) is not int or v < 100:
            raise ConfigError("%s: board.page_words is a whole number, 100 or more: the words a space's page may run to, not %r" % (
                self.path, v))
        if "strict_paths" in self.board:                  # v2.0.0 (part 2, K1)
            raise ConfigError("%s: board.strict_paths: the paths that always count as strict are a space's now: write `strict` in "
                              "[spaces.<name>], and the vault's in board.vault_strict" % self.path)
        self.strict_list("board.vault_strict", self.board["vault_strict"])
        given, kit = self.board["second_look_denies"], DEFAULTS["board"]["second_look_denies"]
        wrong = [g for g in given if g not in kit]
        if wrong:
            raise ConfigError("%s: board.second_look_denies: %r is none of %s" % (self.path, wrong[0], ", ".join(kit)))
        for key, low in (("punch_limit", 0), ("replacements_before_question", 0), ("phase_check_points", 1)):    # v22.3
            if type(self.board[key]) is not int or self.board[key] < low:
                raise ConfigError("%s: board.%s is a whole number, %d or more, not %r" % (self.path, key, low, self.board[key]))
        if self.board["punch_stall_hours"] <= 0:
            raise ConfigError("%s: board.punch_stall_hours is over 0, not %r" % (self.path, self.board["punch_stall_hours"]))

    def strict_list(self, key, strict):
        if not isinstance(strict, list) or [p for p in strict if not isinstance(p, str) or not p.strip().strip("/")
                                            or p.strip().startswith("/") or ".." in p.split("/")]:
            raise ConfigError('%s: %s is a list of paths inside that repository, like ["store/", "*.sql"], not %r' % (self.path, key, strict))

    def closed_paths(self, table):
        """v2.0.0 (part 6, K2): [reach] closed, as absolute paths. None of them holds this factory, or a part it works in."""
        closed = table["closed"]
        if not isinstance(closed, list) or not all(isinstance(p, str) and p.strip() for p in closed):
            raise ConfigError('%s: reach.closed is a list of paths, like ["~/old-store", "/srv/other"], not %r' % (self.path, closed))
        out = [self.at_root(p) for p in closed]
        unset = [p for p, at in zip(closed, out) if "$" in at]
        if unset:                                 # it would close a folder of that very name, and nothing else
            raise ConfigError("%s: reach.closed names %s, and that variable is not set here: write the path out" % (self.path, ", ".join(unset)))
        wild = [p for p, at in zip(closed, out) if re.search(r"[*?]", p) or not os.path.lexists(at) and any(
            glob.glob(one) for one in braces(at) if one != at or "[" in at)]
        if wild:                                  # a path is compared letter by letter; [2019] may well be in the name of a folder, here or not
            raise ConfigError("%s: reach.closed names %s: a closed path has no wildcard, so name each folder, or the one that holds them" % (
                self.path, ", ".join(wild)))
        for name, folder in self.mcp["file_roots"].items():
            at = self.at_root(folder)
            for p in out:
                if any(b == a or b.startswith(a.rstrip(os.sep) + os.sep) for a, b in ((p, os.path.normpath(at)), (os.path.realpath(p), os.path.realpath(at)))):
                    raise ConfigError("%s: mcp.file_roots.%s serves %s, which reach.closed closes: take one of them out" % (self.path, name, folder))
        mail = [p for p in out if any((b + os.sep).startswith(a.rstrip(os.sep) + os.sep) for a, b in (
            (os.path.normpath(self.correspondence), p), (os.path.realpath(self.correspondence), os.path.realpath(p))))]
        if mail:
            raise ConfigError("%s: reach.closed names %s, in the mail folder, which every agent works in: nothing there can be closed" % (
                self.path, ", ".join(mail)))
        own = {"the factory's folder": self.root, "the vault": self.vault_dir, "the mail folder": self.correspondence,
               "factory.toml": self.path, "the tools folder": self.at_root(self.layout["tools_dir"]),
               "the folder of the orders' own copies": self.at_root(self.layout["copies_dir"])}
        own = list(own.items()) + [("the data folder", self.at_root(self.data_dir))] + [
            ("a folder of %s" % s, self.at_root(d)) for s, a in self.agents.items() for d in [a["dir"]] + a["also_dirs"]] + [
                ("the space %s" % n, s["dir"]) for n, s in self.spaces.items()]
        for p in out:
            for what, path in own:
                for a, b in ((p, os.path.normpath(path)), (os.path.realpath(p), os.path.realpath(path))):
                    if a == b or b.startswith(a.rstrip(os.sep) + os.sep):
                        raise ConfigError("%s: reach.closed names %s, which holds %s: nothing could work" % (self.path, p, what))
        return out

    def spaces_table(self, table, data):
        """v2.0.0 (part 2, K1): [spaces.<name>], one for each repository, each in the folder of one room. -> {name: its settings,
        `dir` as an absolute path}. Whether its folder is there is asked where it matters (bin/spaces.py)."""
        if not isinstance(table, dict):
            raise ConfigError("%s: spaces is a table of [spaces.<name>] tables" % self.path)
        out, plain = {}, {}
        for name, entry in table.items():
            where = "%s: spaces.%s" % (self.path, name)
            if not SPACE_RE.fullmatch(name) or not naming.STEM_RE.fullmatch(name.replace("-", "_")) or name in NO_SPACE or (
                    naming.kind_of(name) or naming.requirement_of(name)):         # t2-store is read as the task t2
                raise ConfigError("%s: a space's name is a lowercase letter, then letters, digits, - and _, 64 at most; no name of "
                                  "the board's, nor one that starts as one does (t2, wo7, p1-), nor %s" % (where, " or ".join(NO_SPACE)))
            if not isinstance(entry, dict):
                raise ConfigError("%s is not a table" % where)
            same = plain.setdefault(name.replace("-", "_"), name)
            if same != name:
                raise ConfigError("%s and spaces.%s are one name to a reader: give one of them another" % (where, same))
            wrong = sorted(set(entry) - set(SPACE_DEFAULTS) - {"room", "dir"})
            if wrong:
                raise ConfigError("%s.%s is not a setting (room, dir, %s)" % (where, wrong[0], ", ".join(SPACE_DEFAULTS)))
            space = dict(SPACE_DEFAULTS, **entry)
            room = space.get("room")
            if room not in self.agents or self.agents[room]["type"] != "room":
                raise ConfigError("%s is in no room: `room` is the stem of the agent that works there (%s), not %r" % (
                    where, ", ".join(s for s, a in self.agents.items() if a["type"] == "room") or "this factory has none", room))
            folder = space.setdefault("dir", os.path.join(self.agents[room]["dir"], name))
            if not isinstance(folder, str) or not folder.strip():
                raise ConfigError("%s.dir is a folder, relative to project.root" % where)
            space["dir"] = path = self._in_its_room(folder)
            holds = self.agent_of(path)
            if holds != room:
                raise ConfigError("%s.dir %s is not in the folder of its room, %s (%s)%s" % (
                    where, path, room, ", ".join(self.at_root(d) for d in [self.agents[room]["dir"]] + self.agents[room]["also_dirs"]),
                    ": it is %s's" % holds if holds else ""))
            vault = os.path.realpath(self.vault_dir)
            if path == vault or path.startswith(vault + os.sep):
                raise ConfigError("%s.dir %s is in the vault" % (where, path))
            for other, o in out.items():
                a, b = sorted((path, o["dir"]), key=len)
                if a == b or b.startswith(a + os.sep):
                    raise ConfigError("%s.dir %s and spaces.%s's %s are one inside the other: a space is one repository" % (
                        where, path, other, o["dir"]))
            branch = space["branch"]
            if not isinstance(branch, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*", branch) or ".." in branch:
                raise ConfigError("%s.branch %r is not a branch name (letters, digits, . _ / -)" % (where, branch))
            if space["test"] is not None and (not isinstance(space["test"], str) or not space["test"].strip()):
                raise ConfigError("%s.test is the command that runs its whole suite, as a line, not %r" % (where, space["test"]))
            if type(space["orders_at_once"]) is not int or space["orders_at_once"] < 1:
                raise ConfigError("%s.orders_at_once is a whole number, 1 or more, not %r" % (where, space["orders_at_once"]))
            for key in ("strict", "scan_allows"):
                self.strict_list("spaces.%s.%s" % (name, key), space[key])
            if space["own_copies"] is not None and type(space["own_copies"]) is not bool:
                raise ConfigError("%s.own_copies is true or false, not %r" % (where, space["own_copies"]))
            if space["remote"] is not None and (not isinstance(space["remote"], str) or not REMOTE_RE.fullmatch(space["remote"]) or ".." in space["remote"]):
                raise ConfigError("%s.remote is an https address (https://github.com/<owner>/<repository>.git) or a folder's absolute path, with no "
                                  "name or key in it. What is there is not said here: it may be a key" % where)
            same = next((n for n, x in out.items() if space["remote"] and x["remote"] and _place(x["remote"]) == _place(space["remote"])), None)
            if same:
                raise ConfigError("%s.remote is that of the space %s too, %s: each has a repository of its own" % (where, same, space["remote"]))
            source = space["source"]
            if source is not None and (not isinstance(source, list) or not all(
                    isinstance(x, str) and x.strip() and not os.path.isabs(x) and ".." not in x.split("/") for x in source)):
                raise ConfigError("%s.source is a list of the folders in it that its modules are imported from (like [\"src\"], or [\".\"]; "
                                  "[]: it has none), not %r" % (where, source))
            out[name] = dict(space, strict=list(space["strict"]), scan_allows=list(space["scan_allows"]))
        for name, space in out.items():
            on = space["relies_on"]
            if not isinstance(on, list) or any(not isinstance(x, str) or x not in out or x == name for x in on):
                raise ConfigError("%s: spaces.%s.relies_on is a list of other spaces (%s), not %r" % (
                    self.path, name, ", ".join(n for n in out if n != name) or "this factory has none", on))
            space["relies_on"] = list(on)
        top = os.path.normpath(self.at_root(self.layout["copies_dir"]))
        said = data.get("board")
        every = said.get("own_copies") is not False if isinstance(said, dict) else True       # the board's table is read later
        held = next((n for n, s in out.items() if (every if s["own_copies"] is None else s["own_copies"]) and (top + os.sep).startswith(s["dir"] + os.sep)), None)
        if held:
            raise ConfigError("%s: layout.copies_dir %s is in the folder of %s, a space: the copies are the kit's, in a folder of their own (or own_copies = false, "
                              "for that space or in [board]: its orders then work in its own folder, one at a time)" % (
                self.path, top, held))
        return out

    def _in_its_room(self, folder):
        """A space's folder as it is written, under the real folder of the agent it is in. A link further in is not followed, so
        one put there later stops that space (bin/spaces.py, why_not) and never the reading of factory.toml."""
        said = os.path.normpath(self.at_root(folder))
        tops = [os.path.normpath(self.at_root(d)) for a in self.agents.values() for d in [a["dir"]] + a["also_dirs"]]
        top = max((t for t in tops if said == t or said.startswith(t + os.sep)), key=len, default=None)
        return os.path.realpath(said) if top is None else os.path.realpath(top) + said[len(top):]

    def agent_of(self, path):
        """The agent whose folder holds this real path, the deepest first (as the fence reads it, session_agent), or None."""
        best = None
        for stem, a in self.agents.items():
            for d in [a["dir"]] + a["also_dirs"]:
                d = os.path.realpath(self.at_root(d))
                if (path == d or path.startswith(d + os.sep)) and (best is None or len(d) > best[0]):
                    best = (len(d), stem)
        return best[1] if best else None

    def subagent_limits_table(self, table):
        """v19.6 (K2): [subagents] (concurrent, depth) and its [subagents.<type>] tables. -> {type: {concurrent, depth}}
        for every type: a type's own table over the [subagents] keys over the kit's defaults (3 at once; depth 1, a
        subagent starts none; v22.2: the inspector's 2, TYPE_SUBAGENT_LIMITS)."""
        if not isinstance(table, dict):
            raise ConfigError("%s: subagents is a table of %s and [subagents.<type>] tables" % (
                self.path, ", ".join(SUBAGENT_LIMITS)))

        def checked(t, where):
            for key, value in t.items():
                if key not in SUBAGENT_LIMITS:
                    raise ConfigError("%s: %s.%s is not a setting (%s)" % (self.path, where, key, ", ".join(SUBAGENT_LIMITS)))
                if type(value) is not int or value < 1:
                    raise ConfigError("%s: %s.%s is a whole number, 1 or more" % (self.path, where, key))
            return t
        common = checked({k: v for k, v in table.items() if not isinstance(v, dict)}, "subagents")
        out = {kind: dict(SUBAGENT_LIMITS, **dict(TYPE_SUBAGENT_LIMITS.get(kind, {}), **common)) for kind in TYPES}
        for kind, own in table.items():
            if not isinstance(own, dict):
                continue
            if kind not in TYPES:
                raise ConfigError("%s: subagents.%s: a table is by agent type (%s)" % (self.path, kind, ", ".join(TYPES)))
            out[kind].update(checked(own, "subagents.%s" % kind))
        return out

    def check_gate(self):
        """The first review of #49 (gate 3): the pace's settings are refused when read, as effort levels are: a pace
        given as a string or a number, or a number out of its range, would silently keep the pace on or hold all week."""
        g = self.gate
        if not isinstance(g.get("pace"), bool):
            raise ConfigError("%s: gate.pace is true or false (false: the pace off; every limit is still read)" % self.path)
        if not isinstance(g.get("usage_check"), bool):
            raise ConfigError("%s: gate.usage_check is true or false (false: a hold lifts by the clock)" % self.path)
        for key, low, high in (("check_wait_seconds", 1, 600), ("check_minutes", 1, 1440)):
            if not _gate_number(g.get(key)) or not low <= g[key] <= high:
                raise ConfigError("%s: gate.%s is a number from %d to %d, not %r" % (self.path, key, low, high, g.get(key)))
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._\[\]-]*", g["check_model"]):
            raise ConfigError("%s: gate.check_model is a model's alias or name, not %r" % (self.path, g["check_model"]))
        for key in ("pace_lead", "owner_reserve", "pace_resume"):
            if not _gate_number(g.get(key)):
                raise ConfigError("%s: gate.%s is a number, 0 or more, not %r" % (self.path, key, g.get(key)))
        t = g.get("threshold")
        threshold = t if _gate_number(t) and 1 <= t <= 100 else 87
        if g["owner_reserve"] >= threshold:
            raise ConfigError("%s: gate.owner_reserve (%s) must be under gate.threshold (%s): at or over it, the pace's "
                              "ceiling is 0 and the factory would hold all week" % (self.path, g["owner_reserve"], threshold))

    def effort_table(self, table):
        """v19.6 (K3): [effort] (<type> = level) and its [effort.subagents.<type>] tables (<definition> = level).
        -> ({type: level} for every type, {type: {definition: level}} for every type's definitions), medium where
        unset. A level the CLI does not document is refused, and max for an agent (effortLevel does not take it)."""
        if not isinstance(table, dict):
            raise ConfigError("%s: effort is a table of <type> = level and [effort.subagents.<type>] tables" % self.path)

        def level(value, where, allowed):
            if value not in allowed:
                raise ConfigError("%s: %s is one of %s (the levels Claude Code documents for %s)" % (
                    self.path, where, ", ".join(allowed), "an agent's effortLevel" if allowed == AGENT_EFFORTS
                    else "a subagent's effort"))
            return value
        agents = {kind: EFFORT_DEFAULT for kind in TYPES}
        subs = {kind: {name: EFFORT_DEFAULT for name in subagents_of(kind)} for kind in TYPES}
        for key, value in table.items():
            if key == "subagents":
                if not isinstance(value, dict):
                    raise ConfigError("%s: effort.subagents is a table of [effort.subagents.<type>] tables" % self.path)
                for kind, own in value.items():
                    if kind not in TYPES or not isinstance(own, dict):
                        raise ConfigError("%s: effort.subagents.%s: a table is by agent type (%s)" % (
                            self.path, kind, ", ".join(TYPES)))
                    for name, v in own.items():
                        where = "effort.subagents.%s.%s" % (kind, name)
                        if name not in subs[kind]:
                            raise ConfigError("%s: %s: a %s has no subagent of that name (%s)" % (
                                self.path, where, kind, ", ".join(subagents_of(kind)) or "none"))
                        subs[kind][name] = level(v, where, SUBAGENT_EFFORTS)
            elif key in TYPES:
                agents[key] = level(value, "effort.%s" % key, AGENT_EFFORTS)
            else:
                raise ConfigError("%s: effort.%s is not a setting (an agent type: %s; or subagents)" % (
                    self.path, key, ", ".join(TYPES)))
        own = ((table.get("subagents") or {}).get("inspector") or {}).get("order-inspector")
        if own is None:                     # v22.2 (K1): the one that inspects works at the inspector's own effort
            subs["inspector"]["order-inspector"] = agents["inspector"]
        return agents, subs

    def fresh_table(self, table, where):
        """v17.8 (K2): a [fresh.<type>] or an agent's `fresh` table, checked. -> its numbers."""
        if table is None:
            return {}
        if not isinstance(table, dict):
            raise ConfigError("%s: %s is a table of %s" % (self.path, where, ", ".join(FRESH_RANGES)))
        for key, value in table.items():
            if key not in FRESH_RANGES:
                raise ConfigError("%s: %s.%s is not a setting (%s)" % (self.path, where, key, ", ".join(FRESH_RANGES)))
            lo, hi = FRESH_RANGES[key]
            if type(value) is not int or not lo <= value <= hi:
                raise ConfigError("%s: %s.%s is a whole number from %d to %d" % (self.path, where, key, lo, hi))
        return dict(table)

    def idle_compaction_table(self, table, where):
        """v17.9 (K2): an [idle_compaction.<type>] or an agent's `idle_compaction` table, checked. -> its settings."""
        if table is None:
            return {}
        if not isinstance(table, dict):
            raise ConfigError("%s: %s is a table of %s" % (self.path, where, ", ".join(IDLE_COMPACTION_KEYS)))
        for key, value in table.items():
            if key not in IDLE_COMPACTION_KEYS:
                raise ConfigError("%s: %s.%s is not a setting (%s)" % (self.path, where, key, ", ".join(IDLE_COMPACTION_KEYS)))
            if key == "enabled" and not isinstance(value, bool):
                raise ConfigError("%s: %s.enabled = %r: true or false" % (self.path, where, value))
            if key == "min_tokens" and (type(value) is not int or not IDLE_COMPACT_MIN <= value <= CONTEXT_MAX):
                raise ConfigError("%s: %s.min_tokens = %r is not a whole number from %d (the CLI's documented minimum; it "
                                  "raises a smaller one to it in silence) to %d" % (self.path, where, value,
                                                                                    IDLE_COMPACT_MIN, CONTEXT_MAX))
        return dict(table)

    def idle_compaction_for(self, stem, kind=None):
        """v17.9 (K2): what factory.toml sets for the agent's idle compaction: its type's table, then its own. {} unset."""
        a = self.agents.get(stem) or {}
        kind = a.get("type", kind)
        return dict(self.idle_compaction_types.get(kind, {}), **(a.get("idle_compaction") or {}))

    def baseline(self, stem):
        """v2.0.0 (part 4, K4): the places a room, or the inspection, has of its own; 0 for any other agent."""
        a = self.agents.get(stem) or {}
        key = {"room": "room", "inspector": "inspection"}.get(a.get("type"))
        return a.get("places") or self.places[key] if key else 0

    def fresh_for(self, stem):
        """v17.8 (K2): the fresh pass's numbers for one agent: its type's, then its own `fresh` table."""
        a = self.agents[stem]
        return dict(self.fresh_types.get(a["type"], FRESH_TYPES["room"]), **(a.get("fresh") or {}))

    def at_root(self, path):
        """An absolute path for a setting: relative to project.root unless absolute; ~ and $VARS expand."""
        expanded = os.path.expanduser(os.path.expandvars(path))
        return os.path.normpath(expanded if os.path.isabs(expanded) else os.path.join(self.root, expanded))

    def on_demand(self):
        """v18.2 (K7): the agents the floor pass starts and stops (not standing), while the pass is on."""
        return [s for s, a in self.agents.items() if not a.get("standing", True)] if self.floor.get("enabled") else []

    def for_one_job(self):
        """v2.0.0: the agents no bare start brings up and nothing keeps up: those the floor pass starts and stops, while it is on, and the desk
        always, which has nothing to do but its jobs. With the pass off any other is one that `factory up` starts."""
        mine = self.on_demand()
        return [s for s, a in self.agents.items() if s in mine or a["type"] == "desk"]

    def session(self, stem):
        """The tmux session (and `claude -n` name) of an agent: launcher.session_prefix + stem."""
        return self.launcher["session_prefix"] + stem

    def mailbox(self, stem):
        """An agent's own mailbox: its stem, but the millwright's is `issues` (v14, K2)."""
        return ISSUES if self.agents.get(stem, {}).get("type") == "millwright" else stem

    def own_mailboxes(self):
        """v2.0.0 (part 5, K5): the factory's own mailboxes, by folder name: its agents', the retired and old names'
        among them, the owner's, issues and the broadcast folder. Any other is an outside one."""
        return ({self.mailbox(s) for s in self.agents} | set(self.old_names())
                | {self.owner_mailbox, ISSUES, self.layout["broadcast"]})

    def old_names(self):
        """v17.3 (K4): {folder: the mailbox to use} for every name a letter may still be sent to by habit and that nothing
        delivers: each agent's aliases, and an agent's stem when its mailbox is another (the millwright's is issues). A
        name that is some agent's current mailbox is never an old one."""
        current = {self.mailbox(s) for s in self.agents}
        out = {}
        for stem, a in self.agents.items():
            box = self.mailbox(stem)
            for old in list(a.get("aliases") or []) + ([stem] if box != stem else []):
                if old not in current and old != self.owner_mailbox:
                    out[old] = box
        # the review of #45 (planner 7): a retired agent's mailbox is read by nothing; what it was sent goes to the vault
        to = self.mailbox(self.vault_stem) if getattr(self, "vault_stem", None) else None
        for stem, a in (getattr(self, "retired", None) or {}).items():
            for old in [a.get("mailbox") or stem] + list(a.get("aliases") or []):
                if to and old not in current and old != self.owner_mailbox:
                    out.setdefault(old, to)
        return out

    def env_name(self, stem):
        """The conda environment an agent runs in, or None: `auto` is the one in use for its room (bin/versions.py), <naming.env_prefix>
        <stem> until it has one; `-` is none."""
        spec = self.agents[stem]["env"]
        if spec in ("", "-"):
            return None
        if spec == "auto":
            try:
                with open(self.at_root(os.path.join(self.layout["tools_dir"], "versions", "state.json")), encoding="utf-8") as h:
                    return json.load(h)["now"]["rooms"][stem]
            except (FileNotFoundError, KeyError):
                pass
        return self.naming["env_prefix"] + stem if spec == "auto" else spec

    @property
    def correspondence(self):
        return self.at_root(self.layout["correspondence"])

    @property
    def vault_dir(self):
        return self.at_root(self.layout["vault"])

    @property
    def roots(self):
        return os.path.join(self.vault_dir, self.layout["roots_dir"])


def slug_of(path):
    """The directory name Claude Code gives a project under ~/.claude/projects/: separators and underscores become '-'."""
    return path.replace("/", "-").replace("_", "-")


def session_agent(config, environ=None, cwd=None, transcript=None):
    """-> the stem of the agent a Claude Code session is, or None: the one place the fence and the commands an agent
    runs decide it (the second review of #43). The session's project directory decides first ($CLAUDE_PROJECT_DIR);
    else the project slug in its transcript's path (the fence's: ~/.claude/projects/<slug>/<session>.jsonl); else the
    working directory (a command's: the fence never passes one, so an agent that cd's out of its folder is still that
    agent to it). Each is matched against every agent's dir and also_dirs; the deepest match wins. The first of the
    three that is given decides, a match or not."""
    environ = {} if environ is None else environ
    lanes = [(name, config.at_root(repo)) for name, a in config.agents.items() for repo in [a["dir"]] + a["also_dirs"]]
    project = environ.get("CLAUDE_PROJECT_DIR")
    if not (isinstance(project, str) and os.path.isabs(project)):
        project = None
    if project is None and not transcript and cwd:
        project = cwd
    if project is not None:
        project = os.path.realpath(project)
        best = None
        for name, repo in lanes:
            repo = os.path.realpath(repo)
            if (project == repo or project.startswith(repo + os.sep)) and (best is None or len(repo) > best[0]):
                best = (len(repo), name)
        return best[1] if best else None
    if isinstance(transcript, str) and transcript:
        slug = os.path.basename(os.path.dirname(transcript))
        best = None
        for name, repo in lanes:
            rs = slug_of(os.path.realpath(repo))
            if (slug == rs or slug.startswith(rs + "-")) and (best is None or len(rs) > best[0]):
                best = (len(rs), name)
        return best[1] if best else None
    return None


def load(path=None):
    """Read and check a factory.toml. Raises ConfigError."""
    where = locate(path)
    try:
        with open(where, "rb") as handle:
            data = tomllib.load(handle)
    except FileNotFoundError:
        raise ConfigError("no factory.toml at %s (set %s to point at it)" % (where, ENV)) from None
    except (OSError, tomllib.TOMLDecodeError) as problem:
        raise ConfigError("%s cannot be read: %s" % (where, problem)) from None
    return Config(data, where)
