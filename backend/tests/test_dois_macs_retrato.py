from __future__ import annotations

import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="o retrato roda no Mac, pelo SSH")

RETRATO = Path(__file__).resolve().parents[2] / "scripts" / "dois_macs" / "retrato.sh"

SECURITY_FALSO = """#!/bin/bash
while [ $# -gt 0 ]; do
    case "$1" in
        -s) servico=$2; shift 2 ;;
        *) shift ;;
    esac
done
grep -qxF "$servico" "$CB_ITENS" 2>/dev/null && exit 0
exit 44
"""


def executavel(caminho: Path, texto: str) -> None:
    caminho.write_text(texto)
    caminho.chmod(caminho.stat().st_mode | stat.S_IXUSR)


def retrato(tmp_path: Path, itens: list[str] | None = None) -> dict[str, str]:
    casa = tmp_path / "casa"
    casa.mkdir(exist_ok=True)
    falsos = tmp_path / "falsos"
    falsos.mkdir(exist_ok=True)
    executavel(falsos / "security", SECURITY_FALSO)
    (tmp_path / "itens").write_text("".join(f"{item}\n" for item in itens or []))
    ambiente = {
        **os.environ,
        "HOME": str(casa),
        "PATH": f"{falsos}:{os.environ['PATH']}",
        "CB_ITENS": str(tmp_path / "itens"),
    }
    feito = subprocess.run(["bash", str(RETRATO)], capture_output=True, text=True, env=ambiente, check=True)
    linhas = {}
    for linha in feito.stdout.splitlines():
        chave, _, valor = linha.partition(": ")
        linhas.setdefault(chave, valor)
        if chave == "chaveiro":
            linhas[valor] = valor
    return linhas


def casa(tmp_path: Path) -> Path:
    pasta = tmp_path / "casa"
    pasta.mkdir(exist_ok=True)
    return pasta


def test_usuario_sem_nada_do_manager(tmp_path):
    linhas = retrato(tmp_path)
    assert linhas["app em /Applications"] == "não existe"
    assert linhas["dados de uso"] == "não existe"
    assert linhas["~/.cloakbrowser"] == "não existe"
    assert linhas["~/Library/WebKit/dev.cloakbrowser.manager"] == "não existe"
    assert "sem CloakBrowser Manager: senha do restic" in linhas
    assert "sem Chromium Safe Storage" in linhas
    assert linhas["pasta do teste ~/cb-teste-dois-macs"] == "não existe"


def test_ve_os_itens_do_chaveiro_sem_imprimir_segredo(tmp_path):
    linhas = retrato(tmp_path, ["Chromium Safe Storage"])
    assert "TEM Chromium Safe Storage" in linhas
    assert "sem CloakBrowser Manager: senha do restic" in linhas


def test_denials_fica_a_parte_do_resto_do_cloakbrowser(tmp_path):
    cache = casa(tmp_path) / ".cloakbrowser"
    (cache / "chromium-1").mkdir(parents=True)
    (cache / "chromium-1" / "binario").write_text("navegador")
    (cache / "license.key").write_text("segredo-que-nao-aparece")
    antes = retrato(tmp_path)
    assert antes["~/.cloakbrowser/denials"] == "não existe"
    assert antes["~/.cloakbrowser fora de denials"].startswith("2 arquivos, conteúdo ")

    (cache / "denials").mkdir()
    (cache / "denials" / "abc.json").write_text("{}")
    depois = retrato(tmp_path)
    assert depois["~/.cloakbrowser/denials"] == "./abc.json"
    assert depois["~/.cloakbrowser fora de denials"] == antes["~/.cloakbrowser fora de denials"]

    (cache / "license.key").write_text("outra")
    mudou = retrato(tmp_path)
    assert mudou["~/.cloakbrowser fora de denials"] != antes["~/.cloakbrowser fora de denials"]
    assert "segredo" not in "".join(mudou.values())


def test_dados_de_uso_mudam_o_resumo_e_contam_perfis(tmp_path):
    dados = casa(tmp_path) / "Library" / "Application Support" / "CloakBrowser Manager"
    (dados / "profiles" / "um").mkdir(parents=True)
    (dados / "profiles" / "dois").mkdir()
    (dados / "profiles.db").write_text("banco")
    antes = retrato(tmp_path)
    assert antes["perfis de uso"] == "2"
    assert antes["ponteiro da pasta de dados"] == "não existe"
    (dados / "profiles" / "um" / "Cookies").write_text("x")
    assert retrato(tmp_path)["dados de uso"] != antes["dados de uso"]


def test_a_linha_do_teste_no_authorized_keys_nao_muda_o_retrato(tmp_path):
    ssh = casa(tmp_path) / ".ssh"
    ssh.mkdir()
    chaves = ssh / "authorized_keys"
    chaves.write_text("ssh-ed25519 AAAA outra@exemplo\n")
    antes = retrato(tmp_path)["authorized_keys sem a linha do teste"]
    chaves.write_text('ssh-ed25519 AAAA outra@exemplo\nfrom="192.0.2.10",restrict ssh-ed25519 BBBB cb-teste-dois-macs\n')
    assert retrato(tmp_path)["authorized_keys sem a linha do teste"] == antes
    chaves.write_text("ssh-ed25519 AAAA outra@exemplo\nssh-ed25519 CCCC nova@exemplo\n")
    assert retrato(tmp_path)["authorized_keys sem a linha do teste"] != antes


def test_recusa_argumento():
    feito = subprocess.run(["bash", str(RETRATO), "x"], check=False, capture_output=True, text=True)
    assert feito.returncode == 64
    assert "Não leva argumentos" in feito.stderr
