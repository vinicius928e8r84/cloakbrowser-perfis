from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from pydantic import ValidationError
from starlette.testclient import TestClient

from backend import database as db
from backend.browser_manager import BrowserManager
from backend.models import ProfileCreate, ProfileUpdate
from backend.runtime import RuntimeConfig
from backend.tests.test_perfil_preso_ao_sistema import BANCO_DE_HOJE


def _gerente(host_os: str, viewer: str = "native-window") -> BrowserManager:
    modo = "docker" if viewer == "vnc" else "native"
    return BrowserManager(RuntimeConfig(host_os, modo, viewer, Path("/tmp/dados")))


def _escala(argumentos: list[str]) -> list[str]:
    return [a for a in argumentos if a.startswith("--force-device-scale-factor")]


@pytest.mark.parametrize("host_os", ["macos", "windows"])
@pytest.mark.parametrize("guardada", [1, 1.5, 2, 3])
def test_navegador_abre_com_a_escala_guardada_no_perfil(host_os: str, guardada: float):
    argumentos = _gerente(host_os)._build_fingerprint_args(
        {"device_scale_factor": guardada, "origin_os": host_os}
    )
    assert _escala(argumentos) == [f"--force-device-scale-factor={guardada:g}"]


def test_a_mesma_escala_sai_igual_em_qualquer_mac():
    perfil = {"device_scale_factor": 2.0, "origin_os": "macos", "fingerprint_seed": 7}
    assert _gerente("macos")._build_fingerprint_args(perfil) == _gerente("macos")._build_fingerprint_args(perfil)


def test_perfil_sem_escala_guardada_cai_na_do_sistema_dele_e_nunca_na_da_tela():
    assert _escala(_gerente("macos")._build_fingerprint_args({"origin_os": "macos"})) == [
        "--force-device-scale-factor=2"
    ]
    assert _escala(_gerente("windows")._build_fingerprint_args({"origin_os": "windows"})) == [
        "--force-device-scale-factor=1"
    ]


def test_janela_do_docker_nao_forca_escala():
    assert _escala(_gerente("linux", "vnc")._build_fingerprint_args({"device_scale_factor": 2})) == []


def test_perfil_novo_guarda_a_escala_do_sistema_em_que_nasceu(tmp_db: Path, monkeypatch: pytest.MonkeyPatch):
    for sistema, esperado in (("macos", 2.0), ("windows", 1.0)):
        monkeypatch.setattr(db, "RUNTIME", RuntimeConfig(sistema, "native", "native-window", tmp_db))
        assert db.create_profile(f"P {sistema}")["device_scale_factor"] == esperado


def test_perfil_novo_guarda_a_escala_pedida(tmp_db: Path):
    assert db.create_profile("P", device_scale_factor=1.0)["device_scale_factor"] == 1.0


def test_escala_passa_pela_api_e_nao_aceita_vazio_nem_fora_da_faixa(app_client: TestClient):
    criado = app_client.post("/api/profiles", json={"name": "P", "device_scale_factor": 2}).json()
    assert criado["device_scale_factor"] == 2
    assert app_client.put(f"/api/profiles/{criado['id']}", json={"device_scale_factor": 1}).json()[
        "device_scale_factor"
    ] == 1
    assert app_client.put(f"/api/profiles/{criado['id']}", json={"device_scale_factor": None}).status_code == 422
    assert app_client.put(f"/api/profiles/{criado['id']}", json={"device_scale_factor": 0}).status_code == 422
    assert app_client.get(f"/api/profiles/{criado['id']}").json()["device_scale_factor"] == 1


def test_modelos_recusam_escala_fora_da_faixa():
    assert ProfileCreate(name="P").device_scale_factor is None
    for modelo in (ProfileCreate, ProfileUpdate):
        for ruim in (0, 0.5, 9):
            with pytest.raises(ValidationError):
                modelo(**({"name": "P"} if modelo is ProfileCreate else {}), device_scale_factor=ruim)


@pytest.mark.parametrize("host_os, esperado", [("macos", 2.0), ("windows", 1.0)])
def test_migracao_grava_a_escala_nos_perfis_de_hoje_sem_apagar_nada(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, host_os: str, esperado: float
):
    banco = tmp_path / "profiles.db"
    with sqlite3.connect(banco) as conn:
        conn.executescript(BANCO_DE_HOJE)
        conn.execute(
            "INSERT INTO profiles (id, name, fingerprint_seed, user_data_dir, created_at, updated_at) "
            "VALUES ('p0', 'Loja', 11, ?, 'a', 'a')",
            (str(tmp_path / "profiles" / "p0"),),
        )
    monkeypatch.setattr(db, "DB_PATH", banco)
    monkeypatch.setattr(db, "DATA_DIR", tmp_path)
    monkeypatch.setattr(db, "RUNTIME", RuntimeConfig(host_os, "native", "native-window", tmp_path))

    db.init_db()
    db.init_db()

    perfil = db.get_profile("p0")
    assert perfil["device_scale_factor"] == esperado
    assert perfil["fingerprint_seed"] == 11
