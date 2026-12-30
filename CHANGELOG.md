# Changelog

## Unreleased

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
