import os
import subprocess
import tempfile
from pathlib import Path


class Repositorio:
    def __init__(self):
        self._herdadas = {n: os.environ.pop(n) for n in list(os.environ) if n.startswith("GIT_")}
        self._pasta = tempfile.TemporaryDirectory()
        self.raiz = Path(self._pasta.name)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "dono@example.com")
        self.git("config", "user.name", "Dono")
        self.git("config", "commit.gpgsign", "false")

    def git(self, *args):
        resposta = subprocess.run(["git", *args], cwd=self.raiz, capture_output=True, check=True)
        return resposta.stdout.decode("utf-8", errors="replace")

    def commitar(self, arquivos, mensagem="commit"):
        for caminho, conteudo in arquivos.items():
            destino = self.raiz / caminho
            if conteudo is None:
                self.git("rm", "-q", caminho)
                continue
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_bytes(conteudo.encode("utf-8") if isinstance(conteudo, str) else conteudo)
            self.git("add", caminho)
        self.git("commit", "-q", "--allow-empty", "-m", mensagem)
        return self.git("rev-parse", "HEAD").strip()

    def limpar(self):
        self._pasta.cleanup()
        os.environ.update(self._herdadas)


def linhas(*partes):
    return "\n".join(partes) + "\n"
