from __future__ import annotations

import threading
from pathlib import Path

import pytest

from backend.argumentos_do_navegador import fingerprint_args
from backend.runtime import RuntimeConfig
from scripts.impressao import inventario
from scripts.impressao.servidor import ColetorLocal

sync_api = pytest.importorskip("playwright.sync_api")
SEM_REDE = "?ip=http://127.0.0.1:9/"
SEM_SANDBOX = ["--no-sandbox"]
MAC = RuntimeConfig("macos", "native", "native-window", Path("/tmp/dados"))


@pytest.fixture(scope="module")
def playwright():
    with sync_api.sync_playwright() as p:
        try:
            p.chromium.launch(args=SEM_SANDBOX).close()
        except Exception as erro:
            pytest.skip(f"sem Chromium para o Playwright neste computador: {erro}")
        yield p


def _coletar(playwright, argumentos: list[str]) -> dict:
    coletor = ColetorLocal("teste")
    threading.Thread(target=coletor.serve_forever, daemon=True).start()
    navegador = playwright.chromium.launch(args=[*SEM_SANDBOX, *argumentos])
    try:
        pagina = navegador.new_context(no_viewport=True).new_page()
        pagina.goto(coletor.url + SEM_REDE)
        pagina.wait_for_selector("body[data-pronto]", state="attached", timeout=60000)
        assert pagina.evaluate("document.body.dataset.pronto") == "1", pagina.inner_text("#saida")
        return coletor.esperar(5)
    finally:
        navegador.close()
        coletor.shutdown()
        coletor.server_close()


def _escala_do_perfil(escala: float) -> list[str]:
    todos = fingerprint_args({"device_scale_factor": escala, "origin_os": "macos"}, MAC)
    return [a for a in todos if a.startswith("--force-device-scale-factor")]


def test_pagina_coleta_todos_os_itens_do_inventario(playwright):
    coletado = _coletar(playwright, [])
    assert set(coletado["itens"]) == {
        "tela", "janela", "preferencias", "canvas", "webgl", "audio", "fontes", "idioma", "fuso",
        "hardware", "midia", "permissoes", "webrtc", "rede", "bateria", "cabecalhos",
    }
    for nome, item in coletado["itens"].items():
        assert len(item["hash"]) == 64, nome
        assert "erro" not in str(item["valor"]).lower() or nome in {"permissoes"}, (nome, item["valor"])
    assert coletado["itens"]["rede"]["valor"]["ip_publico"] == "indisponivel"
    assert "user-agent" in coletado["itens"]["cabecalhos"]["valor"]["valores"]


def test_abrir_duas_vezes_do_mesmo_jeito_da_diff_zerado(playwright):
    primeira = _coletar(playwright, _escala_do_perfil(2))
    segunda = _coletar(playwright, _escala_do_perfil(2))
    comparacao = inventario.comparar(primeira, segunda)
    assert inventario.zerado(comparacao), [linha for linha in comparacao if not linha["igual"]]
    assert primeira["hash_geral"] == segunda["hash_geral"]


@pytest.mark.parametrize("escala", [1, 1.5, 2])
def test_escala_do_perfil_vira_o_devicepixelratio_que_o_site_ve(playwright, escala: float):
    coletado = _coletar(playwright, _escala_do_perfil(escala))
    assert coletado["itens"]["tela"]["valor"]["devicePixelRatio"] == escala


def test_escala_diferente_aparece_no_diff_so_na_tela_e_igual_forca_o_zero(playwright):
    retina = _coletar(playwright, _escala_do_perfil(2))
    comum = _coletar(playwright, _escala_do_perfil(1))
    diferentes = [l for l in inventario.comparar(retina, comum) if not l["igual"] and not l["informativo"]]
    assert "tela" in [l["item"] for l in diferentes]
    tela = next(l for l in diferentes if l["item"] == "tela")
    assert ("devicePixelRatio", 2, 1) in tela["diferencas"]
    outra_vez = _coletar(playwright, _escala_do_perfil(1))
    assert inventario.zerado(inventario.comparar(comum, outra_vez))
