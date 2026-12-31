# Limitaciones (Español)

English version: [LIMITATIONS.md](LIMITATIONS.md). Volver al [README](../README.md).

Linux Mobile Bridge (`lmb`) se probó solo en un entorno aislado con binarios falsos y salidas grabadas, con Python 3.13. No se usó ningún iPhone ni Android real. Lo siguiente describe límites de las propias plataformas o de este proyecto. Cuando importa el comportamiento de una versión concreta de iOS o Android, **no se verificó aquí**: consulta la documentación original.

## iPhone / iPad (libimobiledevice)

* **Confianza y desbloqueo.** El dispositivo debe estar desbloqueado y su dueño debe aceptar el aviso "¿Confiar en este ordenador?". Sin eso, casi todos los comandos fallan. `lmb recover` imprime una lista de pasos.
* **Copias cifradas.** Si una copia está cifrada, `idevicebackup2` pide la contraseña de copia del dueño. `lmb` pasa esa petición a tu terminal y nunca la lee, guarda, registra, adivina ni se la salta. Una contraseña perdida no se puede recuperar con esta herramienta.
* **Archivos (AFC).** El servicio de archivos estándar solo expone la zona Media (fotos, descargas y similares). Las carpetas `Documents` de las apps solo son accesibles para apps que activan el uso compartido de archivos, mediante otro servicio (`house_arrest`) que `lmb` no implementa. `lmb files` en iOS es de solo lectura y necesita `afcclient`, que solo existe en versiones recientes de libimobiledevice; `ifuse` es una alternativa manual.
* **Sin sistema de archivos completo ni datos de apps** sin jailbreak. `lmb` nunca hace jailbreak.
* **iOS 17 y 18.** Las versiones nuevas de iOS cambiaron cómo se accede a algunos servicios de desarrollo (imagen de disco de desarrollador, servicios por túnel, Modo Desarrollador). Por eso algunas funciones pueden no funcionar con las herramientas de línea de comandos clásicas. El comportamiento por versión de iOS **no se verificó aquí**; consulta la documentación de libimobiledevice y pymobiledevice3.
* **Ciclos y salud de la batería** no están disponibles en todos los modelos ni versiones de iOS, así que `lmb info` puede omitirlos.
* **Las versiones nuevas de iOS pueden romper libimobiledevice** hasta que el proyecto original se actualice. `lmb` solo puede envolver lo que soportan las herramientas instaladas.
* **Restaurar o flashear firmware** es destructivo y queda fuera de alcance: `idevicerestore` y todo lo que restaure se rechaza.

## Android (ADB)

* **Depuración USB:** el dueño debe activarla en Opciones de desarrollador y aceptar en el teléfono el aviso de la huella RSA. Hasta entonces `adb` muestra `unauthorized`.
* **MTP frente a ADB.** Conectar el teléfono en modo transferencia de archivos (MTP) no lo hace visible para ADB; la depuración USB es otro ajuste. `lmb` usa solo ADB.
* **Diferencias entre fabricantes.** Menús, valores por defecto y algunas salidas de `dumpsys`/`getprop` varían según fabricante y versión de Android, así que algunos campos de `lmb info` pueden salir vacíos.
* **Almacenamiento con ámbito (scoped storage).** Desde Android 11 el acceso de shell a `/sdcard/Android/data` y `/sdcard/Android/obb` está restringido, así que `files` y `backup` pueden no llegar a las carpetas de las apps ahí.
* **`adb backup` está obsoleto** y no se usa. **Los datos de las apps no se pueden leer sin root**, y `lmb` nunca hace root, así que no se copian.
* **Reglas udev / permisos:** pueden hacer falta en Linux; ver [UDEV_AND_PERMISSIONS.md](UDEV_AND_PERMISSIONS.md).

## Este proyecto

* Solo Linux. Aún sin versiones ni binarios. GUI nunca renderizada en un navegador real. Python 3.9 no ejecutado. CI no ejecutada.
* `lmb` no puede restaurar una copia (`restore-plan` muestra pasos manuales y no ejecuta nada).
