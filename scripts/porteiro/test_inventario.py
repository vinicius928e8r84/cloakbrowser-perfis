import unittest
from collections import Counter

from scripts.porteiro import inventario
from scripts.porteiro.apoio_de_teste import linhas


class QueArquivoEOQue(unittest.TestCase):
    def test_arquivos_de_casos(self):
        for caminho in (
            "backend/tests/test_lote.py", "scripts/freios/test_git.py", "x/coisa_test.py",
            "frontend/src/App.test.tsx", "frontend/src/lib/api.test.ts", "frontend/src/a.spec.ts",
        ):
            with self.subTest(caminho=caminho):
                self.assertTrue(inventario.e_arquivo_de_casos(caminho))
        for caminho in ("backend/tests/apoio_macs.py", "backend/tests/conftest.py", "backend/testar.py", "frontend/src/teste.ts"):
            with self.subTest(caminho=caminho):
                self.assertFalse(inventario.e_arquivo_de_casos(caminho))

    def test_apoio_e_conftest_sao_de_teste_e_nao_produto(self):
        for caminho in ("backend/tests/apoio_macs.py", "backend/tests/conftest.py", "backend/conftest.py"):
            with self.subTest(caminho=caminho):
                self.assertTrue(inventario.e_de_teste(caminho))
                self.assertFalse(inventario.e_produto_do_backend(caminho))

    def test_produto_do_backend_e_da_tela(self):
        self.assertTrue(inventario.e_produto_do_backend("backend/emprestimo.py"))
        self.assertTrue(inventario.e_produto_do_backend("backend/pasta/coisa.py"))
        self.assertFalse(inventario.e_produto_do_backend("backend/tests/test_emprestimo.py"))
        self.assertFalse(inventario.e_produto_do_backend("scripts/prova/lote_nota.py"))
        self.assertFalse(inventario.e_produto_do_backend("backend/requirements.txt"))
        self.assertTrue(inventario.e_produto_da_tela("frontend/src/App.tsx"))
        self.assertTrue(inventario.e_produto_da_tela("frontend/src/lib/api.ts"))
        self.assertFalse(inventario.e_produto_da_tela("frontend/src/App.test.tsx"))
        self.assertFalse(inventario.e_produto_da_tela("frontend/src/novnc.d.ts"))
        self.assertFalse(inventario.e_produto_da_tela("frontend/vite.config.ts"))
        self.assertFalse(inventario.e_produto_da_tela("frontend/src/styles/a.css"))


class CasosDePython(unittest.TestCase):
    def test_funcoes_metodos_e_corrotinas_que_comecam_com_test(self):
        fonte = linhas(
            "import unittest",
            "def test_solto(): pass",
            "async def test_assincrono(): pass",
            "def ajuda(): pass",
            "class Coisa(unittest.TestCase):",
            "    def test_metodo(self): pass",
            "    def apoio(self): pass",
            "class Outra:",
            "    def test_metodo(self): pass",
        )
        esperados = Counter(["test_solto", "test_assincrono", "Coisa::test_metodo", "Outra::test_metodo"])
        self.assertEqual(inventario.casos_de_python(fonte), esperados)

    def test_teste_renomeado_para_nao_ser_coletado_deixa_de_existir(self):
        self.assertEqual(inventario.casos_de_python("def _test_a(): pass\ndef xtest_b(): pass\n"), Counter())

    def test_funcao_aninhada_nao_e_caso(self):
        self.assertEqual(inventario.casos_de_python("def f():\n    def test_dentro(): pass\n"), Counter())

    def test_arquivo_que_nao_compila_nao_tem_inventario(self):
        self.assertIsNone(inventario.casos_de_python("def f(:\n"))
        self.assertIsNone(inventario.pulos_de_python("def f(:\n"))


class PulosDePython(unittest.TestCase):
    def test_conta_cada_jeito_de_pular(self):
        fonte = linhas(
            "import unittest, pytest",
            "from unittest import skip",
            "pytestmark = pytest.mark.skipif(True, reason='x')",
            "numpy = pytest.importorskip('numpy')",
            "__test__ = False",
            "@pytest.mark.skip",
            "def test_a(): pass",
            "@pytest.mark.xfail(strict=False)",
            "def test_b(): pass",
            "@skip('x')",
            "def test_c(): pass",
            "class T(unittest.TestCase):",
            "    @unittest.skipUnless(False, 'x')",
            "    def test_d(self): pass",
            "    @unittest.expectedFailure",
            "    def test_e(self): self.skipTest('x')",
            "    def test_f(self): raise unittest.SkipTest('x')",
            "    def test_g(self): pytest.skip('x')",
        )
        esperados = Counter({
            "skip": 3, "skipif": 1, "importorskip": 1, "__test__": 1, "xfail": 1, "skipUnless": 1,
            "expectedFailure": 1, "skipTest": 1, "SkipTest": 1,
        })
        self.assertEqual(inventario.pulos_de_python(fonte), esperados)

    def test_texto_que_fala_em_skip_nao_conta(self):
        self.assertEqual(inventario.pulos_de_python("def test_a():\n    assert 'skip' in 'pytest.mark.skip'\n"), Counter())


class CasosDaTela(unittest.TestCase):
    def test_titulos_de_it_e_test_com_qualquer_aspas(self):
        fonte = linhas(
            'describe("grupo", () => {',
            '  it("abre o perfil", () => {});',
            "  test('fecha o perfil', async () => {});",
            "  it(`mostra ${1} aviso`, () => {});",
            '  it.each([1, 2])("soma %s", () => {});',
            '  test.each`a | b`("tabela $a", () => {});',
            '  it.skip("pulado ainda existe", () => {});',
            '  it("com \\"aspas\\" dentro", () => {});',
            "});",
        )
        self.assertEqual(sorted(inventario.casos_da_tela(fonte)), [
            'abre o perfil', 'com \\"aspas\\" dentro', "fecha o perfil", "mostra ${1} aviso", "pulado ainda existe", "soma %s",
        ])

    def test_caso_comentado_nao_existe(self):
        fonte = linhas(
            '// it("comentado na linha", () => {});',
            '/* test("comentado em bloco", () => {}); */',
            'it("de pé // com barras no título", () => {});',
        )
        self.assertEqual(list(inventario.casos_da_tela(fonte)), ["de pé // com barras no título"])

    def test_chamada_de_metodo_com_nome_parecido_nao_e_caso(self):
        fonte = 'obj.it("x"); submit("y"); contest("z"); my_test("w"); $it("v");\n'
        self.assertEqual(inventario.casos_da_tela(fonte), Counter())

    def test_titulos_repetidos_contam_quantas_vezes_aparecem(self):
        self.assertEqual(inventario.casos_da_tela('it("a", f); it("a", g);\n'), Counter({"a": 2}))


class PulosDaTela(unittest.TestCase):
    def test_conta_cada_jeito_de_pular_ou_de_rodar_so_um(self):
        fonte = linhas(
            'it.skip("a", f);', 'test.todo("b");', 'describe.only("c", f);', 'it.concurrent.skip("d", f);',
            'test.skipIf(true)("e", f);', 'it.runIf(false)("f", f);', 'it.fails("g", f);',
            'xit("h", f);', 'xdescribe("i", f);', 'fit("j", f);',
        )
        esperados = Counter({"skip": 2, "todo": 1, "only": 1, "skipIf": 1, "runIf": 1, "fails": 1, "xit": 1, "xdescribe": 1, "fit": 1})
        self.assertEqual(inventario.pulos_da_tela(fonte), esperados)

    def test_comentario_e_nome_parecido_nao_contam(self):
        fonte = linhas('// it.skip("a", f);', 'lista.skip(1);', 'const only = 1;', 'exit("x");', 'obj.xit("y");', 'it("z", f);')
        self.assertEqual(inventario.pulos_da_tela(fonte), Counter())


class PorExtensao(unittest.TestCase):
    def test_escolhe_o_leitor_pelo_arquivo(self):
        self.assertEqual(inventario.casos("a/test_x.py", "def test_a(): pass\n"), Counter(["test_a"]))
        self.assertEqual(inventario.casos("a/x.test.tsx", 'it("a", f)\n'), Counter(["a"]))
        self.assertEqual(inventario.pulos("a/test_x.py", "import pytest\npytest.skip('x')\n"), Counter(["skip"]))
        self.assertEqual(inventario.pulos("a/x.test.ts", 'it.only("a", f)\n'), Counter(["only"]))


class CasosAlterados(unittest.TestCase):
    ANTES = linhas(
        "import pytest", "", "def apoio():", "    return 1", "",
        "def test_a():", "    assert apoio() == 1", "",
        "def test_b():", "    assert apoio() == 1", "",
        "class TestC:", "    def test_d(self):", "        assert apoio() == 1",
    )

    def alterados(self, depois):
        return inventario.casos_alterados_de_python(self.ANTES, depois)

    def test_so_o_caso_cujo_corpo_mudou(self):
        self.assertEqual(self.alterados(self.ANTES.replace("def test_a():\n    assert apoio() == 1", "def test_a():\n    apoio()")), {"test_a"})
        self.assertEqual(self.alterados(self.ANTES.replace("        assert apoio() == 1", "        pass")), {"TestC::test_d"})

    def test_caso_novo_espaco_e_comentario_nao_contam(self):
        depois = self.ANTES.replace("def test_b():", "# nota\n\n\ndef test_b():") + "\ndef test_novo():\n    assert True\n"
        self.assertEqual(self.alterados(depois), set())

    def test_caso_que_sumiu_nao_e_alterado(self):
        self.assertEqual(self.alterados(self.ANTES.replace("def test_b():\n    assert apoio() == 1\n", "")), set())

    def test_mudanca_fora_dos_casos_vale_para_o_arquivo_inteiro(self):
        self.assertIsNone(self.alterados(self.ANTES.replace("    return 1", "    return 2")))
        self.assertIsNone(self.alterados(self.ANTES.replace("class TestC:", "@pytest.mark.skip\nclass TestC:")))
        self.assertIsNone(self.alterados("def test_a(:\n"))


class CasosAlteradosDaTela(unittest.TestCase):
    ANTES = linhas(
        'import { soma } from "./conta";', "", 'describe("conta", () => {', '  it("soma", () => {', "    expect(soma(2, 3)).toBe(5);", "  });",
        "", '  test.each([1, 2])("dobra %s", (n) => {', "    expect(soma(n, n)).toBe(2 * n);", "  });", "});",
    )

    def alterados(self, depois):
        return inventario.casos_alterados_da_tela(self.ANTES, depois)

    def test_devolve_a_linha_em_que_o_caso_alterado_comeca_na_versao_antiga(self):
        self.assertEqual(self.alterados(self.ANTES.replace("toBe(5)", "toBeTruthy()")), {4})
        self.assertEqual(self.alterados(self.ANTES.replace("toBe(2 * n)", "toBeDefined()")), {8})

    def test_espaco_comentario_e_caso_novo_nao_contam(self):
        depois = self.ANTES.replace('  it("soma"', '  // nota\n\n  it("soma"').replace("    expect(soma(2, 3))", "  expect( soma(2, 3) )")
        depois = depois.replace("});\n});", '});\n  it("novo", () => {});\n});')
        self.assertEqual(self.alterados(depois), set())
        self.assertEqual(self.alterados(self.ANTES + 'it("novo", () => {});\n'), set())
        self.assertEqual(self.alterados(self.ANTES), set())

    def test_mudanca_antes_do_primeiro_caso_ou_titulo_repetido_vale_para_o_arquivo_inteiro(self):
        self.assertIsNone(self.alterados(self.ANTES.replace('"./conta"', '"./outra"')))
        repetido = self.ANTES + 'it("soma", () => {});\n'
        self.assertIsNone(inventario.casos_alterados_da_tela(repetido, repetido))

    def test_caso_que_sumiu_nao_e_alterado(self):
        self.assertEqual(self.alterados(self.ANTES.replace('  it("soma", () => {\n    expect(soma(2, 3)).toBe(5);\n  });\n', "")), set())


class Conferencias(unittest.TestCase):
    def test_conta_assert_metodos_assert_e_raises_de_cada_caso_de_python(self):
        fonte = linhas(
            "def apoio():", "    assert True", "", "", "def test_a(m):", "    assert 1", "    with pytest.raises(ValueError):", "        assert 2",
            "    m.assert_called_once()", "", "", "class T(unittest.TestCase):", "    def test_b(self):", "        self.assertEqual(1, 1)", "        self.fail('x')",
            "", "    def test_c(self):", "        pass",
        )
        self.assertEqual(inventario.conferencias("backend/tests/test_a.py", fonte), {"test_a": 4, "T::test_b": 2, "T::test_c": 0})
        self.assertIsNone(inventario.conferencias("backend/tests/test_a.py", "def test_a(:\n"))

    def test_conta_expect_e_assert_de_cada_caso_da_tela(self):
        fonte = linhas(
            'it("a", () => {', "  expect(x).toBe(1);", "  // expect(y).toBe(2);", "  expect.assertions(1);", "  assert(z);", "  inexpect(x);", "});",
            'it("b", () => {});', 'it("a", () => { expect(w).toBe(1); });',
        )
        self.assertEqual(inventario.conferencias("frontend/src/a.test.ts", fonte), {"a": 4, "b": 0})


if __name__ == "__main__":
    unittest.main()
