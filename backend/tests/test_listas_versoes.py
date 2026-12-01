from __future__ import annotations

from pathlib import Path

import pytest
from starlette.testclient import TestClient

from backend import listas_sugestoes
from backend.tests.sftp_sobre_pasta import SftpSobrePasta
from backend.tests.test_listas_comuns import Macs, busca, listas, site

URL = "/api/aquecimento/listas/versoes"


@pytest.fixture(params=["local", "sftp"])
def macs(request, app_client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Macs:
    macs = Macs(tmp_path, monkeypatch, app_client)
    if request.param == "sftp":
        macs.sftp = SftpSobrePasta(macs.pasta)
    macs.entrar("Mac A")
    macs.ler()
    return macs


def versoes(macs: Macs) -> list[dict]:
    resposta = macs.client.get(URL)
    assert resposta.status_code == 200
    return resposta.json()["versoes"]


def voltar(macs: Macs, numero: int, versao_da_tela: int):
    return macs.client.post(f"{URL}/{numero}/voltar", json={"versao": versao_da_tela})


def linhas(versao: dict) -> list[tuple]:
    return [(m["sinal"], m["pais"], m["o_que"], m.get("texto")) for m in versao["mudancas"]]


def duas_versoes_de_macs_diferentes(macs: Macs) -> None:
    macs.entrar("Mac A")
    macs.salvar(1, listas([site("uol.com.br")], [busca("previsão amanhã", com_cidade=True)]))
    macs.entrar("Mac B")
    macs.salvar(2, listas([site("uol.com.br"), site("g1.globo.com")], br={"sites": [site("folha.uol.com.br")], "buscas": []}))


def test_lista_da_mais_nova_para_a_mais_velha_com_numero_mac_e_a_atual_marcada(macs: Macs):
    duas_versoes_de_macs_diferentes(macs)

    achadas = versoes(macs)

    assert [v["versao"] for v in achadas] == [3, 2, 1]
    assert [v["mac"] for v in achadas] == ["Mac B", "Mac A", "Mac A"]
    assert [v["atual"] for v in achadas] == [True, False, False]
    assert all(v["quando"] for v in achadas)
    assert [v["primeira"] for v in achadas] == [False, False, True]


def test_cada_versao_diz_o_que_mudou_em_relacao_a_anterior(macs: Macs):
    duas_versoes_de_macs_diferentes(macs)

    v3, v2, v1 = versoes(macs)

    assert linhas(v3) == [
        ("+", "geral", "site", "g1.globo.com"),
        ("-", "geral", "busca", "previsão amanhã"),
        ("+", "br", "lista", None),
        ("+", "br", "site", "folha.uol.com.br"),
    ]
    assert ("+", "geral", "site", "uol.com.br") in linhas(v2)
    assert ("+", "geral", "busca", "previsão amanhã") in linhas(v2)
    assert v1["mudancas"] == []
    com_cidade = next(m for m in v2["mudancas"] if m["texto"] == "previsão amanhã")
    assert com_cidade["com_cidade"] is True
    assert com_cidade["tipo"] == "clima e mapas"


def test_tirar_um_item_ou_um_pais_aparece_com_menos(macs: Macs):
    macs.salvar(1, listas([site("a.com"), site("b.com")], br={"sites": [site("g1.globo.com")], "buscas": []}))
    macs.salvar(2, listas([site("a.com")]))

    mais_nova = versoes(macs)[0]

    assert linhas(mais_nova) == [("-", "geral", "site", "b.com"), ("-", "br", "lista", None)]


def test_voltar_a_uma_versao_grava_uma_versao_nova_igual_e_nao_apaga_nenhuma(macs: Macs):
    duas_versoes_de_macs_diferentes(macs)
    arquivos = macs.pasta / "comum" / "aquecimento"
    guardadas = {n: (arquivos / n / "lista.json").read_bytes() for n in macs.nomes_no_servidor()}
    versao_2 = listas([site("uol.com.br")], [busca("previsão amanhã", com_cidade=True)])
    assert versoes(macs)[1]["versao"] == 2

    resposta = voltar(macs, 2, 3)

    assert resposta.status_code == 200
    nova = resposta.json()
    assert nova["versao"] == 4
    assert nova["listas"] == versao_2
    assert nova["mac"] == "Mac B"
    assert macs.nomes_no_servidor() == ["v000001", "v000002", "v000003", "v000004"]
    assert macs.ler()["listas"] == versao_2
    achadas = versoes(macs)
    assert [v["versao"] for v in achadas] == [4, 3, 2, 1]
    assert [v["atual"] for v in achadas] == [True, False, False, False]
    assert all((arquivos / n / "lista.json").read_bytes() == texto for n, texto in guardadas.items())


def test_voltar_a_primeira_traz_as_sugestoes_de_volta_e_a_versao_que_sai_continua_guardada(macs: Macs):
    duas_versoes_de_macs_diferentes(macs)
    voltar(macs, 1, 3)
    macs.entrar("Mac A")

    vista = macs.ler()
    assert vista["versao"] == 4
    assert vista["listas"] == listas_sugestoes.sugestoes()
    assert ("+", "geral", "site", "g1.globo.com") in linhas(versoes(macs)[1])


def test_voltar_a_atual_e_recusado_sem_gravar_nada(macs: Macs):
    macs.salvar(1, listas([site("uol.com.br")]))

    recusa = voltar(macs, 2, 2)

    assert recusa.status_code == 400
    assert "já é a versão atual" in recusa.json()["detail"]
    assert macs.nomes_no_servidor() == ["v000001", "v000002"]


def test_voltar_a_uma_versao_que_nao_existe_e_recusado(macs: Macs):
    recusa = voltar(macs, 9, 1)

    assert recusa.status_code == 404
    assert macs.nomes_no_servidor() == ["v000001"]


def test_voltar_com_o_painel_velho_e_recusado_porque_o_outro_mac_salvou_antes(macs: Macs):
    macs.salvar(1, listas([site("a.com")]))
    macs.entrar("Mac B")
    macs.salvar(2, listas([site("b.com")]))
    macs.entrar("Mac A")

    recusa = voltar(macs, 1, 2)

    assert recusa.status_code == 409
    assert "Mac B mudou as listas às" in recusa.json()["detail"]
    assert macs.nomes_no_servidor() == ["v000001", "v000002", "v000003"]
    assert macs.ler()["listas"] == listas([site("b.com")])


def test_versao_estragada_fica_de_fora_da_lista_mas_nada_e_apagado(macs: Macs):
    macs.salvar(1, listas([site("a.com")]))
    macs.salvar(2, listas([site("a.com"), site("b.com")]))
    (macs.pasta / "comum" / "aquecimento" / "v000002" / "lista.json").write_text("{ estragado")

    achadas = versoes(macs)

    assert [v["versao"] for v in achadas] == [3, 1]
    assert ("+", "geral", "site", "b.com") in linhas(achadas[0])
    assert macs.nomes_no_servidor() == ["v000001", "v000002", "v000003"]


def test_sem_servidor_nao_mostra_nem_volta_e_diz_o_porque(macs: Macs):
    macs.salvar(1, listas([site("a.com")]))
    macs.servidor_no_ar = False

    lista = macs.client.get(URL)
    volta = voltar(macs, 1, 2)

    assert lista.status_code == 502
    assert "Não consegui falar com o servidor" in lista.json()["detail"]
    assert volta.status_code == 502
    assert "as listas não foram salvas" in volta.json()["detail"]
    macs.servidor_no_ar = True
    assert macs.nomes_no_servidor() == ["v000001", "v000002"]


def test_com_o_compartilhamento_desligado_nao_fala_com_o_servidor(macs: Macs):
    macs.entrar("Mac C", ligado=False)

    lista = macs.client.get(URL)
    volta = voltar(macs, 1, 1)

    assert lista.status_code == 409
    assert "desligado neste Mac" in lista.json()["detail"]
    assert volta.status_code == 409
    assert macs.nomes_no_servidor() == ["v000001"]
