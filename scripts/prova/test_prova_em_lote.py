import importlib.util
import json
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

from scripts.freios.registrar_na_pr import corpo_com_a_prova, secao_da_prova
from scripts.freios.registro_da_pr import falta_da_prova
from scripts.prova import prova_em_lote
from scripts.prova.lote_nota import ler_saida

PROVA = textwrap.dedent(
    """
    import os, sys
    from pathlib import Path
    arvore = Path(sys.argv[1])
    prs = os.environ["LOTE_PRS"].split(",")
    heads = dict(par.split("=") for par in os.environ["LOTE_HEADS"].split(","))
    sys.stdout.write("OK     [#2] head no lote " + heads["2"] + "\\n")
    sys.stdout.write("OK     o servidor de teste subiu\\n")
    if "1" in prs:
        ok = "pr1" in (arvore / "a.txt").read_text()
        sys.stdout.write(("OK    " if ok else "FALHOU") + " [#1] a.txt tem a linha da PR 1\\n")
        sys.stdout.write("FORA   [#1] Mac: cb-teste (a troca do app)\\n")
    if "2" in prs:
        sys.stdout.write("FALHOU [#2] b.txt devia dizer outra coisa\\n")
    if "3" in prs:
        sys.stdout.write("OK     [#3] não devia rodar: a 3 conflita\\n")
    sys.stdout.write("RESULTADO: FALHOU\\n")
    """
)

TESTE_DA_PR = "def test_passa():\n    assert True\n"


def git(pasta, *args):
    feito = subprocess.run(["git", *args], cwd=pasta, capture_output=True, text=True, check=True)
    return feito.stdout.strip()


class GitHubFalso:
    def __init__(self, origem, corpos=None, heads_novos=None, corpos_novos=None):
        self.origem = origem
        self.corpos = corpos or {}
        self.heads_novos = heads_novos or {}
        self.corpos_novos = corpos_novos or {}
        self.lidas = {}
        self.publicadas = []

    def pr(self, numero):
        self.lidas[numero] = self.lidas.get(numero, 0) + 1
        head = git(self.origem, "rev-parse", f"refs/pull/{numero}/head")
        arquivos = git(self.origem, "diff", "--name-only", f"main...{head}").splitlines()
        if self.lidas[numero] > 1 and numero in self.heads_novos:
            head = self.heads_novos[numero]
        if self.lidas[numero] > 1 and numero in self.corpos_novos:
            self.corpos[numero] = self.corpos_novos[numero]
        return {"head": head, "arquivos": arquivos, "corpo": self.corpos.get(numero, "")}

    def publicar(self, numero, head, cobertura, nota):
        self.publicadas.append({"pr": numero, "head": head, "cobertura": cobertura, "nota": nota})
        return True, "Publicado; o GitHub roda o check Registro da PR de novo."


class Repos:
    def __init__(self, raiz):
        self.raiz = raiz
        self.origem = raiz / "origem.git"
        self.trabalho = raiz / "trabalho"
        git(raiz, "init", "-q", "--bare", "-b", "main", str(self.origem))
        git(raiz, "clone", "-q", str(self.origem), str(self.trabalho))
        git(self.trabalho, "config", "user.email", "prova@example.com")
        git(self.trabalho, "config", "user.name", "Prova")
        self.escrever({"a.txt": "base\n", "b.txt": "base\n"}, "base")
        git(self.trabalho, "push", "-q", "origin", "HEAD:main")
        self.heads = {}

    def escrever(self, arquivos, mensagem):
        for nome, texto in arquivos.items():
            caminho = self.trabalho / nome
            caminho.parent.mkdir(parents=True, exist_ok=True)
            caminho.write_text(texto)
        git(self.trabalho, "add", "-A")
        git(self.trabalho, "commit", "-q", "-m", mensagem)

    def pr(self, numero, arquivos):
        git(self.trabalho, "checkout", "-q", "-B", f"pr{numero}", "origin/main")
        self.escrever(arquivos, f"PR {numero}")
        git(self.trabalho, "push", "-q", "origin", f"HEAD:refs/pull/{numero}/head")
        self.heads[numero] = git(self.trabalho, "rev-parse", "HEAD")
        git(self.trabalho, "checkout", "-q", "--detach", "origin/main")


def tem_pytest():
    return importlib.util.find_spec("pytest") is not None


class TestProvaEmLote(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        raiz = Path(self.tmp.name)
        self.repos = Repos(raiz)
        um = {"a.txt": "base\npr1\n"}
        if tem_pytest():
            um["backend/tests/test_pr1.py"] = TESTE_DA_PR
        self.repos.pr(1, um)
        self.repos.pr(2, {"b.txt": "pr2\n"})
        self.repos.pr(3, {"a.txt": "base\nconflito\n"})
        self.repos.pr(4, {"c.txt": "pr4\n"})
        self.prova = raiz / "prova.py"
        self.prova.write_text(PROVA)
        self.pasta = raiz / "lote"

    def tearDown(self):
        self.tmp.cleanup()

    def rodar(self, github, *extra):
        argv = ["--prs", "1,2,3,4", "--prova", str(self.prova), "--pasta", str(self.pasta), "--python", sys.executable]
        args = prova_em_lote.ler_argumentos([*argv, *extra])
        return prova_em_lote.executar(args, github, self.repos.trabalho)

    def prova_do_mac(self, head=None):
        head = head or self.repos.heads[1]
        return f"Atenção: ALTA\n\n## Prova real\n\nPROVADO 100% REAL\nHead: {head}\n\nEnsaio do Mac: troca do app passou.\n"

    def test_lote_mescla_cada_head_roda_uma_prova_e_publica_por_pr(self):
        head1 = self.repos.heads[1]
        github = GitHubFalso(self.repos.origem, corpos={1: "Atenção: ALTA\n"}, corpos_novos={1: self.prova_do_mac()})

        resultado = self.rodar(github, "--publicar")

        ramo = resultado["ramo"]
        lote = git(self.repos.origem, "rev-parse", f"refs/heads/{ramo}")
        self.assertEqual(resultado["lote"], lote)
        self.assertEqual(git(self.repos.trabalho, "rev-parse", "origin/main"), resultado["base"])
        mensagens = git(self.repos.trabalho, "log", "--merges", "--format=%s", lote)
        for numero in (1, 2, 4):
            self.assertIn(f"PR #{numero} no head {self.repos.heads[numero]}", mensagens)
            self.assertEqual(git(self.repos.trabalho, "merge-base", "--is-ancestor", self.repos.heads[numero], lote), "")
        self.assertNotIn("PR #3", mensagens)

        por_pr = {item["pr"]: item for item in resultado["prs"]}
        self.assertEqual(por_pr[1]["resultado"], "passou")
        self.assertEqual(por_pr[2]["resultado"], "falhou")
        self.assertIn("b.txt devia dizer outra coisa", por_pr[2]["motivo"])
        self.assertIn(f"head no lote {self.repos.heads[2]}", (self.pasta / "prova.txt").read_text())
        self.assertEqual(por_pr[3]["resultado"], "próximo lote")
        self.assertIn("a.txt", por_pr[3]["motivo"])
        self.assertEqual(por_pr[4]["resultado"], "falhou")
        self.assertIn("não cobre", por_pr[4]["motivo"])

        publicadas = {item["pr"]: item for item in github.publicadas}
        self.assertEqual(sorted(publicadas), [1, 2, 4])
        self.assertEqual({n: p["head"] for n, p in publicadas.items()}, {n: self.repos.heads[n] for n in (1, 2, 4)})
        self.assertEqual(publicadas[1]["cobertura"], "total")
        self.assertEqual(publicadas[2]["cobertura"], "parcial")
        self.assertEqual(publicadas[4]["cobertura"], "parcial")

        nota = publicadas[1]["nota"]
        self.assertIn(f"Lote: {lote}", nota)
        self.assertIn("Mac: cb-teste (a troca do app)", nota)
        self.assertIn("Ensaio do Mac: troca do app passou.", nota)
        self.assertIn("a.txt tem a linha da PR 1", nota)
        self.assertNotIn("bloquead", nota.lower())
        corpo = corpo_com_a_prova(github.corpos[1], secao_da_prova(head1, "total", nota))
        self.assertIsNone(falta_da_prova(corpo, head1) or None)
        if tem_pytest():
            self.assertIn("1 passed", nota)

        guardado = json.loads((self.pasta / "resultado.json").read_text())
        self.assertEqual(guardado["lote"], lote)
        tabela = (self.pasta / "resultado.md").read_text()
        self.assertIn(f"| #3 | `{self.repos.heads[3]}` | próximo lote |", tabela)

    def test_ensaio_nao_publica_nem_envia_o_ramo(self):
        github = GitHubFalso(self.repos.origem, corpos={1: self.prova_do_mac()})

        resultado = self.rodar(github)

        self.assertEqual(github.publicadas, [])
        ramos = git(self.repos.origem, "branch", "--list", "prova/*")
        self.assertEqual(ramos, "")
        self.assertEqual({item["pr"]: item["resultado"] for item in resultado["prs"]}[1], "passou")

    def test_parte_fora_do_lote_sem_prova_no_mesmo_head_nao_vira_provado(self):
        casos = [("", ()), (self.prova_do_mac("e" * 40), ()), (self.prova_do_mac(), ("--sem-prova-anterior", "1"))]
        for numero, (corpo, extra) in enumerate(casos):
            with self.subTest(corpo=corpo[:20], extra=extra):
                github = GitHubFalso(self.repos.origem, corpos={1: corpo})

                resultado = self.rodar(github, "--publicar", "--ramo", f"prova/fora-{numero}", *extra)

                um = {item["pr"]: item for item in resultado["prs"]}[1]
                self.assertEqual(um["resultado"], "falhou")
                self.assertIn("Mac: cb-teste (a troca do app)", um["motivo"])
                publicada = {item["pr"]: item for item in github.publicadas}[1]
                self.assertEqual(publicada["cobertura"], "parcial")
                self.assertIn("a.txt tem a linha da PR 1", publicada["nota"])
                self.assertNotIn("Ensaio do Mac", publicada["nota"])

    def test_ramo_padrao_e_novo_a_cada_corrida(self):
        resultado = self.rodar(GitHubFalso(self.repos.origem), "--publicar")

        self.assertRegex(resultado["ramo"], r"^prova/lote-1-2-3-4-\d{8}-\d{6}$")

    def test_ramo_fora_de_prova_e_recusado(self):
        for ramo in ("pi/outra", "main", "prova"):
            with self.subTest(ramo=ramo), self.assertRaises(SystemExit):
                prova_em_lote.ler_argumentos(["--prs", "1", "--prova", "p.py", "--ramo", ramo])

    def test_ramo_que_ja_existe_no_origin_nao_e_sobrescrito(self):
        git(self.repos.trabalho, "push", "-q", "origin", f"{self.repos.heads[4]}:refs/heads/prova/existe")
        github = GitHubFalso(self.repos.origem)

        with self.assertRaisesRegex(RuntimeError, "prova/existe"):
            self.rodar(github, "--publicar", "--ramo", "prova/existe")

        self.assertEqual(git(self.repos.origem, "rev-parse", "refs/heads/prova/existe"), self.repos.heads[4])
        self.assertEqual(github.publicadas, [])
        self.assertNotIn(str(self.pasta / "arvore"), git(self.repos.trabalho, "worktree", "list"))

    def test_worktree_e_limpo_se_a_leitura_da_pr_falha(self):
        github = GitHubFalso(self.repos.origem)
        github.pr = lambda numero: (_ for _ in ()).throw(RuntimeError("GitHub fora do ar"))

        with self.assertRaisesRegex(RuntimeError, "GitHub fora do ar"):
            self.rodar(github, "--publicar")

        self.assertNotIn(str(self.pasta / "arvore"), git(self.repos.trabalho, "worktree", "list"))

    def test_head_que_muda_durante_o_lote_nao_e_publicado(self):
        github = GitHubFalso(self.repos.origem, heads_novos={1: "f" * 40})

        resultado = self.rodar(github, "--publicar")

        por_pr = {item["pr"]: item for item in resultado["prs"]}
        self.assertEqual(por_pr[1]["resultado"], "próximo lote")
        self.assertIn("f" * 40, por_pr[1]["motivo"])
        self.assertNotIn(1, [item["pr"] for item in github.publicadas])


class TestLerSaida(unittest.TestCase):
    def test_separa_por_pr_e_ve_se_a_prova_chegou_ao_fim(self):
        saida = "OK     comum\nFALHOU [#7] quebrou\nOK     [#8] passou\nFORA   [#8] Mac: x\nlixo\nRESULTADO: FALHOU\n"

        lida = ler_saida(saida)

        self.assertTrue(lida.terminou)
        self.assertEqual(lida.comum, [("OK", "comum")])
        self.assertEqual(lida.da_pr(7), [("FALHOU", "quebrou")])
        self.assertEqual(lida.da_pr(8), [("OK", "passou"), ("FORA", "Mac: x")])

    def test_sem_resultado_a_prova_parou_no_meio(self):
        self.assertFalse(ler_saida("OK     [#7] passou\nTraceback\n").terminou)


if __name__ == "__main__":
    unittest.main()
