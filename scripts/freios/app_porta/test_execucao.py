import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

from scripts.freios.app_porta.execucao import ESTOUROU, ambiente_limpo, rodar, tirar_links_simbolicos


class AmbienteLimpo(unittest.TestCase):
    def test_nao_herda_segredos_do_ambiente_do_servico(self):
        os.environ["SEGREDO_DO_SERVICO"] = "xyz"
        self.addCleanup(os.environ.pop, "SEGREDO_DO_SERVICO")
        env = ambiente_limpo("/casa")
        self.assertNotIn("SEGREDO_DO_SERVICO", env)
        self.assertEqual(env["HOME"], "/casa")
        self.assertEqual(env["GIT_CONFIG_GLOBAL"], os.devnull)

    def test_diz_que_e_ci_para_a_autoria_reprovar_em_vez_de_so_avisar(self):
        self.assertEqual(ambiente_limpo("/casa")["CI"], "1")

    def test_pastas_das_ferramentas_vem_antes_do_path_fixo(self):
        env = ambiente_limpo("/casa", ["/venv/bin"])
        self.assertTrue(env["PATH"].startswith("/venv/bin:"))

    def test_extras_entram_por_cima(self):
        self.assertEqual(ambiente_limpo("/casa", extras={"PR": "7"})["PR"], "7")


class Rodar(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.TemporaryDirectory()
        self.addCleanup(self.pasta.cleanup)

    def test_devolve_codigo_e_saida(self):
        codigo, saida = rodar([sys.executable, "-c", "print('oi'); raise SystemExit(3)"], self.pasta.name, ambiente_limpo("/tmp"), 20)
        self.assertEqual((codigo, saida.strip()), (3, "oi"))

    def test_estouro_do_prazo_mata_o_grupo_inteiro(self):
        marca = Path(self.pasta.name) / "neto"
        neto = f"import time; time.sleep(3); open({str(marca)!r}, 'w')"
        filho = f"import subprocess, sys, time; subprocess.Popen([sys.executable, '-c', {neto!r}]); time.sleep(30)"
        inicio = time.time()
        codigo, saida = rodar([sys.executable, "-c", filho], self.pasta.name, ambiente_limpo("/tmp"), 1)
        self.assertEqual(codigo, ESTOUROU)
        self.assertIn("foi interrompido", saida)
        self.assertLess(time.time() - inicio, 10)
        time.sleep(3.5)
        self.assertFalse(marca.exists())

    def test_so_guarda_o_fim_da_saida_enorme(self):
        codigo, saida = rodar([sys.executable, "-c", "print('a'*1000000); print('FIM')"], self.pasta.name, ambiente_limpo("/tmp"), 20)
        self.assertLess(len(saida), 410000)
        self.assertTrue(saida.strip().endswith("FIM"))

    def test_nao_le_a_entrada_do_terminal(self):
        codigo, saida = rodar([sys.executable, "-c", "import sys; print(repr(sys.stdin.read()))"], self.pasta.name, ambiente_limpo("/tmp"), 20)
        self.assertEqual(saida.strip(), "''")


class LinksSimbolicos(unittest.TestCase):
    def test_tira_links_de_arquivo_e_de_pasta_e_poupa_o_git(self):
        with tempfile.TemporaryDirectory() as nome:
            raiz = Path(nome)
            (raiz / "real").mkdir()
            (raiz / "real" / "a.txt").write_text("a", encoding="utf-8")
            (raiz / ".git").mkdir()
            os.symlink("/etc/passwd", raiz / "link.txt")
            os.symlink("/etc", raiz / "pasta_link")
            os.symlink("/etc/passwd", raiz / "real" / "fundo.txt")
            os.symlink("x", raiz / ".git" / "dentro_do_git")
            self.assertEqual(sorted(tirar_links_simbolicos(raiz)), ["link.txt", "pasta_link", "real/fundo.txt"])
            self.assertTrue((raiz / "real" / "a.txt").exists())
            self.assertTrue((raiz / ".git" / "dentro_do_git").is_symlink())


if __name__ == "__main__":
    unittest.main()
