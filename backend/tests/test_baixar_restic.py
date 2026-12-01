import bz2
import hashlib
import io
import sys
import zipfile
from pathlib import Path

import pytest

from backend import restic_versao
from scripts import baixar_restic


def _somas_de(nome: str, dados: bytes) -> dict:
    return {"linux-amd64": (nome, hashlib.sha256(dados).hexdigest())}


def test_baixa_confere_a_soma_e_deixa_o_executavel(tmp_path: Path):
    dados = bz2.compress(b"programa de mentira")
    somas = _somas_de("restic_x_linux_amd64.bz2", dados)
    pedidos = []

    def abrir(url):
        pedidos.append(url)
        return io.BytesIO(dados)

    caminho = baixar_restic.baixar("linux-amd64", tmp_path / "saida", abrir, somas)

    assert caminho == tmp_path / "saida" / "restic"
    assert caminho.read_bytes() == b"programa de mentira"
    assert pedidos == [restic_versao.URL_BASE + "restic_x_linux_amd64.bz2"]


@pytest.mark.skipif(sys.platform == "win32", reason="o Windows não tem bit de execução")
def test_o_arquivo_baixado_e_executavel(tmp_path: Path):
    dados = bz2.compress(b"programa de mentira")
    somas = _somas_de("restic_x_linux_amd64.bz2", dados)

    caminho = baixar_restic.baixar("linux-amd64", tmp_path, lambda url: io.BytesIO(dados), somas)

    assert caminho.stat().st_mode & 0o111


def test_recusa_arquivo_com_soma_diferente(tmp_path: Path):
    dados = bz2.compress(b"programa de mentira")
    somas = _somas_de("restic_x_linux_amd64.bz2", dados)

    with pytest.raises(baixar_restic.ErroDeDownload, match="soma"):
        baixar_restic.baixar("linux-amd64", tmp_path, lambda url: io.BytesIO(dados + b"x"), somas)

    assert not (tmp_path / "restic").exists()


def test_windows_vem_em_zip(tmp_path: Path):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zf:
        zf.writestr("restic_x_windows_amd64.exe", b"exe de mentira")
    dados = buffer.getvalue()
    somas = {"windows-amd64": ("restic_x_windows_amd64.zip", hashlib.sha256(dados).hexdigest())}

    caminho = baixar_restic.baixar("windows-amd64", tmp_path, lambda url: io.BytesIO(dados), somas)

    assert caminho.name == "restic.exe"
    assert caminho.read_bytes() == b"exe de mentira"


def test_plataforma_desconhecida_e_recusada(tmp_path: Path):
    with pytest.raises(baixar_restic.ErroDeDownload, match="plataforma"):
        baixar_restic.baixar("plan9-mips", tmp_path)


def test_tabela_traz_a_versao_exata_em_todos_os_arquivos():
    assert restic_versao.VERSAO.count(".") == 2
    for nome, soma in restic_versao.ARQUIVOS.values():
        assert f"_{restic_versao.VERSAO}_" in nome
        assert len(soma) == 64
