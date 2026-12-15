import unittest

from scripts.porteiro import diferenca
from scripts.porteiro.apoio_de_teste import Repositorio, linhas


class Diferenca(unittest.TestCase):
    def setUp(self):
        self.repo = Repositorio()
        self.addCleanup(self.repo.limpar)
        self.base = self.repo.commitar({
            "a.py": linhas("um", "dois", "tres", "quatro"),
            "some.py": "x\n",
            "fica.py": "x\n",
        })

    def test_mudancas_dizem_o_que_entrou_mudou_e_saiu_sem_juntar_renomeacao(self):
        head = self.repo.commitar({"a.py": linhas("um", "DOIS", "tres", "quatro"), "some.py": None, "novo/some.py": "x\n"})
        achadas = sorted((m.estado, m.caminho) for m in diferenca.mudancas(self.repo.raiz, self.base, head))
        self.assertEqual(achadas, [("A", "novo/some.py"), ("D", "some.py"), ("M", "a.py")])

    def test_linhas_novas_sao_as_do_lado_da_pr(self):
        head = self.repo.commitar({"a.py": linhas("zero", "um", "DOIS", "tres", "quatro", "cinco", "seis")})
        self.assertEqual(diferenca.linhas_novas(self.repo.raiz, self.base, head, "a.py"), {1, 3, 6, 7})

    def test_linha_apagada_nao_conta_como_linha_nova(self):
        head = self.repo.commitar({"a.py": linhas("um", "quatro")})
        self.assertEqual(diferenca.linhas_novas(self.repo.raiz, self.base, head, "a.py"), set())

    def test_arquivo_novo_tem_todas_as_linhas(self):
        head = self.repo.commitar({"b.py": linhas("a", "b", "c")})
        self.assertEqual(diferenca.linhas_novas(self.repo.raiz, self.base, head, "b.py"), {1, 2, 3})

    def test_ler_devolve_o_arquivo_daquele_commit_ou_nada(self):
        head = self.repo.commitar({"a.py": "novo\n", "some.py": None})
        self.assertEqual(diferenca.texto(self.repo.raiz, self.base, "a.py"), linhas("um", "dois", "tres", "quatro"))
        self.assertEqual(diferenca.texto(self.repo.raiz, head, "a.py"), "novo\n")
        self.assertIsNone(diferenca.ler(self.repo.raiz, head, "some.py"))
        self.assertEqual(sorted(diferenca.caminhos(self.repo.raiz, head)), ["a.py", "fica.py"])

    def test_ponto_de_saida_e_onde_o_ramo_deixou_a_main(self):
        self.repo.git("checkout", "-q", "-b", "ramo")
        head = self.repo.commitar({"b.py": "x\n"})
        self.repo.git("checkout", "-q", "main")
        self.repo.commitar({"c.py": "x\n"})
        self.assertEqual(diferenca.ponto_de_saida(self.repo.raiz, "main", head), self.base)
        self.assertEqual(diferenca.sha(self.repo.raiz, "ramo"), head)

    def test_ref_que_nao_existe_e_erro_e_nao_resultado_vazio(self):
        with self.assertRaises(diferenca.ErroDoGit):
            diferenca.mudancas(self.repo.raiz, self.base, "nao-existe")

    def test_gitattributes_da_pr_nao_esconde_linha_nova_nem_apagada(self):
        head = self.repo.commitar({
            ".gitattributes": "*.py -diff\n",
            "a.py": linhas("um", "DOIS", "tres", "quatro", "cinco"),
            "some.py": "y\nz\n",
        })
        self.assertEqual(diferenca.linhas_novas(self.repo.raiz, self.base, head, "a.py"), {2, 5})
        self.assertEqual(diferenca.linhas_apagadas(self.repo.raiz, self.base, head, "a.py"), 1)
        self.assertEqual(diferenca.linhas_novas(self.repo.raiz, self.base, head, "some.py"), {1, 2})
        self.assertEqual(diferenca.linhas_apagadas(self.repo.raiz, self.base, head, "some.py"), 1)

    def test_linhas_apagadas_conta_as_do_lado_da_main(self):
        head = self.repo.commitar({"a.py": linhas("um", "quatro")})
        self.assertEqual(diferenca.linhas_apagadas(self.repo.raiz, self.base, head, "a.py"), 2)
        self.assertEqual(diferenca.linhas_apagadas(self.repo.raiz, self.base, head, "fica.py"), 0)


if __name__ == "__main__":
    unittest.main()
