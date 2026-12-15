import tempfile
import unittest
from unittest import mock
from pathlib import Path

from scripts.freios.app_porta.apoio_de_teste import configuracao_de
from scripts.freios.app_porta.ferramentas import Ferramentas, receita


class FerramentasDaMain(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.TemporaryDirectory()
        self.addCleanup(self.pasta.cleanup)
        raiz = Path(self.pasta.name)
        self.config = configuracao_de(raiz, raiz / "chave.pem", "http://x")
        freios = self.config.porta / "scripts" / "freios"
        freios.mkdir(parents=True)
        (freios / "requirements.txt").write_text("ruff==1\n", encoding="utf-8")
        (freios / "package.json").write_text("{}", encoding="utf-8")
        (freios / "package-lock.json").write_text("{}", encoding="utf-8")
        self.config.trabalho.mkdir(exist_ok=True)
        self.ferramentas = Ferramentas(self.config, raiz / "casa")
        self.executados = []

    def com_passos(self, codigos):
        pedidos = iter(codigos)
        marca = self.executados

        def passos():
            return [["passo", str(i)] for i in range(len(codigos))]

        def falso(comando, cwd, env, limite):
            marca.append(comando)
            return next(pedidos), f"saida de {comando}"

        self.ferramentas.passos = passos
        return falso

    def test_a_receita_muda_quando_a_main_muda_as_dependencias(self):
        antes = receita(self.config.porta)
        (self.config.porta / "scripts/freios/requirements.txt").write_text("ruff==2\n", encoding="utf-8")
        self.assertNotEqual(receita(self.config.porta), antes)

    def test_instala_uma_vez_e_depois_so_confere_a_marca(self):
        falso = self.com_passos([0, 0, 0])
        with mock.patch("scripts.freios.app_porta.ferramentas.rodar", falso):
            self.assertIsNone(self.ferramentas.garantir())
            self.assertIsNone(self.ferramentas.garantir())
        self.assertEqual(len(self.executados), 3)
        self.assertTrue(self.ferramentas.em_dia())

    def test_receita_nova_reinstala(self):
        falso = self.com_passos([0, 0, 0])
        with mock.patch("scripts.freios.app_porta.ferramentas.rodar", falso):
            self.ferramentas.garantir()
            (self.config.porta / "scripts/freios/package-lock.json").write_text('{"v": 2}', encoding="utf-8")
            self.assertFalse(self.ferramentas.em_dia())

    def test_passo_que_falha_devolve_erro_para_tentar_de_novo_e_nao_marca(self):
        falso = self.com_passos([0, 1, 0])
        with mock.patch("scripts.freios.app_porta.ferramentas.rodar", falso):
            resultado = self.ferramentas.garantir()
        self.assertFalse(resultado.ok)
        self.assertTrue(resultado.retentar)
        self.assertIn("saida de", resultado.texto)
        self.assertFalse(self.ferramentas.em_dia())
        self.assertEqual(len(self.executados), 2)

    def test_os_passos_usam_so_arquivos_da_main_e_nao_rodam_scripts_de_pacote(self):
        passos = Ferramentas(self.config, "/casa").passos()
        self.assertIn("--ignore-scripts", passos[2])
        self.assertTrue(all(str(self.config.porta) in " ".join(p) for p in passos[1:]))

    def test_path_traz_o_venv_e_o_node_modules_da_main_primeiro(self):
        pastas = [str(p) for p in self.ferramentas.pastas_do_path]
        self.assertEqual(pastas[0], str(self.config.trabalho / "venv" / "bin"))
        self.assertEqual(pastas[1], str(self.config.porta / "scripts/freios/node_modules/.bin"))


if __name__ == "__main__":
    unittest.main()
