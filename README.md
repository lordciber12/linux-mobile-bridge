<div align="center">

<img src="assets/banner.svg" alt="Linux Mobile Bridge banner" width="100%">

<img src="assets/logo.svg" alt="Linux Mobile Bridge logo" width="128" height="128">

# Linux Mobile Bridge

**A safe command line and local dark GUI to inspect and back up your own iPhone and Android from Linux.**
<br>
*Una CLI segura y una GUI local oscura para revisar y respaldar tu propio iPhone y Android desde Linux.*

[![License: MIT](https://img.shields.io/badge/license-MIT-3fb950?style=flat-square)](LICENSE)
[![Platform: Linux](https://img.shields.io/badge/platform-Linux-8b5cf6?style=flat-square)](#download--descargar)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-22d3ee?style=flat-square)](pyproject.toml)
[![Price: free](https://img.shields.io/badge/price-free-3fb950?style=flat-square)](#download--descargar)
[![UI: dark](https://img.shields.io/badge/UI-dark-0b1020?style=flat-square)](#english)

**[English](#english) · [Español](#español)** · [⬇ Download / Descargar](#download--descargar)

</div>

> **Status / Estado: early alpha (v0.1.0).**
> EN: tested only in a sandbox with fake binaries and recorded outputs; never with a real iPhone or Android. Read "Honest limitations".
> ES: probado solo en un entorno aislado con binarios falsos y salidas grabadas; nunca con un iPhone o Android real. Lee "Limitaciones honestas".

---

## Download / Descargar

<div align="center">

### ⬇ [**Download the latest release / Descargar la última versión**](https://github.com/lordciber12/linux-mobile-bridge/releases/latest)

</div>

**EN:** no release and no binary has been published yet, so that page may be empty or show a 404. For now, install from source (below).
**ES:** todavía no se ha publicado ninguna versión ni binario, así que esa página puede estar vacía o dar 404. Por ahora, instala desde el código fuente (abajo).

### Install / Instalación

```bash
git clone https://github.com/lordciber12/linux-mobile-bridge.git
cd linux-mobile-bridge
python3 -m pip install --user .     # installs the `lmb` command / instala el comando `lmb`
# or run it in place, without installing / o ejecútalo sin instalar:
./lmb --help
```

EN: Requires Python 3.9+ and nothing from PyPI (standard library only). The device tools are separate, optional system packages; `lmb doctor` shows which are missing.
ES: Requiere Python 3.9+ y nada de PyPI (solo biblioteca estándar). Las herramientas de dispositivo son paquetes del sistema, opcionales; `lmb doctor` muestra cuáles faltan.

| Distribution / Distribución | Android | iPhone / iPad |
|---|---|---|
| Debian / Ubuntu | `adb` (older releases: `android-tools-adb`) | `libimobiledevice-utils usbmuxd ifuse` |
| Fedora | `android-tools` | `libimobiledevice-utils usbmuxd ifuse` |
| Arch | `android-tools` | `libimobiledevice usbmuxd ifuse` |

EN: `lmb doctor` itself prints the package names for `adb`, `fastboot` and libimobiledevice; the `usbmuxd` and `ifuse` names come from general knowledge and may differ between releases. `afcclient` (used for iPhone files) only exists in newer libimobiledevice versions; `lmb` detects it at run time.
ES: `lmb doctor` imprime los paquetes de `adb`, `fastboot` y libimobiledevice; los nombres de `usbmuxd` e `ifuse` son de conocimiento general y pueden variar entre versiones. `afcclient` (archivos del iPhone) solo existe en versiones recientes de libimobiledevice; `lmb` lo detecta al ejecutar.

---

## English

### What it is
`lmb` wraps existing, well-known tools (ADB and libimobiledevice) in a small, careful Python program. It never uses `shell=True`, has no telemetry, makes no outbound network connections (the optional GUI only listens on `127.0.0.1`), and refuses anything destructive. It is for **your own** devices.

### Quick start
```bash
lmb doctor                 # which tools are installed, and the package names to install
lmb devices --demo         # clearly labelled FAKE devices, no hardware needed
lmb gui --demo             # local web interface with FAKE devices
lmb devices                # your connected devices (ids masked)
lmb info <device>          # <device> = name, model, id or last 4 characters of the id
lmb report <device>        # shareable report, redacted by default
lmb --lang es devices      # Spanish (default follows $LANG)
```

### Visuals
No real screenshot of the GUI has been taken yet, because no real browser was available when this was written. `assets/banner.svg`, `assets/logo.svg` and `assets/social-preview.svg` are original vector artwork; they were checked to be valid XML but **not rendered** by the author, so fonts and layout are unchecked. There is no mockup of the GUI in this repository.

### Features (real commands)
| Command | What it does |
|---|---|
| `lmb doctor` | Checks for `adb`, `fastboot`, `idevice_id`, `ideviceinfo`, `idevicename` and prints package names. |
| `lmb devices` | Lists Android and iOS devices. `--demo`, `--json`, `--show-ids`. |
| `lmb info <device>` | Read-only facts (model, OS version, battery on Android, ...). |
| `lmb report <device>` | Same facts with serials, UDIDs, IMEI, MAC, phone numbers and SSIDs redacted (`--unredacted` to disable). |
| `lmb backup create` / `list` / `verify` / `restore-plan` | Local-only backups after a typed consent step. Android: `adb pull` of chosen folders. iOS: `idevicebackup2 backup` (its own password prompt goes straight to your terminal). SHA-256 manifest and verification. `restore-plan` only prints manual steps; `lmb` cannot restore. |
| `lmb files ls` / `pull` / `push` | Android: list, copy to this computer (never overwrites), copy one file to the device (typed confirmation). iPhone/iPad: read-only `ls` and `pull` of the Media area, through `afcclient` if installed. |
| `lmb logs <device>` | Saves logcat / syslog to a new local file, with `--seconds`, `--max-lines`, `--redact`; iOS `--crash-reports`. |
| `lmb recover` | Checklists for unauthorized, offline, recovery, DFU and fastboot; `--restart-adb`; `recover reboot` (Android) and `recover exit-recovery` (iOS) need typed confirmation. |
| `lmb gui [--demo] [--no-browser]` | Local dark web interface (English/Spanish, keyboard accessible) calling the same core functions as the CLI. |

Full option lists: `lmb <command> --help`.

### What works / What does NOT work
| Area | Status |
|---|---|
| Unit tests with fake binaries and recorded outputs (Python 3.13) | Works (see "Honest limitations") |
| Demo mode (`devices --demo`, `gui --demo`) | Works, fake data |
| Real Android over ADB | Written against ADB's documented output; **never tried on a real phone** |
| Real iPhone/iPad over libimobiledevice | Written against its documented output; **never tried on a real device** |
| GUI in a real browser | **Never rendered by the author** |
| Restore a backup, erase, flash, root, jailbreak, bypass locks | **Not implemented, by design** (refused) |
| Full iPhone filesystem or app data | **Not possible** without a jailbreak, which we never do |
| Android app data | **Not backed up** (needs root; `adb backup` is deprecated) |
| Pre-built releases / binaries | **None yet** |
| Windows and macOS | **Not supported** (Linux only) |

More: [docs/LIMITATIONS.md](docs/LIMITATIONS.md).

### Honest limitations
* Tested **only in a sandbox on Python 3.13**, with fake binaries and recorded outputs.
* **No real iPhone or Android hardware** was used.
* The GUI was **not rendered in a real browser**; only automated checks ran on its HTML, CSS and JS.
* **Python 3.9 was not run** (the code is meant to work on 3.9+, unverified).
* **CI has not run**: the workflow in `ci/github-workflows/tests.yml.example` is an inactive example.
* Behaviour on new iOS or Android versions is not verified.

### Compare with existing tools
This list is written from general knowledge and was not re-verified feature by feature. Check each project's own documentation.

| Tool | What it is | Why `lmb` wraps rather than replaces it |
|---|---|---|
| [libimobiledevice](https://github.com/libimobiledevice/libimobiledevice) | Open-source C library and tools to talk to iOS devices | `lmb` calls its tools (`idevice_id`, `ideviceinfo`, `idevicebackup2`, ...) |
| [ifuse](https://github.com/libimobiledevice/ifuse) / ideviceinstaller | Mount the iPhone Media area / install apps | Manual alternative for files; `lmb` does not install apps |
| [pymobiledevice3](https://github.com/doronz88/pymobiledevice3) | Pure-Python iOS tooling, wider feature set | Larger scope and dependencies; a good choice when you need more |
| [idevicerestore](https://github.com/libimobiledevice/idevicerestore) | Restore/flash iOS firmware | Destructive; out of scope and FORBIDDEN in `lmb` |
| [usbmuxd](https://github.com/libimobiledevice/usbmuxd) | Daemon that multiplexes USB connections to iOS devices | A prerequisite, not something to replace |
| [Android platform-tools / ADB](https://developer.android.com/tools/adb) | Official Android command-line tools | `lmb` calls `adb` with a strict allowlist |
| [scrcpy](https://github.com/Genymobile/scrcpy) | Display and control an Android screen | Different job (screen mirroring); not in `lmb` |
| [KDE Connect](https://kdeconnect.kde.org) | Phone/desktop integration over the network | Different job; needs an app on the phone and the network |
| [go-ios](https://github.com/danielpaulus/go-ios) | iOS tooling in Go | Independent alternative with its own scope |
| 3uTools ([3u.com](https://www.3u.com)) | Closed-source, Windows-only phone manager | Only a reference point; `lmb` is not equivalent and does not copy it |

More: [docs/PRIOR_ART.md](docs/PRIOR_ART.md).

### Safety model
Every action is classified `READ`, `LOCAL_WRITE`, `DEVICE_CHANGE` or `FORBIDDEN`.
* **Always refused:** erase, wipe, factory reset, flashing, `fastboot` flash/erase/unlock, `adb sideload`, `idevicerestore`, firmware changes, root, jailbreak, activation/iCloud/Google-account/FRP bypass, passcode or backup-password cracking, MDM removal, disabling anti-theft, identifier spoofing, `idevicecrashreport -k`. Why: these can destroy data or defeat protections that belong to the device owner.
* **Typed confirmation** (device name or last 4 characters of its id) for the few actions that change a device (`files push`, `recover reboot`, `recover exit-recovery`, `logs --crash-reports`). A bare `--yes` is never enough.
* **Local only:** backups and logs are written to new files on this computer and never uploaded. Ids are masked and reports redacted by default.

Details: [docs/SAFETY.md](docs/SAFETY.md), [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/UDEV_AND_PERMISSIONS.md](docs/UDEV_AND_PERMISSIONS.md).

### FAQ
**Is it free?** Yes, MIT licensed.
**Does it work on a real device?** Unknown: it has only been tested with fakes. Please report what you find.
**Can it unlock a phone, bypass a lock, jailbreak or root?** No, and it never will.
**Can it back up my iPhone apps' data?** Only what `idevicebackup2` produces, with your own backup password if the backup is encrypted. We never bypass it.
**Does it send data anywhere?** No telemetry and no outbound connections.
**Why not just use 3uTools?** It is closed-source and Windows-only; `lmb` is a small open Linux tool with a different, narrower scope.

### Contributing, security, changes
[CONTRIBUTING.md](CONTRIBUTING.md) · [SECURITY.md](SECURITY.md) · [CHANGELOG.md](CHANGELOG.md)

Run the tests: `python3 -m unittest discover -s tests` (or `make test`).

---

## Español

### Qué es
`lmb` envuelve herramientas conocidas (ADB y libimobiledevice) en un programa pequeño y cuidadoso en Python. Nunca usa `shell=True`, no tiene telemetría, no hace conexiones de red salientes (la GUI opcional solo escucha en `127.0.0.1`) y rechaza todo lo destructivo. Es para **tus propios** dispositivos.

### Inicio rápido
```bash
lmb doctor                 # herramientas instaladas y paquetes a instalar
lmb devices --demo         # dispositivos FALSOS claramente etiquetados, sin hardware
lmb gui --demo             # interfaz web local con dispositivos FALSOS
lmb devices                # tus dispositivos conectados (ids ocultos)
lmb info <dispositivo>     # nombre, modelo, id o últimos 4 caracteres del id
lmb report <dispositivo>   # informe para compartir, con datos ocultos por defecto
lmb --lang es devices      # español (por defecto sigue $LANG)
```

### Imágenes
Todavía no se ha tomado ninguna captura real de la GUI, porque no había un navegador real disponible al escribir esto. `assets/banner.svg`, `assets/logo.svg` y `assets/social-preview.svg` son arte vectorial original; se comprobó que son XML válido pero el autor **no los ha renderizado**, así que tipografías y composición no están verificadas. No hay ningún mockup de la GUI en este repositorio.

### Características (comandos reales)
| Comando | Qué hace |
|---|---|
| `lmb doctor` | Comprueba `adb`, `fastboot`, `idevice_id`, `ideviceinfo`, `idevicename` y muestra los paquetes. |
| `lmb devices` | Lista dispositivos Android e iOS. `--demo`, `--json`, `--show-ids`. |
| `lmb info <dispositivo>` | Datos de solo lectura (modelo, versión del SO, batería en Android, ...). |
| `lmb report <dispositivo>` | Los mismos datos con series, UDID, IMEI, MAC, teléfonos y SSID ocultos (`--unredacted` lo desactiva). |
| `lmb backup create` / `list` / `verify` / `restore-plan` | Copias solo locales tras un paso de consentimiento escrito. Android: `adb pull` de carpetas elegidas. iOS: `idevicebackup2 backup` (su petición de contraseña llega directa a tu terminal). Manifiesto SHA-256 y verificación. `restore-plan` solo muestra pasos manuales; `lmb` no puede restaurar. |
| `lmb files ls` / `pull` / `push` | Android: listar, copiar a este equipo (nunca sobrescribe), copiar un archivo al dispositivo (confirmación escrita). iPhone/iPad: `ls` y `pull` solo lectura de la zona Media, con `afcclient` si está instalado. |
| `lmb logs <dispositivo>` | Guarda logcat / syslog en un archivo local nuevo, con `--seconds`, `--max-lines`, `--redact`; en iOS `--crash-reports`. |
| `lmb recover` | Listas de pasos para unauthorized, offline, recovery, DFU y fastboot; `--restart-adb`; `recover reboot` (Android) y `recover exit-recovery` (iOS) exigen confirmación escrita. |
| `lmb gui [--demo] [--no-browser]` | Interfaz web local oscura (inglés/español, accesible con teclado) que llama a las mismas funciones que la CLI. |

Todas las opciones: `lmb <comando> --help`.

### Qué funciona / Qué NO funciona
| Área | Estado |
|---|---|
| Pruebas unitarias con binarios falsos y salidas grabadas (Python 3.13) | Funciona (ver "Limitaciones honestas") |
| Modo demo (`devices --demo`, `gui --demo`) | Funciona, datos falsos |
| Android real con ADB | Escrito según la salida documentada de ADB; **nunca probado con un teléfono real** |
| iPhone/iPad real con libimobiledevice | Escrito según su salida documentada; **nunca probado con un dispositivo real** |
| GUI en un navegador real | **Nunca renderizada por el autor** |
| Restaurar copias, borrar, flashear, root, jailbreak, saltar bloqueos | **No implementado, por diseño** (se rechaza) |
| Todo el sistema de archivos del iPhone o datos de apps | **Imposible** sin jailbreak, que nunca hacemos |
| Datos de apps de Android | **No se copian** (requiere root; `adb backup` está obsoleto) |
| Versiones/binarios precompilados | **Ninguno todavía** |
| Windows y macOS | **No soportados** (solo Linux) |

Más: [docs/LIMITACIONES.md](docs/LIMITACIONES.md).

### Limitaciones honestas
* Probado **solo en un entorno aislado con Python 3.13**, con binarios falsos y salidas grabadas.
* **No se usó hardware real** (ningún iPhone ni Android).
* La GUI **no se renderizó en un navegador real**; solo hubo comprobaciones automáticas de su HTML, CSS y JS.
* **No se ejecutó con Python 3.9** (el código pretende funcionar en 3.9+, sin verificar).
* **La CI no se ha ejecutado**: el flujo de `ci/github-workflows/tests.yml.example` es un ejemplo inactivo.
* El comportamiento con versiones nuevas de iOS o Android no está verificado.

### Comparación con herramientas existentes
Esta lista está escrita de memoria y no se ha reverificado función por función. Consulta la documentación de cada proyecto.

| Herramienta | Qué es | Por qué `lmb` la envuelve y no la reemplaza |
|---|---|---|
| [libimobiledevice](https://github.com/libimobiledevice/libimobiledevice) | Biblioteca y herramientas libres en C para hablar con iOS | `lmb` llama a sus herramientas (`idevice_id`, `ideviceinfo`, `idevicebackup2`, ...) |
| [ifuse](https://github.com/libimobiledevice/ifuse) / ideviceinstaller | Montar la zona Media del iPhone / instalar apps | Alternativa manual para archivos; `lmb` no instala apps |
| [pymobiledevice3](https://github.com/doronz88/pymobiledevice3) | Herramientas iOS en Python puro, más funciones | Alcance y dependencias mayores; buena opción si necesitas más |
| [idevicerestore](https://github.com/libimobiledevice/idevicerestore) | Restaurar/flashear firmware de iOS | Destructivo; fuera de alcance y FORBIDDEN en `lmb` |
| [usbmuxd](https://github.com/libimobiledevice/usbmuxd) | Demonio que multiplexa conexiones USB con iOS | Es un requisito previo, no algo a reemplazar |
| [Android platform-tools / ADB](https://developer.android.com/tools/adb) | Herramientas oficiales de línea de comandos de Android | `lmb` llama a `adb` con una lista de permitidos estricta |
| [scrcpy](https://github.com/Genymobile/scrcpy) | Ver y controlar la pantalla de Android | Otra tarea (espejo de pantalla); no está en `lmb` |
| [KDE Connect](https://kdeconnect.kde.org) | Integración teléfono/escritorio por red | Otra tarea; requiere una app en el teléfono y la red |
| [go-ios](https://github.com/danielpaulus/go-ios) | Herramientas iOS en Go | Alternativa independiente con su propio alcance |
| 3uTools ([3u.com](https://www.3u.com)) | Gestor de teléfonos de código cerrado, solo Windows | Solo una referencia; `lmb` no es equivalente ni lo copia |

Más: [docs/PRIOR_ART.md](docs/PRIOR_ART.md).

### Modelo de seguridad
Cada acción se clasifica como `READ`, `LOCAL_WRITE`, `DEVICE_CHANGE` o `FORBIDDEN`.
* **Siempre se rechaza:** borrar, wipe, restablecer de fábrica, flashear, `fastboot` flash/erase/unlock, `adb sideload`, `idevicerestore`, cambios de firmware, root, jailbreak, saltarse activación/iCloud/cuenta de Google/FRP, descifrar códigos o contraseñas de copia, quitar MDM, desactivar antirrobo, falsear identificadores, `idevicecrashreport -k`. Por qué: pueden destruir datos o anular protecciones que pertenecen al dueño del dispositivo.
* **Confirmación escrita** (nombre del dispositivo o últimos 4 caracteres de su id) para las pocas acciones que cambian un dispositivo (`files push`, `recover reboot`, `recover exit-recovery`, `logs --crash-reports`). Un simple `--yes` nunca basta.
* **Solo local:** copias y registros se escriben en archivos nuevos de este equipo y nunca se suben. Los ids se ocultan y los informes se censuran por defecto.

Detalles: [docs/SAFETY.md](docs/SAFETY.md), [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/UDEV_AND_PERMISSIONS.md](docs/UDEV_AND_PERMISSIONS.md).

### Preguntas frecuentes
**¿Es gratis?** Sí, licencia MIT.
**¿Funciona con un dispositivo real?** No se sabe: solo se ha probado con simulaciones. Por favor, cuenta lo que encuentres.
**¿Puede desbloquear un teléfono, saltarse un bloqueo, hacer jailbreak o root?** No, y nunca lo hará.
**¿Copia los datos de las apps del iPhone?** Solo lo que produce `idevicebackup2`, con tu propia contraseña si la copia está cifrada. Nunca la saltamos.
**¿Envía datos a algún sitio?** No hay telemetría ni conexiones salientes.
**¿Por qué no usar 3uTools?** Es de código cerrado y solo Windows; `lmb` es una herramienta libre, pequeña y para Linux, con un alcance distinto y más acotado.

### Contribuir, seguridad, cambios
[CONTRIBUTING.md](CONTRIBUTING.md) · [SECURITY.md](SECURITY.md) · [CHANGELOG.md](CHANGELOG.md)

Ejecutar las pruebas: `python3 -m unittest discover -s tests` (o `make test`).

---

<div align="center">

© 2026 Anthony Atencio / Elementx Corporation · [MIT License](LICENSE)

EN: Independent project; not affiliated with, endorsed by or sponsored by Apple, Google, libimobiledevice or 3uTools. All trademarks belong to their respective owners.
<br>
ES: Proyecto independiente; sin afiliación, respaldo ni patrocinio de Apple, Google, libimobiledevice ni 3uTools. Todas las marcas pertenecen a sus respectivos dueños.

</div>
