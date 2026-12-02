from __future__ import annotations

import sys
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from backend import catalogo, rede_privada, servidor_routes
from backend.servidor_transporte import ErroDeTransporte, TransporteLocal
from backend.tests.apoio_servidor import DoisMacs
from backend.tests.test_catalogo import perfis
from backend.tests.test_subida import criar_antes, esperar_a_subida

pytestmark = pytest.mark.skipif(
    sys.platform == "win32", reason="o compartilhamento entre Macs não roda no Windows"
)


class ServidorQueCai(TransporteLocal):
    fora = False

    def testar(self) -> None:
        if ServidorQueCai.fora:
            raise ErroDeTransporte("servidor fora do ar")
        super().testar()

    def _caminho(self, relativo):
        if ServidorQueCai.fora:
            raise ErroDeTransporte("servidor fora do ar")
        return super()._caminho(relativo)


@pytest.fixture()
def macs(tmp_path: Path, tmp_db: Path, monkeypatch: pytest.MonkeyPatch):
    dois = DoisMacs(tmp_path, monkeypatch)
    ServidorQueCai.fora = False
    monkeypatch.setattr(servidor_routes, "TransporteSftp", lambda *a, **k: ServidorQueCai(dois.servidor))
    monkeypatch.setattr(rede_privada, "na_rede", lambda status: True)
    monkeypatch.setattr(rede_privada, "achar_servidor", lambda status, endereco: {"Online": True, "sshHostKeys": ["chave"]})
    monkeypatch.setattr(rede_privada, "servidor_responde", lambda par: True)
    monkeypatch.setattr(rede_privada, "linhas_do_known_hosts", lambda par, endereco: [])
    monkeypatch.setattr(rede_privada, "gravar_known_hosts", lambda caminho, linhas: None)
    yield dois
    ServidorQueCai.fora = False


def test_servidor_fora_desde_a_entrada_para_antes_da_senha_e_conclui_quando_volta(
    app_client: TestClient, macs: DoisMacs
):
    criar_antes(macs, app_client, "Mac A", "Loja 1", "Loja 2")
    macs.configurar_servidor(app_client)
    macs.ligar(app_client)
    ServidorQueCai.fora = True

    teste = app_client.post("/api/servidor/testar-conexao").json()
    assert teste["estado"] == rede_privada.SERVIDOR_SEM_RESPOSTA
    assert app_client.get("/api/versao-combinada").json()["estado"] == "sem_servidor"
    senha = app_client.post("/api/entrada/senha")
    assert senha.status_code == 502
    assert macs.chaveiros["Mac A"] is None
    recusa = app_client.post("/api/entrada/concluir")
    assert recusa.status_code == 409
    assert "senha do restic" in recusa.json()["detail"]
    assert app_client.get("/api/entrada").json()["estado"] is None
    assert app_client.post("/api/entrada/adiar").json()["faixa"] is True
    assert not any(p["aguardando_envio"] for p in perfis(app_client).values())
    assert not any(macs.servidor.iterdir())

    ServidorQueCai.fora = False
    assert app_client.post("/api/servidor/testar-conexao").json()["estado"] == rede_privada.TUDO_CERTO
    assert app_client.post("/api/entrada/senha").json() == {"papel": "primeiro"}
    catalogo._travas.clear()
    ServidorQueCai.fora = True
    concluida = app_client.post("/api/entrada/concluir")
    assert concluida.status_code == 200
    assert concluida.json()["estado"] == "concluida"
    fora = esperar_a_subida(app_client)
    assert fora["aguardando"] == 2
    assert fora["erro"]
    assert all(p["aguardando_envio"] for p in perfis(app_client).values())

    ServidorQueCai.fora = False
    assert app_client.post("/api/entrada/concluir").status_code == 200
    subiu = esperar_a_subida(app_client)
    assert subiu["aguardando"] == 0
    assert not any(p["aguardando_envio"] for p in perfis(app_client).values())
