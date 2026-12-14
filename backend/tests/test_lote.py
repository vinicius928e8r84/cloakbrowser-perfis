from __future__ import annotations

import asyncio
import threading
import time
from datetime import date
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from backend import aquecimento, aquecimento_marca, lote
from backend import browser_manager as modulo
from backend import database as db
from backend.pasta_servidor import PastaServidor
from backend.servidor_restic import ErroRestic, Restic, localizar_restic
from backend.tests import test_aquecimento as base
from backend.tests.test_aquecimento import SITES, Ambiente
from backend.tests.test_emprestimo import Macs

ambiente = base.ambiente
LOTE = "/api/aquecimento/lote"


def _tem_restic() -> bool:
    try:
        localizar_restic()
    except ErroRestic:
        return False
    return True


def idp(n: int) -> str:
    return f"00000000-0000-0000-0000-{n:012d}"


@pytest.fixture(autouse=True)
def lote_limpo(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(lote, "_lote", None)
    monkeypatch.setattr(lote, "_notificar", lambda texto: avisos.append(texto))
    monkeypatch.setattr(lote, "PASSO_DA_VAGA", 0.01)
    avisos.clear()


avisos: list[str] = []


def criar(amb: Ambiente, quantos: int, **campos) -> list[str]:
    ids = []
    for n in range(1, quantos + 1):
        db.create_profile(f"Loja {n:02d}", 100 + n, profile_id=idp(n))
        if campos:
            db.update_profile(idp(n), **campos)
        ids.append(idp(n))
    return ids


def ler(amb: Ambiente) -> dict:
    return amb.client.get(LOTE).json()


def por_perfil(estado: dict) -> dict[str, dict]:
    return {i["perfil_id"]: i for i in estado["itens"]}


def esperar_estado(amb: Ambiente, quando, limite: float = 60) -> dict:
    fim = time.monotonic() + limite
    while time.monotonic() < fim:
        estado = ler(amb)
        if quando(estado):
            return estado
        time.sleep(0.02)
    raise AssertionError(f"o lote não chegou lá: {ler(amb)}")


def esperar_avisos(quantos: int, limite: float = 60) -> list[str]:
    fim = time.monotonic() + limite
    while len(avisos) < quantos and time.monotonic() < fim:
        time.sleep(0.02)
    return avisos


def esperar_fim(amb: Ambiente) -> dict:
    return esperar_estado(amb, lambda e: e["terminou"])


def comecar(amb: Ambiente, ids: list[str]):
    return amb.client.post(LOTE, json={"perfis": ids})


class Portao:
    def __init__(self, amb: Ambiente):
        self.aberto = threading.Event()
        self.segurando: list[str] = []
        self.segurou = threading.Event()
        original = amb._esperar

        async def esperar(segundos: float):
            if not self.aberto.is_set():
                self.segurando.append("sim")
                self.segurou.set()
            while not self.aberto.is_set():
                await asyncio.sleep(0.01)
            await original(segundos)

        amb.mp.setattr(aquecimento, "_esperar", esperar)

    def preso(self) -> bool:
        return bool(self.segurando)


def outro_mac_pega(amb: Ambiente, perfil: str, mac: str = "Mac B") -> None:
    PastaServidor(amb.macs.transporte, None).pegar_trava(perfil, mac)


def soltar_do_outro(amb: Ambiente, perfil: str, mac: str = "Mac B") -> None:
    PastaServidor(amb.macs.transporte, None).soltar_trava(perfil, mac)


def test_sem_lote_o_estado_diz_que_nao_existe(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)

    assert ler(ambiente) == {"existe": False, "ativo": False, "itens": []}


def test_aquece_um_por_vez_em_ordem_e_cada_um_conta_um_dia(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    ids = criar(ambiente, 3)
    abertos_juntos = []
    original = ambiente._lancar

    async def lancar(**opcoes):
        abertos_juntos.append(len(aquecimento._ativos))
        return await original(**opcoes)

    ambiente.mp.setattr(modulo, "launch_persistent_context_async", lancar)

    resposta = comecar(ambiente, ids)
    fim = esperar_fim(ambiente)

    assert resposta.status_code == 200 and resposta.json()["total"] == 3
    assert [i["estado"] for i in fim["itens"]] == ["contou"] * 3
    assert [i["perfil_id"] for i in fim["itens"]] == ids
    assert abertos_juntos == [1, 1, 1]
    assert fim["resumo"] == "Lote terminou: 3 contaram"
    assert esperar_avisos(1) == ["Lote terminou: 3 contaram"]
    assert all(aquecimento_marca.marca(i)["dias"] == 1 for i in ids)
    assert ambiente.macs.trava() is None


def test_o_estado_mostra_quem_esta_aquecendo_e_o_andamento(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    ids = criar(ambiente, 2)
    portao = Portao(ambiente)

    comecar(ambiente, ids)
    assert portao.segurou.wait(15)
    meio = esperar_estado(ambiente, lambda e: e["atual"] is not None)

    assert meio["ativo"] is True and meio["feitos"] == 0 and meio["total"] == 2
    assert meio["atual"]["perfil_id"] == ids[0] and meio["atual"]["estado"] == "aquecendo"
    assert meio["atual"]["andamento"]["de"] >= 5 and meio["atual"]["andamento"]["site"] >= 1
    assert por_perfil(meio)[ids[1]]["estado"] == "na_fila"
    portao.aberto.set()
    assert esperar_fim(ambiente)["feitos"] == 2


def test_lista_vazia_perfil_que_nao_existe_e_arquivado_sao_recusados(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    ids = criar(ambiente, 2)
    db.archive_profile(ids[1])

    assert comecar(ambiente, []).status_code == 400
    assert comecar(ambiente, [idp(99)]).status_code == 404
    arquivado = comecar(ambiente, [ids[0], ids[1]])

    assert arquivado.status_code == 409 and "arquivado" in arquivado.json()["detail"]
    assert ler(ambiente)["existe"] is False
    assert ambiente.opcoes == []


def test_nao_aquecidos_ha_7_dias_deixa_arquivados_de_fora_e_aceita_perfil_com_cadeado(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    ids = criar(ambiente, 5)
    db.archive_profile(ids[4])
    for dia, perfil in ((date(2026, 11, 25), ids[1]), (date(2026, 11, 18), ids[2])):
        ambiente.mp.setattr(aquecimento_marca, "hoje", lambda dia=dia: dia)
        aquecimento_marca.registrar(perfil, ["https://a.com"])
    ambiente.mp.setattr(aquecimento_marca, "hoje", lambda: ambiente.dia)
    outro_mac_pega(ambiente, ids[0])

    resposta = ambiente.client.get("/api/aquecimento/frios")

    assert resposta.json()["dias"] == 7
    assert set(resposta.json()["perfis"]) == {ids[0], ids[2], ids[3], base.PERFIL}
    assert ids[1] not in resposta.json()["perfis"] and ids[4] not in resposta.json()["perfis"]
    assert comecar(ambiente, [ids[0]]).status_code == 200


def test_perfil_travado_por_outro_mac_e_pulado_e_tentado_uma_vez_no_fim(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    ids = criar(ambiente, 3)
    outro_mac_pega(ambiente, ids[0])
    portao = Portao(ambiente)

    comecar(ambiente, ids)
    meio = esperar_estado(ambiente, lambda e: por_perfil(e)[ids[0]]["estado"] == "pulado" and e["atual"] is not None)

    pulado = por_perfil(meio)[ids[0]]
    assert "Este perfil está em uso por Mac B" in pulado["mensagem"] and "no fim do lote" in pulado["mensagem"]
    assert pulado["motivo"] == "outro_usuario"
    assert meio["atual"]["perfil_id"] == ids[1]
    soltar_do_outro(ambiente, ids[0])
    portao.aberto.set()
    fim = esperar_fim(ambiente)

    assert [i["estado"] for i in fim["itens"]] == ["contou"] * 3
    assert por_perfil(fim)[ids[0]]["tentativas"] == 2
    assert ambiente.macs.trava() is None


def test_se_continua_com_o_outro_no_fim_fica_pulado_e_a_trava_dele_nunca_e_forcada(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    ids = criar(ambiente, 2)
    outro_mac_pega(ambiente, ids[0])

    comecar(ambiente, ids)
    fim = esperar_fim(ambiente)

    pulado = por_perfil(fim)[ids[0]]
    assert pulado["estado"] == "pulado" and pulado["tentativas"] == 2
    assert "nunca força" in pulado["mensagem"]
    assert por_perfil(fim)[ids[1]]["estado"] == "contou"
    assert PastaServidor(ambiente.macs.transporte, None).ler_trava(ids[0]).mac == "Mac B"
    assert fim["resumo"] == "Lote terminou: 1 contaram, 1 pulado"


def test_parar_depois_deste_deixa_o_atual_terminar_e_nao_comeca_os_outros(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    ids = criar(ambiente, 3)
    portao = Portao(ambiente)

    comecar(ambiente, ids)
    esperar_estado(ambiente, lambda e: e["atual"] is not None and portao.preso())
    parado = ambiente.client.post(f"{LOTE}/parar-depois").json()
    assert parado["parar_depois"] is True and por_perfil(parado)[ids[1]]["estado"] == "pausado"
    portao.aberto.set()
    fim = esperar_fim(ambiente)

    estados = por_perfil(fim)
    assert estados[ids[0]]["estado"] == "contou"
    assert [estados[i]["estado"] for i in ids[1:]] == ["pausado", "pausado"]
    assert aquecimento_marca.marca(ids[1])["dias"] == 0
    assert fim["resumo"] == "Lote terminou: 1 contaram, 2 sem aquecer porque o lote parou"
    assert len(ambiente.opcoes) == 1


def test_parar_agora_para_o_atual_sem_contar_e_nao_comeca_os_outros(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    ids = criar(ambiente, 3)
    portao = Portao(ambiente)

    comecar(ambiente, ids)
    esperar_estado(ambiente, lambda e: e["atual"] is not None and portao.preso())
    ambiente.client.post(f"{LOTE}/parar-agora")
    portao.aberto.set()
    fim = esperar_fim(ambiente)

    estados = por_perfil(fim)
    assert estados[ids[0]]["estado"] == "nao_contou" and "parado" in estados[ids[0]]["mensagem"]
    assert [estados[i]["estado"] for i in ids[1:]] == ["pausado", "pausado"]
    assert aquecimento_marca.marca(ids[0])["dias"] == 0
    assert ambiente.macs.trava() is None and len(ambiente.opcoes) == 1


def test_parar_sem_lote_nao_faz_nada(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)

    assert ambiente.client.post(f"{LOTE}/parar-depois").json()["existe"] is False
    assert ambiente.client.post(f"{LOTE}/parar-agora").json()["existe"] is False


def test_proxy_fora_pula_so_esse_perfil_e_o_lote_continua(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    ids = criar(ambiente, 3)
    db.update_profile(ids[1], proxy=base.PROXY)
    base.proxy_saindo_por(ambiente.mp, "BR", ok=False)

    comecar(ambiente, ids)
    fim = esperar_fim(ambiente)

    estados = por_perfil(fim)
    assert estados[ids[1]]["estado"] == "pulado" and estados[ids[1]]["motivo"] == "proxy"
    assert estados[ids[1]]["mensagem"] == aquecimento.PROXY_FORA
    assert [estados[i]["estado"] for i in (ids[0], ids[2])] == ["contou", "contou"]
    assert estados[ids[1]]["tentativas"] == 1


def test_sem_vaga_na_licenca_espera_mostra_quantos_abertos_e_segue_quando_abre_vaga(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    ids = criar(ambiente, 2)
    original = ambiente._lancar
    recusas = {"restantes": 3}

    async def lancar(**opcoes):
        if recusas["restantes"] > 0:
            recusas["restantes"] -= 1
            raise aquecimento.CloakBrowserLicenseError("Concurrent session limit reached (2 of 2)")
        return await original(**opcoes)

    ambiente.mp.setattr(modulo, "launch_persistent_context_async", lancar)

    comecar(ambiente, ids)
    esperando = esperar_estado(ambiente, lambda e: por_perfil(e)[ids[0]]["estado"] == "esperando_vaga")
    fim = esperar_fim(ambiente)

    mensagem = por_perfil(esperando)[ids[0]]["mensagem"]
    assert "sem vaga" in mensagem and "neste Mac" in mensagem and "no outro" in mensagem and "10 minutos" in mensagem
    assert [i["estado"] for i in fim["itens"]] == ["contou", "contou"]
    assert recusas["restantes"] == 0


def test_sem_vaga_por_mais_de_10_minutos_desiste_so_desse_perfil(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    ids = criar(ambiente, 2)
    ambiente.mp.setattr(lote, "ESPERA_DE_VAGA", 0.05)

    async def lancar(**opcoes):
        raise aquecimento.CloakBrowserLicenseError("Concurrent session limit reached (2 of 2)")

    ambiente.mp.setattr(modulo, "launch_persistent_context_async", lancar)

    comecar(ambiente, ids)
    fim = esperar_fim(ambiente)

    primeiro = por_perfil(fim)[ids[0]]
    assert primeiro["estado"] == "erro" and primeiro["motivo"] == "sem_vaga" and "10 minutos" in primeiro["mensagem"]
    assert por_perfil(fim)[ids[1]]["estado"] == "erro"
    assert ambiente.macs.trava() is None


def test_parar_agora_acorda_quem_espera_vaga(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    ids = criar(ambiente, 2)

    async def lancar(**opcoes):
        raise aquecimento.CloakBrowserLicenseError("Concurrent session limit reached (2 of 2)")

    ambiente.mp.setattr(modulo, "launch_persistent_context_async", lancar)

    comecar(ambiente, ids)
    esperar_estado(ambiente, lambda e: por_perfil(e)[ids[0]]["estado"] == "esperando_vaga")
    ambiente.client.post(f"{LOTE}/parar-agora")
    fim = esperar_fim(ambiente)

    assert [i["estado"] for i in fim["itens"]] == ["pausado", "pausado"]


def test_erro_em_um_perfil_nao_derruba_o_lote(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    ids = criar(ambiente, 2)
    original = ambiente._lancar
    chamadas = []

    async def lancar(**opcoes):
        chamadas.append(1)
        if len(chamadas) <= 3:
            raise RuntimeError("o disco encheu")
        return await original(**opcoes)

    ambiente.mp.setattr(modulo, "launch_persistent_context_async", lancar)

    comecar(ambiente, ids)
    fim = esperar_fim(ambiente)

    estados = por_perfil(fim)
    assert estados[ids[0]]["estado"] == "erro" and estados[ids[0]]["mensagem"]
    assert estados[ids[1]]["estado"] == "contou"
    assert ambiente.macs.trava() is None


def test_site_que_nao_conta_aparece_como_nao_contou_e_pode_ser_aquecido_de_novo(ambiente: Ambiente):
    ambiente.mp.setattr(base.aquecimento_sorteio, "MENOS_SITES", 6)
    ambiente.mp.setattr(base.aquecimento_sorteio, "MAIS_SITES", 6)
    ambiente.preparar("Mac A", ["a.com", "b.com", "c.com", "d.com", "e.com", "f.com"])
    ids = criar(ambiente, 2)
    ambiente.fora_do_ar = {"a.com", "b.com", "c.com", "d.com"}

    comecar(ambiente, ids)
    fim = esperar_fim(ambiente)
    assert [i["estado"] for i in fim["itens"]] == ["nao_contou", "nao_contou"]
    assert fim["resumo"] == "Lote terminou: 0 contaram, 2 não contaram"

    ambiente.fora_do_ar = set()
    ambiente.dia = date(2026, 11, 26)
    de_novo = comecar(ambiente, [i["perfil_id"] for i in fim["itens"] if i["estado"] != "contou"])
    segundo = esperar_estado(ambiente, lambda e: e["terminou"] and e["contagem"]["contaram"] == 2)

    assert de_novo.status_code == 200
    assert [i["estado"] for i in segundo["itens"]] == ["contou", "contou"]
    assert esperar_avisos(2)[-1] == "Lote terminou: 2 contaram"


def test_um_lote_novo_enquanto_outro_anda_entra_na_fila_sem_duplicar(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    ids = criar(ambiente, 3)
    portao = Portao(ambiente)

    comecar(ambiente, ids[:2])
    esperar_estado(ambiente, lambda e: e["atual"] is not None and portao.preso())
    segunda = comecar(ambiente, [ids[1], ids[2]])
    portao.aberto.set()
    fim = esperar_fim(ambiente)

    assert segunda.json()["total"] == 3
    assert [i["estado"] for i in fim["itens"]] == ["contou"] * 3
    assert len(ambiente.opcoes) == 3


def test_fechar_o_manager_no_meio_para_como_parar_agora_e_solta_tudo(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    ids = criar(ambiente, 3)
    portao = Portao(ambiente)

    comecar(ambiente, ids)
    esperar_estado(ambiente, lambda e: e["atual"] is not None and portao.preso())
    fechando = ambiente.client.portal.start_task_soon(lote.fechar)
    esperar_estado(ambiente, lambda e: e["parar_agora"])
    portao.aberto.set()
    fechando.result(timeout=15)

    fim = ler(ambiente)
    assert fim["terminou"] is True
    assert fim["itens"][0]["estado"] == "nao_contou"
    assert [i["estado"] for i in fim["itens"][1:]] == ["pausado", "pausado"]
    assert ambiente.macs.trava() is None and aquecimento._ativos == {}


def test_o_lote_nao_continua_depois_de_fechado(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)

    ambiente.client.portal.call(lote.fechar)

    assert lote._lote is None


@pytest.mark.skipif(not _tem_restic(), reason="o restic do Manager não está baixado (python -m scripts.baixar_restic build_restic)")
def test_dois_managers_com_restic_de_verdade_pula_o_travado_pelo_b_e_tenta_no_fim(
    app_client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    from unittest.mock import AsyncMock

    from backend import main
    from backend.runtime import RuntimeConfig

    macs = Macs(tmp_path, monkeypatch, None)
    macs.restic = Restic(localizar_restic(), "senha-de-teste", macs.transporte.opcoes_restic(), tmp_path / "cache-restic")
    amb = Ambiente(macs, app_client, None, monkeypatch)
    monkeypatch.setattr(main.browser_mgr, "runtime", RuntimeConfig("linux", "native", "native-window", tmp_path))
    monkeypatch.setattr(main.browser_mgr, "_wait_for_cdp", AsyncMock())
    monkeypatch.setattr(modulo, "launch_persistent_context_async", amb._lancar)
    monkeypatch.setattr(base.aquecimento_aba, "abrir_aba", amb._abrir_aba)
    monkeypatch.setattr(aquecimento, "_esperar", amb._esperar)
    monkeypatch.setattr(aquecimento, "_relogio", lambda: amb.agora)
    monkeypatch.setattr(aquecimento_marca, "hoje", lambda: amb.dia)
    monkeypatch.setattr(aquecimento, "_ativos", {})
    monkeypatch.setattr(aquecimento, "_ultimos", {})
    monkeypatch.setattr(main.browser_mgr, "running", {})
    monkeypatch.setattr(main.browser_mgr, "_launching", set())
    for metodo in ("launch", "stop"):
        monkeypatch.setattr(main.browser_mgr, metodo, getattr(modulo.BrowserManager, metodo).__get__(main.browser_mgr))
    amb.preparar("Mac B", SITES)
    ids = criar(amb, 2)
    assert app_client.post(f"/api/profiles/{ids[1]}/launch").status_code == 200
    assert app_client.post(f"/api/profiles/{ids[1]}/stop").status_code == 200
    outro_mac_pega(amb, ids[0])
    macs.entrar("Mac A")
    db.create_profile("Loja 01", 101, profile_id=ids[0])
    db.create_profile("Loja 02", 102, profile_id=ids[1])
    portao = Portao(amb)

    comecar(amb, ids)
    esperar_estado(amb, lambda e: por_perfil(e)[ids[0]]["estado"] == "pulado" and e["atual"] is not None)
    soltar_do_outro(amb, ids[0])
    portao.aberto.set()
    fim = esperar_fim(amb)

    assert [i["estado"] for i in fim["itens"]] == ["contou", "contou"]
    assert macs.trava() is None
    macs.entrar("Mac B")
    assert app_client.post(f"/api/profiles/{ids[0]}/launch").status_code == 200
    assert app_client.get(f"/api/profiles/{ids[0]}/aquecimento").json()["marca"]["dias"] == 1
    app_client.post(f"/api/profiles/{ids[0]}/stop")



def test_opcoes_da_janela_chegam_a_execucao_do_perfil(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    ids = criar(ambiente, 1)
    opcoes = {"total_urls": 2, "profundidade": 2, "segundos_por_url": 4, "urls_padrao": True, "conferir_email": False}
    resposta = ambiente.client.post(LOTE, json={"perfis": ids, "opcoes": opcoes})
    assert resposta.status_code == 200
    assert esperar_fim(ambiente)["itens"][0]["opcoes"] == opcoes
    assert ambiente.agora == pytest.approx(16, abs=0.02)
    visitas = [v["url"] for v in aquecimento_marca.visitas(ids[0])]
    assert len(visitas) == 4
    assert {v for v in visitas if "/materia" not in v} == {"https://" + s for s in SITES[:2]}


def test_recusa_opcoes_invalidas_antes_de_enfileirar(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    ids = criar(ambiente, 1)
    for dados in [{"profundidade": 0}, {"segundos_por_url": -1}, {"total_urls": False}, {"total_urls": 0}]:
        opcoes = {"total_urls": 2, "profundidade": 1, "segundos_por_url": 3, "urls_padrao": True, **dados}
        assert ambiente.client.post(LOTE, json={"perfis": ids, "opcoes": opcoes}).status_code == 422
    assert not ler(ambiente)["existe"]
