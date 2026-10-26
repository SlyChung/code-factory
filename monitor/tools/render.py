#!/usr/bin/env python3
"""Render the fleet-monitor page headlessly and capture screenshots.

    .venv-render/bin/python tools/render.py [--out tests/renders]

Starts tools/serve_sample.py in-process on 127.0.0.1 port 0, drives the system Chromium with Playwright
(no browser download; override the executable with FACTORY_RENDER_CHROMIUM), and writes the 12 PNGs the design
package ships ({strips,wall,lanes,mail}-{desktop-dark,desktop-light}, *-phone-dark), taken with the replay paused
(a huge replay interval), plus after-replay-strips-desktop-dark.png taken with a short replay interval right after
the scripted subagent appears, plus the SCENARIO_SHOTS (simulator scenarios played through the real collector Fleet).

Exits non-zero if any HTTP response >= 400, console error, page error or failed request is seen, or if the
page never goes live (clock still the placeholder) within 10 s.

Transport: normally Chromium talks to the server directly. If Chromium refuses to open http:// pages at all
(net::ERR_ACCESS_DENIED, seen with the snap Chromium inside the agent sandbox), the tool falls back to a bridge:
Playwright routing answers each request from the same in-process server, and EventSource is replaced by a shim
fed from a real streaming connection to the server's SSE endpoint. The page code and the server are unchanged.
"""
import argparse
import http.client
import itertools
import os
import queue
import sys
import threading

sys.dont_write_bytecode = True
ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import serve_sample  # noqa: E402

CHROMIUM = os.environ.get("FACTORY_RENDER_CHROMIUM", "/usr/bin/chromium-browser")
PLACEHOLDER = "-- --- -- · --:--:--"
VIEWS = ("strips", "wall", "lanes", "mail")
# (name suffix, width, viewport height, theme). Package PNGs are full-page at device scale factor 1.
SHOTS = (("desktop-dark", 1440, 900, "dark"), ("desktop-light", 1440, 900, "light"), ("phone-dark", 390, 844, "dark"))
# Computed font-size (px) of the open Mail message title, by capture width: the package's .v-title is 28 px,
# 23 px under 820 px. A tag rule such as `.view h2` outranking `.v-title` makes this 13 px (a finding of the first render run).
TITLE_PX = {1440: "28px", 390: "23px"}
PAUSED_INTERVAL = 3600.0   # replay effectively paused: the first scripted event would come an hour in
AFTER_INTERVAL = 2.0       # short replay: the subagent appears at step 6, i.e. ~12 s
LIVE_TIMEOUT_MS = 10000
# (file, serve_sample scenario, view, width, height, theme, JS condition to wait for before the capture)
RUNNING_READY = ("() => Array.from(document.querySelectorAll('#view-%s .age, #view-%s .c-age'))"
                 ".some(n => /^running Bash\\s/.test(n.textContent))")
SCENARIO_SHOTS = tuple(
    ("running-%s-desktop-dark.png" % v, "long-tool", v, 1440, 900, "dark", RUNNING_READY % (v, v))
    for v in ("strips", "wall", "lanes")) + (
    ("running-lanes-phone-dark.png", "long-tool", "lanes", 390, 844, "dark", RUNNING_READY % ("lanes", "lanes")),
    ("running-strips-phone-dark.png", "long-tool", "strips", 390, 844, "dark", RUNNING_READY % ("strips", "strips")))
CONTEXT_READY = ("() => Array.from(document.querySelectorAll('#view-lanes .tok')).some(n => n.textContent === '256k / 400k')"
                 " && Array.from(document.querySelectorAll('#view-lanes .tok')).some(n => n.textContent === '— / 500k')")
SCENARIO_SHOTS += tuple(("context-lanes-%s.png" % sfx, "context", "lanes", w, h, theme, CONTEXT_READY)
                        for sfx, w, h, theme in SHOTS)
# Lanes at the long spans (stage 3), from the sample snapshot and the sample history: (file, span button text)
SPAN_SHOTS = (("lanes-1h-desktop-dark.png", "1 h"), ("lanes-6h-desktop-dark.png", "6 h"), ("lanes-24h-desktop-dark.png", "24 h"))
BINS_READY = "() => document.querySelectorAll('#view-lanes .bin').length > 0"
# History (stage 4), as the package's history screenshots: served with --moment history --history-week (the snapshot at
# Sun 11 Oct 19:18:04, the sample history extended over the week). (file, span button text or None for the 7 d default,
# width, height, theme)
HISTORY_SHOTS = (("history-desktop-dark.png", None, 1440, 900, "dark"), ("history-desktop-light.png", None, 1440, 900, "light"),
                 ("history-phone-dark.png", None, 390, 844, "dark"), ("history-1h-desktop-dark.png", "1 h", 1440, 900, "dark"),
                 ("history-6h-desktop-dark.png", "6 h", 1440, 900, "dark"), ("history-24h-desktop-dark.png", "24 h", 1440, 900, "dark"),
                 ("history-reset-desktop-dark.png", "Since reset", 1440, 900, "dark"))
HISTORY_READY = ("(label) => document.querySelectorAll('#view-history .hc').length > 0 && "
                 "(!label || (document.querySelector('#view-history .hsegc button.on') || {}).textContent === label) && "
                 "!document.querySelector('#view-history .hnote:not([hidden])')")
# Item 7 (letters awaiting a reply), as the item 7 package's screenshots: served with --awaiting (the merged sample at
# Fri 09 Oct 09:01:42; History with --moment history --history-week and the sample owed spans).
# (file, route, span button text or None, width, height, theme, history moment?)
AWAITING_SHOTS = tuple(("%s-%s.png" % (f, sfx), route, None, w, h, theme, hist)
                       for f, route, hist in (("strips-awaiting", "strips", False), ("wall-awaiting", "wall", False),
                                              ("lanes-awaiting", "lanes", False), ("mail-waits", "mail/msg-0412", False),
                                              ("history-awaiting", "history", True))
                       for sfx, w, h, theme in SHOTS) + (
    ("lanes-awaiting-6h-desktop-dark.png", "lanes", "6 h", 1440, 900, "dark", False),
    ("history-awaiting-24h-desktop-dark.png", "history", "24 h", 1440, 900, "dark", True))
AWAITING_READY = {
    "strips": "() => document.querySelectorAll('#view-strips .aw').length === 8",
    "wall": "() => document.querySelectorAll('#view-wall .aw').length === 8",
    "lanes": "() => document.querySelectorAll('#view-lanes .aw').length === 8 && document.querySelectorAll('#view-lanes .owe').length > 0",
    "mail": "() => document.querySelectorAll('#view-mail .node').length === 12 && document.querySelectorAll('#view-mail .wrow').length === 7",
    "history": "() => document.querySelectorAll('#view-history .hc').length > 0 && document.querySelectorAll('#view-history .owb > span').length > 0",
}
# Mail health (the Health screen), as the mail health package's screenshots: served with --moment health (the clock at
# Mon 12 Oct 12:00:00, /api/health from the package sample). The package's 7 d screenshot has v7 (the proposed 10-12 rule)
# selected and its All screenshot v1, so those shots click that badge; the others keep the default selection (10-06). (file, window button text or None, version badge to click or None, width, height, theme)
HEALTH_SHOTS = tuple(("health-%s.png" % sfx, None, None, w, h, theme) for sfx, w, h, theme in SHOTS) + (
    ("health-7d-desktop-dark.png", "7 d", "v7", 1440, 900, "dark"), ("health-all-desktop-dark.png", "All", "v1", 1440, 900, "dark"))
HEALTH_READY = ("(label) => { const b = document.querySelector('#view-health .hb-segc button.on'); "
                "return !!b && (!label || b.textContent === label) && document.querySelectorAll('#view-health .hb-tile').length === 6 "
                "&& document.querySelectorAll('#view-health .ch .pt').length > 0 && !!document.querySelector('#view-health .ucard .ct') }")
ICON_PATH = "/fav" + "icon.ico"


class RenderError(Exception):
    pass


class Server:
    def __init__(self, replay_interval, scenario=None, **kw):
        if scenario:
            kw["scenario"] = scenario
        self.srv = serve_sample.make_server(0, replay_interval, **kw)
        self.port = self.srv.server_address[1]
        self.url = "http://127.0.0.1:%d/" % self.port
        self.thread = threading.Thread(target=self.srv.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *a):
        self.srv.shutdown()
        self.srv.server_close()
        self.thread.join(5)


SHIM = """
(() => {
  class FakeEventSource {
    constructor(url) {
      this.url = url; this.readyState = 0; this._l = {}; this.onopen = this.onerror = this.onmessage = null;
      window.__esOpen(url).then(id => {
        this._id = id; this.readyState = 1;
        if (this.onopen) this.onopen({type: "open"});
        this._t = setInterval(() => this._poll(), 40);
      });
    }
    addEventListener(n, f) { (this._l[n] = this._l[n] || []).push(f); }
    removeEventListener(n, f) { this._l[n] = (this._l[n] || []).filter(x => x !== f); }
    async _poll() {
      const frames = await window.__esPoll(this._id);
      for (const [name, data] of frames) {
        const ev = {type: name, data: data};
        if (name === "message" && this.onmessage) this.onmessage(ev);
        (this._l[name] || []).forEach(f => f(ev));
      }
    }
    close() { this.readyState = 2; clearInterval(this._t); if (this._id) window.__esClose(this._id); }
  }
  window.EventSource = FakeEventSource;
})();
"""


class Bridge:
    """Fallback transport, see the module docstring. Python is the only network client."""

    SSE_PATH = "/ev" + "ents"

    def __init__(self, port):
        self.port, self.streams, self.ids = port, {}, itertools.count(1)

    def install(self, ctx):
        ctx.add_init_script(SHIM)
        ctx.route("http://127.0.0.1:%d/**" % self.port, self._route)
        ctx.expose_function("__esOpen", self._open)
        ctx.expose_function("__esPoll", self._poll)
        ctx.expose_function("__esClose", self._close)

    def _route(self, route):
        req = route.request
        path = req.url.split(str(self.port), 1)[1]
        try:
            c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
            keep = {k: v for k, v in req.headers.items() if k.lower() in ("content-type", "accept")}
            c.request(req.method, path, body=req.post_data_buffer, headers=keep)
            r = c.getresponse()
            body = r.read()
            hdrs = {k: v for k, v in r.getheaders() if k.lower() not in ("content-length", "connection", "transfer-encoding")}
            route.fulfill(status=r.status, headers=hdrs, body=body)
            c.close()
        except Exception:
            route.abort()

    def _open(self, url):
        sid = next(self.ids)
        q = queue.Queue()
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=None)
        self.streams[sid] = (q, conn)

        def reader():
            try:
                conn.request("GET", self.SSE_PATH, headers={"Accept": "text/event-stream"})
                r = conn.getresponse()
                name, data = "message", []
                while True:
                    line = r.fp.readline()
                    if not line:
                        break
                    line = line.decode("utf-8").rstrip("\r\n")
                    if line == "":
                        if data:
                            q.put((name, "\n".join(data)))
                        name, data = "message", []
                    elif line.startswith("event:"):
                        name = line[6:].strip()
                    elif line.startswith("data:"):
                        data.append(line[5:].lstrip())
            except Exception:
                pass
        threading.Thread(target=reader, daemon=True).start()
        return sid

    def _poll(self, sid):
        q = self.streams[sid][0]
        out = []
        while True:
            try:
                out.append(list(q.get_nowait()))
            except queue.Empty:
                return out

    def _close(self, sid):
        try:
            self.streams.pop(sid)[1].close()
        except Exception:
            pass


def new_page(browser, width, height, problems, bridge=None):
    ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=1)
    if bridge:
        bridge.install(ctx)
    page = ctx.new_page()
    page.on("response", lambda r: problems.append("HTTP %d %s" % (r.status, r.url)) if r.status >= 400 else None)
    def on_console(m):
        if m.type != "error":
            return
        if (m.location or {}).get("url", "").endswith(ICON_PATH):
            return  # the pages declare no icon, so Chromium asks for the default one and the server has none; not counted
        problems.append("console error: %s" % m.text)
    page.on("console", on_console)
    page.on("pageerror", lambda e: problems.append("pageerror: %s" % e))
    page.on("requestfailed", lambda r: problems.append("request failed: %s (%s)" % (r.url, r.failure)))
    return ctx, page


def wait_live(page):
    try:
        page.wait_for_function(
            "(ph) => { const c = document.getElementById('clock-time'); return !!c && c.textContent !== ph && "
            "c.textContent.trim() !== '' }", arg=PLACEHOLDER, timeout=LIVE_TIMEOUT_MS)
        page.wait_for_selector("#view-strips .row", state="attached", timeout=LIVE_TIMEOUT_MS)
    except Exception as e:  # playwright TimeoutError
        raise RenderError("page never went live within %d ms (clock still placeholder or no rows): %s"
                          % (LIVE_TIMEOUT_MS, str(e).splitlines()[0]))


def load(page, url, view, theme, route=None):
    page.goto(url + "#/" + (route or view), wait_until="load")
    wait_live(page)
    if page.get_attribute("html", "data-theme") != theme:
        page.click("#theme-toggle")
    got = page.get_attribute("html", "data-theme")
    if got != theme:
        raise RenderError("theme toggle did not give %s (got %s)" % (theme, got))
    page.wait_for_selector("#view-%s:not([hidden])" % view, timeout=LIVE_TIMEOUT_MS)
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(300)


def check_mail_title(page, width):
    got = page.evaluate("() => { const t = document.querySelector('#view-mail .v-title'); "
                        "if (!t) return null; const c = getComputedStyle(t); "
                        "return [c.fontSize, c.textTransform, c.letterSpacing] }")
    if got is None:
        raise RenderError("mail view shows no open message title (.v-title) at %d px" % width)
    if got[0] != TITLE_PX[width] or got[1] != "none" or got[2] != "normal":
        raise RenderError("open message title at %d px computes font-size %s text-transform %s letter-spacing %s; "
                          "expected %s none normal" % (width, got[0], got[1], got[2], TITLE_PX[width]))


def check(problems):
    if problems:
        raise RenderError("page problems:\n  " + "\n  ".join(problems))


def needs_bridge(browser, url):
    ctx = browser.new_context()
    try:
        ctx.new_page().goto(url + "api/snapshot")
        return False
    except Exception as e:
        if "ERR_ACCESS_DENIED" in str(e):
            return True
        raise
    finally:
        ctx.close()


def scenario_shots(browser, out_dir, problems, bridged, log):
    """The SCENARIO_SHOTS, each from a fresh server playing its scenario at the nominal speed."""
    files = []
    for name, scenario, view, w, h, theme, ready in SCENARIO_SHOTS:
        with Server(serve_sample.REPLAY_INTERVAL, scenario) as s:
            ctx, page = new_page(browser, w, h, problems, Bridge(s.port) if bridged else None)
            try:
                load(page, s.url, view, theme)
                try:
                    page.wait_for_function(ready, timeout=LIVE_TIMEOUT_MS, polling=50)
                except Exception:
                    raise RenderError("%s: the scenario state never showed (%s)" % (name, ready))
                page.wait_for_timeout(1300)   # let any one-shot flash finish
                page.screenshot(path=os.path.join(out_dir, name), full_page=True)
            finally:
                ctx.close()
        files.append(name)
        log("wrote %s" % name)
    check(problems)
    return files


def span_shots(browser, url, port, out_dir, problems, bridged, log):
    files = []
    for name, label in SPAN_SHOTS:
        ctx, page = new_page(browser, 1440, 900, problems, Bridge(port) if bridged else None)
        try:
            load(page, url, "lanes", "dark")
            page.locator("#view-lanes .seg-ctl button", has_text=label).click()
            try:
                page.wait_for_function(BINS_READY, timeout=LIVE_TIMEOUT_MS, polling=50)
            except Exception:
                raise RenderError("%s: no history bars appeared" % name)
            pressed = page.get_attribute("#view-lanes .seg-ctl button.on", "aria-pressed")
            if pressed != "true" or page.inner_text("#view-lanes .seg-ctl button.on") != label:
                raise RenderError("%s: the %s button is not the pressed one" % (name, label))
            page.wait_for_timeout(300)
            page.screenshot(path=os.path.join(out_dir, name), full_page=True)
        finally:
            ctx.close()
        files.append(name)
        log("wrote %s" % name)
    check(problems)
    return files


def history_shots(browser, out_dir, problems, bridged, log):
    files = []
    with Server(PAUSED_INTERVAL, moment="history", history_week=True) as s:
        for name, label, w, h, theme in HISTORY_SHOTS:
            ctx, page = new_page(browser, w, h, problems, Bridge(s.port) if bridged else None)
            try:
                load(page, s.url, "history", theme)
                if label:
                    page.locator("#view-history .hsegc button", has_text=label).first.click()
                try:
                    page.wait_for_function(HISTORY_READY, arg=label, timeout=LIVE_TIMEOUT_MS, polling=50)
                except Exception:
                    raise RenderError("%s: the History view never drew" % name)
                if page.evaluate("document.documentElement.scrollWidth") > w:
                    raise RenderError("%s: horizontal page scroll at %d px" % (name, w))
                page.wait_for_timeout(300)
                page.screenshot(path=os.path.join(out_dir, name), full_page=True)
            finally:
                ctx.close()
            files.append(name)
            log("wrote %s" % name)
    check(problems)
    return files


def awaiting_shots(browser, out_dir, problems, bridged, log):
    """The AWAITING_SHOTS (item 7), each checked for no horizontal page scroll."""
    files = []
    for hist in (False, True):
        kw = {"awaiting": True}
        if hist:
            kw.update(moment="history", history_week=True)
        with Server(PAUSED_INTERVAL, **kw) as s:
            for name, route, label, w, h, theme, is_hist in AWAITING_SHOTS:
                if is_hist != hist:
                    continue
                view = route.split("/")[0]
                ctx, page = new_page(browser, w, h, problems, Bridge(s.port) if bridged else None)
                try:
                    load(page, s.url, view, theme, route)
                    if label:
                        page.locator("#view-%s %s" % (view, ".seg-ctl button" if view == "lanes" else ".hsegc button"),
                                     has_text=label).first.click()
                    try:
                        page.wait_for_function(AWAITING_READY[view], timeout=LIVE_TIMEOUT_MS, polling=50)
                        if label and view == "lanes":
                            page.wait_for_function(BINS_READY, timeout=LIVE_TIMEOUT_MS, polling=50)
                        if label and view == "history":
                            page.wait_for_function(HISTORY_READY, arg=label, timeout=LIVE_TIMEOUT_MS, polling=50)
                    except Exception:
                        raise RenderError("%s: the awaiting chips, bands or graph never showed" % name)
                    if page.evaluate("document.documentElement.scrollWidth") > w:
                        raise RenderError("%s: horizontal page scroll at %d px" % (name, w))
                    page.wait_for_timeout(300)
                    page.screenshot(path=os.path.join(out_dir, name), full_page=True)
                finally:
                    ctx.close()
                files.append(name)
                log("wrote %s" % name)
    check(problems)
    return files


def health_shots(browser, out_dir, problems, bridged, log):
    """The HEALTH_SHOTS (mail health), each checked for no horizontal page scroll."""
    files = []
    with Server(PAUSED_INTERVAL, moment="health") as s:
        for name, label, pick, w, h, theme in HEALTH_SHOTS:
            ctx, page = new_page(browser, w, h, problems, Bridge(s.port) if bridged else None)
            try:
                load(page, s.url, "health", theme)
                if label:
                    page.locator("#view-health .hb-segc button", has_text=label).first.click()
                if pick:
                    page.locator("#view-health .vb", has_text=pick).first.click()
                try:
                    page.wait_for_function(HEALTH_READY, arg=label, timeout=LIVE_TIMEOUT_MS, polling=50)
                    if pick:
                        page.wait_for_function("(v) => (document.querySelector('#view-health .vb.sel') || {}).textContent === v",
                                               arg=pick, timeout=LIVE_TIMEOUT_MS, polling=50)
                except Exception:
                    raise RenderError("%s: the Health view never drew" % name)
                if page.evaluate("document.documentElement.scrollWidth") > w:
                    raise RenderError("%s: horizontal page scroll at %d px" % (name, w))
                page.wait_for_timeout(300)
                page.screenshot(path=os.path.join(out_dir, name), full_page=True)
            finally:
                ctx.close()
            files.append(name)
            log("wrote %s" % name)
    check(problems)
    return files


def render_all(out_dir, chromium=CHROMIUM, log=print):
    """Write the 13 PNGs plus the SCENARIO_SHOTS into out_dir. Returns {"files": [...], "after": {...state read from the DOM}, "bridged": bool}.
    Raises RenderError on any page problem."""
    from playwright.sync_api import sync_playwright
    os.makedirs(out_dir, exist_ok=True)
    problems, files, after = [], [], {}
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chromium, args=["--no-sandbox"])
        try:
            with Server(PAUSED_INTERVAL) as s:
                bridged = needs_bridge(browser, s.url)
                log("transport: %s" % ("bridge (Chromium refused http://)" if bridged else "direct http"))
                clocks = {}
                for view in VIEWS:
                    for suffix, w, h, theme in SHOTS:
                        name = "%s-%s.png" % (view, suffix)
                        ctx, page = new_page(browser, w, h, problems, Bridge(s.port) if bridged else None)
                        try:
                            load(page, s.url, view, theme)
                            t1 = page.inner_text("#clock-time")
                            if view == "mail" and w in TITLE_PX:
                                check_mail_title(page, w)
                            page.wait_for_timeout(2500)
                            t2 = page.inner_text("#clock-time")
                            clocks[name] = (t1, t2)
                            page.screenshot(path=os.path.join(out_dir, name), full_page=True)
                        finally:
                            ctx.close()
                        files.append(name)
                        log("wrote %s" % name)
                if any(a == b for a, b in clocks.values()):
                    raise RenderError("clock did not advance in: %s" % [n for n, (a, b) in clocks.items() if a == b])
                check(problems)
                files += span_shots(browser, s.url, s.port, out_dir, problems, bridged, log)
            with Server(AFTER_INTERVAL) as s:
                ctx, page = new_page(browser, 1440, 900, problems, Bridge(s.port) if bridged else None)
                try:
                    page.goto(s.url + "#/strips", wait_until="load")
                    wait_live(page)
                    rows_before = page.eval_on_selector_all("#view-strips .row", "rs => rs.length")
                    try:
                        page.wait_for_function(
                            "() => Array.from(document.querySelectorAll('#view-strips .row .nm')).some(n => n.textContent === 'label_threads')",
                            timeout=25000, polling=50)
                    except Exception:
                        raise RenderError("scripted subagent label_threads never appeared (replay interval %gs)" % AFTER_INTERVAL)
                    flashing = page.eval_on_selector_all(
                        "#view-strips .row", "rs => rs.filter(r => /(^| )fl-/.test(r.className)).map(r => r.className + ' :: ' + (r.querySelector('.nm')||{}).textContent)")
                    page.screenshot(path=os.path.join(out_dir, "after-replay-strips-desktop-dark.png"), full_page=True)
                    files.append("after-replay-strips-desktop-dark.png")
                    log("wrote after-replay-strips-desktop-dark.png")
                    after = {"rows_before": rows_before,
                             "rows_after": page.eval_on_selector_all("#view-strips .row", "rs => rs.length"),
                             "flashing_rows": flashing,
                             "states": page.eval_on_selector_all(
                                 "#view-strips .row", "rs => rs.map(r => (r.querySelector('.nm')||{}).textContent + '=' + (r.querySelector('.c-state')||{}).innerText)")}
                finally:
                    ctx.close()
                check(problems)
            files += scenario_shots(browser, out_dir, problems, bridged, log)
            files += history_shots(browser, out_dir, problems, bridged, log)
            files += awaiting_shots(browser, out_dir, problems, bridged, log)
            files += health_shots(browser, out_dir, problems, bridged, log)
        finally:
            browser.close()
    return {"files": files, "after": after, "bridged": bridged}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=os.path.join(ROOT, "tests", "renders"))
    args = ap.parse_args(argv)
    try:
        res = render_all(args.out)
    except RenderError as e:
        print("RENDER FAILED: %s" % e, file=sys.stderr)
        return 1
    print("after-replay DOM: %r" % (res["after"],))
    return 0


if __name__ == "__main__":
    sys.exit(main())
