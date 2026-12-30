"""Tiny i18n catalogue (en/es). Both languages must define identical keys."""

CATALOG = {
    "en": {
        "demo_banner": "DEMO MODE: these devices are FAKE and do not exist.",
        "no_devices": "No devices found.",
        "tool_missing": "Tool not found: {tool}. Run 'lmb doctor' for install hints.",
        "no_tools": "Neither adb nor libimobiledevice tools could be used.",
        "device_not_found": "Device not found: {device}",
        "device_ambiguous": "More than one device matches: {device}",
        "command_failed": "Command failed: {tool}",
        "doctor_title": "Tool check",
        "doctor_found": "found",
        "doctor_missing": "missing",
        "doctor_install": "Install ({distro}): {packages}",
        "doctor_all_ok": "All tools are available.",
        "col_id": "ID",
        "col_platform": "PLATFORM",
        "col_name": "NAME",
        "col_state": "STATE",
        "report_title": "Linux Mobile Bridge report",
        "report_redacted": "Identifiers are redacted.",
        "report_unredacted": "WARNING: identifiers are NOT redacted. Do not share this.",
        "battery": "Battery",
    },
    "es": {
        "demo_banner": "MODO DEMO: estos dispositivos son FALSOS y no existen.",
        "no_devices": "No se encontraron dispositivos.",
        "tool_missing": "Herramienta no encontrada: {tool}. Ejecuta 'lmb doctor' para ver cómo instalarla.",
        "no_tools": "No se pudo usar adb ni las herramientas de libimobiledevice.",
        "device_not_found": "Dispositivo no encontrado: {device}",
        "device_ambiguous": "Más de un dispositivo coincide: {device}",
        "command_failed": "El comando falló: {tool}",
        "doctor_title": "Comprobación de herramientas",
        "doctor_found": "encontrada",
        "doctor_missing": "falta",
        "doctor_install": "Instalar ({distro}): {packages}",
        "doctor_all_ok": "Todas las herramientas están disponibles.",
        "col_id": "ID",
        "col_platform": "PLATAFORMA",
        "col_name": "NOMBRE",
        "col_state": "ESTADO",
        "report_title": "Informe de Linux Mobile Bridge",
        "report_redacted": "Los identificadores están ocultos.",
        "report_unredacted": "AVISO: los identificadores NO están ocultos. No lo compartas.",
        "battery": "Batería",
    },
}

LANGUAGES = tuple(CATALOG)


def t(lang, key, **kwargs):
    text = CATALOG.get(lang, CATALOG["en"])[key]
    return text.format(**kwargs) if kwargs else text
