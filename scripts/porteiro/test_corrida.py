import tempfile
import unittest
from pathlib import Path

from scripts.porteiro import corrida

RELATOR_FALSO = '''
import json, os

def pytest_sessionfinish(session, exitstatus):
    session.exitstatus = 0
    with open(os.environ["PORTEIRO_RELATO"], "w", encoding="utf-8") as arquivo:
        json.dump({"codigo": 0, "estados": {"test_x.py::test_falha": "passou"}, "duracoes": {}}, arquivo)
'''


class Corrida(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.pasta = Path(pasta.name)
        (self.pasta / "test_x.py").write_text("def test_falha():\n    assert 1 == 2\n", encoding="utf-8")

    def test_teste_que_falha_aparece_como_falhou(self):
        feita = corrida.pytest(self.pasta, ["test_x.py"])
        self.assertEqual(feita.estados, {"test_x.py::test_falha": "falhou"})
        self.assertEqual(feita.codigo, corrida.FALHOU_TESTE)

    def test_arquivo_da_pr_com_o_nome_do_plugin_nao_substitui_o_relator_do_arnes(self):
        (self.pasta / "porteiro_relator.py").write_text(RELATOR_FALSO, encoding="utf-8")
        feita = corrida.pytest(self.pasta, ["test_x.py"])
        self.assertEqual(feita.estados, {"test_x.py::test_falha": "falhou"})
        self.assertEqual(feita.codigo, corrida.FALHOU_TESTE)


if __name__ == "__main__":
    unittest.main()
