import dataclasses
import shutil
import tempfile
import unittest
from pathlib import Path

from scripts.freios.app_porta.apoio_de_git import RemotoDeMentira, git
from scripts.freios.app_porta.apoio_de_teste import HEAD, OUTRO, ComOServidor, pr_de
from scripts.freios.app_porta.operacoes import Operacoes

RAIZ = Path(__file__).resolve().parents[3]
FREIOS_DE_MENTIRA = """import os, pathlib, sys
print("ramo=" + os.environ["FREIOS_RAMO"], "autor=" + os.environ["FREIOS_AUTOR_DA_PR"], "args=" + " ".join(sys.argv[1:]))
print("cwd=" + pathlib.Path.cwd().name)
print("segredo=" + str("GITHUB_TOKEN" in os.environ))
if pathlib.Path("falha.txt").exists():
    print("✗ falha.txt existe")
    raise SystemExit(1)
if pathlib.Path("pulo.txt").exists():
    print("aviso: ESLint pulado: nao instalado")
"""
FLAGS_DO_PYTHON = (
    "import sys\n"
    'print("isolado=" + str(sys.flags.isolated), "sem_ambiente=" + str(sys.flags.ignore_environment), "sem_site=" + str(sys.flags.no_user_site))\n'
)
BASE = {
    "scripts/__init__.py": "",
    "scripts/freios/__init__.py": "",
    "scripts/freios/freios.py": FREIOS_DE_MENTIRA,
    "scripts/freios/app_porta/servico.py": "v1\n",
    "scripts/freios/sem_pulo.py": (RAIZ / "scripts/freios/sem_pulo.py").read_text(encoding="utf-8"),
    "scripts/freios/saida_utf8.py": (RAIZ / "scripts/freios/saida_utf8.py").read_text(encoding="utf-8"),
}


def copiar_os_freios_de_verdade(destino):
    for pasta in ("freios", "porteiro"):
        origem = RAIZ / "scripts" / pasta
        for arquivo in origem.rglob("*"):
            partes = arquivo.relative_to(origem).parts
            if not arquivo.is_file() or "node_modules" in partes or "__pycache__" in partes or partes[0] in ("app_porta", "stryker"):
                continue
            alvo = destino / "scripts" / pasta / Path(*partes)
            alvo.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(arquivo, alvo)
    for extra in (".agents/skills/revisar-pr/regras.json", ".github/CODEOWNERS", ".github/workflows/verificacao.yml"):
        alvo = destino / extra
        alvo.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(RAIZ / extra, alvo)


class ComOperacoes(ComOServidor):
    def preparar(self, arquivos):
        self.raiz = tempfile.TemporaryDirectory()
        self.addCleanup(self.raiz.cleanup)
        self.remoto = RemotoDeMentira(self.raiz.name)
        self.main = self.remoto.commit_na_main(arquivos)
        self.config = dataclasses.replace(self.config, trabalho=Path(self.raiz.name) / "trabalho", git_url=str(self.remoto.bare))
        self.config.trabalho.mkdir()
        git(self.config.trabalho, "clone", "-q", str(self.remoto.bare), str(self.config.porta))
        self.cliente.config = self.config
        self.operacoes = Operacoes(self.config, self.cliente)


class Freios(ComOperacoes):
    def setUp(self):
        super().setUp()
        self.preparar(BASE)

    def pr(self, arquivos, numero=5):
        head = self.remoto.abrir_pr(numero, arquivos)
        return pr_de(numero, head, user={"login": "Kyph3rzer0"})

    def test_roda_os_freios_da_main_dentro_da_pasta_da_pr_com_ramo_e_autor(self):
        resultado = self.operacoes.rodar_freios(self.pr({"x.txt": "1\n"}))
        self.assertTrue(resultado.ok)
        self.assertIn("ramo=pi/tarefa-5 autor=Kyph3rzer0 args=--tudo --sem-testes", resultado.texto)
        self.assertIn("cwd=pr", resultado.texto)

    def test_o_codigo_que_roda_e_o_da_main_e_nao_o_da_pr(self):
        pr = self.pr({"scripts/freios/freios.py": "print('freios forjado')\nraise SystemExit(0)\n"})
        resultado = self.operacoes.rodar_freios(pr)
        self.assertIn("ramo=pi/tarefa-5", resultado.texto)
        self.assertNotIn("freios forjado", resultado.texto)

    def test_o_token_do_servico_nao_chega_nos_freios(self):
        resultado = self.operacoes.rodar_freios(self.pr({"x.txt": "1\n"}))
        self.assertIn("segredo=False", resultado.texto)

    def test_freios_que_reprovam_viram_resultado_reprovado_com_a_saida(self):
        resultado = self.operacoes.rodar_freios(self.pr({"falha.txt": "x\n"}))
        self.assertFalse(resultado.ok)
        self.assertFalse(resultado.retentar)
        self.assertIn("✗ falha.txt existe", resultado.texto)

    def test_ferramenta_pulada_reprova_mesmo_com_saida_zero(self):
        pr = self.pr({"pulo.txt": "x\n"})
        resultado = self.operacoes.rodar_freios(pr)
        self.assertFalse(resultado.ok)
        self.assertIn("os freios pularam uma verificação", resultado.texto)

    def test_link_simbolico_da_pr_e_avisado_no_texto(self):
        resultado = self.operacoes.rodar_freios(self.pr({"ladrao.py": ("link", "/etc/passwd")}))
        self.assertIn("Links simbólicos tirados do disco", resultado.texto)
        self.assertIn("ladrao.py", resultado.texto)

    def test_falha_ao_buscar_a_pr_e_erro_do_servico_e_nao_reprovacao(self):
        resultado = self.operacoes.rodar_freios(pr_de(99, HEAD))
        self.assertFalse(resultado.ok)
        self.assertTrue(resultado.retentar)

    def test_atualizar_porta_traz_a_main_nova_e_avisa_mudanca_do_servico(self):
        self.assertFalse(self.operacoes.atualizar_porta().servico_mudou)
        nova = self.remoto.commit_na_main({"scripts/freios/app_porta/servico.py": "v2\n"})
        atualizacao = self.operacoes.atualizar_porta()
        self.assertEqual(atualizacao.sha, nova)
        self.assertTrue(atualizacao.servico_mudou)

    def test_busca_pelo_git_com_token_so_de_contents_read(self):
        self.operacoes.rodar_freios(self.pr({"x.txt": "1\n"}))
        permissoes = [p[2]["permissions"] for p in self.servidor.chamadas("POST", "/app/installations/")]
        self.assertEqual(permissoes, [{"contents": "read"}])

    def test_limpar_apaga_a_pasta_da_pr(self):
        self.operacoes.rodar_freios(self.pr({"x.txt": "1\n"}))
        self.operacoes.limpar()
        self.assertFalse(self.config.trabalho.joinpath("pr").exists())

    def test_freios_da_main_rodam_com_python_isolado(self):
        self.preparar({**BASE, "scripts/freios/freios.py": FLAGS_DO_PYTHON})
        resultado = self.operacoes.rodar_freios(self.pr({"x.txt": "1\n"}))
        self.assertIn("isolado=1", resultado.texto)

    def test_conferencia_de_ferramenta_pulada_roda_sem_ambiente_nem_site_do_usuario(self):
        self.preparar({**BASE, "scripts/freios/sem_pulo.py": FLAGS_DO_PYTHON})
        resultado = self.operacoes.rodar_freios(self.pr({"x.txt": "1\n"}))
        self.assertIn("sem_ambiente=1 sem_site=1", resultado.texto)


class Registro(ComOperacoes):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.copia = tempfile.TemporaryDirectory()
        copiar_os_freios_de_verdade(Path(cls.copia.name))
        cls.arquivos = {
            str(p.relative_to(cls.copia.name)): p.read_text(encoding="utf-8")
            for p in Path(cls.copia.name).rglob("*")
            if p.is_file() and (p.suffix in (".py", ".json") or p.name in ("CODEOWNERS", "verificacao.yml"))
        }
        cls.arquivos["scripts/freios/app_porta/servico.py"] = "v1\n"
        cls.arquivos["scripts/__init__.py"] = ""

    @classmethod
    def tearDownClass(cls):
        cls.copia.cleanup()
        super().tearDownClass()

    def setUp(self):
        super().setUp()
        self.preparar(self.arquivos)
        self.servidor.prs[3] = pr_de(3, HEAD, body="", user={"login": "vinicius928e8r84"})

    def test_roda_o_registro_da_main_com_token_so_de_leitura(self):
        resultado = self.operacoes.rodar_registro(self.servidor.prs[3])
        self.assertFalse(resultado.ok)
        self.assertFalse(resultado.retentar)
        permissoes = [p[2]["permissions"] for p in self.servidor.chamadas("POST", "/app/installations/")]
        self.assertEqual(permissoes, [{"pull_requests": "read", "checks": "read", "contents": "read"}])
        self.assertEqual(resultado.titulo, "Registro da PR: reprovou")

    def test_pr_sem_o_head_que_o_servico_viu_reprova_sem_dar_verde(self):
        pr = dict(self.servidor.prs[3])
        pr["head"] = {"sha": OUTRO, "ref": "x"}
        resultado = self.operacoes.rodar_registro(pr)
        self.assertFalse(resultado.ok)
        self.assertIn("um commit novo chegou", resultado.texto)

    def test_pr_que_o_github_nao_acha_e_erro_de_leitura_para_tentar_de_novo(self):
        resultado = self.operacoes.rodar_registro(pr_de(404, HEAD))
        self.assertFalse(resultado.ok)
        self.assertTrue(resultado.retentar)

    def test_registro_da_main_roda_sem_ambiente_nem_site_do_usuario(self):
        self.preparar({**self.arquivos, "scripts/freios/registro_da_pr.py": FLAGS_DO_PYTHON})
        resultado = self.operacoes.rodar_registro(self.servidor.prs[3])
        self.assertIn("sem_ambiente=1 sem_site=1", resultado.texto)


if __name__ == "__main__":
    unittest.main()
