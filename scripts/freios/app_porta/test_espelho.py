import shutil
import unittest

from scripts.freios.app_porta.apoio_de_git import ComRemoto, git
from scripts.freios.app_porta.espelho import CabecaMudou, ErroDeGit, Repositorios, cabecalho_de_acesso

SERVICO = {"scripts/freios/app_porta/servico.py": "v1\n"}
BASE = {"README.md": "oi\n", **SERVICO}


class Espelho(ComRemoto, unittest.TestCase):
    def setUp(self):
        self.preparar_remoto(BASE)
        self.repositorios = Repositorios(self.config, self.casa)


class AtualizarAPorta(Espelho):
    def test_leva_a_porta_para_a_main_de_agora(self):
        nova = self.remoto.commit_na_main({"README.md": "novo\n"})
        sha, mudou = self.repositorios.atualizar_porta("t")
        self.assertEqual(sha, nova)
        self.assertEqual((self.config.porta / "README.md").read_text(encoding="utf-8"), "novo\n")
        self.assertFalse(mudou)

    def test_avisa_quando_o_codigo_do_servico_mudou_na_main(self):
        self.remoto.commit_na_main({"scripts/freios/app_porta/servico.py": "v2\n"})
        self.assertTrue(self.repositorios.atualizar_porta("t")[1])
        self.assertFalse(self.repositorios.atualizar_porta("t")[1])

    def test_descarta_mudanca_local_e_arquivo_solto_na_porta(self):
        (self.config.porta / "README.md").write_text("mexido\n", encoding="utf-8")
        (self.config.porta / "solto.py").write_text("x\n", encoding="utf-8")
        self.repositorios.atualizar_porta("t")
        self.assertEqual((self.config.porta / "README.md").read_text(encoding="utf-8"), "oi\n")
        self.assertFalse((self.config.porta / "solto.py").exists())

    def test_o_token_nao_fica_gravado_no_repositorio(self):
        self.repositorios.atualizar_porta("ghs_segredo")
        config = (self.config.porta / ".git" / "config").read_text(encoding="utf-8")
        self.assertNotIn("ghs_segredo", config)
        self.assertNotIn("extraheader", config)

    def test_clona_a_porta_na_primeira_vez(self):
        shutil.rmtree(self.config.porta)
        sha, mudou = self.repositorios.atualizar_porta("t")
        self.assertEqual(sha, self.main)
        self.assertFalse(mudou)

    def test_erro_do_git_vira_erro_de_git(self):
        shutil.rmtree(self.remoto.bare)
        with self.assertRaises(ErroDeGit):
            self.repositorios.atualizar_porta("t")


class PrepararAPr(Espelho):
    def test_checkout_no_head_exato_com_a_main_como_origin_main(self):
        head = self.remoto.abrir_pr(7, {"novo.txt": "da pr\n"})
        pasta, _ = self.repositorios.preparar_pr(7, head, "t")
        self.assertEqual(git(pasta, "rev-parse", "HEAD"), head)
        self.assertEqual((pasta / "novo.txt").read_text(encoding="utf-8"), "da pr\n")
        self.assertEqual(git(pasta, "rev-parse", "origin/main"), self.main)
        self.assertEqual(git(pasta, "log", "--format=%s", "origin/main..HEAD"), "pr")

    def test_head_diferente_do_esperado_levanta_cabeca_mudou(self):
        self.remoto.abrir_pr(7, {"novo.txt": "da pr\n"})
        with self.assertRaises(CabecaMudou):
            self.repositorios.preparar_pr(7, "f" * 40, "t")

    def test_pr_inexistente_vira_erro_de_git(self):
        with self.assertRaises(ErroDeGit):
            self.repositorios.preparar_pr(99, "f" * 40, "t")

    def test_links_simbolicos_da_pr_saem_do_disco_e_sao_avisados(self):
        head = self.remoto.abrir_pr(8, {"ladrao.py": ("link", "/etc/passwd"), "pasta/ok.py": "x = 1\n"})
        pasta, tirados = self.repositorios.preparar_pr(8, head, "t")
        self.assertEqual(tirados, ["ladrao.py"])
        self.assertFalse((pasta / "ladrao.py").exists() or (pasta / "ladrao.py").is_symlink())
        self.assertTrue((pasta / "pasta" / "ok.py").exists())
        self.assertIn("ladrao.py", git(pasta, "ls-files"))

    def test_nao_herda_gancho_nem_configuracao_do_repositorio_da_porta(self):
        head = self.remoto.abrir_pr(9, {"a.txt": "a\n"})
        pasta, _ = self.repositorios.preparar_pr(9, head, "t")
        self.assertEqual([p.name for p in (pasta / ".git" / "hooks").glob("*")], [])

    def test_refaz_a_pasta_a_cada_pr(self):
        primeiro = self.remoto.abrir_pr(1, {"um.txt": "1\n"})
        segundo = self.remoto.abrir_pr(2, {"dois.txt": "2\n"})
        self.repositorios.preparar_pr(1, primeiro, "t")
        pasta, _ = self.repositorios.preparar_pr(2, segundo, "t")
        self.assertFalse((pasta / "um.txt").exists())
        self.assertTrue((pasta / "dois.txt").exists())


class CabecalhoDeAcesso(unittest.TestCase):
    def test_vai_por_variavel_de_ambiente_e_nao_por_argumento(self):
        extras = cabecalho_de_acesso("ghs_x")
        self.assertEqual(extras["GIT_CONFIG_KEY_0"], "http.extraheader")
        self.assertTrue(extras["GIT_CONFIG_VALUE_0"].startswith("Authorization: Basic "))
        self.assertNotIn("ghs_x", extras["GIT_CONFIG_VALUE_0"])


if __name__ == "__main__":
    unittest.main()
