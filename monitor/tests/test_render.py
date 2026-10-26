import os
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))

try:
    import playwright.sync_api  # noqa: F401
    HAVE_PLAYWRIGHT = True
except ImportError:
    HAVE_PLAYWRIGHT = False

CHROMIUM = os.environ.get("FACTORY_RENDER_CHROMIUM", "/usr/bin/chromium-browser")

EXPECTED = sorted(
    ["%s-%s.png" % (v, s) for v in ("strips", "wall", "lanes", "mail") for s in ("desktop-dark", "desktop-light", "phone-dark")]
    + ["after-replay-strips-desktop-dark.png"]
    + ["running-%s-desktop-dark.png" % v for v in ("strips", "wall", "lanes")] + ["running-lanes-phone-dark.png", "running-strips-phone-dark.png"]
    + ["context-lanes-%s.png" % s for s in ("desktop-dark", "desktop-light", "phone-dark")]
    + ["lanes-%s-desktop-dark.png" % s for s in ("1h", "6h", "24h")]
    + ["history-desktop-dark.png", "history-desktop-light.png", "history-phone-dark.png"]
    + ["history-%s-desktop-dark.png" % s for s in ("1h", "6h", "24h", "reset")]
    # item 7: letters awaiting a reply, as the item 7 package's screenshots
    + ["%s-%s.png" % (v, s) for v in ("strips-awaiting", "wall-awaiting", "lanes-awaiting", "mail-waits", "history-awaiting")
       for s in ("desktop-dark", "desktop-light", "phone-dark")]
    + ["lanes-awaiting-6h-desktop-dark.png", "history-awaiting-24h-desktop-dark.png"]
    # mail health: the Health screen, as the mail health package's screenshots
    + ["health-%s.png" % s for s in ("desktop-dark", "desktop-light", "phone-dark", "7d-desktop-dark", "all-desktop-dark")])


@unittest.skipUnless(HAVE_PLAYWRIGHT, "playwright is not importable (use .venv-render/bin/python)")
@unittest.skipUnless(os.path.exists(CHROMIUM), "chromium executable %s not found (set FACTORY_RENDER_CHROMIUM)" % CHROMIUM)
class RenderTest(unittest.TestCase):
    def test_render_is_clean_and_writes_every_png(self):
        import render  # imports serve_sample; needs no playwright until render_all runs
        with tempfile.TemporaryDirectory() as tmp:
            res = render.render_all(tmp, chromium=CHROMIUM, log=lambda *_: None)  # raises on any 4xx/5xx, console error, pageerror, failed request
            self.assertEqual(sorted(os.listdir(tmp)), EXPECTED)
            for name in EXPECTED:
                with open(os.path.join(tmp, name), "rb") as f:
                    self.assertEqual(f.read(8), b"\x89PNG\r\n\x1a\n", name)
            self.assertEqual(res["after"]["rows_after"], res["after"]["rows_before"] + 1)


if __name__ == "__main__":
    unittest.main()
