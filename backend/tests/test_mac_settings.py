import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from starlette.testclient import TestClient

from backend import mac_settings, main, settings_store


@pytest.fixture()
def settings_file(tmp_db: Path, monkeypatch: pytest.MonkeyPatch):
    path = tmp_db / "settings.json"
    monkeypatch.setattr(settings_store, "_settings_path", lambda: path)
    monkeypatch.setattr(main.browser_mgr, "resolve_binary_status", MagicMock())
    monkeypatch.setattr(main.browser_mgr, "license_key", None)
    monkeypatch.setattr(main.browser_mgr, "release_channel", "stable")
    monkeypatch.setattr(mac_settings, "default_mac_name", lambda: "Mac do computador")
    return path


def test_mac_name_defaults_to_computer_name(
    app_client: TestClient, settings_file: Path
):
    data = app_client.get("/api/settings").json()
    assert data["mac_name"] == "Mac do computador"
    assert data["mac_name_default"] == "Mac do computador"


def test_default_computer_name_is_never_empty():
    assert mac_settings.default_mac_name().strip()


def test_mac_name_is_edited_and_read_back(
    app_client: TestClient, settings_file: Path
):
    resp = app_client.put("/api/settings", json={"mac_name": "  Mac do escritório "})
    assert resp.status_code == 200
    assert app_client.get("/api/settings").json()["mac_name"] == "Mac do escritório"
    assert json.loads(settings_file.read_text())["mac_name"] == "Mac do escritório"


def test_mac_name_empty_goes_back_to_default(
    app_client: TestClient, settings_file: Path
):
    app_client.put("/api/settings", json={"mac_name": "Mac de casa"})
    app_client.put("/api/settings", json={"mac_name": ""})
    assert app_client.get("/api/settings").json()["mac_name"] == "Mac do computador"
    assert "mac_name" not in json.loads(settings_file.read_text())


def test_mac_name_too_long_is_refused_in_portuguese(
    app_client: TestClient, settings_file: Path
):
    resp = app_client.put("/api/settings", json={"mac_name": "x" * 61})
    assert resp.status_code == 400
    assert "O nome do Mac" in resp.json()["detail"]
    assert not settings_file.exists()


def test_mac_name_with_control_characters_is_refused(
    app_client: TestClient, settings_file: Path
):
    resp = app_client.put("/api/settings", json={"mac_name": "Mac\x00casa"})
    assert resp.status_code == 400


def test_saving_the_name_keeps_the_license_and_the_rest(
    app_client: TestClient, settings_file: Path
):
    key = "cb_ba5f52e422b142a68bc3088f5cbb63aa"
    settings_file.write_text(json.dumps({"license_key": key, "other": 1}))
    app_client.put("/api/settings", json={"mac_name": "Mac de casa"})
    saved = json.loads(settings_file.read_text())
    assert saved == {"license_key": key, "other": 1, "mac_name": "Mac de casa"}


def test_settings_show_the_data_folder_and_the_license(
    app_client: TestClient, settings_file: Path, tmp_db: Path
):
    main.browser_mgr.license_key = "cb_ba5f52e422b142a68bc3088f5cbb63aa"
    data = app_client.get("/api/settings").json()
    assert data["data_dir"] == str(tmp_db)
    assert data["license_key_set"] is True
    assert data["license_key_masked"] == "cb_ba…63aa"
