import fnmatch
import re
import subprocess
import unittest
from pathlib import Path

from scripts.freios.registro_da_pr import CAMINHOS_SENSIVEIS

RAIZ = Path(__file__).resolve().parents[2]
ARQUIVO = RAIZ / ".github" / "CODEOWNERS"
DONO = "@vinicius928e8r84"
DAS_PORTAS = [
    "/.github/", "/.githooks/", "/.agents/", "/.claude/", "/AGENTS.md", "/CLAUDE.md",
    "/scripts/freios/", "/scripts/porteiro/",
]
DOS_TESTES = [
    "pyproject.toml", "pytest.ini", ".pytest.ini", "tox.ini", "setup.cfg", "conftest.py",
    "/frontend/package.json", "/frontend/package-lock.json",
    "/frontend/vite.config.*", "/frontend/vitest.config.*", "/frontend/vitest.workspace.*",
]
DO_PACOTE = ["/packaging/", "/backend/requirements.txt"]
DA_IMPRESSAO_DIGITAL = [
    "/backend/browser_manager.py", "/backend/perfil_padrao.py", "/backend/profile_os.py", "/backend/aquecimento_*.py",
]
GUARDADOS = [
    ".github/CODEOWNERS", ".github/workflows/freios.yml", ".github/workflows/ci.yml", ".github/dependabot.yml",
    ".githooks/pre-push", ".agents/skills/revisar-pr/SKILL.md", ".claude/settings.json", "AGENTS.md", "CLAUDE.md",
    "scripts/freios/limites.json", "scripts/freios/excecoes.json", "scripts/freios/categorias.json",
    "scripts/freios/ruff.toml", "scripts/freios/eslint.config.mjs", "scripts/freios/package-lock.json",
    "scripts/freios/registro_da_pr.py", "scripts/porteiro/provar.py", "packaging/requirements-build.txt",
    "backend/requirements.txt", "pyproject.toml", "backend/pyproject.toml", "pytest.ini", "backend/tests/conftest.py",
    "conftest.py", "backend/conftest.py", "frontend/package.json", "frontend/package-lock.json",
    "frontend/vite.config.ts", "frontend/vitest.config.ts", "frontend/vitest.config.mts", "frontend/vitest.workspace.ts",
    "backend/browser_manager.py", "backend/perfil_padrao.py", "backend/profile_os.py",
    "backend/aquecimento_aba.py", "backend/aquecimento_routes.py", "backend/aquecimento_que_ainda_nao_existe.py",
]
LIVRES = [
    "backend/main.py", "backend/emprestimo.py", "backend/tests/test_emprestimo.py", "backend/tests/apoio_macs.py",
    "backend/tests/test_browser_manager.py", "backend/tests/test_aquecimento_mao.py", "backend/aquecimento.py",
    "backend/pasta/aquecimento_aba.py", "backend/aquecimento_pasta/aba.py", "backend/browser_manager.py.md",
    "frontend/backend/profile_os.py", "backend/tests/perfil_padrao.py",
    "frontend/src/App.tsx", "frontend/src/components/ProfileForm.test.tsx", "frontend/tsconfig.json",
    "scripts/prova/lote_nota.py", "scripts/freios-falsos/limites.json", "docs/AGENTS.md", "README.md",
    "frontend/src/package.json", "backend/requirements.txt.md",
]


def regras():
    linhas = ARQUIVO.read_text(encoding="utf-8").splitlines()
    return [linha.split() for linha in linhas if linha.strip() and not linha.lstrip().startswith("#")]


def casa(padrao, caminho):
    if padrao.startswith("/") and padrao.endswith("/"):
        return caminho.startswith(padrao[1:])
    if padrao.startswith("/"):
        return fnmatch.fnmatchcase(caminho, padrao[1:]) and caminho.count("/") == padrao.count("/") - 1
    return fnmatch.fnmatchcase(caminho.rsplit("/", 1)[-1], padrao)


def donos(caminho):
    achados = [regra[1:] for regra in regras() if casa(regra[0], caminho)]
    return achados[-1] if achados else []


class OsDonosDoCodigo(unittest.TestCase):
    def test_toda_linha_tem_um_caminho_e_so_o_dono(self):
        self.assertTrue(regras())
        for regra in regras():
            with self.subTest(regra=regra):
                self.assertEqual(regra[1:], [DONO])

    def test_a_lista_e_exatamente_a_das_portas_dos_testes_do_pacote_e_da_impressao_digital(self):
        caminhos = [regra[0] for regra in regras()]
        self.assertEqual(sorted(caminhos), sorted(DAS_PORTAS + DOS_TESTES + DO_PACOTE + DA_IMPRESSAO_DIGITAL))
        self.assertEqual(len(caminhos), len(set(caminhos)))

    def test_nenhuma_linha_casa_com_tudo_nem_tira_o_dono(self):
        for regra in regras():
            with self.subTest(regra=regra):
                self.assertNotIn(regra[0], ("*", "/", "/*", "**", "/**"))
                self.assertNotIn("!", regra[0])
                self.assertNotIn("[", regra[0])
                self.assertNotIn("**", regra[0])

    def test_o_que_as_portas_leem_ou_executam_tem_o_dono(self):
        for caminho in GUARDADOS:
            with self.subTest(caminho=caminho):
                self.assertEqual(donos(caminho), [DONO])

    def test_o_codigo_do_produto_e_os_testes_dele_ficam_livres(self):
        for caminho in LIVRES:
            with self.subTest(caminho=caminho):
                self.assertEqual(donos(caminho), [])

    def test_todo_caminho_de_regra_que_conta_como_alta_tem_o_dono(self):
        de_regra = [c for c in CAMINHOS_SENSIVEIS if not c.startswith("backend/") or c == "backend/requirements.txt"]
        self.assertGreaterEqual(len(de_regra), 6)
        for caminho in de_regra:
            with self.subTest(caminho=caminho):
                exemplo = caminho + "x" if caminho.endswith("/") else caminho
                self.assertEqual(donos(exemplo), [DONO])

    def test_os_arquivos_de_configuracao_de_teste_que_o_repo_tem_hoje_tem_o_dono(self):
        nomes = ("conftest.py", "pyproject.toml", "pytest.ini", "tox.ini", "setup.cfg")
        resposta = subprocess.run(["git", "ls-files"], cwd=RAIZ, capture_output=True, check=True)
        rastreados = resposta.stdout.decode("utf-8").splitlines()
        de_teste = [c for c in rastreados if c.rsplit("/", 1)[-1] in nomes or re.fullmatch(r"frontend/vi\w*\.(config|workspace)\.\w+", c)]
        for esperado in ("backend/tests/conftest.py", "pyproject.toml", "frontend/vitest.config.ts", "frontend/vite.config.ts"):
            self.assertIn(esperado, de_teste)
        for caminho in de_teste:
            with self.subTest(caminho=caminho):
                self.assertEqual(donos(caminho), [DONO])

    def test_os_arquivos_da_impressao_digital_que_o_repo_tem_hoje_tem_o_dono(self):
        resposta = subprocess.run(["git", "ls-files", "backend"], cwd=RAIZ, capture_output=True, check=True)
        rastreados = resposta.stdout.decode("utf-8").splitlines()
        da_impressao = [c for c in rastreados if re.fullmatch(r"backend/(browser_manager|perfil_padrao|profile_os|aquecimento_\w+)\.py", c)]
        for esperado in ("backend/browser_manager.py", "backend/perfil_padrao.py", "backend/profile_os.py", "backend/aquecimento_mao.py"):
            self.assertIn(esperado, da_impressao)
        self.assertGreaterEqual(len(da_impressao), 17)
        for caminho in da_impressao:
            with self.subTest(caminho=caminho):
                self.assertEqual(donos(caminho), [DONO])
        for caminho in rastreados:
            if caminho.startswith("backend/tests/"):
                with self.subTest(caminho=caminho):
                    self.assertEqual(donos(caminho), [DONO] if caminho.endswith("/conftest.py") else [])


if __name__ == "__main__":
    unittest.main()
