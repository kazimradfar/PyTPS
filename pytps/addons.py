"""Add-ons: extra exercises or tools loaded from a folder, without changing PyTPS itself.

An add-on is a folder that contains a file ``pytps_addon.py`` with a function ``register(window)``. The folder is
put on the Python path, so the add-on can import its own modules, and ``register`` receives the main window
(menus, panels and the state: ``window.state``). Add-ons are loaded from

* the command line: ``--addon FOLDER`` (may be repeated),
* the environment variable ``PYTPS_ADDONS`` (folders separated by ``;`` on Windows, ``:`` elsewhere),
* Tools ▸ Add-ons… in the program (remembered for the next start).
"""
from __future__ import annotations

import hashlib
import importlib.util
import os
import sys
import traceback

ENTRY = "pytps_addon.py"
SETTINGS_KEY = "addons"


def _settings():
    from PySide6.QtCore import QSettings
    return QSettings("PyTPS", "PyTPS")


def remembered():
    v = _settings().value(SETTINGS_KEY, [])
    if isinstance(v, str):
        v = [v] if v else []
    return [p for p in (v or []) if p]


def remember(paths):
    _settings().setValue(SETTINGS_KEY, list(dict.fromkeys(paths)))


def from_environment():
    v = os.environ.get("PYTPS_ADDONS", "")
    return [p for p in v.split(os.pathsep) if p.strip()]


def load(window, folder):
    """Load one add-on folder. Returns (ok, message)."""
    folder = os.path.abspath(os.path.expanduser(folder))
    entry = os.path.join(folder, ENTRY)
    if not os.path.isfile(entry):
        return False, f"No {ENTRY} in {folder}"
    loaded = getattr(window, "addons", {})
    if folder in loaded:
        return True, f"Add-on already loaded: {loaded[folder]}"
    if folder not in sys.path:
        sys.path.insert(0, folder)
    name = "pytps_addon_" + hashlib.md5(folder.encode()).hexdigest()[:8]
    try:
        spec = importlib.util.spec_from_file_location(name, entry)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
        title = getattr(mod, "TITLE", os.path.basename(folder))
        mod.register(window)
    except Exception as e:                         # an add-on must never stop PyTPS from starting
        return False, f"Add-on {folder} could not be loaded: {e}\n{traceback.format_exc()}"
    loaded[folder] = title
    window.addons = loaded
    return True, f"Add-on loaded: {title} ({folder})"


def load_all(window, folders):
    msgs = []
    for f in folders:
        ok, msg = load(window, f)
        msgs.append(msg)
        window.state.message.emit(msg.splitlines()[0])
    return msgs
