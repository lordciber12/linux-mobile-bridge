"""Documentation and asset checks: valid SVG, no placeholders or funding text, links, commands."""
import os
import re
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET

from _util import fixture  # noqa: F401  (puts the repository root on sys.path)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
        return fh.read()


DOC_FILES = ["README.md", "CONTRIBUTING.md", "SECURITY.md", "CHANGELOG.md",
             "docs/LIMITATIONS.md", "docs/LIMITACIONES.md", "docs/SAFETY.md",
             "docs/PRIOR_ART.md", "docs/ARCHITECTURE.md", "docs/UDEV_AND_PERMISSIONS.md"]
SVG_FILES = ["assets/logo.svg", "assets/banner.svg", "assets/social-preview.svg"]


def help_text(*args):
    env = dict(os.environ, PYTHONPATH=ROOT)
    res = subprocess.run([sys.executable, "-m", "linux_mobile_bridge"] + list(args) + ["--help"],
                         cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         universal_newlines=True)
    assert res.returncode == 0, res.stderr
    return res.stdout


def subcommands(*args):
    for m in re.finditer(r"\{([a-z0-9,-]+)\}", help_text(*args)):
        if m.group(1) != "en,es":  # skip the --lang choices
            return set(m.group(1).split(","))
    return set()


class SvgTests(unittest.TestCase):
    def test_svgs_are_valid_xml(self):
        sizes = {"assets/logo.svg": ("256", "256"), "assets/banner.svg": ("1280", "320"),
                 "assets/social-preview.svg": ("1280", "640")}
        for rel in SVG_FILES:
            root = ET.parse(os.path.join(ROOT, rel)).getroot()
            self.assertEqual(root.tag, "{http://www.w3.org/2000/svg}svg", rel)
            self.assertEqual((root.get("width"), root.get("height")), sizes[rel], rel)
            text = read(rel)
            self.assertIn("#0b1020", text)
            self.assertIn("#22d3ee", text)
            self.assertIn("#8b5cf6", text)
            self.assertNotIn("<script", text)
            self.assertNotIn("http://www.w3.org/1999/xlink", text)
            self.assertNotRegex(text, r'(href|src)="https?:')


class TextTests(unittest.TestCase):
    def test_no_placeholders(self):
        words = re.compile(r"\b(TODO|TBD|FIXME)\b|TO BE FILLED|PAYPAL_URL|KOFI_URL|"
                           r"SPONSORS_URL|APP_NAME|APP_SLUG|ONE_LINE_PITCH")
        lorem = re.compile(r"lorem ipsum", re.I)
        for rel in DOC_FILES + ["ci/github-workflows/tests.yml.example"]:
            m = words.search(read(rel)) or lorem.search(read(rel))
            self.assertIsNone(m, "%s: placeholder %r" % (rel, m and m.group(0)))

    def test_no_funding_text(self):
        for rel in DOC_FILES:
            low = read(rel).lower()
            for bad in ("paypal", "ko-fi", "kofi", "sponsors", "donate"):
                self.assertNotIn(bad, low, "%s mentions %s" % (rel, bad))
        self.assertFalse(os.path.exists(os.path.join(ROOT, "FUNDING.yml")))
        self.assertFalse(os.path.exists(os.path.join(ROOT, ".github", "FUNDING.yml")))

    def test_readme_basics(self):
        text = read("README.md")
        self.assertIn("https://github.com/lordciber12/linux-mobile-bridge/releases/latest", text)
        self.assertIn("© 2026 Anthony Atencio / Elementx Corporation", text)
        for needle in ("assets/banner.svg", "assets/logo.svg", "## English", "## Español",
                       "Honest limitations", "Limitaciones honestas", "Safety model",
                       "Modelo de seguridad"):
            self.assertIn(needle, text)

    def test_ci_example_is_inactive_and_outside_github_dir(self):
        text = read("ci/github-workflows/tests.yml.example")
        self.assertIn("NOT ACTIVE", text)
        self.assertIn("python -m unittest discover -s tests", text)
        for v in ("3.9", "3.10", "3.11", "3.12", "3.13"):
            self.assertIn('"%s"' % v, text)


class LinkTests(unittest.TestCase):
    def test_relative_links_resolve(self):
        pat = re.compile(r'\]\(([^)\s]+)\)|(?:src|href)="([^"]+)"')
        for rel in ("README.md", "CONTRIBUTING.md", "SECURITY.md") + tuple(
                f for f in DOC_FILES if f.startswith("docs/")):
            base = os.path.dirname(os.path.join(ROOT, rel))
            for m in pat.finditer(read(rel)):
                link = m.group(1) or m.group(2)
                if re.match(r"^(https?:|mailto:|#)", link):
                    continue
                path = link.split("#")[0]
                self.assertTrue(os.path.exists(os.path.normpath(os.path.join(base, path))),
                                "%s: broken link %s" % (rel, link))


class CommandTests(unittest.TestCase):
    def test_readme_commands_exist_in_cli(self):
        top = subcommands()
        self.assertIn("doctor", top)
        nested = {name: subcommands(name) for name in top}
        text = read("README.md")
        code = re.findall(r"`([^`\n]+)`", text)
        for block in re.findall(r"```[a-z]*\n(.*?)```", text, re.S):
            code.extend(block.splitlines())
        seen = set()
        for snippet in code:
            snippet = snippet.split("#")[0]
            for m in re.finditer(r"(?:^|[\s;|(])lmb((?:\s+[^\s`;|)]+)*)", snippet):
                words = m.group(1).split()
                # skip global options (--lang es, --json) before the subcommand
                i = 0
                while i < len(words) and words[i].startswith("-"):
                    i += 2 if words[i] == "--lang" else 1
                if i >= len(words):
                    continue
                cmd = words[i]
                if cmd.startswith(("<", "[")):
                    continue
                self.assertIn(cmd, top, "README mentions unknown command: lmb %s" % cmd)
                seen.add(cmd)
                if nested[cmd] and i + 1 < len(words):
                    sub = words[i + 1]
                    if not sub.startswith(("-", "<", "[")):
                        self.assertIn(sub, nested[cmd], "README mentions unknown: lmb %s %s" % (cmd, sub))
        # every real subcommand is documented in the README
        self.assertEqual(top - seen, set(), "README does not mention: %s" % sorted(top - seen))


if __name__ == "__main__":
    unittest.main()
