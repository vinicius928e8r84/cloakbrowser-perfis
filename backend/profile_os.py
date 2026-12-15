from __future__ import annotations

import sqlite3
from typing import Any

COLUMN = "origin_os"

SYSTEM_NAMES = {"macos": "macOS", "windows": "Windows", "linux": "Linux"}
OPENS_ONLY = {"macos": "num Mac", "windows": "num PC com Windows", "linux": "no Linux"}


class PerfilParaAquecimento(dict):
    def update(self, *args, **campos) -> None:
        super().update(*args, **campos)
        self["humanize"] = True


class ProfileOsError(ValueError):
    pass


def stored_os(profile: dict[str, Any], host_os: str) -> str:
    return profile.get(COLUMN) or host_os


def refusal_message(profile_os: str, host_os: str) -> str:
    return (
        f"Este perfil é do {SYSTEM_NAMES[profile_os]} e só abre {OPENS_ONLY[profile_os]}. "
        f"Este computador é {SYSTEM_NAMES[host_os]}, por isso o perfil não foi aberto."
    )


def check_can_open(profile: dict[str, Any], host_os: str) -> None:
    profile_os = stored_os(profile, host_os)
    if profile_os != host_os:
        raise ProfileOsError(refusal_message(profile_os, host_os))
    from .pasta_de_dados import check_data_folder

    check_data_folder(host_os)


async def pode_abrir(profile: dict[str, Any], host_os: str) -> None:
    check_can_open(profile, host_os)
    from .versao_combinada import exigir_versao_combinada

    await exigir_versao_combinada(
        perfil_id=profile.get("id"),
        aquecimento=isinstance(profile, PerfilParaAquecimento) and host_os == "macos",
    )


def fingerprint_platform(profile: dict[str, Any], host_os: str) -> str:
    return "macos" if stored_os(profile, host_os) == "macos" else "windows"


def add_origin_os_column(conn: sqlite3.Connection, host_os: str) -> None:
    if host_os not in SYSTEM_NAMES:
        raise RuntimeError(f"Unsupported operating system: {host_os}")
    columns = {row[1] for row in conn.execute("PRAGMA table_info(profiles)").fetchall()}
    if COLUMN not in columns:
        conn.execute(f"ALTER TABLE profiles ADD COLUMN {COLUMN} TEXT NOT NULL DEFAULT '{host_os}'")
