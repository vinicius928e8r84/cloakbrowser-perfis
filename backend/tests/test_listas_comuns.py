from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest
from starlette.testclient import TestClient

from backend import listas_sugestoes, mac_settings, servidor_config, servidor_routes, settings_store
from backend.pasta_servidor import PastaServidor
from backend.servidor_transporte import ErroDeTransporte, TransporteLocal, TransporteSftp
from backend.tests.sftp_sobre_pasta import SftpSobrePasta

CRIAR_PASTA_DE_VERDADE = servidor_routes.criar_pasta_servidor
URL = "/api/aquecimento/listas"
NAO_SALVOU = (
    "Não consegui falar com o servidor, então as listas não foram salvas. "
    "Suas mudanças continuam na tela; confira se a rede privada está ligada e tente de novo."
)


class TransporteQuebrado:
    def __getattr__(self, _nome):
        def falha(*_args, **_kwargs):
            raise ErroDeTransporte("sem rede")

        return falha


class Macs:
    def __init__(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, client: TestClient):
        self.tmp_path = tmp_path
        self.monkeypatch = monkeypatch
        self.client = client
        self.pasta = tmp_path / "pasta-do-servidor"
        self.pasta.mkdir()
        self.servidor_no_ar = True
        self.sftp: SftpSobrePasta | None = None
        monkeypatch.setattr(servidor_routes, "criar_pasta_servidor", self._pasta_do_servidor)

    def _pasta_do_servidor(self) -> PastaServidor:
        if not self.servidor_no_ar:
            transporte = TransporteQuebrado()
        elif self.sftp:
            transporte = TransporteSftp("servidor-de-teste", "conta-de-teste", self.tmp_path / "kh", executar=self.sftp)
        else:
            transporte = TransporteLocal(self.pasta)
        return PastaServidor(transporte, None)

    def entrar(self, nome: str, ligado: bool = True) -> Macs:
        mp = self.monkeypatch
        mp.setattr(settings_store, "_settings_path", lambda: self.tmp_path / f"settings-{nome}.json")
        mp.setattr(mac_settings, "default_mac_name", lambda: nome)
        dados = self.tmp_path / f"dados-{nome}" / "servidor"
        mp.setattr(servidor_config, "pasta_do_servidor", lambda: dados)
        self.client.put("/api/compartilhamento", json={"ligado": ligado})
        return self

    def ler(self) -> dict:
        resposta = self.client.get(URL)
        assert resposta.status_code == 200
        return resposta.json()

    def salvar(self, versao: int, listas: dict):
        return self.client.put(URL, json={"versao": versao, "listas": listas})

    def nomes_no_servidor(self) -> list[str]:
        return sorted(p.name for p in (self.pasta / "comum" / "aquecimento").iterdir())


@pytest.fixture()
def macs(app_client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    return Macs(tmp_path, monkeypatch, app_client)


def site(texto: str, tipo: str = "notícias") -> dict:
    return {"texto": texto, "tipo": tipo}


def busca(texto: str, tipo: str = "clima e mapas", com_cidade: bool = False) -> dict:
    return {"texto": texto, "tipo": tipo, "com_cidade": com_cidade}


def listas(sites: list[dict], buscas: list[dict] | None = None, **paises: dict) -> dict:
    return {"geral": {"sites": sites, "buscas": buscas or []}, **paises}


def test_o_primeiro_mac_grava_as_sugestoes_do_manager_como_primeira_versao(macs: Macs):
    macs.entrar("Mac A")
    primeira = macs.ler()

    assert primeira["estado"] == "ok"
    assert primeira["somente_leitura"] is False
    assert primeira["versao"] == 1
    assert primeira["mac"] == "Mac A"
    assert primeira["listas"] == listas_sugestoes.sugestoes()

    macs.entrar("Mac B")
    segunda = macs.ler()
    assert segunda["versao"] == 1
    assert segunda["mac"] == "Mac A"
    assert macs.nomes_no_servidor() == ["v000001"]


def test_um_mac_salva_e_o_outro_ve_na_conferencia_seguinte(macs: Macs):
    macs.entrar("Mac A")
    aberta = macs.ler()
    novas = listas(
        [site("uol.com.br")],
        [busca("previsão do tempo amanhã", com_cidade=True)],
        br={"sites": [site("g1.globo.com")], "buscas": []},
    )

    salvou = macs.salvar(aberta["versao"], novas)

    assert salvou.status_code == 200
    assert salvou.json()["versao"] == 2
    assert salvou.json()["mac"] == "Mac A"
    macs.entrar("Mac B")
    vista = macs.ler()
    assert vista["versao"] == 2
    assert vista["mac"] == "Mac A"
    assert vista["listas"] == novas
    assert vista["somente_leitura"] is False


def test_o_outro_mac_salvando_por_cima_de_uma_tela_velha_e_recusado_sem_perder_nada(macs: Macs):
    macs.entrar("Mac A")
    macs.ler()
    macs.entrar("Mac B")
    tela_do_b = macs.ler()
    macs.entrar("Mac A")
    do_a = listas([site("uol.com.br")])
    assert macs.salvar(1, do_a).status_code == 200

    macs.entrar("Mac B")
    recusa = macs.salvar(tela_do_b["versao"], listas([site("bbc.com/news")]))

    assert recusa.status_code == 409
    assert "Mac A mudou as listas às" in recusa.json()["detail"]
    assert "Suas mudanças continuam aqui embaixo" in recusa.json()["detail"]
    assert macs.ler()["listas"] == do_a
    assert macs.nomes_no_servidor() == ["v000001", "v000002"]


def test_depois_de_recarregar_o_outro_mac_consegue_salvar(macs: Macs):
    macs.entrar("Mac A")
    macs.ler()
    macs.entrar("Mac B")
    macs.ler()
    macs.entrar("Mac A")
    macs.salvar(1, listas([site("uol.com.br")]))
    macs.entrar("Mac B")
    assert macs.salvar(1, listas([site("bbc.com/news")])).status_code == 409

    recarregada = macs.ler()
    salvou = macs.salvar(recarregada["versao"], listas([site("uol.com.br"), site("bbc.com/news")]))

    assert salvou.status_code == 200
    assert salvou.json()["versao"] == 3
    assert macs.nomes_no_servidor() == ["v000001", "v000002", "v000003"]


def test_cada_salvar_vira_uma_versao_guardada_e_nenhuma_some(macs: Macs):
    macs.entrar("Mac A")
    macs.ler()
    for numero, texto in enumerate(["a.com", "b.com", "c.com"], start=1):
        assert macs.salvar(numero, listas([site(texto)])).status_code == 200

    assert macs.nomes_no_servidor() == ["v000001", "v000002", "v000003", "v000004"]
    for nome in macs.nomes_no_servidor():
        assert (macs.pasta / "comum" / "aquecimento" / nome / "lista.json").is_file()


def test_sem_servidor_mostra_a_ultima_copia_so_para_ler_e_recusa_salvar(macs: Macs):
    macs.entrar("Mac A")
    macs.ler()
    macs.salvar(1, listas([site("uol.com.br")]))
    macs.servidor_no_ar = False

    vista = macs.ler()

    assert vista["estado"] == "sem_servidor"
    assert vista["somente_leitura"] is True
    assert vista["versao"] == 2
    assert vista["listas"] == listas([site("uol.com.br")])
    assert vista["copiada_em"]
    assert "só para ler" in vista["mensagem"]
    recusa = macs.salvar(2, listas([site("outro.com")]))
    assert recusa.status_code == 502
    assert recusa.json()["detail"] == NAO_SALVOU
    macs.servidor_no_ar = True
    assert macs.ler()["listas"] == listas([site("uol.com.br")])
    assert macs.nomes_no_servidor() == ["v000001", "v000002"]


def test_sem_servidor_e_sem_copia_a_tela_fica_vazia_e_so_para_ler(macs: Macs):
    macs.entrar("Mac A")
    macs.servidor_no_ar = False

    vista = macs.ler()

    assert vista["estado"] == "sem_servidor"
    assert vista["somente_leitura"] is True
    assert vista["listas"] is None


def test_servidor_nao_configurado_conta_como_sem_servidor(macs: Macs, monkeypatch: pytest.MonkeyPatch):
    macs.entrar("Mac A")
    monkeypatch.setattr(servidor_routes, "criar_pasta_servidor", CRIAR_PASTA_DE_VERDADE)

    vista = macs.ler()

    assert vista["estado"] == "sem_servidor"
    assert vista["somente_leitura"] is True
    assert "Configurações › Software › Compartilhamento" in vista["mensagem"]


def test_com_o_compartilhamento_desligado_nao_fala_com_o_servidor(
    macs: Macs, monkeypatch: pytest.MonkeyPatch
):
    macs.entrar("Mac A", ligado=False)
    visto = MagicMock(side_effect=AssertionError("não devia falar com o servidor"))
    monkeypatch.setattr(servidor_routes, "criar_pasta_servidor", visto)

    vista = macs.ler()
    recusa = macs.salvar(1, listas([site("uol.com.br")]))

    assert vista["estado"] == "desligado"
    assert vista["somente_leitura"] is True
    assert recusa.status_code == 409
    visto.assert_not_called()


@pytest.mark.parametrize(
    "ruim",
    [
        {"br": {"sites": [], "buscas": []}},
        listas([{"texto": "uol.com.br", "tipo": "inventado"}]),
        listas([{"texto": "  ", "tipo": "notícias"}]),
        listas([site("uol.com.br"), site("UOL.com.br")]),
        listas([site("uol.com.br")], zz9={"sites": [], "buscas": []}),
    ],
)
def test_listas_invalidas_sao_recusadas_e_nada_e_gravado(macs: Macs, ruim: dict):
    macs.entrar("Mac A")
    macs.ler()

    recusa = macs.salvar(1, ruim)

    assert recusa.status_code == 400
    assert macs.nomes_no_servidor() == ["v000001"]


def test_pais_novo_vazio_e_tirar_a_lista_do_pais_gravam_versoes_novas(macs: Macs):
    macs.entrar("Mac A")
    macs.ler()
    com_italia = listas([site("uol.com.br")], it={"sites": [], "buscas": []})
    assert macs.salvar(1, com_italia).status_code == 200
    assert macs.ler()["listas"]["it"] == {"sites": [], "buscas": []}

    assert macs.salvar(2, listas([site("uol.com.br")])).status_code == 200

    assert "it" not in macs.ler()["listas"]
    assert macs.nomes_no_servidor() == ["v000001", "v000002", "v000003"]
