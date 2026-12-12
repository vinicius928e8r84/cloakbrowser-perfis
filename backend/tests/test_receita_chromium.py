from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from scripts.chromium import receita

VERSAO = "146.0.7680.177"
EXE = "Chrome-bin/chrome.exe"
DLL = "Chrome-bin/{chromium}/chrome.dll"


def _receita(exe: str = "", dll: str = "") -> dict:
    return {"chromium": VERSAO, "depot_tools": "", "conferencia": {"windows-x64": {EXE: exe, DLL: dll}}}


def _pacote(pasta: Path) -> tuple[str, str]:
    (pasta / "Chrome-bin" / VERSAO).mkdir(parents=True)
    (pasta / "Chrome-bin" / "chrome.exe").write_bytes(b"exe")
    (pasta / "Chrome-bin" / VERSAO / "chrome.dll").write_bytes(b"dll")
    return hashlib.sha256(b"exe").hexdigest(), hashlib.sha256(b"dll").hexdigest()


def test_receita_do_repo_tem_os_alvos_dos_scripts_e_a_versao():
    dados = receita.ler_receita()
    assert set(dados["conferencia"]) == set(receita.PROCESSADOR)
    assert receita.valor("chromium", dados).count(".") == 3
    with pytest.raises(receita.Recusa):
        receita.valor("outra", dados)


def test_args_acrescenta_o_processador_do_alvo(tmp_path):
    base = tmp_path / "base.gn"
    base.write_text("is_debug = false\n", encoding="utf-8")
    escrito = receita.escrever_args("macos-arm64", tmp_path / "out" / "Manager", base)
    assert escrito.read_text(encoding="utf-8") == 'is_debug = false\ntarget_cpu = "arm64"\n'
    with pytest.raises(receita.Recusa):
        receita.escrever_args("linux-x64", tmp_path / "out", base)


def test_args_da_receita_nao_fixa_processador():
    assert "target_cpu" not in receita.ARGS_DA_RECEITA.read_text(encoding="utf-8")


def test_conferir_sem_sha256_gravado_recusa(tmp_path):
    _pacote(tmp_path)
    with pytest.raises(receita.Recusa, match="gravar"):
        receita.conferir("windows-x64", tmp_path, _receita())


def test_conferir_pacote_igual_e_diferente(tmp_path):
    exe, dll = _pacote(tmp_path)
    certo, linhas = receita.conferir("windows-x64", tmp_path, _receita(exe, dll))
    assert certo and len(linhas) == 2
    certo, linhas = receita.conferir("windows-x64", tmp_path, _receita(exe, "0" * 64))
    assert not certo
    assert any(linha.startswith("DIFERENTE") and f"{VERSAO}/chrome.dll" in linha for linha in linhas)


def test_conferir_recusa_pacote_sem_o_arquivo(tmp_path):
    exe, dll = _pacote(tmp_path)
    (tmp_path / "Chrome-bin" / VERSAO / "chrome.dll").unlink()
    with pytest.raises(receita.Recusa, match="Falta no pacote"):
        receita.conferir("windows-x64", tmp_path, _receita(exe, dll))


def test_gravar_escreve_o_sha256_e_mantem_o_resto(tmp_path):
    exe, dll = _pacote(tmp_path / "pacote")
    arquivo = tmp_path / "receita.json"
    arquivo.write_text(json.dumps(_receita()), encoding="utf-8")
    receita.gravar("windows-x64", tmp_path / "pacote", arquivo)
    gravada = json.loads(arquivo.read_text(encoding="utf-8"))
    assert gravada["conferencia"]["windows-x64"] == {EXE: exe, DLL: dll}
    assert gravada["chromium"] == VERSAO
    assert receita.conferir("windows-x64", tmp_path / "pacote", gravada)[0]


def _git(pasta: Path, *argumentos: str) -> None:
    subprocess.run(["git", "-C", str(pasta), *argumentos], check=True, capture_output=True)


@pytest.fixture
def checkout(tmp_path):
    if shutil.which("git") is None:
        pytest.skip("sem git")
    src = tmp_path / "src"
    src.mkdir()
    _git(src, "init", "-q")
    _git(src, "config", "core.autocrlf", "false")
    (src / "a.txt").write_bytes(b"um\n")
    return src


def _patch(pasta: Path, nome: str, src: Path, novo: bytes) -> None:
    (src / "a.txt").write_bytes(novo)
    diferenca = subprocess.run(["git", "-C", str(src), "diff"], check=True, capture_output=True).stdout
    pasta.mkdir(exist_ok=True)
    (pasta / nome).write_bytes(diferenca)


def test_aplicar_patches_em_ordem_e_pula_o_ja_aplicado(checkout, tmp_path):
    patches = tmp_path / "patches"
    _git(checkout, "add", "a.txt")
    _git(checkout, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "base")
    _patch(patches, "0001-primeiro.patch", checkout, b"um\ndois\n")
    _git(checkout, "checkout", "-q", "--", "a.txt")
    assert receita.aplicar_patches(checkout, patches) == ["aplicado    0001-primeiro.patch"]
    assert (checkout / "a.txt").read_bytes() == b"um\ndois\n"
    assert receita.aplicar_patches(checkout, patches) == ["já aplicado 0001-primeiro.patch"]


def test_aplicar_recusa_patch_que_nao_entra(checkout, tmp_path):
    patches = tmp_path / "patches"
    _git(checkout, "add", "a.txt")
    _git(checkout, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "base")
    _patch(patches, "0001-primeiro.patch", checkout, b"um\ndois\n")
    (checkout / "a.txt").write_bytes(b"outro\n")
    with pytest.raises(receita.Recusa, match="não entra"):
        receita.aplicar_patches(checkout, patches)


def test_aplicar_sem_patches_e_fora_do_checkout(checkout, tmp_path):
    assert receita.aplicar_patches(checkout, tmp_path / "vazia") == ["nenhum patch na receita"]
    with pytest.raises(receita.Recusa):
        receita.aplicar_patches(tmp_path / "nada", tmp_path / "vazia")


def test_principal_mostra_a_versao(capsys):
    assert receita.principal(["valor", "chromium"]) == 0
    assert capsys.readouterr().out.strip() == receita.ler_receita()["chromium"]


def test_principal_conferir_sem_sha256_sai_com_2(tmp_path, capsys):
    assert receita.principal(["conferir", "windows-x64", str(tmp_path)]) == 2
    assert "Sem conferência:" in capsys.readouterr().err
