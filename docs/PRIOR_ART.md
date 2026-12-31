# Prior art

*Resumen (ES): `lmb` envuelve herramientas existentes en lugar de reemplazarlas. Esta página se escribió de memoria y no se reverificó en línea; consulta la documentación de cada proyecto.*

Back to the [README](../README.md).

**Source of these notes:** written from general knowledge. The author's sandbox had web access only for checking that the links below respond; the feature descriptions were **not re-verified** against each project's current documentation, so they are kept deliberately conservative.

| Tool | What it does | Relation to `lmb` |
|---|---|---|
| [libimobiledevice](https://github.com/libimobiledevice/libimobiledevice) | Open-source library and command-line tools (`idevice_id`, `ideviceinfo`, `idevicebackup2`, `idevicesyslog`, ...) that talk to iOS devices without Apple software | The iOS back end of `lmb`: `lmb` runs these tools, it does not reimplement the protocol |
| [ifuse](https://github.com/libimobiledevice/ifuse) | Mounts the iPhone's Media area as a folder (FUSE) | Manual alternative to `lmb files` on iOS; `ideviceinstaller` (same project family) installs apps, which `lmb` does not do |
| [pymobiledevice3](https://github.com/doronz88/pymobiledevice3) | Pure-Python iOS client with a broad feature set, including newer iOS services | More capable and heavier; use it when you need what libimobiledevice does not cover. `lmb` has a deliberately small scope |
| [idevicerestore](https://github.com/libimobiledevice/idevicerestore) | Restores or updates iOS firmware | Destructive; refused by `lmb` |
| [usbmuxd](https://github.com/libimobiledevice/usbmuxd) | Daemon that multiplexes connections to iOS devices over USB | Required by the libimobiledevice tools; `lmb` only documents it |
| [Android platform-tools / ADB](https://developer.android.com/tools/adb) | Official command-line tools for Android devices | The Android back end of `lmb`, used with a strict allowlist |
| [scrcpy](https://github.com/Genymobile/scrcpy) | Shows and controls an Android device's screen from a computer | Different job (screen mirroring); complements `lmb` |
| [KDE Connect](https://kdeconnect.kde.org) | Integrates a phone with a desktop (notifications, file sharing, ...) over the network | Different job; needs an app on the phone |
| [go-ios](https://github.com/danielpaulus/go-ios) | iOS tooling written in Go | Independent alternative with its own scope |
| 3uTools ([3u.com](https://www.3u.com)) | Closed-source, Windows-only phone management program | Reference point only. `lmb` is not equivalent, copies none of its code or branding, and refuses the risky operations such programs often offer |

## Why wrap instead of replace

* The device protocols are complex and change with every iOS and Android release; the projects above are maintained by people who follow those changes.
* A thin, auditable layer is easier to make safe: one runner, one allowlist, one policy file.
* Users keep full access to the underlying tools; `lmb` adds guard rails, redaction, consent steps and a simple GUI.
