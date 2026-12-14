"""Persist Manager settings as a JSON file in the data dir.

Replaces hand-editing a ``.env`` for the native (frozen) app, where there is
no terminal and no reachable file next to a ``.app`` bundle. A plain dict keyed
by string — adding a future setting is just a new key, no schema migration.

Stored at ``<data_dir>/settings.json`` (the same cross-platform data dir the
profiles DB lives in — see runtime.default_data_dir). Written atomically.
"""

from __future__ import annotations

import json
import logging
import re
import os
import tempfile
from pathlib import Path

from .models import RuntimeConfigResponse
from .runtime import resolve_runtime


def _settings_path() -> Path:
    return resolve_runtime().data_dir / "settings.json"


def load_settings() -> dict:
    """Return the stored settings dict, or an empty dict if none/unreadable."""
    try:
        data = json.loads(_settings_path().read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return {}
    return data if isinstance(data, dict) else {}


def save_settings(data: dict) -> None:
    """Atomically persist the settings dict (temp file + os.replace)."""
    path = _settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


DEFAULT_SIDEBAR_WIDTH = "16rem"
_SIDEBAR_WIDTH_RE = re.compile(r"^\d+(?:\.\d+)?(?:px|rem|em|vw)$")


def get_sidebar_width() -> str:
    value = os.environ.get("SIDEBAR_WIDTH", "").strip()
    if not value:
        return DEFAULT_SIDEBAR_WIDTH
    if _SIDEBAR_WIDTH_RE.fullmatch(value):
        return value
    logging.getLogger(__name__).warning("Ignoring invalid SIDEBAR_WIDTH=%r", value)
    return DEFAULT_SIDEBAR_WIDTH


async def runtime_config() -> RuntimeConfigResponse:
    return RuntimeConfigResponse(sidebar_width=get_sidebar_width())
