from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import urllib.request
from importlib import metadata
from pathlib import Path

USO = (
    "Mede, num Mac, o tempo de abrir o navegador até a janela pronta e a memória com a janela aberta, "
    "num perfil de teste numa pasta temporária. Não toca nos perfis de uso nem nos dados do Manager, "
    "e não baixa nem troca o navegador."
)
ESPERA_PADRAO = 30
RODADAS_PADRAO = 1
PREFIXO_DA_PASTA = "medicao-abertura-"
SEMENTE_DO_TESTE = 20250101
PACOTES = ("cloakbrowser", "playwright")


class Recusa(Exception):
    pass


def ler_processos(saida_do_ps: str) -> list[tuple[int, int, int, str]]:
    processos = []
    for linha in saida_do_ps.splitlines():
        partes = linha.split(None, 3)
        if len(partes) == 4 and all(p.isdigit() for p in partes[:3]):
            processos.append((int(partes[0]), int(partes[1]), int(partes[2]), partes[3]))
    return processos


def memoria_do_perfil(processos: list[tuple[int, int, int, str]], pasta: Path) -> tuple[int, float]:
    marca = re.compile(rf"--user-data-dir={re.escape(str(pasta))}( |$)")
    arvore = {pid for pid, _, _, comando in processos if marca.search(comando) and "Helper" not in comando}
    crescendo = True
    while crescendo:
        filhos = {pid for pid, pai, _, _ in processos if pai in arvore and pid not in arvore}
        crescendo = bool(filhos)
        arvore |= filhos
    kb = sum(rss for pid, _, rss, _ in processos if pid in arvore)
    return len(arvore), kb / 1024


def confirmar_pasta_de_teste(pasta: Path, dados_do_manager: Path) -> None:
    pasta, dados = pasta.resolve(), dados_do_manager.resolve()
    if pasta == dados or dados in pasta.parents or pasta in dados.parents:
        raise Recusa(
            "A pasta de teste caiu dentro da pasta de dados do Manager (ou ao contrário). "
            "Nada foi aberto. Aponte TMPDIR para outro lugar e rode de novo."
        )


def versoes_dos_pacotes() -> dict[str, str]:
    achadas = {}
    for nome in PACOTES:
        try:
            achadas[nome] = metadata.version(nome)
        except metadata.PackageNotFoundError:
            achadas[nome] = "não instalado"
    return achadas


def formatar(medidas: list[dict], versoes: dict[str, str], espera: int) -> list[str]:
    linhas = ["Medição de abertura do navegador"]
    linhas.append(f"Mac: macOS {versoes.get('macos', '?')}, {versoes.get('chip', '?')}")
    linhas.append(f"Navegador: {versoes.get('navegador', '?')}")
    for nome in PACOTES:
        linhas.append(f"Pacote {nome}: {versoes.get(nome, '?')}")
    linhas.append("")
    for numero, medida in enumerate(medidas, start=1):
        linhas.append(
            f"Rodada {numero}: abriu em {medida['segundos']:.1f} s; "
            f"com a janela {espera} s depois: {medida['processos']} processos, {medida['mb']:.0f} MB"
        )
    if len(medidas) > 1:
        linhas.append(
            f"Mediana: abrir {statistics.median(m['segundos'] for m in medidas):.1f} s; "
            f"memória {statistics.median(m['mb'] for m in medidas):.0f} MB"
        )
    linhas.append("Baixar o perfil: não medido (este Manager ainda não empresta perfis)")
    linhas.append("Os perfis de uso não foram abertos nem lidos.")
    return linhas


def _ler_comando(argumentos: list[str]) -> str:
    try:
        return subprocess.run(argumentos, capture_output=True, text=True, check=False, timeout=15).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def _versao_do_navegador(porta: int) -> str:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{porta}/json/version", timeout=5) as resposta:
            return re.sub(r"^\D*", "", json.loads(resposta.read()).get("Browser", "")) or "?"
    except (OSError, ValueError):
        return "?"


def _garantir_chave() -> None:
    from cloakbrowser.license import resolve_license_key

    if not resolve_license_key(os.environ.get("CLOAKBROWSER_LICENSE_KEY")):
        raise Recusa(
            "Não achei a chave de licença do navegador, então nada foi aberto. "
            "Exporte CLOAKBROWSER_LICENSE_KEY neste Terminal com a chave obtida pelo caminho oficial."
        )


def _garantir_navegador_ja_instalado() -> None:
    os.environ["CLOAKBROWSER_AUTO_UPDATE"] = "false"
    escolhido = os.environ.get("CLOAKBROWSER_BINARY_PATH")
    if escolhido:
        if not Path(escolhido).is_file():
            raise Recusa("CLOAKBROWSER_BINARY_PATH aponta para um arquivo que não existe. Corrija o caminho; nada foi aberto.")
        return
    try:
        from cloakbrowser.download import binary_info

        instalado = bool(binary_info().get("installed"))
    except Exception:
        instalado = False
    if not instalado:
        raise Recusa(
            "Não achei um navegador já instalado neste Mac, e este comando não baixa nenhum. "
            "Abra o Manager uma vez para ele baixar a versão em uso, ou aponte CLOAKBROWSER_BINARY_PATH."
        )


async def medir_uma_vez(gerente, perfil: dict, espera: int) -> dict:
    inicio = time.monotonic()
    rodando = await gerente.launch(perfil)
    paginas = rodando.context.pages
    if paginas:
        await paginas[0].wait_for_load_state("load")
    segundos = time.monotonic() - inicio
    try:
        await asyncio.sleep(espera)
        saida = await asyncio.to_thread(_ler_comando, ["ps", "-axo", "pid=,ppid=,rss=,command="])
        processos, mb = memoria_do_perfil(ler_processos(saida), Path(perfil["user_data_dir"]))
        navegador = await asyncio.to_thread(_versao_do_navegador, rodando.cdp_port)
    finally:
        await gerente.stop(perfil["id"])
    return {"segundos": segundos, "processos": processos, "mb": mb, "navegador": navegador}


async def medir(rodadas: int, espera: int, pasta_de_teste: Path) -> list[str]:
    from backend.browser_manager import BrowserManager
    from backend.runtime import RuntimeConfig

    ambiente = RuntimeConfig("macos", "native", "native-window", pasta_de_teste)
    gerente = BrowserManager(ambiente, license_key=os.environ.get("CLOAKBROWSER_LICENSE_KEY"))
    perfil = {
        "id": "perfil-de-medicao",
        "user_data_dir": str(pasta_de_teste / "perfil-de-medicao"),
        "fingerprint_seed": SEMENTE_DO_TESTE,
        "screen_width": 1920,
        "screen_height": 1080,
    }
    medidas = [await medir_uma_vez(gerente, perfil, espera) for _ in range(rodadas)]
    versoes = versoes_dos_pacotes()
    versoes["navegador"] = medidas[-1]["navegador"]
    versoes["macos"] = _ler_comando(["sw_vers", "-productVersion"]) or "?"
    versoes["chip"] = _ler_comando(["sysctl", "-n", "machdep.cpu.brand_string"]) or "?"
    return formatar(medidas, versoes, espera)


def principal(argumentos: list[str] | None = None) -> int:
    leitor = argparse.ArgumentParser(description=USO)
    leitor.add_argument("--rodadas", type=int, default=RODADAS_PADRAO, help="quantas vezes abrir e medir (padrão 1)")
    leitor.add_argument("--espera", type=int, default=ESPERA_PADRAO, help="segundos de janela aberta antes de medir a memória (padrão 30)")
    dado = leitor.parse_args(argumentos)
    if dado.rodadas < 1 or dado.espera < 0:
        leitor.error("--rodadas precisa ser 1 ou mais e --espera não pode ser negativa")
    pasta = None
    try:
        from backend.runtime import default_data_dir, detect_host_os

        if detect_host_os() != "macos":
            raise Recusa("Este comando mede num Mac. Este computador não é um Mac, então nada foi aberto.")
        pasta = Path(tempfile.mkdtemp(prefix=PREFIXO_DA_PASTA)).resolve()
        confirmar_pasta_de_teste(pasta, default_data_dir("macos"))
        _garantir_chave()
        _garantir_navegador_ja_instalado()
        linhas = asyncio.run(medir(dado.rodadas, dado.espera, pasta))
    except Recusa as recusa:
        print(f"Parei: {recusa}", file=sys.stderr)
        return 2
    except Exception as erro:
        motivo = erro.__cause__ or erro
        print(f"Parei: não consegui abrir o navegador de teste ({type(motivo).__name__}: {motivo}).", file=sys.stderr)
        return 1
    finally:
        if pasta is not None and pasta.name.startswith(PREFIXO_DA_PASTA) and pasta.parent == Path(tempfile.gettempdir()).resolve():
            shutil.rmtree(pasta, ignore_errors=True)
    print("\n".join(linhas))
    return 0


if __name__ == "__main__":
    sys.exit(principal())
