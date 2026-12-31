"""``lmb gui``: a local web interface. This is the ONLY module that uses ``http.server``.

It only listens (127.0.0.1, random port) and never makes outbound connections. Every request
needs the per-session token and a loopback Host header; every POST also needs a same-origin
check. Every action calls the same functions as the command line (cli, files, backup, logs,
recover), so safety.py and runner.py apply unchanged.
"""

import argparse
import hashlib
import hmac
import html
import http.cookies
import http.server
import json
import os
import plistlib
import re
import secrets
import threading
import urllib.parse
import webbrowser

from . import __version__, backup, cli, files, logs, recover, redact
from .i18n import CATALOG, LANGUAGES, t
from .runner import FakeRunner, RunnerError, ToolMissing
from .safety import ActionClass, SafetyError, require_confirmation

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gui_assets")
COOKIE = "lmb_token"
LANG_COOKIE = "lmb_lang"
MAX_BODY = 64 * 1024

CSP = ("default-src 'none'; style-src 'self'; script-src 'self'; img-src 'self' data:; "
       "connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
SECURITY_HEADERS = {
    "Content-Security-Policy": CSP,
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
    "X-Frame-Options": "DENY",
}
STATIC = {"/static/app.css": ("app.css", "text/css; charset=utf-8"),
          "/static/app.js": ("app.js", "application/javascript; charset=utf-8")}

_DEMO_ANDROID, _DEMO_IOS = "FAKE-ANDROID-0001", "FAKE-IPHONE-0002"


class HttpError(Exception):
    def __init__(self, status, key):
        Exception.__init__(self, key)
        self.status, self.key = status, key


def demo_runner():
    """FakeRunner with canned answers for the two clearly FAKE demo devices."""
    plist = plistlib.dumps({"DeviceName": "FAKE iPhone (demo)", "ProductType": "FAKE-iPhone",
                            "ProductVersion": "0.0 (fake)", "DeviceClass": "iPhone",
                            "SerialNumber": "FAKE-SERIAL", "UniqueDeviceID": _DEMO_IOS})
    props = ("[ro.product.manufacturer]: [FAKE]\n[ro.product.model]: [FAKE-Phone]\n"
             "[ro.build.version.release]: [0 (fake)]\n[ro.serialno]: [%s]\n" % _DEMO_ANDROID)
    battery = "Current Battery Service state:\n  level: 80\n  status: 3\n  health: 2\n  powered: false\n"
    ls_android = "total 0\ndrwxr-xr-x 2 FAKE FAKE 4096 2026-01-01 00:00 DEMO-FAKE-FOLDER\n"
    return FakeRunner({
        ("adb", ("devices", "-l")): "List of devices attached\n%s device usb:1-1 model:FAKE-Phone "
                                   "device:fake transport_id:1\n" % _DEMO_ANDROID,
        ("adb", ("-s", _DEMO_ANDROID, "shell", "getprop")): props,
        ("adb", ("-s", _DEMO_ANDROID, "shell", "dumpsys", "battery")): battery,
        ("adb", ("-s", _DEMO_ANDROID, "shell", "ls", "-la", "/sdcard")): ls_android,
        ("adb", ("kill-server",)): "", ("adb", ("start-server",)): "",
        ("fastboot", ("devices",)): "",
        ("idevice_id", ("-l",)): _DEMO_IOS + "\n",
        ("idevicename", ("-u", _DEMO_IOS)): "FAKE iPhone (demo)\n",
        ("ideviceinfo", ("-u", _DEMO_IOS, "-x")): plist,
        ("afcclient", ("-u", _DEMO_IOS, "ls", "/DCIM")): "DCIM\nDownloads\n(FAKE demo listing)\n",
    })


def _demo_which(name):
    return "/demo/" + name


def device_ref(device):
    return hashlib.sha256(device["id"].encode("utf-8")).hexdigest()[:12]


class GuiServer(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, runner, which, demo=False, lang="en", token=None):
        # 127.0.0.1 only, port 0 = the OS picks a random free port.
        http.server.ThreadingHTTPServer.__init__(self, ("127.0.0.1", 0), Handler)
        self.runner, self.which, self.demo, self.lang = runner, which, demo, lang
        self.token = token or secrets.token_urlsafe(32)
        self.port = self.server_address[1]
        self.hosts = {"127.0.0.1:%d" % self.port, "localhost:%d" % self.port}
        self.lock = threading.Lock()   # one device action at a time

    def url(self):
        return "http://127.0.0.1:%d/?token=%s" % (self.port, self.token)


def make_server(runner=None, which=None, demo=False, lang="en", token=None):
    if demo:
        runner, which = demo_runner(), _demo_which
    return GuiServer(runner, which, demo=demo, lang=lang, token=token)


def _read_asset(name):
    with open(os.path.join(ASSETS, name), "rb") as fh:
        return fh.read()


class Handler(http.server.BaseHTTPRequestHandler):
    server_version = "lmb-gui"
    sys_version = ""

    def log_message(self, fmt, *args):   # quiet: URLs may carry the token
        pass

    # ------------------------------------------------------------ plumbing
    def _send(self, status, body, ctype, extra=()):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        for k, v in SECURITY_HEADERS.items():
            self.send_header(k, v)
        for k, v in extra:
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def send_error(self, code, message=None, explain=None):
        self._send(code, "%d\n" % code, "text/plain; charset=utf-8")

    def _json(self, status, obj):
        self._send(status, json.dumps(obj), "application/json; charset=utf-8")

    def _cookies(self):
        jar = http.cookies.SimpleCookie()
        try:
            jar.load(self.headers.get("Cookie", ""))
        except http.cookies.CookieError:
            pass
        return {k: m.value for k, m in jar.items()}

    def _lang(self, cookies):
        lang = cookies.get(LANG_COOKIE)
        return lang if lang in LANGUAGES else self.server.lang

    def _token_ok(self, candidate):
        return bool(candidate) and hmac.compare_digest(candidate.encode("utf-8"),
                                                       self.server.token.encode("utf-8"))

    def _csrf_ok(self):
        site, origin = self.headers.get("Sec-Fetch-Site"), self.headers.get("Origin")
        if site is None and origin is None:
            return False
        if site is not None and site != "same-origin":
            return False
        if origin is not None and origin != "http://" + (self.headers.get("Host") or ""):
            return False
        return self.headers.get("Content-Type", "").split(";")[0].strip() == "application/json"

    # ------------------------------------------------------------ dispatch
    def do_GET(self):
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")

    def do_HEAD(self):
        self._handle("GET")

    def do_PUT(self):
        self._deny(405)

    do_DELETE = do_PATCH = do_OPTIONS = do_PUT

    def _deny(self, status):
        self._send(status, "%d\n" % status, "text/plain; charset=utf-8", [("Allow", "GET, POST")])

    def _handle(self, method):
        if self.headers.get("Host") not in self.server.hosts:   # DNS rebinding defence
            return self._send(403, "403\n", "text/plain; charset=utf-8")
        parts = urllib.parse.urlsplit(self.path)
        query = urllib.parse.parse_qs(parts.query)
        cookies = self._cookies()
        lang = self._lang(cookies)
        path = parts.path
        first_load = (method == "GET" and path == "/" and self._token_ok((query.get("token") or [""])[0]))
        if not (first_load or self._token_ok(cookies.get(COOKIE)) or
                self._token_ok(self.headers.get("X-LMB-Token"))):
            return self._send(401, t(lang, "gui_err_unauthorized") + "\n", "text/plain; charset=utf-8")
        try:
            if method == "POST" and not self._csrf_ok():
                raise HttpError(403, "gui_err_forbidden")
            if method == "GET" and path == "/":
                return self._index(query, cookies, lang, first_load)
            if method == "GET" and path in STATIC:
                name, ctype = STATIC[path]
                return self._send(200, _read_asset(name), ctype)
            if path.startswith("/api/"):
                body = self._body() if method == "POST" else {}
                data = Api(self.server, lang).route(method, path, query, body)
                return self._json(200, data)
            raise HttpError(404, "gui_err_not_found")
        except HttpError as e:
            self._json(e.status, {"error": t(lang, e.key)})
        except Exception as e:  # never leak a traceback to the browser
            self._json(500, {"error": type(e).__name__})

    def _body(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 <= length <= MAX_BODY:
                raise ValueError
            data = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        except (ValueError, UnicodeDecodeError):
            raise HttpError(400, "gui_err_bad_request")
        if not isinstance(data, dict):
            raise HttpError(400, "gui_err_bad_request")
        return data

    def _index(self, query, cookies, lang, first_load):
        new_lang = (query.get("lang") or [""])[0]
        if first_load or new_lang in LANGUAGES:
            attrs = "; Path=/; SameSite=Strict; HttpOnly"
            extra = [("Location", "/")]
            if first_load:
                extra.append(("Set-Cookie", COOKIE + "=" + self.server.token + attrs))
            if new_lang in LANGUAGES:
                extra.append(("Set-Cookie", LANG_COOKIE + "=" + new_lang + attrs))
            return self._send(302, "", "text/plain; charset=utf-8", extra)
        self._send(200, render_index(lang, self.server.demo), "text/html; charset=utf-8")


def render_index(lang, demo):
    page = _read_asset("index.html").decode("utf-8")
    banner = ""
    if demo:
        banner = ('<div class="demo-banner" role="note"><span aria-hidden="true">&#9888;</span> '
                  '<span>%s</span></div>' % html.escape(t(lang, "gui_demo_banner")))
    values = {"lang": lang, "demo": "1" if demo else "0", "demo_banner": banner,
              "title_prefix": "[DEMO] " if demo else "", "version": __version__,
              "cur_en": 'aria-current="true"' if lang == "en" else "",
              "cur_es": 'aria-current="true"' if lang == "es" else ""}

    def sub(m):
        key = m.group(1)
        if key in values:
            return values[key]
        return html.escape(t(lang, key))
    return re.sub(r"\{\{(\w+)\}\}", sub, page)


# ---------------------------------------------------------------- actions (same code as the CLI)

def _num(value, low, high, default=None):
    if value in (None, ""):
        return default
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise HttpError(400, "gui_err_bad_request")
    if not low <= number <= high:
        raise HttpError(400, "gui_err_bad_request")
    return number


def _text(body, key, required=True):
    value = body.get(key, "")
    if not isinstance(value, str) or (required and not value.strip()) or "\x00" in value:
        raise HttpError(400, "gui_err_bad_request")
    return value


class Api(object):
    def __init__(self, server, lang):
        self.s, self.lang = server, lang

    def ctx(self, typed=""):
        self.out, self.err = [], []
        return {"lang": self.lang, "runner": self.s.runner, "out": self.out.append,
                "err": self.err.append, "which": self.s.which, "input": lambda prompt: typed,
                "backup_parser": None, "files_parser": None}

    def call(self, fn, *args):
        """Run a core function like cli.main does and turn the outcome into JSON."""
        try:
            code = fn(*args)
        except (cli.CliError, backup.BackupError) as e:
            self.err.append(t(self.lang, e.key, **e.kw))
            code = e.code
        except SafetyError as e:
            self.err.append(str(e))
            code = 2
        except ToolMissing as e:
            self.err.append(t(self.lang, "tool_missing", tool=str(e)))
            code = 1
        except RunnerError as e:
            self.err.append(t(self.lang, "command_failed", tool=str(e)))
            code = 1
        return {"ok": code == 0, "code": code, "output": "\n".join(self.out),
                "errors": "\n".join(self.err), "demo": False}

    def devices(self):
        with self.s.lock:
            return cli.collect_devices(self.s.runner)

    def device(self, body):
        ref = _text(body, "device")
        found, missing = self.devices()
        for d in found:
            if device_ref(d) == ref:
                return d
        raise HttpError(404, "device_not_found")

    def confirmed(self, body, device, action=ActionClass.DEVICE_CHANGE):
        """Typed confirmation, checked with safety.py before anything is called."""
        typed = body.get("confirm", "")
        try:
            require_confirmation(action, typed if isinstance(typed, str) else "",
                                 device["name"], device["id"])
        except SafetyError:
            raise HttpError(403, "change_refused")
        return typed

    def demo_skipped(self):
        return {"ok": True, "code": 0, "output": t(self.lang, "gui_demo_skipped"), "errors": "", "demo": True}

    def act(self, fn, device, args, typed, ctx):
        """Run a write action; with --demo the (fake) device is never touched."""
        if self.s.demo:
            return self.demo_skipped()
        with self.s.lock:
            return self.call(fn, args, ctx, device)

    # ------------------------------------------------------------ routes
    def route(self, method, path, query, body):
        name = (method, path)
        q = lambda k: (query.get(k) or [""])[0]   # noqa: E731
        if name == ("GET", "/api/i18n"):
            keys = [k for k in CATALOG["en"] if k.startswith("gui_")] + ["no_devices", "doctor_found", "doctor_missing"]
            return {k: t(self.lang, k) for k in keys}
        if name == ("GET", "/api/devices"):
            found, missing = self.devices()
            return {"demo": self.s.demo, "missing": missing, "devices": [
                {"ref": device_ref(d), "name": d["name"], "platform": d["platform"],
                 "state": d["state"], "id": redact.mask_id(d["id"])} for d in found]}
        if name == ("GET", "/api/info"):
            device = self.device({"device": q("device")})
            with self.s.lock:
                info = cli.gather_info(self.s.runner, device)
            return {"info": cli._mask_info(info)}
        if name == ("GET", "/api/files"):
            device = self.device({"device": q("device")})
            return self.act_read(files.ls, device, argparse.Namespace(path=q("path")))
        if name == ("GET", "/api/doctor"):
            return self.doctor()
        if name == ("GET", "/api/recover"):
            return self.act_read_plain(recover.cmd_recover, argparse.Namespace(restart_adb=False, json=False))
        if name == ("GET", "/api/backups"):
            return self.backup_list()
        if name == ("GET", "/api/restore-plan"):
            return self.act_read_plain(backup.restore_plan, argparse.Namespace(path=None))
        if method == "POST":
            return self.post(path, body)
        raise HttpError(404, "gui_err_not_found")

    def act_read(self, fn, device, args):
        ctx = self.ctx()
        with self.s.lock:
            return self.call(fn, args, ctx, device)

    def act_read_plain(self, fn, args):
        ctx = self.ctx()
        with self.s.lock:
            return self.call(fn, args, ctx)

    def doctor(self):
        ctx = self.ctx()
        res = self.call(cli.cmd_doctor, argparse.Namespace(json=True), ctx)
        data = json.loads(res["output"])
        hints = []
        for distro in ("Debian/Ubuntu", "Fedora", "Arch"):
            pk = sorted({v[distro] for v in data["missing_packages"].values()})
            if pk:
                hints.append(t(self.lang, "doctor_install", distro=distro, packages=" ".join(pk)))
        return {"tools": data["tools"], "hints": "\n".join(hints)}

    def backup_list(self):
        if self.s.demo:
            return {"root": "(demo)", "backups": [{"name": "DEMO-FAKE-BACKUP", "created": "2026-01-01T00:00:00Z",
                                                   "platform": "android", "device": "FAKE"}]}
        ctx = self.ctx()
        res = self.call(backup.list_backups, argparse.Namespace(dest=None, json=True), ctx)
        return json.loads(res["output"]) if res["ok"] else {"backups": []}

    def post(self, path, body):
        if path == "/api/files/pull":
            device = self.device(body)
            args = argparse.Namespace(remote=_text(body, "remote"), local_dir=_text(body, "local_dir"))
            return self.act(files.pull, device, args, "", self.ctx())
        if path == "/api/files/push":
            device = self.device(body)
            typed = self.confirmed(body, device)
            args = argparse.Namespace(local=_text(body, "local"), remote=_text(body, "remote"),
                                      overwrite=bool(body.get("overwrite")))
            return self.act(files.push, device, args, typed, self.ctx(typed))
        if path == "/api/backup/create":
            device = self.device(body)
            typed = self.confirmed(body, device, ActionClass.DEVICE_CHANGE)   # consent = typed confirmation
            args = argparse.Namespace(dest=None, folders=_text(body, "folders", required=False) or backup.DEFAULT_FOLDERS,
                                      yes_i_own_this_device=False, device_confirm=None)
            return self.act(backup.create, device, args, typed, self.ctx(typed))
        if path == "/api/backup/verify":
            args = argparse.Namespace(path=_text(body, "path"), json=False)
            if self.s.demo:
                return self.demo_skipped()
            return self.act_read_plain(backup.verify, args)
        if path == "/api/logs":
            device = self.device(body)
            args = argparse.Namespace(seconds=_num(body.get("seconds"), 1, 600),
                                      max_lines=_num(body.get("max_lines"), 1, 100000, logs.DEFAULT_MAX_LINES),
                                      out=None, redact=bool(body.get("redact")), crash_reports=None)
            return self.act(logs.save_logs, device, args, "", self.ctx())
        if path == "/api/recover/restart-adb":
            return self.act_read_plain(recover.cmd_recover, argparse.Namespace(restart_adb=True, json=False))
        if path == "/api/recover/reboot":
            device = self.device(body)
            typed = self.confirmed(body, device)
            target = body.get("target") or None
            if target not in (None, "recovery", "bootloader"):
                raise HttpError(400, "gui_err_bad_request")
            return self.act(recover.reboot, device, argparse.Namespace(to=target), typed, self.ctx(typed))
        raise HttpError(404, "gui_err_not_found")


def run(args, ctx):
    """Entry point of ``lmb gui``."""
    server = make_server(runner=ctx["runner"], which=ctx["which"], demo=args.demo, lang=ctx["lang"])
    url = server.url()
    print("Linux Mobile Bridge GUI: " + url, flush=True)
    if args.demo:
        print(t(ctx["lang"], "demo_banner"), flush=True)
    print("127.0.0.1 only. Press Ctrl+C to stop.", flush=True)
    if not args.no_browser:
        try:
            webbrowser.open(url)
        except Exception:  # no browser available: the URL above still works
            pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0
