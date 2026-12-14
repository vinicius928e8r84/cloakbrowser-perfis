from pathlib import Path

from backend import database as db


def test_last_opened_is_independent_of_edits_and_clones(tmp_db: Path):
    profile = db.create_profile("Usage")
    assert profile["last_opened_at"] is None
    opened = "2026-12-13T12:00:00+00:00"
    db.update_profile(profile["id"], last_opened_at=opened)
    db.update_profile(profile["id"], name="Renamed", notes="Description")
    db.init_db()
    assert db.get_profile(profile["id"])["last_opened_at"] == opened
    clone = db.duplicate_profile(profile["id"])
    assert clone["last_opened_at"] is None
