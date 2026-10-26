"""tools/start-collector.sh: refuses unless stdout is a terminal, else execs the collector. The collector is always a
stub (FACTORY_COLLECTOR_PY); the real collector is never started. Temp dir only."""
import os
import pty
import select
import subprocess
import tempfile
import time
import unittest

from _collector_support import REPO

SCRIPT = os.path.join(REPO, "tools", "start-collector.sh")
MARKER = "STUB-COLLECTOR-STARTED"
FAKE_TOKEN = "open http://localhost:1/login#NOT-A-REAL-TOKEN"


class StartCollector(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.stub = os.path.join(self.tmp.name, "stub.py")
        self.started = os.path.join(self.tmp.name, "started")
        with open(self.stub, "w") as f:
            f.write("import sys\nwith open(%r, 'w') as f:\n    f.write(' '.join(sys.argv[1:]))\nprint(%r)\nprint(%r)\n"
                    % (self.started, MARKER, FAKE_TOKEN))
        self.env = dict(os.environ, FACTORY_COLLECTOR_PY=self.stub)

    def test_file_stdout_refused(self):
        out = os.path.join(self.tmp.name, "out.txt")
        with open(out, "wb") as f:
            r = subprocess.run([SCRIPT], stdout=f, stderr=subprocess.PIPE, env=self.env, timeout=20)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn(b"not a terminal", r.stderr)
        self.assertFalse(os.path.exists(self.started))
        with open(out, "rb") as f:
            data = f.read()
        self.assertNotIn(MARKER.encode(), data)
        self.assertNotIn(b"login#", data)

    def test_pipe_stdout_refused(self):
        r = subprocess.run([SCRIPT], stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=self.env, timeout=20)
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse(os.path.exists(self.started))
        self.assertNotIn(MARKER.encode(), r.stdout)
        self.assertNotIn(b"login#", r.stdout)

    def test_terminal_reaches_collector_with_args_unchanged(self):
        master, slave = pty.openpty()
        try:
            p = subprocess.Popen([SCRIPT, "--port", "1", "a b"], stdout=slave, stderr=subprocess.PIPE,
                                 env=self.env)
            os.close(slave)
            slave = None
            buf = b""
            deadline = time.time() + 20
            while time.time() < deadline:
                if select.select([master], [], [], 0.2)[0]:
                    try:
                        chunk = os.read(master, 4096)
                    except OSError:
                        break
                    if not chunk:
                        break
                    buf += chunk
                elif p.poll() is not None:
                    break
            p.wait(timeout=20)
            err = p.stderr.read()
            p.stderr.close()
        finally:
            if slave is not None:
                os.close(slave)
            os.close(master)
        self.assertEqual(p.returncode, 0, err)
        self.assertIn(MARKER.encode(), buf)
        with open(self.started) as f:
            self.assertEqual(f.read(), "--port 1 a b")


if __name__ == "__main__":
    unittest.main()
