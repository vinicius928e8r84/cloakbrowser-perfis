import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from backend import barra_mac as mac, barra_perfil as barra


def test_nome_em_uma_linha():
    assert mac.nome_visivel("  [Loja]  São Paulo\n#21\u202e") == "[Loja] São Paulo #21"
    assert len(mac.nome_visivel("x" * 1000)) == 180


def test_ancora_na_marca_em_outra_tela_e_preserva_o_endereco():
    janela = dict(X=-1920, Y=-258, Width=1920, Height=1050)
    x, y, largura, altura = mac.posicao(janela, 1080)
    assert (x, y + altura / 2) == (-1920 + 124, 1080 + 258 - 63)
    assert largura == 146
    assert x + largura < -1920 + 276
    janela.update(Width=700, X=50, Y=30)
    x, y, largura, altura = mac.posicao(janela, 1080)
    assert x == 50 + 124
    assert largura == 146
    assert x + largura < 50 + 276


def test_posicao_independe_do_mouse_e_preserva_janela_pequena():
    janela = dict(X=200, Y=60, Width=1050, Height=700)
    assert mac.posicao(janela, 1080) == (324, 945, 146, 24)
    assert mac.posicao(dict(janela, Height=200), 1080) is None
    janela["Width"] = 420
    assert mac.posicao(janela, 1080) is None


@pytest.mark.parametrize("marca,inicio", [(None, 126), (0, 126), (82, 206), (98, 222)])
def test_faixa_preserva_indicador_e_termina_antes_dos_botoes(marca, inicio):
    janela = dict(X=-1050, Y=60, Width=1050, Height=700)
    x, y, largura, altura = mac.faixa_endereco(janela, marca)
    assert (x, y, altura) == (-1050 + inicio, 111, 24)
    assert x + largura == -190
    assert x + largura > -1050 + 124 + 146


def test_sem_permissao_nao_captura_nem_pede_acesso():
    q = MagicMock()
    q.CGPreflightScreenCaptureAccess.return_value = False
    assert mac.ler_faixa(q, 72, (126, 51, 600, 24)) is None
    q.CGWindowListCreateImage.assert_not_called()
    q.CGRequestScreenCaptureAccess.assert_not_called()


def test_limita_imagem_a_faixa_da_janela_do_perfil():
    q = MagicMock(kCGWindowListOptionIncludingWindow=8, kCGWindowImageBoundsIgnoreFraming=1,
                  kCGWindowImageBestResolution=4)
    faixa = (126, 51, 600, 24)
    assert mac.ler_faixa(q, 72, faixa) is q.CGWindowListCreateImage.return_value
    q.CGRectMake.assert_called_once_with(*faixa)
    q.CGWindowListCreateImage.assert_called_once_with(q.CGRectMake.return_value, 8, 72, 5)


@pytest.mark.parametrize("escala", [1, 2])
def test_icone_de_informacao_e_lupa_nao_sao_a_marca(escala):
    bitmap = MagicMock()
    pixels = {(10, 11), (13, 12), (12, 6), (8, 8), (6, 12), (9, 16), (16, 15), (17, 11)}

    def cor(x, y):
        claro = (x // escala, y // escala) in pixels
        return SimpleNamespace(greenComponent=lambda: 0.89 if claro else 0.24)

    bitmap.colorAtX_y_.side_effect = cor
    assert mac.logo_chrome(bitmap, escala)
    pixels.difference_update({(10, 11), (13, 12)})
    assert not mac.logo_chrome(bitmap, escala)
    pixels.clear()
    assert not mac.logo_chrome(bitmap, escala)


def test_atualiza_aba_sem_mover_o_nome_e_descarta_imagem_na_falha():
    e = mac.Etiqueta.__new__(mac.Etiqueta)
    e.ultimo = None
    e.kit = MagicMock()
    e.painel, e.endereco, e.base = MagicMock(), MagicMock(), MagicMock()
    e.apresentar = MagicMock()
    e.destino = MagicMock(return_value=("Loja", (124, 945, 146, 24), 62, (126, 111, 600, 24), True))
    e.exibir_endereco = MagicMock(side_effect=[600, 600, 0, 600, None])
    e.atualizar(None)
    e.atualizar(None)
    e.apresentar.assert_called_once_with("Loja", 146)
    assert e.exibir_endereco.call_count == 2
    e.painel.orderOut_.assert_not_called()
    e.atualizar(None)
    e.endereco.setHidden_.assert_called_with(True)
    e.base.setHidden_.assert_called_with(True)
    e.atualizar(None)
    e.endereco.setHidden_.assert_called_with(False)
    e.atualizar(None)
    e.painel.orderOut_.assert_called_once_with(None)
    e.endereco.setImage_.assert_called_with(None)
    assert e.ultimo is None


@pytest.fixture()
def processo(monkeypatch):
    monkeypatch.setattr(barra, "sys", SimpleNamespace(platform="darwin", executable="app", frozen=True))
    monkeypatch.setattr(barra, "_perfis", {})
    monkeypatch.setattr(barra, "_processo", None)
    iniciar = MagicMock()
    iniciar.return_value.poll.return_value = None
    monkeypatch.setattr(barra, "subprocess", SimpleNamespace(Popen=iniciar, PIPE=-1))
    return iniciar


def test_uma_etiqueta_para_dois_perfis_e_encerramento(processo, tmp_path):
    a, b = (str((tmp_path / nome).resolve()) for nome in ("A", "B"))
    barra.registrar(a, "Loja 1")
    barra.registrar(b, "São Paulo")
    processo.assert_called_once()
    assert processo.call_args.args[0] == ["app", "--barra-perfil"]
    canal = processo.return_value.stdin
    assert json.loads(canal.write.call_args.args[0]) == {a: ["Loja 1", 0], b: ["São Paulo", 0]}
    barra.registrar(a, None)
    assert json.loads(canal.write.call_args.args[0]) == {b: ["São Paulo", 0]}
    canal.close.assert_not_called()
    barra.registrar(b, None)
    canal.close.assert_called_once()
    assert barra._processo is None


def test_falha_do_auxiliar_nao_impede_a_abertura(processo, tmp_path):
    processo.side_effect = OSError("indisponível")
    barra.registrar(tmp_path / "A", "Loja")
    barra.registrar(tmp_path / "A", None)
    assert barra._perfis == {}
    assert barra._processo is None


def test_paginas_sem_marca_e_janelas_mistas_preservam_o_dominio():
    interna = SimpleNamespace(url="chrome://settings/privacy")
    site = SimpleNamespace(url="https://example.org/chrome://settings/")
    nova = SimpleNamespace(url="chrome://newtab/")
    assert barra.largura_marca("Chromium", [interna]) == 98
    assert barra.largura_marca("Chromium", [interna, site]) == 0
    assert barra.largura_marca("Google Chrome for Testing", [interna, site]) is None
    assert barra.largura_marca("Google Chrome for Testing", [site, nova]) == 0
    assert barra.largura_marca("Chromium", [nova]) == 0
    assert barra.largura_marca("Outro", [interna]) == 0
    assert barra.largura_marca("Chromium", []) == 0


async def test_mudanca_de_pagina_sem_enviar_endereco_ao_auxiliar(processo, tmp_path):
    app = str((tmp_path / "Google Chrome for Testing").resolve())
    pagina = MagicMock(url="chrome://settings/")
    contexto = MagicMock(pages=[pagina])
    barra.registrar(app, "Perfil")
    await barra.acompanhar(contexto, app)
    escrever = processo.return_value.stdin.write
    assert json.loads(escrever.call_args.args[0]) == {app: ["Perfil", 146]}
    navegar = dict(c.args for c in pagina.on.call_args_list)["framenavigated"]
    pagina.url = "https://example.org/"
    await navegar(None)
    assert json.loads(escrever.call_args.args[0]) == {app: ["Perfil", 0]}
    barra.registrar(app, None)
    pagina.url = "chrome://settings/"
    await navegar(None)
    assert not barra._perfis
