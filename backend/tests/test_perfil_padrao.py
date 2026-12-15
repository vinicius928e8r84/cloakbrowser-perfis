import json
from pathlib import Path

from backend.perfil_padrao import init_profile_defaults


def test_audio_fingerprint_bookmark_uses_the_working_page(tmp_path: Path):
    init_profile_defaults(tmp_path)
    data = json.loads((tmp_path / "Default" / "Bookmarks").read_text())
    urls = [
        child["url"]
        for folder in data["roots"]["bookmark_bar"]["children"]
        for child in folder["children"]
        if child["type"] == "url"
    ]
    assert "https://audiofingerprint.openwpm.com/" not in urls
    assert "https://privacycheck.sec.lrz.de/active/fp_ac/fp_audiocontext.html" in urls
