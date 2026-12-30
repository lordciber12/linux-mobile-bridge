# Linux Mobile Bridge

**[Español](#español) · [English](#english)**

---

## English

### What it is
`lmb` is a small, safe Linux command-line tool to inspect **your own** iPhone
(via libimobiledevice) and Android (via ADB) devices. Python 3.9+, standard
library only, no network access, no telemetry, no `shell=True`.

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
```

### Implemented commands
| Command | What it does |
|---|---|
| `lmb doctor` | Checks for `adb`, `fastboot`, `idevice_id`, `ideviceinfo`, `idevicename`; shows Debian/Ubuntu, Fedora and Arch package names. |
| `lmb devices` | Lists Android and iOS devices. `--demo`, `--json`, `--show-ids`. |
| `lmb info <device>` | Read-only facts (model, OS version, battery for Android, …). |
| `lmb report <device>` | Same facts with serials, UDIDs, IMEI, MAC, phone numbers and SSIDs redacted. `--unredacted` disables this. |

### Safety model
Every command is classified as `READ`, `LOCAL_WRITE`, `DEVICE_CHANGE` or `FORBIDDEN`.

* The only subprocess wrapper (`runner.py`) takes list arguments (never a shell), has a timeout, and runs only an allowlist of read-only commands.
* `FORBIDDEN` is always refused with "refused by safety policy": erase/wipe/factory reset, flashing, fastboot flash/erase/oem unlock/flashing unlock, `adb sideload`, `idevicerestore`, firmware changes, root, jailbreak, FRP/activation/iCloud/Google-account bypass, passcode or backup-password cracking, MDM removal, disabling anti-theft, identifier spoofing, `idevicecrashreport -k`.
* `DEVICE_CHANGE` actions need a typed confirmation equal to the device name or the last 4 characters of its id. A bare `--yes` is never enough. (No command in this version changes a device.)
* Device ids are masked by default; reports are redacted by default.

### Roadmap / Próximamente (NOT implemented)
Backup, file transfer, logs, recovery helpers and a web GUI are planned. **None of them exist yet.**

### Tests
```bash
python3 -m unittest discover -s tests    # or: make test
```

---

## Español

### Qué es
`lmb` es una herramienta de línea de comandos pequeña y segura para Linux que
permite inspeccionar **tus propios** iPhone (con libimobiledevice) y Android
(con ADB). Python 3.9+, solo biblioteca estándar, sin acceso a red, sin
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
```

### Comandos implementados
| Comando | Qué hace |
|---|---|
| `lmb doctor` | Comprueba `adb`, `fastboot`, `idevice_id`, `ideviceinfo`, `idevicename`; muestra los paquetes de Debian/Ubuntu, Fedora y Arch. |
| `lmb devices` | Lista dispositivos Android e iOS. `--demo`, `--json`, `--show-ids`. |
| `lmb info <dispositivo>` | Datos de solo lectura (modelo, versión del SO, batería en Android, …). |
| `lmb report <dispositivo>` | Los mismos datos con series, UDID, IMEI, MAC, teléfonos y SSID ocultos. `--unredacted` lo desactiva. |

### Modelo de seguridad
Cada comando se clasifica como `READ`, `LOCAL_WRITE`, `DEVICE_CHANGE` o `FORBIDDEN`.

* El único envoltorio de subprocesos (`runner.py`) usa listas de argumentos (nunca shell), tiene tiempo límite y solo ejecuta una lista permitida de comandos de solo lectura.
* `FORBIDDEN` se rechaza siempre con "refused by safety policy": borrado/wipe/restablecimiento de fábrica, flasheo, `fastboot flash/erase/oem unlock/flashing unlock`, `adb sideload`, `idevicerestore`, cambios de firmware, root, jailbreak, saltarse FRP/activación/iCloud/cuenta de Google, descifrar códigos o contraseñas de copia, quitar MDM, desactivar antirrobo, falsear identificadores, `idevicecrashreport -k`.
* Las acciones `DEVICE_CHANGE` exigen escribir el nombre del dispositivo o los últimos 4 caracteres de su id. Un simple `--yes` nunca basta. (Ningún comando de esta versión modifica un dispositivo.)
* Los ids se ocultan por defecto; los informes salen con datos ocultos por defecto.

### Roadmap / Próximamente (NO implementado)
Copias de seguridad, transferencia de archivos, registros, ayudas de recuperación e interfaz web están previstos. **Ninguno existe todavía.**

### Pruebas
```bash
python3 -m unittest discover -s tests    # o: make test
```

---

© 2026 Anthony Atencio / Elementx Corporation. MIT License. Independent project,
not affiliated with Apple, Google, libimobiledevice or 3uTools. / Proyecto
independiente, sin afiliación con Apple, Google, libimobiledevice ni 3uTools.
