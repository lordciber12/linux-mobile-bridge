# Architecture

*Resumen (ES): paquete Python sin dependencias; `cli.py` y `gui.py` llaman a las mismas funciones; solo `runner.py` lanza procesos, tras pasar por `safety.py`.*

Back to the [README](../README.md).

```
cli.py  ──┐                         ┌── backup.py   (create / list / verify / restore-plan)
          ├─> command modules ──────┼── files.py    (ls / pull / push)
gui.py  ──┘                         ├── logs.py
 (127.0.0.1, gui_assets/*)          └── recover.py
                     │
                     ▼
        runner.py ──> safety.py   (classify, allowlist, typed confirmation)
             │
             ▼
   adb, idevice_id, ideviceinfo, idevicebackup2, afcclient, ...   (external tools)
```

| Module | Role |
|---|---|
| `cli.py` | `argparse` parser, `doctor`, `devices`, `info`, `report`, dispatch, demo devices |
| `gui.py`, `gui_assets/` | Local web interface on `http.server`; HTML, CSS and JS are static files; no external resources |
| `runner.py` | The only place that spawns processes: `run`, `run_change`, `stream`; also `FakeRunner` used by the tests |
| `safety.py` | Action classes, forbidden tokens and phrases, typed-confirmation check |
| `parsers.py` | Parse `adb devices -l`, `getprop`, `dumpsys battery`, `ideviceinfo` |
| `redact.py` | Mask ids, IMEI, MAC, phone numbers and SSIDs |
| `i18n.py` | English and Spanish message catalogue shared by CLI and GUI |
| `backup.py`, `files.py`, `logs.py`, `recover.py` | One module per command group |

## Design rules

* Python standard library only; no third-party dependencies.
* The CLI and the GUI share the same functions, so the safety checks cannot be skipped by using one or the other.
* `tests/test_static.py` inspects the source: no network clients (the documented exception is the local server in `gui.py`), no `shell=True`, and message catalogues complete in both languages.
* Tests use `FakeRunner`, recorded outputs in `tests/fixtures/` and fake binaries, never real devices.
