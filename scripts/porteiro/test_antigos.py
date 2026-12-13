import unittest

from scripts.porteiro import antigos
from scripts.porteiro.antigos import Pedido
from scripts.porteiro.apoio_de_teste import Repositorio, linhas

GLOBS = ["pyproject.toml", "conftest.py", "frontend/vitest.config.*", "frontend/package.json"]
TESTE = linhas("import pytest", "def test_a(): assert 1", "def test_b(): assert 1")
TELA = linhas('it("abre", () => {});', 'it("fecha", () => {});')


class Antigos(unittest.TestCase):
    def setUp(self):
        self.repo = Repositorio()
        self.addCleanup(self.repo.limpar)
        self.base = self.repo.commitar({
            "backend/coisa.py": "x = 1\n",
            "backend/tests/test_coisa.py": TESTE,
            "backend/tests/apoio.py": linhas("def conferir(x):", "    assert x"),
            "backend/tests/conftest.py": "import pytest\n",
            "frontend/src/App.test.tsx": TELA,
            "frontend/src/App.tsx": "export const a = 1;\n",
            "frontend/vitest.config.ts": "export default {};\n",
            "pyproject.toml": "[tool.pytest.ini_options]\n",
        })

    def pedidos(self, arquivos):
        head = self.repo.commitar(arquivos)
        return antigos.comparar(self.repo.raiz, self.base, head, GLOBS)

    def test_acrescentar_teste_e_mexer_no_produto_e_livre(self):
        pedidos = self.pedidos({
            "backend/coisa.py": "x = 2\n",
            "backend/tests/test_coisa.py": TESTE + "def test_c(): assert 1\n",
            "backend/tests/test_novo.py": linhas("import pytest", "@pytest.mark.skip", "def test_z(): pass"),
            "backend/tests/apoio.py": linhas("def conferir(x):", "    assert x", "def outro(): pass"),
            "frontend/src/App.test.tsx": TELA + 'it("novo", () => {});\n',
            "frontend/src/Nova.test.tsx": 'it.skip("ainda não", () => {});\n',
        })
        self.assertEqual(pedidos, [])

    def test_arquivo_de_teste_apagado_ou_renomeado(self):
        pedidos = self.pedidos({"backend/tests/test_coisa.py": None, "backend/tests/test_outro_nome.py": TESTE})
        self.assertEqual(pedidos, [Pedido(antigos.APAGADO, "backend/tests/test_coisa.py", "2 caso(s) na main")])

    def test_caso_que_sumiu_ou_trocou_de_nome(self):
        mudado = linhas("import pytest", "def test_a(): assert 1", "def test_b_com_outro_nome(): assert 1")
        pedidos = self.pedidos({"backend/tests/test_coisa.py": mudado, "frontend/src/App.test.tsx": 'it("abre", () => {});\n'})
        self.assertEqual(pedidos, [
            Pedido(antigos.SUMIU, "backend/tests/test_coisa.py", "test_b"),
            Pedido(antigos.SUMIU, "frontend/src/App.test.tsx", "fecha"),
        ])

    def test_caso_comentado_na_tela_conta_como_sumido(self):
        pedidos = self.pedidos({"frontend/src/App.test.tsx": linhas('it("abre", () => {});', '// it("fecha", () => {});')})
        self.assertEqual(pedidos, [Pedido(antigos.SUMIU, "frontend/src/App.test.tsx", "fecha")])

    def test_pulo_novo_em_teste_que_ja_existia(self):
        pulado = linhas("import pytest", "@pytest.mark.skip", "def test_a(): assert 1", "@pytest.mark.xfail", "def test_b(): assert 1")
        pedidos = self.pedidos({
            "backend/tests/test_coisa.py": pulado,
            "frontend/src/App.test.tsx": linhas('it.only("abre", () => {});', 'it.skip("fecha", () => {});'),
        })
        self.assertEqual(pedidos, [
            Pedido(antigos.PULO, "backend/tests/test_coisa.py", "skip (+1)"),
            Pedido(antigos.PULO, "backend/tests/test_coisa.py", "xfail (+1)"),
            Pedido(antigos.PULO, "frontend/src/App.test.tsx", "only (+1)"),
            Pedido(antigos.PULO, "frontend/src/App.test.tsx", "skip (+1)"),
        ])

    def test_pulo_que_ja_estava_na_main_nao_pede_de_novo(self):
        pulado = linhas("import pytest", "@pytest.mark.skip", "def test_a(): assert 1", "def test_b(): assert 1")
        self.base = self.repo.commitar({"backend/tests/test_coisa.py": pulado})
        self.assertEqual(self.pedidos({"backend/tests/test_coisa.py": pulado + "def test_c(): assert 1\n"}), [])

    def test_teste_que_deixou_de_compilar(self):
        pedidos = self.pedidos({"backend/tests/test_coisa.py": "def test_a(:\n"})
        self.assertEqual(pedidos, [Pedido(antigos.ILEGIVEL, "backend/tests/test_coisa.py", "a versão da PR não compila")])

    def test_configuracao_dos_testes_alterada_criada_ou_apagada(self):
        pedidos = self.pedidos({
            "pyproject.toml": "[tool.pytest.ini_options]\naddopts = '--deselect x'\n",
            "backend/novo/conftest.py": "collect_ignore = ['test_coisa.py']\n",
            "frontend/vitest.config.ts": None,
        })
        self.assertEqual(pedidos, [
            Pedido(antigos.CONFIGURACAO, "backend/novo/conftest.py", "arquivo novo"),
            Pedido(antigos.CONFIGURACAO, "frontend/vitest.config.ts", "apagado"),
            Pedido(antigos.CONFIGURACAO, "pyproject.toml", "alterado"),
        ])

    def test_apoio_dos_testes_com_linha_da_main_trocada_ou_apagado(self):
        pedidos = self.pedidos({"backend/tests/apoio.py": linhas("def conferir(x):", "    pass")})
        self.assertEqual(pedidos, [Pedido(antigos.APOIO, "backend/tests/apoio.py", "1 linha(s) da main trocada(s) ou apagada(s)")])
        self.base = self.repo.git("rev-parse", "HEAD").strip()
        self.assertEqual(self.pedidos({"backend/tests/apoio.py": None}), [Pedido(antigos.APOIO, "backend/tests/apoio.py", "apagado")])

    def test_caso_que_perdeu_conferencia_pede_aprovacao(self):
        antes = linhas("def test_a():", "    assert 1", "    assert 2", "", "", "def test_b():", "    assert 1")
        self.base = self.repo.commitar({
            "backend/tests/test_coisa.py": antes,
            "frontend/src/App.test.tsx": linhas('it("abre", () => {', "  expect(a).toBe(1);", "  expect(b).toBe(2);", "});", 'it("fecha", () => {});'),
        })
        pedidos = self.pedidos({
            "backend/tests/test_coisa.py": linhas("def test_a():", "    assert 1", "", "", "def test_b():", "    assert 1", "    assert 2"),
            "frontend/src/App.test.tsx": linhas('it("abre", () => {', "  expect(a).toBe(1);", "});", 'it("fecha", () => { expect(c).toBe(3); });'),
        })
        self.assertEqual(pedidos, [
            Pedido(antigos.MENOS, "backend/tests/test_coisa.py", "test_a: de 2 para 1 conferência(s)"),
            Pedido(antigos.MENOS, "frontend/src/App.test.tsx", "abre: de 2 para 1 conferência(s)"),
        ])

    def test_trocar_uma_conferencia_por_outra_nao_pede_por_contagem(self):
        self.assertEqual(self.pedidos({"backend/tests/test_coisa.py": TESTE.replace("def test_a(): assert 1", "def test_a(): assert 2")}), [])


if __name__ == "__main__":
    unittest.main()
