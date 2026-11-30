from __future__ import annotations

import platform
import subprocess
import sys
from pathlib import Path

from .models import SettingsResponse

MAX_MAC_NAME = 60
_KEY = "mac_name"


def default_mac_name() -> str:
    if sys.platform == "darwin":
        try:
            done = subprocess.run(
                ["scutil", "--get", "ComputerName"],
                capture_output=True,
                text=True,
                timeout=2,
                check=False,
            )
            if done.stdout.strip():
                return done.stdout.strip()[:MAX_MAC_NAME]
        except (OSError, subprocess.SubprocessError):
            pass
    return (platform.node().strip() or "Este Mac")[:MAX_MAC_NAME]


def mac_name(stored: dict) -> str:
    value = stored.get(_KEY)
    if isinstance(value, str) and value.strip():
        return value.strip()
    return default_mac_name()


def set_mac_name(stored: dict, raw: str) -> None:
    name = raw.strip()
    if not name:
        stored.pop(_KEY, None)
        return
    if len(name) > MAX_MAC_NAME:
        raise ValueError(
            f"O nome do Mac não pode passar de {MAX_MAC_NAME} caracteres."
        )
    if any(not ch.isprintable() for ch in name):
        raise ValueError("O nome do Mac não pode ter caracteres de controle.")
    stored[_KEY] = name


def _mask_key(key: str | None) -> str | None:
    if not key:
        return None
    if len(key) <= 9:
        return "…"
    return f"{key[:5]}…{key[-4:]}"


def settings_response(
    license_key: str | None,
    release_channel: str | None,
    stored: dict,
    data_dir: Path,
) -> SettingsResponse:
    return SettingsResponse(
        license_key_set=bool(license_key),
        license_key_masked=_mask_key(license_key),
        release_channel=release_channel or "stable",
        mac_name=mac_name(stored),
        mac_name_default=default_mac_name(),
        data_dir=str(data_dir),
    )
