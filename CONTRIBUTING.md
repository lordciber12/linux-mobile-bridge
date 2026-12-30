# Contributing

Thanks for helping. Back to the [README](README.md). / Gracias por ayudar.

## Ground rules

* Keep the scope small and the safety model intact: see [docs/SAFETY.md](docs/SAFETY.md). A change must never add erase, wipe, flash, restore, root, jailbreak, lock/activation bypass or password-cracking code paths.
* Python standard library only (target 3.9+). No telemetry, no outbound network access, no `shell=True`. All processes go through `runner.py`.
* New user-visible text goes in `i18n.py` in **both** English and Spanish.
* Say honestly what you tested. Real-device results (model, OS version, tool versions) are very welcome in issues.
* Do not add donation or funding links or placeholder text to the documentation; tests check for them.

## Development

```bash
git clone https://github.com/lordciber12/linux-mobile-bridge.git
cd linux-mobile-bridge
python3 -m unittest discover -s tests     # or: make test
python3 -m compileall linux_mobile_bridge
```

Tests use fake binaries and recorded outputs (`tests/fixtures/`); please add a fixture or fake-runner test with every behaviour change. If you change the CLI, update the README and `CHANGELOG.md`; `tests/test_docs.py` checks that the README only mentions real subcommands and that its relative links resolve.

## Pull requests

Small, focused pull requests with a short description of what changed and how it was verified. Contributions are accepted under the MIT license of this repository.

## Reporting problems

Open an issue with steps to reproduce. For anything security-related, do **not** open a public issue: see [SECURITY.md](SECURITY.md).

Independent project; not affiliated with Apple, Google, libimobiledevice or 3uTools.
