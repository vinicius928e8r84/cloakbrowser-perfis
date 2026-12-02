from __future__ import annotations

import json
import time

import pytest

from backend import aquecimento_cronograma, aquecimento_marca, aquecimento_tentativas, lote
from backend import database as db
from backend.pasta_servidor import PastaServidor
from backend.tests import test_aquecimento as base
from backend.tests.test_aquecimento import PERFIL, SITES, Ambiente
from backend.tests.test_cronograma import PRIMEIRO_DIA, conferir, conferir_e_esperar, definir, dia, trocar_de_mac
from backend.tests.test_lote import LOTE, Portao, esperar_estado, esperar_fim, ler, outro_mac_pega, por_perfil

ambiente = base.ambiente


@pytest.fixture(autouse=True)
def cronograma_limpo(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(lote, "_lote", None)
    monkeypatch.setattr(lote, "_notificar", lambda texto: None)
    monkeypatch.setattr(aquecimento_cronograma, "_do_servidor", {})


def deixar_sem_contar(amb: Ambiente) -> None:
    amb.mp.setattr(base.aquecimento_sorteio, "MENOS_SITES", 6)
    amb.mp.setattr(base.aquecimento_sorteio, "MAIS_SITES", 6)
    amb.fora_do_ar = {"a.com", "b.com", "c.com", "d.com"}


def tres_perfis(amb: Ambiente) -> list[str]:
    outros = [PERFIL.replace("5555", f"000{n}") for n in (2, 3)]
    for n, perfil in enumerate(outros, start=2):
        db.create_profile(f"Loja {n}", 100 + n, profile_id=perfil)
    for perfil in outros:
        aquecimento_cronograma.gravar(perfil, "manter")
    assert definir(amb, "manter").status_code == 200
    return [perfil["id"] for perfil in db.list_profiles()]


def conferir_com_o_primeiro_preso(amb: Ambiente) -> tuple[Portao, list[str]]:
    portao = Portao(amb)
    escolhidos = conferir(amb)
    esperar_estado(amb, lambda e: e["atual"] is not None and portao.preso())
    return portao, escolhidos


def test_tentativa_que_nao_contou_no_mac_a_nao_repete_no_mac_b_no_mesmo_dia_e_repete_no_dia_seguinte(ambiente: Ambiente):
    deixar_sem_contar(ambiente)
    ambiente.preparar("Mac A", ["a.com", "b.com", "c.com", "d.com", "e.com", "f.com"])
    definir(ambiente, "manter")
    escolhidos, fim = conferir_e_esperar(ambiente)
    assert escolhidos == [PERFIL] and fim["itens"][0]["estado"] == "nao_contou"
    trocar_de_mac(ambiente, "Mac B")

    assert aquecimento_tentativas.dia_daqui(PERFIL) is None
    assert aquecimento_cronograma.motivo_para_nao_aquecer(PERFIL) == aquecimento_cronograma.JA_TENTOU
    assert conferir(ambiente) == []
    assert len(ambiente.opcoes) == 1
    dia(ambiente, 1)
    ambiente.fora_do_ar = set()
    escolhidos, fim = conferir_e_esperar(ambiente)

    assert escolhidos == [PERFIL] and fim["itens"][0]["estado"] == "contou"
    assert len(ambiente.opcoes) == 2


def test_o_mac_b_que_ja_olhou_o_servidor_antes_da_tentativa_confere_de_novo_antes_de_abrir(ambiente: Ambiente):
    deixar_sem_contar(ambiente)
    ambiente.preparar("Mac A", ["a.com", "b.com", "c.com", "d.com", "e.com", "f.com"])
    definir(ambiente, "manter")
    trocar_de_mac(ambiente, "Mac B")
    assert aquecimento_cronograma.motivo_para_nao_aquecer(PERFIL) is None
    trocar_de_mac(ambiente, "Mac A")
    conferir_e_esperar(ambiente)
    trocar_de_mac(ambiente, "Mac B")
    aquecimento_cronograma._do_servidor[PERFIL] = (10**12, {"tipo": "manter", "dias": [], "tentativa": None})

    assert conferir(ambiente) == [PERFIL]
    fim = esperar_fim(ambiente)

    assert fim["itens"][0]["estado"] == "pulado" and fim["itens"][0]["mensagem"] == aquecimento_cronograma.JA_TENTOU
    assert len(ambiente.opcoes) == 1


def test_a_tentativa_vai_para_a_pasta_comum_do_servidor_so_com_o_dia(ambiente: Ambiente):
    deixar_sem_contar(ambiente)
    ambiente.preparar("Mac A", ["a.com", "b.com", "c.com", "d.com", "e.com", "f.com"])
    definir(ambiente, "manter")
    conferir_e_esperar(ambiente)

    bruto = PastaServidor(ambiente.macs.transporte, None).ler_registro(f"{aquecimento_tentativas.PASTA_NO_SERVIDOR}/{PERFIL}.json")

    assert json.loads(bruto) == {"dia": PRIMEIRO_DIA.isoformat()}


def test_sem_o_servidor_ligado_a_tentativa_fica_so_neste_mac_e_nada_vai_para_a_pasta_comum(ambiente: Ambiente):
    deixar_sem_contar(ambiente)
    ambiente.preparar("Mac A", ["a.com", "b.com", "c.com", "d.com", "e.com", "f.com"])
    ambiente.macs.entrar("Mac A", ligado=False)
    aquecimento_cronograma.gravar(PERFIL, "manter")
    conferir_e_esperar(ambiente)

    assert aquecimento_cronograma.motivo_para_nao_aquecer(PERFIL) == aquecimento_cronograma.JA_TENTOU
    assert PastaServidor(ambiente.macs.transporte, None).ler_registro(f"{aquecimento_tentativas.PASTA_NO_SERVIDOR}/{PERFIL}.json") is None


def test_servidor_fora_do_ar_na_hora_de_gravar_nao_derruba_o_lote_e_o_mac_ainda_nao_repete(ambiente: Ambiente):
    deixar_sem_contar(ambiente)
    ambiente.preparar("Mac A", ["a.com", "b.com", "c.com", "d.com", "e.com", "f.com"])
    definir(ambiente, "manter")

    def cair(self, nome, dados):
        raise OSError("servidor fora do ar")

    ambiente.mp.setattr(PastaServidor, "gravar_registro", cair)
    escolhidos, fim = conferir_e_esperar(ambiente)

    assert escolhidos == [PERFIL] and fim["itens"][0]["estado"] == "nao_contou"
    assert aquecimento_cronograma.motivo_para_nao_aquecer(PERFIL) == aquecimento_cronograma.JA_TENTOU


def test_depois_de_parar_agora_os_que_faltavam_nao_entram_de_novo_no_dia_nem_no_outro_mac_e_voltam_no_dia_seguinte(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    ids = tres_perfis(ambiente)
    portao, escolhidos = conferir_com_o_primeiro_preso(ambiente)
    assert escolhidos == ids and ids[-1] == PERFIL
    ambiente.client.post(f"{LOTE}/parar-agora")
    portao.aberto.set()
    fim = esperar_fim(ambiente)

    estados = por_perfil(fim)
    assert estados[ids[0]]["estado"] == "nao_contou"
    assert [estados[i]["estado"] for i in ids[1:]] == ["pausado", "pausado"]
    assert conferir(ambiente) == []
    for perfil in ids:
        assert aquecimento_cronograma.motivo_para_nao_aquecer(perfil) == aquecimento_cronograma.JA_TENTOU
    trocar_de_mac(ambiente, "Mac B")
    assert aquecimento_cronograma.motivo_para_nao_aquecer(PERFIL) == aquecimento_cronograma.JA_TENTOU
    assert conferir(ambiente) == []
    assert len(ambiente.opcoes) == 1
    trocar_de_mac(ambiente, "Mac A")
    dia(ambiente, 1)
    escolhidos, fim = conferir_e_esperar(ambiente)

    assert escolhidos == ids and [i["estado"] for i in fim["itens"]] == ["contou"] * 3
    assert aquecimento_marca.marca(ids[1])["dias"] == 1


def test_parar_agora_num_lote_a_mao_tambem_tira_os_que_faltavam_do_dia(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    ids = tres_perfis(ambiente)
    portao = Portao(ambiente)
    ambiente.client.post(LOTE, json={"perfis": ids})
    esperar_estado(ambiente, lambda e: e["atual"] is not None and portao.preso())
    ambiente.client.post(f"{LOTE}/parar-agora")
    portao.aberto.set()
    esperar_fim(ambiente)

    assert conferir(ambiente) == []


def test_parar_agora_tambem_tira_do_dia_quem_ia_ser_tentado_de_novo_porque_estava_com_o_outro_usuario(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    ids = tres_perfis(ambiente)
    outro_mac_pega(ambiente, ids[0])
    portao = Portao(ambiente)
    conferir(ambiente)
    esperar_estado(ambiente, lambda e: e["atual"] is not None and portao.preso())
    assert por_perfil(ler(ambiente))[ids[0]]["estado"] == "pulado"
    ambiente.client.post(f"{LOTE}/parar-agora")
    portao.aberto.set()
    fim = esperar_fim(ambiente)

    estados = por_perfil(fim)
    assert [estados[i]["estado"] for i in ids] == ["pulado", "nao_contou", "pausado"]
    for perfil in ids:
        assert aquecimento_cronograma.motivo_para_nao_aquecer(perfil) == aquecimento_cronograma.JA_TENTOU


def test_fechar_o_manager_no_meio_nao_tira_os_que_faltavam_do_dia(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    ids = tres_perfis(ambiente)
    portao, _ = conferir_com_o_primeiro_preso(ambiente)
    portao.aberto.set()
    ambiente.client.portal.call(lote.fechar)

    fim = ler(ambiente)
    assert [i["estado"] for i in fim["itens"][1:]] == ["pausado", "pausado"]
    assert aquecimento_cronograma.motivo_para_nao_aquecer(ids[1]) is None
    assert aquecimento_cronograma.motivo_para_nao_aquecer(ids[2]) is None


def test_parar_depois_deste_nao_muda_o_que_o_cronograma_faz_com_os_que_faltavam(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    ids = tres_perfis(ambiente)
    portao, _ = conferir_com_o_primeiro_preso(ambiente)
    ambiente.client.post(f"{LOTE}/parar-depois")
    portao.aberto.set()
    esperar_fim(ambiente)

    assert aquecimento_cronograma.motivo_para_nao_aquecer(ids[1]) is None


def esperar_o_registro(pasta: PastaServidor, perfil: str, limite: float = 10) -> bytes | None:
    fim = time.monotonic() + limite
    nome = f"{aquecimento_tentativas.PASTA_NO_SERVIDOR}/{perfil}.json"
    while time.monotonic() < fim:
        dados = pasta.ler_registro(nome)
        if dados is not None:
            return dados
        time.sleep(0.02)
    return None


def test_a_tentativa_ja_esta_no_servidor_enquanto_o_perfil_ainda_esta_preso_no_mac_a(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    definir(ambiente, "manter")
    portao, escolhidos = conferir_com_o_primeiro_preso(ambiente)
    pasta = PastaServidor(ambiente.macs.transporte, None)

    dados = esperar_o_registro(pasta, PERFIL)

    assert escolhidos == [PERFIL] and pasta.ler_trava(PERFIL) is not None
    assert dados is not None and json.loads(dados) == {"dia": PRIMEIRO_DIA.isoformat()}
    portao.aberto.set()
    esperar_fim(ambiente)
