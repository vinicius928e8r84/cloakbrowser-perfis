import hashlib
import shutil
import sys
from pathlib import Path

from scripts.freios.app_porta.checks import Resultado
from scripts.freios.app_porta.configuracao import LIMITE_DE_FERRAMENTAS
from scripts.freios.app_porta.execucao import ambiente_limpo, rodar

ARQUIVOS_DA_RECEITA = ("requirements.txt", "package.json", "package-lock.json")
PASTA_DOS_FREIOS = Path("scripts") / "freios"


def receita(porta):
    resumo = hashlib.sha256()
    for nome in ARQUIVOS_DA_RECEITA:
        arquivo = porta / PASTA_DOS_FREIOS / nome
        resumo.update(nome.encode("utf-8") + b"\0")
        resumo.update(arquivo.read_bytes() if arquivo.exists() else b"")
    return resumo.hexdigest()


class Ferramentas:
    def __init__(self, config, casa):
        self.porta = config.porta
        self.venv = config.trabalho / "venv"
        self.marca = config.trabalho / "ferramentas.sha256"
        self.casa = Path(casa)

    @property
    def pastas_do_path(self):
        return [self.venv / "bin", self.porta / PASTA_DOS_FREIOS / "node_modules" / ".bin", *self.pastas_do_node()]

    def pastas_do_node(self):
        node = shutil.which("node")
        return [Path(node).parent] if node else []

    def em_dia(self):
        return self.marca.exists() and self.marca.read_text(encoding="utf-8").strip() == receita(self.porta)

    def passos(self):
        freios = self.porta / PASTA_DOS_FREIOS
        return [
            [sys.executable, "-m", "venv", "--clear", str(self.venv)],
            [str(self.venv / "bin" / "pip"), "install", "--disable-pip-version-check", "--quiet", "-r", str(freios / "requirements.txt")],
            ["npm", "ci", "--ignore-scripts", "--no-audit", "--no-fund", "--prefix", str(freios)],
        ]

    def garantir(self):
        if self.em_dia():
            return None
        env = ambiente_limpo(self.casa, self.pastas_do_path)
        for passo in self.passos():
            codigo, saida = rodar(passo, self.porta, env, LIMITE_DE_FERRAMENTAS)
            if codigo != 0:
                return Resultado(False, "Não consegui instalar o ruff e o ESLint da main", saida, retentar=True)
        self.marca.write_text(receita(self.porta), encoding="utf-8")
        return None
