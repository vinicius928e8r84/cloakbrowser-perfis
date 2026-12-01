from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

from .restic_versao import VERSAO
from .runtime import bundle_dir

VARIAVEL_EXECUTAVEL = "CLOAKBROWSER_MANAGER_RESTIC"
NAO_VIAJA = (
    "SingletonLock",
    "SingletonCookie",
    "SingletonSocket",
    "Cache",
    "Code Cache",
    "GPUCache",
    "last_screenshot.jpg",
    "last_screenshot.jpg.tmp",
)
SAIDA_REPOSITORIO_NAO_EXISTE = 10
SAIDA_SENHA_ERRADA = 12


class ErroRestic(RuntimeError):
    pass


class SenhaErrada(ErroRestic):
    pass


def _nome_do_executavel() -> str:
    return "restic.exe" if sys.platform == "win32" else "restic"


def localizar_restic(ambiente=None) -> Path:
    env = os.environ if ambiente is None else ambiente
    nome = _nome_do_executavel()
    candidatos = []
    if env.get(VARIAVEL_EXECUTAVEL):
        candidatos.append(Path(env[VARIAVEL_EXECUTAVEL]))
    candidatos.append(bundle_dir() / "restic" / nome)
    candidatos.append(bundle_dir() / "build_restic" / nome)
    for candidato in candidatos:
        if candidato.is_file():
            conferir_versao(candidato)
            return candidato
    raise ErroRestic("O restic não está junto do Manager. Instale o Manager de novo.")


def conferir_versao(executavel: Path, executar=subprocess.run) -> None:
    try:
        feito = executar(
            [str(executavel), "version"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as erro:
        raise ErroRestic("Não consegui rodar o restic que vem com o Manager.") from erro
    achada = re.match(r"restic (\S+)", feito.stdout)
    if not achada or achada.group(1) != VERSAO:
        raise ErroRestic(
            f"O restic encontrado não é a versão {VERSAO} que o Manager exige. "
            "Instale o Manager de novo."
        )


class Restic:
    def __init__(
        self,
        executavel: Path,
        senha: str,
        opcoes: list[str],
        cache: Path | None = None,
        executar=subprocess.run,
    ):
        self.executavel = Path(executavel)
        self._senha = senha
        self._opcoes = list(opcoes)
        self._cache = cache
        self._executar = executar

    def _rodar(self, repositorio: str, argumentos: list[str], cwd: Path | None = None):
        ambiente = {k: v for k, v in os.environ.items() if not k.startswith("RESTIC_")}
        ambiente["RESTIC_PASSWORD"] = self._senha
        if self._cache is not None:
            ambiente["RESTIC_CACHE_DIR"] = str(self._cache)
        comando = [str(self.executavel), "-r", repositorio, *self._opcoes, *argumentos]
        try:
            return self._executar(
                comando,
                env=ambiente,
                cwd=cwd,
                capture_output=True,
                text=True,
                check=False,
            )
        except (OSError, subprocess.SubprocessError) as erro:
            raise ErroRestic("Não consegui rodar o restic.") from erro

    def _conferir(self, feito, o_que: str) -> None:
        if feito.returncode == 0:
            return
        if feito.returncode == SAIDA_SENHA_ERRADA:
            raise SenhaErrada("A senha do restic não abre o repositório deste perfil.")
        raise ErroRestic(f"{o_que}: {feito.stderr.strip() or 'o restic falhou'}")

    def garantir_repositorio(self, repositorio: str) -> None:
        existe = self._rodar(repositorio, ["cat", "config"])
        if existe.returncode == 0:
            return
        if existe.returncode != SAIDA_REPOSITORIO_NAO_EXISTE:
            self._conferir(existe, "Não consegui abrir o repositório")
        self._conferir(self._rodar(repositorio, ["init"]), "Não consegui criar o repositório")

    def abre(self, repositorio: str) -> bool | None:
        feito = self._rodar(repositorio, ["cat", "config"])
        if feito.returncode == 0:
            return True
        if feito.returncode == SAIDA_SENHA_ERRADA:
            return False
        if feito.returncode == SAIDA_REPOSITORIO_NAO_EXISTE:
            return None
        self._conferir(feito, "Não consegui abrir o repositório")

    def enviar(self, repositorio: str, pasta: Path, tags: list[str]) -> str:
        self.garantir_repositorio(repositorio)
        argumentos = ["backup", "--json", "--no-scan"]
        for padrao in NAO_VIAJA:
            argumentos += ["--exclude", padrao]
        for tag in tags:
            argumentos += ["--tag", tag]
        feito = self._rodar(repositorio, [*argumentos, "."], cwd=pasta)
        self._conferir(feito, "Não consegui enviar a versão")
        for linha in reversed(feito.stdout.splitlines()):
            try:
                resumo = json.loads(linha)
            except json.JSONDecodeError:
                continue
            if resumo.get("message_type") == "summary":
                return resumo["snapshot_id"][:8]
        raise ErroRestic("O restic não disse qual versão enviou.")

    def versoes(self, repositorio: str) -> list[dict]:
        existe = self._rodar(repositorio, ["cat", "config"])
        if existe.returncode == SAIDA_REPOSITORIO_NAO_EXISTE:
            return []
        self._conferir(existe, "Não consegui abrir o repositório")
        feito = self._rodar(repositorio, ["snapshots", "--json"])
        self._conferir(feito, "Não consegui listar as versões")
        lista = json.loads(feito.stdout or "[]")
        lista.sort(key=lambda s: s["time"])
        return [{"versao": s["id"][:8], "quando": s["time"]} for s in lista]

    def baixar(self, repositorio: str, versao: dict, destino: Path) -> None:
        destino.mkdir(parents=True, exist_ok=True)
        feito = self._rodar(repositorio, ["restore", versao["versao"], "--target", str(destino)])
        self._conferir(feito, "Não consegui baixar a versão")
