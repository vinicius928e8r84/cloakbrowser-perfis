from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
from starlette.testclient import TestClient

from backend import database as db
from backend import (
    mac_settings,
    main,
    servidor_routes,
    settings_store,
    versao_combinada,
)
from backend.pasta_servidor import PastaServidor
from backend.runtime import RuntimeConfig
from backend.servidor_transporte import ErroDeTransporte, TransporteLocal

MANAGER = "1.0.0"
NAVEGADOR = "145.0.7718.0"
NAVEGADOR_NOVO = "146.0.7800.1"


class Macs:
    def __init__(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
        self.tmp_path = tmp_path
        self.monkeypatch = monkeypatch
        self.pasta = tmp_path / "pasta-do-servidor"
        self.pasta.mkdir()
        self.baixou: list[str] = []
        self.sobre = {}
        monkeypatch.setattr(
            servidor_routes,
            "criar_pasta_servidor",
            lambda: PastaServidor(TransporteLocal(self.pasta), None),
        )
        monkeypatch.setattr(versao_combinada, "baixar_navegador_oficial", self._baixar)

    def _baixar(self, versao: str) -> None:
        self.baixou.append(versao)
        self.estado["navegador"] = versao

    def entrar(self, nome: str, navegador: str | None, manager: str = MANAGER, tier: str = "pro"):
        self.estado = {"navegador": navegador}
        arquivo = self.tmp_path / f"settings-{nome}.json"
        mp = self.monkeypatch
        mp.setattr(settings_store, "_settings_path", lambda: arquivo)
        mp.setattr(mac_settings, "default_mac_name", lambda: nome)
        mp.setattr(versao_combinada, "navegador_local", lambda: self.estado["navegador"])
        mp.setattr(versao_combinada, "versao_do_manager", lambda: manager)
        mp.setattr(versao_combinada, "tier_da_licenca", lambda: tier)
        mp.delenv("CLOAKBROWSER_VERSION", raising=False)
        return self

    def ligar(self, client: TestClient) -> None:
        assert client.put("/api/compartilhamento", json={"ligado": True}).status_code == 200


@pytest.fixture()
def macs(tmp_path: Path, tmp_db: Path, monkeypatch: pytest.MonkeyPatch):
    return Macs(tmp_path, monkeypatch)


@pytest.fixture()
def navegador(monkeypatch: pytest.MonkeyPatch):
    from backend import browser_manager as module

    monkeypatch.setattr(main.browser_mgr, "launch", module.BrowserManager.launch.__get__(main.browser_mgr))
    contexto = MagicMock(pages=[])
    contexto.add_init_script = AsyncMock()
    abrir = AsyncMock(return_value=contexto)
    monkeypatch.setattr(module, "launch_persistent_context_async", abrir)
    monkeypatch.setattr(main.browser_mgr, "_wait_for_cdp", AsyncMock())
    emprestimo = MagicMock(pegar_e_baixar=AsyncMock(), enviar_e_soltar=AsyncMock(), desistir=AsyncMock())
    monkeypatch.setattr(main.browser_mgr, "emprestimo", emprestimo)
    return abrir


@pytest.fixture()
def perfil(app_client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_db: Path) -> str:
    runtime = RuntimeConfig("macos", "native", "native-window", tmp_db)
    monkeypatch.setattr(db, "RUNTIME", runtime)
    monkeypatch.setattr(main.browser_mgr, "runtime", runtime)
    return app_client.post("/api/profiles", json={"name": "Loja"}).json()["id"]


def _abrir(client: TestClient, perfil_id: str):
    resposta = client.post(f"/api/profiles/{perfil_id}/launch")
    if resposta.status_code == 200:
        client.post(f"/api/profiles/{perfil_id}/stop")
    return resposta


def _conferir(client: TestClient) -> dict:
    return client.get("/api/versao-combinada").json()


def test_desligado_o_manager_abre_como_hoje_sem_falar_com_o_servidor(
    app_client: TestClient, macs: Macs, navegador, perfil: str, monkeypatch: pytest.MonkeyPatch
):
    macs.entrar("Mac A", NAVEGADOR_NOVO, manager="9.9.9")
    visto = MagicMock(side_effect=AssertionError("não devia falar com o servidor"))
    monkeypatch.setattr(servidor_routes, "criar_pasta_servidor", visto)

    assert app_client.get("/api/compartilhamento").json() == {"ligado": False}
    assert _conferir(app_client)["estado"] == "desligado"
    assert _abrir(app_client, perfil).status_code == 200
    visto.assert_not_called()


def test_um_mac_combina_e_o_outro_com_navegador_diferente_recusa_abrir_ate_igualar(
    app_client: TestClient, macs: Macs, navegador, perfil: str
):
    macs.entrar("Mac A", NAVEGADOR)
    macs.ligar(app_client)
    combinou = app_client.post("/api/versao-combinada/combinar", json={})
    assert combinou.status_code == 200
    assert combinou.json()["estado"] == "igual"
    assert combinou.json()["combinada"]["navegador"] == NAVEGADOR
    assert combinou.json()["combinada"]["por"] == "Mac A"
    assert _abrir(app_client, perfil).status_code == 200

    macs.entrar("Mac B", NAVEGADOR_NOVO)
    macs.ligar(app_client)
    navegador.reset_mock()
    estado = _conferir(app_client)
    assert estado["estado"] == "difere"
    assert [p["peca"] for p in estado["pecas"]] == ["navegador"]
    assert estado["pecas"][0]["acao"] == "baixar_navegador"
    recusa = _abrir(app_client, perfil)
    assert recusa.status_code == 400
    assert "O perfil não foi aberto." in recusa.json()["detail"]
    assert NAVEGADOR_NOVO in recusa.json()["detail"] and NAVEGADOR in recusa.json()["detail"]
    assert "Baixar a versão combinada" in recusa.json()["detail"]
    navegador.assert_not_awaited()

    igualou = app_client.post("/api/versao-combinada/baixar-navegador")
    assert igualou.status_code == 200
    assert igualou.json()["estado"] == "igual"
    assert macs.baixou == [NAVEGADOR]
    assert _abrir(app_client, perfil).status_code == 200


def test_manager_diferente_recusa_e_aponta_para_a_pagina_da_versao(
    app_client: TestClient, macs: Macs, navegador, perfil: str
):
    macs.entrar("Mac A", NAVEGADOR, manager="1.0.0")
    macs.ligar(app_client)
    app_client.post("/api/versao-combinada/combinar", json={})

    macs.entrar("Mac B", NAVEGADOR, manager="1.1.0")
    macs.ligar(app_client)
    estado = _conferir(app_client)

    assert [p["peca"] for p in estado["pecas"]] == ["manager"]
    assert estado["pecas"][0]["acao"] == "baixar_manager"
    assert estado["pecas"][0]["url"].endswith("/releases/tag/v1.0.0")
    recusa = _abrir(app_client, perfil)
    assert recusa.status_code == 400
    assert "1.1.0" in recusa.json()["detail"] and "1.0.0" in recusa.json()["detail"]
    assert "Baixar o Manager combinado" in recusa.json()["detail"]
    navegador.assert_not_awaited()


def test_conferir_nao_baixa_nada(app_client: TestClient, macs: Macs, perfil: str):
    macs.entrar("Mac A", NAVEGADOR)
    macs.ligar(app_client)
    app_client.post("/api/versao-combinada/combinar", json={})
    macs.entrar("Mac B", NAVEGADOR_NOVO)
    macs.ligar(app_client)

    _conferir(app_client)
    app_client.get("/api/versao-combinada/novidades")
    _abrir(app_client, perfil)

    assert macs.baixou == []


def test_sem_chave_pro_diz_que_a_versao_exata_depende_dela_e_nao_quebra(
    app_client: TestClient, macs: Macs, navegador, perfil: str
):
    macs.entrar("Mac A", NAVEGADOR)
    macs.ligar(app_client)
    app_client.post("/api/versao-combinada/combinar", json={})

    macs.entrar("Mac B", None, tier="none")
    macs.ligar(app_client)
    estado = _conferir(app_client)
    assert estado["estado"] == "sem_chave"
    assert "chave Pro" in estado["mensagem"]
    combinar = app_client.post("/api/versao-combinada/combinar", json={})
    assert combinar.status_code == 409 and "chave Pro" in combinar.json()["detail"]
    baixar = app_client.post("/api/versao-combinada/baixar-navegador")
    assert baixar.status_code == 409 and "chave Pro" in baixar.json()["detail"]
    assert app_client.get("/api/versao-combinada/novidades").status_code == 200
    assert macs.baixou == []


def test_chave_gratis_nao_baixa_a_versao_exata(app_client: TestClient, macs: Macs):
    macs.entrar("Mac A", NAVEGADOR)
    macs.ligar(app_client)
    app_client.post("/api/versao-combinada/combinar", json={})
    macs.entrar("Mac B", NAVEGADOR_NOVO, tier="free")
    macs.ligar(app_client)

    estado = _conferir(app_client)
    baixar = app_client.post("/api/versao-combinada/baixar-navegador")

    assert estado["estado"] == "difere" and estado["pecas"][0]["acao"] is None
    assert baixar.status_code == 409 and "chave Pro" in baixar.json()["detail"]
    assert macs.baixou == []


def test_sem_versao_combinada_ainda_o_primeiro_mac_abre(
    app_client: TestClient, macs: Macs, navegador, perfil: str
):
    macs.entrar("Mac A", NAVEGADOR)
    macs.ligar(app_client)

    assert _conferir(app_client)["estado"] == "sem_combinada"
    assert _abrir(app_client, perfil).status_code == 200


def test_servidor_fora_do_alcance_nao_quebra_a_conferencia(
    app_client: TestClient, macs: Macs, perfil: str, monkeypatch: pytest.MonkeyPatch
):
    macs.entrar("Mac A", NAVEGADOR)
    macs.ligar(app_client)

    def sem_rede():
        raise ErroDeTransporte("sem rede")

    monkeypatch.setattr(servidor_routes, "criar_pasta_servidor", sem_rede)
    estado = _conferir(app_client)

    assert estado["estado"] == "sem_servidor"
    assert "rede privada" in estado["mensagem"]


def test_registro_ilegivel_nao_quebra_e_pode_ser_regravado(
    app_client: TestClient, macs: Macs
):
    macs.entrar("Mac A", NAVEGADOR)
    macs.ligar(app_client)
    (macs.pasta / "comum").mkdir()
    (macs.pasta / "comum" / "versao-combinada.json").write_bytes(b"{nao e json")

    assert _conferir(app_client)["estado"] == "sem_combinada"
    assert app_client.post("/api/versao-combinada/combinar", json={}).status_code == 200
    assert _conferir(app_client)["estado"] == "igual"


def test_voltar_atras_pede_confirmacao_e_avisa_do_risco(app_client: TestClient, macs: Macs):
    macs.entrar("Mac A", NAVEGADOR_NOVO)
    macs.ligar(app_client)
    app_client.post("/api/versao-combinada/combinar", json={})
    macs.entrar("Mac B", NAVEGADOR)
    macs.ligar(app_client)

    assert _conferir(app_client)["volta"] is True
    sem = app_client.post("/api/versao-combinada/combinar", json={})
    assert sem.status_code == 409
    assert "podem não abrir na antiga" in sem.json()["detail"]
    assert _conferir(app_client)["combinada"]["navegador"] == NAVEGADOR_NOVO

    com = app_client.post("/api/versao-combinada/combinar", json={"confirmar": True})
    assert com.status_code == 200
    assert com.json()["combinada"]["navegador"] == NAVEGADOR


def test_subir_do_teste_para_o_lancamento_do_manager_nao_e_volta(app_client: TestClient, macs: Macs):
    macs.entrar("Mac A", NAVEGADOR, manager="1.1.0-teste.1")
    macs.ligar(app_client)
    app_client.post("/api/versao-combinada/combinar", json={})
    macs.entrar("Mac B", NAVEGADOR, manager="1.1.0")
    macs.ligar(app_client)

    assert _conferir(app_client)["volta"] is False
    resposta = app_client.post("/api/versao-combinada/combinar", json={})
    assert resposta.status_code == 200
    assert resposta.json()["combinada"]["manager"] == "1.1.0"


def test_gravar_um_teste_do_manager_por_cima_do_lancamento_pede_confirmacao(
    app_client: TestClient, macs: Macs
):
    macs.entrar("Mac A", NAVEGADOR, manager="1.1.0")
    macs.ligar(app_client)
    app_client.post("/api/versao-combinada/combinar", json={})
    macs.entrar("Mac B", NAVEGADOR, manager="1.1.0-teste.1")
    macs.ligar(app_client)

    assert _conferir(app_client)["volta"] is True
    sem = app_client.post("/api/versao-combinada/combinar", json={})
    assert sem.status_code == 409
    assert _conferir(app_client)["combinada"]["manager"] == "1.1.0"

    com = app_client.post("/api/versao-combinada/combinar", json={"confirmar": True})
    assert com.status_code == 200
    assert com.json()["combinada"]["manager"] == "1.1.0-teste.1"


def test_combinar_com_o_compartilhamento_desligado_e_recusado(app_client: TestClient, macs: Macs):
    macs.entrar("Mac A", NAVEGADOR)

    assert app_client.post("/api/versao-combinada/combinar", json={}).status_code == 409
    assert app_client.post("/api/versao-combinada/baixar-navegador").status_code == 409
    assert list(macs.pasta.iterdir()) == []


def test_baixar_guarda_a_versao_para_o_proximo_inicio(
    app_client: TestClient, macs: Macs, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    macs.entrar("Mac A", NAVEGADOR)
    macs.ligar(app_client)
    app_client.post("/api/versao-combinada/combinar", json={})
    macs.entrar("Mac B", NAVEGADOR_NOVO)
    macs.ligar(app_client)

    app_client.post("/api/versao-combinada/baixar-navegador")

    import os

    from backend.navegador_parado import desligar_atualizacao

    assert os.environ["CLOAKBROWSER_VERSION"] == NAVEGADOR
    monkeypatch.delenv("CLOAKBROWSER_VERSION")
    desligar_atualizacao()
    assert os.environ["CLOAKBROWSER_VERSION"] == NAVEGADOR
    monkeypatch.delenv("CLOAKBROWSER_VERSION")


def test_novidades_so_avisam_e_nao_baixam(
    app_client: TestClient, macs: Macs, monkeypatch: pytest.MonkeyPatch
):
    macs.entrar("Mac A", NAVEGADOR)
    monkeypatch.setattr(versao_combinada, "ultimo_navegador", lambda: NAVEGADOR_NOVO)
    monkeypatch.setattr(versao_combinada, "ultimo_manager", lambda: "1.2.0")

    novidades = app_client.get("/api/versao-combinada/novidades").json()

    assert novidades["navegador_novo"] == NAVEGADOR_NOVO
    assert novidades["manager_novo"] == "1.2.0"
    assert novidades["url_do_manager"].endswith("/releases/tag/v1.2.0")
    assert macs.baixou == []


def test_mac_num_teste_do_manager_ve_o_lancamento_como_novo(
    app_client: TestClient, macs: Macs, monkeypatch: pytest.MonkeyPatch
):
    macs.entrar("Mac A", NAVEGADOR, manager="1.1.0-teste.1")
    monkeypatch.setattr(versao_combinada, "ultimo_navegador", lambda: NAVEGADOR)
    monkeypatch.setattr(versao_combinada, "ultimo_manager", lambda: "1.1.0")

    assert app_client.get("/api/versao-combinada/novidades").json()["manager_novo"] == "1.1.0"


def test_sem_novidade_quando_ja_esta_na_ultima_ou_a_consulta_falha(
    app_client: TestClient, macs: Macs, monkeypatch: pytest.MonkeyPatch
):
    macs.entrar("Mac A", NAVEGADOR)
    monkeypatch.setattr(versao_combinada, "ultimo_navegador", lambda: NAVEGADOR)

    def fora_do_ar():
        raise OSError("sem internet")

    monkeypatch.setattr(versao_combinada, "ultimo_manager", fora_do_ar)

    assert app_client.get("/api/versao-combinada/novidades").json() == {
        "navegador_novo": None,
        "manager_novo": None,
        "url_do_manager": None,
        "navegador_atrasado": None,
    }


def test_nada_foi_apagado_do_perfil_nem_do_servidor(
    app_client: TestClient, macs: Macs, navegador, perfil: str
):
    macs.entrar("Mac A", NAVEGADOR)
    macs.ligar(app_client)
    app_client.post("/api/versao-combinada/combinar", json={})
    macs.entrar("Mac B", NAVEGADOR_NOVO)
    macs.ligar(app_client)
    pasta_do_perfil = Path(db.get_profile(perfil)["user_data_dir"])
    pasta_do_perfil.mkdir(parents=True)
    (pasta_do_perfil / "Cookies").write_bytes(b"cookies")

    assert _abrir(app_client, perfil).status_code == 400
    registro = json.loads((macs.pasta / "comum" / "versao-combinada.json").read_text())

    assert registro["navegador"] == NAVEGADOR
    assert db.get_profile(perfil) is not None
    assert (pasta_do_perfil / "Cookies").read_bytes() == b"cookies"
