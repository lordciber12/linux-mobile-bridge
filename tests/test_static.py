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
            for node in ast.walk(tree):
                mods = []
                if isinstance(node, ast.Import):
                    mods = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0:
                    mods = [node.module or ""]
                for m in mods:
                    self.assertNotIn(m.split(".")[0], NETWORK, name)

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
