from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

PASTA = Path(__file__).resolve().parent
ARQUIVO_DA_RECEITA = PASTA / "receita.json"
ARGS_DA_RECEITA = PASTA / "args.gn"
PASTA_DOS_PATCHES = PASTA / "patches"
PROCESSADOR = {"windows-x64": "x64", "macos-arm64": "arm64", "macos-x64": "x64"}
BLOCO = 1024 * 1024

USO = """\
Apoio dos scripts de build do Chromium próprio (scripts/chromium/README.md).

  valor chromium|depot_tools        mostra a versão fixada na receita
  args <alvo> <pasta de saída>      escreve o args.gn da receita, com o processador do alvo
  aplicar <pasta src>               aplica os patches de scripts/chromium/patches, em ordem
  conferir <alvo> <pasta do pacote> confere o sha256 do pacote com o da receita
  gravar <alvo> <pasta do pacote>   grava na receita o sha256 do pacote

Alvos: windows-x64, macos-arm64, macos-x64.
"""


class Recusa(Exception):
    pass


class SemConferencia(Recusa):
    pass


def ler_receita(arquivo: Path = ARQUIVO_DA_RECEITA) -> dict:
    return json.loads(arquivo.read_text(encoding="utf-8"))


def valor(nome: str, receita: dict) -> str:
    if nome not in ("chromium", "depot_tools"):
        raise Recusa(f"Não sei o valor '{nome}'. Use chromium ou depot_tools.")
    return receita[nome]


def _conferencia(alvo: str, receita: dict) -> dict[str, str]:
    if alvo not in receita["conferencia"]:
        raise Recusa(f"Alvo desconhecido: {alvo}. Use um de: {', '.join(receita['conferencia'])}.")
    return receita["conferencia"][alvo]


def escrever_args(alvo: str, saida: Path, args_base: Path = ARGS_DA_RECEITA) -> Path:
    if alvo not in PROCESSADOR:
        raise Recusa(f"Alvo desconhecido: {alvo}. Use um de: {', '.join(PROCESSADOR)}.")
    saida.mkdir(parents=True, exist_ok=True)
    destino = saida / "args.gn"
    base = args_base.read_text(encoding="utf-8").rstrip("\n")
    destino.write_text(f'{base}\ntarget_cpu = "{PROCESSADOR[alvo]}"\n', encoding="utf-8", newline="\n")
    return destino


def sha256(arquivo: Path) -> str:
    resumo = hashlib.sha256()
    with arquivo.open("rb") as entrada:
        for bloco in iter(lambda: entrada.read(BLOCO), b""):
            resumo.update(bloco)
    return resumo.hexdigest()


def _caminhos(alvo: str, receita: dict) -> dict[str, str]:
    return {modelo: modelo.format(chromium=receita["chromium"]) for modelo in _conferencia(alvo, receita)}


def medir_pacote(alvo: str, pacote: Path, receita: dict) -> dict[str, str]:
    medidas = {}
    for modelo, relativo in _caminhos(alvo, receita).items():
        arquivo = pacote / relativo
        if not arquivo.is_file():
            raise Recusa(f"Falta no pacote: {relativo}. Confira se a pasta {pacote} é o pacote do alvo {alvo}.")
        medidas[modelo] = sha256(arquivo)
    return medidas


def conferir(alvo: str, pacote: Path, receita: dict) -> tuple[bool, list[str]]:
    esperado = _conferencia(alvo, receita)
    if not all(esperado.values()):
        raise SemConferencia(
            f"A receita ainda não tem o sha256 do alvo {alvo}. Depois do primeiro build que você aprovar, rode "
            f"'python -m scripts.chromium.receita gravar {alvo} <pasta do pacote>' e faça commit do receita.json."
        )
    medidas = medir_pacote(alvo, pacote, receita)
    linhas = []
    for modelo, medido in medidas.items():
        relativo = modelo.format(chromium=receita["chromium"])
        if medido == esperado[modelo]:
            linhas.append(f"igual     {relativo}")
        else:
            linhas.append(f"DIFERENTE {relativo}: receita {esperado[modelo]}, pacote {medido}")
    return all(linha.startswith("igual") for linha in linhas), linhas


def gravar(alvo: str, pacote: Path, arquivo: Path = ARQUIVO_DA_RECEITA) -> dict[str, str]:
    receita = ler_receita(arquivo)
    medidas = medir_pacote(alvo, pacote, receita)
    receita["conferencia"][alvo] = medidas
    arquivo.write_text(json.dumps(receita, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return medidas


def _git(src: Path, *argumentos: str) -> bool:
    return subprocess.run(["git", "-C", str(src), *argumentos], capture_output=True).returncode == 0


def aplicar_patches(src: Path, patches: Path = PASTA_DOS_PATCHES) -> list[str]:
    if not (src / ".git").exists():
        raise Recusa(f"{src} não é o checkout do Chromium (falta a pasta .git).")
    linhas = []
    for patch in sorted(patches.glob("*.patch")):
        caminho = str(patch.resolve())
        if _git(src, "apply", "--reverse", "--check", caminho):
            linhas.append(f"já aplicado {patch.name}")
        elif _git(src, "apply", "--check", caminho):
            if not _git(src, "apply", caminho):
                raise Recusa(f"O git não conseguiu aplicar {patch.name}.")
            linhas.append(f"aplicado    {patch.name}")
        else:
            raise Recusa(
                f"O patch {patch.name} não entra no checkout {src}: ou ele é de outra versão do Chromium, "
                "ou há mudança à mão nos mesmos arquivos. Nada mais foi aplicado."
            )
    if not linhas:
        linhas.append("nenhum patch na receita")
    return linhas


def principal(argumentos: list[str] | None = None) -> int:
    leitor = argparse.ArgumentParser(description=USO, formatter_class=argparse.RawDescriptionHelpFormatter)
    leitor.add_argument("comando", choices=["valor", "args", "aplicar", "conferir", "gravar"])
    leitor.add_argument("partes", nargs="+")
    dado = leitor.parse_args(argumentos)
    esperados = {"valor": 1, "args": 2, "aplicar": 1, "conferir": 2, "gravar": 2}[dado.comando]
    if len(dado.partes) != esperados:
        leitor.error(f"'{dado.comando}' pede {esperados} argumento(s)")
    try:
        receita = ler_receita()
        if dado.comando == "valor":
            print(valor(dado.partes[0], receita))
        elif dado.comando == "args":
            print(f"escrito {escrever_args(dado.partes[0], Path(dado.partes[1]))}")
        elif dado.comando == "aplicar":
            print("\n".join(aplicar_patches(Path(dado.partes[0]))))
        elif dado.comando == "gravar":
            medidas = gravar(dado.partes[0], Path(dado.partes[1]))
            print("\n".join(f"{h}  {c.format(chromium=receita['chromium'])}" for c, h in medidas.items()))
        else:
            certo, linhas = conferir(dado.partes[0], Path(dado.partes[1]), receita)
            print("\n".join(linhas))
            if not certo:
                print("O pacote não é o binário da receita.", file=sys.stderr)
                return 1
    except SemConferencia as aviso:
        print(f"Sem conferência: {aviso}", file=sys.stderr)
        return 2
    except Recusa as recusa:
        print(f"Parei: {recusa}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(principal())
