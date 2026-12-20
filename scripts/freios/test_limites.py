import tempfile
import unittest
from pathlib import Path

from scripts.freios import testes
from scripts.freios.apoio_de_teste import contexto_de_memoria


class TesteDosLimitesAprovados(unittest.TestCase):
    def setUp(self):
        self.limites = contexto_de_memoria({}).limites

    def test_tetos_de_tamanho(self):
        self.assertEqual(self.limites["tamanho"]["bytes_maximos"], 20000)
        self.assertEqual(self.limites["tamanho"]["linhas_maximas"], 1000)

    def test_extensoes_do_sem_comentario(self):
        esperadas = {
            ".py", ".ts", ".tsx", ".mts", ".js", ".jsx", ".mjs", ".cjs", ".css", ".sh", ".ps1", ".yml", ".yaml", ".toml",
        }
        self.assertEqual(set(self.limites["comentarios"]["extensoes"]), esperadas)

    def test_comando_do_eslint_usa_o_prefixo_onde_a_pr_dos_lints_o_instala(self):
        eslint = next(f for f in self.limites["ferramentas"] if f["nome"] == "eslint")
        comando = " ".join(eslint["comando"])
        self.assertIn("--prefix scripts/freios eslint", comando)
        self.assertIn("--config scripts/freios/eslint.config.mjs", comando)

    def test_comando_do_ruff_usa_a_configuracao_do_repo(self):
        ruff = next(f for f in self.limites["ferramentas"] if f["nome"] == "ruff")
        self.assertIn("scripts/freios/ruff.toml", ruff["comando"])

    def test_pisos_da_qualidade_dos_testes(self):
        qualidade = self.limites["qualidade"]
        self.assertEqual(qualidade["modo"], "informativo")
        self.assertEqual((qualidade["cobertura_das_linhas_novas"], qualidade["mutantes_mortos"]), (90, 80))
        self.assertEqual((qualidade["teto_de_mutantes"], qualidade["teto_de_mutantes_do_teste_alterado"]), (150, 40))
        self.assertEqual((qualidade["segundos_por_mutante"], qualidade["fator_do_tempo"], qualidade["segundos_da_tela"]), (60, 3, 2400))
        self.assertEqual(qualidade["bancadas"], 4)

    def test_configuracao_de_teste_que_pede_aprovacao(self):
        esperada = {
            "pyproject.toml", "pytest.ini", ".pytest.ini", "tox.ini", "setup.cfg", "conftest.py", ".coveragerc",
            "frontend/package.json", "frontend/vite.config.*", "frontend/vitest.config.*", "frontend/vitest.workspace.*",
        }
        self.assertEqual(set(self.limites["qualidade"]["configuracao_de_teste"]), esperada)

    def test_quem_e_da_casa_e_os_limites_da_revisao(self):
        revisao = self.limites["revisao"]
        self.assertEqual(revisao["da_casa"], ["vinicius928e8r84", "dependabot[bot]"])
        self.assertEqual((revisao["sobreviventes_justificados_no_maximo"], revisao["segundos_por_teste_citado"]), (3, 300))
        self.assertEqual(set(revisao), {"da_casa", "sobreviventes_justificados_no_maximo", "segundos_por_teste_citado"})

    def test_pastas_locais_que_o_ruff_deixa_de_fora(self):
        ruff = next(f for f in self.limites["ferramentas"] if f["nome"] == "ruff")
        self.assertEqual(ruff["opcao_de_exclusao"], "--extend-exclude")
        self.assertEqual(
            ruff["pastas_locais"],
            [".venv-build", "build_native", "dist_native", "dist_arm", "build_restic", "debug", ".plans", ".claude", ".beads"],
        )


class TesteDoPassoDeTestes(unittest.TestCase):
    def rodar(self, corpo):
        with tempfile.TemporaryDirectory() as pasta:
            alvo = Path(pasta) / "scripts" / "freios"
            alvo.mkdir(parents=True)
            (Path(pasta) / "scripts" / "__init__.py").write_text("", encoding="utf-8")
            (alvo / "__init__.py").write_text("", encoding="utf-8")
            (alvo / "test_a.py").write_text(corpo, encoding="utf-8")
            return testes.verificar(contexto_de_memoria({}, raiz=pasta))

    def test_teste_que_passa_nao_gera_achado(self):
        corpo = "import unittest" + chr(10) + "class T(unittest.TestCase):" + chr(10) + "    def test_a(self):" + chr(10) + "        pass" + chr(10)
        self.assertEqual(self.rodar(corpo), [])

    def test_teste_que_falha_gera_achado_com_a_saida(self):
        corpo = "import unittest" + chr(10) + "class T(unittest.TestCase):" + chr(10) + "    def test_a(self):" + chr(10) + "        self.fail('quebrou')" + chr(10)
        achados = self.rodar(corpo)
        self.assertEqual(len(achados), 1)
        self.assertIn("quebrou", achados[0].detalhe)


if __name__ == "__main__":
    unittest.main()
