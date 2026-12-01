from __future__ import annotations

import subprocess
import sys
from types import SimpleNamespace

import pytest

from backend import chaveiro


@pytest.fixture()
def no_mac(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    chamadas: list[list[str]] = []
    respostas: list[SimpleNamespace] = []

    def falso(comando, **_):
        chamadas.append(comando)
        return respostas.pop(0)

    monkeypatch.setattr(chaveiro.subprocess, "run", falso)
    return chamadas, respostas


def test_fora_do_mac_diz_que_o_keychain_so_existe_no_mac(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(sys, "platform", "linux")
    with pytest.raises(chaveiro.SemChaveiro, match="só existe no Mac"):
        chaveiro.ler_senha()


def test_a_senha_tem_item_proprio_e_nunca_o_safe_storage(no_mac):
    chamadas, respostas = no_mac
    respostas += [SimpleNamespace(returncode=0, stdout="", stderr=""), SimpleNamespace(returncode=0, stdout="abc\n", stderr="")]

    chaveiro.gravar_senha("abc")
    assert chaveiro.ler_senha() == "abc"

    assert all("Safe Storage" not in parte for comando in chamadas for parte in comando)
    assert chamadas[0][:2] == ["security", "add-generic-password"]
    assert chamadas[1][:2] == ["security", "find-generic-password"]
    assert chaveiro.SERVICO in chamadas[0] and chaveiro.SERVICO in chamadas[1]


def test_item_que_nao_existe_e_sem_senha_e_outro_erro_avisa(no_mac):
    _, respostas = no_mac
    respostas += [SimpleNamespace(returncode=44, stdout="", stderr=""), SimpleNamespace(returncode=1, stdout="", stderr="x")]

    assert chaveiro.ler_senha() is None
    with pytest.raises(chaveiro.SemChaveiro):
        chaveiro.ler_senha()


def test_security_que_nao_roda_vira_erro_em_portugues(no_mac, monkeypatch: pytest.MonkeyPatch):
    def quebrado(*_, **__):
        raise subprocess.SubprocessError("x")

    monkeypatch.setattr(chaveiro.subprocess, "run", quebrado)
    with pytest.raises(chaveiro.SemChaveiro, match="Keychain"):
        chaveiro.gravar_senha("abc")
