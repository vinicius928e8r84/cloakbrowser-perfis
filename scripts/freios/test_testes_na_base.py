import contextlib
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.freios import testes_na_base
from scripts.freios.testes_na_base import decisao, separar

PRODUTO = "backend/conta.py"
TESTE = "backend/tests/test_conta.py"


class Separar(unittest.TestCase):
    def test_separa_produto_de_teste_e_ignora_o_resto(self):
        arquivos = [PRODUTO, TESTE, "backend/tests/conftest.py", "backend/pacote/x.py", "README.md", "frontend/a.ts"]
        self.assertEqual(separar(arquivos), ([PRODUTO], [TESTE]))


class Decisao(unittest.TestCase):
    def test_sem_produto_nao_ha_o_que_provar(self):
        self.assertTrue(decisao([], [], None)[0])
        self.assertTrue(decisao([], [TESTE], None)[0])

    def test_produto_sem_teste_reprova(self):
        ok, mensagem = decisao([PRODUTO], [], None)
        self.assertFalse(ok)
        self.assertIn("nenhum teste", mensagem)

    def test_teste_que_passa_na_base_reprova(self):
        ok, mensagem = decisao([PRODUTO], [TESTE], 0)
        self.assertFalse(ok)
        self.assertIn("passam também", mensagem)

    def test_nenhum_teste_coletado_nao_prova(self):
        self.assertFalse(decisao([PRODUTO], [TESTE], 5)[0])

    def test_teste_que_falha_na_base_passa(self):
        for codigo in (1, 2):
            self.assertTrue(decisao([PRODUTO], [TESTE], codigo)[0])


def sh(pasta, *args):
    subprocess.run(args, cwd=pasta, check=True, capture_output=True)


class DeVerdade(unittest.TestCase):
    def repo(self, pasta, antes, depois):
        raiz = Path(pasta)
        sh(raiz, "git", "init", "-q", "-b", "main")
        sh(raiz, "git", "config", "user.email", "a@b")
        sh(raiz, "git", "config", "user.name", "a")
        (raiz / "backend/tests").mkdir(parents=True)
        (raiz / PRODUTO).write_text(antes)
        sh(raiz, "git", "add", "-A")
        sh(raiz, "git", "commit", "-q", "-m", "base")
        sh(raiz, "git", "update-ref", "refs/remotes/origin/main", "HEAD")
        (raiz / PRODUTO).write_text(depois)
        (raiz / TESTE).write_text("import unittest\nfrom backend.conta import dobro\n\n\nclass T(unittest.TestCase):\n    def test_dobro(self):\n        self.assertEqual(dobro(2), 4)\n")
        (raiz / "backend/__init__.py").write_text("")
        sh(raiz, "git", "add", "-A")
        sh(raiz, "git", "commit", "-q", "-m", "pr")
        return raiz

    def rodar(self, antes, depois):
        with tempfile.TemporaryDirectory() as pasta:
            raiz = self.repo(pasta, antes, depois)
            saida = io.StringIO()
            with contextlib.redirect_stdout(saida):
                codigo = testes_na_base.main(["--pr", str(raiz), "--comando", f"{sys.executable} -m unittest"])
        return codigo, saida.getvalue()

    def test_conserto_que_o_teste_prova_passa(self):
        codigo, saida = self.rodar("def dobro(x):\n    return x + 1\n", "def dobro(x):\n    return x * 2\n")
        self.assertEqual(codigo, 0, saida)

    def test_teste_que_nao_prova_nada_reprova(self):
        codigo, saida = self.rodar("def dobro(x):\n    return x * 2\n", "def dobro(x):\n    return x + x\n")
        self.assertEqual(codigo, 1, saida)
        self.assertIn("passam também", saida)
