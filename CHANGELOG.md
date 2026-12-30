# Changelog

## 0.1.0

Initial foundation.

- Safety policy (READ / LOCAL_WRITE / DEVICE_CHANGE / FORBIDDEN) and typed confirmation.
- Single subprocess wrapper with a read-only allowlist and a fake runner for tests.
- Parsers for `adb devices -l`, `getprop`, `dumpsys battery` and `ideviceinfo`.
- Redaction of serials, UDIDs, IMEI, MAC addresses, phone numbers and SSIDs.
- Commands: `doctor`, `devices` (with `--demo`), `info`, `report`; English and Spanish.
