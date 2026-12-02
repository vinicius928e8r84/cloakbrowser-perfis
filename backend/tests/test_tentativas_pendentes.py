from __future__ import annotations

import json
import threading

import pytest

from backend import aquecimento_cronograma, aquecimento_tentativas, lote
from backend.pasta_servidor import PastaServidor
from backend.tests import test_aquecimento as base
from backend.tests.test_aquecimento import SITES, Ambiente
from backend.tests.test_cronograma import PRIMEIRO_DIA, conferir, dia
from backend.tests.test_cronograma_dois_macs import conferir_com_o_primeiro_preso, tres_perfis
from backend.tests.test_lote import LOTE, esperar_fim

ambiente = base.ambiente


@pytest.fixture(autouse=True)
def cronograma_limpo(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(lote, "_lote", None)
    monkeypatch.setattr(lote, "_notificar", lambda texto: None)
    monkeypatch.setattr(aquecimento_cronograma, "_do_servidor", {})


class ServidorDeMentira:
    def __init__(self, amb: Ambiente, modo: str, prender_a_partir_do: int = 0):
        self.modo = modo
        self.prender_a_partir_do = prender_a_partir_do
        self.envios: list[list[str]] = []
        self.chegou = threading.Event()
        self.solto = threading.Event()
        original = PastaServidor.gravar_registros

        def gravar(pasta, registros):
            self.envios.append(sorted(registros))
            if self.prender_a_partir_do and len(self.envios) >= self.prender_a_partir_do:
                self.modo = "preso"
            if self.modo == "fora":
                raise OSError("servidor fora do ar")
            if self.modo == "preso":
                self.chegou.set()
                self.solto.wait(5)
                raise OSError("o Manager fechou antes de terminar")
            original(pasta, registros)

        amb.mp.setattr(PastaServidor, "gravar_registros", gravar)


def nome(perfil: str) -> str:
    return f"{aquecimento_tentativas.PASTA_NO_SERVIDOR}/{perfil}.json"


def parar_agora_com_tres(amb: Ambiente) -> list[str]:
    amb.preparar("Mac A", SITES)
    ids = tres_perfis(amb)
    portao, _ = conferir_com_o_primeiro_preso(amb)
    amb.client.post(f"{LOTE}/parar-agora")
    portao.aberto.set()
    return ids


def test_depois_de_parar_agora_os_que_faltavam_vao_ao_servidor_num_envio_so(ambiente: Ambiente):
    servidor = ServidorDeMentira(ambiente, "ok")
    ids = parar_agora_com_tres(ambiente)
    esperar_fim(ambiente)

    assert len(servidor.envios) == 3 and servidor.envios[-1] == sorted(nome(i) for i in ids[1:])
    pasta = PastaServidor(ambiente.macs.transporte, None)
    for perfil in ids:
        assert json.loads(pasta.ler_registro(nome(perfil))) == {"dia": PRIMEIRO_DIA.isoformat()}
    assert aquecimento_tentativas.pendentes() == {}


def test_servidor_fora_do_ar_depois_de_parar_agora_so_tenta_uma_vez_pelos_que_faltavam_e_nada_se_perde(ambiente: Ambiente):
    servidor = ServidorDeMentira(ambiente, "fora")
    ids = parar_agora_com_tres(ambiente)
    fim = esperar_fim(ambiente)

    assert len(servidor.envios) == 3 and servidor.envios[-1] == sorted(nome(i) for i in ids)
    assert [i["estado"] for i in fim["itens"]] == ["nao_contou", "pausado", "pausado"]
    assert set(aquecimento_tentativas.pendentes()) == set(ids)
    for perfil in ids:
        assert aquecimento_cronograma.motivo_para_nao_aquecer(perfil) == aquecimento_cronograma.JA_TENTOU

    servidor.modo = "ok"
    assert conferir(ambiente) == []

    pasta = PastaServidor(ambiente.macs.transporte, None)
    assert all(pasta.ler_registro(nome(perfil)) is not None for perfil in ids)
    assert aquecimento_tentativas.pendentes() == {}


def test_fechar_o_manager_com_o_envio_no_meio_deixa_o_que_faltou_para_a_proxima_abertura(ambiente: Ambiente):
    ambiente.mp.setattr(lote, "ENCERRAR_EM", 0.3)
    servidor = ServidorDeMentira(ambiente, "ok", prender_a_partir_do=2)
    ids = parar_agora_com_tres(ambiente)
    assert servidor.chegou.wait(5)
    try:
        ambiente.client.portal.start_task_soon(lote.fechar).result(timeout=3)
    finally:
        servidor.solto.set()

    assert len(servidor.envios) == 2
    servidor.prender_a_partir_do = 0
    assert set(aquecimento_tentativas.pendentes()) == set(ids)
    for perfil in ids:
        assert aquecimento_cronograma.motivo_para_nao_aquecer(perfil) == aquecimento_cronograma.JA_TENTOU
    servidor.modo = "ok"
    assert conferir(ambiente) == []

    pasta = PastaServidor(ambiente.macs.transporte, None)
    assert all(pasta.ler_registro(nome(perfil)) is not None for perfil in ids)
    assert aquecimento_tentativas.pendentes() == {}


def test_o_pendente_de_ontem_nao_vai_ao_servidor_e_sai_do_arquivo_no_proximo_registro(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    servidor = ServidorDeMentira(ambiente, "fora")
    velho, novo = "00000000-0000-0000-0000-000000000009", "00000000-0000-0000-0000-000000000008"
    aquecimento_tentativas.registrar(velho)
    dia(ambiente, 1)
    servidor.modo = "ok"
    aquecimento_tentativas.enviar_pendentes()
    aquecimento_tentativas.registrar(novo)

    assert servidor.envios == [] and set(aquecimento_tentativas.pendentes()) == {novo}
