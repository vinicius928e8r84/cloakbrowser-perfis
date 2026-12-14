import json
import tempfile
import unittest
from pathlib import Path

from scripts.porteiro import stryker
from scripts.porteiro.stryker import Mutante


def mutante(linha, coluna, linha_final, coluna_final, mutador="M", troca="x", arquivo="src/a.ts"):
    return Mutante(arquivo, linha, coluna, linha_final, coluna_final, mutador, troca)


class Faixas(unittest.TestCase):
    def test_linhas_seguidas_viram_uma_faixa_so(self):
        fim = stryker.ATE_O_FIM_DA_LINHA
        self.assertEqual(stryker.faixas_das_linhas({3, 1, 2, 7, 9, 10}), [(1, 0, 3, fim), (7, 0, 7, fim), (9, 0, 10, fim)])
        self.assertEqual(stryker.faixas_das_linhas(set()), [])

    def test_a_faixa_do_mutante_tem_linha_de_um_e_coluna_de_zero(self):
        self.assertEqual(mutante(4, 9, 5, 3).faixa, (4, 8, 5, 2))
        faixas = stryker.faixas_dos_mutantes([mutante(4, 9, 5, 3), mutante(1, 1, 1, 5), mutante(2, 2, 2, 4, arquivo="src/b.ts")])
        self.assertEqual(faixas, {"src/a.ts": [(1, 0, 1, 4), (4, 8, 5, 2)], "src/b.ts": [(2, 1, 2, 3)]})

    def test_os_padroes_do_mutate_levam_arquivo_inteiro_ou_faixa(self):
        padroes = stryker._padroes({"src/b.ts": True, "src/a.ts": [(1, 0, 3, 9), (7, 2, 7, 5)]})
        self.assertEqual(padroes, ["src/a.ts:1:0-3:9", "src/a.ts:7:2-7:5", "src/b.ts"])


class Sorteio(unittest.TestCase):
    def setUp(self):
        self.fora = mutante(1, 1, 3, 9, "Bloco")
        self.dentro = [mutante(2, 1, 2, 5, "A"), mutante(2, 6, 2, 9, "B")]
        self.soltos = [mutante(linha, 1, linha, 4, "S") for linha in range(10, 20)]
        self.todos = sorted([self.fora, *self.dentro, *self.soltos])

    def test_abaixo_do_teto_ficam_todos(self):
        self.assertEqual(stryker.sortear(self.todos, 13, "head"), self.todos)

    def test_o_que_o_stryker_vai_rodar_nunca_passa_do_teto(self):
        for semente in ("a", "b", "c", "d", "e", "f"):
            pontas = stryker.sortear(self.todos, 4, semente)
            rodam = {m for m in self.todos if any(ponta.contem(m) for ponta in pontas)}
            self.assertLessEqual(len(rodam), 4, semente)
            self.assertGreaterEqual(len(rodam), 3, semente)

    def test_o_sorteio_depende_so_da_semente(self):
        self.assertEqual(stryker.sortear(self.todos, 4, "a"), stryker.sortear(list(reversed(self.todos)), 4, "a"))
        self.assertNotEqual({tuple(stryker.sortear(self.todos, 4, s)) for s in "abcdefgh"}, {tuple(stryker.sortear(self.todos, 4, "a"))})

    def test_contem_olha_arquivo_linha_e_coluna(self):
        self.assertTrue(self.fora.contem(self.dentro[0]))
        self.assertTrue(self.fora.contem(self.fora))
        self.assertFalse(self.dentro[0].contem(self.fora))
        self.assertFalse(self.fora.contem(mutante(2, 1, 2, 5, arquivo="src/b.ts")))
        self.assertFalse(self.dentro[0].contem(self.dentro[1]))


class Relatorio(unittest.TestCase):
    def test_le_o_estado_de_cada_mutante_do_relatorio(self):
        local = {"start": {"line": 42, "column": 28}, "end": {"line": 42, "column": 48}}
        relato = {"files": {"src/a.ts": {"mutants": [
            {"id": "1", "mutatorName": "MethodExpression", "replacement": "x.y()", "status": "Killed", "location": local},
            {"id": "2", "mutatorName": "BlockStatement", "status": "Survived", "location": local},
        ]}}}
        with tempfile.TemporaryDirectory() as pasta:
            arquivo = Path(pasta) / "r.json"
            arquivo.write_text(json.dumps(relato), encoding="utf-8")
            estados = stryker._do_relatorio(arquivo)
        self.assertEqual(estados, {
            Mutante("src/a.ts", 42, 28, 42, 48, "MethodExpression", "x.y()"): "Killed",
            Mutante("src/a.ts", 42, 28, 42, 48, "BlockStatement", ""): "Survived",
        })

    def test_le_do_plano_quem_cobre_cada_mutante_e_deixa_de_fora_o_estatico(self):
        with tempfile.TemporaryDirectory() as pasta:
            onde = {"linha": 4, "coluna": 9, "linha_final": 5, "coluna_final": 3, "mutador": "Op", "troca": "x"}
            plano = {
                "testes": [{"id": "t1", "nome": "soma", "arquivo": str(Path(pasta) / "src/a.test.ts"), "linha": 3}, {"id": "t2", "nome": "x", "arquivo": None, "linha": None}],
                "mutantes": [
                    {**onde, "arquivo": str(Path(pasta) / "src/a.ts"), "estatico": False, "testes": ["t1"]},
                    {**onde, "arquivo": str(Path(pasta) / "src/b.ts"), "estatico": True, "testes": ["t1", "t2"]},
                    {**onde, "arquivo": str(Path(pasta) / "src/c.ts"), "estatico": False, "testes": []},
                ],
            }
            arquivo = Path(pasta) / "plano.json"
            arquivo.write_text(json.dumps(plano), encoding="utf-8")
            testes, cobertos = stryker._do_plano(arquivo, pasta)
        self.assertEqual(testes, [{"id": "t1", "nome": "soma", "arquivo": "src/a.test.ts", "linha": 3}, {"id": "t2", "nome": "x", "arquivo": None, "linha": None}])
        self.assertEqual(cobertos, {mutante(4, 9, 5, 3, "Op"): frozenset({"t1"}), mutante(4, 9, 5, 3, "Op", arquivo="src/c.ts"): frozenset()})

    def test_a_configuracao_nao_deixa_a_pr_escolher_nada_do_stryker(self):
        with tempfile.TemporaryDirectory() as pasta:
            (Path(pasta) / "vitest.config.ts").write_text("", encoding="utf-8")
            c = stryker._configuracao(pasta, {"src/a.ts": True}, Path("tmp"), 3, ("src/b.test.ts", "src/a.test.ts"))
            self.assertNotIn("testFiles", stryker._configuracao(pasta, {"src/a.ts": True}, Path("tmp"), 3, None))
        self.assertEqual(c["plugins"], [str(stryker.PLUGIN)])
        self.assertEqual((c["testRunner"], c["coverageAnalysis"], c["tempDirName"]), ("vitest", "perTest", "tmp"))
        self.assertEqual((c["mutate"], c["concurrency"]), (["src/a.ts"], 3))
        self.assertEqual(c["testFiles"], ["src/a.test.ts", "src/b.test.ts"])
        self.assertEqual(c["vitest"], {"configFile": "vitest.config.ts"})
        self.assertEqual((c["tsconfigFile"], c["disableTypeChecks"]), ("sem-tsconfig.json", True))

    def test_nome_do_mutante_diz_onde_e_o_que(self):
        self.assertEqual(mutante(4, 9, 5, 3, "Op", "a && b").nome, "frontend/src/a.ts:4:9-5:3 Op 'a && b'")

    def test_sem_faixas_nao_chama_o_node(self):
        self.assertEqual(stryker.listar("nao-existe", {}, "nao-existe"), [])
        self.assertEqual(stryker.rodar("nao-existe", {}, "nao-existe", "x", quantas=1, limite=1), {})
        self.assertEqual(stryker.mapear("nao-existe", {}, "nao-existe", "x", quantas=1, limite=1, testes=None), ([], {}))


if __name__ == "__main__":
    unittest.main()
