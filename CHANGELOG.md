# Changelog

## Unreleased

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
