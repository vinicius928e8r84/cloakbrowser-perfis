import json
import re
import unittest
from pathlib import Path

from scripts.freios.app_porta.configuracao import ARQUIVO_PADRAO, PERMISSOES_DO_APP

PASTA = Path(__file__).resolve().parent


class Manifesto(unittest.TestCase):
    def setUp(self):
        self.manifesto = json.loads((PASTA / "manifesto.json").read_text(encoding="utf-8"))

    def test_permissoes_do_manifesto_sao_as_que_o_servico_confere(self):
        self.assertEqual(self.manifesto["default_permissions"], PERMISSOES_DO_APP)

    def test_so_o_minimo_e_nada_de_escrita_no_codigo(self):
        escritas = {nome for nome, nivel in self.manifesto["default_permissions"].items() if nivel != "read"}
        self.assertEqual(escritas, {"checks"})

    def test_sem_webhook_e_sem_eventos_e_privado(self):
        self.assertFalse(self.manifesto["hook_attributes"]["active"])
        self.assertEqual(self.manifesto["default_events"], [])
        self.assertFalse(self.manifesto["public"])


class Unidade(unittest.TestCase):
    def setUp(self):
        self.texto = (PASTA / "porteiro-app.service").read_text(encoding="utf-8")

    def test_roda_o_codigo_da_porta_e_le_a_configuracao_das_reservas_privadas(self):
        self.assertIn("WorkingDirectory=%h/porteiro-app/porta", self.texto)
        self.assertIn("-m scripts.freios.app_porta rodar", self.texto)
        self.assertIn(f"PORTEIRO_APP_CONFIG=%h/{ARQUIVO_PADRAO.removeprefix('~/')}", self.texto)

    def test_so_a_pasta_de_trabalho_e_gravavel(self):
        self.assertIn("ProtectSystem=strict", self.texto)
        self.assertIn("ProtectHome=read-only", self.texto)
        self.assertEqual(re.findall(r"^ReadWritePaths=(.*)$", self.texto, re.M), ["%h/porteiro-app"])
        self.assertIn("NoNewPrivileges=yes", self.texto)

    def test_reinicia_para_pegar_a_versao_nova_mas_nao_insiste_em_configuracao_errada(self):
        self.assertIn("Restart=always", self.texto)
        self.assertIn("RestartPreventExitStatus=78", self.texto)

    def test_nao_carrega_nenhum_segredo(self):
        self.assertNotRegex(self.texto, r"(?i)token|private key|ghs_|ghp_")


if __name__ == "__main__":
    unittest.main()
