# udev rules and permissions

*Resumen (ES): si `adb` o `idevice_id` no ven tu dispositivo por permisos, instala los paquetes de reglas udev de tu distribución; no escribas reglas con IDs inventados.*

Back to the [README](../README.md). This page is generic on purpose: it lists no vendor IDs.

## Why permissions matter

On Linux a regular user needs permission to open the USB device node. Without it, `adb devices` can show `no permissions` and the phone looks absent.

## Android

1. Install your distribution's platform-tools / `adb` package. Many distributions ship the udev rules together with it or in a separate package such as `android-udev` (name varies: check your distribution's package search).
2. Reconnect the phone, then run `lmb recover --restart-adb` (it runs `adb kill-server`, then `adb start-server`).
3. On the phone, enable USB debugging and accept the RSA prompt.
4. If it still fails, read the official [adb documentation](https://developer.android.com/tools/adb) and your distribution's wiki. Writing your own rule needs your device's vendor ID, which you can read with `lsusb`; do not copy IDs from random sources.

## iPhone / iPad

1. Install `usbmuxd` and the libimobiledevice tools (see the README table).
2. Make sure the `usbmuxd` service is running (on systemd systems it usually starts on demand when a device is plugged in; `systemctl status usbmuxd` shows it).
3. Unlock the device and accept "Trust this computer?".
4. `lmb recover` prints a checklist for pairing and trust problems.

## Notes

* Do not run `lmb` as root to get around permissions; fix the rules instead.
* Behaviour differs between distributions and versions. This page was not tested on real hardware.
