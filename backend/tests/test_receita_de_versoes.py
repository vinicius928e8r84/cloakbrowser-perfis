import os
import re
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
RECEITA = (RAIZ / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
SEM_COMENTARIOS = "\n".join(
    linha for linha in RECEITA.splitlines() if not linha.lstrip().startswith("#")
)


def _trabalhos() -> list[str]:
    depois = RECEITA.split("\njobs:\n", 1)[1]
    return re.findall(r"^  ([a-z][a-z0-9-]*):\s*$", depois, flags=re.M)


def _passo_da_versao() -> str:
    bloco = RECEITA.split("      - id: v\n        run: |\n", 1)[1]
    return textwrap.dedent(bloco.split("\n\n", 1)[0])


def _rodar_passo(tmp_path: Path, etiqueta: str) -> tuple[int, str]:
    saida = tmp_path / "saida"
    saida.write_text("")
    ambiente = {
        **os.environ,
        "GITHUB_REF_TYPE": "tag",
        "GITHUB_REF_NAME": etiqueta,
        "GITHUB_OUTPUT": str(saida),
    }
    r = subprocess.run(
        ["bash", "-e", "-c", _passo_da_versao()],
        env=ambiente,
        capture_output=True,
        text=True,
    )
    return r.returncode, saida.read_text()


def test_a_receita_so_monta_o_dmg_do_mac():
    assert _trabalhos() == ["version", "build-mac", "universal", "release"]
    for sobra in ("windows", "docker", "inno", "setup.exe", "buildx", "DOCKERHUB"):
        assert sobra.lower() not in SEM_COMENTARIOS.lower(), sobra


def test_a_receita_publica_o_dmg_e_a_soma_de_conferencia():
    assert "dist/*-universal.dmg dist/SHA256SUMS" in RECEITA
    assert ".exe" not in RECEITA


def test_o_mac_recebe_a_versao_da_etiqueta():
    montagem = RECEITA.split("  build-mac:", 1)[1].split("  universal:", 1)[0]
    assert "CB_VERSION: ${{ needs.version.outputs.version }}" in montagem


sem_bash = pytest.mark.skipif(sys.platform == "win32", reason="o passo roda em bash, no Linux")


@sem_bash
@pytest.mark.parametrize(
    "etiqueta", ["v1.0.0", "v1.2.3", "v10.0.1", "v1.0.0-teste.1", "v2.0.0-teste.12"]
)
def test_etiqueta_valida_passa(tmp_path, etiqueta):
    codigo, saida = _rodar_passo(tmp_path, etiqueta)
    assert codigo == 0
    assert saida.strip() == f"version={etiqueta}"


@sem_bash
@pytest.mark.parametrize(
    "etiqueta",
    ["v0.2.2", "v0.9.0", "v1.0", "1.0.0", "v1.0.0-rc.1", "v1.0.0-teste", "v1.0.0-teste.0", "v01.0.0", "v1.0.0 "],
)
def test_etiqueta_fora_da_numeracao_propria_para(tmp_path, etiqueta):
    codigo, saida = _rodar_passo(tmp_path, etiqueta)
    assert codigo != 0
    assert saida == ""


def test_etiqueta_de_teste_sai_como_pre_versao():
    assert "--prerelease" in RECEITA
    assert '[[ "$VER" == *-teste.* ]]' in RECEITA


def test_notas_em_portugues_explicam_abrir_mesmo_assim():
    notas = (RAIZ / "packaging" / "notas-da-versao.md").read_text(encoding="utf-8")
    assert "Ajustes do Sistema → Privacidade e Segurança" in notas
    assert "Abrir mesmo assim" in notas
    assert "@VERSAO@" in notas
    assert "packaging/notas-da-versao.md" in RECEITA


def test_a_trava_das_acoes_nao_guarda_o_que_a_receita_nao_usa():
    trava = (RAIZ / ".github" / "workflows" / "actions.lock").read_text(encoding="utf-8")
    assert "docker/" not in trava
