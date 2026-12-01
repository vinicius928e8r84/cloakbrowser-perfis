from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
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
    ".downloads",
)
SAIDA_REPOSITORIO_NAO_EXISTE = 10
SAIDA_SENHA_ERRADA = 12


class ErroRestic(RuntimeError):
    pass


class SenhaErrada(ErroRestic):
    pass


class Cancelado(ErroRestic):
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
        iniciar=subprocess.Popen,
    ):
        self.executavel = Path(executavel)
        self._senha = senha
        self._opcoes = list(opcoes)
        self._cache = cache
        self._executar = executar
        self._iniciar = iniciar

    def _ambiente(self) -> dict:
        ambiente = {k: v for k, v in os.environ.items() if not k.startswith("RESTIC_")}
        ambiente["RESTIC_PASSWORD"] = self._senha
        ambiente["RESTIC_PROGRESS_FPS"] = "2"
        if self._cache is not None:
            ambiente["RESTIC_CACHE_DIR"] = str(self._cache)
        return ambiente

    def _comando(self, repositorio: str, argumentos: list[str]) -> list[str]:
        return [str(self.executavel), "-r", repositorio, *self._opcoes, *argumentos]

    def _rodar(self, repositorio: str, argumentos: list[str], cwd: Path | None = None):
        ambiente = self._ambiente()
        comando = self._comando(repositorio, argumentos)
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

    def enviar(
        self, repositorio: str, pasta: Path, tags: list[str], caminhos: list[str] | None = None
    ) -> str:
        self.garantir_repositorio(repositorio)
        argumentos = ["backup", "--json", "--no-scan"]
        for padrao in NAO_VIAJA:
            argumentos += ["--exclude", padrao]
        for tag in tags:
            argumentos += ["--tag", tag]
        feito = self._rodar(repositorio, [*argumentos, *(caminhos or ["."])], cwd=pasta)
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
        return [{"versao": s["id"][:8], "quando": s["time"], "tags": s.get("tags") or []} for s in lista]

    def baixar(self, repositorio: str, versao: dict, destino: Path) -> None:
        destino.mkdir(parents=True, exist_ok=True)
        feito = self._rodar(repositorio, ["restore", versao["versao"], "--target", str(destino)])
        self._conferir(feito, "Não consegui baixar a versão")

    def ler_arquivo(self, repositorio: str, versao: str, caminho: str) -> bytes:
        feito = self._rodar(repositorio, ["dump", versao, caminho])
        self._conferir(feito, "Não consegui ler um arquivo da versão")
        return feito.stdout.encode("utf-8")

    def baixar_parte(
        self,
        repositorio: str,
        versao: str,
        subpasta: str,
        destino: Path,
        apagar: bool,
        progresso=None,
        cancelado=None,
    ) -> None:
        destino.mkdir(parents=True, exist_ok=True)
        argumentos = ["restore", f"{versao}:{subpasta}", "--target", str(destino), "--json"]
        argumentos += ["--overwrite", "if-changed"] + (["--delete"] if apagar else [])
        for padrao in NAO_VIAJA:
            argumentos += ["--exclude", padrao]
        try:
            processo = self._iniciar(
                self._comando(repositorio, argumentos),
                env=self._ambiente(),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
        except (OSError, subprocess.SubprocessError) as erro:
            raise ErroRestic("Não consegui rodar o restic.") from erro
        fim = threading.Event()
        if cancelado is not None:
            threading.Thread(target=_vigiar, args=(processo, cancelado, fim), daemon=True).start()
        sobras: list[str] = []
        try:
            for linha in processo.stdout:
                _andamento_do_restic(linha, progresso, sobras)
            codigo = processo.wait()
        finally:
            fim.set()
        if cancelado is not None and cancelado():
            raise Cancelado("O download foi cancelado.")
        if codigo != 0:
            raise ErroRestic(f"Não consegui baixar a versão: {' '.join(sobras[-3:]) or 'o restic falhou'}")


def _vigiar(processo, cancelado, fim: threading.Event) -> None:
    while not fim.wait(0.2):
        if cancelado():
            processo.kill()
            return


def _andamento_do_restic(linha: str, progresso, sobras: list[str]) -> None:
    try:
        mensagem = json.loads(linha)
    except json.JSONDecodeError:
        sobras.append(linha.strip())
        return
    if progresso is not None and mensagem.get("message_type") == "status":
        progresso(int(mensagem.get("bytes_restored", 0)), int(mensagem.get("total_bytes", 0)))
