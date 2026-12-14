#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

USO = """Confere o modelo TLA+ da trava entre Macs com o TLC.

uso: conferir.py [--quebras] [--jar CAMINHO]

  sem opção   roda as checagens que precisam passar e a que mostra os achados F1 e F2
  --quebras   também quebra o modelo de propósito, como uma mudança no código quebraria,
              e exige que cada quebra seja pega
  --jar       usa este tla2tools.jar (o sha256 ainda é conferido)

O jar é baixado uma vez para ~/.cache/verify-trava-entre-macs (ou TLA2TOOLS_JAR).
Precisa de Java 11 ou mais novo. Os registros do TLC ficam em <tmp>/verify-trava-entre-macs.
Sai 0 se tudo o que precisa passar passou, 1 se algo falhou, 2 se a ferramenta não rodou.
"""

VERSAO_DO_TLA = "1.7.4"
URL_DO_JAR = f"https://github.com/tlaplus/tlaplus/releases/download/v{VERSAO_DO_TLA}/tla2tools.jar"
SHA256_DO_JAR = "936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88"
MODELO = Path(__file__).resolve().parent.parent / "modelo"
ESPEC = "TravaEntreMacs.tla"
REGISTROS = Path(tempfile.gettempdir()) / "verify-trava-entre-macs"

PRECISAM_PASSAR = ("sem-forcar", "com-forcar-sem-f1-f2")
ACHADOS = (("F1", "achado-f1"), ("F2", "achado-f2"))
SEM_EXCLUIR_NADA = "com-forcar"

QUEBRAS = (
    (
        "Q1",
        "_enviar_e_soltar não confere mais se perdeu a trava (nunca marca separada)",
        "com-forcar-sem-f1-f2",
        "perdeu' = [perdeu EXCEPT ![m] = PerdeuATrava(minha[m], LerTrava, m)]",
        "perdeu' = [perdeu EXCEPT ![m] = FALSE]",
    ),
    (
        "Q2",
        "pegar_trava deixa de usar o mkdir que falha se a pasta existe",
        "sem-forcar",
        "          /\\ pasta' = TRUE\n          /\\ pc' = [pc EXCEPT ![m] = \"gravar_dono\"]",
        "          /\\ pasta' = pasta\n          /\\ pc' = [pc EXCEPT ![m] = \"gravar_dono\"]",
    ),
    (
        "Q3",
        "_pegar_e_baixar aceita a trava ocupada de qualquer Mac, não só a deste",
        "sem-forcar",
        "/\\ pasta /\\ LerTrava.mac = m",
        "/\\ pasta /\\ LerTrava.mac # \"\"",
    ),
)

ONDE_NO_CODIGO = {
    "PegarTrava": "pasta_servidor.pegar_trava: criar_pasta (mkdir)",
    "GravarDono": "pasta_servidor.pegar_trava: grava dono.json",
    "Baixar": "emprestimo._baixar_o_que_mudou: lê a versão normal mais nova",
    "ConferirAoFechar": "emprestimo._enviar_e_soltar: _perdeu_a_trava, e o restic começa a enviar",
    "Enviar": "emprestimo._enviar: a versão aparece no servidor",
    "SoltarLer": "pasta_servidor.soltar_trava: ler_trava",
    "SoltarDono": "pasta_servidor.soltar_trava: apaga dono.json",
    "SoltarPasta": "pasta_servidor.soltar_trava: apaga a pasta vazia",
    "VerAoLado": "GET /api/profiles/{id}/uso: a pessoa vê a trava",
    "ForcarConferir": "pasta_servidor.forcar_liberacao: confere a trava vista",
    "ForcarRemoverDono": "pasta_servidor.forcar_liberacao: apaga dono.json",
    "ForcarRemoverPasta": "pasta_servidor.forcar_liberacao: apaga a pasta vazia",
}


def escrever(texto: str) -> None:
    sys.stdout.write(texto + "\n")
    sys.stdout.flush()


class FerramentaFalhou(RuntimeError):
    pass


def _sha256(caminho: Path) -> str:
    return hashlib.sha256(caminho.read_bytes()).hexdigest()


def achar_o_jar(pedido: str | None) -> Path:
    if pedido or os.environ.get("TLA2TOOLS_JAR"):
        jar = Path(pedido or os.environ["TLA2TOOLS_JAR"])
    else:
        jar = Path.home() / ".cache" / "verify-trava-entre-macs" / f"tla2tools-{VERSAO_DO_TLA}.jar"
        if not jar.is_file():
            jar.parent.mkdir(parents=True, exist_ok=True)
            provisorio = jar.with_suffix(".baixando")
            with urllib.request.urlopen(URL_DO_JAR, timeout=120) as resposta:
                provisorio.write_bytes(resposta.read())
            provisorio.replace(jar)
    if not jar.is_file():
        raise FerramentaFalhou(f"não achei o tla2tools.jar em {jar}")
    if _sha256(jar) != SHA256_DO_JAR:
        raise FerramentaFalhou(f"{jar} não é o tla2tools {VERSAO_DO_TLA} esperado (sha256 diferente)")
    return jar


def achar_o_java() -> str:
    java = shutil.which("java")
    if java is None:
        raise FerramentaFalhou("não achei o java no PATH (precisa do Java 11 ou mais novo)")
    return java


def _limites(config: Path) -> str:
    texto = config.read_text(encoding="utf-8")
    macs = re.search(r"Macs = \{([^}]*)\}", texto)
    relogio = re.search(r"MaxRelogio = (\d+)", texto)
    quantos = len(macs.group(1).split(",")) if macs else "?"
    return f"{quantos} Macs, relógio até {relogio.group(1) if relogio else '?'}"


def rodar_o_tlc(java: str, jar: Path, nome: str, espec: str, config: Path) -> tuple[str, str, Path]:
    REGISTROS.mkdir(parents=True, exist_ok=True)
    registro = REGISTROS / f"{nome}.log"
    with tempfile.TemporaryDirectory(prefix="tlc-") as pasta:
        (Path(pasta) / ESPEC).write_text(espec, encoding="utf-8")
        shutil.copy(config, Path(pasta) / "checagem.cfg")
        feito = subprocess.run(
            [java, "-XX:+UseParallelGC", "-cp", str(jar), "tlc2.TLC", "-workers", "auto",
             "-config", "checagem.cfg", "-metadir", str(Path(pasta) / "estados"), ESPEC],
            cwd=pasta, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
        )
    saida = feito.stdout + feito.stderr
    registro.write_text(saida, encoding="utf-8")
    estados = re.findall(r"([\d,]+) distinct states found", saida)
    contagem = f"{estados[-1]} estados" if estados else "? estados"
    if "No error has been found" in saida:
        return "passou", contagem, registro
    if re.search(r"Invariant \w+ is violated", saida):
        return "quebrou", contagem, registro
    raise FerramentaFalhou(f"o TLC não terminou a checagem {nome}; veja {registro}")


def _mapa(linha: str) -> dict[str, str]:
    return dict(re.findall(r'(\w+) \|-> "([^"]*)"', linha))


def contar_o_contraexemplo(registro: Path) -> list[str]:
    estados: list[tuple[str, dict[str, str]]] = []
    for linha in registro.read_text(encoding="utf-8").splitlines():
        cabeca = re.match(r"State \d+: <(\w+)", linha)
        if cabeca:
            estados.append((cabeca.group(1), {}))
            continue
        variavel = re.match(r"/\\ (pc|fpc) = \[", linha)
        if variavel and estados:
            estados[-1][1].update({f"{variavel.group(1)}:{mac}": valor for mac, valor in _mapa(linha).items()})
    passos = []
    for (_, antes), (acao, depois) in zip(estados, estados[1:]):
        quem = sorted({chave.split(":")[1] for chave, valor in depois.items() if antes.get(chave) != valor})
        passos.append(f"Mac {', '.join(quem) or '?'}: {acao} ({ONDE_NO_CODIGO.get(acao, '?')})")
    return passos


def checar(java: str, jar: Path) -> int:
    espec = (MODELO / ESPEC).read_text(encoding="utf-8")
    falhas = 0
    for nome in PRECISAM_PASSAR:
        config = MODELO / f"{nome}.cfg"
        resultado, contagem, registro = rodar_o_tlc(java, jar, nome, espec, config)
        if resultado == "passou":
            escrever(f"OK     {nome}: LinhaNormal vale ({_limites(config)}, {contagem})")
            continue
        falhas += 1
        escrever(f"FALHOU {nome}: LinhaNormal quebra ({_limites(config)}); contraexemplo em {registro}")
        for passo in contar_o_contraexemplo(registro):
            escrever(f"         {passo}")
    abertos = 0
    for codigo, nome in ACHADOS:
        resultado, contagem, registro = rodar_o_tlc(java, jar, nome, espec, MODELO / f"{nome}.cfg")
        if resultado == "passou":
            escrever(f"AVISO  {nome}: o achado {codigo} não aparece mais ({contagem}); confira o conserto e atualize SKILL.md › Achados")
            continue
        abertos += 1
        escrever(f"ACHADO {codigo} continua em aberto (esperado até o conserto); contraexemplo em {registro}:")
        for passo in contar_o_contraexemplo(registro):
            escrever(f"         {passo}")
    if abertos == 0:
        resultado, contagem, registro = rodar_o_tlc(java, jar, SEM_EXCLUIR_NADA, espec, MODELO / f"{SEM_EXCLUIR_NADA}.cfg")
        if resultado == "passou":
            escrever(f"AVISO  {SEM_EXCLUIR_NADA}: LinhaNormal vale sem excluir nada ({contagem}); F1 e F2 foram consertados")
        else:
            falhas += 1
            escrever(f"FALHOU {SEM_EXCLUIR_NADA}: sem F1 nem F2, LinhaNormal ainda quebra; contraexemplo em {registro}")
            for passo in contar_o_contraexemplo(registro):
                escrever(f"         {passo}")
    return falhas


def quebrar(java: str, jar: Path) -> int:
    espec = (MODELO / ESPEC).read_text(encoding="utf-8")
    falhas = 0
    for codigo, descricao, nome, antes, depois in QUEBRAS:
        if espec.count(antes) != 1:
            falhas += 1
            escrever(f"FALHOU quebra {codigo}: o trecho a trocar não está (uma vez) no modelo; atualize QUEBRAS")
            continue
        resultado, _, registro = rodar_o_tlc(java, jar, f"quebra-{codigo}", espec.replace(antes, depois), MODELO / f"{nome}.cfg")
        if resultado == "quebrou":
            escrever(f"OK     quebra {codigo} pega em {nome}: {descricao}")
        else:
            falhas += 1
            escrever(f"FALHOU quebra {codigo} passou em {nome}: {descricao}; o modelo perdeu o poder de falhar ({registro})")
    return falhas


def principal(argumentos: list[str]) -> int:
    if "-h" in argumentos or "--help" in argumentos:
        escrever(USO)
        return 0
    pedido = None
    if "--jar" in argumentos:
        posicao = argumentos.index("--jar")
        if posicao + 1 >= len(argumentos):
            escrever(USO)
            return 2
        pedido = argumentos[posicao + 1]
    try:
        jar = achar_o_jar(pedido)
        java = achar_o_java()
        escrever(f"tla2tools {VERSAO_DO_TLA} (sha256 confere), modelo {MODELO / ESPEC}")
        falhas = checar(java, jar)
        if "--quebras" in argumentos:
            falhas += quebrar(java, jar)
    except (FerramentaFalhou, OSError) as erro:
        escrever(f"ERRO   {erro}")
        return 2
    escrever("RESULTADO: tudo certo" if falhas == 0 else f"RESULTADO: FALHOU ({falhas})")
    return 0 if falhas == 0 else 1


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
