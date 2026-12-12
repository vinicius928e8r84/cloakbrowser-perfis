_PROFILE_COLUMNS = (
    "id", "name", "fingerprint_seed", "proxy", "timezone", "locale",
    "screen_width", "screen_height", "gpu_family", "humanize", "human_preset",
    "geoip", "clipboard_sync", "auto_launch", "color_scheme", "launch_args",
    "extension_paths", "allow_3p_cookies", "search_engine", "capture_preview",
    "restore_session", "transparent_proxy", "portable_cookies", "notes", "user_data_dir",
    "created_at", "updated_at", "sort_order", "origin_os", "archived_at", "creator_ip",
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
    humanize BOOLEAN DEFAULT 0,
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
    portable_cookies BOOLEAN DEFAULT 0,
    notes TEXT,
    user_data_dir TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0,
    origin_os TEXT NOT NULL,
    archived_at TEXT,
    creator_ip TEXT
)
"""
