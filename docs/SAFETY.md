# Safety model

*Resumen (ES): cada acción se clasifica como READ, LOCAL_WRITE, DEVICE_CHANGE o FORBIDDEN; lo prohibido siempre se rechaza y los cambios en el dispositivo exigen escribir el nombre del dispositivo o los últimos 4 caracteres de su id.*

Back to the [README](../README.md). The policy lives in `linux_mobile_bridge/safety.py` and `linux_mobile_bridge/runner.py`.

## Classes

| Class | Meaning | Examples |
|---|---|---|
| `READ` | Reads from a device, changes nothing | `devices`, `info`, `report`, `files ls`, `logs` |
| `LOCAL_WRITE` | Writes only on this computer | `backup create`, `files pull`, `logs --out`, never overwriting existing paths |
| `DEVICE_CHANGE` | Changes a device; needs a typed confirmation | `files push` (Android), `recover reboot`, `recover exit-recovery`, `logs --crash-reports` |
| `FORBIDDEN` | Always refused with "refused by safety policy" | see below |

## What is refused, and why

Erase / wipe / factory reset, flashing, `fastboot` flash/erase/format/oem, `adb sideload`, `idevicerestore`, firmware changes, root, jailbreak, `adb backup`/`restore`, `idevicebackup2` restore/erase/password changes, activation / iCloud / Google-account / FRP bypass, passcode or backup-password cracking, MDM removal, disabling anti-theft, identifier spoofing, deleting files on a device (`rm`, `rmdir`), and `idevicecrashreport -k`.

Why: these can destroy a person's data, or defeat protections (locks, anti-theft, encryption) that exist to protect the owner. `lmb` is for owners looking after their own devices.

## Mechanics

* **One subprocess wrapper.** Only `runner.py` starts processes. It takes a list of arguments (never a shell), applies a timeout, and runs only allowlisted commands. Unknown commands are refused, not guessed.
* **Typed confirmation.** For `DEVICE_CHANGE`, the effect is described first, then the user types the device name or the last 4 characters of its id. A bare `--yes` is not enough; the non-interactive form needs `--yes-i-own-this-device --device-confirm <last4>`. The GUI collects the same text and the server re-checks it.
* **No overwriting.** Local files, backups and logs are always created new; existing paths are refused. On Android, `push` refuses an existing remote file unless `--overwrite`.
* **Privacy.** Device ids are masked and reports redacted by default; `--show-ids` and `--unredacted` opt out. No telemetry; no outbound network access. The GUI listens on `127.0.0.1` only and needs a per-session token.
* **Backup passwords.** The iOS backup password prompt goes to your terminal; `lmb` never sees it.

This describes what the code is designed to do. It was tested with fake binaries only and has had no independent security review.
