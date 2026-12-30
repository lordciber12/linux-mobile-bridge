# Linux Mobile Bridge

**[Español](#español) · [English](#english)**

---

## English

### What it is
`lmb` is a small, safe Linux command-line tool to inspect **your own** iPhone
(via libimobiledevice) and Android (via ADB) devices. Python 3.9+, standard
library only, no outbound network access (the optional GUI only listens on 127.0.0.1), no telemetry, no `shell=True`.

> **Status: early foundation (v0.1.0).** It was tested **only in a sandbox with
> fake command outputs**. It has **NOT** been tried on any real iPhone or Android
> hardware. It is not equivalent to 3uTools and does not try to be.

### Install
```bash
git clone https://github.com/lordciber12/linux-mobile-bridge.git
cd linux-mobile-bridge
python3 -m pip install --user .     # installs the `lmb` command
# or run it in place, without installing:
./lmb --help
```
You also need the device tools (`lmb doctor` tells you which are missing).

### Quick start
```bash
lmb doctor                 # which tools are installed, and install package names
lmb devices --demo         # clearly labelled FAKE devices, no hardware needed
lmb devices                # connected devices (ids masked)
lmb devices --json --show-ids
lmb info <device>          # <device> = name, model, id or last 4 chars of the id
lmb report <device>        # shareable report, redacted by default
lmb --lang es devices      # Spanish (default follows $LANG)
lmb gui --demo             # local web interface with FAKE devices (no hardware needed)
lmb gui                    # local web interface for your real devices
```

### Implemented commands
| Command | What it does |
|---|---|
| `lmb doctor` | Checks for `adb`, `fastboot`, `idevice_id`, `ideviceinfo`, `idevicename`; shows Debian/Ubuntu, Fedora and Arch package names. |
| `lmb devices` | Lists Android and iOS devices. `--demo`, `--json`, `--show-ids`. |
| `lmb info <device>` | Read-only facts (model, OS version, battery for Android, …). |
| `lmb report <device>` | Same facts with serials, UDIDs, IMEI, MAC, phone numbers and SSIDs redacted. `--unredacted` disables this. |
| `lmb backup create <device>` | Local backup after an explicit consent step (type the device name or the last 4 characters of its id, or `--yes-i-own-this-device --device-confirm <last4>`). Android: `adb pull` of `--folders` (default `/sdcard/DCIM,/sdcard/Pictures,/sdcard/Download`); app data is not backed up (`adb backup` is deprecated and app data needs root, so it is unsupported). iOS: `idevicebackup2 backup`, whose own password prompt is passed through to your terminal (never read, stored or logged by `lmb`). Default destination `~/LinuxMobileBridge/backups/<masked-id>-<timestamp>` (`--dest` to change); an existing directory is never overwritten; nothing is uploaded. Writes `consent.json` and `manifest.sha256`. |
| `lmb backup list` / `verify <dir>` / `restore-plan [dir]` | List backups (`--dest` = root); recompute the SHA-256 manifest and report changed/missing/extra files (non-zero exit on mismatch); print manual restore steps and risks. `restore-plan` never runs anything: `lmb` has no restore feature. |
| `lmb files ls <device> <path>` / `pull <device> <remote> <local-dir>` / `push <device> <local> <remote>` | Android via `adb`: list, copy to this computer (never overwrites an existing local file or folder) and copy one file to the device. `push` writes on the device, so it is a `DEVICE_CHANGE`: it prints what it will do, then needs the typed device name (or last 4 characters of the id; or `--yes-i-own-this-device --device-confirm <last4>`), and refuses if the remote file exists unless `--overwrite`. Remote paths for `ls`/`push` may only use letters, digits and `. _ / @ + = , -` (no spaces). iPhone/iPad: **read-only** `ls` and `pull` of the Media (AFC) area through `afcclient`, detected at runtime; if it is missing, `lmb` explains how to install it and that mounting with `ifuse` is the manual alternative. App sandboxes and system files are unreachable and `lmb` never jailbreaks. Nothing on a device is ever deleted. |
| `lmb logs <device>` | Saves logs to a **new** local file (default `~/LinuxMobileBridge/logs/…`, mode 0600, never overwritten; `--out FILE`). Android: `adb logcat -d` dump, or `--seconds N` to stream; iOS: `idevicesyslog` for `--seconds N` (default 10). `--max-lines N` (default 10000) and `--seconds` stop the capture. `--redact` hides ids, IMEI, MAC, phone numbers and SSIDs. `--crash-reports [DIR]` (iOS) runs `idevicecrashreport -u <udid> <dir>` and never passes `-k`/`--keep` (refused by policy). Because that tool, as far as its documentation says, removes crash reports from the device after copying them by default, this one action prints that warning and needs the typed device confirmation. |
| `lmb recover` | Detects `unauthorized`, `offline`, Android `recovery`, `fastboot`, iOS recovery and DFU, and prints a checklist for each (cable, trust prompt, unlock, restart `usbmuxd`/adb, udev: install your distribution's android-udev / platform-tools packages). `--restart-adb` runs `adb kill-server` then `adb start-server`. |
| `lmb recover reboot <device> [--to recovery\|bootloader]` / `lmb recover exit-recovery` | `DEVICE_CHANGE`: the effect is described first, then the typed device name (or last 4 characters of the id) is required. `reboot` is Android only; `exit-recovery` asks an iPhone/iPad in recovery mode to restart normally (`irecovery -n`). No erase, wipe, factory reset, flash, sideload, restore, unlock, root, jailbreak or bypass code path exists. |
| `lmb gui [--demo] [--no-browser]` | Local web interface (Devices, Device detail, Files, Backups, Logs, Recovery, Doctor, About/Limits; English/Spanish; dark theme; keyboard accessible). Standard-library `http.server` bound to `127.0.0.1` on a random free port; a random per-session token is required on every request (first load via `?token=`, then a `SameSite=Strict` `HttpOnly` cookie); the `Host` header must be `127.0.0.1:<port>` or `localhost:<port>`; POSTs also need a same-origin check; strict Content-Security-Policy and no external resources of any kind. Every action calls the same functions as the CLI (so `safety.py` and `runner.py` apply); device-changing actions (`files push`, `recover reboot`) and the backup consent need the device name or last 4 characters of its id typed in the page, and the server re-checks it with `safety.py`. Opens your default browser unless `--no-browser`. `--demo` uses the FAKE devices with a visible "DEMO DATA" banner; in demo mode write actions only check the confirmation and run nothing. Not in the GUI (CLI only): `recover exit-recovery`, `logs --crash-reports`, custom backup destination. The server can only stop with Ctrl+C in the terminal. |

### Safety model
Every command is classified as `READ`, `LOCAL_WRITE`, `DEVICE_CHANGE` or `FORBIDDEN`.

* The only subprocess wrapper (`runner.py`) takes list arguments (never a shell), has a timeout, and runs only an allowlist of read-only commands plus exactly `adb pull`, `afcclient get` and `idevicebackup2 backup` (they only write on this computer), read-only log streams with time and line limits, and a short exact list of `DEVICE_CHANGE` commands (`adb push`, `adb reboot [recovery|bootloader]`, `irecovery -n`, `idevicecrashreport -u <udid> <dir>`) that the runner executes only with the typed confirmation; `idevicebackup2 restore/erase`, `adb backup/restore` and anything that restores are FORBIDDEN.
* `FORBIDDEN` is always refused with "refused by safety policy": erase/wipe/factory reset, flashing, fastboot flash/erase/oem unlock/flashing unlock, `adb sideload`, `idevicerestore`, firmware changes, root, jailbreak, FRP/activation/iCloud/Google-account bypass, passcode or backup-password cracking, MDM removal, disabling anti-theft, identifier spoofing, `idevicecrashreport -k`.
* `DEVICE_CHANGE` actions need a typed confirmation equal to the device name or the last 4 characters of its id. A bare `--yes` is never enough. (`files push`, `recover reboot`, `recover exit-recovery` and `logs --crash-reports` are the only commands that change a device; `backup` only writes on this computer.)
* Device ids are masked by default; reports are redacted by default.

### Status of the GUI / Roadmap
Everything listed above is implemented, including the local web GUI. Like everything here it has only been tested with fake command outputs and fake binaries, never with real hardware. The GUI was additionally **never rendered in a real browser** by its author (no browser was available): HTML, CSS and JS are checked only by automated tests (security headers, labels, landmarks, palette contrast, element ids) and `node --check`. No screenshots are included.

### Tests
```bash
python3 -m unittest discover -s tests    # or: make test
```

---

## Español

### Qué es
`lmb` es una herramienta de línea de comandos pequeña y segura para Linux que
permite inspeccionar **tus propios** iPhone (con libimobiledevice) y Android
(con ADB). Python 3.9+, solo biblioteca estándar, sin acceso a red saliente (la GUI opcional solo escucha en 127.0.0.1), sin
telemetría, sin `shell=True`.

> **Estado: base inicial (v0.1.0).** Se probó **solo en un entorno aislado con
> salidas de comandos simuladas**. **NO** se ha probado con ningún iPhone o
> Android real. No equivale a 3uTools ni pretende serlo.

### Instalación
```bash
git clone https://github.com/lordciber12/linux-mobile-bridge.git
cd linux-mobile-bridge
python3 -m pip install --user .     # instala el comando `lmb`
# o ejecútalo sin instalar:
./lmb --help
```
También necesitas las herramientas de los dispositivos (`lmb doctor` te dice cuáles faltan).

### Inicio rápido
```bash
lmb doctor                 # herramientas instaladas y paquetes a instalar
lmb devices --demo         # dispositivos FALSOS claramente etiquetados
lmb devices                # dispositivos conectados (ids ocultos)
lmb devices --json --show-ids
lmb info <dispositivo>     # nombre, modelo, id o últimos 4 caracteres del id
lmb report <dispositivo>   # informe para compartir, con datos ocultos por defecto
lmb --lang es devices      # español (por defecto sigue $LANG)
lmb gui --demo             # interfaz web local con dispositivos FALSOS (sin hardware)
lmb gui                    # interfaz web local para tus dispositivos reales
```

### Comandos implementados
| Comando | Qué hace |
|---|---|
| `lmb doctor` | Comprueba `adb`, `fastboot`, `idevice_id`, `ideviceinfo`, `idevicename`; muestra los paquetes de Debian/Ubuntu, Fedora y Arch. |
| `lmb devices` | Lista dispositivos Android e iOS. `--demo`, `--json`, `--show-ids`. |
| `lmb info <dispositivo>` | Datos de solo lectura (modelo, versión del SO, batería en Android, …). |
| `lmb report <dispositivo>` | Los mismos datos con series, UDID, IMEI, MAC, teléfonos y SSID ocultos. `--unredacted` lo desactiva. |
| `lmb backup create <dispositivo>` | Copia local tras un paso de consentimiento explícito (escribe el nombre del dispositivo o los últimos 4 caracteres de su id, o `--yes-i-own-this-device --device-confirm <últimos4>`). Android: `adb pull` de `--folders` (por defecto `/sdcard/DCIM,/sdcard/Pictures,/sdcard/Download`); los datos de las apps no se copian (`adb backup` está obsoleto y los datos de las apps requieren root, así que no se admite). iOS: `idevicebackup2 backup`, cuya propia petición de contraseña llega directamente a tu terminal (`lmb` nunca la lee, guarda ni registra). Destino por defecto `~/LinuxMobileBridge/backups/<id-oculto>-<fecha>` (`--dest` para cambiarlo); nunca se sobrescribe un directorio existente; nada se sube a ningún sitio. Escribe `consent.json` y `manifest.sha256`. |
| `lmb backup list` / `verify <dir>` / `restore-plan [dir]` | Lista copias (`--dest` = raíz); recalcula el manifiesto SHA-256 e informa de archivos modificados/faltantes/sobrantes (código de salida distinto de cero si no coincide); muestra pasos manuales de restauración y sus riesgos. `restore-plan` no ejecuta nada: `lmb` no tiene función de restauración. |
| `lmb files ls <dispositivo> <ruta>` / `pull <dispositivo> <remota> <carpeta-local>` / `push <dispositivo> <local> <remota>` | Android con `adb`: listar, copiar a este equipo (nunca sobrescribe un archivo o carpeta local existente) y copiar un archivo al dispositivo. `push` escribe en el dispositivo, así que es `DEVICE_CHANGE`: muestra lo que hará, exige escribir el nombre del dispositivo (o los últimos 4 caracteres del id; o `--yes-i-own-this-device --device-confirm <últimos4>`) y se niega si el archivo remoto existe salvo `--overwrite`. Las rutas remotas de `ls`/`push` solo admiten letras, dígitos y `. _ / @ + = , -` (sin espacios). iPhone/iPad: `ls` y `pull` **solo lectura** de la zona Media (AFC) mediante `afcclient`, detectado al ejecutar; si falta, `lmb` explica cómo instalarlo y que montar con `ifuse` es la alternativa manual. Los entornos aislados de las apps y los archivos del sistema son inaccesibles y `lmb` nunca hace jailbreak. Nunca se borra nada de un dispositivo. |
| `lmb logs <dispositivo>` | Guarda registros en un archivo local **nuevo** (por defecto `~/LinuxMobileBridge/logs/…`, permisos 0600, nunca se sobrescribe; `--out ARCHIVO`). Android: volcado con `adb logcat -d`, o `--seconds N` para seguir en directo; iOS: `idevicesyslog` durante `--seconds N` (por defecto 10). `--max-lines N` (por defecto 10000) y `--seconds` detienen la captura. `--redact` oculta ids, IMEI, MAC, teléfonos y SSID. `--crash-reports [DIR]` (iOS) ejecuta `idevicecrashreport -u <udid> <dir>` y nunca pasa `-k`/`--keep` (rechazado por política). Como esa herramienta, según su documentación, elimina por defecto los informes de fallos del dispositivo tras copiarlos, esta acción muestra el aviso y exige la confirmación escrita del dispositivo. |
| `lmb recover` | Detecta `unauthorized`, `offline`, `recovery` de Android, `fastboot`, recuperación de iOS y DFU, e imprime una lista de pasos para cada caso (cable, aviso de confianza, desbloqueo, reiniciar `usbmuxd`/adb, udev: instala los paquetes android-udev / platform-tools de tu distribución). `--restart-adb` ejecuta `adb kill-server` y luego `adb start-server`. |
| `lmb recover reboot <dispositivo> [--to recovery\|bootloader]` / `lmb recover exit-recovery` | `DEVICE_CHANGE`: primero se describe el efecto y luego se exige escribir el nombre del dispositivo (o los últimos 4 caracteres del id). `reboot` es solo para Android; `exit-recovery` pide a un iPhone/iPad en modo recuperación que reinicie con normalidad (`irecovery -n`). No existe ninguna vía de código para borrar, wipe, restablecer de fábrica, flashear, sideload, restaurar, desbloquear, root, jailbreak ni saltarse bloqueos. |
| `lmb gui [--demo] [--no-browser]` | Interfaz web local (Dispositivos, Detalle, Archivos, Copias, Registros, Recuperación, Doctor, Acerca de/Límites; inglés/español; tema oscuro; accesible con teclado). Usa `http.server` de la biblioteca estándar en `127.0.0.1` y un puerto libre aleatorio; cada petición exige un token aleatorio de sesión (primera carga con `?token=`, luego cookie `SameSite=Strict` y `HttpOnly`); la cabecera `Host` debe ser `127.0.0.1:<puerto>` o `localhost:<puerto>`; los POST exigen además comprobación de mismo origen; Content-Security-Policy estricta y ningún recurso externo. Cada acción llama a las mismas funciones que la CLI (así que se aplican `safety.py` y `runner.py`); las acciones que modifican el dispositivo (`files push`, `recover reboot`) y el consentimiento de la copia exigen escribir en la página el nombre del dispositivo o los últimos 4 caracteres de su id, y el servidor lo vuelve a comprobar con `safety.py`. Abre tu navegador por defecto salvo con `--no-browser`. `--demo` usa los dispositivos FALSOS con un aviso visible "DEMO DATA"; en modo demo las acciones de escritura solo comprueban la confirmación y no ejecutan nada. Solo en la CLI (no en la GUI): `recover exit-recovery`, `logs --crash-reports`, destino de copia personalizado. El servidor solo se detiene con Ctrl+C en la terminal. |

### Modelo de seguridad
Cada comando se clasifica como `READ`, `LOCAL_WRITE`, `DEVICE_CHANGE` o `FORBIDDEN`.

* El único envoltorio de subprocesos (`runner.py`) usa listas de argumentos (nunca shell), tiene tiempo límite y solo ejecuta una lista permitida de comandos de solo lectura más exactamente `adb pull`, `afcclient get` e `idevicebackup2 backup` (solo escriben en este equipo), flujos de registros de solo lectura con límites de tiempo y de líneas, y una lista corta y exacta de comandos `DEVICE_CHANGE` (`adb push`, `adb reboot [recovery|bootloader]`, `irecovery -n`, `idevicecrashreport -u <udid> <dir>`) que el envoltorio solo ejecuta con la confirmación escrita; `idevicebackup2 restore/erase`, `adb backup/restore` y cualquier restauración son FORBIDDEN.
* `FORBIDDEN` se rechaza siempre con "refused by safety policy": borrado/wipe/restablecimiento de fábrica, flasheo, `fastboot flash/erase/oem unlock/flashing unlock`, `adb sideload`, `idevicerestore`, cambios de firmware, root, jailbreak, saltarse FRP/activación/iCloud/cuenta de Google, descifrar códigos o contraseñas de copia, quitar MDM, desactivar antirrobo, falsear identificadores, `idevicecrashreport -k`.
* Las acciones `DEVICE_CHANGE` exigen escribir el nombre del dispositivo o los últimos 4 caracteres de su id. Un simple `--yes` nunca basta. (`files push`, `recover reboot`, `recover exit-recovery` y `logs --crash-reports` son los únicos comandos que modifican un dispositivo; `backup` solo escribe en este equipo.)
* Los ids se ocultan por defecto; los informes salen con datos ocultos por defecto.

### Estado de la GUI / Hoja de ruta
Todo lo listado arriba está implementado, incluida la interfaz web local. Como todo lo demás, solo se ha probado con salidas y binarios simulados, nunca con hardware real. Además, la GUI **nunca se ha visto en un navegador real** (no había ninguno disponible): HTML, CSS y JS solo se comprueban con pruebas automáticas (cabeceras de seguridad, etiquetas, regiones, contraste de la paleta, ids de elementos) y `node --check`. No se incluyen capturas de pantalla.

### Pruebas
```bash
python3 -m unittest discover -s tests    # o: make test
```

---

© 2026 Anthony Atencio / Elementx Corporation. MIT License. Independent project,
not affiliated with Apple, Google, libimobiledevice or 3uTools. / Proyecto
independiente, sin afiliación con Apple, Google, libimobiledevice ni 3uTools.
