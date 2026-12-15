from __future__ import annotations

import sqlite3
from typing import Any

COLUMN = "origin_os"
SCALE_COLUMN = "device_scale_factor"

SYSTEM_NAMES = {"macos": "macOS", "windows": "Windows", "linux": "Linux"}
OPENS_ONLY = {"macos": "num Mac", "windows": "num PC com Windows", "linux": "no Linux"}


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

    await exigir_versao_combinada()


def fingerprint_platform(profile: dict[str, Any], host_os: str) -> str:
    return "macos" if stored_os(profile, host_os) == "macos" else "windows"


def default_scale(profile_os: str) -> float:
    return 2.0 if profile_os == "macos" else 1.0


def stored_scale(profile: dict[str, Any], host_os: str) -> float:
    return profile.get(SCALE_COLUMN) or default_scale(stored_os(profile, host_os))


def add_scale_column(conn: sqlite3.Connection) -> None:
    columns = {row[1] for row in conn.execute("PRAGMA table_info(profiles)").fetchall()}
    if SCALE_COLUMN in columns:
        return
    conn.execute(f"ALTER TABLE profiles ADD COLUMN {SCALE_COLUMN} REAL")
    conn.execute(f"UPDATE profiles SET {SCALE_COLUMN} = CASE origin_os WHEN 'macos' THEN 2.0 ELSE 1.0 END")


def add_origin_os_column(conn: sqlite3.Connection, host_os: str) -> None:
    if host_os not in SYSTEM_NAMES:
        raise RuntimeError(f"Unsupported operating system: {host_os}")
    columns = {row[1] for row in conn.execute("PRAGMA table_info(profiles)").fetchall()}
    if COLUMN not in columns:
        conn.execute(f"ALTER TABLE profiles ADD COLUMN {COLUMN} TEXT NOT NULL DEFAULT '{host_os}'")
