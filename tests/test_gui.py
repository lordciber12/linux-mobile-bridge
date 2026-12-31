import http.client
import json
import re
import threading
import unittest
from html.parser import HTMLParser

from _util import fixture  # noqa: F401
from linux_mobile_bridge import gui, i18n
from linux_mobile_bridge.runner import RunResult
from test_cli import fake


class Client(object):
    """http.client against the ephemeral 127.0.0.1 port of a server running in a thread."""

    def __init__(self, server, cookie=True):
        self.server, self.port = server, server.port
        self.cookie = "lmb_token=" + server.token if cookie else None

    def request(self, method, path, body=None, headers=None, host=None, cookie=None, same_origin=False):
        h = {"Host": host or "127.0.0.1:%d" % self.port}
        cookie = cookie if cookie is not None else self.cookie
        if cookie:
            h["Cookie"] = cookie
        if method == "POST":
            h["Content-Type"] = "application/json"
            if same_origin:
                h["Origin"] = "http://" + h["Host"]
                h["Sec-Fetch-Site"] = "same-origin"
        h.update(headers or {})
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            conn.request(method, path, body=json.dumps(body) if body is not None else None, headers=h)
            resp = conn.getresponse()
            return resp.status, resp, resp.read().decode("utf-8")
        finally:
            conn.close()

    def get(self, path, **kw):
        return self.request("GET", path, **kw)

    def post(self, path, body, **kw):
        kw.setdefault("same_origin", True)
        return self.request("POST", path, body=body, **kw)


class Served(unittest.TestCase):
    demo = True
    runner = None

    def setUp(self):
        self.server = gui.make_server(runner=self.runner, which=lambda n: "/usr/bin/" + n, demo=self.demo)
        self.thread = threading.Thread(target=self.server.serve_forever, args=(0.05,), daemon=True)
        self.thread.start()
        self.c = Client(self.server)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(5)


class SecurityTests(Served):
    def test_no_token_refused(self):
        for path in ("/", "/static/app.js", "/static/app.css", "/api/devices", "/api/i18n"):
            status, _, _ = self.c.get(path, cookie="")
            self.assertIn(status, (401, 403), path)
        status, _, _ = self.c.request("POST", "/api/logs", body={}, cookie="", same_origin=True)
        self.assertIn(status, (401, 403))

    def test_wrong_token_refused(self):
        self.assertEqual(self.c.get("/", cookie="lmb_token=wrong")[0], 401)
        self.assertEqual(self.c.get("/?token=wrong", cookie="")[0], 401)
        self.assertEqual(self.c.get("/api/devices", cookie="", headers={"X-LMB-Token": "nope"})[0], 401)
        self.assertEqual(self.c.get("/api/devices", cookie="", headers={"X-LMB-Token": self.server.token})[0], 200)
        # the query token is only accepted for the first page load
        self.assertEqual(self.c.get("/api/devices?token=" + self.server.token, cookie="")[0], 401)

    def test_first_load_sets_strict_httponly_cookie(self):
        status, resp, _ = self.c.get("/?token=" + self.server.token, cookie="")
        self.assertEqual(status, 302)
        self.assertEqual(resp.getheader("Location"), "/")
        cookie = resp.getheader("Set-Cookie")
        self.assertIn("lmb_token=" + self.server.token, cookie)
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Strict", cookie)

    def test_bad_host_refused(self):
        for host in ("evil.example:%d" % self.server.port, "127.0.0.1", "localhost:1",
                     "127.0.0.1.evil.test:%d" % self.server.port, "[::1]:%d" % self.server.port):
            self.assertEqual(self.c.get("/", host=host)[0], 403, host)
            self.assertEqual(self.c.get("/api/devices", host=host)[0], 403, host)
        self.assertEqual(self.c.get("/", host="localhost:%d" % self.server.port)[0], 200)

    def test_security_headers_everywhere(self):
        for path, kw in (("/", {}), ("/static/app.css", {}), ("/static/app.js", {}),
                         ("/api/devices", {}), ("/nope", {}), ("/", {"cookie": ""})):
            _, resp, _ = self.c.get(path, **kw)
            self.assertEqual(resp.getheader("Content-Security-Policy"), gui.CSP, path)
            self.assertEqual(resp.getheader("X-Content-Type-Options"), "nosniff", path)
            self.assertEqual(resp.getheader("Referrer-Policy"), "no-referrer", path)
        for part in ("default-src 'none'", "style-src 'self'", "script-src 'self'", "img-src 'self' data:",
                     "connect-src 'self'", "base-uri 'none'", "form-action 'self'", "frame-ancestors 'none'"):
            self.assertIn(part, gui.CSP)

    def test_post_without_csrf_refused(self):
        body = {"device": "x", "path": "/tmp"}
        self.assertEqual(self.c.post("/api/logs", body, same_origin=False)[0], 403)
        self.assertEqual(self.c.post("/api/logs", body, same_origin=False,
                                     headers={"Origin": "http://evil.example"})[0], 403)
        self.assertEqual(self.c.post("/api/logs", body, headers={"Sec-Fetch-Site": "cross-site"})[0], 403)
        self.assertEqual(self.c.post("/api/logs", body, headers={"Origin": "http://127.0.0.1:1"})[0], 403)
        self.assertEqual(self.c.post("/api/logs", body, headers={"Content-Type": "text/plain"})[0], 403)

    def test_other_methods_refused(self):
        self.assertEqual(self.c.request("PUT", "/api/logs")[0], 405)
        self.assertEqual(self.c.request("DELETE", "/")[0], 405)

    def test_binds_loopback_only(self):
        self.assertEqual(self.server.server_address[0], "127.0.0.1")
        self.assertGreater(self.server.port, 0)
        self.assertEqual(len(self.server.token) >= 32, True)


class PageTests(Served):
    def page(self, lang="en"):
        status, _, text = self.c.get("/", cookie="lmb_token=%s; lmb_lang=%s" % (self.server.token, lang))
        self.assertEqual(status, 200)
        return text

    def test_both_languages_render(self):
        en, es = self.page("en"), self.page("es")
        self.assertIn('<html lang="en">', en)
        self.assertIn(">Devices<", en)
        self.assertIn('<html lang="es">', es)
        self.assertIn(">Dispositivos<", es)
        self.assertNotIn("{{", en + es)
        status, resp, _ = self.c.get("/?lang=es")
        self.assertEqual((status, resp.getheader("Location")), (302, "/"))
        self.assertIn("lmb_lang=es", resp.getheader("Set-Cookie"))
        _, _, js_es = self.c.get("/api/i18n", cookie="lmb_token=%s; lmb_lang=es" % self.server.token)
        self.assertEqual(json.loads(js_es)["gui_nav_devices"], i18n.t("es", "gui_nav_devices"))

    def test_landmarks_skip_link_and_live_region(self):
        page = self.page()
        for tag in ("<header", "<nav", "<main", "<footer"):
            self.assertIn(tag, page)
        self.assertRegex(page, r'<a class="skip" href="#main">')
        self.assertIn('id="main"', page)
        self.assertRegex(page, r'role="status" aria-live="polite"')
        self.assertIn("<svg", page)
        self.assertIn("aria-label=", page)
        for view in ("devices", "detail", "files", "backups", "logs", "recovery", "doctor", "about"):
            self.assertIn('id="view-%s"' % view, page)

    def test_all_form_controls_have_labels(self):
        class P(HTMLParser):
            def __init__(self):
                HTMLParser.__init__(self)
                self.labels, self.controls, self.in_label = set(), [], 0

            def handle_starttag(self, tag, attrs):
                a = dict(attrs)
                if tag == "label":
                    self.in_label += 1
                    if a.get("for"):
                        self.labels.add(a["for"])
                if tag in ("input", "select", "textarea"):
                    self.controls.append((a.get("id"), self.in_label > 0, a.get("aria-label")))

            def handle_endtag(self, tag):
                if tag == "label":
                    self.in_label -= 1
        p = P()
        p.feed(self.page())
        self.assertGreater(len(p.controls), 10)
        for cid, wrapped, aria in p.controls:
            self.assertTrue(wrapped or aria or cid in p.labels, cid)

    def test_no_inline_script_or_style_and_no_external_urls(self):
        page = self.page()
        self.assertNotRegex(page, r"<script(?![^>]*\ssrc=)")
        self.assertNotRegex(page, r'\sstyle="')
        self.assertNotRegex(page, r"<style")
        self.assertNotRegex(page, r'\son[a-z]+="')
        texts = [page, self.c.get("/static/app.css")[2], self.c.get("/static/app.js")[2]]
        for text in texts:
            self.assertTrue(text.strip())
            for url in re.findall(r"(?:https?:)?//[A-Za-z0-9.\-\[\]:]+[^\s\"')]*", text):
                if url.startswith("//") and not url.startswith("//www"):
                    self.fail("protocol-relative URL: " + url)
                ok = (url.startswith("http://www.w3.org/2000/svg") or "127.0.0.1" in url or "localhost" in url)
                self.assertTrue(ok, "external URL: " + url)
        self.assertNotRegex(texts[1], r"@import|url\(")

    def test_js_text_keys_exist_in_catalogue(self):
        js = self.c.get("/static/app.js")[2]
        keys = set(re.findall(r"tr\('(\w+)'\)", js)) | set(re.findall(r"'(doctor_\w+)'", js))
        page_keys = set(re.findall(r"\{\{(gui_\w+)\}\}", gui._read_asset("index.html").decode()))
        for lang in ("en", "es"):
            for key in keys | page_keys:
                self.assertIn(key, i18n.CATALOG[lang], key)
            served = json.loads(self.c.get("/api/i18n", cookie="lmb_token=%s; lmb_lang=%s" % (
                self.server.token, lang))[2])
            for key in keys:
                self.assertIn(key, served)

    def test_js_element_ids_exist_in_page(self):
        js = self.c.get("/static/app.js")[2]
        ids = set(re.findall(r'id="([\w-]+)"', self.page()))
        used = set(re.findall(r"\$\('([\w-]+)'\)", js))
        self.assertGreater(len(used), 25)
        self.assertEqual(sorted(used - ids), [])
        for view in re.search(r"VIEWS = \[(.*?)\]", js).group(1).replace("'", "").replace(" ", "").split(","):
            self.assertIn("view-" + view, ids)
            self.assertIn("h-" + view, ids)

    def test_demo_banner(self):
        for lang in ("en", "es"):
            page = self.page(lang)
            self.assertIn('class="demo-banner"', page)
            self.assertIn("DEMO DATA", page)
            self.assertIn("[DEMO]", page)
        devices = json.loads(self.c.get("/api/devices")[2])
        self.assertTrue(devices["demo"])
        self.assertTrue(all("FAKE" in d["name"] for d in devices["devices"]))

    def test_demo_actions_never_run(self):
        devs = json.loads(self.c.get("/api/devices")[2])["devices"]
        android = [d for d in devs if d["platform"] == "android"][0]
        ios = [d for d in devs if d["platform"] == "ios"][0]
        info = json.loads(self.c.get("/api/info?device=" + android["ref"])[2])["info"]
        self.assertEqual(info["model"], "FAKE-Phone")
        self.assertNotIn("FAKE-ANDROID-0001", json.dumps(info))
        listing = json.loads(self.c.get("/api/files?device=%s&path=/DCIM" % ios["ref"])[2])
        self.assertIn("FAKE", listing["output"])
        bad = self.c.post("/api/files/push", {"device": android["ref"], "local": "/tmp/x", "remote": "/sdcard/x",
                                              "confirm": "nope"})
        self.assertEqual(bad[0], 403)
        ok = self.c.post("/api/files/push", {"device": android["ref"], "local": "/tmp/x", "remote": "/sdcard/x",
                                             "confirm": "0001"})
        self.assertEqual(ok[0], 200)
        self.assertTrue(json.loads(ok[2])["demo"])
        self.assertFalse([c for c in self.server.runner.calls if c[1][:3] == ("-s", "FAKE-ANDROID-0001", "push")])

    def test_doctor_and_recover_and_backups(self):
        doc = json.loads(self.c.get("/api/doctor")[2])
        self.assertTrue(all(doc["tools"].values()))
        rec = json.loads(self.c.get("/api/recover")[2])
        self.assertTrue(rec["ok"])
        self.assertIn("FAKE", json.dumps(json.loads(self.c.get("/api/backups")[2])))
        self.assertIn("RISKS", json.loads(self.c.get("/api/restore-plan")[2])["output"])


class DeviceChangeTests(Served):
    demo = False
    runner = None

    def setUp(self):
        self.runner = fake()
        self.runner.responses[("adb", ("-s", "1A2B3C4D5E6F", "reboot"))] = RunResult(0, "", "")
        Served.setUp(self)

    def device(self):
        devs = json.loads(self.c.get("/api/devices")[2])["devices"]
        return [d for d in devs if d["platform"] == "android" and d["state"] == "device"][0]

    def rebooted(self):
        return [c for c in self.runner.calls if c[1][-1:] == ("reboot",)]

    def test_ids_are_masked_in_api(self):
        dev = self.device()
        self.assertNotIn("1A2B3C4D5E6F", json.dumps(self.c.get("/api/devices")[2]))
        info = self.c.get("/api/info?device=" + dev["ref"])[2]
        self.assertNotIn("1A2B3C4D5E6F", info)
        self.assertIn("Pixel", info)

    def test_change_without_typed_confirmation_refused(self):
        dev = self.device()
        for confirm in (None, "", "   ", "yes", True, "wrong", "5E6", "1A2B3C4D5E6F-x"):
            body = {"device": dev["ref"], "target": ""}
            if confirm is not None:
                body["confirm"] = confirm
            status, _, _ = self.c.post("/api/recover/reboot", body)
            self.assertEqual(status, 403, repr(confirm))
        self.assertEqual(self.rebooted(), [])

    def test_push_and_backup_need_confirmation_too(self):
        dev = self.device()
        push = {"device": dev["ref"], "local": "/etc/hostname", "remote": "/sdcard/x"}
        self.assertEqual(self.c.post("/api/files/push", push)[0], 403)
        self.assertEqual(self.c.post("/api/backup/create", {"device": dev["ref"]})[0], 403)
        self.assertFalse([c for c in self.runner.calls if "push" in c[1] or "pull" in c[1]])

    def test_change_with_typed_confirmation_runs_core_code(self):
        dev = self.device()
        status, _, text = self.c.post("/api/recover/reboot", {"device": dev["ref"], "confirm": "5E6F"})
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(text)["ok"])
        self.assertEqual(len(self.rebooted()), 1)
        status, _, text = self.c.post("/api/recover/reboot", {"device": dev["ref"], "confirm": "Pixel_7"})
        self.assertEqual(status, 200)
        self.assertEqual(len(self.rebooted()), 2)

    def test_forbidden_target_and_unknown_device(self):
        dev = self.device()
        self.assertEqual(self.c.post("/api/recover/reboot", {"device": dev["ref"], "confirm": "5E6F",
                                                             "target": "fastboot flash"})[0], 400)
        self.assertEqual(self.c.post("/api/recover/reboot", {"device": "deadbeef", "confirm": "5E6F"})[0], 404)
        self.assertEqual(self.rebooted(), [])


def _lum(hexcolor):
    rgb = [int(hexcolor[i:i + 2], 16) / 255.0 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a, b):
    hi, lo = sorted((_lum(a), _lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


class ContrastTests(unittest.TestCase):
    def palette(self):
        css = gui._read_asset("app.css").decode("utf-8")
        root = re.search(r":root\s*\{(.*?)\}", css, re.S).group(1)
        return dict(re.findall(r"--([\w-]+):\s*(#[0-9a-fA-F]{6})\s*;", root))

    def test_palette_is_the_ordered_one(self):
        p = self.palette()
        self.assertEqual((p["bg"], p["surface"], p["accent"], p["violet"]),
                         ("#0b1020", "#121a30", "#22d3ee", "#8b5cf6"))

    def test_text_pairs_meet_wcag_aa(self):
        p = self.palette()
        pairs = [("text", "bg"), ("text", "surface"), ("text", "surface-2"), ("muted", "bg"),
                 ("muted", "surface"), ("accent", "bg"), ("accent", "surface"), ("accent", "surface-2"),
                 ("violet-text", "bg"), ("violet-text", "surface"), ("ok", "bg"), ("ok", "surface"),
                 ("warn", "bg"), ("warn", "surface"), ("err", "bg"), ("err", "surface"),
                 ("on-accent", "accent"), ("on-accent", "text")]
        for fg, bg in pairs:
            self.assertGreaterEqual(contrast(p[fg], p[bg]), 4.5, "%s on %s" % (fg, bg))
        self.assertGreaterEqual(contrast("#1a1200", p["warn"]), 4.5)   # demo banner

    def test_non_text_pairs_meet_3_to_1(self):
        p = self.palette()
        for fg in ("violet", "accent", "border", "focus"):
            self.assertGreaterEqual(contrast(p[fg], p["bg"]), 3.0, fg)
            self.assertGreaterEqual(contrast(p[fg], p["surface"]), 3.0, fg)

    def test_css_accessibility_rules(self):
        css = gui._read_asset("app.css").decode("utf-8")
        for needle in (":focus-visible", "prefers-reduced-motion: reduce", "max-width: 30rem", ".skip:focus"):
            self.assertIn(needle, css)


if __name__ == "__main__":
    unittest.main()
