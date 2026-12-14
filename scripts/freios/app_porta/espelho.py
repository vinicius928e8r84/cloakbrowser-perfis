import base64
import shutil
import subprocess
from pathlib import Path

from scripts.freios.app_porta.execucao import ambiente_limpo, tirar_links_simbolicos

PASTA_DO_SERVICO = "scripts/freios/app_porta"
PRAZO_DO_GIT = 600


class ErroDeGit(Exception):
    pass


class CabecaMudou(Exception):
    pass


def cabecalho_de_acesso(token):
    credencial = base64.b64encode(f"x-access-token:{token}".encode("ascii")).decode("ascii")
    return {
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_KEY_0": "http.extraheader",
        "GIT_CONFIG_VALUE_0": f"Authorization: Basic {credencial}",
    }


class Repositorios:
    def __init__(self, config, casa):
        self.config = config
        self.casa = Path(casa)
        self.porta = config.porta
        self.pr = config.trabalho / "pr"

    def git(self, *args, cwd, token=None):
        extras = cabecalho_de_acesso(token) if token else None
        resposta = subprocess.run(
            ["git", "-c", "core.quotepath=off", *args],
            cwd=cwd, env=ambiente_limpo(self.casa, extras=extras), capture_output=True, check=False, timeout=PRAZO_DO_GIT,
        )
        if resposta.returncode != 0:
            erro = resposta.stderr.decode("utf-8", errors="replace").strip()
            raise ErroDeGit(f"git {args[0]} falhou: {erro}")
        return resposta.stdout.decode("utf-8", errors="replace").strip()

    def arvore_do_servico(self):
        return self.git("rev-parse", f"HEAD:{PASTA_DO_SERVICO}", cwd=self.porta)

    def clonar_a_porta(self, token):
        shutil.rmtree(self.porta, ignore_errors=True)
        self.porta.parent.mkdir(parents=True, exist_ok=True)
        self.git("clone", "--quiet", "--no-tags", "--branch", "main", "--template=", self.config.url_do_git, str(self.porta), cwd=self.porta.parent, token=token)

    def atualizar_porta(self, token):
        if not (self.porta / ".git").exists():
            self.clonar_a_porta(token)
        antes = self.arvore_do_servico()
        self.git("fetch", "--quiet", "--no-tags", "origin", "+refs/heads/main:refs/remotes/origin/main", cwd=self.porta, token=token)
        self.git("checkout", "--quiet", "--force", "-B", "main", "origin/main", cwd=self.porta)
        self.git("clean", "--quiet", "-fd", cwd=self.porta)
        return self.git("rev-parse", "HEAD", cwd=self.porta), antes != self.arvore_do_servico()

    def preparar_pr(self, numero, head, token):
        referencia = f"refs/pulls/{int(numero)}"
        self.git("fetch", "--quiet", "--no-tags", "origin", f"+refs/pull/{int(numero)}/head:{referencia}", cwd=self.porta, token=token)
        if self.git("rev-parse", referencia, cwd=self.porta) != head:
            raise CabecaMudou(f"o head da PR {numero} mudou durante a leitura")
        shutil.rmtree(self.pr, ignore_errors=True)
        self.git("clone", "--quiet", "--no-checkout", "--template=", str(self.porta), str(self.pr), cwd=self.porta.parent)
        self.git("fetch", "--quiet", "--no-tags", "origin", f"+{referencia}:refs/remotes/pr/head", cwd=self.pr)
        self.git("checkout", "--quiet", "--detach", head, cwd=self.pr)
        return self.pr, tirar_links_simbolicos(self.pr)
