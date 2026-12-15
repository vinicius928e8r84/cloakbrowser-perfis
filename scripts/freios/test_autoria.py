import os
import unittest
from unittest import mock

from scripts.freios import autoria
from scripts.freios.apoio_de_teste import RepositorioTemporario
from scripts.freios.git import montar_contexto

DONO = "dono@example.com"
ROBO = "robo@example.com"
COLEGA = "colega@example.com"
COLEGA_REAL = "367934038+Kyph3rzer0@users.noreply.github.com"
LIMITES_DE_TESTE = {
    "autoria": {
        "emails_do_dono": ["Dono@Example.com"],
        "emails_de_commit_aceitos": ["noreply@github.com"],
        "por_ramo": [{"prefixo": "dependabot/github_actions/", "autor_da_pr": "dependabot[bot]", "emails": [ROBO]}],
        "colaboradores": [{"login": "colega", "emails": [COLEGA]}],
    },
}


class TesteDeAutoria(unittest.TestCase):
    def setUp(self):
        self.repo = RepositorioTemporario()
        self.addCleanup(self.repo.limpar)
        self.repo.adicionar("a.txt", "base\n")
        self.repo.commitar("base", email="outra@pessoa.com")
        self.repo.git("branch", "base")
        self.contador = 0

    def commitar(self, mensagem, email=DONO, extra=()):
        self.contador += 1
        self.repo.adicionar(f"f{self.contador}.txt", "x\n")
        return self.repo.commitar(mensagem, email=email, extra=extra)

    def verificar(self, base="base", herdados=()):
        ctx = montar_contexto(self.repo.raiz, "tudo", base)
        config = {**LIMITES_DE_TESTE["autoria"], "commits_com_autoria_herdada": herdados}
        ctx.limites = {**ctx.limites, "autoria": config}
        return autoria.verificar(ctx), ctx

    def test_commits_do_dono_sem_coautor_passam(self):
        self.commitar("um")
        self.commitar("dois")
        self.assertEqual(self.verificar()[0], [])

    def test_o_commit_da_base_nao_e_conferido(self):
        self.assertEqual(self.verificar()[0], [])

    def test_email_do_dono_ignora_maiusculas(self):
        self.commitar("um", email="DONO@example.com")
        self.assertEqual(self.verificar()[0], [])

    def test_autor_de_fora_falha(self):
        sha = self.commitar("de fora", email="intruso@example.com")
        achados, _ = self.verificar()
        self.assertEqual(len(achados), 1)
        self.assertIn(sha[:7], achados[0].detalhe)
        self.assertIn("autor intruso@example.com", achados[0].detalhe)

    def test_commit_herdado_so_autoriza_o_sha_inteiro(self):
        herdado = self.commitar("importado", email=ROBO)
        novo = self.commitar("novo com o mesmo autor", email=ROBO)
        achados, _ = self.verificar(herdados=[herdado])
        self.assertEqual(len(achados), 1)
        self.assertIn(novo[:7], achados[0].detalhe)
        self.assertEqual(len(self.verificar(herdados=[herdado[:7]])[0]), 2)

    def test_commit_herdado_ainda_reprova_com_coautor(self):
        herdado = self.commitar("importado\n\nCo-authored-by: Dono <dono@example.com>", email=ROBO)
        achados, _ = self.verificar(herdados=[herdado])
        self.assertEqual(len(achados), 1)
        self.assertIn("Co-authored-by", achados[0].detalhe)

    def test_coautor_falha_mesmo_que_seja_o_dono(self):
        self.commitar("um\n\nCo-authored-by: Dono <dono@example.com>")
        achados, _ = self.verificar()
        self.assertEqual(len(achados), 1)
        self.assertIn("Co-authored-by", achados[0].detalhe)

    def test_coautor_em_minusculas_tambem_falha(self):
        self.commitar("um\n\nco-authored-by: Alguem <a@b.com>")
        self.assertEqual(len(self.verificar()[0]), 1)

    def test_committer_diferente_do_dono_falha_e_o_do_github_passa(self):
        self.repo.git("config", "user.email", "outro@example.com")
        self.commitar("committer de fora")
        self.assertEqual(len(self.verificar()[0]), 1)
        self.repo.git("reset", "-q", "--hard", "base")
        self.repo.git("config", "user.email", "noreply@github.com")
        self.commitar("pelo github")
        self.assertEqual(self.verificar()[0], [])

    def test_so_aponta_os_commits_ruins(self):
        self.commitar("bom")
        self.commitar("ruim", email="intruso@example.com")
        self.commitar("bom de novo")
        achados, _ = self.verificar()
        self.assertEqual(len(achados), 1)
        self.assertIn("ruim", achados[0].detalhe)

    def test_sem_a_base_avisa_e_nao_falha(self):
        self.commitar("um", email="intruso@example.com")
        achados, ctx = self.verificar(base="origin/main")
        self.assertEqual(achados, [])
        self.assertEqual(len(ctx.avisos), 1)

    def test_no_ci_sem_a_base_falha(self):
        self.commitar("um")
        with mock.patch.dict(os.environ, {"CI": "true"}):
            achados, _ = self.verificar(base="origin/main")
        self.assertEqual(len(achados), 1)
        self.assertIn("fetch-depth", achados[0].detalhe)

    def com_ramo(self, ramo, autor_da_pr):
        ambiente = {"FREIOS_RAMO": ramo, "FREIOS_AUTOR_DA_PR": autor_da_pr}
        return mock.patch.dict(os.environ, ambiente)

    def test_o_robo_so_passa_no_ramo_das_acoes_aberto_por_ele(self):
        self.commitar("sobe a acao", email=ROBO)
        with self.com_ramo("dependabot/github_actions/actions/checkout-9", "dependabot[bot]"):
            self.assertEqual(self.verificar()[0], [])

    def test_o_robo_falha_fora_do_ramo_das_acoes(self):
        self.commitar("sobe o pacote", email=ROBO)
        with self.com_ramo("dependabot/pip/backend/python-1", "dependabot[bot]"):
            self.assertEqual(len(self.verificar()[0]), 1)

    def test_ramo_com_o_nome_do_robo_aberto_por_outra_pessoa_falha(self):
        self.commitar("disfarce", email=ROBO)
        with self.com_ramo("dependabot/github_actions/x", "alguem"):
            self.assertEqual(len(self.verificar()[0]), 1)

    def test_o_robo_falha_sem_ramo_nenhum(self):
        self.commitar("sem ramo", email=ROBO)
        with mock.patch.dict(os.environ):
            os.environ.pop("FREIOS_RAMO", None)
            os.environ.pop("FREIOS_AUTOR_DA_PR", None)
            self.assertEqual(len(self.verificar()[0]), 1)

    def test_o_robo_nao_escapa_do_coautor(self):
        self.commitar("um" + chr(10) * 2 + "Co-authored-by: A <a@b.com>", email=ROBO)
        with self.com_ramo("dependabot/github_actions/x", "dependabot[bot]"):
            self.assertEqual(len(self.verificar()[0]), 1)

    def test_o_colaborador_passa_na_pr_aberta_por_ele(self):
        self.commitar("do colega", email=COLEGA)
        with self.com_ramo("qualquer/ramo", "colega"):
            self.assertEqual(self.verificar()[0], [])

    def test_o_email_do_colaborador_falha_na_pr_aberta_pelo_dono(self):
        self.commitar("do colega", email=COLEGA)
        with self.com_ramo("qualquer/ramo", "dono"):
            self.assertEqual(len(self.verificar()[0]), 1)

    def test_o_email_do_colaborador_falha_na_pr_aberta_por_outra_pessoa(self):
        self.commitar("do colega", email=COLEGA)
        with self.com_ramo("qualquer/ramo", "alguem"):
            self.assertEqual(len(self.verificar()[0]), 1)

    def test_outro_email_falha_na_pr_do_colaborador(self):
        self.commitar("de outro", email="outro@example.com")
        with self.com_ramo("qualquer/ramo", "colega"):
            self.assertEqual(len(self.verificar()[0]), 1)

    def test_o_colaborador_nao_escapa_do_coautor(self):
        self.commitar("um" + chr(10) * 2 + "Co-authored-by: A <a@example.com>", email=COLEGA)
        with self.com_ramo("qualquer/ramo", "colega"):
            self.assertEqual(len(self.verificar()[0]), 1)

    def test_o_colaborador_nao_vale_como_dono_sem_pr(self):
        self.commitar("do colega", email=COLEGA)
        with mock.patch.dict(os.environ):
            os.environ.pop("FREIOS_RAMO", None)
            os.environ.pop("FREIOS_AUTOR_DA_PR", None)
            self.assertEqual(len(self.verificar()[0]), 1)

    def verificar_com_os_limites_reais(self):
        ctx = montar_contexto(self.repo.raiz, "tudo", "base")
        return autoria.verificar(ctx)

    def test_limites_reais_aceitam_so_o_email_do_colaborador_na_pr_dele(self):
        self.repo.git("config", "user.email", COLEGA_REAL)
        self.commitar("do colaborador", email=COLEGA_REAL)
        with self.com_ramo("qualquer/ramo", "Kyph3rzer0"):
            self.assertEqual(self.verificar_com_os_limites_reais(), [])
        with self.com_ramo("qualquer/ramo", "vinicius928e8r84"):
            self.assertEqual(len(self.verificar_com_os_limites_reais()), 1)
        self.repo.git("reset", "-q", "--hard", "base")
        self.commitar("de outro", email="outro@example.com")
        with self.com_ramo("qualquer/ramo", "Kyph3rzer0"):
            self.assertEqual(len(self.verificar_com_os_limites_reais()), 1)

    def test_login_parecido_com_o_do_colaborador_falha(self):
        self.repo.git("config", "user.email", COLEGA_REAL)
        self.commitar("do colaborador", email=COLEGA_REAL)
        for login in ("Kyph3rzer0-x", "xKyph3rzer0", "kyph3rzer0"):
            with self.subTest(login=login), self.com_ramo("qualquer/ramo", login):
                self.assertEqual(len(self.verificar_com_os_limites_reais()), 1)

    def test_login_parecido_com_o_do_robo_falha(self):
        self.commitar("sobe a acao", email=ROBO)
        with self.com_ramo("dependabot/github_actions/x", "dependabot[bot]x"):
            self.assertEqual(len(self.verificar()[0]), 1)

    def test_limites_reais_listam_um_colaborador_com_um_so_email(self):
        config = montar_contexto(self.repo.raiz, "tudo", "base").limites["autoria"]
        self.assertEqual(config["colaboradores"], [{"login": "Kyph3rzer0", "emails": [COLEGA_REAL]}])
        self.assertEqual(config["emails_de_commit_aceitos"], ["noreply@github.com"])


if __name__ == "__main__":
    unittest.main()
