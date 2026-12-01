from __future__ import annotations

import os
import time
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from backend import listas_registro
from backend.servidor_transporte import ErroDeTransporte, TransporteLocal
from backend.tests.sftp_sobre_pasta import SftpSobrePasta
from backend.tests.test_listas_comuns import Macs, listas, site

SALVANDO = "Outro Mac está salvando as listas agora."


@pytest.fixture(params=["local", "sftp"])
def macs(request, app_client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Macs:
    macs = Macs(tmp_path, monkeypatch, app_client)
    if request.param == "sftp":
        macs.sftp = SftpSobrePasta(macs.pasta)
    macs.entrar("Mac A")
    macs.ler()
    return macs


def pasta_da_versao(macs: Macs, numero: int) -> Path:
    return macs.pasta / "comum" / "aquecimento" / f"v{numero:06d}"


def envelhecer(pasta: Path, segundos: float) -> None:
    quando = time.time() - segundos
    os.utime(pasta, (quando, quando))


def deixar_vazia(macs: Macs, numero: int, idade: float) -> Path:
    pasta = pasta_da_versao(macs, numero)
    pasta.mkdir()
    envelhecer(pasta, idade)
    return pasta


def test_versao_vazia_velha_conta_como_abandonada_e_o_salvar_segue(macs: Macs):
    deixar_vazia(macs, 2, listas_registro.PRAZO_DA_RESERVA + 600)

    lida = macs.ler()
    assert lida["estado"] == "ok"
    assert lida["versao"] == 1

    salvou = macs.salvar(1, listas([site("uol.com.br")]))

    assert salvou.status_code == 200
    assert salvou.json()["versao"] == 3
    assert macs.ler()["versao"] == 3
    assert macs.nomes_no_servidor() == ["v000001", "v000002", "v000003"]
    assert list(pasta_da_versao(macs, 2).iterdir()) == []


def test_versao_vazia_recente_continua_sendo_outro_mac_salvando(macs: Macs):
    deixar_vazia(macs, 2, 5)

    assert macs.ler()["versao"] == 1
    recusa = macs.salvar(1, listas([site("uol.com.br")]))

    assert recusa.status_code == 409
    assert SALVANDO in recusa.json()["detail"]
    assert macs.nomes_no_servidor() == ["v000001", "v000002"]


def test_lista_estragada_na_ultima_versao_conta_como_abandonada(macs: Macs):
    pasta = deixar_vazia(macs, 2, 5)
    (pasta / "lista.json").write_text("{isto não é json", encoding="utf-8")

    assert macs.ler()["versao"] == 1
    salvou = macs.salvar(1, listas([site("uol.com.br")]))

    assert salvou.status_code == 200
    assert salvou.json()["versao"] == 3
    assert (pasta / "lista.json").read_text(encoding="utf-8") == "{isto não é json"
    assert macs.nomes_no_servidor() == ["v000001", "v000002", "v000003"]


def test_so_a_versao_mais_nova_vale_quando_a_tela_esta_velha(macs: Macs):
    deixar_vazia(macs, 3, listas_registro.PRAZO_DA_RESERVA + 600)
    macs.entrar("Mac B")
    assert macs.salvar(1, listas([site("bbc.com/news")])).status_code == 200

    macs.entrar("Mac A")
    recusa = macs.salvar(1, listas([site("uol.com.br")]))

    assert recusa.status_code == 409
    assert "Mac B mudou as listas às" in recusa.json()["detail"]


def _falha(*_args, **_kwargs):
    raise ErroDeTransporte("caiu")


def test_falha_ao_gravar_e_ao_liberar_nao_trava_os_macs_para_sempre(macs: Macs, monkeypatch: pytest.MonkeyPatch):
    with monkeypatch.context() as quebra:
        if macs.sftp:
            macs.sftp.put_falha = macs.sftp.rmdir_falha = True
        else:
            quebra.setattr(TransporteLocal, "gravar", _falha)
            quebra.setattr(TransporteLocal, "remover_pasta_vazia", lambda *_a: None)
        primeira = macs.salvar(1, listas([site("uol.com.br")]))
    if macs.sftp:
        macs.sftp.put_falha = macs.sftp.rmdir_falha = False
    assert primeira.status_code == 502
    assert list(pasta_da_versao(macs, 2).iterdir()) == []

    macs.entrar("Mac B")
    assert macs.salvar(1, listas([site("bbc.com/news")])).status_code == 409
    envelhecer(pasta_da_versao(macs, 2), listas_registro.PRAZO_DA_RESERVA + 600)

    macs.entrar("Mac A")
    assert macs.salvar(1, listas([site("uol.com.br")])).status_code == 200
    macs.entrar("Mac B")
    assert macs.ler()["versao"] == 3


def test_so_pastas_abandonadas_o_proximo_mac_semeia_acima_delas(macs: Macs):
    (pasta_da_versao(macs, 1) / "lista.json").unlink()
    envelhecer(pasta_da_versao(macs, 1), listas_registro.PRAZO_DA_RESERVA + 600)

    lida = macs.ler()

    assert lida["estado"] == "ok"
    assert lida["versao"] == 2
    assert macs.nomes_no_servidor() == ["v000001", "v000002"]


def test_unica_versao_estragada_continua_ilegivel_e_nada_e_gravado(macs: Macs):
    (pasta_da_versao(macs, 1) / "lista.json").write_text("{", encoding="utf-8")

    lida = macs.ler()

    assert lida["estado"] == "sem_servidor"
    assert macs.nomes_no_servidor() == ["v000001"]


def test_primeira_versao_ainda_vazia_e_recente_e_outro_mac_preparando(macs: Macs):
    (pasta_da_versao(macs, 1) / "lista.json").unlink()

    lida = macs.ler()

    assert lida["estado"] == "sem_servidor"
    assert "preparando as listas agora" in lida["mensagem"]
    assert macs.nomes_no_servidor() == ["v000001"]
