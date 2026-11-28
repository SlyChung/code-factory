"""v18.6 (K4): what a stranger's monitor listens on, and that it ships no credential.

The collector binds `monitor.bind`, 127.0.0.1 when factory.toml gives none. Its login token is made at each start,
random, and no option, setting or environment variable sets it. The mailroom's half is tests/test_public_listen.py.

    cd monitor && python3 -m unittest discover -s tests -p 'test_public_listen.py'
"""
import contextlib
import io
import os
import unittest

from _collector_support import Tree, collector


class Stop(Exception):
    pass


class MonitorListensOnLoopback(unittest.TestCase):
    def setUp(self):
        import factory_site
        saved = (factory_site.SITE, collector.COOKIE_NAME)
        self.addCleanup(lambda: (factory_site.use(saved[0]), setattr(collector, "COOKIE_NAME", saved[1])))
        self.tree = Tree()
        self.addCleanup(self.tree.close)
        self.served = []

        class Server:
            def __init__(inner, address, app):
                self.served.append((address, app))
                raise Stop()

        class Ingest:
            def __init__(inner, *a, **kw):
                pass

            def start(inner):
                pass
        real = (collector.Server, collector.agent_ingest.IngestServer)
        collector.Server, collector.agent_ingest.IngestServer = Server, Ingest
        self.addCleanup(lambda: (setattr(collector, "Server", real[0]),
                                 setattr(collector.agent_ingest, "IngestServer", real[1])))

    def start(self, extra=""):
        toml = self.tree.factory_toml(extra=extra)
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(Stop):
            collector.main(["--config", toml, "--no-history", "--no-board", "--port", "0"])
        return self.served[-1]

    def test_it_binds_loopback_when_the_settings_give_none(self):
        (host, port), _ = self.start()
        self.assertEqual(host, "127.0.0.1")

    def test_the_bind_address_is_a_setting(self):
        (host, port), _ = self.start('\n[monitor]\nbind = "127.0.0.2"\n')
        self.assertEqual(host, "127.0.0.2")

    def test_the_login_token_is_made_at_each_start(self):
        _, first = self.start()
        _, second = self.start()
        self.assertGreaterEqual(len(first.token), 40)
        self.assertNotEqual(first.token, second.token)

    def test_nothing_sets_the_token(self):
        options = " ".join(a for action in collector.build_parser()._actions for a in action.option_strings)
        self.assertNotIn("token", options)
        with open(os.path.join(os.path.dirname(collector.__file__), "collector.py")) as h:
            source = h.read()
        self.assertNotRegex(source, r"environ(\.get)?\[?\(?[\"'][A-Z_]*TOKEN")


if __name__ == "__main__":
    unittest.main()
