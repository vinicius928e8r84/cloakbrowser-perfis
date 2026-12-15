"""Shared test fixtures for backend tests."""

from __future__ import annotations

import sys
import types
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

# ---------------------------------------------------------------------------
# Mock cloakbrowser BEFORE any backend module is imported.
# browser_manager.py does `from cloakbrowser import launch_persistent_context_async`
# at module level, and main.py imports BrowserManager which triggers it.
# ---------------------------------------------------------------------------

_mock_cloakbrowser = types.ModuleType("cloakbrowser")
_mock_cloakbrowser.launch_persistent_context_async = AsyncMock()  # type: ignore[attr-defined]

_mock_config = types.ModuleType("cloakbrowser.config")
_mock_config.IGNORE_DEFAULT_ARGS = ["--enable-automation", "--enable-unsafe-swiftshader"]

# BrowserManager.resolve_binary_status() (run in the lifespan) imports these.
_mock_download = types.ModuleType("cloakbrowser.download")
_mock_download.ensure_binary = MagicMock()  # type: ignore[attr-defined]

_mock_license = types.ModuleType("cloakbrowser.license")
_mock_license.resolve_license_key = lambda key=None: key  # type: ignore[attr-defined]
_mock_license.validate_license = lambda key: None  # type: ignore[attr-defined]
_mock_license.get_pro_latest_version = lambda channel=None: None  # type: ignore[attr-defined]
# browser_manager.py surfaces license/seat denials — it imports these at module
# level, so the mock must expose them or collection fails with ImportError.
_mock_license.CloakBrowserLicenseError = type(  # type: ignore[attr-defined]
    "CloakBrowserLicenseError", (RuntimeError,), {}
)
_mock_license.license_error_for_code = lambda code: None  # type: ignore[attr-defined]
_mock_license.read_denial_file = lambda path: None  # type: ignore[attr-defined]

sys.modules.setdefault("cloakbrowser", _mock_cloakbrowser)
sys.modules.setdefault("cloakbrowser.config", _mock_config)
sys.modules.setdefault("cloakbrowser.download", _mock_download)
sys.modules.setdefault("cloakbrowser.license", _mock_license)


from backend import database as db  # noqa: E402
from backend.runtime import RuntimeConfig  # noqa: E402


@pytest.fixture()
def tmp_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Point database module at a temp directory and init schema."""
    db_file = tmp_path / "profiles.db"
    monkeypatch.setattr(db, "DB_PATH", db_file)
    monkeypatch.setattr(db, "DATA_DIR", tmp_path)
    db.init_db()
    return tmp_path


@pytest.fixture()
def sample_profile(tmp_db: Path):
    """Create and return a sample profile dict."""
    return db.create_profile(name="Test Profile", fingerprint_seed=12345)


@pytest.fixture()
def app_client(tmp_db: Path, monkeypatch: pytest.MonkeyPatch):
    """FastAPI TestClient with mocked DB and browser manager."""
    from backend import ip_de_origem, main

    monkeypatch.setattr(ip_de_origem, "ip_publico", AsyncMock(return_value="192.0.2.1"))

    # API tests exercise the existing Linux Docker contract on every host OS.
    monkeypatch.setattr(
        main.browser_mgr,
        "runtime",
        RuntimeConfig("linux", "docker", "vnc", tmp_db),
    )
    monkeypatch.setattr(db, "RUNTIME", main.browser_mgr.runtime)
    monkeypatch.setattr(main.browser_mgr.vnc, "enabled", True)

    # Patch lifespan-called methods to avoid host KasmVNC/process requirements.
    monkeypatch.setattr(main.browser_mgr.vnc, "validate_available", MagicMock())
    monkeypatch.setattr(main.browser_mgr, "cleanup_stale", AsyncMock())
    monkeypatch.setattr(main.browser_mgr, "cleanup_all", AsyncMock())
    monkeypatch.setattr(main.browser_mgr.vnc, "cleanup_stale", AsyncMock())
    monkeypatch.setattr(main.browser_mgr, "ao_iniciar", AsyncMock())

    from starlette.testclient import TestClient

    with TestClient(main.app, base_url="http://localhost") as client:
        yield client


@pytest.fixture(autouse=True)
def _isolate_home(tmp_path_factory, monkeypatch: pytest.MonkeyPatch):
    """Keep the suite out of the developer's real ``$HOME``.

    On Linux the Manager resolves to the Docker runtime, where it writes a GTK bookmarks file
    into ``$HOME`` so the guest's file chooser can reach a profile's uploads. A test run must
    never clobber a real one.
    """
    home = tmp_path_factory.mktemp("home")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    return home


@pytest.fixture()
def native_runtime(tmp_db: Path, monkeypatch: pytest.MonkeyPatch):
    """Run as the native macOS/Windows build, where the guest shares the user's filesystem."""
    monkeypatch.setattr(db, "RUNTIME", RuntimeConfig("macos", "native", "native-window", tmp_db))
    return db.RUNTIME


@pytest.fixture()
def docker_runtime(tmp_db: Path, monkeypatch: pytest.MonkeyPatch):
    """Run as the Linux/Docker build, the only one with a containerised file chooser.

    Symlinks and the GTK bookmarks file are Docker-only, so tests that exercise them must
    say so rather than depending on the host the suite happens to run on (CI covers
    ubuntu, windows and macos).
    """
    monkeypatch.setattr(db, "RUNTIME", RuntimeConfig("linux", "docker", "vnc", tmp_db))
    return db.RUNTIME


@pytest.fixture()
def configuracoes_deste_mac(tmp_path: Path, tmp_db: Path, monkeypatch: pytest.MonkeyPatch):
    from backend import mac_settings, settings_store

    arquivo = tmp_path / "settings.json"
    monkeypatch.setattr(settings_store, "_settings_path", lambda: arquivo)
    monkeypatch.setattr(mac_settings, "default_mac_name", lambda: "Mac A")
    return arquivo


@pytest.fixture()
def servidor_local(tmp_path: Path, configuracoes_deste_mac: Path, monkeypatch: pytest.MonkeyPatch):
    if sys.platform == "win32":
        pytest.skip("o compartilhamento entre Macs não roda no Windows")

    from backend import servidor_routes
    from backend.pasta_servidor import PastaServidor
    from backend.servidor_restic import Restic, localizar_restic
    from backend.servidor_transporte import TransporteLocal

    pasta = tmp_path / "pasta-do-servidor"
    pasta.mkdir()
    transporte = TransporteLocal(pasta)
    restic = Restic(
        localizar_restic(), "senha-de-teste", transporte.opcoes_restic(), tmp_path / "cache-restic"
    )
    monkeypatch.setattr(
        servidor_routes, "criar_pasta_servidor", lambda: PastaServidor(transporte, restic)
    )
    return pasta


@pytest.fixture()
def repos():
    from backend.tests.apoio_macs import ReposFalsos

    return ReposFalsos()


@pytest.fixture()
def macs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, repos):
    from backend.tests.apoio_macs import Macs

    return Macs(tmp_path, monkeypatch, repos)
