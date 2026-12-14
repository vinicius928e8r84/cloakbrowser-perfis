import argparse
import fcntl
import json
import logging
import os
import sys
import time

from scripts.freios.app_porta.api import ClienteApp, ErroDaApi
from scripts.freios.app_porta.assinatura import ErroDeAssinatura
from scripts.freios.app_porta.ciclo import Cumprimento, Estado, cumprir
from scripts.freios.app_porta.conferencia import conferir_instalacao
from scripts.freios.app_porta.configuracao import INTERVALO, ErroDeConfiguracao, carregar
from scripts.freios.app_porta.espelho import ErroDeGit
from scripts.freios.app_porta.operacoes import Operacoes

USO = """Publica os checks Freios e Registro da PR da main como um GitHub App nosso, rodando só o código da main.

rodar: o serviço (loop, um ciclo a cada poucos segundos); é o que o systemd roda.
uma-vez: um ciclo só, para ver o que ele faria.
conferir: confere a configuração, a chave e o que o GitHub diz do App, sem publicar nada."""
SAIDA_DE_CONFIGURACAO = 78
diario = logging.getLogger("porta")


def ler_argumentos(argv):
    analisador = argparse.ArgumentParser(prog="python -m scripts.freios.app_porta", description=USO)
    analisador.add_argument("comando", nargs="?", default="rodar", choices=["rodar", "uma-vez", "conferir"])
    return analisador.parse_args(argv)


def autores_da_main(porta):
    limites = json.loads((porta / "scripts/freios/limites.json").read_text(encoding="utf-8"))
    return [item["autor_da_pr"] for item in limites["autoria"]["por_ramo"]]


def trancar(trabalho):
    trabalho.mkdir(parents=True, exist_ok=True)
    arquivo = open(trabalho / "servico.lock", "w")
    try:
        fcntl.flock(arquivo, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        arquivo.close()
        return None
    return arquivo


def preparar(operacoes):
    atualizacao = operacoes.atualizar_porta()
    if atualizacao.servico_mudou:
        return atualizacao, None
    return atualizacao, operacoes.garantir_ferramentas()


def um_passo(config, cliente, operacoes, estado):
    atualizacao, falha = preparar(operacoes)
    if atualizacao.servico_mudou:
        diario.info("o código do serviço mudou na main (%s): saio para o systemd subir a versão nova", atualizacao.sha[:12])
        return True
    if falha:
        diario.error("%s\n%s", falha.titulo, falha.texto[-2000:])
        return False
    cumprimento = Cumprimento(cliente, operacoes, estado, autores_da_main(config.porta))
    diario.info("ciclo: %s PR(s) conferida(s) na main %s", cumprir(cumprimento), atualizacao.sha[:12])
    return False


def repetir(config, cliente, operacoes, uma_vez):
    estado = Estado()
    while True:
        try:
            if um_passo(config, cliente, operacoes, estado):
                return 0
        except (ErroDaApi, ErroDeGit, ErroDeAssinatura, OSError) as erro:
            diario.error("ciclo falhou: %s", erro)
        except Exception:
            diario.exception("erro inesperado no ciclo")
        if uma_vez:
            return 0
        time.sleep(INTERVALO)


def principal(argv, env=None):
    args = ler_argumentos(argv)
    logging.basicConfig(stream=sys.stdout, level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        config = carregar(env if env is not None else os.environ)
    except ErroDeConfiguracao as erro:
        diario.error("%s", erro)
        return SAIDA_DE_CONFIGURACAO
    cliente = ClienteApp(config)
    if args.comando == "conferir":
        return conferir_instalacao(config, cliente, sys.stdout.write)
    trava = trancar(config.trabalho)
    if trava is None:
        diario.error("já existe outro serviço rodando com a pasta %s", config.trabalho)
        return 1
    with trava:
        return repetir(config, cliente, Operacoes(config, cliente), args.comando == "uma-vez")
