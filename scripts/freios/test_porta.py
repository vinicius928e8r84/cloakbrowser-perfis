import subprocess
import sys
import unittest
from pathlib import Path

from scripts.freios import sem_pulo
from scripts.freios.apoio_de_teste import RepositorioTemporario

FREIOS = Path(__file__).resolve().parent / "freios.py"
SAI_SEM_CONFERIR = "raise SystemExit(0)\n"
PYTHON_QUEBRADO = "def f(:\n    pass\n"
ESLINT_INSTALADO = (FREIOS.parent / "node_modules").is_dir()


def rodar_da_porta(raiz, *argumentos):
    comando = [sys.executable, "-I", str(FREIOS), "--tudo", "--sem-testes", *argumentos]
    return subprocess.run(comando, cwd=raiz, capture_output=True, check=False)


class OsFreiosDaPortaNaoCarregamNadaDaPr(unittest.TestCase):
    def setUp(self):
        self.repo = RepositorioTemporario()
        self.addCleanup(self.repo.limpar)

    def reprovada(self, *argumentos):
        resposta = rodar_da_porta(self.repo.raiz, *argumentos)
        saida = resposta.stdout.decode("utf-8", errors="replace")
        self.assertEqual(resposta.returncode, 1, saida + resposta.stderr.decode("utf-8", errors="replace"))
        return saida

    def test_um_pacote_scripts_da_pr_nao_toma_o_lugar_dos_freios(self):
        self.repo.adicionar("scripts/__init__.py", SAI_SEM_CONFERIR)
        self.repo.adicionar("scripts/freios/__init__.py", SAI_SEM_CONFERIR)
        self.repo.adicionar("scripts/freios/principal.py", SAI_SEM_CONFERIR)
        self.repo.adicionar("ruim.py", PYTHON_QUEBRADO)
        self.assertIn("ruim.py", self.reprovada("--so", "sintaxe"))

    def test_um_modulo_da_pr_com_nome_de_biblioteca_padrao_nao_e_importado(self):
        for nome in ("argparse.py", "json.py", "subprocess.py", "sitecustomize.py", "usercustomize.py"):
            self.repo.adicionar(nome, SAI_SEM_CONFERIR)
        self.repo.adicionar("ruim.py", PYTHON_QUEBRADO)
        self.assertIn("ruim.py", self.reprovada("--so", "sintaxe"))

    def test_os_limites_e_as_excecoes_sao_os_da_porta_e_nao_os_da_pr(self):
        self.repo.adicionar("scripts/freios/limites.json", "{}")
        self.repo.adicionar("scripts/freios/excecoes.json", '{"segredo": [{"glob": "**", "motivo": "tudo"}]}')
        self.repo.adicionar("chave.pem", "x")
        self.assertIn("chave.pem", self.reprovada("--so", "segredo"))

    def test_a_configuracao_do_ruff_e_a_da_porta_e_nao_a_da_pr(self):
        self.repo.adicionar("scripts/freios/ruff.toml", '[lint]\nselect = []\nexclude = ["**"]\n')
        self.repo.adicionar("pyproject.toml", '[tool.ruff]\nexclude = ["**"]\n')
        self.repo.adicionar("ruff.toml", 'exclude = ["**"]\n')
        self.repo.adicionar("pasta/.ruff.toml", 'exclude = ["**"]\n')
        self.repo.adicionar("pasta/ruim.py", PYTHON_QUEBRADO)
        self.repo.adicionar("ruim.py", PYTHON_QUEBRADO)
        saida = self.reprovada("--so", "externos")
        self.assertIn("ruff falhou", saida)
        self.assertIn(" ruim.py", saida)
        self.assertIn("pasta/ruim.py", saida)

    def test_um_arquivo_de_ignorados_da_pr_nao_esconde_nada_do_ruff(self):
        for nome in (".gitignore", ".ignore", "pasta/.gitignore", "pasta/.ignore"):
            with self.subTest(nome=nome):
                repo = RepositorioTemporario()
                self.addCleanup(repo.limpar)
                repo.adicionar("scripts/freios/ruff.toml", "")
                repo.adicionar("ruim.py", PYTHON_QUEBRADO)
                repo.adicionar("pasta/ruim.py", PYTHON_QUEBRADO)
                repo.adicionar(nome, "*.py\nruim.py\n")
                resposta = rodar_da_porta(repo.raiz, "--so", "externos")
                saida = resposta.stdout.decode("utf-8", errors="replace")
                self.assertEqual(resposta.returncode, 1, saida)
                self.assertIn("ruff falhou", saida)
                self.assertIn("pasta/ruim.py", saida)
                if "/" not in nome:
                    self.assertIn(" ruim.py", saida)

    def com_o_ruff_configurado(self):
        self.repo.adicionar("scripts/freios/ruff.toml", "")

    def test_pasta_local_que_o_git_nao_rastreia_fica_fora_do_ruff(self):
        self.com_o_ruff_configurado()
        for pasta in (".venv-build", "build_native", "dist_native", "debug", ".plans", ".claude"):
            self.repo.escrever(f"{pasta}/dentro/ruim.py", PYTHON_QUEBRADO)
        resposta = rodar_da_porta(self.repo.raiz, "--so", "externos")
        saida = resposta.stdout.decode("utf-8", errors="replace")
        self.assertNotIn("ruff falhou", saida)
        self.assertNotIn("ruim.py", saida)

    def test_pasta_local_com_arquivo_que_a_pr_rastreia_e_conferida_pelo_ruff(self):
        self.com_o_ruff_configurado()
        self.repo.adicionar("debug/ruim.py", PYTHON_QUEBRADO)
        self.repo.adicionar(".claude/dentro/ruim.py", PYTHON_QUEBRADO)
        saida = self.reprovada("--so", "externos")
        self.assertIn("debug/ruim.py", saida)
        self.assertIn(".claude/dentro/ruim.py", saida)

    def test_pasta_com_o_mesmo_nome_fora_da_raiz_continua_conferida_pelo_ruff(self):
        self.com_o_ruff_configurado()
        self.repo.escrever("pasta/debug/ruim.py", PYTHON_QUEBRADO)
        self.assertIn("pasta/debug/ruim.py", self.reprovada("--so", "externos"))

    def test_a_pr_que_apaga_a_configuracao_de_uma_ferramenta_e_pega_pelo_aviso_de_pulo(self):
        self.repo.adicionar("ruim.py", PYTHON_QUEBRADO)
        resposta = rodar_da_porta(self.repo.raiz, "--so", "externos")
        saida = resposta.stdout.decode("utf-8", errors="replace")
        self.assertEqual(sem_pulo.pulos(saida)[0], "aviso: ruff: ainda sem configuração no repositório, pulado")
        self.assertEqual(len(sem_pulo.pulos(saida)), 2)

    @unittest.skipUnless(ESLINT_INSTALADO, "npm ci --prefix scripts/freios ainda não foi rodado")
    def test_a_configuracao_e_o_eslint_sao_os_da_porta_e_nao_os_da_pr(self):
        self.repo.adicionar("scripts/freios/eslint.config.mjs", "export default [{ ignores: ['**'] }];\n")
        self.repo.adicionar("scripts/freios/node_modules/.bin/eslint", "#!/bin/sh\nexit 0\n")
        self.repo.adicionar("eslint.config.mjs", "export default [{ ignores: ['**'] }];\n")
        self.repo.adicionar(".npmrc", "node-options=--require=./sai.js\n")
        self.repo.adicionar("sai.js", "process.exit(0);\n")
        self.repo.adicionar("frontend/src/ruim.ts", "export function f(a: number) {\n  debugger;\n  return a;\n}\n")
        saida = self.reprovada("--so", "externos")
        self.assertIn("eslint falhou", saida)
        self.assertIn("no-debugger", saida)


if __name__ == "__main__":
    unittest.main()
