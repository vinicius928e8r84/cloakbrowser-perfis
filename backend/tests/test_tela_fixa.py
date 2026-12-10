from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from backend.runtime import RuntimeConfig
from backend.tela_fixa import fixar_tela, profundidade_de_cor, script_da_tela

MAC = RuntimeConfig("macos", "native", "native-window", Path("/tmp/dados"))
PC = RuntimeConfig("windows", "native", "native-window", Path("/tmp/dados"))
DOCKER = RuntimeConfig("linux", "docker", "vnc", Path("/tmp/dados"))

sync_api = pytest.importorskip("playwright.sync_api")


@pytest.mark.parametrize(
    ("perfil", "runtime", "esperado"),
    [
        ({"origin_os": "macos"}, MAC, 30),
        ({}, MAC, 30),
        ({"origin_os": "windows"}, PC, 24),
        ({}, PC, 24),
        ({"origin_os": "macos"}, DOCKER, None),
    ],
)
def test_profundidade_vem_do_sistema_do_perfil_e_nao_da_tela_do_mac(perfil, runtime, esperado):
    assert profundidade_de_cor(perfil, runtime) == esperado
    assert (script_da_tela(perfil, runtime) is None) == (esperado is None)


class _Contexto:
    def __init__(self):
        self.scripts: list[str] = []
        self.pages: list = []

    async def add_init_script(self, script: str) -> None:
        self.scripts.append(script)


def test_gerente_instala_o_script_uma_vez_e_nada_no_docker():
    contexto = _Contexto()
    asyncio.run(fixar_tela(contexto, {"origin_os": "macos"}, MAC))
    assert len(contexto.scripts) == 1 and "30" in contexto.scripts[0]
    vazio = _Contexto()
    asyncio.run(fixar_tela(vazio, {"origin_os": "macos"}, DOCKER))
    assert vazio.scripts == []


@pytest.fixture(scope="module")
def navegador():
    with sync_api.sync_playwright() as p:
        try:
            aberto = p.chromium.launch(args=["--no-sandbox"])
        except Exception as erro:
            pytest.skip(f"sem Chromium para o Playwright neste computador: {erro}")
        yield aberto
        aberto.close()


def _profundidades(navegador, perfil: dict, runtime: RuntimeConfig) -> dict:
    contexto = navegador.new_context()
    try:
        script = script_da_tela(perfil, runtime)
        if script:
            contexto.add_init_script(script)
        pagina = contexto.new_page()
        pagina.goto("about:blank")
        pagina.set_content("<iframe id=f></iframe>")
        return pagina.evaluate(
            "() => ({cor: screen.colorDepth, pixel: screen.pixelDepth,"
            " quadro: document.getElementById('f').contentWindow.screen.colorDepth,"
            " nativo: Object.getOwnPropertyDescriptor(Screen.prototype, 'colorDepth').get.name})"
        )
    finally:
        contexto.close()


def test_pagina_ve_a_mesma_profundidade_em_qualquer_tela_e_nos_quadros(navegador):
    visto = _profundidades(navegador, {"origin_os": "macos"}, MAC)
    assert (visto["cor"], visto["pixel"], visto["quadro"]) == (30, 30, 30)
    assert visto["nativo"] == "get colorDepth"
    outro = _profundidades(navegador, {"origin_os": "windows"}, PC)
    assert (outro["cor"], outro["pixel"]) == (24, 24)


def test_sem_o_script_a_pagina_ve_a_profundidade_da_tela_de_quem_abriu(navegador):
    visto = _profundidades(navegador, {"origin_os": "macos"}, DOCKER)
    assert visto["cor"] == visto["pixel"]
