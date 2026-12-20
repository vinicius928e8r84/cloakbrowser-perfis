import shutil
import sys

from scripts.freios.app_porta.checks import Resultado
from scripts.freios.app_porta.configuracao import (
    LIMITE_DO_REGISTRO,
    LIMITE_DOS_FREIOS,
    PERMISSOES_DO_GIT,
    PERMISSOES_DO_REGISTRO,
)
from scripts.freios.app_porta.espelho import ErroDeGit, Repositorios
from scripts.freios.app_porta.execucao import ambiente_limpo, rodar
from scripts.freios.app_porta.ferramentas import Ferramentas

REGISTRO_LEU_MAL = 2


class Atualizacao:
    def __init__(self, sha, servico_mudou):
        self.sha = sha
        self.servico_mudou = servico_mudou


class Operacoes:
    def __init__(self, config, cliente):
        self.config = config
        self.cliente = cliente
        self.casa = config.trabalho / "casa"
        self.casa.mkdir(parents=True, exist_ok=True)
        self.repositorios = Repositorios(config, self.casa)
        self.ferramentas = Ferramentas(config, self.casa)

    def atualizar_porta(self):
        sha, mudou = self.repositorios.atualizar_porta(self.cliente.token(PERMISSOES_DO_GIT))
        return Atualizacao(sha, mudou)

    def garantir_ferramentas(self):
        return self.ferramentas.garantir()

    def rodar_freios(self, pr):
        token = self.cliente.token(PERMISSOES_DO_GIT)
        try:
            pasta, links = self.repositorios.preparar_pr(pr["number"], pr["head"]["sha"], token)
        except ErroDeGit as erro:
            return Resultado(False, "Não consegui buscar a PR", str(erro), retentar=True)
        extras = {"FREIOS_RAMO": pr["head"]["ref"], "FREIOS_AUTOR_DA_PR": pr["user"]["login"]}
        env = ambiente_limpo(self.casa, self.ferramentas.pastas_do_path, extras)
        porta = self.config.porta
        arquivo = self.config.trabalho / "freios.txt"
        codigo, saida = rodar(
            [sys.executable, "-I", str(porta / "scripts/freios/freios.py"), "--tudo", "--sem-testes"], pasta, env, LIMITE_DOS_FREIOS
        )
        arquivo.write_text(saida, encoding="utf-8")
        pulo, saida_do_pulo = rodar([sys.executable, "-E", "-s", "-m", "scripts.freios.sem_pulo", str(arquivo)], porta, env, LIMITE_DO_REGISTRO)
        aviso = f"Links simbólicos tirados do disco antes dos freios (eles os leem do índice): {', '.join(links)}\n\n" if links else ""
        texto = f"{aviso}{saida}\n--- ferramentas puladas ---\n{saida_do_pulo}"
        if codigo == 0 and pulo == 0:
            return Resultado(True, "Freios: tudo certo", texto)
        return Resultado(False, "Freios: reprovou", texto)

    def rodar_registro(self, pr):
        head = pr["head"]["sha"]
        token = self.cliente.token(PERMISSOES_DO_REGISTRO)
        extras = {
            "GITHUB_TOKEN": token,
            "GITHUB_REPOSITORY": self.config.repositorio,
            "GITHUB_API_URL": self.config.api_url,
            "PR": str(pr["number"]),
            "HEAD": head,
        }
        env = ambiente_limpo(self.casa, extras=extras)
        codigo, saida = rodar([sys.executable, "-E", "-s", "-m", "scripts.freios.registro_da_pr"], self.config.porta, env, LIMITE_DO_REGISTRO)
        if codigo == REGISTRO_LEU_MAL or codigo > 1:
            return Resultado(False, "Registro da PR: erro ao ler a PR", saida, retentar=True)
        return Resultado(codigo == 0, "Registro da PR: ok" if codigo == 0 else "Registro da PR: reprovou", saida)

    def limpar(self):
        shutil.rmtree(self.repositorios.pr, ignore_errors=True)
