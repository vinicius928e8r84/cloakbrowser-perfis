from __future__ import annotations

import sqlite3
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
from starlette.testclient import TestClient

from backend import database as db
from backend import main
from backend.runtime import RuntimeConfig, detect_host_os

RECUSA_NO_WINDOWS = (
    "Este perfil é do macOS e só abre num Mac. "
    "Este computador é Windows, por isso o perfil não foi aberto."
)

BANCO_DE_HOJE = """
CREATE TABLE profiles (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, fingerprint_seed INTEGER NOT NULL, proxy TEXT,
    timezone TEXT, locale TEXT, screen_width INTEGER DEFAULT 1920, screen_height INTEGER DEFAULT 1080,
    gpu_family TEXT NOT NULL DEFAULT 'auto', humanize BOOLEAN DEFAULT 0, human_preset TEXT DEFAULT 'default',
    geoip BOOLEAN DEFAULT 1, clipboard_sync BOOLEAN DEFAULT 1, auto_launch BOOLEAN DEFAULT 0,
    color_scheme TEXT, launch_args TEXT NOT NULL DEFAULT '[]', extension_paths TEXT NOT NULL DEFAULT '[]',
    allow_3p_cookies BOOLEAN DEFAULT 1, search_engine TEXT NOT NULL DEFAULT 'google',
    capture_preview BOOLEAN DEFAULT 1, restore_session BOOLEAN DEFAULT 1, transparent_proxy BOOLEAN DEFAULT 0,
    portable_cookies BOOLEAN DEFAULT 0, notes TEXT, user_data_dir TEXT NOT NULL, created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL, sort_order INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE profile_tags (
    profile_id TEXT REFERENCES profiles(id) ON DELETE CASCADE, tag TEXT NOT NULL, color TEXT,
    PRIMARY KEY (profile_id, tag)
);
CREATE TABLE artifacts (
    id TEXT PRIMARY KEY, profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    name TEXT NOT NULL, size INTEGER NOT NULL DEFAULT 0, kind TEXT NOT NULL DEFAULT 'upload',
    state TEXT NOT NULL DEFAULT 'ready', content_type TEXT, created_at TEXT NOT NULL, picker_name TEXT
);
"""


def _runtime(host_os: str, data_dir: Path) -> RuntimeConfig:
    if host_os == "macos":
        return RuntimeConfig("macos", "native", "native-window", data_dir)
    return RuntimeConfig("windows", "native", "native-window", data_dir)


def _nascer_no(monkeypatch: pytest.MonkeyPatch, host_os: str, data_dir: Path) -> None:
    monkeypatch.setattr(db, "RUNTIME", _runtime(host_os, data_dir))


def _rodar_no(monkeypatch: pytest.MonkeyPatch, host_os: str, data_dir: Path) -> None:
    monkeypatch.setattr(main.browser_mgr, "runtime", _runtime(host_os, data_dir))


@pytest.fixture()
def navegador(monkeypatch: pytest.MonkeyPatch):
    from backend import browser_manager as module

    monkeypatch.setattr(main.browser_mgr, "launch", module.BrowserManager.launch.__get__(main.browser_mgr))
    contexto = MagicMock(pages=[])
    contexto.add_init_script = AsyncMock()
    abrir = AsyncMock(return_value=contexto)
    monkeypatch.setattr(module, "launch_persistent_context_async", abrir)
    monkeypatch.setattr(main.browser_mgr, "_wait_for_cdp", AsyncMock())
    return abrir


def _perfil_do_mac_aberto_no_windows(client, monkeypatch, tmp_db) -> str:
    _nascer_no(monkeypatch, "macos", tmp_db)
    perfil = client.post("/api/profiles", json={"name": "Loja BR 07"}).json()
    _rodar_no(monkeypatch, "windows", tmp_db)
    return perfil["id"]


def test_perfil_de_macos_aberto_no_windows_e_recusado(
    app_client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_db: Path, navegador
):
    perfil_id = _perfil_do_mac_aberto_no_windows(app_client, monkeypatch, tmp_db)

    resposta = app_client.post(f"/api/profiles/{perfil_id}/launch")

    assert resposta.status_code == 400
    assert resposta.json()["detail"] == RECUSA_NO_WINDOWS
    navegador.assert_not_awaited()
    assert not Path(db.get_profile(perfil_id)["user_data_dir"]).exists()
    assert app_client.get(f"/api/profiles/{perfil_id}/status").json()["status"] == "stopped"


def test_perfil_de_windows_aberto_no_mac_e_recusado(
    app_client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_db: Path, navegador
):
    _nascer_no(monkeypatch, "windows", tmp_db)
    perfil_id = app_client.post("/api/profiles", json={"name": "Loja PC"}).json()["id"]
    _rodar_no(monkeypatch, "macos", tmp_db)

    resposta = app_client.post(f"/api/profiles/{perfil_id}/launch")

    assert resposta.status_code == 400
    assert "Este perfil é do Windows" in resposta.json()["detail"]
    assert "Este computador é macOS" in resposta.json()["detail"]
    navegador.assert_not_awaited()


@pytest.mark.parametrize("host_os", ["macos", "windows"])
def test_perfil_abre_no_sistema_em_que_nasceu_e_manda_esse_sistema_ao_navegador(
    app_client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_db: Path, navegador, host_os: str
):
    _nascer_no(monkeypatch, host_os, tmp_db)
    perfil_id = app_client.post("/api/profiles", json={"name": "Loja"}).json()["id"]
    _rodar_no(monkeypatch, host_os, tmp_db)

    resposta = app_client.post(f"/api/profiles/{perfil_id}/launch")

    assert resposta.status_code == 200
    argumentos = navegador.await_args.kwargs["args"]
    assert f"--fingerprint-platform={host_os}" in argumentos
    app_client.post(f"/api/profiles/{perfil_id}/stop")


def test_sistema_do_perfil_nao_aparece_na_tela(
    app_client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_db: Path
):
    _nascer_no(monkeypatch, "macos", tmp_db)
    criado = app_client.post("/api/profiles", json={"name": "Loja"}).json()

    assert "origin_os" not in criado
    assert all("origin_os" not in p for p in app_client.get("/api/profiles").json())
    assert "origin_os" not in app_client.get(f"/api/profiles/{criado['id']}").json()


def test_perfil_novo_guarda_o_sistema_do_computador_em_que_nasceu(
    app_client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_db: Path
):
    _nascer_no(monkeypatch, "windows", tmp_db)
    perfil_id = app_client.post("/api/profiles", json={"name": "Loja"}).json()["id"]

    assert db.get_profile(perfil_id)["origin_os"] == "windows"


def test_duplicar_copia_o_sistema_e_nao_o_do_computador_atual(
    app_client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_db: Path
):
    _nascer_no(monkeypatch, "macos", tmp_db)
    original = app_client.post("/api/profiles", json={"name": "Loja"}).json()["id"]
    _nascer_no(monkeypatch, "windows", tmp_db)

    copia = app_client.post(f"/api/profiles/{original}/duplicate").json()["id"]

    assert db.get_profile(copia)["origin_os"] == "macos"


@pytest.mark.parametrize("arquitetura", ["arm64", "x86_64"])
def test_chip_apple_e_intel_contam_como_macos(monkeypatch: pytest.MonkeyPatch, arquitetura: str):
    monkeypatch.setattr("platform.machine", lambda: arquitetura)

    assert detect_host_os("darwin") == "macos"


def _criar_banco_de_hoje(pasta: Path) -> Path:
    banco = pasta / "profiles.db"
    perfis = pasta / "profiles"
    with sqlite3.connect(banco) as conn:
        conn.executescript(BANCO_DE_HOJE)
        for indice, nome in enumerate(["Loja 01", "Loja 02", "Loja 03"]):
            pasta_do_perfil = perfis / f"p{indice}"
            pasta_do_perfil.mkdir(parents=True)
            (pasta_do_perfil / "Cookies").write_text(f"cookies de {nome}")
            conn.execute(
                "INSERT INTO profiles (id, name, fingerprint_seed, proxy, notes, user_data_dir, created_at,"
                " updated_at, sort_order) VALUES (?, ?, ?, ?, ?, ?, 'ontem', 'hoje', ?)",
                (f"p{indice}", nome, 1000 + indice, f"http://proxy{indice}:1", f"nota {indice}",
                 str(pasta_do_perfil), indice),
            )
            conn.execute("INSERT INTO profile_tags VALUES (?, 'vip', '#abc')", (f"p{indice}",))
            conn.execute(
                "INSERT INTO artifacts (id, profile_id, name, size, created_at) VALUES (?, ?, 'nota.pdf', 7, 'ontem')",
                (f"a{indice}", f"p{indice}"),
            )
    return banco


def _tudo_do_banco(banco: Path) -> dict[str, list[tuple]]:
    with sqlite3.connect(banco) as conn:
        return {
            "perfis": conn.execute(
                "SELECT id, name, fingerprint_seed, proxy, notes, user_data_dir, created_at, updated_at, sort_order"
                " FROM profiles ORDER BY id"
            ).fetchall(),
            "etiquetas": conn.execute("SELECT * FROM profile_tags ORDER BY profile_id, tag").fetchall(),
            "anexos": conn.execute("SELECT * FROM artifacts ORDER BY id").fetchall(),
        }


@pytest.mark.parametrize("host_os", ["macos", "windows"])
def test_migracao_da_o_sistema_do_computador_aos_perfis_de_hoje_sem_apagar_nada(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, host_os: str
):
    banco = _criar_banco_de_hoje(tmp_path)
    antes = _tudo_do_banco(banco)
    monkeypatch.setattr(db, "DB_PATH", banco)
    monkeypatch.setattr(db, "DATA_DIR", tmp_path)
    _nascer_no(monkeypatch, host_os, tmp_path)

    db.init_db()

    assert _tudo_do_banco(banco) == antes
    perfis = db.list_profiles()
    assert {p["id"] for p in perfis} == {"p0", "p1", "p2"}
    assert {p["origin_os"] for p in perfis} == {host_os}
    assert all(p["tags"] == [{"tag": "vip", "color": "#abc"}] for p in perfis)
    assert all(len(db.list_artifacts(p["id"])) == 1 for p in perfis)
    for indice in range(3):
        assert (tmp_path / "profiles" / f"p{indice}" / "Cookies").is_file()


def test_migracao_nao_muda_o_sistema_de_um_perfil_ja_migrado(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    banco = _criar_banco_de_hoje(tmp_path)
    monkeypatch.setattr(db, "DB_PATH", banco)
    monkeypatch.setattr(db, "DATA_DIR", tmp_path)
    _nascer_no(monkeypatch, "macos", tmp_path)
    db.init_db()

    _nascer_no(monkeypatch, "windows", tmp_path)
    db.init_db()

    assert {p["origin_os"] for p in db.list_profiles()} == {"macos"}
    assert len(db.list_profiles()) == 3
