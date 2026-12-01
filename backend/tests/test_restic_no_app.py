import re
import subprocess
import sys
from pathlib import Path

import pytest

from backend import restic_versao
from backend.servidor_restic import ErroRestic, conferir_versao, localizar_restic

RAIZ = Path(__file__).resolve().parents[2]


def ler(relativo: str) -> str:
    return (RAIZ / relativo).read_text(encoding="utf-8")


def test_o_app_do_mac_leva_o_restic_que_o_script_baixa():
    spec = ler("packaging/manager.spec")

    assert 'ROOT / "build_restic" / "restic"' in spec
    assert 'binaries.append((str(restic_bin), "restic"))' in spec


def test_a_receita_do_mac_baixa_cada_arquitetura_e_confere_a_versao_dentro_do_app():
    receita = ler("packaging/build_macos.sh")

    assert "darwin-arm64" in receita
    assert "darwin-amd64" in receita
    assert "scripts.baixar_restic" in receita
    assert "from backend.restic_versao import VERSAO" in receita
    assert 'grep -q "^restic $RESTIC_VERSAO "' in receita


def test_a_versao_do_restic_aparece_so_na_tabela():
    fora_da_tabela = []
    for relativo in (
        "packaging/build_macos.sh",
        "packaging/manager.spec",
        "scripts/baixar_restic.py",
        "backend/servidor_restic.py",
        ".github/workflows/ci.yml",
    ):
        if re.search(r"\b0\.\d{2}\.\d+\b", ler(relativo)):
            fora_da_tabela.append(relativo)

    assert fora_da_tabela == []


def test_restic_de_outra_versao_e_recusado(tmp_path: Path):
    falso = tmp_path / "restic"
    falso.write_text("#!/bin/sh\necho 'restic 0.1.0 compiled with go'\n")
    falso.chmod(0o755)
    if sys.platform == "win32":
        pytest.skip("script de shell")

    with pytest.raises(ErroRestic, match=restic_versao.VERSAO):
        conferir_versao(falso)


def test_restic_que_o_manager_acha_e_a_versao_exata():
    if sys.platform == "win32":
        pytest.skip("o compartilhamento entre Macs não roda no Windows")

    executavel = localizar_restic()
    feito = subprocess.run([str(executavel), "version"], capture_output=True, text=True, check=True)

    assert feito.stdout.startswith(f"restic {restic_versao.VERSAO} ")
