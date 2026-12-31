# Changelog

## Unreleased

- Part 3b (docs and assets): bilingual README (English/Spanish) with download, install, quick start, "what works / what does not", honest limitations, comparison with existing tools and safety model; original SVG branding in `assets/` (logo, banner, social preview; validated as XML, not rendered); `docs/` (LIMITATIONS, LIMITACIONES, SAFETY, PRIOR_ART, ARCHITECTURE, UDEV_AND_PERMISSIONS); CONTRIBUTING.md and SECURITY.md; inactive CI example in `ci/github-workflows/tests.yml.example`; `tests/test_docs.py` (SVG XML validity, no placeholder or funding text, README links and commands match the real CLI). No code changes.

- `lmb gui [--demo] [--no-browser]`: local web interface (stdlib `http.server`, `127.0.0.1` only, random
  port, per-session token on every request, Host and same-origin checks, strict CSP, no external
  resources). Views: Devices, Device detail, Files, Backups, Logs, Recovery, Doctor, About/Limits;
  English/Spanish (shared i18n catalogue), dark WCAG AA theme, keyboard navigation. Actions call the
  same core functions as the CLI; device changes need the typed confirmation, re-checked server side
  with `safety.py`. `--demo` shows FAKE devices with a "DEMO DATA" banner and never runs write actions.
  `gui.py` is the only module allowed to import `http.server` (documented allowlist in the AST test;
  outbound clients stay forbidden). Never rendered in a real browser by the author; no screenshots.
- `lmb files ls|pull|push`: Android via `adb` (pull never overwrites local files; push is a
  `DEVICE_CHANGE` with typed confirmation and refuses an existing remote file without `--overwrite`).
  iOS is read-only and limited to the Media (AFC) area through `afcclient`, detected at runtime.
- `lmb logs <device>`: `adb logcat -d` / streaming or `idevicesyslog`, with `--seconds`, `--max-lines`,
  `--redact`, saved to a new local file (never overwritten). `--crash-reports` uses
  `idevicecrashreport` without `-k` (still FORBIDDEN) and needs typed confirmation.
- `lmb recover`: checklists for unauthorized, offline, recovery, DFU and fastboot; `--restart-adb`;
  `recover reboot [--to recovery|bootloader]` and `recover exit-recovery` (`irecovery -n`) need typed confirmation.
- Runner: new `run_change()` (exact `DEVICE_CHANGE` allowlist, confirmation re-checked) and `stream()`
  (time and line limits); read allowlist gains `adb shell ls`, `afcclient ls/get`, `irecovery -q`.
  Safety: `rm`/`rmdir`, `afcclient` writes and app containers, and `irecovery` file/command/exploit options are FORBIDDEN.
- `lmb backup create|list|verify|restore-plan`: local-only backups with a consent step,
  `consent.json` and a SHA-256 `manifest.sha256`. Android via `adb pull` of chosen folders,
  iOS via `idevicebackup2 backup` (its own password prompt is passed through; never read by `lmb`).
- Runner allowlist gains exactly `adb pull` and `idevicebackup2 backup`; `idevicebackup2`
  restore/erase/changepw/encryption/cloud and `adb backup/restore` are FORBIDDEN.
  `restore-plan` only prints manual steps; there is no restore code path.

## 0.1.0

Initial foundation.

- Safety policy (READ / LOCAL_WRITE / DEVICE_CHANGE / FORBIDDEN) and typed confirmation.
- Single subprocess wrapper with a read-only allowlist and a fake runner for tests.
- Parsers for `adb devices -l`, `getprop`, `dumpsys battery` and `ideviceinfo`.
- Redaction of serials, UDIDs, IMEI, MAC addresses, phone numbers and SSIDs.
- Commands: `doctor`, `devices` (with `--demo`), `info`, `report`; English and Spanish.
