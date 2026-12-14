import json
import sqlite3
from typing import Any

_PROFILE_COLUMNS = (
    "id", "name", "fingerprint_seed", "proxy", "timezone", "locale",
    "screen_width", "screen_height", "gpu_family", "humanize", "human_preset",
    "geoip", "clipboard_sync", "auto_launch", "color_scheme", "launch_args",
    "extension_paths", "allow_3p_cookies", "search_engine", "capture_preview",
    "restore_session", "transparent_proxy", "portable_cookies", "notes", "user_data_dir",
    "created_at", "updated_at", "last_opened_at", "sort_order", "origin_os", "archived_at", "creator_ip",
)

_NEVER_UPDATED = {"id", "user_data_dir", "created_at", "updated_at", "origin_os", "archived_at"}

_PROFILE_SCHEMA = """
CREATE TABLE profiles (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    fingerprint_seed INTEGER NOT NULL,
    proxy TEXT,
    timezone TEXT,
    locale TEXT,
    screen_width INTEGER DEFAULT 1920,
    screen_height INTEGER DEFAULT 1080,
    gpu_family TEXT NOT NULL DEFAULT 'auto',
    humanize BOOLEAN DEFAULT 1,
    human_preset TEXT DEFAULT 'default',
    geoip BOOLEAN DEFAULT 1,
    clipboard_sync BOOLEAN DEFAULT 1,
    auto_launch BOOLEAN DEFAULT 0,
    color_scheme TEXT,
    launch_args TEXT NOT NULL DEFAULT '[]',
    extension_paths TEXT NOT NULL DEFAULT '[]',
    allow_3p_cookies BOOLEAN DEFAULT 1,
    search_engine TEXT NOT NULL DEFAULT 'google',
    capture_preview BOOLEAN DEFAULT 1,
    restore_session BOOLEAN DEFAULT 1,
    transparent_proxy BOOLEAN DEFAULT 0,
    portable_cookies BOOLEAN DEFAULT 1,
    notes TEXT,
    user_data_dir TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    last_opened_at TEXT,
    sort_order INTEGER NOT NULL DEFAULT 0,
    origin_os TEXT NOT NULL,
    archived_at TEXT,
    creator_ip TEXT,
    owner_person_id TEXT
)
"""


def create_tags_table(conn: sqlite3.Connection) -> None:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS profile_tags (
            profile_id TEXT REFERENCES profiles(id) ON DELETE CASCADE,
            tag TEXT NOT NULL,
            color TEXT,
            PRIMARY KEY (profile_id, tag)
        )
    """)


def create_artifacts_table(conn: sqlite3.Connection) -> None:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS artifacts (
            id TEXT PRIMARY KEY,
            profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
            name TEXT NOT NULL,
            size INTEGER NOT NULL DEFAULT 0,
            kind TEXT NOT NULL DEFAULT 'upload',
            state TEXT NOT NULL DEFAULT 'ready',
            content_type TEXT,
            created_at TEXT NOT NULL,
            picker_name TEXT
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_artifacts_profile ON artifacts(profile_id)")


def ensure_profile_columns(conn: sqlite3.Connection) -> set[str]:
    columns = {row[1] for row in conn.execute("PRAGMA table_info(profiles)")}
    for name in ("archived_at", "last_opened_at", "creator_ip"):
        if name not in columns:
            conn.execute(f"ALTER TABLE profiles ADD COLUMN {name} TEXT")
            columns.add(name)
    return columns


def _json_list(value: Any) -> list[str]:
    try:
        parsed = json.loads(value or "[]") if isinstance(value, str) else value or []
    except (TypeError, json.JSONDecodeError):
        return []
    return parsed if isinstance(parsed, list) else []


def _hydrate_profile(conn: sqlite3.Connection, row: sqlite3.Row) -> dict[str, Any]:
    profile = dict(row)
    profile["launch_args"] = _json_list(profile.get("launch_args"))
    profile["extension_paths"] = _json_list(profile.get("extension_paths"))
    tags = conn.execute(
        "SELECT tag, color FROM profile_tags WHERE profile_id = ?",
        (profile["id"],),
    ).fetchall()
    profile["tags"] = [dict(tag) for tag in tags]
    return profile
