from pathlib import Path
from unittest.mock import Mock

from backend import profile_file_routes
from backend.tests.test_artifacts import _new_profile, _upload


def test_preview_renders_html_as_literal_text_and_keeps_download_as_attachment(app_client):
    profile_id = _new_profile(app_client)
    body = b"<script>alert(1)</script>"
    artifact = _upload(app_client, profile_id, "exemplo.html", body, "text/html").json()
    url = f"/api/profiles/{profile_id}/files/{artifact['id']}"

    preview = app_client.get(f"{url}/preview")
    assert preview.status_code == 200
    assert preview.headers["content-type"].startswith("text/plain")
    assert preview.headers["x-content-type-options"] == "nosniff"
    assert preview.content == body
    assert "attachment" in app_client.get(url).headers["content-disposition"]


def test_open_uses_the_saved_file_and_requires_same_origin(app_client, monkeypatch):
    profile_id = _new_profile(app_client)
    artifact = _upload(app_client, profile_id, "exemplo.rtf", b"{\\rtf1 Exemplo}", "application/rtf").json()
    url = f"/api/profiles/{profile_id}/files/{artifact['id']}/open"
    monkeypatch.setattr(profile_file_routes.sys, "platform", "darwin")
    monkeypatch.setattr(profile_file_routes.relatorios_perfil, "acesso_local", lambda _: True)
    abrir = Mock()
    monkeypatch.setattr(profile_file_routes.subprocess, "run", abrir)

    assert app_client.post(url, headers={"Origin": "https://example.org"}).json() == {"opened": False}
    abrir.assert_not_called()
    assert app_client.post(url, headers={"Origin": "http://localhost"}).json() == {"opened": True}
    assert abrir.call_args.args[0] == [
        "/usr/bin/open", "-a", "/System/Applications/TextEdit.app", str(Path(artifact["container_path"]).absolute()),
    ]
