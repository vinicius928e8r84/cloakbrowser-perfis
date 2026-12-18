from __future__ import annotations

import asyncio
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from starlette.testclient import TestClient

from backend import aquecimento, atualizacao, aquecimento_agenda, aquecimento_cronograma, aquecimento_marca, aquecimento_tentativas, lote
from backend import browser_manager as modulo
from backend import database as db
from backend.browser_instance import browser_mgr
from backend.pasta_servidor import PastaServidor
from backend.servidor_restic import Restic, localizar_restic
from backend.tests import test_aquecimento as base
from backend.tests.test_aquecimento import PERFIL, SITES, Ambiente
from backend.tests.test_lote import _tem_restic, esperar_fim, outro_mac_pega, soltar_do_outro

ambiente = base.ambiente
CRONOGRAMA = f"/api/profiles/{PERFIL}/aquecimento/cronograma"
PRIMEIRO_DIA = date(2026, 11, 25)


@pytest.fixture(autouse=True)
def cronograma_limpo(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(lote, "_lote", None)
    monkeypatch.setattr(lote, "_notificar", lambda texto: None)
    monkeypatch.setattr(aquecimento_cronograma, "_do_servidor", {})


def trocar_de_mac(amb: Ambiente, nome: str) -> None:
    amb.macs.entrar(nome)
    aquecimento_cronograma._do_servidor.clear()
    amb.mp.setattr(lote, "_lote", None)


def definir(amb: Ambiente, tipo: str | None):
    return amb.client.put(CRONOGRAMA, json={"tipo": tipo})


def conferir(amb: Ambiente) -> list[str]:
    return amb.client.portal.call(aquecimento_agenda.conferir)


def conferir_e_esperar(amb: Ambiente) -> tuple[list[str], dict | None]:
    escolhidos = conferir(amb)
    return escolhidos, (esperar_fim(amb) if escolhidos else None)


def dia(amb: Ambiente, n: int) -> None:
    amb.dia = PRIMEIRO_DIA + timedelta(days=n)


def test_o_cronograma_fica_no_perfil_e_o_estado_mostra(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)

    assert ambiente.client.get(f"/api/profiles/{PERFIL}/aquecimento").json()["cronograma"] is None
    assert definir(ambiente, "novo").json()["cronograma"] == "novo"

    assert (Path(db.user_data_dir_for(PERFIL)) / aquecimento_cronograma.ARQUIVO).is_file()
    assert definir(ambiente, None).json()["cronograma"] is None
    assert not (Path(db.user_data_dir_for(PERFIL)) / aquecimento_cronograma.ARQUIVO).exists()


def test_cronograma_recusa_tipo_que_nao_existe_perfil_que_nao_existe_e_arquivado(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)

    assert ambiente.client.put(CRONOGRAMA, json={"tipo": "toda hora"}).status_code == 422
    assert ambiente.client.put(CRONOGRAMA.replace(PERFIL, "nao-existe"), json={"tipo": "novo"}).status_code == 404
    db.archive_profile(PERFIL)
    arquivado = definir(ambiente, "novo")

    assert arquivado.status_code == 409 and "arquivado" in arquivado.json()["detail"]


def test_sem_cronograma_nada_e_aquecido(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)

    assert conferir(ambiente) == []
    assert ambiente.opcoes == []


def test_com_cronograma_aquece_uma_vez_no_dia_e_a_segunda_conferencia_nao_repete(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    definir(ambiente, "manter")

    escolhidos, fim = conferir_e_esperar(ambiente)
    assert escolhidos == [PERFIL] and fim["itens"][0]["estado"] == "contou"
    assert conferir(ambiente) == []

    assert len(ambiente.opcoes) == 1
    assert aquecimento_marca.marca(PERFIL)["ultimo"] == PRIMEIRO_DIA.isoformat()
    assert ambiente.macs.trava() is None


def test_dois_managers_so_um_aquece_no_dia_e_o_outro_ve_a_data_e_nao_repete(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    definir(ambiente, "manter")
    conferir_e_esperar(ambiente)
    trocar_de_mac(ambiente, "Mac B")

    assert conferir(ambiente) == []
    assert len(ambiente.opcoes) == 1
    dia(ambiente, 1)
    escolhidos, fim = conferir_e_esperar(ambiente)
    assert escolhidos == [PERFIL] and fim["itens"][0]["estado"] == "contou"
    trocar_de_mac(ambiente, "Mac A")

    assert conferir(ambiente) == []
    assert len(ambiente.opcoes) == 2
    assert aquecimento_marca.dias(PERFIL) == [PRIMEIRO_DIA.isoformat()]
    ambiente.client.post(f"/api/profiles/{PERFIL}/launch")
    assert aquecimento_marca.dias(PERFIL) == [PRIMEIRO_DIA.isoformat(), (PRIMEIRO_DIA + timedelta(days=1)).isoformat()]


def test_o_outro_mac_que_ainda_nao_baixou_o_perfil_tambem_ve_o_cronograma_e_a_data(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    definir(ambiente, "manter")
    trocar_de_mac(ambiente, "Mac B")

    escolhidos, _ = conferir_e_esperar(ambiente)
    trocar_de_mac(ambiente, "Mac A")

    assert escolhidos == [PERFIL]
    assert conferir(ambiente) == []
    assert len(ambiente.opcoes) == 1


def test_o_pedido_do_outro_mac_que_ja_estava_na_fila_confere_de_novo_antes_de_abrir(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    definir(ambiente, "manter")
    trocar_de_mac(ambiente, "Mac B")
    assert aquecimento_cronograma.motivo_para_nao_aquecer(PERFIL) is None
    trocar_de_mac(ambiente, "Mac A")
    conferir_e_esperar(ambiente)
    trocar_de_mac(ambiente, "Mac B")
    aquecimento_cronograma._do_servidor[PERFIL] = (10**12, {"tipo": "manter", "dias": []})

    assert conferir(ambiente) == [PERFIL]
    fim = esperar_fim(ambiente)

    assert fim["itens"][0]["estado"] == "pulado" and fim["itens"][0]["motivo"] == "cronograma"
    assert fim["itens"][0]["mensagem"] == aquecimento_cronograma.JA_AQUECEU
    assert len(ambiente.opcoes) == 1


def test_perfil_novo_para_sozinho_depois_de_3_dias_de_aquecimento(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    definir(ambiente, "novo")

    feitos = []
    for n in range(5):
        dia(ambiente, n)
        escolhidos, _ = conferir_e_esperar(ambiente)
        feitos.append(escolhidos)

    assert feitos == [[PERFIL], [PERFIL], [PERFIL], [], []]
    assert aquecimento_marca.marca(PERFIL)["aquecido"] is True
    assert len(ambiente.opcoes) == 3
    assert aquecimento_cronograma.motivo_para_nao_aquecer(PERFIL) == aquecimento_cronograma.JA_AQUECIDO


def test_perfil_novo_conta_os_dias_de_aquecimento_feitos_no_outro_mac(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    definir(ambiente, "novo")
    for n, mac in enumerate(("Mac A", "Mac B", "Mac A")):
        trocar_de_mac(ambiente, mac)
        dia(ambiente, n)
        assert conferir_e_esperar(ambiente)[0] == [PERFIL]
    trocar_de_mac(ambiente, "Mac B")
    dia(ambiente, 3)

    assert conferir(ambiente) == []
    assert len(ambiente.opcoes) == 3


def test_manter_aquecido_continua_um_por_dia_mesmo_depois_de_aquecido(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    definir(ambiente, "manter")

    feitos = []
    for n in range(5):
        dia(ambiente, n)
        escolhidos, _ = conferir_e_esperar(ambiente)
        feitos.append(escolhidos)

    assert feitos == [[PERFIL]] * 5
    assert aquecimento_marca.marca(PERFIL)["dias"] == 5


def test_perfil_com_o_outro_fica_para_mais_tarde_no_mesmo_dia(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    definir(ambiente, "manter")
    outro_mac_pega(ambiente, PERFIL)

    escolhidos, fim = conferir_e_esperar(ambiente)
    assert escolhidos == [PERFIL] and fim["itens"][0]["estado"] == "pulado"
    assert "nunca força" in fim["itens"][0]["mensagem"]
    assert ambiente.opcoes == []
    soltar_do_outro(ambiente, PERFIL)
    escolhidos, fim = conferir_e_esperar(ambiente)

    assert escolhidos == [PERFIL] and fim["itens"][0]["estado"] == "contou"
    assert len(ambiente.opcoes) == 1 and ambiente.macs.trava() is None


def test_definir_o_cronograma_com_o_perfil_nas_maos_do_outro_mac_e_recusado(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    outro_mac_pega(ambiente, PERFIL)

    resposta = definir(ambiente, "novo")

    assert resposta.status_code == 409 and "Mac B" in resposta.json()["detail"]
    assert aquecimento_cronograma.tipo(PERFIL) is None


def test_arquivado_aberto_aqui_e_sem_cronograma_ficam_de_fora(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    for n in (2, 3, 4):
        db.create_profile(f"Loja {n}", 100 + n, profile_id=base.PERFIL.replace("5555", f"000{n}"))
    arquivado, aberto, sem = (base.PERFIL.replace("5555", f"000{n}") for n in (2, 3, 4))
    for perfil in (PERFIL, arquivado, aberto, sem):
        aquecimento_cronograma.gravar(perfil, "manter")
    aquecimento_cronograma.gravar(sem, None)
    db.archive_profile(arquivado)
    ambiente.mp.setattr(modulo.BrowserManager, "is_active", lambda self, perfil_id: perfil_id == aberto)

    assert conferir(ambiente) == [PERFIL]
    esperar_fim(ambiente)


def test_a_repeticao_confere_de_tempos_em_tempos_e_nao_morre_com_um_erro(ambiente: Ambiente):
    chamadas = []

    async def conferir_de_mentira():
        chamadas.append(1)
        if len(chamadas) == 1:
            raise RuntimeError("o servidor caiu")

    ambiente.mp.setattr(aquecimento_agenda, "conferir", conferir_de_mentira)

    async def rodar():
        tarefa = asyncio.ensure_future(aquecimento_agenda.repetir(0.01))
        await asyncio.sleep(0.2)
        tarefa.cancel()
        await asyncio.gather(tarefa, return_exceptions=True)

    ambiente.client.portal.call(rodar)

    assert len(chamadas) >= 3


def test_o_manager_liga_a_repeticao_do_cronograma_ao_iniciar(ambiente: Ambiente):
    ligadas = []

    async def repetir():
        ligadas.append("cronograma")

    async def reenviar():
        ligadas.append("reenvio")

    async def atualizar():
        ligadas.append("atualizacao")

    ambiente.mp.setattr(aquecimento_agenda, "repetir", repetir)
    ambiente.mp.setattr(atualizacao, "repetir", atualizar)
    ambiente.mp.setattr(browser_mgr.emprestimo, "repetir_reenvio", reenviar)
    ambiente.mp.setattr(browser_mgr, "auto_launch_all", AsyncMock())

    ambiente.client.portal.call(type(browser_mgr).ao_iniciar, browser_mgr)

    assert sorted(ligadas) == ["atualizacao", "cronograma", "reenvio"]


def test_aquecimento_que_nao_contou_nao_repete_na_conferencia_seguinte_do_mesmo_dia(ambiente: Ambiente):
    ambiente.mp.setattr(base.aquecimento_sorteio, "MENOS_SITES", 6)
    ambiente.mp.setattr(base.aquecimento_sorteio, "MAIS_SITES", 6)
    ambiente.preparar("Mac A", ["a.com", "b.com", "c.com", "d.com", "e.com", "f.com"])
    definir(ambiente, "manter")
    ambiente.fora_do_ar = {"a.com", "b.com", "c.com", "d.com"}

    escolhidos, fim = conferir_e_esperar(ambiente)
    assert escolhidos == [PERFIL] and fim["itens"][0]["estado"] == "nao_contou"
    assert aquecimento_marca.marca(PERFIL)["dias"] == 0

    assert conferir(ambiente) == []
    assert aquecimento_cronograma.motivo_para_nao_aquecer(PERFIL) == aquecimento_cronograma.JA_TENTOU
    assert len(ambiente.opcoes) == 1
    dia(ambiente, 1)
    ambiente.fora_do_ar = set()
    escolhidos, fim = conferir_e_esperar(ambiente)
    assert escolhidos == [PERFIL] and fim["itens"][0]["estado"] == "contou"


def test_aquecimento_com_erro_ou_proxy_fora_tambem_so_tenta_uma_vez_no_dia(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    definir(ambiente, "manter")
    base.proxy_saindo_por(ambiente.mp, "BR", ok=False)
    db.update_profile(PERFIL, proxy=base.PROXY)

    escolhidos, fim = conferir_e_esperar(ambiente)
    assert escolhidos == [PERFIL] and fim["itens"][0]["motivo"] == "proxy"

    assert conferir(ambiente) == []
    assert ambiente.opcoes == []


def test_a_tentativa_do_dia_sobrevive_a_reiniciar_o_manager(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    definir(ambiente, "manter")
    conferir_e_esperar(ambiente)
    arquivo = aquecimento_tentativas._arquivo()
    assert arquivo.is_file()
    aquecimento_marca._arquivo(PERFIL).unlink()

    assert aquecimento_cronograma.motivo_para_nao_aquecer(PERFIL) == aquecimento_cronograma.JA_TENTOU
    dia(ambiente, 1)
    assert aquecimento_cronograma.motivo_para_nao_aquecer(PERFIL) is None


def test_perfil_do_outro_usuario_nao_conta_como_tentativa_e_o_mac_tenta_na_conferencia_seguinte(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    definir(ambiente, "manter")
    outro_mac_pega(ambiente, PERFIL)
    conferir_e_esperar(ambiente)

    assert aquecimento_cronograma.motivo_para_nao_aquecer(PERFIL) is None


def test_a_conferencia_nao_consulta_o_servidor_de_novo_nem_de_quem_ja_aqueceu_hoje(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    outros = [base.PERFIL.replace("5555", f"000{n}") for n in (2, 3, 4)]
    for n, perfil in enumerate(outros, start=2):
        db.create_profile(f"Loja {n}", 100 + n, profile_id=perfil)
    aquecimento_marca.registrar(PERFIL, ["https://a.com"])
    consultas: list[str] = []
    original = aquecimento_cronograma._consultar_servidor

    def contar(perfil_id: str):
        consultas.append(perfil_id)
        return original(perfil_id)

    ambiente.mp.setattr(aquecimento_cronograma, "_consultar_servidor", contar)

    assert conferir(ambiente) == []
    assert conferir(ambiente) == []

    assert PERFIL not in consultas
    assert sorted(consultas) == sorted(outros)


def test_perfil_arquivado_entre_a_conferencia_e_o_inicio_sai_do_lote_sem_recusar_o_lote(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    outro = base.PERFIL.replace("5555", "0002")
    db.create_profile("Loja 2", 102, profile_id=outro)
    for perfil in (PERFIL, outro):
        aquecimento_cronograma.gravar(perfil, "manter")
    ambiente.mp.setattr(aquecimento_agenda, "_devidos", lambda _: [PERFIL, outro, "sumiu"])
    db.archive_profile(PERFIL)

    assert conferir(ambiente) == [PERFIL, outro, "sumiu"]
    fim = esperar_fim(ambiente)

    assert [i["perfil_id"] for i in fim["itens"]] == [outro]
    assert fim["itens"][0]["estado"] == "contou"
    assert len(ambiente.opcoes) == 1


def test_se_todos_os_devidos_sairam_antes_do_inicio_nao_nasce_lote_e_nada_estoura(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    aquecimento_cronograma.gravar(PERFIL, "manter")
    ambiente.mp.setattr(aquecimento_agenda, "_devidos", lambda _: [PERFIL])
    db.archive_profile(PERFIL)

    conferir(ambiente)

    assert ambiente.client.get("/api/aquecimento/lote").json()["existe"] is False


def test_o_pedido_a_mao_do_lote_continua_recusando_arquivado(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    db.archive_profile(PERFIL)

    resposta = ambiente.client.post("/api/aquecimento/lote", json={"perfis": [PERFIL]})

    assert resposta.status_code == 409


@pytest.mark.skipif(not _tem_restic(), reason="o restic do Manager não está baixado (python -m scripts.baixar_restic build_restic)")
def test_dois_managers_com_restic_de_verdade_o_segundo_ve_a_data_do_primeiro(
    app_client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    from backend import main
    from backend.runtime import RuntimeConfig
    from backend.tests.test_emprestimo import Macs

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
    amb.preparar("Mac A", SITES)
    assert definir(amb, "manter").status_code == 200
    assert conferir_e_esperar(amb)[0] == [PERFIL]
    trocar_de_mac(amb, "Mac B")

    assert conferir(amb) == []
    assert PastaServidor(macs.transporte, macs.restic).versoes_normais(PERFIL)
    dia(amb, 1)
    assert conferir_e_esperar(amb)[0] == [PERFIL]
    trocar_de_mac(amb, "Mac A")
    assert conferir(amb) == []
    assert len(amb.opcoes) == 2
