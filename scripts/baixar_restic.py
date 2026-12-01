import bz2
import hashlib
import io
import platform
import stat
import sys
import urllib.request
import zipfile
from pathlib import Path

from backend import restic_versao


class ErroDeDownload(RuntimeError):
    pass


def plataforma_atual() -> str:
    sistema = {"win32": "windows", "darwin": "darwin"}.get(sys.platform, "linux")
    maquina = platform.machine().lower()
    arquitetura = "arm64" if maquina in ("arm64", "aarch64") else "amd64"
    return f"{sistema}-{arquitetura}"


def _abrir_na_rede(url: str):
    return urllib.request.urlopen(url, timeout=120)


def baixar(plataforma, destino, abrir=_abrir_na_rede, somas=None) -> Path:
    tabela = restic_versao.ARQUIVOS if somas is None else somas
    if plataforma not in tabela:
        raise ErroDeDownload(f"Não há restic para a plataforma {plataforma}.")
    nome, soma_esperada = tabela[plataforma]
    with abrir(restic_versao.URL_BASE + nome) as resposta:
        dados = resposta.read()
    if hashlib.sha256(dados).hexdigest() != soma_esperada:
        raise ErroDeDownload(f"A soma de {nome} não bate com a esperada; nada foi gravado.")
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    if nome.endswith(".zip"):
        executavel = destino / "restic.exe"
        with zipfile.ZipFile(io.BytesIO(dados)) as pacote:
            executavel.write_bytes(pacote.read(pacote.namelist()[0]))
    else:
        executavel = destino / "restic"
        executavel.write_bytes(bz2.decompress(dados))
    executavel.chmod(executavel.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return executavel


def principal(argumentos) -> int:
    destino = Path(argumentos[0]) if argumentos else Path("build_restic")
    plataforma = argumentos[1] if len(argumentos) > 1 else plataforma_atual()
    caminho = baixar(plataforma, destino)
    sys.stdout.write(f"restic {restic_versao.VERSAO} ({plataforma}) em {caminho}\n")
    return 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
