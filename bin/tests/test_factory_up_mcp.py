#!/usr/bin/env python3
"""v18.7 (K1.3, K1.6): `factory up`, `down` and `status` run the factory's MCP server as they run the watcher: in its
own tmux session (`[mcp] tmux_session`, `<prefix>mcp`), given as the session's command. A factory with no `[mcp]` table
runs none. An address already taken (the old hand-installed mailroom service, until the owner stops it) is said in one
line and nothing starts on it.

    python3 -m unittest discover -s bin/tests -p 'test_factory_up_mcp.py'
"""
import os
import socket
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_factory_up as U  # noqa: E402

KIT = os.path.dirname(os.path.dirname(HERE))


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class McpUp(U.Sandbox):
    def setUp(self):
        super().setUp()
        self.make_env("toy_builders")
        self.port = free_port()

    def with_mcp(self, table="[mcp]\nport = %d\n"):
        self.write_toml(extra=(table % self.port) if "%d" in table else table)

    def made(self):
        return [a for a in self.lines("tmux.log") if a[:1] == ["new-session"] and "toy-mcp" in a]

    def test_bare_up_starts_it_in_its_own_session_once(self):
        self.with_mcp()
        code, out, err = self.run_up("up")
        self.assertEqual(code, 0, err)
        self.assertIn("toy-mcp", self.sessions())
        made = self.made()
        self.assertEqual(len(made), 1, made)
        command = made[0][-1]
        self.assertIn("FACTORY_TOML=%s" % self.toml, command)
        self.assertIn(os.path.join(KIT, "factory_mcp", "server.py"), command)
        self.assertTrue(command.split("&&")[-1].strip().startswith("exec python3 "), command)
        self.assertIn("factory mcp started (toy-mcp", out)
        self.run_up("up")
        self.assertEqual(len(self.made()), 1, "already up: not started twice")

    def test_no_table_none(self):
        self.run_up("up")
        self.assertNotIn("toy-mcp", self.sessions())
        self.with_mcp("[mcp]\nenabled = false\n")
        self.run_up("up")
        self.assertNotIn("toy-mcp", self.sessions())

    def test_naming_agents_starts_no_server(self):
        self.with_mcp()
        self.run_up("up", "store")
        self.assertNotIn("toy-mcp", self.sessions())

    def test_a_taken_address_is_one_line_and_nothing_starts(self):
        self.with_mcp()
        with socket.socket() as held:
            held.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            held.bind(("127.0.0.1", self.port))
            held.listen(1)
            code, out, err = self.run_up("up")
        self.assertNotIn("toy-mcp", self.sessions())
        said = [l for l in err.splitlines() if "taken" in l]
        self.assertEqual(len(said), 1, err)
        self.assertIn("127.0.0.1:%d" % self.port, said[0])
        self.assertIn("sudo systemctl disable --now mailroom", said[0])

    def test_down_stops_it_and_status_shows_it(self):
        self.with_mcp()
        self.run_up("up")
        code, out, err = self.run_up("status")
        self.assertTrue(any(l.split()[:2] == ["mcp", "up"] for l in out.splitlines()), out)
        code, out, err = self.run_up("down")
        self.assertNotIn("toy-mcp", self.sessions())
        self.assertIn("factory mcp stopped (toy-mcp)", out)
        code, out, err = self.run_up("status")
        self.assertTrue(any(l.split()[:2] == ["mcp", "down"] for l in out.splitlines()), out)

    def test_status_says_nothing_of_it_where_there_is_none(self):
        code, out, err = self.run_up("status")
        self.assertFalse([l for l in out.splitlines() if l.split()[:1] == ["mcp"]], out)


for _name in [n for n in dir(U.Sandbox) if n.startswith("test_")]:
    setattr(McpUp, _name, None)


if __name__ == "__main__":
    unittest.main()
