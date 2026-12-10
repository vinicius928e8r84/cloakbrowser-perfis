from __future__ import annotations

import asyncio

from starlette.testclient import TestClient

from backend import atualizacao
from backend.tests.test_atualizacao import (  # noqa: F401
    APP_NOVO,
    Mac,
    combinar_no_servidor,
    este,
    macs,
    ser_este_mac,
    zerado,
)
from backend.tests.test_versao_combinada import NAVEGADOR, Macs


async def _pronta_para_trocar(client: TestClient, grupo: Macs, local: Mac) -> None:
    combinar_no_servidor(client, grupo, APP_NOVO, NAVEGADOR)
    ser_este_mac(client, grupo)
    local.espera = "há perfil aberto"
    await atualizacao.ciclo()
    assert atualizacao.estado()["manager"]["fase"] == "pronta"
    local.espera = None


async def test_duas_tentativas_ao_mesmo_tempo_trocam_o_manager_uma_vez_so(
    app_client: TestClient, macs: Macs, este: Mac  # noqa: F811
):
    await _pronta_para_trocar(app_client, macs, este)

    feitas = await asyncio.gather(atualizacao.tentar_aplicar(), atualizacao.tentar_aplicar())

    assert sorted(feitas) == [False, True]
    assert len(este.aplicou) == 1 and este.saiu == 1


async def test_tentativa_que_espera_solta_a_marca_e_a_seguinte_troca(app_client: TestClient, macs: Macs, este: Mac):  # noqa: F811
    await _pronta_para_trocar(app_client, macs, este)
    este.espera = "há perfil aberto"

    assert await atualizacao.tentar_aplicar() is False
    assert not atualizacao.reiniciando()

    este.espera = None
    assert await atualizacao.tentar_aplicar() is True
    assert len(este.aplicou) == 1


async def test_tentativa_com_a_opcao_desligada_solta_a_marca(app_client: TestClient, macs: Macs, este: Mac):  # noqa: F811
    await _pronta_para_trocar(app_client, macs, este)
    este.mp.setattr(atualizacao, "_parar_se_desligada", lambda: True)

    assert await atualizacao.tentar_aplicar() is False
    assert not atualizacao.reiniciando()
