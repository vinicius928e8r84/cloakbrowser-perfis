from __future__ import annotations

import logging
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from backend import chave_da_ia, chaveiro, settings_store, versao_combinada
from backend.tests.test_emprestimo import Macs, ReposFalsos

CHAVE = "chave-fake-da-ia-ABCDEFGHIJKLMNOPQRSTUVWXYZ-0123456789"
ROTA = "/api/ia/chave"


class Chaveiros:
    def __init__(self, macs: Macs, monkeypatch: pytest.MonkeyPatch):
        self.macs = macs
        self.guardado: dict[str, str] = {}
        monkeypatch.setattr(chaveiro, "ler_chave_da_ia", lambda: self.guardado.get(macs.nome))
        monkeypatch.setattr(chaveiro, "gravar_chave_da_ia", lambda chave: self.guardado.__setitem__(macs.nome, chave))


@pytest.fixture()
def dois_macs(app_client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    macs = Macs(tmp_path, monkeypatch, ReposFalsos())
    macs.entrar("Mac A")
    return macs, Chaveiros(macs, monkeypatch), app_client


def test_a_chave_colada_vai_para_o_servidor_e_o_keychain_e_a_tela_so_sabe_que_existe(dois_macs, caplog):
    macs, chaveiros, client = dois_macs
    caplog.set_level(logging.DEBUG)

    assert client.get("/api/ia").json() == {"chave_guardada": False}
    colar = client.put(ROTA, json={"chave": f"  {CHAVE}\n"})
    situacao = client.get("/api/ia")

    assert colar.status_code == 200 and colar.json() == {"chave_guardada": True}
    assert situacao.json() == {"chave_guardada": True}
    assert CHAVE not in colar.text and CHAVE not in situacao.text
    assert chaveiros.guardado["Mac A"] == CHAVE
    assert (macs.servidor / chave_da_ia.REGISTRO).read_text(encoding="utf-8") == CHAVE
    assert CHAVE not in caplog.text
    assert CHAVE.encode() not in settings_store._settings_path().read_bytes()


def test_o_outro_mac_recebe_a_chave_sozinho(dois_macs):
    macs, chaveiros, client = dois_macs
    assert client.put(ROTA, json={"chave": CHAVE}).status_code == 200

    macs.entrar("Mac B")

    assert chaveiros.guardado.get("Mac B") is None
    assert chave_da_ia.obter() == CHAVE
    assert chaveiros.guardado["Mac B"] == CHAVE
    assert client.get("/api/ia").json() == {"chave_guardada": True}


def test_chave_que_nao_parece_chave_e_recusada_sem_repetir_o_que_foi_colado(dois_macs):
    _, chaveiros, client = dois_macs
    lixo = "isto tem espaço no meio e é longo o bastante"

    for texto in ("", "curta", lixo, "x" * 400):
        resposta = client.put(ROTA, json={"chave": texto})
        assert resposta.status_code == 400
        assert resposta.json()["detail"] == chave_da_ia.CHAVE_INVALIDA
        assert texto not in resposta.text or texto == ""
    assert chaveiros.guardado == {}
    assert client.get("/api/ia").json() == {"chave_guardada": False}


def test_servidor_fora_do_ar_nao_guarda_nada_pela_metade(dois_macs, monkeypatch: pytest.MonkeyPatch):
    macs, chaveiros, client = dois_macs

    def quebrado(*_):
        raise chave_da_ia.ErroDeTransporte("fora do ar")

    monkeypatch.setattr(macs.transporte, "gravar", quebrado)

    resposta = client.put(ROTA, json={"chave": CHAVE})

    assert resposta.status_code == 400 and resposta.json()["detail"] == chave_da_ia.SEM_SERVIDOR
    assert chaveiros.guardado == {}
    assert CHAVE not in resposta.text


def test_sem_compartilhamento_e_sem_keychain_diz_que_nao_tem_onde_guardar(dois_macs, monkeypatch: pytest.MonkeyPatch):
    _, _, client = dois_macs
    versao_combinada.ligar(False)

    def sem_keychain(_chave):
        raise chaveiro.SemChaveiro("só existe no Mac")

    monkeypatch.setattr(chaveiro, "gravar_chave_da_ia", sem_keychain)

    resposta = client.put(ROTA, json={"chave": CHAVE})

    assert resposta.status_code == 400 and resposta.json()["detail"] == chave_da_ia.SEM_ONDE_GUARDAR
    assert CHAVE not in resposta.text


def test_servidor_ilegivel_ou_sem_chave_cai_na_do_keychain(dois_macs):
    macs, chaveiros, _ = dois_macs
    chaveiros.guardado["Mac A"] = CHAVE

    assert chave_da_ia.obter() == CHAVE
    macs.transporte.gravar(chave_da_ia.REGISTRO, b"\xff\xfe")
    assert chave_da_ia.obter() == CHAVE
