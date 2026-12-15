from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from scripts.impressao import comparar, inventario
from scripts.impressao.servidor import ColetorLocal

BRUTO = {
    "tela": {"valor": {"width": 1920, "devicePixelRatio": 2}},
    "canvas": {"valor": {"imagem": "aa", "pixels": "bb"}},
    "janela": {"valor": {"innerWidth": 800}},
    "webrtc": {"valor": {"candidatos": ["udp mdns"]}, "detalhe": {"enderecos": ["abc.local"]}},
}
CABECALHOS = {"ordem": ["user-agent"], "valores": {"user-agent": "X"}}


def _inventario(rotulo: str, **trocas) -> dict:
    bruto = {**BRUTO, **trocas}
    return inventario.montar(bruto, CABECALHOS, rotulo, "2026-12-09T00:00:00+00:00")


def test_hash_nao_depende_da_ordem_das_chaves():
    assert inventario.hash_de({"a": 1, "b": [1, 2]}) == inventario.hash_de({"b": [1, 2], "a": 1})
    assert inventario.hash_de({"a": 1}) != inventario.hash_de({"a": 2})


def test_cada_item_tem_o_seu_hash_e_o_detalhe_nao_entra_no_hash():
    a = _inventario("a")
    b = _inventario("b", webrtc={"valor": {"candidatos": ["udp mdns"]}, "detalhe": {"enderecos": ["outro.local"]}})
    assert set(a["itens"]) == {"tela", "canvas", "janela", "webrtc", "cabecalhos"}
    assert a["itens"]["webrtc"]["hash"] == b["itens"]["webrtc"]["hash"]
    assert a["itens"]["webrtc"]["detalhe"] != b["itens"]["webrtc"]["detalhe"]
    assert a["hash_geral"] == b["hash_geral"]


def test_cabecalhos_ignoram_o_que_e_da_conexao_local_e_guardam_a_ordem():
    pares = [("Host", "127.0.0.1:1"), ("User-Agent", "X"), ("Accept-Language", "pt-BR"), ("Cookie", "a=1"),
             ("Sec-CH-UA", "v"), ("X-Qualquer", "1")]
    visto = inventario.cabecalhos_do_site(pares)
    assert visto["ordem"] == ["user-agent", "accept-language", "sec-ch-ua", "x-qualquer"]
    assert visto["valores"] == {"user-agent": "X", "accept-language": "pt-BR", "sec-ch-ua": "v"}


def test_dois_inventarios_iguais_dao_diff_zerado():
    comparacao = inventario.comparar(_inventario("mac1"), _inventario("mac2"))
    assert inventario.zerado(comparacao)
    assert all(linha["igual"] for linha in comparacao)


def test_item_que_muda_reprova_e_mostra_a_chave_que_mudou():
    mudou = _inventario("mac2", tela={"valor": {"width": 1920, "devicePixelRatio": 1}})
    comparacao = inventario.comparar(_inventario("mac1"), mudou)
    assert not inventario.zerado(comparacao)
    tela = next(linha for linha in comparacao if linha["item"] == "tela")
    assert tela["diferencas"] == [("devicePixelRatio", 2, 1)]
    assert [linha["item"] for linha in comparacao if not linha["igual"]] == ["tela"]


def test_item_informativo_aparece_mas_nao_reprova():
    outra_janela = _inventario("mac2", janela={"valor": {"innerWidth": 1200}})
    comparacao = inventario.comparar(_inventario("mac1"), outra_janela)
    assert inventario.zerado(comparacao)
    assert next(linha for linha in comparacao if linha["item"] == "janela")["igual"] is False
    assert _inventario("mac1")["hash_geral"] == outra_janela["hash_geral"]


def test_item_que_falta_de_um_lado_reprova():
    sem_canvas = {k: v for k, v in BRUTO.items() if k != "canvas"}
    b = inventario.montar(sem_canvas, CABECALHOS, "b", "2026-12-09T00:00:00+00:00")
    comparacao = inventario.comparar(_inventario("a"), b)
    assert not inventario.zerado(comparacao)
    canvas = next(linha for linha in comparacao if linha["item"] == "canvas")
    assert canvas["igual"] is False
    assert canvas["diferencas"]


def test_comando_comparar_sai_com_0_ou_1_e_diz_o_item(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    a, b, c = (tmp_path / n for n in ("a.json", "b.json", "c.json"))
    a.write_text(json.dumps(_inventario("mac1")))
    b.write_text(json.dumps(_inventario("mac2")))
    c.write_text(json.dumps(_inventario("mac3", canvas={"valor": {"imagem": "zz", "pixels": "bb"}})))

    assert comparar.main([str(a), str(b)]) == 0
    assert "DIFF ZERADO" in capsys.readouterr().out
    assert comparar.main([str(a), str(c)]) == 1
    saida = capsys.readouterr().out
    assert "DIFERE em: canvas" in saida
    assert "imagem: A=aa  B=zz" in saida


@pytest.fixture()
def servidor():
    coletor = ColetorLocal("teste")
    threading.Thread(target=coletor.serve_forever, daemon=True).start()
    yield coletor
    coletor.shutdown()
    coletor.server_close()


def _enviar(url: str, corpo: bytes, caminho: str = "resultado") -> urllib.request.addinfourl:
    return urllib.request.urlopen(urllib.request.Request(url + caminho, data=corpo, method="POST"), timeout=5)


def test_servidor_so_escuta_no_proprio_computador(servidor: ColetorLocal):
    assert servidor.server_address[0] == "127.0.0.1"


def test_servidor_guarda_cabecalhos_da_pagina_e_monta_o_inventario(servidor: ColetorLocal):
    pedido = urllib.request.Request(servidor.url, headers={"Accept-Language": "pt-BR", "User-Agent": "Teste/1"})
    assert b"coletor.js" in urllib.request.urlopen(pedido, timeout=5).read()
    assert urllib.request.urlopen(servidor.url + "coletor.js", timeout=5).status == 200

    resposta = json.load(_enviar(servidor.url, json.dumps(BRUTO).encode()))

    vistos = resposta["itens"]["cabecalhos"]["valor"]["valores"]
    assert vistos["user-agent"] == "Teste/1"
    assert vistos["accept-language"] == "pt-BR"
    assert resposta["rotulo"] == "teste"
    assert servidor.esperar(1) == resposta


def test_servidor_recusa_corpo_ruim_e_caminho_desconhecido(servidor: ColetorLocal):
    with pytest.raises(urllib.error.HTTPError) as erro:
        _enviar(servidor.url, b"{nao e json")
    assert erro.value.code == 400
    with pytest.raises(urllib.error.HTTPError) as erro:
        _enviar(servidor.url, b"{}", "outro")
    assert erro.value.code == 400
    with pytest.raises(urllib.error.HTTPError) as erro:
        urllib.request.urlopen(servidor.url + "arquivo-qualquer", timeout=5)
    assert erro.value.code == 404
    assert servidor.esperar(0.1) is None
