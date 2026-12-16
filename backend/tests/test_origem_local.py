from __future__ import annotations

from pathlib import Path

import pytest
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from backend import main
from backend.runtime import RuntimeConfig
from backend.tests.apoio_crm import criar_primeiro_admin

SITE_DE_FORA = "https://site-qualquer.example"


@pytest.fixture()
def nativo(app_client: TestClient, tmp_db: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(main.browser_mgr, "runtime", RuntimeConfig("macos", "native", "native-window", tmp_db))
    return app_client


def _codigo_do_fechamento(client: TestClient, host: str) -> int:
    with pytest.raises(WebSocketDisconnect) as fechado:
        with client.websocket_connect("/api/profiles/nenhum/cdp", headers={"host": host}) as ws:
            ws.receive_text()
    return fechado.value.code


def test_host_de_outro_dominio_e_recusado_no_modo_nativo(nativo: TestClient):
    resposta = nativo.get("/api/settings", headers={"host": "rebind.example:8080"})
    assert resposta.status_code == 403


def test_host_de_outro_dominio_passa_no_docker(app_client: TestClient):
    assert app_client.get("/api/settings", headers={"host": "rebind.example:8080"}).status_code == 200


@pytest.mark.parametrize("host", ["127.0.0.1:8080", "localhost:8080", "[::1]:8080", "127.0.0.1:18081", "localhost:5173"])
def test_nome_local_passa_em_qualquer_porta(nativo: TestClient, host: str):
    assert nativo.get("/api/settings", headers={"host": host}).status_code == 200


@pytest.mark.parametrize("host", ["127.0.0.1.nip.io:8080", "localhost:8080@rebind.example", "203.0.113.10:8080", "[::1"])
def test_nome_parecido_com_o_local_e_recusado(nativo: TestClient, host: str):
    assert nativo.get("/api/settings", headers={"host": host}).status_code == 403


def test_post_sem_corpo_de_outro_site_e_recusado(nativo: TestClient, configuracoes_deste_mac: Path):
    assert nativo.post("/api/entrada/adiar", headers={"origin": SITE_DE_FORA}).status_code == 403
    assert nativo.get("/api/entrada").json()["estado"] is None


def test_post_da_janela_do_manager_passa(nativo: TestClient, configuracoes_deste_mac: Path):
    janela = {"host": "127.0.0.1:8080", "origin": "http://127.0.0.1:8080"}
    resposta = nativo.post("/api/entrada/adiar", headers=janela)
    assert resposta.status_code == 200
    assert resposta.json()["estado"] == "adiada"


def test_salva_tag_com_origem_ipv6_da_propria_janela(nativo: TestClient):
    criar_primeiro_admin(nativo)
    janela = {"host": "[::1]:50792", "origin": "http://[::1]:50792"}
    grupo = {"nome": "Estúdio", "primeira": "Revisão"}
    assert nativo.post("/api/grupos", headers={"host": janela["host"]}, json=grupo).status_code == 201
    estado = nativo.get("/api/grupos", headers=janela).json()
    estado["dados"]["tags"]["Estúdio"] = [{"tag": "Revisar", "color": "#0672ea"}]
    outra_porta = {**janela, "origin": "http://[::1]:50793"}
    assert nativo.put("/api/grupos", headers=outra_porta, json=estado).status_code == 403
    resposta = nativo.put("/api/grupos", headers=janela, json=estado)
    assert resposta.status_code == 200, resposta.text
    assert nativo.get("/api/grupos", headers=janela).json()["dados"]["tags"]["Estúdio"] == estado["dados"]["tags"]["Estúdio"]


@pytest.mark.parametrize("metodo", ["PUT", "PATCH", "DELETE"])
def test_outros_metodos_que_mudam_estado_conferem_a_origem(nativo: TestClient, metodo: str):
    resposta = nativo.request(metodo, "/api/settings", headers={"origin": SITE_DE_FORA})
    assert resposta.status_code == 403


def test_get_de_outra_origem_com_host_local_passa(nativo: TestClient):
    assert nativo.get("/api/settings", headers={"origin": SITE_DE_FORA}).status_code == 200


def test_post_de_outro_site_passa_no_docker(app_client: TestClient, configuracoes_deste_mac: Path):
    assert app_client.post("/api/entrada/adiar", headers={"origin": SITE_DE_FORA}).status_code == 200


def test_websocket_com_host_estranho_e_recusado(nativo: TestClient):
    assert _codigo_do_fechamento(nativo, "rebind.example:8080") == 4403
    assert _codigo_do_fechamento(nativo, "127.0.0.1:8080") == 4004
