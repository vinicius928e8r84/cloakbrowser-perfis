import os
import subprocess
import tempfile
from pathlib import Path

from scripts.freios.app_porta.apoio_de_teste import chave_de_teste, configuracao_de

AMBIENTE = {
    **{n: v for n, v in os.environ.items() if not n.startswith("GIT_")},
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.com",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.com",
}


def git(pasta, *args):
    feito = subprocess.run(["git", *args], cwd=pasta, env=AMBIENTE, capture_output=True, check=True)
    return feito.stdout.decode("utf-8").strip()


class RemotoDeMentira:
    def __init__(self, raiz):
        self.raiz = Path(raiz)
        self.bare = self.raiz / "remoto.git"
        self.oficina = self.raiz / "oficina"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.bare)], env=AMBIENTE, check=True)
        subprocess.run(["git", "clone", "-q", str(self.bare), str(self.oficina)], env=AMBIENTE, check=True, capture_output=True)

    def escrever(self, arquivos):
        for caminho, conteudo in arquivos.items():
            destino = self.oficina / caminho
            destino.parent.mkdir(parents=True, exist_ok=True)
            if destino.is_symlink() or destino.exists():
                destino.unlink()
            if isinstance(conteudo, tuple):
                os.symlink(conteudo[1], destino)
            else:
                destino.write_text(conteudo, encoding="utf-8")

    def commit_na_main(self, arquivos, mensagem="main"):
        if subprocess.run(["git", "rev-parse", "--verify", "-q", "main"], cwd=self.oficina, env=AMBIENTE, capture_output=True).returncode == 0:
            git(self.oficina, "checkout", "-q", "main")
        self.escrever(arquivos)
        git(self.oficina, "add", "-A")
        git(self.oficina, "commit", "-q", "-m", mensagem)
        git(self.oficina, "push", "-q", "origin", "main")
        return git(self.oficina, "rev-parse", "HEAD")

    def abrir_pr(self, numero, arquivos, mensagem="pr"):
        git(self.oficina, "checkout", "-q", "-B", f"pr-{numero}", "main")
        self.escrever(arquivos)
        git(self.oficina, "add", "-A")
        git(self.oficina, "commit", "-q", "-m", mensagem)
        head = git(self.oficina, "rev-parse", "HEAD")
        git(self.oficina, "push", "-q", "origin", f"HEAD:refs/pull/{numero}/head", "--force")
        git(self.oficina, "checkout", "-q", "main")
        return head


class ComRemoto:
    def preparar_remoto(self, arquivos_da_main):
        self.raiz_tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.raiz_tmp.cleanup)
        raiz = Path(self.raiz_tmp.name)
        self.remoto = RemotoDeMentira(raiz)
        self.main = self.remoto.commit_na_main(arquivos_da_main)
        chave, _ = chave_de_teste()
        self.config = configuracao_de(raiz, chave, "http://127.0.0.1:1", git_url=str(self.remoto.bare))
        self.config.trabalho.mkdir()
        subprocess.run(["git", "clone", "-q", str(self.remoto.bare), str(self.config.porta)], env=AMBIENTE, check=True, capture_output=True)
        self.casa = raiz / "casa"
        self.casa.mkdir()
