#!/usr/bin/env python3
"""The reviews of v21.1: going back never loses the monitor's live owner records. A tree put back is cleared around
them and the copy laid over, so they are never moved, copied or written and no failure part way (a copy that fails, a
full disk) can lose one; a folder the point says was not there yet is taken away with them kept. The MCP server's
secret is left out of the point as the devices and the front door's secret are.

    python3 -m unittest discover -s bin/tests -p 'test_v21_1_wayback_restore.py'
"""
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
sys.path.insert(0, BIN)
import wayback  # noqa: E402


class Restore(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="v21-1-wayback-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.tools = os.path.join(self.tmp, "_tools")
        os.makedirs(os.path.join(self.tools, "monitor"))
        self.key = os.path.join(self.tools, "monitor", "front-door.key")
        self.devices = os.path.join(self.tools, "monitor", "devices.json")
        for p, text in ((self.key, "live-secret\n"), (self.devices, '{"devices": []}')):
            with open(p, "w") as h:
                h.write(text)
            os.chmod(p, 0o600)
        self.copy = os.path.join(self.tmp, "copy")
        os.makedirs(os.path.join(self.copy, "fleet"))
        with open(os.path.join(self.copy, "fleet", "applied.json"), "w") as h:
            h.write("{}")
        self.point = {"owner_records": [self.key, self.devices]}

    def live(self):
        with open(self.key) as h, open(self.devices) as g:
            return h.read(), g.read()

    def test_a_copy_that_fails_part_way_keeps_the_live_records(self):
        def broken(*a, **k):
            os.makedirs(self.tools)
            raise OSError(28, "No space left on device")
        with mock.patch.object(wayback.shutil, "copytree", broken):
            with self.assertRaises(OSError):
                wayback.put_back_tree(self.point, self.tools, self.copy)
        self.assertEqual(self.live(), ("live-secret\n", '{"devices": []}'))

    def test_the_kit_s_own_work_is_held_off_and_the_owner_s_stop_kept(self):
        """v2.0.0 (part 6, K1)."""
        import fcntl
        for d in ("repair", "launch"):
            os.makedirs(os.path.join(self.tools, d))
        with open(os.path.join(self.tools, "launch", "+all.owner"), "w") as h:
            h.write("7-7-7\n")
        point = dict(self.point, tools=self.tools)
        with wayback.kits_work_held(point) as got:
            self.assertTrue(got)
            with open(os.path.join(self.tools, "repair", "repairs.lock")) as h, self.assertRaises(BlockingIOError):
                fcntl.flock(h, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with open(os.path.join(self.tools, "repair", "restarts.lock")) as h:
            fcntl.flock(h, fcntl.LOCK_EX)
            with wayback.kits_work_held(point) as got:
                self.assertFalse(got)
        with wayback.kits_work_held(self.point) as got:
            self.assertTrue(got, "a point from before it")
        with wayback.kits_work_held(point) as got:
            wayback.put_back_tree(point, self.tools, self.copy)
            with open(os.path.join(self.tools, "repair", "repairs.lock")) as h, self.assertRaises(BlockingIOError):
                fcntl.flock(h, fcntl.LOCK_EX | fcntl.LOCK_NB)     # still held once the folder is put back
            os.makedirs(os.path.join(self.copy, "launch"))
            with open(os.path.join(self.copy, "launch", "+all.owner"), "w") as h:
                h.write("1-1-1\n")
            with mock.patch.object(wayback.shutil, "copytree", side_effect=OSError("disk full")), self.assertRaises(OSError):
                wayback.put_back_tree(point, self.tools, self.copy)
            for done in (False, True):            # stopped part way, and run again: the owner's stop is never gone
                with open(os.path.join(self.tools, "launch", "+all.owner")) as h:
                    self.assertEqual(h.read(), "7-7-7\n")
                if not done:
                    wayback.put_back_tree(point, self.tools, self.copy)

    def test_a_full_disk_keeps_them(self):
        # the second review: held in memory and written back, a full disk loses them; moved aside, nothing is written
        real_open = os.open

        def full(path, flags, *a, **k):
            if path in (self.key, self.devices) and flags & (os.O_WRONLY | os.O_CREAT):
                raise OSError(28, "No space left on device")
            return real_open(path, flags, *a, **k)

        def broken(*a, **k):
            raise OSError(28, "No space left on device")
        with mock.patch.object(wayback.shutil, "copytree", broken), mock.patch.object(wayback.os, "open", full):
            with self.assertRaises(OSError) as caught:
                wayback.put_back_tree(self.point, self.tools, self.copy)
        self.assertEqual(self.live(), ("live-secret\n", '{"devices": []}'))
        self.assertEqual(caught.exception.errno, 28)

    def test_a_folder_that_cannot_be_made_keeps_them(self):
        def no_room(*a, **k):
            raise OSError(28, "No space left on device")
        with mock.patch.object(wayback.os, "mkdir", no_room), mock.patch.object(wayback.os, "makedirs", no_room):
            with self.assertRaises(OSError):
                wayback.put_back_tree(self.point, self.tools, self.copy)
        self.assertEqual(self.live(), ("live-secret\n", '{"devices": []}'))

    def test_the_rest_of_the_tree_is_the_copy_s(self):
        with open(os.path.join(self.tools, "monitor", "export.json"), "w") as h:
            h.write("added since")
        os.makedirs(os.path.join(self.tools, "new-folder"))
        wayback.put_back_tree(self.point, self.tools, self.copy)
        found = sorted(os.path.relpath(os.path.join(d, n), self.tools) for d, _, names in os.walk(self.tools)
                       for n in names)
        self.assertEqual(found, ["fleet/applied.json", "monitor/devices.json", "monitor/front-door.key"])
        self.assertFalse(os.path.exists(os.path.join(self.tools, "new-folder")))

    def test_a_tree_put_back_keeps_them(self):
        wayback.put_back_tree(self.point, self.tools, self.copy)
        self.assertTrue(os.path.exists(os.path.join(self.tools, "fleet", "applied.json")))
        self.assertEqual(self.live(), ("live-secret\n", '{"devices": []}'))
        self.assertEqual(os.stat(self.key).st_mode & 0o777, 0o600)

    def test_a_folder_that_was_not_there_is_taken_away_with_them_kept(self):
        with open(os.path.join(self.tools, "added-by-the-install"), "w") as h:
            h.write("x")
        wayback.take_away(self.point, self.tools)
        self.assertFalse(os.path.exists(os.path.join(self.tools, "added-by-the-install")))
        self.assertEqual(self.live(), ("live-secret\n", '{"devices": []}'))

    def test_a_link_to_a_record_is_removed_and_the_copy_never_writes_through_it(self):
        os.symlink(self.key, os.path.join(self.tools, "door.key"))
        with open(os.path.join(self.copy, "door.key"), "w") as h:
            h.write("the copy's file")
        wayback.put_back_tree(self.point, self.tools, self.copy)
        self.assertEqual(self.live(), ("live-secret\n", '{"devices": []}'))
        self.assertFalse(os.path.islink(os.path.join(self.tools, "door.key")))

    def point_on_disk(self):
        folder = os.path.join(self.tmp, "way-back")
        os.makedirs(os.path.join(folder, "files"))
        shutil.copytree(self.copy, os.path.join(folder, "files", "1"), symlinks=True)
        return dict(self.point, saved=[{"path": self.tools, "copy": "1", "tree": True}]), folder

    def test_a_record_reached_through_a_link_refuses_the_way_back_before_anything(self):
        state = os.path.join(self.tools, "state")
        os.makedirs(state)
        os.rename(os.path.join(self.tools, "monitor"), os.path.join(state, "monitor"))
        os.symlink(os.path.join(state, "monitor"), os.path.join(self.tools, "monitor"))
        point, folder = self.point_on_disk()
        problems = wayback.owner_problems(point, folder)
        self.assertEqual(len(problems), 2, problems)
        self.assertIn(self.devices, "\n".join(problems))
        self.assertIn("as a plain file", problems[0])

    def test_a_record_s_path_made_a_link_elsewhere_is_never_kept_in_its_place(self):
        os.makedirs(os.path.join(self.copy, "fleet"), exist_ok=True)
        target = os.path.join(self.tools, "fleet", "applied.json")
        os.makedirs(os.path.dirname(target))
        with open(target, "w") as h:
            h.write("the install's")
        os.remove(self.devices)
        os.symlink(target, self.devices)
        point, folder = self.point_on_disk()
        self.assertTrue(wayback.owner_problems(point, folder))
        self.assertNotIn(target, wayback._kept_under(point, self.tools))

    def test_a_record_behind_a_link_after_the_check_is_never_cleared(self):
        state = os.path.join(self.tools, "state")
        os.makedirs(state)
        os.rename(os.path.join(self.tools, "monitor"), os.path.join(state, "monitor"))
        os.symlink(os.path.join(state, "monitor"), os.path.join(self.tools, "monitor"))
        for call in (lambda: wayback.put_back_tree(self.point, self.tools, self.copy),
                     lambda: wayback.take_away(self.point, self.tools)):
            with self.assertRaises(RuntimeError):
                call()
            with open(os.path.join(state, "monitor", "devices.json")) as h:
                self.assertEqual(h.read(), '{"devices": []}')

    def test_a_linked_record_outside_every_folder_the_way_back_clears_is_no_reason_to_refuse(self):
        outside = os.path.join(self.tmp, "secrets")
        os.makedirs(outside)
        real = os.path.join(outside, "mcp.real")
        with open(real, "w") as h:
            h.write("x")
        mcp = os.path.join(outside, "mcp.env")
        os.symlink(real, mcp)
        point, folder = self.point_on_disk()
        point["owner_records"] = point["owner_records"] + [mcp]
        self.assertEqual(wayback.owner_problems(point, folder), [])

    def test_a_factory_moved_and_linked_back_refuses(self):
        moved = os.path.join(self.tmp, "moved")
        os.rename(self.tools, moved)
        os.symlink(moved, self.tools)
        point, folder = self.point_on_disk()
        self.assertEqual(len(wayback.owner_problems(point, folder)), 2)

    def test_a_record_stored_outside_that_now_links_inside_refuses(self):
        outside = os.path.join(self.tmp, "secrets")
        os.makedirs(outside)
        mcp = os.path.join(outside, "mcp.env")
        os.symlink(self.key, mcp)
        point, folder = self.point_on_disk()
        point["owner_records"] = [mcp]
        self.assertEqual(len(wayback.owner_problems(point, folder)), 1)

    def test_a_copy_with_a_link_where_a_holder_is_is_named_in_the_dry_run(self):
        os.symlink("../state/monitor", os.path.join(self.copy, "monitor"))
        point, folder = self.point_on_disk()
        problems = wayback.owner_problems(point, folder)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("outside", problems[0])

    def test_a_link_the_install_added_is_taken_away_whatever_it_points_to(self):
        link = os.path.join(self.tools, "live")
        os.symlink(os.path.join(self.tools, "monitor"), link)
        wayback.take_away(self.point, link)
        self.assertFalse(os.path.lexists(link))
        self.assertEqual(self.live(), ("live-secret\n", '{"devices": []}'))

    def test_and_put_back_alone_still_refuses_before_clearing(self):
        os.symlink("../state/monitor", os.path.join(self.copy, "monitor"))
        with open(os.path.join(self.tools, "kept-until-refused"), "w") as h:
            h.write("x")
        with self.assertRaises(RuntimeError):
            wayback.put_back_tree(self.point, self.tools, self.copy)
        self.assertTrue(os.path.exists(os.path.join(self.tools, "kept-until-refused")), "nothing cleared")
        self.assertEqual(self.live(), ("live-secret\n", '{"devices": []}'))

    def test_the_mcp_secret_is_an_owner_record(self):
        config = mock.Mock(layout={"tools_dir": "_tools"}, monitor={"front_door_secret_file": "_tools/x.key"})
        config.at_root = lambda p: os.path.join(self.tmp, p)
        config.mcp = {"secret_file": "_tools/mcp/secret.env"}
        found = wayback.owner_records(config)
        self.assertIn(os.path.join(self.tools, "mcp", "secret.env"), found)
        self.assertIn(self.devices, found)
        self.assertIn(os.path.join(self.tools, "x.key"), found)


if __name__ == "__main__":
    unittest.main()
