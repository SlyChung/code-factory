"""V20 (K3): every setting the kit reads with a default (factory_config.DEFAULTS, and VAULT_DEFAULTS for [vault]) is in
docs/build/factory.toml.md under its own table, with its default, and a value of the wrong kind is refused when
factory.toml is read (so `factory check`, and every other command, refuses it), naming the setting.

    python3 -m unittest discover -s tests -p 'test_v20_settings.py'
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "hooks"))
sys.path.insert(0, os.path.join(REPO, "tests"))
import factory_config  # noqa: E402
from test_factory_mcp_settings import BASE  # noqa: E402

DOC = os.path.join(REPO, "docs", "build", "factory.toml.md")
# a setting whose default is "unset" takes one kind of value when set
WHEN_SET = {
    ("fence", "bash_scan_sha256_prefix"): str, ("caps", "letter_cutoff"): str, ("caps", "spec_tier"): str,
    ("ops", "rebuild_script"): str, ("monitor", "status_cmd"): str, ("monitor", "public_host"): str,
    ("fresh", "agents"): list, ("watch", "alarm_cmd"): list, ("board", "order_budget"): dict,
    ("runs", "notice_cmd"): list, ("board", "extra_places_max"): int,      # v21 (K1)
    ("board", "inspector_rulings"): int,      # v22.2 (K2)
    ("board", "phase_check_where"): str,      # v22.3 (K6)
    ("tracker", "adapter"): str, ("tracker", "url"): str,      # v2.0.0 (part 5, K1)
}


def settings():
    """[(table, key, default)] of every setting with a default."""
    out = [(t, k, v) for t, keys in factory_config.DEFAULTS.items() for k, v in keys.items()]
    return out + [("vault", k, v) for k, v in factory_config.VAULT_DEFAULTS.items()]


def kind_of(table, key, default):
    if default is None:
        return WHEN_SET[(table, key)]
    return type(default)


# a default the kit works out from other settings when the key is left out; the page says how
COMPUTED = {("launcher", "plugin_dirs")}
WRONG = {int: '"x"', float: '"x"', bool: '"x"', str: "12", list: '"x"', dict: '"x"'}


def section(text, table):
    m = re.search(r"^## `\[%s\]`.*?$(.*?)(?=^## )" % re.escape(table), text, re.S | re.M)
    return m.group(1) if m else ""


def shown(default):
    """The ways the page may write a default."""
    if isinstance(default, bool):
        return ["true" if default else "false"]
    if isinstance(default, int):
        return [str(default), "{:,}".format(default)]
    if isinstance(default, float):
        return [repr(default), str(default).rstrip("0").rstrip(".")]
    if isinstance(default, str):
        return [default] if default else ['""']
    if default is None:
        return ["unset", "Unset", "left out", "Left out", "none", "None"]
    if not default:
        return ["[]" if isinstance(default, list) else "{}"]
    return []                     # a filled list or table: the page shows it in its own words


class Documented(unittest.TestCase):

    def test_every_setting_is_under_its_table_with_its_default(self):
        with open(DOC, encoding="utf-8") as h:
            text = h.read()
        missing, no_default = [], []
        for table, key, default in settings():
            if (table, key) in COMPUTED:
                continue
            body = section(text, table)
            if "`%s`" % key not in body and "`%s." % key not in body and "%s =" % key not in body:
                missing.append("%s.%s" % (table, key))
                continue
            ways = shown(default)
            if ways and not any(w in body for w in ways):
                no_default.append("%s.%s (%r)" % (table, key, default))
        self.assertEqual(missing, [], "not under its table")
        self.assertEqual(no_default, [], "its default not shown")


class Checked(unittest.TestCase):

    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="v20-settings-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def write(self, extra):
        path = os.path.join(self.tmp, "factory.toml")
        with open(path, "w") as h:
            h.write(BASE.format(root=self.tmp) + extra)
        return path

    def test_the_defaults_are_taken(self):
        factory_config.load(self.write(""))

    def test_a_value_of_the_wrong_kind_is_refused_by_name(self):
        import tomllib
        taken = []
        for table, key, default in settings():
            if (table, key) in factory_config.FALLS_BACK:     # the usage gate's threshold: its own fallback, at 87
                continue
            bad = tomllib.loads("v = %s" % WRONG[kind_of(table, key, default)])["v"]
            data = tomllib.loads(BASE.format(root=self.tmp))
            data[table] = dict(data.get(table) or {}, **{key: bad})
            with self.subTest(setting="%s.%s" % (table, key)):
                try:
                    factory_config.Config(data, self.write(""))
                except factory_config.ConfigError as e:
                    self.assertIn("%s.%s" % (table, key), str(e))
                    continue
                taken.append("%s.%s = %r" % (table, key, bad))
        self.assertEqual(taken, [], "read without a word")

    def test_factory_check_refuses_it_naming_the_setting(self):
        path = self.write('\n[drain]\nmax_listed = "x"\n')
        env = dict(os.environ, FACTORY_TOML=path)
        env.pop("CLAUDECODE", None)
        r = subprocess.run([sys.executable, os.path.join(REPO, "tests", "run_detached.py"), sys.executable,
                            os.path.join(REPO, "bin", "factory"), "check"], capture_output=True, text=True, env=env,
                           cwd=self.tmp)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn("drain.max_listed", r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
