"""Every stylesheet, script and font a served page references must resolve (from the page's own URL) to a 200 with
the right content type. Run against the sample server (/) and the collector (/ and /login). Loopback, port 0, temp
dirs only. Nothing here proves the page renders: there is no browser."""
import http.client
import os
import re
import sys
import threading
import unittest
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.realpath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import serve_sample  # noqa: E402
from _collector_support import Http, Tree  # noqa: E402

CSS_REF = re.compile(r"""@import\s+(?:url\(\s*)?["']?([^"')\s;]+)["']?|url\(\s*["']?([^"')\s]+)["']?\s*\)""", re.I)
JS_TYPES = ("text/javascript", "application/javascript", "application/x-javascript")


class _Refs(HTMLParser):
    def __init__(self):
        super().__init__()
        self.sheets, self.scripts, self.base = [], [], False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "base":
            self.base = True
        elif tag == "link" and "stylesheet" in (a.get("rel") or "").lower() and a.get("href") is not None:
            self.sheets.append(a["href"])
        elif tag == "script" and a.get("src") is not None:
            self.scripts.append(a["src"])


def check_page_assets(tc, get, page="/"):
    """get(path) -> (status, content_type, body). Resolves each reference against the page URL (CSS refs against the
    CSS file's URL), as a browser would, and asserts 200 and a fitting content type. Returns the URLs fetched."""
    status, _, body = get(page)
    tc.assertEqual(status, 200, page)
    p = _Refs()
    p.feed(body.decode("utf-8"))
    tc.assertFalse(p.base, page + " must not use <base>")
    tc.assertTrue(p.sheets and p.scripts, page + " references no stylesheets/scripts")
    fetched = []
    for href in p.sheets:
        css_url = urljoin(page, href)
        tc.assertFalse(urlsplit(css_url).netloc, "off-origin: " + css_url)
        st, ct, css = get(css_url)
        tc.assertEqual(st, 200, "%s (%s from %s)" % (css_url, href, page))
        tc.assertTrue(ct.startswith("text/css"), "%s content-type %r" % (css_url, ct))
        fetched.append(css_url)
        for m in CSS_REF.finditer(css.decode("utf-8")):
            ref = m.group(1) or m.group(2)
            if ref.startswith("data:"):
                continue
            sub = urljoin(css_url, ref)
            tc.assertFalse(urlsplit(sub).netloc, "off-origin: " + sub)
            st, _, _ = get(sub)
            tc.assertEqual(st, 200, "%s (%s in %s)" % (sub, ref, css_url))
            fetched.append(sub)
    for src in p.scripts:
        js_url = urljoin(page, src)
        tc.assertFalse(urlsplit(js_url).netloc, "off-origin: " + js_url)
        st, ct, _ = get(js_url)
        tc.assertEqual(st, 200, "%s (%s from %s)" % (js_url, src, page))
        tc.assertTrue(ct.split(";")[0].strip().lower() in JS_TYPES, "%s content-type %r" % (js_url, ct))
        fetched.append(js_url)
    return fetched


def _fetch(port):
    def get(path):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        try:
            c.request("GET", path, headers={"Host": "localhost:%d" % port})
            r = c.getresponse()
            return r.status, r.getheader("Content-Type") or "", r.read()
        finally:
            c.close()
    return get


class SamplePageAssets(unittest.TestCase):
    def test_index(self):
        srv = serve_sample.make_server(0)
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            self.assertEqual(srv.server_address[0], "127.0.0.1")
            fetched = check_page_assets(self, _fetch(srv.server_address[1]), "/")
            self.assertTrue(any(u.endswith(".woff2") for u in fetched), "no font file was followed from the CSS")
        finally:
            srv.shutdown()
            srv.server_close()
            t.join(5)


class CollectorPageAssets(unittest.TestCase):
    def setUp(self):
        self.t = Tree()
        self.addCleanup(self.t.close)
        self.t.write_meter()
        # the REAL static/ dir, not the stub index the other collector tests use; no login: / and /static/* need none
        self.http = Http(self.t.app(static_dir=os.path.join(ROOT, "static")), login=False)
        self.addCleanup(self.http.close)
        self.get = _fetch(self.http.port)

    def test_index(self):
        fetched = check_page_assets(self, self.get, "/")
        self.assertTrue(any(u.endswith(".woff2") for u in fetched), "no font file was followed from the CSS")

    def test_login(self):
        check_page_assets(self, self.get, "/login")


if __name__ == "__main__":
    unittest.main()
