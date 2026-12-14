import re
import subprocess
from dataclasses import dataclass

CABECALHO_DO_TRECHO = re.compile(rb"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", re.M)
COMO_TEXTO = ("--no-renames", "--text", "-U0")


class ErroDoGit(RuntimeError):
    pass


@dataclass(frozen=True)
class Mudanca:
    estado: str
    caminho: str


def git(raiz, *args, aceita=(0,)):
    comando = ["git", "-c", "core.quotepath=off", *args]
    resposta = subprocess.run(comando, cwd=raiz, capture_output=True, check=False)
    if resposta.returncode not in aceita:
        erro = resposta.stderr.decode("utf-8", errors="replace").strip()
        raise ErroDoGit(f"git {' '.join(args)}: {erro}")
    return resposta.stdout


def sha(raiz, ref):
    return git(raiz, "rev-parse", "--verify", f"{ref}^{{commit}}").decode("utf-8").strip()


def ponto_de_saida(raiz, main, head):
    return git(raiz, "merge-base", main, head).decode("utf-8").strip()


def mudancas(raiz, base, head):
    saida = git(raiz, "diff", "--no-renames", "--name-status", "-z", base, head).decode("utf-8", errors="replace")
    campos = [campo for campo in saida.split("\0") if campo]
    return [Mudanca(estado[0], caminho) for estado, caminho in zip(campos[0::2], campos[1::2], strict=True)]


def ler(raiz, ref, caminho):
    resposta = subprocess.run(["git", "cat-file", "blob", f"{ref}:{caminho}"], cwd=raiz, capture_output=True, check=False)
    return resposta.stdout if resposta.returncode == 0 else None


def texto(raiz, ref, caminho):
    dados = ler(raiz, ref, caminho)
    return None if dados is None else dados.decode("utf-8", errors="replace")


def caminhos(raiz, ref):
    saida = git(raiz, "ls-tree", "-r", "--name-only", "-z", ref).decode("utf-8", errors="replace")
    return [caminho for caminho in saida.split("\0") if caminho]


def _trechos(raiz, base, head, caminho):
    saida = git(raiz, "diff", *COMO_TEXTO, base, head, "--", caminho)
    for trecho in CABECALHO_DO_TRECHO.finditer(saida):
        apagadas = int(trecho.group(2)) if trecho.group(2) is not None else 1
        inicio = int(trecho.group(3))
        novas = int(trecho.group(4)) if trecho.group(4) is not None else 1
        yield apagadas, inicio, novas


def linhas_novas(raiz, base, head, caminho):
    linhas = set()
    for _, inicio, novas in _trechos(raiz, base, head, caminho):
        linhas.update(range(inicio, inicio + novas))
    return linhas


def linhas_apagadas(raiz, base, head, caminho):
    return sum(apagadas for apagadas, _, _ in _trechos(raiz, base, head, caminho))
