import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scripts.porteiro import cobertura, corrida, julgamento, mutantes, oficina
from scripts.porteiro.apoio_de_teste import linhas

FONTE = linhas("def maior(a, b):", "    if a > b:", "        return a", "    return b")
TESTE = linhas("from pacote import conta", "", "", "def test_maior():", "    assert conta.maior(2, 1) == 2", "    assert conta.maior(1, 2) == 2")


class Mutantes(unittest.TestCase):
    def test_lista_onde_cada_operador_cabe_com_linha_e_ocorrencia(self):
        achados = mutantes.listar("pacote/conta.py", FONTE)
        self.assertEqual({m.inicio for m in achados}, {2})
        self.assertEqual({m.arquivo for m in achados}, {"pacote/conta.py"})
        nomes = [m.nome for m in achados]
        self.assertIn("pacote/conta.py:2 ReplaceComparisonOperator_Gt_Lt #0", nomes)
        self.assertEqual(len(nomes), len(set(nomes)))
        self.assertEqual(achados, sorted(achados))

    def test_aplicar_troca_so_aquela_ocorrencia(self):
        duas = FONTE + "\n\ndef menor(a, b):\n    if a > b:\n        return b\n    return a\n"
        segunda = next(m for m in mutantes.listar("c.py", duas) if m.nome == "c.py:8 ReplaceComparisonOperator_Gt_Lt #1")
        mutado = mutantes.aplicar(duas, segunda)
        self.assertEqual(mutado.count("a < b"), 1)
        self.assertEqual(mutado.splitlines()[1], "    if a > b:")
        self.assertEqual(mutado.splitlines()[7], "    if a < b:")

    def test_nas_linhas_fica_so_o_que_encosta_nas_linhas_pedidas(self):
        longo = mutantes.Mutante("c.py", 3, 5, "core/X", 0)
        curto = mutantes.Mutante("c.py", 7, 7, "core/X", 1)
        self.assertEqual(mutantes.nas_linhas([longo, curto], {5}), [longo])
        self.assertEqual(mutantes.nas_linhas([longo, curto], {6}), [])
        self.assertEqual(mutantes.nas_linhas([longo, curto], {3, 7}), [longo, curto])

    def test_nenhum_operador_pede_argumento(self):
        nomes = [nome for nome, _ in mutantes.operadores()]
        self.assertGreater(len(nomes), 100)
        self.assertNotIn("core/VariableReplacer", nomes)


class Julgamento(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.bancada = Path(pasta.name)
        for caminho, conteudo in {"pacote/__init__.py": "", "pacote/conta.py": FONTE, "pacote/test_conta.py": TESTE}.items():
            (self.bancada / caminho).parent.mkdir(parents=True, exist_ok=True)
            (self.bancada / caminho).write_text(conteudo, encoding="utf-8")
        self.mutante = next(m for m in mutantes.listar("pacote/conta.py", FONTE) if m.nome.endswith("ReplaceComparisonOperator_Gt_Lt #0"))

    def julgar(self, testes, **extras):
        julgado = julgamento.julgar(self.bancada, julgamento.Tarefa(self.mutante, testes, 120, **extras))
        self.assertEqual((self.bancada / "pacote/conta.py").read_text(encoding="utf-8"), FONTE)
        return julgado

    def test_teste_que_confere_mata_e_o_arquivo_volta_ao_que_era(self):
        julgado = self.julgar(("pacote/test_conta.py::test_maior",))
        self.assertEqual((julgado.estado, julgado.testes, julgado.mutante), (julgamento.MORTO, 1, self.mutante))

    def test_teste_que_nao_confere_deixa_vivo(self):
        (self.bancada / "pacote/test_conta.py").write_text(TESTE.replace("assert ", "").replace(" == 2", ""), encoding="utf-8")
        self.assertEqual(self.julgar(("pacote/test_conta.py::test_maior",)).estado, julgamento.VIVO)

    def test_sem_teste_e_descoberto_antes_de_qualquer_outra_conta(self):
        with mock.patch.object(julgamento, "importa", return_value=False) as importa:
            self.assertEqual(self.julgar(()).estado, julgamento.DESCOBERTO)
        importa.assert_not_called()

    def test_mutante_que_nao_importa_fica_fora_da_conta(self):
        with mock.patch.object(mutantes, "aplicar", return_value="def maior(a, b:\n"):
            self.assertEqual(self.julgar(("pacote/test_conta.py::test_maior",)).estado, julgamento.INVALIDO)
            self.assertEqual(self.julgar(("pacote/test_conta.py::test_maior",), confere_importacao=False).estado, julgamento.ERRO)

    def test_mutante_que_o_operador_nao_consegue_aplicar_e_erro_do_arnes(self):
        with mock.patch.object(mutantes, "aplicar", return_value=None):
            self.assertEqual(self.julgar(("pacote/test_conta.py::test_maior",)).estado, julgamento.ERRO)

    def test_o_arquivo_volta_mesmo_quando_a_corrida_quebra(self):
        with mock.patch.object(corrida, "pytest", side_effect=OSError("quebrou")), self.assertRaises(OSError):
            self.julgar(("pacote/test_conta.py::test_maior",), confere_importacao=False)
        self.assertEqual((self.bancada / "pacote/conta.py").read_text(encoding="utf-8"), FONTE)

    def test_cada_codigo_do_pytest_tem_um_estado(self):
        self.assertEqual(julgamento._estado_da_corrida(oficina.TEMPO_ESGOTADO), julgamento.TEMPO)
        self.assertEqual([julgamento._estado_da_corrida(c) for c in (0, 5)], [julgamento.VIVO] * 2)
        self.assertEqual([julgamento._estado_da_corrida(c) for c in (1, 2)], [julgamento.MORTO] * 2)
        self.assertEqual([julgamento._estado_da_corrida(c) for c in (3, 4, -11)], [julgamento.ERRO] * 3)

    def test_nome_do_modulo(self):
        self.assertEqual(julgamento.modulo("backend/conta.py"), "backend.conta")
        self.assertEqual(julgamento.modulo("backend/pacote/__init__.py"), "backend.pacote")
        self.assertTrue(julgamento.importa(self.bancada, "pacote/conta.py"))
        self.assertFalse(julgamento.importa(self.bancada, "pacote/nao_existe.py"))


class Placar(unittest.TestCase):
    def test_tempo_esgotado_conta_como_morto_e_descoberto_como_vivo(self):
        estados = [julgamento.MORTO, julgamento.TEMPO, julgamento.VIVO, julgamento.DESCOBERTO, julgamento.INVALIDO, julgamento.ERRO]
        julgados = [julgamento.Julgado(mutantes.Mutante("a.py", i, i, "core/X", i), estado, i) for i, estado in enumerate(estados)]
        placar = julgamento.placar(julgados)
        self.assertEqual((placar["julgados"], placar["mortos"], placar["vivos"], placar["fora_da_conta"]), (6, 2, 2, 2))
        self.assertEqual(placar["sobreviventes"], [
            {"mutante": "a.py:2 X #2", "estado": julgamento.VIVO, "testes": 2}, {"mutante": "a.py:3 X #3", "estado": julgamento.DESCOBERTO, "testes": 3},
        ])
        self.assertEqual(placar["erros"], ["a.py:5 X #5"])
        self.assertEqual(sum(placar["por_estado"].values()), 6)


class CorridaECobertura(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.pasta = Path(pasta.name)
        teste = TESTE.replace("from pacote import conta", "import pytest\nfrom backend import conta") + linhas(
            "", "", "@pytest.mark.parametrize('a', [1, 2])", "def test_parametros(a):", "    assert conta.maior(a, 0) == a",
            "", "", "def test_falha():", "    assert conta.maior(1, 1) == 3", "", "", "@pytest.mark.skip", "def test_pulado():", "    assert False",
        )
        for caminho, conteudo in {"backend/__init__.py": "", "backend/conta.py": FONTE, "backend/tests/__init__.py": "", "backend/tests/test_conta.py": teste}.items():
            (self.pasta / caminho).parent.mkdir(parents=True, exist_ok=True)
            (self.pasta / caminho).write_text(conteudo, encoding="utf-8")

    def test_relata_estado_duracao_e_cobertura_por_teste(self):
        feita = corrida.pytest(self.pasta, ["backend/tests"], cobertura=self.pasta / "dados.cov")
        arquivo = "backend/tests/test_conta.py"
        self.assertEqual(feita.codigo, corrida.FALHOU_TESTE)
        self.assertTrue(feita.relatou)
        self.assertEqual(feita.com_estado("passou"), [f"{arquivo}::test_maior", f"{arquivo}::test_parametros[1]", f"{arquivo}::test_parametros[2]"])
        self.assertEqual(feita.com_estado("falhou"), [f"{arquivo}::test_falha"])
        self.assertEqual(feita.com_estado("pulou"), [f"{arquivo}::test_pulado"])
        self.assertEqual(set(feita.duracoes), set(feita.estados))
        lida = cobertura.Cobertura(self.pasta / "dados.cov", self.pasta)
        self.assertIn("backend/conta.py", lida.arquivos())
        self.assertEqual(lida.instrucoes("backend/conta.py"), ({1, 2, 3, 4}, set()))
        self.assertEqual(lida.testes("backend/conta.py", 4, 4), {f"{arquivo}::test_maior", f"{arquivo}::test_falha"})
        self.assertEqual(lida.testes("backend/conta.py", 3, 3), {f"{arquivo}::test_maior", f"{arquivo}::test_parametros"})
        self.assertEqual(lida.testes_do_arquivo("backend/conta.py"), {f"{arquivo}::test_maior", f"{arquivo}::test_falha", f"{arquivo}::test_parametros"})
        self.assertEqual(lida.testes("backend/conta.py", 1, 1), set())

    def test_a_configuracao_de_cobertura_da_pr_nao_vale(self):
        (self.pasta / ".coveragerc").write_text("[run]\nomit = backend/conta.py\n[report]\nexclude_lines =\n    return\n", encoding="utf-8")
        (self.pasta / "backend/conta.py").write_text(FONTE.replace("return b", "return b  # pragma: no cover"), encoding="utf-8")
        corrida.pytest(self.pasta, ["backend/tests/test_conta.py::test_parametros"], cobertura=self.pasta / "dados.cov")
        lida = cobertura.Cobertura(self.pasta / "dados.cov", self.pasta)
        self.assertEqual(lida.instrucoes("backend/conta.py"), ({1, 2, 3, 4}, {4}))

    def test_corrida_sem_relato_nao_passa_por_corrida_limpa(self):
        feita = corrida.pytest(self.pasta, ["backend/nao_existe"])
        self.assertFalse(feita.relatou)
        self.assertEqual(feita.estados, {})
        self.assertTrue(corrida.Corrida(corrida.SEM_TESTES, "").relatou)

    def test_erro_de_coleta_conta_como_falha(self):
        (self.pasta / "backend/tests/test_quebrado.py").write_text("import nao_existe\n", encoding="utf-8")
        feita = corrida.pytest(self.pasta, ["backend/tests/test_quebrado.py"])
        self.assertEqual(feita.com_estado("falhou"), ["backend/tests/test_quebrado.py"])

    def test_instrucao_de_varias_linhas_aponta_para_o_comeco(self):
        fonte = linhas("x = soma(", "    1,", "    2,", ")", "if x:", "    y = [", "        3,", "    ]")
        self.assertEqual(cobertura.inicio_da_instrucao(fonte), {1: 1, 2: 1, 3: 1, 4: 1, 5: 5, 6: 6, 7: 6, 8: 6})
        self.assertEqual(cobertura.inicio_da_instrucao("def x(:\n"), {})
        self.assertEqual(corrida.sem_parametros("a.py::test_x[1-[2]]"), "a.py::test_x")


if __name__ == "__main__":
    unittest.main()
