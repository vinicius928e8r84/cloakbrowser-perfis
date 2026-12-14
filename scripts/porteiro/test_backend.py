import tempfile
import unittest
from pathlib import Path

from scripts.porteiro import antigos, backend
from scripts.porteiro.apoio_de_teste import Repositorio, linhas

LIMITES = {"teto_de_mutantes": 16, "teto_de_mutantes_do_teste_alterado": 16, "segundos_por_mutante": 60, "fator_do_tempo": 3}
CONTA = linhas(
    "def soma(a, b):",
    "    return a + b",
    "",
    "",
    "def maior(a, b):",
    "    if a > b:",
    "        return a",
    "    return b",
)
TESTES = linhas(
    "from backend import conta",
    "",
    "",
    "def test_soma():",
    "    assert conta.soma(2, 3) == 5",
    "",
    "",
    "def test_maior():",
    "    assert conta.maior(2, 1) == 2",
    "    assert conta.maior(1, 2) == 2",
    "    assert conta.maior(2, 2) == 2",
)
DOBRO = linhas("", "", "def dobro(x):", "    if x > 100:", "        return 0", "    return x * 2")


class Arnes(unittest.TestCase):
    def setUp(self):
        self.repo = Repositorio()
        self.addCleanup(self.repo.limpar)
        self.base = self.repo.commitar({
            "backend/__init__.py": "",
            "backend/conta.py": CONTA,
            "backend/tests/__init__.py": "",
            "backend/tests/test_conta.py": TESTES,
        })
        self._trabalho = tempfile.TemporaryDirectory()
        self.addCleanup(self._trabalho.cleanup)

    def conferir(self, arquivos):
        head = self.repo.commitar(arquivos)
        plano = backend.planejar(self.repo.raiz, self.base, head)
        return plano, backend.conferir(self.repo.raiz, plano, LIMITES, Path(self._trabalho.name) / "t", 2)


class OPlano(Arnes):
    def test_separa_produto_testes_antigos_e_versoes_da_main(self):
        head = self.repo.commitar({
            "backend/conta.py": CONTA + DOBRO,
            "backend/nova.py": "x = 1\n",
            "backend/tests/test_conta.py": TESTES + "\n\ndef test_dobro():\n    assert conta.dobro(3) == 6\n",
            "backend/tests/test_nova.py": "def test_x():\n    assert True\n",
            "frontend/src/App.tsx": "export const a = 1;\n",
        })
        plano = backend.planejar(self.repo.raiz, self.base, head)
        self.assertEqual(plano.produto, {"backend/conta.py": {9, 10, 11, 12, 13, 14}, "backend/nova.py": {1}})
        self.assertEqual(plano.casos_antigos, ("backend/tests/test_conta.py",))
        self.assertEqual(plano.casos_alterados, {})
        self.assertEqual(plano.versoes_da_main, {"backend/tests/test_conta.py": TESTES.encode()})

    def test_pr_que_nao_toca_em_python_nao_tem_trabalho(self):
        plano, resultado = self.conferir({"frontend/src/App.tsx": "export const a = 1;\n"})
        self.assertFalse(plano.tem_trabalho)
        self.assertEqual(resultado, {"pedidos": [], "nada_a_conferir": True})


class LinhasNovas(Arnes):
    def test_codigo_novo_bem_testado_mata_todos_os_mutantes(self):
        teste = linhas("", "", "def test_dobro():", "    assert conta.dobro(3) == 6", "    assert conta.dobro(100) == 200", "    assert conta.dobro(101) == 0")
        _, resultado = self.conferir({"backend/conta.py": CONTA + DOBRO, "backend/tests/test_conta.py": TESTES + teste})
        self.assertEqual(resultado["cobertura"], {"linhas": 4, "cobertas": 4, "faltam": {}})
        self.assertGreater(resultado["mutacao"]["mortos"], 5)
        self.assertEqual(resultado["mutacao"]["sobreviventes"], [])
        self.assertEqual(resultado["pedidos"], [])
        self.assertNotIn("enfraquecimento", resultado)

    def test_teste_que_so_passa_pelo_codigo_sem_conferir_deixa_os_mutantes_vivos(self):
        teste = linhas("", "", "def test_dobro():", "    conta.dobro(2)", "    conta.dobro(101)")
        _, resultado = self.conferir({"backend/conta.py": CONTA + DOBRO, "backend/tests/test_conta.py": TESTES + teste})
        self.assertEqual(resultado["cobertura"], {"linhas": 4, "cobertas": 4, "faltam": {}})
        self.assertEqual(resultado["mutacao"]["mortos"], 0)
        self.assertGreater(resultado["mutacao"]["vivos"], 5)

    def test_codigo_novo_sem_teste_aparece_descoberto(self):
        _, resultado = self.conferir({"backend/conta.py": CONTA + DOBRO})
        self.assertEqual(resultado["cobertura"], {"linhas": 4, "cobertas": 1, "faltam": {"backend/conta.py": [12, 13, 14]}})
        self.assertEqual(resultado["mutacao"]["mortos"], 0)
        self.assertGreater(resultado["mutacao"]["vivos"], 5)

    def test_o_sorteio_respeita_o_teto(self):
        head = self.repo.commitar({"backend/conta.py": CONTA + DOBRO})
        plano = backend.planejar(self.repo.raiz, self.base, head)
        resultado = backend.conferir(self.repo.raiz, plano, {**LIMITES, "teto_de_mutantes": 3}, Path(self._trabalho.name) / "t", 2)
        self.assertEqual(resultado["mutacao"]["julgados"], 3)
        self.assertGreater(resultado["mutacao"]["achados"], 3)


class TestesAntigos(Arnes):
    def test_a_versao_da_main_do_teste_falha_quando_o_comportamento_antigo_muda(self):
        mudado = CONTA.replace("return a + b", "return a + b + 1")
        teste = TESTES.replace("== 5", "== 6")
        _, resultado = self.conferir({"backend/conta.py": mudado, "backend/tests/test_conta.py": teste})
        self.assertEqual(resultado["pedidos"], [antigos.Pedido(antigos.FALHA, "backend/tests/test_conta.py", "test_soma")])
        self.assertEqual(resultado["testes_da_main"]["falharam"], ["backend/tests/test_conta.py::test_soma"])

    def test_teste_alterado_que_deixa_de_conferir_e_apontado_como_enfraquecido(self):
        fraco = TESTES.replace("    assert conta.maior(1, 2) == 2\n    assert conta.maior(2, 2) == 2\n", "    conta.maior(1, 2)\n")
        _, resultado = self.conferir({"backend/tests/test_conta.py": fraco})
        fracos = [p for p in resultado["pedidos"] if p.motivo == antigos.FRACO]
        self.assertTrue(fracos)
        self.assertEqual({p.arquivo for p in fracos}, {"backend/tests/test_conta.py"})
        self.assertTrue(all(p.detalhe.startswith("backend/conta.py:") for p in fracos))
        self.assertEqual(resultado["enfraquecimento"]["a_pr_deixa_viver"], len(fracos))
        self.assertNotIn("mutacao", resultado)

    def test_teste_alterado_que_continua_matando_tudo_nao_pede_nada(self):
        igual = TESTES.replace("def test_maior():", "def test_maior():\n    assert conta.maior(5, 1) == 5")
        _, resultado = self.conferir({"backend/tests/test_conta.py": igual})
        self.assertEqual(resultado["pedidos"], [])
        self.assertGreater(resultado["enfraquecimento"]["a_main_matava"], 3)

    def test_conferencia_que_mudou_para_outro_teste_tambem_pede_aprovacao(self):
        fraco = TESTES.replace("    assert conta.maior(1, 2) == 2\n    assert conta.maior(2, 2) == 2\n", "")
        outro = linhas("from backend import conta", "", "", "def test_maior():", "    assert conta.maior(1, 2) == 2", "    assert conta.maior(2, 2) == 2")
        plano, resultado = self.conferir({"backend/tests/test_conta.py": fraco, "backend/tests/test_maior.py": outro})
        self.assertEqual(plano.casos_alterados, {"backend/tests/test_conta.py": {"test_maior"}})
        self.assertEqual({p.motivo for p in resultado["pedidos"]}, {antigos.FRACO})

    def test_so_acrescentar_caso_num_arquivo_antigo_nao_roda_a_comparacao(self):
        plano, resultado = self.conferir({"backend/tests/test_conta.py": TESTES + "\n\ndef test_outro():\n    assert conta.soma(1, 1) == 2\n"})
        self.assertEqual(plano.casos_alterados, {})
        self.assertNotIn("enfraquecimento", resultado)
        self.assertEqual(resultado["testes_da_main"]["falharam"], [])

    def test_teste_que_falha_nas_duas_versoes_fica_com_o_check_dos_testes(self):
        quebrado = TESTES.replace("== 5", "== 7")
        self.base = self.repo.commitar({"backend/tests/test_conta.py": quebrado})
        _, resultado = self.conferir({"backend/tests/test_conta.py": quebrado + "\n\ndef test_outro():\n    assert conta.soma(1, 1) == 2\n"})
        self.assertEqual(resultado["pedidos"], [])
        self.assertEqual(resultado["testes_da_main"]["falham_tambem_na_pr"], ["backend/tests/test_conta.py::test_soma"])

    def test_sem_mexer_no_produto_so_rodam_os_arquivos_de_teste_que_a_pr_alterou(self):
        self.base = self.repo.commitar({"backend/tests/test_outra.py": "def test_x():\n    assert True\n"})
        _, resultado = self.conferir({"backend/tests/test_conta.py": TESTES + "\n\ndef test_outro():\n    assert conta.soma(1, 1) == 2\n"})
        self.assertEqual(resultado["corrida_da_pr"]["passaram"], 3)

    def test_mexendo_no_produto_rodam_todos_os_testes(self):
        self.base = self.repo.commitar({"backend/tests/test_outra.py": "def test_x():\n    assert True\n"})
        _, resultado = self.conferir({"backend/conta.py": CONTA.replace("return b", "return b + 0")})
        self.assertEqual(resultado["corrida_da_pr"]["passaram"], 3)

    def test_teste_apagado_roda_a_versao_da_main_e_nada_da_pr(self):
        _, resultado = self.conferir({"backend/tests/test_conta.py": None})
        self.assertEqual(resultado["corrida_da_pr"]["passaram"], 0)
        self.assertEqual(resultado["testes_da_main"], {"rodaram": 2, "falharam": [], "falham_tambem_na_pr": []})
        self.assertEqual(resultado["pedidos"], [])


class QuandoNaoDaParaMedir(Arnes):
    def test_corrida_que_nao_chega_ao_fim_e_erro_e_nao_resultado_limpo(self):
        head = self.repo.commitar({"backend/conta.py": CONTA + DOBRO, "backend/tests/conftest.py": "raise SystemExit(0)\n"})
        plano = backend.planejar(self.repo.raiz, self.base, head)
        with self.assertRaises(backend.NaoDeuParaMedir):
            backend.conferir(self.repo.raiz, plano, LIMITES, Path(self._trabalho.name) / "t", 2)


if __name__ == "__main__":
    unittest.main()
