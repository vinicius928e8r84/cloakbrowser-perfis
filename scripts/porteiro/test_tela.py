import tempfile
import unittest
from pathlib import Path

from scripts.porteiro import antigos, stryker, tela
from scripts.porteiro.apoio_de_teste import Repositorio, linhas
from scripts.porteiro.stryker import Mutante

CONTA = linhas("export function soma(a: number, b: number): number {", "  return a + b;", "}")
TESTE = linhas('import { soma } from "./conta";', "", 'it("soma", () => {', "  expect(soma(2, 3)).toBe(5);", "});")


def mutante(linha, estado_do_arquivo="src/a.ts"):
    return Mutante(estado_do_arquivo, linha, 1, linha, 5, "M", "x")


class OPlano(unittest.TestCase):
    def setUp(self):
        self.repo = Repositorio()
        self.addCleanup(self.repo.limpar)
        self.base = self.repo.commitar({
            "frontend/src/conta.ts": CONTA,
            "frontend/src/conta.test.ts": TESTE,
            "frontend/src/velho.test.ts": TESTE,
            "frontend/src/fica.test.ts": TESTE,
            "backend/conta.py": "x = 1\n",
        })

    def test_separa_produto_e_testes_antigos_com_caminhos_de_dentro_da_tela(self):
        head = self.repo.commitar({
            "frontend/src/conta.ts": CONTA + "export const dois = 2;\n",
            "frontend/src/tipos.d.ts": "declare const x: number;\n",
            "frontend/src/conta.test.ts": TESTE.replace("toBe(5)", "toBeTruthy()"),
            "frontend/src/velho.test.ts": None,
            "frontend/src/novo.test.ts": TESTE,
            "frontend/vite.config.ts": "export default {};\n",
            "backend/conta.py": "x = 2\n",
        })
        plano = tela.planejar(self.repo.raiz, self.base, head)
        self.assertEqual(plano.produto, {"src/conta.ts": {4}})
        self.assertEqual(plano.casos_antigos, ("src/conta.test.ts", "src/velho.test.ts"))
        self.assertEqual(plano.casos_alterados, {"src/conta.test.ts": {3}})
        self.assertEqual(plano.versoes_da_main, {"frontend/src/conta.test.ts": TESTE.encode(), "frontend/src/velho.test.ts": TESTE.encode()})
        self.assertTrue(plano.tem_trabalho)

    def test_so_acrescentar_caso_nao_e_alterar(self):
        head = self.repo.commitar({"frontend/src/conta.test.ts": TESTE + 'it("outro", () => {});\n'})
        plano = tela.planejar(self.repo.raiz, self.base, head)
        self.assertEqual((plano.casos_antigos, plano.casos_alterados), (("src/conta.test.ts",), {}))

    def test_pr_que_nao_toca_na_tela_nao_tem_trabalho_e_nao_pede_o_node(self):
        head = self.repo.commitar({"backend/conta.py": "x = 2\n"})
        plano = tela.planejar(self.repo.raiz, self.base, head)
        self.assertFalse(plano.tem_trabalho)
        self.assertEqual(tela.conferir(self.repo.raiz, plano, {}, "nao-existe", 1), {"pedidos": [], "nada_a_conferir": True})

    def test_sem_as_dependencias_da_tela_nao_da_para_medir(self):
        head = self.repo.commitar({"frontend/src/conta.ts": CONTA + "export const dois = 2;\n"})
        plano = tela.planejar(self.repo.raiz, self.base, head)
        with self.assertRaises(tela.NaoDeuParaMedir) as erro:
            tela.conferir(self.repo.raiz, plano, {"segundos_da_tela": 5}, "nao-existe", 1)
        self.assertIn("npm ci", str(erro.exception))


class Contas(unittest.TestCase):
    def test_placar_conta_tempo_esgotado_como_morto_e_sem_cobertura_como_vivo(self):
        estados = {mutante(1): "Killed", mutante(2): "Timeout", mutante(3): "Survived", mutante(4): "NoCoverage", mutante(5): "CompileError"}
        placar = tela._placar(9, estados)
        self.assertEqual((placar["achados"], placar["julgados"], placar["mortos"], placar["vivos"], placar["fora_da_conta"]), (9, 5, 2, 2, 1))
        self.assertEqual(placar["por_estado"], {"CompileError": 1, "Killed": 1, "NoCoverage": 1, "Survived": 1, "Timeout": 1})
        self.assertEqual(placar["sobreviventes"], [
            {"mutante": mutante(3).nome, "estado": "Survived"}, {"mutante": mutante(4).nome, "estado": "NoCoverage"},
        ])

    def test_cobertura_e_das_linhas_que_tem_mutante(self):
        estados = {
            mutante(1): "Killed", mutante(2): "NoCoverage", Mutante("src/a.ts", 2, 3, 2, 4, "N", "y"): "Survived",
            mutante(3): "NoCoverage", mutante(4): "CompileError", mutante(7, "src/b.ts"): "NoCoverage",
        }
        self.assertEqual(tela._cobertura(estados), {"linhas": 4, "cobertas": 2, "faltam": {"frontend/src/a.ts": [3], "frontend/src/b.ts": [7]}})

    def test_falhas_do_vitest_por_arquivo_e_caso(self):
        with tempfile.TemporaryDirectory() as pasta:
            relato = {"testResults": [
                {"name": str(Path(pasta) / "src/a.test.ts"), "status": "failed", "assertionResults": [
                    {"fullName": " grupo caso um", "status": "failed"}, {"fullName": "grupo caso dois", "status": "passed"},
                ]},
                {"name": str(Path(pasta) / "src/b.test.ts"), "status": "failed", "assertionResults": []},
                {"name": str(Path(pasta) / "src/c.test.ts"), "status": "passed", "assertionResults": [{"fullName": "ok", "status": "passed"}]},
            ]}
            self.assertEqual(tela._falhas(relato, pasta), [("src/a.test.ts", "grupo caso um"), ("src/b.test.ts", "o arquivo inteiro")])

    def test_pedidos_das_falhas_juntam_os_casos_por_arquivo(self):
        pedidos = tela._pedidos_das_falhas([("src/a.test.ts", "um"), ("src/a.test.ts", "dois"), ("src/b.test.ts", "tres")])
        self.assertEqual(pedidos, [
            antigos.Pedido(antigos.FALHA, "frontend/src/a.test.ts", "um, dois"), antigos.Pedido(antigos.FALHA, "frontend/src/b.test.ts", "tres"),
        ])


class TestesAlterados(unittest.TestCase):
    TESTES = [
        {"id": "a1", "arquivo": "src/a.test.ts", "linha": 3}, {"id": "a2", "arquivo": "src/a.test.ts", "linha": 9},
        {"id": "b1", "arquivo": "src/b.test.ts", "linha": 3}, {"id": "b2", "arquivo": "src/b.test.ts", "linha": None},
        {"id": "c1", "arquivo": "src/c.test.ts", "linha": 3},
    ]

    def test_so_os_casos_das_linhas_alteradas(self):
        plano = tela.Plano("h", casos_alterados={"src/a.test.ts": {9}})
        self.assertEqual(tela._testes_alterados(plano, self.TESTES), {"a2"})

    def test_arquivo_inteiro_quando_a_mudanca_e_fora_dos_casos_ou_a_linha_nao_bate(self):
        plano = tela.Plano("h", casos_alterados={"src/a.test.ts": None, "src/b.test.ts": {40}})
        self.assertEqual(tela._testes_alterados(plano, self.TESTES), {"a1", "a2", "b1", "b2"})


class ACopiaComOsTestesDaMain(unittest.TestCase):
    def test_a_copia_usa_os_modulos_da_pr_e_a_versao_da_main_dos_testes(self):
        with tempfile.TemporaryDirectory() as temporaria:
            pr, trabalho = Path(temporaria) / "pr", Path(temporaria) / "trabalho"
            for caminho, texto in (("node_modules/vitest/vitest.mjs", "vitest"), ("node_modules/.bin/vitest", "atalho"), ("src/a.test.ts", "da pr")):
                arquivo = pr / "frontend" / caminho
                arquivo.parent.mkdir(parents=True, exist_ok=True)
                arquivo.write_text(texto, encoding="utf-8")
            plano = tela.Plano("h", versoes_da_main={"frontend/src/a.test.ts": b"da main"})
            antiga = tela._montar_a_antiga(pr, plano, trabalho)
            modulos = antiga / "node_modules"
            self.assertEqual(antiga, trabalho / "antiga" / "frontend")
            self.assertFalse(modulos.is_symlink())
            self.assertEqual(sorted(item.name for item in modulos.iterdir() if item.is_symlink()), [".bin", "vitest"])
            self.assertEqual(antiga.joinpath(*tela.VITEST).read_text(encoding="utf-8"), "vitest")
            self.assertEqual((antiga / "src" / "a.test.ts").read_text(encoding="utf-8"), "da main")
            self.assertEqual((pr / "frontend" / "src" / "a.test.ts").read_text(encoding="utf-8"), "da pr")


class OQueAPrNaoMexeu(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.frontend = Path(pasta.name)
        for caminho in ("src/lib/conta.ts", "src/lib/outra.tsx", "src/lib/sozinho.ts", "src/lib/tipos.d.ts", "src/lib/conta.test.ts", "src/estilo.css", "fora/x.ts"):
            (self.frontend / caminho).parent.mkdir(parents=True, exist_ok=True)
            (self.frontend / caminho).write_text(CONTA, encoding="utf-8")

    def test_o_produto_e_o_codigo_de_src_sem_testes_nem_tipos(self):
        self.assertEqual(tela._produto(self.frontend), ["src/lib/conta.ts", "src/lib/outra.tsx", "src/lib/sozinho.ts"])

    def test_as_linhas_que_a_pr_mexeu_ficam_fora_da_comparacao(self):
        plano = tela.Plano("h", {"src/lib/conta.ts": {2}, "src/lib/outra.tsx": {1, 2, 3}, "src/lib/sozinho.ts": set()})
        faixas = tela._faixas_que_a_pr_nao_mexeu(self.frontend, plano, tela._produto(self.frontend))
        fim = stryker.ATE_O_FIM_DA_LINHA
        self.assertEqual(faixas, {"src/lib/conta.ts": [(1, 0, 1, fim), (3, 0, 3, fim)], "src/lib/sozinho.ts": True})


if __name__ == "__main__":
    unittest.main()
