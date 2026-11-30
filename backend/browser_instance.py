from __future__ import annotations

import os

from .browser_manager import BrowserManager
from .settings_store import load_settings

_STORED_SETTINGS = load_settings()


def _resolve_setting(env_key: str, settings_key: str) -> str | None:
    return os.environ.get(env_key) or _STORED_SETTINGS.get(settings_key) or None


LICENSE_KEY: str | None = _resolve_setting("CLOAKBROWSER_LICENSE_KEY", "license_key")
RELEASE_CHANNEL: str | None = _resolve_setting(
    "CLOAKBROWSER_RELEASE_CHANNEL", "release_channel"
)

browser_mgr = BrowserManager(license_key=LICENSE_KEY, release_channel=RELEASE_CHANNEL)
