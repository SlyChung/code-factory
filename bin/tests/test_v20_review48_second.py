#!/usr/bin/env python3
"""V20, the second review of #48 (package 10), the rehearsal half, and the install half's finding 2.

  1. (blocking) A factory whose session prefix is empty, the first factory's shape, made every --prefix refused
     ("would reach them"): "".startswith(x) and x.startswith("") are always true. The rehearsal is refused only when
     one of that factory's own sessions (its agents, the watcher, the MCP server, the monitor) starts with the
     rehearsal's prefix, which is when the rehearsal's sessions or its remove could reach them.
  2. (blocking) The second clone was not what ran: an agent's session took the tmux server's PATH, where `factory` is
     the one checkout install.sh linked, the real factory's. Each agent's command now puts its own kit's bin first on
     its PATH, so `factory board ...` in a rehearsal's session is the clone's. Make's "not started" line names the
     clone's own `factory` by its path, never a bare `factory` that would apply v20 to the real factory's checkout.
     And `apply kit` refuses to move a checkout another registered factory runs on at another release, naming it.
  7. `rehearsal.main()` imported (python3 -c "import rehearsal; rehearsal.main([...])") checked no caller: the check
     ran only under __main__. main() checks it itself.
  3. With no end stamped, the way back deleted every mail file the point did not have, unlisted: a letter filed after
     an install that stopped part way, or filed between a stop and a run again to the end. No mail file is ever
     deleted now: every file the mailboxes did not have moves to way-back-letters-<date>/, the install's own letter
     included, and the dry run names each.
  5. The kit went back to its branch by name, wherever that branch was now, and the last line named the recorded
     commit whatever HEAD was. It goes back to the old release's tag, detached (the recorded commit when there is no
     such tag), reads HEAD back and says where it is.
  4. The list left out commits in the crew repositories since the install (their orders go back on the board and
     are worked again), named the window's edits to an agent's .claude/ (the install's own, put back from the point)
     as lost pages, and, run again after a way back that stopped at sudo, listed the way back's own vault commit as
     some 400 pages committed since. Commits are named by repository; a .claude/ the point keeps is not work; the
     way back's own commit is not on the list.
  6/N11. Make's plan did not say that the rehearsal's own install makes the machine's dispatcher and managed
     settings v20's for every factory on it, or that remove does not put them back. It says both, when the rehearsal
     uses the machine's dispatch folder.
  N2. The planner's jobs ran on opus and sonnet in a rehearsal meant to run on haiku: [planner]'s two models are
     the cheapest too.
  N5. A make stopped before `factory init` could not be removed (its factory.toml did not load): remove takes the
     folder away and says it could not look for anything outside it.
  N6. Remove stopped every tmux session whose name began with the prefix: it stops the rehearsal's own sessions,
     by name.
  N7. Remove loaded whatever factory.toml the marker named: it refuses a marker whose settings are not the
     rehearsal's own folder's.
  N8. The way back put the machine's registry back whole, which dropped a factory registered since the install (a
     rehearsal made since): it puts back this factory's own entry and keeps every other factory's as it is now, and
     its plan names them.
  Install 2. The install took the pace's anchor silently from whatever the meter said: a stale reading became the
     anchor, and with none the week's usual line held the factory from its first pass, an order in flight before the
     upgrade included. The install now says where the week's line runs from; with no weekly reading, or one older
     than gate.hold_seconds, it says so and takes no anchor, and the watcher takes it at its first fresh reading.
     Until then the pace holds nothing (the owner's default, put to them with this change).
  N3. The denial row read "seen" when an order was denied more times than board.denials_before_stuck allows before
     it went stuck: the rule it checks was broken. It reads "seen to fail" then.

Run as an ordinary user, outside a Claude Code session's process tree (tests/run_detached.py):
    python3 -m unittest bin.tests.test_v20_review48_second
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v20_rehearsal as T  # noqa: E402

rehearsal = T.rehearsal


class EmptyPrefix(unittest.TestCase):
    """1. Beside a factory with session_prefix = "" (stems inspector, planner, vault; mcp; monitor)."""
    def setUp(self):
        self.m = T.Machine(self.addCleanup)
        with open(self.m.real_toml) as h:
            text = h.read()
        with open(self.m.real_toml, "w") as h:
            h.write(text.replace('session_prefix = "realfac-"', 'session_prefix = ""'))

    def why(self, prefix):
        return rehearsal.refusals(self.m.rh, prefix, (18776, 18777), self.m.dispatch, sessions=[],
                                  free=lambda p: True)

    def test_a_prefix_none_of_its_sessions_starts_with_is_let_through(self):
        for prefix in ("rehearsal-", "zz-unique-"):
            self.assertEqual(self.why(prefix), [], prefix)

    def test_a_prefix_one_of_its_sessions_starts_with_is_refused_naming_it(self):
        for prefix, session in (("vau", "vault"), ("plan", "planner"), ("mc", "mcp"), ("mon", "monitor"),
                                ("wat", "watch")):
            why = self.why(prefix)
            self.assertTrue(any("would reach" in w and session in w for w in why), (prefix, why))


import test_factory_up as U  # noqa: E402


class OwnKitFirst(U.Sandbox):
    """2. Every agent's session finds `factory` in the kit that started it, before anything on the server's PATH."""
    def setUp(self):
        super().setUp()
        self.make_env("toy_builders")

    def test_each_agent_s_path_starts_with_its_own_kit(self):
        code, out, err = self.run_up("up")
        self.assertEqual(code, 0, err)
        got = self.launched()
        self.assertTrue(got)
        for agent, c in got.items():
            self.assertEqual(c["path"].split(os.pathsep)[0], U.BIN, agent)


import test_v20_rulings48 as RU  # noqa: E402


class NotStartedLine(RU.Asks):
    """2. A no to make's question: the line it prints to start the rehearsal later names this kit's factory."""
    def test_the_line_names_this_kit_s_factory_by_its_path(self):
        self.assertEqual(self.run_make("--apply", ask=lambda q: "n"), 0, self.err)
        line = [l for l in self.out if "not started" in l]
        self.assertEqual(len(line), 1, self.out)
        mine = os.path.join(rehearsal.KIT, "bin", "factory")
        self.assertIn("%s apply kit" % mine, line[0])
        self.assertIn("%s up" % mine, line[0])


for _n in dir(RU.Asks):
    if _n.startswith("test_") and _n not in NotStartedLine.__dict__:
        setattr(NotStartedLine, _n, None)


import test_fleetkit as FK  # noqa: E402


class AnotherFactorysCheckout(FK.Kit):
    """2. The checkout this runs from is another factory's (the registry's `kit`) at another release: refused."""
    def write_registry(self, data):
        os.makedirs(self.P("lib/code-factory"), exist_ok=True)
        with open(self.P("lib/code-factory/factories.json"), "w") as h:
            import json
            json.dump(data, h)

    def other(self, kit, release):
        return {"root": os.path.join(self.tmp, "elsewhere"), "config": "/x/factory.toml", "fence": "/x/hooks",
                "python": "/usr/bin/python3", "seal_bin": "/usr/local/sbin/fleet-seal-other", "release": release,
                "kit": kit}

    def test_another_factory_on_this_checkout_at_another_release_is_refused(self):
        self.write_registry({"dispatcher": "v2.0.0", "factories": {"other": self.other(os.path.realpath(self.kit), "v2.0.0")}})
        code, out = self.kit_cmd("v2.1.0", "--yes")
        self.assertEqual(code, 2, out)
        self.assertIn("factory other runs on this kit's checkout", out)
        self.assertEqual(self.release(), "v2.0.0")

    def test_another_factory_on_its_own_checkout_is_let_through(self):
        self.write_registry({"dispatcher": "v2.0.0",
                             "factories": {"other": self.other(os.path.join(self.tmp, "own"), "v2.0.0")}})
        code, out = self.kit_cmd("v2.1.0", "--yes")
        self.assertEqual(code, 0, out[-2000:])
        self.assertEqual(self.release(), "v2.1.0")

    def test_another_factory_on_this_checkout_at_this_release_is_let_through(self):
        self.write_registry({"dispatcher": "v2.0.0", "factories": {"other": self.other(os.path.realpath(self.kit), "v2.1.0")}})
        code, out = self.kit_cmd("v2.1.0", "--yes")
        self.assertEqual(code, 0, out[-2000:])
        self.assertEqual(self.release(), "v2.1.0")

class MainChecksItsCaller(unittest.TestCase):
    """7. main() called from an import refuses a Claude Code caller, as the file run by its name does."""
    def test_main_imported_refuses_with_claudecode_set(self):
        old = os.environ.get("CLAUDECODE")
        os.environ["CLAUDECODE"] = "1"
        self.addCleanup(lambda: os.environ.pop("CLAUDECODE") if old is None else os.environ.update(CLAUDECODE=old))
        said = []
        self.assertEqual(rehearsal.main(["read", "--dir", "/nonexistent"], out=said.append, err=said.append), 2)
        self.assertTrue(any("owner's own shell" in s for s in said), said)


class DenialRow(unittest.TestCase):
    """N3. Denied once and back, then stuck: seen. Denied past the bound and back each time, then stuck: seen to
    fail."""
    class Config:
        board = {"denials_before_stuck": 1}

    def entries(self, *statuses):
        return [{"kind": "order", "id": "wo1", "t": 1_800_000_000 + 60 * i, "what": "rule", "who": "inspector",
                 "fields": {"status": s}} for i, s in enumerate(statuses)]

    def test_once_back_then_stuck_is_seen(self):
        got = rehearsal.row_denial(self.Config(), None, self.entries("picked", "stuck"), None)
        self.assertTrue(got.startswith("seen 20"), got)

    def test_back_past_the_bound_then_stuck_is_seen_to_fail(self):
        got = rehearsal.row_denial(self.Config(), None, self.entries("picked", "picked", "stuck"), None)
        self.assertTrue(got.startswith("seen to fail"), got)


import glob  # noqa: E402

from test_v20_wayback import Base as WayBackBase  # noqa: E402


class MailNeverDeleted(WayBackBase):
    """3. The reviewer's attacks 1 and 2: an install stopped after its pages, a letter filed, the way back."""
    LETTER = "correspondence/keeper/2026-12-06-planner-a-question.md"

    def file_letter(self):
        with open(self.P(self.LETTER), "w") as h:
            h.write("**From:** planner\n\nwork written after the install\n")

    def kept(self):
        return [os.path.relpath(p, self.root) for p in glob.glob(os.path.join(
            self.root, "way-back-letters-*", "keeper", os.path.basename(self.LETTER)))]

    def go_back(self):
        code, dry = self.back()
        self.assertEqual(code, 0, dry[-3000:])
        self.assertIn("keeper/" + os.path.basename(self.LETTER), dry)
        self.assertIn("way-back-letters-", dry)
        m = __import__("re").search(r"--accept-loss ([0-9a-f]{10})", dry)
        code, said = self.back("--apply", *(["--accept-loss", m.group(1)] if m else []))
        self.assertEqual(code, 0, said[-3000:])
        self.assertFalse(os.path.exists(self.P(self.LETTER)))
        self.assertEqual(len(self.kept()), 1, said[-3000:])

    def test_a_letter_filed_after_a_stopped_install_is_kept_and_named(self):
        code, out = self.kit_cmd("v2.20.0", "--yes", env_extra={"FACTORY_TEST_KILL_AFTER": "pages"})
        self.assertNotEqual(code, 0, out[-2000:])
        self.file_letter()
        self.go_back()

    def test_a_letter_filed_before_a_run_again_to_the_end_is_kept(self):
        code, out = self.kit_cmd("v2.20.0", "--yes", env_extra={"FACTORY_TEST_KILL_AFTER": "pages"})
        self.assertNotEqual(code, 0, out[-2000:])
        self.file_letter()
        code, out = self.kit_cmd("v2.20.0", "--yes")
        self.assertEqual(code, 0, out[-3000:])
        self.go_back()

    def test_the_install_s_own_letter_is_moved_not_deleted(self):
        before = set(self.state()[0])
        code, out = self.kit_cmd("v2.20.0", "--yes")
        self.assertEqual(code, 0, out[-3000:])
        letters = [r for r in set(self.state()[0]) - before if r.startswith("correspondence" + os.sep)]
        self.assertTrue(letters, "the install filed no letter")
        code, said = self.back("--apply")
        self.assertEqual(code, 0, said[-3000:])
        for rel in letters:
            self.assertFalse(os.path.exists(self.P(rel)), rel)
            self.assertEqual(len(glob.glob(os.path.join(self.root, "way-back-letters-*",
                                                        rel[len("correspondence" + os.sep):]))), 1, rel)


class KitBackToItsTag(WayBackBase):
    """5. The reviewer's test 6: the kit on a branch at v18, the install stopped, the branch moved on to v20."""

    def rev(self, ref):
        return subprocess.run(["git", "-C", self.kit, "rev-parse", ref], capture_output=True, text=True,
                              check=True).stdout.strip()

    def test_the_kit_goes_back_to_the_old_release_s_tag_wherever_its_branch_went(self):
        subprocess.run(["git", "-C", self.kit, "checkout", "-q", "-B", "owner-main", "v2.18.0"], check=True)
        code, out = self.kit_cmd("v2.20.0", "--yes", env_extra={"FACTORY_TEST_KILL_AFTER": "convert"})
        self.assertNotEqual(code, 0, out[-2000:])
        subprocess.run(["git", "-C", self.kit, "branch", "-f", "owner-main", "v2.20.0"], check=True)
        code, dry = self.back()
        self.assertIn("v2.18.0", dry)
        code, said = self.back("--apply")
        self.assertEqual(code, 0, said[-3000:])
        v18 = self.rev("v2.18.0^{commit}")
        self.assertEqual(self.rev("HEAD"), v18)
        self.assertIn(v18[:12], said.strip().splitlines()[-1])
        self.assertEqual(self.rev("owner-main"), self.rev("v2.20.0^{commit}"), "the owner's branch is left where it is")


class LossList(WayBackBase):
    """4. A finished install of v20, then the way back's list."""

    def setUp(self):
        super().setUp()
        code, out = self.kit_cmd("v2.20.0", "--yes")
        self.assertEqual(code, 0, out[-3000:])

    def listed(self, said):
        return [line for line in said.splitlines() if re.match(r"  (letter|page|record|commit) ", line)]

    def test_a_commit_in_a_crew_repository_since_is_named_by_repository(self):
        repo = self.repos[0]
        with open(os.path.join(repo, "v2.20.0-work.txt"), "w") as h:
            h.write("an order's code\n")
        g = ["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c",
             "core.hooksPath=/dev/null"]
        subprocess.run(g + ["add", "v2.20.0-work.txt"], check=True)
        subprocess.run(g + ["commit", "-q", "--no-verify", "-m", "an order's code"], check=True)
        sha = subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], capture_output=True, text=True).stdout
        code, dry = self.back()
        self.assertEqual(code, 0, dry[-3000:])
        lines = [line for line in self.listed(dry) if line.startswith("  commit ")]
        self.assertEqual(len(lines), 1, dry[-3000:])
        self.assertIn(repo, lines[0])
        self.assertIn(sha[:12], lines[0])
        self.assertIn("an order's code", lines[0])
        self.assertIn("--accept-loss", dry)

    def test_the_window_s_edits_to_an_agent_s_claude_folder_are_not_work(self):
        claude = self.P("vault/.claude")
        os.makedirs(os.path.join(claude, "agents"), exist_ok=True)
        with open(os.path.join(claude, "agents", "reader.md"), "a") as h:
            h.write("\nthe millwright's window edit\n")
        with open(os.path.join(claude, "a-new-rule.md"), "w") as h:
            h.write("a rule the window added\n")
        code, dry = self.back()
        self.assertEqual(code, 0, dry[-3000:])
        self.assertEqual(self.listed(dry), [], dry[-3000:])
        self.assertNotIn("--accept-loss", dry)

    def test_a_way_back_run_again_does_not_list_its_own_commit(self):
        with open(self.P("correspondence/keeper/2026-12-06-planner-a-question.md"), "w") as h:
            h.write("**From:** planner\n\nwork written after the install\n")
        code, dry = self.back()
        token = re.search(r"--accept-loss ([0-9a-f]{10})", dry).group(1)
        open(os.path.join(self.tmp, "sudo-fails"), "w").close()
        code, said = self.back("--apply", "--accept-loss", token)
        self.assertNotEqual(code, 0, said[-3000:])
        os.remove(os.path.join(self.tmp, "sudo-fails"))
        code, again = self.back()
        self.assertEqual(code, 0, again[-3000:])
        self.assertEqual([line for line in self.listed(again) if "committed since" in line], [], again[-3000:])
        code, said = self.back("--apply", *(["--accept-loss", re.search(r"--accept-loss ([0-9a-f]{10})", again)
                                             .group(1)] if "--accept-loss" in again else []))
        self.assertEqual(code, 0, said[-3000:])
        self.assertEqual(self.release_now(), "v2.18.0")


import re  # noqa: E402
import subprocess  # noqa: E402
import factory_config  # noqa: E402


class MakesPlanSaysMachineWide(unittest.TestCase):
    """6/N11."""
    def test_the_machine_s_dispatch_folder_is_said(self):
        steps = "\n".join(rehearsal.plan("/x/rh", "rehearsal-", 8776, "v2.20.0", True,
                                         factory_config.DEFAULTS["ops"]["dispatch_dir"]))
        self.assertIn("every factory on this machine", steps)
        self.assertIn("remove does not put them back", steps)

    def test_a_dispatch_folder_of_its_own_and_no_start_say_nothing_of_it(self):
        for start, dispatch in ((True, "/x/its-own-dispatch"), (False, factory_config.DEFAULTS["ops"]["dispatch_dir"])):
            steps = "\n".join(rehearsal.plan("/x/rh", "rehearsal-", 8776, "v2.20.0", start, dispatch))
            self.assertNotIn("every factory on this machine", steps, (start, dispatch))


class PlannerJobsCheapest(T.Made):
    """N2."""
    test_its_own_sessions_ports_and_cheapest_models = None
    test_a_board_of_small_orders = None
    test_nothing_a_registered_factory_owns_is_written = None

    def test_the_planner_s_two_job_models_are_the_cheapest(self):
        self.assertEqual((self.config.planner_settings["spec_model"], self.config.planner_settings["orders_model"]),
                         (rehearsal.CHEAPEST, rehearsal.CHEAPEST))


class RemoveEdges(T.Removed):
    """N5, N6, N7, on the same made rehearsal as test_v20_rehearsal.Removed."""
    test_a_dry_run_changes_nothing = None
    test_it_leaves_nothing_and_touches_nothing_else = None
    test_a_folder_it_did_not_make_is_refused = None

    def test_n6_a_session_that_only_starts_with_the_prefix_is_left(self):
        with open(self.m.sessions, "a") as h:
            h.write("rehearsal-someone-elses\n")
        r = self.m.factory("rehearsal", "remove", "--dir", self.m.rh, "--apply")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(self.m.kills) as h:
            killed = h.read().split()
        self.assertNotIn("=rehearsal-someone-elses", killed)
        self.assertIn("=rehearsal-workshop", killed)

    def test_n7_a_marker_naming_another_factory_s_settings_is_refused(self):
        path = os.path.join(self.m.rh, rehearsal.MARKER)
        with open(path) as h:
            marker = json.load(h)
        marker["config"] = self.m.real_toml
        with open(path, "w") as h:
            json.dump(marker, h)
        before = self.m.snapshot(self.m.tmp)
        r = self.m.factory("rehearsal", "remove", "--dir", self.m.rh, "--apply")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("not this rehearsal's own", r.stderr)
        self.assertEqual(self.m.snapshot(self.m.tmp), before)

    def test_n5_a_make_stopped_before_its_settings_is_removed(self):
        os.remove(self.marker["config"])
        others = self.m.snapshot(*self.others)
        r = self.m.factory("rehearsal", "remove", "--dir", self.m.rh, "--apply")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("cannot be read", r.stdout)
        self.assertFalse(os.path.exists(self.m.rh))
        self.assertEqual(self.m.snapshot(*self.others), others)
        self.assertFalse(os.path.exists(self.m.kills))


import json  # noqa: E402


class RegistryKeepsOthers(WayBackBase):
    """N8. The reviewer's test 7: a finished install, a factory registered since, the way back."""
    MADE_SINCE = {"root": "/x/made-since", "config": "/x/made-since/factory.toml"}

    def registry(self):
        c = factory_config.load(self.toml)
        return c.slug, os.path.join(os.path.expanduser(c.ops["dispatch_dir"]), "factories.json")

    def register_since(self):
        code, out = self.kit_cmd("v2.20.0", "--yes")
        self.assertEqual(code, 0, out[-3000:])
        slug, reg = self.registry()
        with open(reg) as h:
            data = json.load(h)
        self.assertIn(slug, data["factories"])
        data["factories"]["made_since"] = self.MADE_SINCE
        with open(reg, "w") as h:
            json.dump(data, h)
        code, dry = self.back()
        self.assertEqual(code, 0, dry[-3000:])
        self.assertIn("made_since", dry)
        m = re.search(r"--accept-loss ([0-9a-f]{10})", dry)
        code, said = self.back("--apply", *(["--accept-loss", m.group(1)] if m else []))
        self.assertEqual(code, 0, said[-3000:])
        return slug, reg, dry

    def test_a_registry_there_before_keeps_the_others_entries(self):
        slug, reg = self.registry()
        os.makedirs(os.path.dirname(reg), exist_ok=True)
        with open(reg, "w") as h:
            json.dump({"dispatcher": "v2.18.0", "factories": {"earlier": {"root": "/x/earlier",
                                                                      "config": "/x/earlier/factory.toml"}}}, h)
        slug, reg, dry = self.register_since()
        with open(reg) as h:
            after = json.load(h)["factories"]
        self.assertEqual(sorted(after), ["earlier", "made_since"])
        self.assertEqual(after["made_since"], self.MADE_SINCE)

    def test_a_folder_the_install_made_keeps_the_others_entries(self):
        """N8, the owner's default: a registry the install made keeps the entries of factories registered since, and
        the folder stays with it; only this factory's entry and the install's dispatcher go."""
        slug, reg, dry = self.register_since()
        self.assertRegex(dry, r"factories\.json kept \(sudo\).*made_since")
        with open(reg) as h:
            data = json.load(h)
        self.assertEqual(data["factories"], {"made_since": self.MADE_SINCE})
        self.assertFalse(os.path.exists(os.path.join(os.path.dirname(reg), "dispatch.py")))
        self.assertRegex(dry, r"%s kept \(sudo\): it holds" % re.escape(os.path.dirname(reg)))

    def test_a_folder_the_install_made_goes_when_nobody_registered_since(self):
        code, out = self.kit_cmd("v2.20.0", "--yes")
        self.assertEqual(code, 0, out[-3000:])
        slug, reg = self.registry()
        code, dry = self.back()
        m = re.search(r"--accept-loss ([0-9a-f]{10})", dry)
        code, said = self.back("--apply", *(["--accept-loss", m.group(1)] if m else []))
        self.assertEqual(code, 0, said[-3000:])
        self.assertFalse(os.path.exists(os.path.dirname(reg)))

import contextlib  # noqa: E402
import io  # noqa: E402
import test_v19_6_pace as P  # noqa: E402
import watched as Wd  # noqa: E402

NOW = Wd.NOW


class InstallAnchor(Wd.Watched):
    """Install 2. A factory's first install, the week a tenth gone with 60 used: far over the week's usual line."""

    def install(self, reading):
        import fleetkit
        config = self.config()
        if reading is not None:
            P.write_meter(config, 60, reading, share=0.1, resets=NOW + 0.9 * P.WEEK)
        config.kit_release = "unreleased"
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            fleetkit.pace_install(config, "v2.20.0", NOW)
        return said.getvalue(), self.fleetwatch._pace_record(config).get("anchor")

    def test_a_fresh_reading_is_the_anchor_and_the_line_is_said(self):
        said, anchor = self.install(NOW - 60)
        self.assertEqual(anchor["used"], 60.0)
        self.assertRegex(said, r"this week's line runs from 60(\.0)? at the install to \d+")

    def test_a_stale_reading_is_said_and_holds_nothing_until_a_fresh_one(self):
        said, anchor = self.install(NOW - 10 * 3600)
        self.assertIsNone(anchor)
        self.assertIn("10 h old", said)
        self.assertIn("first fresh reading", said)
        config = self.config()
        self.assertFalse(self.fleetwatch.pace_now(config, NOW + 60, write=True)["holding"])
        P.write_meter(config, 62, NOW + 120, share=0.1, resets=NOW + 0.9 * P.WEEK)
        self.assertFalse(self.fleetwatch.pace_now(config, NOW + 120, write=True)["holding"])
        anchor = self.fleetwatch._pace_record(config).get("anchor")
        self.assertEqual((anchor["used"], anchor["t"]), (62.0, NOW + 120))

    def test_no_reading_is_said_and_the_first_fresh_one_anchors(self):
        said, anchor = self.install(None)
        self.assertIsNone(anchor)
        self.assertIn("no weekly reading", said)
        config = self.config()
        self.assertFalse(self.fleetwatch.pace_now(config, NOW + 60, write=True)["holding"])
        P.write_meter(config, 60, NOW + 120, share=0.1, resets=NOW + 0.9 * P.WEEK)
        self.assertFalse(self.fleetwatch.pace_now(config, NOW + 120, write=True)["holding"])
        self.assertEqual(self.fleetwatch._pace_record(config).get("anchor")["used"], 60.0)


if __name__ == "__main__":
    unittest.main()
