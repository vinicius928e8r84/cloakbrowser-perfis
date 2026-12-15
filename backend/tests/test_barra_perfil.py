import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from backend import barra_mac as mac, barra_perfil as barra


def test_nome_em_uma_linha():
    assert mac.nome_visivel("  [Loja]  São Paulo\n#21\u202e") == "[Loja] São Paulo #21"
    assert len(mac.nome_visivel("x" * 1000)) == 180


def test_ancora_na_barra_em_outra_tela_e_limita_nomes_longos():
    janela = dict(X=-1920, Y=-258, Width=1920, Height=1050)
    x, y, largura, altura = mac.posicao(janela, 1200, (-800, 300), 1080)
    assert (x + largura, y + altura / 2) == (-238, 1080 + 258 - 63)
    assert largura == 264
    janela.update(Width=700, X=50, Y=30)
    x, y, largura, altura = mac.posicao(janela, 1200, (100, 240), 1080)
    assert x >= 50 + 370
    assert 100 < largura < 160
    assert x + largura <= 750 - 155


def test_esconde_ao_usar_a_barra_ou_em_janela_pequena():
    janela = dict(X=200, Y=60, Width=1050, Height=700)
    assert mac.posicao(janela, 134, (540, 124), 1080) is None
    assert mac.posicao(janela, 134, (50, 124), 1080) is not None
    janela["Width"] = 420
    assert mac.posicao(janela, 134, (540, 450), 1080) is None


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
    assert json.loads(canal.write.call_args.args[0]) == {a: "Loja 1", b: "São Paulo"}
    barra.registrar(a, None)
    assert json.loads(canal.write.call_args.args[0]) == {b: "São Paulo"}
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
