"""Small persistence helpers (remembers the last opened file).

Backed by QSettings, which on Linux lives in ~/.config/Tablo/Tablo.conf.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSettings

from .constants import APP_NAME

_KEY_LAST_FILE = "last_file"


def _settings() -> QSettings:
    return QSettings(APP_NAME, APP_NAME)


def get_last_file() -> Path | None:
    """Return the last opened file if it was recorded and still exists."""
    val = _settings().value(_KEY_LAST_FILE, "")
    if val:
        p = Path(str(val))
        if p.exists():
            return p
    return None


def set_last_file(path: Path) -> None:
    _settings().setValue(_KEY_LAST_FILE, str(path))
