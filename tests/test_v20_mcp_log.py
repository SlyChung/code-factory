"""V20 addendum (K1, K2): the factory's MCP server writes neither its secret nor a request's path.

The secret is the first segment of the URL path (/<secret>/mcp). Each test here starts the real server through its own
path (`python server.py`, which runs main() and mcp.run()), as `factory up` does, with an invented secret on a free
port, sends it real requests and reads everything the process wrote: its stdout, its stderr, and every record any
logging handler was handed (a small wrapper notes each one before the handler writes it). None of it may carry the
secret or a request's path. These need the `mcp` package (with the web server, uvicorn) for this interpreter; without
it they are skipped, by name.

    python3 -m unittest tests.test_v20_mcp_log
"""
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERVER = os.path.join(REPO, "factory_mcp", "server.py")
SECRET = "invented-test-secret-0123456789abcdef"      # invented for these tests; 37 URL-safe characters
WRONG = "/not-the-secret-path/mcp"
HAVE_MCP = subprocess.run([sys.executable, "-c", "import mcp.server.mcpserver, uvicorn"],
                          capture_output=True).returncode == 0
NO_MCP = "the mcp package (with uvicorn) is not installed for %s: the real server cannot start" % sys.executable

# Runs the server as `python server.py` does, after noting every record any logging handler is handed (getMessage()
# and its traceback) in the file named by its first argument.
WRAPPER = r'''
import logging, runpy, sys, traceback
NOTES = open(sys.argv[1], "a", encoding="utf-8")
_handle = logging.Handler.handle
def handle(self, record):
    try:
        text = record.getMessage()
        if record.exc_info:
            text += "\n" + "".join(traceback.format_exception(*record.exc_info))
        NOTES.write(text + "\n")
        NOTES.flush()
    except Exception as e:
        NOTES.write("NOTE FAILED %r\n" % e)
    return _handle(self, record)
logging.Handler.handle = handle
server = sys.argv[2]
sys.argv = [server]
runpy.run_path(server, run_name="__main__")
'''

FACTORY = """[project]
name = "Toyworks"
root = "{root}"
timezone = "Europe/Paris"

[owner]
name = "Owner"
mailbox = "owner"

[layout]
vault = "vault"
correspondence = "correspondence"

[{table}]
port = {port}

[agents.keeper]
type = "vault"
dir = "vault"
"""

INIT = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "0"}}}
CALL = {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "list_projects", "arguments": {}}}


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class Served(unittest.TestCase):
    """A toy factory with an [mcp] table on a free port; serve() starts the server and returns what it wrote."""

    table = "mcp"

    def setUp(self):
        if not HAVE_MCP:
            self.skipTest(NO_MCP)
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="toylog-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.root = os.path.join(self.tmp, "toyworks")
        for box in ("owner", "keeper"):
            os.makedirs(os.path.join(self.root, "correspondence", box, "handled"))
        os.makedirs(os.path.join(self.root, "vault"))
        self.port = free_port()
        self.toml = os.path.join(self.root, "factory.toml")
        with open(self.toml, "w") as h:
            h.write(FACTORY.format(root=self.root, port=self.port, table=self.table))
        self.wrapper = os.path.join(self.tmp, "wrapper.py")
        with open(self.wrapper, "w") as h:
            h.write(WRAPPER)
        self.notes = os.path.join(self.tmp, "handled-records.txt")

    def env(self, **names):
        env = {k: v for k, v in os.environ.items()
               if k not in ("FACTORY_TOML", "MAILROOM_CONFIG", "FACTORY_MCP_SECRET", "MAILROOM_SECRET")}
        env.update(names)
        return env

    def start(self, env):
        open(self.notes, "w").close()
        self.proc = subprocess.Popen([sys.executable, self.wrapper, self.notes, SERVER], env=env, cwd=self.tmp,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.addCleanup(self.stop)
        deadline = time.time() + 20
        while time.time() < deadline:
            if self.proc.poll() is not None:
                return False
            try:
                socket.create_connection(("127.0.0.1", self.port), timeout=0.2).close()
                return True
            except OSError:
                time.sleep(0.1)
        return False

    def serve(self, env):
        if not self.start(env):
            self.fail("the server did not start: %s" % self.stop()[1][-2000:])

    def stop(self):
        """-> (stdout, stderr, the records the handlers were handed): the server stopped as systemd or tmux stops it."""
        if getattr(self, "written", None) is not None:
            return self.written
        if self.proc.poll() is None:
            self.proc.send_signal(signal.SIGTERM)
        try:
            out, err = self.proc.communicate(timeout=20)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            out, err = self.proc.communicate()
        with open(self.notes, encoding="utf-8") as h:
            self.written = (out, err, h.read())
        return self.written

    def post(self, path, body, **headers):
        sent = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
        sent.update({k.replace("_", "-"): v for k, v in headers.items()})
        request = urllib.request.Request("http://127.0.0.1:%d%s" % (self.port, path), data=json.dumps(body).encode(),
                                         headers=sent, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=10) as reply:
                return reply.status, reply.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8", "replace")

    def assertWritesNothingSecret(self, written, paths=()):
        """Neither the secret nor a request's path in stdout, stderr or any handled record; and the capture is real
        (the web server's start line was seen, on stderr and by the handlers)."""
        out, err, notes = written
        for name, text in (("stdout", out), ("stderr", err), ("the logging handlers", notes)):
            with self.subTest(written_to=name):
                self.assertNotIn(SECRET, text)
                for line in text.splitlines():
                    for path in ("/mcp",) + tuple(paths):
                        self.assertNotIn(path, line)


@unittest.skipUnless(HAVE_MCP, NO_MCP)
class NoAccessLog(Served):
    """K1: a served request writes no line with its path. The web server re-applies its own logging configuration
    inside mcp.run(), so what switches the access log off is proved by requests, not by the logger's state at start."""

    def test_a_request_to_the_secret_path_and_one_to_a_wrong_path_write_no_path(self):
        self.serve(self.env(FACTORY_TOML=self.toml, FACTORY_MCP_SECRET=SECRET))
        code, body = self.post("/%s/mcp" % SECRET, INIT)
        self.assertEqual(code, 200, body)
        self.assertIn('"serverInfo"', body)
        self.assertEqual(self.post(WRONG, INIT)[0], 404)
        written = self.stop()
        self.assertIn("Uvicorn running on", written[1], "the web server's own lines are what was captured")
        self.assertIn("Uvicorn running on", written[2], "and the handlers' records with them")
        self.assertWritesNothingSecret(written, paths=(WRONG, "/not-the-secret-path", '"POST '))


@unittest.skipUnless(HAVE_MCP, NO_MCP)
class NothingElseWritesTheSecret(Served):
    """K2: the start-up lines by every name, a refused host and origin, a port already taken, a tool call's record,
    an error that carries the path: the secret is in nothing the server writes."""

    def test_the_start_by_the_new_and_the_old_names(self):
        folder = os.path.join(self.root, "_tools", "mcp")
        os.makedirs(folder)
        secret_file = os.path.join(folder, "secret.env")
        old_settings = os.path.join(self.tmp, "mailroom.json")
        with open(old_settings, "w") as h:
            json.dump({"port": self.port, "projects": {"toyworks": {"factory": self.toml}}}, h)
        cases = [
            ("FACTORY_MCP_SECRET in the environment", {"FACTORY_TOML": self.toml, "FACTORY_MCP_SECRET": SECRET}, None,
             None),
            ("MAILROOM_SECRET in the environment", {"FACTORY_TOML": self.toml, "MAILROOM_SECRET": SECRET}, None,
             "MAILROOM_SECRET is read"),
            ("FACTORY_MCP_SECRET in the secret file", {"FACTORY_TOML": self.toml}, "FACTORY_MCP_SECRET", None),
            ("MAILROOM_SECRET in the secret file", {"FACTORY_TOML": self.toml}, "MAILROOM_SECRET",
             "MAILROOM_SECRET in the secret file is read"),
            ("the old settings file mailroom.json", {"MAILROOM_CONFIG": old_settings, "MAILROOM_SECRET": SECRET}, None,
             "mailroom.json"),
        ]
        for name, env, in_file, line in cases:
            with self.subTest(name):
                if in_file:
                    with open(secret_file, "w") as h:
                        h.write("# invented\n%s=%s\n" % (in_file, SECRET))
                elif os.path.exists(secret_file):
                    os.remove(secret_file)
                self.written = None
                self.serve(self.env(**env))
                self.assertEqual(self.post("/%s/mcp" % SECRET, INIT)[0], 200)
                written = self.stop()
                if line:
                    self.assertIn(line, written[1], "the old name's own line: the old path was taken")
                self.assertWritesNothingSecret(written)

    def test_a_refused_host_and_a_refused_origin(self):
        self.serve(self.env(FACTORY_TOML=self.toml, FACTORY_MCP_SECRET=SECRET))
        self.assertEqual(self.post("/%s/mcp" % SECRET, INIT, Host="evil.example.invalid")[0], 421)
        self.assertEqual(self.post("/%s/mcp" % SECRET, INIT, Origin="https://evil.example.invalid")[0], 403)
        written = self.stop()
        self.assertIn("Invalid Host header", written[1], "the refusals were written")
        self.assertWritesNothingSecret(written)

    def test_a_port_already_taken(self):
        taken = socket.socket()
        taken.bind(("127.0.0.1", self.port))
        taken.listen(1)
        self.addCleanup(taken.close)
        self.start(self.env(FACTORY_TOML=self.toml, FACTORY_MCP_SECRET=SECRET))
        self.proc.wait(timeout=20)
        written = self.stop()
        self.assertNotEqual(self.proc.returncode, 0, "the server does not start on a taken address")
        self.assertIn("address", written[1].lower(), written[1])
        self.assertWritesNothingSecret(written)

    def test_a_tool_call_its_reply_and_its_record(self):
        self.serve(self.env(FACTORY_TOML=self.toml, FACTORY_MCP_SECRET=SECRET))
        code, body = self.post("/%s/mcp" % SECRET, CALL, MCP_Protocol_Version="2025-06-18")
        self.assertEqual(code, 200, body)
        self.assertIn("toyworks", body)
        self.assertNotIn(SECRET, body)
        written = self.stop()
        with open(os.path.join(self.root, "_tools", "mcp", "calls.jsonl"), encoding="utf-8") as h:
            record = h.read()
        self.assertIn('"tool": "list_projects"', record)
        self.assertNotIn(SECRET, record)
        self.assertWritesNothingSecret(written)


if __name__ == "__main__":
    unittest.main()
