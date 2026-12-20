from __future__ import annotations

import subprocess
import time
from pathlib import Path

MESES = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


class SftpSobrePasta:
    def __init__(self, raiz: Path, base: str = "cloakbrowser"):
        self.raiz = raiz
        self.base = base
        self.put_falha = False
        self.rmdir_falha = False

    def _caminho(self, remoto: str) -> Path:
        if remoto == self.base:
            return self.raiz
        return self.raiz / remoto.removeprefix(f"{self.base}/")

    def __call__(self, comando, input="", **_):
        saida: list[str] = []
        for linha in input.splitlines():
            ignora = linha.startswith("-")
            nome, *args = linha.lstrip("-").split()
            erro = self._executar(nome, args, saida)
            if erro and not ignora:
                return subprocess.CompletedProcess(comando, 1, stdout="".join(saida), stderr=erro)
        return subprocess.CompletedProcess(comando, 0, stdout="".join(saida), stderr="")

    def _executar(self, nome: str, args: list[str], saida: list[str]) -> str:
        if nome == "pwd":
            return ""
        if nome == "ls":
            return self._ls(args, saida)
        alvo = self._caminho(args[-1]) if args else self.raiz
        if nome == "mkdir":
            try:
                alvo.mkdir()
            except OSError:
                return "Couldn't create directory: Failure"
        elif nome == "rmdir":
            if self.rmdir_falha:
                return "Couldn't remove directory: Failure"
            try:
                alvo.rmdir()
            except OSError:
                return "Couldn't remove directory: Failure"
        elif nome == "rm":
            if not alvo.is_file():
                return "Couldn't delete file: No such file or directory"
            alvo.unlink()
        elif nome == "get":
            if not self._caminho(args[0]).is_file():
                return "File not found: No such file"
            Path(args[1]).write_bytes(self._caminho(args[0]).read_bytes())
        elif nome == "put":
            if self.put_falha:
                return "Connection reset"
            destino = self._caminho(args[1])
            if not destino.parent.is_dir():
                return f'dest open "{args[1]}": No such file or directory'
            destino.write_bytes(Path(args[0]).read_bytes())
        elif nome == "rename":
            self._caminho(args[0]).rename(alvo)
        return ""

    def _ls(self, args: list[str], saida: list[str]) -> str:
        opcoes = [arg for arg in args if arg.startswith("-")]
        pasta = self._caminho(args[-1])
        if not pasta.is_dir():
            return "Can't ls: No such file or directory"
        for filho in sorted(pasta.iterdir()):
            if "-ln" in opcoes:
                saida.append(self._longa(filho))
            else:
                saida.append(f"{args[-1]}/{filho.name}\n")
        return ""

    @staticmethod
    def _longa(filho: Path) -> str:
        quando = time.localtime(filho.stat().st_mtime)
        data = f"{MESES[quando.tm_mon - 1]} {quando.tm_mday:2d} {quando.tm_hour:02d}:{quando.tm_min:02d}"
        return f"drwxr-xr-x    2 1000     1000         4096 {data} {filho.name}\n"
