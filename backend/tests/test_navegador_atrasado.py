from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from backend import atualizacao, navegador_atrasado, versao_combinada
from backend.settings_store import load_settings
from backend.tests.test_atualizacao import Mac, combinar_no_servidor, ser_este_mac  # noqa: F401
from backend.tests.test_atualizacao import este, macs, zerado  # noqa: F401
from backend.tests.test_versao_combinada import NAVEGADOR, NAVEGADOR_NOVO

INICIO = datetime(2026, 11, 1, 12, 0, tzinfo=UTC)


def test_sem_navegador_mais_novo_nao_ha_atraso_e_o_relogio_nao_corre(configuracoes_deste_mac: Path):
    assert navegador_atrasado.atraso(NAVEGADOR, NAVEGADOR, NAVEGADOR, INICIO) is None
    assert navegador_atrasado.atraso(NAVEGADOR, None, NAVEGADOR, INICIO) is None
    assert navegador_atrasado.atraso(None, NAVEGADOR, NAVEGADOR, INICIO) is None
    assert navegador_atrasado.CHAVE not in load_settings()


def test_so_avisa_depois_de_30_dias_vendo_um_navegador_mais_novo(configuracoes_deste_mac: Path):
    primeiro = navegador_atrasado.atraso(NAVEGADOR, NAVEGADOR_NOVO, NAVEGADOR, INICIO)
    assert primeiro == {
        "combinada": NAVEGADOR,
        "ultimo": NAVEGADOR_NOVO,
        "dias": 0,
        "aviso": False,
        "este_mac_tem_o_novo": False,
    }
    assert navegador_atrasado.atraso(NAVEGADOR, NAVEGADOR_NOVO, NAVEGADOR, INICIO + timedelta(days=29))["aviso"] is False
    trinta = navegador_atrasado.atraso(NAVEGADOR, NAVEGADOR_NOVO, NAVEGADOR, INICIO + timedelta(days=30))
    assert trinta["aviso"] is True and trinta["dias"] == 30


def test_um_navegador_ainda_mais_novo_nao_zera_o_relogio(configuracoes_deste_mac: Path):
    navegador_atrasado.atraso(NAVEGADOR, NAVEGADOR_NOVO, NAVEGADOR, INICIO)
    depois = navegador_atrasado.atraso(NAVEGADOR, "147.0.7900.2", NAVEGADOR, INICIO + timedelta(days=40))
    assert depois["dias"] == 40 and depois["aviso"] and depois["ultimo"] == "147.0.7900.2"


def test_combinar_de_novo_ou_alcancar_o_mais_novo_zera_o_relogio(configuracoes_deste_mac: Path):
    navegador_atrasado.atraso(NAVEGADOR, NAVEGADOR_NOVO, NAVEGADOR, INICIO)
    assert navegador_atrasado.atraso(NAVEGADOR_NOVO, NAVEGADOR_NOVO, NAVEGADOR_NOVO, INICIO + timedelta(days=40)) is None
    assert navegador_atrasado.CHAVE not in load_settings()
    de_novo = navegador_atrasado.atraso(NAVEGADOR, NAVEGADOR_NOVO, NAVEGADOR, INICIO + timedelta(days=50))
    assert de_novo["dias"] == 0


def test_so_oferece_combinar_quando_este_mac_ja_tem_o_navegador_novo(configuracoes_deste_mac: Path):
    assert navegador_atrasado.atraso(NAVEGADOR, NAVEGADOR_NOVO, NAVEGADOR_NOVO, INICIO)["este_mac_tem_o_novo"] is True


def test_registro_estragado_recomeca_sem_quebrar(configuracoes_deste_mac: Path):
    from backend.settings_store import save_settings

    save_settings({navegador_atrasado.CHAVE: {"combinada": NAVEGADOR, "desde": "ontem"}})
    assert navegador_atrasado.atraso(NAVEGADOR, NAVEGADOR_NOVO, NAVEGADOR, INICIO)["dias"] == 0


def test_novidades_trazem_o_atraso_do_navegador_combinado(
    app_client: TestClient, macs, este, monkeypatch: pytest.MonkeyPatch  # noqa: F811
):
    combinar_no_servidor(app_client, macs, "1.0.0", NAVEGADOR)
    ser_este_mac(app_client, macs, manager="1.0.0", navegador=NAVEGADOR_NOVO)
    monkeypatch.setattr(versao_combinada, "ultimo_navegador", lambda: NAVEGADOR_NOVO)
    monkeypatch.setattr(versao_combinada, "ultimo_manager", lambda: None)
    antigo = INICIO.isoformat(timespec="seconds")
    navegador_atrasado.save_settings({**load_settings(), navegador_atrasado.CHAVE: {"combinada": NAVEGADOR, "desde": antigo}})

    atrasado = app_client.get("/api/versao-combinada/novidades").json()["navegador_atrasado"]

    assert atrasado["combinada"] == NAVEGADOR and atrasado["ultimo"] == NAVEGADOR_NOVO
    assert atrasado["aviso"] is True and atrasado["este_mac_tem_o_novo"] is True


async def test_o_ciclo_automatico_tambem_comeca_o_relogio(app_client: TestClient, macs, este, monkeypatch):  # noqa: F811
    combinar_no_servidor(app_client, macs, "1.0.0", NAVEGADOR)
    ser_este_mac(app_client, macs, manager="1.0.0")
    monkeypatch.setattr(versao_combinada, "ultimo_navegador", lambda: NAVEGADOR_NOVO)

    await atualizacao.ciclo()

    assert load_settings()[navegador_atrasado.CHAVE]["combinada"] == NAVEGADOR
