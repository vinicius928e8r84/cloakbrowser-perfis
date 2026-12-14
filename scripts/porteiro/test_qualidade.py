import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scripts.freios.contexto import carregar_json
from scripts.porteiro import antigos, qualidade, relatorio
from scripts.porteiro.apoio_de_teste import Repositorio

RUIM = {"cobertura": {"linhas": 10, "cobertas": 1, "faltam": {"backend/a.py": [2]}}, "pedidos": []}
CABECALHO = {"parte": "backend", "head": "h", "base": "b"}


class PontoDeEntrada(unittest.TestCase):
    def rodar(self, argumentos, resultado=None, erro=None, modo=None):
        limites = carregar_json("limites.json")
        if modo:
            limites["qualidade"]["modo"] = modo
        medir = mock.Mock(return_value=(CABECALHO, dict(resultado or RUIM)), side_effect=erro)
        saida, erros = io.StringIO(), io.StringIO()
        with mock.patch.object(qualidade, "medir", medir), mock.patch.object(qualidade, "carregar_json", return_value=limites), \
                contextlib.redirect_stdout(saida), contextlib.redirect_stderr(erros):
            codigo = qualidade.main(argumentos)
        return codigo, saida.getvalue(), erros.getvalue(), medir

    def test_enquanto_os_pisos_so_avisam_o_job_passa_e_diz_que_reprovaria(self):
        codigo, saida, _, medir = self.rodar(["backend", "--pr", ".", "--main", "abc"])
        self.assertEqual(codigo, qualidade.MEDIU)
        self.assertIn(relatorio.SO_AVISA, saida)
        self.assertEqual(medir.call_args.args[0], "backend")
        self.assertEqual(medir.call_args.args[2], "abc")

    def test_com_os_pisos_valendo_abaixo_do_piso_reprova(self):
        codigo, saida, _, _ = self.rodar(["backend"], modo=relatorio.REPROVA)
        self.assertEqual(codigo, qualidade.ABAIXO_DO_PISO)
        self.assertIn("**REPROVADO**", saida)

    def test_quando_nao_da_para_medir_o_job_reprova_e_nao_grava_relatorio_limpo(self):
        with tempfile.TemporaryDirectory() as pasta:
            codigo, saida, erros, _ = self.rodar(["tela", "--saida", pasta], erro=RuntimeError("faltou o node"))
            self.assertEqual(codigo, qualidade.NAO_MEDIU)
            self.assertEqual(saida, "")
            self.assertIn("não deu para medir", erros)
            self.assertIn("faltou o node", erros)
            self.assertEqual(list(Path(pasta).iterdir()), [])

    def test_grava_json_markdown_e_o_resumo_do_github(self):
        resultado = {**RUIM, "pedidos": [antigos.Pedido(antigos.PULO, "backend/tests/test_a.py", "skip")]}
        with tempfile.TemporaryDirectory() as pasta:
            resumo = Path(pasta) / "resumo.md"
            with mock.patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": str(resumo)}):
                _, saida, _, _ = self.rodar(["backend", "--saida", str(Path(pasta) / "s")], resultado)
            gravado = json.loads((Path(pasta) / "s" / "qualidade-backend.json").read_text(encoding="utf-8"))
            self.assertEqual((gravado["head"], gravado["base"], gravado["parte"]), ("h", "b", "backend"))
            self.assertEqual(gravado["pedidos"], [{"motivo": antigos.PULO, "arquivo": "backend/tests/test_a.py", "detalhe": "skip"}])
            self.assertEqual(gravado["pisos"][0]["passou"], False)
            texto = (Path(pasta) / "s" / "qualidade-backend.md").read_text(encoding="utf-8")
            self.assertEqual(texto + "\n", saida)
            self.assertEqual(resumo.read_text(encoding="utf-8"), texto + "\n")

    def test_parte_desconhecida_e_recusada(self):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            qualidade.main(["outra"])


class Medida(unittest.TestCase):
    def setUp(self):
        self.repo = Repositorio()
        self.addCleanup(self.repo.limpar)
        self.repo.commitar({
            "backend/tests/test_a.py": "def test_x():\n    assert True\n",
            "frontend/src/a.test.ts": 'it("x", () => {});\n',
            "LEIAME.md": "a\n",
        })
        self.limites = carregar_json("limites.json")["qualidade"]
        self.parte = mock.Mock()
        self.parte.planejar.return_value = "plano"
        self.parte.conferir.return_value = {"pedidos": [antigos.Pedido(antigos.FALHA, "da/parte.py", "caso")], "mutacao": "m"}

    def medir(self, parte, arquivos):
        self.repo.git("checkout", "-q", "-b", "pr")
        head = self.repo.commitar(arquivos)
        with mock.patch.object(qualidade, "_modulo", return_value=self.parte) as modulo:
            cabecalho, resultado = qualidade.medir(parte, self.repo.raiz, "main", self.limites, "trabalho")
        modulo.assert_called_once_with(parte)
        return head, cabecalho, resultado

    def test_junta_o_que_sumiu_com_o_que_a_parte_mediu(self):
        sumiram = {"backend/tests/test_a.py": None, "frontend/src/a.test.ts": None, "LEIAME.md": "b\n"}
        head, cabecalho, resultado = self.medir("backend", sumiram)
        base = self.repo.git("rev-parse", "main").strip()
        self.assertEqual(cabecalho, {"parte": "backend", "head": head, "base": base})
        self.assertEqual([(p.motivo, p.arquivo) for p in resultado["pedidos"]], [
            (antigos.FALHA, "da/parte.py"), (antigos.APAGADO, "backend/tests/test_a.py"),
        ])
        self.assertEqual(resultado["mutacao"], "m")
        self.parte.planejar.assert_called_once_with(self.repo.raiz, base, head)
        self.assertEqual(self.parte.conferir.call_args.args[:4], (self.repo.raiz, "plano", self.limites, "trabalho"))
        self.assertGreaterEqual(self.parte.conferir.call_args.args[4], 1)
        self.assertLessEqual(self.parte.conferir.call_args.args[4], self.limites["bancadas"])

    def test_a_tela_recebe_so_os_pedidos_dela(self):
        _, _, resultado = self.medir("tela", {"backend/tests/test_a.py": None, "frontend/vite.config.ts": "export default {};\n"})
        self.assertEqual([(p.motivo, p.arquivo) for p in resultado["pedidos"]], [
            (antigos.FALHA, "da/parte.py"), (antigos.CONFIGURACAO, "frontend/vite.config.ts"),
        ])

    def test_a_base_e_o_ponto_em_que_o_ramo_saiu_da_main(self):
        self.repo.git("checkout", "-q", "-b", "outro")
        saiu = self.repo.git("rev-parse", "HEAD").strip()
        self.repo.git("checkout", "-q", "main")
        self.repo.commitar({"backend/tests/test_b.py": "def test_y():\n    assert True\n"})
        self.repo.git("checkout", "-q", "outro")
        _, cabecalho, resultado = self.medir("backend", {"LEIAME.md": "b\n"})
        self.assertEqual(cabecalho["base"], saiu)
        self.assertEqual([p.arquivo for p in resultado["pedidos"]], ["da/parte.py"])

    def test_as_duas_partes_existem(self):
        self.assertEqual(qualidade.PARTES, ("backend", "tela"))
        self.assertEqual(qualidade._modulo("tela").__name__, "scripts.porteiro.tela")


if __name__ == "__main__":
    unittest.main()
