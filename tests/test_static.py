import ast
import os
import string
import unittest

from _util import fixture  # noqa: F401
from linux_mobile_bridge import i18n

PKG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "linux_mobile_bridge")
NETWORK = {"socket", "ssl", "urllib", "urllib2", "http", "httplib", "requests", "ftplib",
           "smtplib", "telnetlib", "xmlrpc", "asyncio", "websocket", "websockets", "aiohttp",
           "poplib", "imaplib", "socketserver", "webbrowser"}
# Documented allowlist: ONLY gui.py (the local web interface) may import these, and only these
# exact modules: http.server (it listens on 127.0.0.1, it never connects out), http.cookies,
# urllib.parse (string parsing only) and webbrowser (opens the user's browser at the local URL).
# Outbound clients (http.client, urllib.request, socket, requests...) stay forbidden everywhere.
NETWORK_ALLOWLIST = {"gui.py": {"http.server", "http.cookies", "urllib.parse", "webbrowser"}}
OUTBOUND_CALLS = {"urlopen", "create_connection", "connect", "connect_ex", "HTTPConnection",
                  "HTTPSConnection", "getaddrinfo", "gethostbyname", "urlretrieve"}


def imported_modules(node):
    if isinstance(node, ast.Import):
        return [a.name for a in node.names]
    if isinstance(node, ast.ImportFrom) and node.level == 0:
        base = node.module or ""
        return [base] + [base + "." + a.name for a in node.names]
    return []


def fields(text):
    return sorted(f for _, f, _, _ in string.Formatter().parse(text) if f)


def sources():
    for name in sorted(os.listdir(PKG)):
        if name.endswith(".py"):
            path = os.path.join(PKG, name)
            with open(path, encoding="utf-8") as fh:
                yield name, ast.parse(fh.read(), path)


class StaticTests(unittest.TestCase):
    def test_no_shell_true(self):
        for name, tree in sources():
            for node in ast.walk(tree):
                if isinstance(node, ast.keyword) and node.arg == "shell":
                    self.fail("shell= keyword used in " + name)
                if isinstance(node, ast.Attribute) and node.attr in ("system", "popen"):
                    self.fail("os.system/popen used in " + name)

    def test_no_network_imports(self):
        for name, tree in sources():
            allowed = NETWORK_ALLOWLIST.get(name, set())
            for node in ast.walk(tree):
                for m in imported_modules(node):
                    if m.split(".")[0] in NETWORK:
                        self.assertIn(m, allowed, "%s imports %s" % (name, m))
                if isinstance(node, ast.Attribute):
                    self.assertNotIn(node.attr, OUTBOUND_CALLS, name)
                if isinstance(node, ast.Name):
                    self.assertNotIn(node.id, OUTBOUND_CALLS, name)

    def test_network_allowlist_is_gui_only(self):
        self.assertEqual(set(NETWORK_ALLOWLIST), {"gui.py"})
        for m in NETWORK_ALLOWLIST["gui.py"]:
            self.assertNotIn(m, ("http.client", "urllib.request", "socket", "ssl"))

    def test_subprocess_only_in_runner(self):
        for name, tree in sources():
            for node in ast.walk(tree):
                if isinstance(node, ast.Import) and any(a.name == "subprocess" for a in node.names):
                    self.assertEqual(name, "runner.py")
                if isinstance(node, ast.ImportFrom) and node.module == "subprocess":
                    self.fail("from subprocess import in " + name)

    def test_i18n_parity(self):
        en, es = i18n.CATALOG["en"], i18n.CATALOG["es"]
        self.assertEqual(set(en), set(es))
        for key in en:
            self.assertTrue(en[key].strip() and es[key].strip(), key)
            self.assertEqual(fields(en[key]), fields(es[key]), key)


if __name__ == "__main__":
    unittest.main()
