# Limitations (English)

Spanish version: [LIMITACIONES.md](LIMITACIONES.md). Back to the [README](../README.md).

Linux Mobile Bridge (`lmb`) was tested only in a sandbox with fake binaries and recorded outputs, on Python 3.13. No real iPhone or Android was used. Everything below describes limits of the platforms themselves or of this project. Where the behaviour of a given iOS or Android version matters, it was **not verified here**: check the upstream documentation.

## iPhone / iPad (libimobiledevice)

* **Trust and unlock.** The device must be unlocked and the owner must accept the "Trust this computer?" prompt. Without it, most commands fail. `lmb recover` prints a checklist.
* **Encrypted backups.** If a backup is encrypted, `idevicebackup2` asks for the owner's backup password. `lmb` passes that prompt through to your terminal and never reads, stores, logs or tries to guess or bypass it. A lost password cannot be recovered with this tool.
* **Files (AFC).** The standard file service exposes only the Media area (photos, downloads and similar). App `Documents` folders are reachable only for apps that enable file sharing, through a separate service (`house_arrest`), which `lmb` does not implement. `lmb files` for iOS is read-only and needs `afcclient`, which only exists in newer libimobiledevice versions; `ifuse` is a manual alternative.
* **No full filesystem or app data** without a jailbreak. `lmb` never jailbreaks.
* **iOS 17 and 18.** Newer iOS versions changed how some developer-related services are reached (developer disk image, tunnel-based services, Developer Mode). Some features may therefore not work through the classic command-line tools. How each iOS version behaves was **not verified here**; check the libimobiledevice and pymobiledevice3 documentation.
* **Battery cycle count and health** are not available on every model or iOS version, so `lmb info` may omit them.
* **New iOS versions can break libimobiledevice** until upstream updates it. `lmb` can only wrap what the installed tools support.
* **Firmware restore or flashing** is destructive and out of scope: `idevicerestore` and anything that restores are refused.

## Android (ADB)

* **USB debugging** must be enabled by the owner in Developer options, and the owner must accept the RSA fingerprint prompt on the phone. Until then `adb` reports `unauthorized`.
* **MTP versus ADB.** Plugging in a phone in file-transfer (MTP) mode does not make it visible to ADB; USB debugging is a separate setting. `lmb` uses ADB only.
* **OEM differences.** Menus, defaults and some `dumpsys`/`getprop` outputs vary between manufacturers and Android versions, so some fields in `lmb info` may be empty.
* **Scoped storage.** From Android 11, shell access to `/sdcard/Android/data` and `/sdcard/Android/obb` is restricted, so `files` and `backup` may not reach app folders there.
* **`adb backup` is deprecated** and is not used. **App data cannot be read without root**, and `lmb` never roots a device, so app data is not backed up.
* **udev rules / permissions** may be needed on Linux: see [UDEV_AND_PERMISSIONS.md](UDEV_AND_PERMISSIONS.md).

## This project

* Linux only. No release or binary yet. GUI never rendered in a real browser. Python 3.9 not run. CI not run.
* `lmb` cannot restore a backup (`restore-plan` prints manual steps and runs nothing).
